import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from time import sleep as wait
from unittest import mock
from urllib.error import HTTPError

from tools import vast

OFFER = dict(id=7, gpu_name="RTX 4090", gpu_ram=24564, dph_total=0.5, machine_id=1)


class Service:
    """Stands in for the rental service; keeps what it was asked."""

    def __init__(self, stubborn=0):
        self.asked, self.running, self.stubborn, self.offers = [], [], stubborn, [OFFER]
        self.gone = []

    def __call__(self, request, timeout):
        method, path = request.method, request.full_url.removeprefix(vast.API)
        body = json.loads(request.data) if request.data else None
        self.asked.append((method, path, body, request.get_header("Authorization")))
        answer = {}
        if path == "/v0/bundles/":
            answer = dict(offers=self.offers if body.get("ask_contract_id") in (None, dict(eq=7)) else [])
        elif path in self.gone:
            # What Vast.ai answers for an offer that its list still shows.
            raise HTTPError(path, 400, "Bad Request", None, io.BytesIO(b'{"msg": "error 404/3603: no_such_ask"}'))
        elif method == "PUT":
            self.running.append(dict(id=41, label=vast.LABEL))
            answer = dict(new_contract=41)
        elif method == "DELETE":
            if self.stubborn:
                self.stubborn -= 1
            else:
                self.running = []
        elif path == "/v1/instances/":
            answer = dict(instances=self.running)
        return io.BytesIO(json.dumps(answer).encode())


class VastTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.film = self.root / "film"
        (self.film / "one").mkdir(parents=True)
        (self.film / "one/scene.yaml").write_text("x")
        (self.root / "key.pub").write_text("ssh-ed25519 AAAA\n")
        for patch in (
            mock.patch.dict(os.environ, VAST_API_KEY="secret"),
            mock.patch.object(vast.time, "sleep"),
            mock.patch.object(vast, "log"),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def run_tool(self, service, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = vast.main(argv, service)
        return code, json.loads(out.getvalue())

    def render(self, service, *more, card=("--gpu", "RTX_4090")):
        paths = (str(self.film), "--out", str(self.root / "out"), "--identity", str(self.root / "key"))
        return self.run_tool(service, "render", *paths, "--budget", "1", *card, *more)

    def test_render_brings_results_back_and_ends_the_rental(self):
        service, shell = Service(), mock.Mock()
        shell.run.side_effect = lambda command, **more: "yes" if command == vast.GRAPHICS else "0"
        with mock.patch.object(vast, "reach", return_value=shell):
            code, result = self.render(service, "--film", "one", "--", "--height", "1080")
        self.assertEqual((code, result["ok"], result["gpu"]), (0, True, "RTX 4090"))
        shell.fetch.assert_called_once_with(self.root / "out")
        self.assertEqual(service.running, [])
        rent = next(body for method, _, body, _ in service.asked if method == "PUT")
        self.assertEqual(rent["env"]["NVIDIA_DRIVER_CAPABILITIES"], "all")
        self.assertIn("time.sleep(7200)", rent["onstart"])  # 1 dollar at 0.50 an hour.
        self.assertNotIn("secret", json.dumps(rent))

    def test_a_failure_ends_the_rental_too(self):
        service = Service(stubborn=2)
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            code, result = self.render(service)
        self.assertEqual((code, result["message"]), (3, "no ssh"))
        self.assertEqual(service.running, [])
        self.assertEqual(sum(method == "DELETE" for method, *_ in service.asked), 3)

    def test_an_exhausted_budget_still_copies_the_results(self):
        service, shell = Service(), mock.Mock()
        shell.run.return_value = "yes"
        with (
            mock.patch.object(vast, "reach", return_value=shell),
            mock.patch.object(vast, "follow", return_value=False),
        ):
            code, result = self.render(service)
        self.assertEqual((code, result["ok"]), (3, False))
        shell.fetch.assert_called_once()
        self.assertEqual(service.running, [])

    def test_a_card_without_opengl_goes_back_and_the_next_offer_comes(self):
        service, bare, good = Service(), mock.Mock(), mock.Mock()
        service.offers = [OFFER, dict(OFFER, id=8), dict(OFFER, id=9, machine_id=2)]
        bare.run.return_value, good.run.return_value = "", "yes"
        with (
            mock.patch.object(vast, "reach", side_effect=[bare, good]),
            mock.patch.object(vast, "follow", return_value=True),
        ):
            self.assertEqual(self.render(service)[0], 0)
        rented = [path for method, path, *_ in service.asked if method == "PUT"]
        self.assertEqual(rented, ["/v0/asks/7/", "/v0/asks/9/"])  # 8 is the same computer again.
        bare.fetch.assert_not_called()
        self.assertEqual(service.running, [])

    @unittest.skipUnless(shutil.which("ssh-keygen"), "needs ssh-keygen")
    def test_a_rental_without_a_key_gets_its_own(self):
        service, seen = Service(), []

        def reach(_, number, public, identity, known):
            seen.append((identity, public, identity.read_text().splitlines()[0]))
            raise RuntimeError("no ssh")

        paths = (str(self.film), "--out", str(self.root / "out"))
        with mock.patch.object(vast, "reach", side_effect=reach):
            self.run_tool(service, "render", *paths, "--budget", "1", "--offer", "7")
        ((identity, public, first),) = seen
        self.assertTrue(public.startswith("ssh-ed25519 "))
        self.assertIn("PRIVATE KEY", first)
        self.assertFalse(identity.exists())

    def test_an_offer_that_is_gone_makes_room_for_the_next(self):
        service, shell = Service(), mock.Mock()
        service.offers, service.gone = [OFFER, dict(OFFER, id=9, machine_id=2)], ["/v0/asks/7/"]
        shell.run.return_value = "yes"
        with (
            mock.patch.object(vast, "reach", return_value=shell),
            mock.patch.object(vast, "follow", return_value=True),
        ):
            self.assertEqual(self.render(service)[0], 0)
        self.assertEqual(service.running, [])
        chosen = Service()
        chosen.gone = ["/v0/asks/7/"]
        self.assertEqual(self.render(chosen, card=("--offer", "7"))[0], 3)
        self.assertEqual(chosen.running, [])

    def test_nothing_is_rented_for_a_bad_request(self):
        gone = ("--offer", "8")
        for more in (dict(film="../elsewhere"), dict(film="missing"), dict(card=gone)):
            service = Service()
            film = ("--film", more["film"]) if "film" in more else ()
            self.assertEqual(self.render(service, *film, card=more.get("card", gone))[0], 3)
            self.assertFalse(any(method == "PUT" for method, *_ in service.asked))

    def test_the_user_chooses_the_card(self):
        service = Service()
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.render(service, card=())
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            self.render(service, card=("--offer", "7"))
            self.render(service)
        chosen, by_name = [body for _, path, body, _ in service.asked if path == "/v0/bundles/"]
        self.assertEqual(chosen["ask_contract_id"], dict(eq=7))
        self.assertNotIn("gpu_name", chosen)
        self.assertEqual(by_name["gpu_name"], {"in": ["RTX 4090"]})

    def test_offers_show_the_cheapest_of_each_card(self):
        service = Service()
        service.offers = [OFFER, dict(OFFER, id=8), dict(OFFER, id=9, gpu_name="RTX 5090")]
        out = io.StringIO()
        with redirect_stdout(out):
            vast.main(["offers"], service)
        rows = out.getvalue().splitlines()
        self.assertEqual([row.split()[0] for row in rows], ["offer", "7", "9"])
        self.assertIn("RTX 4090  ", rows[1])
        found = self.run_tool(service, "offers", "--gpu", "RTX_4090", "--json")[1]["offers"]
        self.assertEqual([offer["id"] for offer in found], [7, 8, 9])

    def test_down_leaves_other_rentals_alone(self):
        service = Service()
        service.running = [dict(id=1, label="somebody else"), dict(id=2, label=vast.LABEL)]
        with mock.patch.object(vast.Vast, "destroy") as destroy:
            self.assertEqual(self.run_tool(service, "down")[1]["destroyed"], [2])
        destroy.assert_called_once_with(2)

    def test_pack_takes_code_and_folder_without_secrets(self):
        (self.film / ".env.local").write_text("KEY=1")
        (self.film / ".meridian").mkdir()
        (self.film / ".meridian/cache").write_text("x")
        target = io.BytesIO()
        vast.pack(target, self.film)
        target.seek(0)
        with tarfile.open(fileobj=target) as tar:
            names = tar.getnames()
        self.assertIn("input/one/scene.yaml", names)
        self.assertIn("studio/studio.py", names)
        self.assertFalse([n for n in names if ".env" in n or ".meridian" in n or "__pycache__" in n])

    @unittest.skipIf(os.name == "nt", "links need rights there")
    def test_pack_refuses_a_link_out_of_the_folder(self):
        (self.film / "link").symlink_to(self.root / "key.pub")
        with self.assertRaisesRegex(ValueError, "leads out"):
            vast.pack(io.BytesIO(), self.film)

    @unittest.skipIf(os.name == "nt", "needs sh")
    def test_job_is_valid_shell_with_odd_names(self):
        script = vast.job(["mit leer'zeichen"], ["--samples", "8"], True)
        self.assertEqual(subprocess.run(["sh", "-n"], input=script.encode()).returncode, 0)
        self.assertIn("--samples 8 --cache", script)

    @unittest.skipIf(os.name == "nt", "needs bash")
    def test_the_job_renders_only_on_a_graphics_card(self):
        for gpu, code in (("NVIDIA GeForce RTX 4090", 0), ("llvmpipe (LLVM 20.1.2, 256 bits)", 1)):
            with self.subTest(gpu), tempfile.TemporaryDirectory() as folder:
                # Stands in for `python studio.py`: the doctor names the card, the render only leaves a trace.
                studio = Path(folder, "studio.sh")
                studio.write_text(
                    '#!/bin/sh\n[ "$2" = doctor ] || touch drawn\n' + f"echo '{json.dumps(dict(gpu=gpu))}'\n"
                )
                studio.chmod(0o755)
                Path(folder, "studio").mkdir()
                script = vast.job(["film"], [], False).replace(vast.PYTHON, str(studio))
                Path(folder, "job.sh").write_text(script.replace("/work/", f"{folder}/"))
                done = subprocess.run(["bash", "-o", "pipefail", f"{folder}/job.sh"], capture_output=True)
                self.assertEqual(done.returncode, code, done.stderr)
                self.assertEqual(Path(folder, "studio", "drawn").exists(), code == 0)

    @unittest.skipIf(os.name == "nt", "needs bash")
    def test_the_job_goes_on_without_the_connection(self):
        (self.root / "job.sh").write_text("sleep 2; echo drawn; false")
        command = vast.START.format(self.root)
        subprocess.run(["sh", "-c", command], capture_output=True, timeout=1, check=True)

        def ask():
            command = vast.PROGRESS.format(self.root)
            return subprocess.run(["sh", "-c", command], capture_output=True, check=True, text=True).stdout

        self.assertTrue(ask().startswith("\n"))  # Still at work, and that is no error.
        for _ in range(50):
            if not ask().startswith("\n"):
                break
            wait(0.1)
        self.assertEqual(ask(), "1\ndrawn\n")

    def test_follow_waits_for_the_end(self):
        shell = mock.Mock()
        shell.run.side_effect = ["\n24/528\n"] * 20 + ["0\nready\n"]
        self.assertTrue(vast.follow(shell, vast.time.monotonic() + 60))
        self.assertEqual(shell.run.call_count, 21)

    def test_address_prefers_the_direct_port(self):
        proxy = dict(ssh_host="proxy", ssh_port=5)
        self.assertEqual(vast.address(proxy), ("proxy", 5))
        ports = {"22/tcp": [dict(HostPort="40022")]}
        self.assertEqual(
            vast.address(proxy | dict(ports=ports, public_ipaddr="1.2.3.4")), ("1.2.3.4", 40022)
        )


if __name__ == "__main__":
    unittest.main()
