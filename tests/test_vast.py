import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from time import sleep as wait
from unittest import mock
from urllib.error import HTTPError, URLError

from tools import vast

CODE = vast.CODE
OFFER = dict(id=7, gpu_name="RTX 4090", gpu_ram=24564, dph_total=0.5, machine_id=1)


class Service:
    """Stands in for the rental service; keeps what it was asked."""

    def __init__(self, stubborn=0):
        self.asked, self.running, self.stubborn, self.offers = [], [], stubborn, [OFFER]
        self.gone, self.trouble = [], {}

    def __call__(self, request, timeout):
        method, path = request.method, request.full_url.removeprefix(vast.API)
        body = json.loads(request.data) if request.data else None
        self.asked.append((method, path, body, request.get_header("Authorization")))
        answer = {}
        trouble = self.trouble.get(method, [])
        before = trouble.pop(0) if trouble else None
        if before and method != "PUT":
            return before()
        if path == "/v0/bundles/":
            answer = dict(offers=self.offers if body.get("ask_contract_id") in (None, dict(eq=7)) else [])
        elif path in self.gone:
            # What Vast.ai answers for an offer that its list still shows.
            raise HTTPError(
                path, 400, "Bad Request", None, io.BytesIO(b'{"msg": "error 404/3603: no_such_ask"}')
            )
        elif method == "PUT":
            self.running.append(dict(id=41, label=body["label"]))
            answer = dict(new_contract=41)
            if before:  # The card is rented, only the answer is lost.
                return before()
        elif method == "DELETE":
            if self.stubborn:
                self.stubborn -= 1
            else:
                self.running = []
        elif path == "/v1/instances/":
            answer = dict(instances=self.running)
        elif path.startswith("/v0/instances/"):
            answer = dict(instances=next(iter(self.running), None))
        return io.BytesIO(json.dumps(answer).encode())


def lost(*_):
    raise URLError("connection reset")


def at_once(command, **_):
    """A rented card that answers everything the way a good one does, and is done at once."""
    return "yes" if command in (vast.ARMED, vast.GRAPHICS) else "0"


class VastTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.film = self.root / "film"
        for folder in (self.film, self.film / "one"):
            (folder / "studio").mkdir(parents=True)
            (folder / "studio/scene.yaml").write_text("x")
        (self.root / "key.pub").write_text("ssh-ed25519 AAAA\n")
        for patch in (
            mock.patch.dict(os.environ, VAST_API_KEY="secret", COPYFILE_DISABLE="1"),
            mock.patch.object(vast.time, "sleep"),
            mock.patch.object(vast, "log"),
            mock.patch.object(vast.shutil, "which", return_value="ssh"),
            mock.patch.object(vast, "CODE", CODE[:2]),  # Packing all of it takes a second each time.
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
        shell.run.side_effect = at_once
        with mock.patch.object(vast, "reach", return_value=shell):
            code, result = self.render(service, "--film", "one", "--", "--height", "1080")
        self.assertEqual((code, result["ok"], result["gpu"]), (0, True, "RTX 4090"))
        shell.fetch.assert_called_once_with(self.root / "out")
        self.assertEqual(service.running, [])
        rent = next(body for method, _, body, _ in service.asked if method == "PUT")
        self.assertEqual(rent["env"]["NVIDIA_DRIVER_CAPABILITIES"], "all")
        self.assertIn("time.time() + 7200)", rent["onstart"])  # 1 dollar at 0.50 an hour.
        found = next(body for _, path, body, _ in service.asked if path == "/v0/bundles/")
        self.assertEqual(found["allocated_storage"], rent["disk"])  # Else the price leaves out the storage.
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

        def reach(_, number, public, identity, *more):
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
        (self.film / "empty").mkdir()
        for more in (dict(film="../elsewhere"), dict(film="missing"), dict(film="empty"), dict(card=gone)):
            service = Service()
            film = ("--film", more["film"]) if "film" in more else ()
            self.assertEqual(self.render(service, *film, card=more.get("card", gone))[0], 3)
            self.assertFalse(any(method == "PUT" for method, *_ in service.asked))
        service = Service()
        with mock.patch.object(vast.shutil, "which", return_value=None):
            self.assertIn("ssh", self.render(service)[1]["message"])
        (self.root / "out").rmdir()
        (self.root / "out").write_text("in the way")
        self.assertEqual(self.render(service)[0], 3)
        self.assertEqual(service.asked, [])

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
        labels = ["somebody else", None, f"{vast.LABEL}-notes", vast.LABEL, f"{vast.LABEL}-0123abcd"]
        service.running = [dict(id=number, label=label) for number, label in enumerate(labels)]
        # One that does not end must not keep the others running.
        with mock.patch.object(
            vast.Vast, "destroy", side_effect=[RuntimeError("still runs"), None]
        ) as destroy:
            code, result = self.run_tool(service, "down")
        self.assertEqual([call.args for call in destroy.call_args_list], [(3,), (4,)])
        self.assertEqual((code, result["destroyed"], result["left"]), (3, [4], [3]))

    def test_pack_takes_code_and_folder_without_secrets(self):
        (self.film / ".env.local").write_text("KEY=1")
        (self.film / ".meridian").mkdir()
        (self.film / ".meridian/cache").write_text("x")
        target = io.BytesIO()
        with mock.patch.object(vast, "CODE", CODE):
            vast.pack(target, self.film)
        target.seek(0)
        with tarfile.open(fileobj=target) as tar:
            names = tar.getnames()
        self.assertIn("input/one/studio/scene.yaml", names)
        self.assertIn("studio/meridian/cli.py", names)
        self.assertIn("studio/studio.py", names)
        self.assertFalse([n for n in names if ".env" in n or ".meridian" in n or "__pycache__" in n])

    @unittest.skipIf(os.name == "nt", "links need rights there")
    def test_pack_refuses_a_link_out_of_the_folder(self):
        (self.film / "link").symlink_to(self.root / "key.pub")
        with self.assertRaisesRegex(ValueError, "leads out"):
            vast.pack(io.BytesIO(), self.film)
        service = Service()
        self.assertIn("leads out", self.render(service)[1]["message"])
        self.assertFalse(any(method == "PUT" for method, *_ in service.asked))

    @unittest.skipIf(os.name == "nt", "links need rights there")
    def test_pack_looks_at_links_as_at_their_target(self):
        (self.film / ".venv/bin").mkdir(parents=True)
        (self.film / ".venv/bin/python").symlink_to(
            sys.executable
        )  # Not taken along, so it does not matter.
        (self.film / ".env").write_text("KEY=1")
        (self.film / "settings").symlink_to(".env")
        (self.film / "again").symlink_to("one")
        target = io.BytesIO()
        vast.pack(target, self.film)
        target.seek(0)
        with tarfile.open(fileobj=target) as tar:
            names = tar.getnames()
        self.assertIn("input/again/studio/scene.yaml", names)
        self.assertFalse([name for name in names if "settings" in name or ".venv" in name])
        (self.film / "one/two").symlink_to("../two")
        (self.film / "two").mkdir()
        (self.film / "two/one").symlink_to("../one")
        with self.assertRaisesRegex(ValueError, "leads back"):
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
                    '#!/bin/sh\n[ "$2" = doctor ] || touch drawn\n'
                    + f"echo '{json.dumps(dict(gpu=gpu))}'\n"
                )
                studio.chmod(0o755)
                Path(folder, "studio").mkdir()
                script = vast.job(["film"], [], False).replace(vast.PYTHON, str(studio))
                Path(folder, "job.sh").write_text(script.replace("/work/", f"{folder}/"))
                done = subprocess.run(["bash", "-o", "pipefail", f"{folder}/job.sh"], capture_output=True)
                self.assertEqual(done.returncode, code, done.stderr)
                self.assertEqual(Path(folder, "studio", "drawn").exists(), code == 0)

    def start(self):
        """As sshd does it: the shell leads a process group of its own."""
        command = ["sh", "-c", vast.START.format(self.root)]
        subprocess.run(command, capture_output=True, timeout=1, check=True, start_new_session=True)

    def ask(self):
        command = ["sh", "-c", vast.PROGRESS.format(self.root)]
        return subprocess.run(command, capture_output=True, check=True, text=True).stdout

    @unittest.skipIf(os.name == "nt", "needs bash")
    def test_the_job_goes_on_without_the_connection(self):
        (self.root / "job.sh").write_text("sleep 2; echo drawn; false")
        self.start()

        ask = self.ask
        self.assertTrue(ask().startswith("\n"))  # Still at work, and that is no error.
        for _ in range(50):
            if not ask().startswith("\n"):
                break
            wait(0.1)
        self.assertEqual(ask(), "1\ndrawn\n")

    def test_follow_waits_for_the_end(self):
        shell = mock.Mock()
        shell.run.side_effect = ["\n24/528\n"] * 20 + ["0\nready\n"]
        self.assertTrue(vast.follow(mock.Mock(), 41, shell, vast.time.time() + 60))
        self.assertEqual(shell.run.call_count, 21)

    def test_a_lost_answer_does_not_lose_the_rental(self):
        service, shell = Service(), mock.Mock()
        service.trouble = dict(PUT=[lost])
        shell.run.side_effect = at_once
        with mock.patch.object(vast, "reach", return_value=shell) as reach:
            self.assertEqual(self.render(service)[0], 0)
        self.assertEqual(reach.call_args.args[1], 41)
        self.assertEqual(service.running, [])
        # Nothing to be found: then at least the way to make sure of it.
        service.trouble = dict(PUT=[lambda: service.running.clear() or lost()])
        self.assertIn("vast down", self.render(service)[1]["message"])

    def test_the_end_of_a_rental_is_certain(self):
        def html():
            return io.BytesIO(b"<html>down for maintenance</html>")

        def missing():
            service.running.clear()
            raise HTTPError("", 404, "Not Found", None, io.BytesIO(b"no such instance"))

        def busy():
            raise HTTPError("", 503, "Service Unavailable", None, io.BytesIO(b""))

        for trouble in ([html, html], [lost], [busy], [missing] * 9):
            service = Service()
            service.trouble = dict(DELETE=list(trouble))
            with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
                self.assertEqual(self.render(service)[1]["message"], "no ssh")
            self.assertEqual(service.running, [])
        service = Service(stubborn=100)
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            self.assertIn("still runs and costs money", self.render(service)[1]["message"])

    def test_ctrl_c_waits_for_the_rental(self):
        # A test run in the background ignores it.
        self.addCleanup(
            signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler)
        )

        def press():
            signal.raise_signal(signal.SIGINT)
            return io.BytesIO(b"{}")

        def pressed():
            signal.raise_signal(signal.SIGINT)
            return io.BytesIO(b'{"new_contract": 41}')

        def gone():
            signal.raise_signal(signal.SIGINT)
            service.running.clear()
            raise HTTPError("", 410, "Gone", None, io.BytesIO(b""))

        useless = vast.Unusable("no OpenGL")
        for trouble, end in (
            (dict(PUT=[pressed]), None),
            (dict(DELETE=[press, press]), KeyboardInterrupt),
            (dict(DELETE=[press]), useless),
            (dict(PUT=[gone]), None),
        ):
            service = Service()
            service.offers, service.trouble = [OFFER, dict(OFFER, id=9, machine_id=2)], trouble
            with mock.patch.object(vast, "reach", side_effect=end):
                self.assertEqual(self.render(service)[1]["error"], "KeyboardInterrupt")
            self.assertEqual(service.running, [])
            self.assertEqual(sum(method == "PUT" for method, *_ in service.asked), 1)

    def test_a_closed_window_does_not_stop_the_tool(self):
        mock.patch.stopall()
        broken = mock.Mock()
        broken.write.side_effect = BrokenPipeError
        with redirect_stderr(broken):
            vast.log("ending rental 41")
        with redirect_stderr(io.StringIO()) as shown:
            vast.log("\x1b]0;title\x07 1/2")  # A foreign computer gets no control over the terminal.
        self.assertEqual(shown.getvalue(), "]0;title 1/2\n")

    def test_a_rental_that_cannot_end_itself_goes_back(self):
        service, shell = Service(), mock.Mock()
        shell.run.side_effect = lambda command, **_: "" if command == vast.ARMED else "yes"
        with mock.patch.object(vast, "reach", return_value=shell):
            self.assertEqual(self.render(service)[0], 3)
        self.assertEqual(service.running, [])
        self.assertFalse(any("job.sh" in call.args[0] for call in shell.run.call_args_list))

    def test_a_failed_render_still_copies_the_results(self):
        service, shell = Service(), mock.Mock()
        shell.run.side_effect = lambda command, **_: (
            "1\nboom\n" if command == vast.PROGRESS.format("/work") else at_once(command)
        )
        shell.fetch.side_effect = [RuntimeError("connection lost"), None]
        with mock.patch.object(vast, "reach", return_value=shell):
            self.assertIn("the render failed (1)", self.render(service)[1]["message"])
        self.assertEqual(shell.fetch.call_count, 2)
        asked = [call.args[0] for call in shell.run.call_args_list]
        self.assertEqual(asked.count(vast.gather(["."])), 2)  # Without it the frames would stay behind.
        self.assertEqual(service.running, [])

    def test_only_a_card_that_is_gone_or_silent_is_given_up(self):
        card, action = mock.Mock(), mock.Mock()
        end = vast.time.time() + 3600
        # This computer was offline for a while: the card goes on, so there is no reason to give it up.
        card.instance.side_effect = lost
        action.side_effect = [RuntimeError("lost")] * 30 + ["back"]
        self.assertEqual(vast.persist(card, 41, end, action), "back")
        for there, tries in ((dict(id=41), 4), (None, 1)):
            card.instance.side_effect, card.instance.return_value = None, there
            action = mock.Mock(side_effect=RuntimeError("lost"))
            with self.assertRaises(RuntimeError):
                vast.persist(card, 41, end, action, most=3)
            self.assertEqual(action.call_count, tries)

    def test_reach_survives_a_bad_connection_but_not_a_bad_key(self):
        card, end = mock.Mock(), vast.time.time() + 3600
        running = dict(actual_status="running", ssh_host="proxy", ssh_port=5)
        card.instance.side_effect = [URLError("no route"), dict(actual_status="loading"), running]
        with mock.patch.object(vast.Shell, "run", return_value=""):
            shell = vast.reach(card, 41, "ssh-ed25519 AAAA", Path("key"), Path("known"), end)
        self.assertIn("root@proxy", shell.base)
        card.call.assert_called_once()
        card.instance.side_effect = None
        card.instance.return_value = running
        with (
            mock.patch.object(vast.Shell, "run", side_effect=RuntimeError("Permission denied (publickey)")),
            self.assertRaisesRegex(RuntimeError, "passphrase") as caught,
        ):
            vast.reach(card, 41, "ssh-ed25519 AAAA", Path("key"), Path("known"), end)
        self.assertNotIsInstance(caught.exception, vast.Unusable)  # No other card gets rented for that.

    def test_nothing_takes_longer_than_the_budget(self):
        shell = vast.Shell("host", 22, Path("key"), Path("known"), vast.time.time() + 5)
        with mock.patch.object(vast.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout=b"")
            shell.run("true")
            self.assertLessEqual(run.call_args.kwargs["timeout"], 5)
            shell.until = vast.time.time() - 1
            with self.assertRaisesRegex(RuntimeError, "used up"):
                shell.run("true")
            run.assert_called_once()

    @unittest.skipIf(os.name == "nt", "needs bash")
    def test_finished_frames_come_back(self):
        """A stand-in for the studio draws two frames and then goes on for ever, fails, or was only asked for these."""
        ends = dict(
            budget=("sleep 60", False, ["000001.png", "000002.png"]),
            failure=("exit 1", False, ["000001.png", "000002.png"]),
            selection=("true", False, ["000001.png", "000002.png"]),
            film=('mkdir -p "$out"; touch "$out/film.mp4"', False, []),
            frames=('mkdir -p "$out"; touch "$out/film.mp4"', True, ["000001.png", "000002.png"]),
        )
        for name, (end, frames, expected) in ends.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                self.root = Path(folder)
                studio = Path(folder, "studio.sh")
                studio.write_text(
                    '#!/bin/bash\n[ "$2" = render ] || exit 0\n'
                    "while [ $# -gt 0 ]; do case $1 in --cache) cache=$2;; --out) out=$2;; esac; shift; done\n"
                    'mkdir -p "$cache/frames/key"; cd "$cache/frames/key"\n'
                    f"touch 000001.png 000002.png .pending-3; echo drawn >&2\n{end}\n"
                )
                studio.chmod(0o755)
                Path(folder, "studio").mkdir()
                script = vast.job(["my film"], [], frames).replace(vast.PYTHON, str(studio))
                Path(folder, "job.sh").write_text(script.replace("/work/", f"{folder}/"))
                self.start()
                for _ in range(100):
                    if self.ask() != "\n" and (name == "budget" or not self.ask().startswith("\n")):
                        break
                    wait(0.1)
                gather = vast.gather(["my film"]).replace("/work", folder)
                for _ in range(2):  # Again after a lost connection: that changes nothing.
                    subprocess.run(["bash", "-c", gather], check=True, timeout=30)
                shell = vast.Shell("host", 22, Path("key"), Path("known"), vast.time.time() + 30)
                shell.base = ["bash", "-c"]
                with mock.patch.object(vast, "RESULTS", vast.RESULTS.replace("{0}", folder)):
                    shell.fetch(Path(folder, "back"))
                found = Path(folder, "back/my film")
                self.assertEqual(sorted(p.name for p in found.glob("frames/key/*")), expected)
                self.assertEqual((found / "render/film.mp4").exists(), name in ("film", "frames"))
                with self.assertRaises(ProcessLookupError):
                    os.killpg(int(Path(folder, "group").read_text()), 0)

    @unittest.skipIf(os.name == "nt", "needs bash")
    def test_a_job_that_vanished_is_an_error(self):
        (self.root / "job.sh").write_text("sleep 60")
        self.start()
        self.assertTrue(self.ask().startswith("\n"))
        os.killpg(int((self.root / "group").read_text()), signal.SIGKILL)
        wait(0.2)
        self.assertTrue(self.ask().startswith("gone\n"))

    def test_the_rental_ends_itself(self):
        asked = []

        class Handler(BaseHTTPRequestHandler):
            def do_DELETE(self):
                asked.append((self.path, self.headers["Authorization"]))
                self.send_response(500 if len(asked) == 1 else 200)
                self.end_headers()

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        end = self.root / "watchdog.end"
        script = vast.WATCHDOG.format(seconds=1, api=f"http://127.0.0.1:{server.server_port}")
        script = script.replace("/watchdog.end", end.as_posix()).replace(
            "time.sleep(60)", "time.sleep(0.1)"
        )
        keys = dict(CONTAINER_ID="41", CONTAINER_API_KEY="only this one")

        def run(**more):
            began = vast.time.time()
            process = subprocess.Popen(
                [sys.executable, "-c", script],
                env=os.environ | more,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            while process.poll() is None and len(asked) < 2:
                wait(0.05)
            process.kill()
            process.communicate()
            return vast.time.time() - began

        run()  # Without its key it cannot end anything, and it says so at once.
        self.assertEqual((asked, end.exists()), ([], False))
        self.assertGreaterEqual(run(**keys), 1)
        self.assertEqual(asked[:2], [("/v0/instances/41/", "Bearer only this one")] * 2)
        first = end.read_text()
        asked.clear()
        run(**keys)  # The host has restarted: the budget does not start anew.
        self.assertEqual(end.read_text(), first)

    def test_address_prefers_the_direct_port(self):
        proxy = dict(ssh_host="proxy", ssh_port=5)
        self.assertEqual(vast.address(proxy), ("proxy", 5))
        ports = {"22/tcp": [dict(HostPort="40022")]}
        self.assertEqual(
            vast.address(proxy | dict(ports=ports, public_ipaddr="1.2.3.4")), ("1.2.3.4", 40022)
        )


if __name__ == "__main__":
    unittest.main()
