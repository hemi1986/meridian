import io
import json
import math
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

CODE, CHECK = vast.CODE, vast.CHECK
OFFER = dict(id=7, gpu_name="RTX 4090", gpu_ram=24564, dph_total=0.5, machine_id=1)


class Service:
    """Stands in for the rental service; keeps what it was asked."""

    def __init__(self, stubborn=0):
        self.asked, self.running, self.stubborn, self.offers = [], [], stubborn, [OFFER]
        self.gone, self.trouble, self.user = [], {}, dict(credit=100)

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
        elif path == "/v0/users/current/":
            answer = self.user
        elif path == "/v1/instances/":
            answer = dict(instances=self.running)
        elif path.startswith("/v0/instances/"):
            answer = dict(instances=next(iter(self.running), None))
        return io.BytesIO(json.dumps(answer).encode())


def lost(*_):
    raise URLError("connection reset")


def says(text, film=1, ready=0, kb=0, frames=600, free=40_000_000, code="", others=0, left=10**9):
    """What PROGRESS answers. The frames are full HD."""
    size = f"RTX 4090 · {frames} missing / {frames} requested · (1920, 1080) × 16"
    return f"{code}\n{film} {ready} {kb} {kb + others} {free} {left}\n{size}\n{text}\n"


def at_once(command, **_):
    """A rented card that answers everything the way a good one does, and is done at once."""
    if command == vast.PROGRESS.format("/work"):
        return says("ready", code="0")
    return "yes" if "watchdog.armed" in command or command == vast.GRAPHICS else "0"


def card():
    shell = mock.Mock()
    shell.speed.return_value, shell.until = 1e6, math.inf
    shell.resume.side_effect = lambda path, there: path.stat().st_size
    return shell


class VastTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.film = self.root / "film"
        for folder in (self.film, self.film / "one"):
            (folder / "studio").mkdir(parents=True)
            (folder / "studio/scene.yaml").write_text("x")
        (self.root / "key.pub").write_text("ssh-ed25519 AAAA somebody\n")
        for patch in (
            mock.patch.dict(os.environ, VAST_API_KEY="secret", COPYFILE_DISABLE="1"),
            mock.patch.object(vast.time, "sleep"),
            mock.patch.object(vast, "log"),
            mock.patch.object(vast.shutil, "which", return_value="ssh"),
            mock.patch.object(vast, "CHECK", ""),  # The films here are no real ones.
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
        service, shell = Service(), card()
        shell.run.side_effect = at_once
        with mock.patch.object(vast, "reach", return_value=shell):
            code, result = self.render(service, "--film", "one", "--disk", "90", "--", "--height", "1080")
        self.assertEqual((code, result["ok"], result["gpu"]), (0, True, "RTX 4090"))
        shell.fetch.assert_called_once_with(self.root / "out", [])
        self.assertEqual(service.running, [])
        rent = next(body for method, _, body, _ in service.asked if method == "PUT")
        self.assertEqual(rent["env"]["NVIDIA_DRIVER_CAPABILITIES"], "all")
        self.assertIn("time.time() + 7200)", rent["onstart"])  # 1 dollar at 0.50 an hour.
        found = next(body for _, path, body, _ in service.asked if path == "/v0/bundles/")
        # Else the price leaves out the storage.
        self.assertEqual(
            (found["allocated_storage"], found["disk_space"], rent["disk"]), (90, dict(gte=90), 90)
        )
        self.assertNotIn("secret", json.dumps(rent))

    def test_a_failure_ends_the_rental_too(self):
        service = Service(stubborn=2)
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            code, result = self.render(service)
        self.assertEqual((code, result["message"]), (3, "no ssh"))
        self.assertEqual(service.running, [])
        self.assertEqual(sum(method == "DELETE" for method, *_ in service.asked), 3)

    def test_an_exhausted_budget_still_copies_the_results(self):
        service, shell = Service(), card()
        shell.run.return_value = "yes"
        with (
            mock.patch.object(vast, "reach", return_value=shell),
            mock.patch.object(vast, "follow", return_value=False),
        ):
            code, result = self.render(service)
        self.assertEqual((code, result["ok"]), (3, False))
        self.assertIn("the budget is used up", result["reason"])
        shell.fetch.assert_called_once()
        self.assertEqual(service.running, [])

    def test_a_card_without_opengl_goes_back_and_the_next_offer_comes(self):
        service, bare, good = Service(), card(), card()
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
        service, shell = Service(), card()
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
        (self.film / ".work/draft/studio").mkdir(parents=True)
        (self.film / ".work/draft/studio/scene.yaml").write_text("x")
        bad = [dict(film=film) for film in ("../elsewhere", "missing", "empty", ".work/draft")]
        for more in (*bad, dict(card=gone)):
            service = Service()
            film = ("--film", more["film"]) if "film" in more else ()
            self.assertEqual(self.render(service, *film, card=more.get("card", ("--offer", "7")))[0], 3)
            self.assertFalse(any(method == "PUT" for method, *_ in service.asked))
        service = Service()
        inside = ("--identity", str(self.film / "key"))
        (self.film / "key.pub").write_text("ssh-ed25519 AAAA")
        self.assertIn(
            "keep the SSH key", self.render(service, *inside, card=("--offer", "7"))[1]["message"]
        )
        paths = (str(self.film), "--out", str(self.root / "out"), "--budget", "1", "--offer", "7")
        with (
            mock.patch.object(vast.shutil, "which", return_value=None),
            mock.patch.object(vast.subprocess, "run", side_effect=FileNotFoundError("ssh-keygen")),
        ):
            for key in ((), ("--identity", str(self.root / "key"))):
                self.assertIn(
                    "install ssh", self.run_tool(service, "render", *paths, *key)[1]["message"]
                )
        # On a Mac this film is found under both names, on the card only under one.
        with mock.patch.object(vast, "pack", return_value={"input/One/studio/scene.yaml"}):
            self.assertIn(
                "spelling", self.render(service, "--film", "one", card=("--offer", "7"))[1]["message"]
            )
        with mock.patch.object(vast, "CHECK", "import sys; sys.exit('unknown profile')"):
            self.assertEqual(self.render(service)[1]["message"], ".: unknown profile")
        (self.root / "out").rmdir()
        (self.root / "out").write_text("in the way")
        self.assertEqual(self.render(service)[0], 3)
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
            self.assertEqual(
                {(item.uname, item.gname, item.uid, item.gid) for item in tar}, {("", "", 0, 0)}
            )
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
        (self.film / "again").symlink_to("one")
        target = io.BytesIO()
        vast.pack(target, self.film)
        target.seek(0)
        with tarfile.open(fileobj=target) as tar:
            names = tar.getnames()
        self.assertIn("input/again/studio/scene.yaml", names)
        self.assertFalse([name for name in names if ".env" in name or ".venv" in name])
        for name in ("Server.PEM", "production.env"):
            (self.film / name).write_text("KEY")
        for hidden in (".env", ".venv", ".venv/bin", "Server.PEM", "production.env"):
            (self.film / "settings").symlink_to(hidden)
            with self.subTest(hidden), self.assertRaisesRegex(ValueError, "never copied"):
                vast.pack(io.BytesIO(), self.film)
            (self.film / "settings").unlink()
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
        group = (self.root / "group").read_text()
        self.start()  # Again, for only the answer got lost.
        self.assertEqual((self.root / "group").read_text(), group)
        ask = self.ask
        self.assertTrue(ask().startswith("\n"))  # Still at work, and that is no error.
        for _ in range(50):
            if not ask().startswith("\n"):
                break
            wait(0.1)
        code, numbers, size, text = ask().split("\n", 3)
        self.assertEqual((code, numbers.split()[:4], size, text), ("1", ["0"] * 4, "", "drawn\n"))

    @unittest.skipIf(os.name == "nt", "needs sh")
    def test_the_card_counts_the_frames_of_the_film_at_work(self):
        for name in (
            "out/one/render/film.mp4",
            "cache/one/frames/k/000001.png",
            "cache/two films/frames/k/000001.png",
        ):
            (self.root / name).parent.mkdir(parents=True)
            (self.root / name).write_bytes(b"x" * 9000)
        frames = self.root / "cache/two films/frames/k"
        for name in ("000002.png", "000002.json", ".pending-3.png"):
            (frames / name).write_bytes(b"x" * 9000)
        said = "film one\nRTX · 9 missing / 9 requested · (64, 36) × 1\nfilm two films\n"
        (self.root / "log").write_text(said, encoding="utf-8")
        _, numbers, size, text = self.ask().split("\n", 3)
        film, ready, own, there, free, left = map(int, numbers.split())
        self.assertEqual((film, ready, size, text), (2, 2, "", "film two films\n"))
        self.assertGreaterEqual(own, 4 * 8)
        self.assertGreaterEqual(there, own + 2 * 8)
        self.assertGreater(free, 0)
        self.assertGreater(left, 1e9)  # Nothing ends itself here.
        (self.root / "log").write_text(
            said + "RTX · 8 missing / 9 requested · (32, 18) × 1\n24/8\n", encoding="utf-8"
        )
        self.assertRegex(self.ask(), r"\n.*/ 9 requested · \(32, 18\) × 1\n24/8\n$")

    def follow(self, answers, budget=60, speed=1e6, keep=False, encode=0.2):
        """Each poll takes a minute here; tells what came out, after how many of them and what the user read."""
        shell, now, start = mock.Mock(), [0], vast.time.time()

        def ask(*_, **__):
            now[0] += 60 if shell.checked else 0  # In doubt it asks once more at once.
            shell.checked = True
            return answers(now[0] // 60)

        shell.run.side_effect, shell.until = ask, start + budget * 60
        shell.renew.side_effect = lambda asked, left: vast.Shell.renew(shell, asked, left)
        shell.speed.side_effect = lambda: speed(now[0] // 60) if callable(speed) else speed
        with (
            mock.patch.object(vast.time, "time", side_effect=lambda: start + now[0]),
            mock.patch.object(vast, "log") as log,
        ):
            done = vast.follow(mock.Mock(), 41, shell, keep, encode)
        return done, now[0] // 60, " ".join(call.args[0] for call in log.call_args_list)

    def drawn(self, frames, each=1, size=10_000, until=math.inf, **more):
        """A frame every `each` minutes, the first after ten more. `until`: then the film is ready."""

        def answers(n):
            ready = min(frames, max(0, n - 10) // each)
            return says(
                f"frame {ready}", 1, ready, ready * size, frames, code="0" if n >= until else "", **more
            )

        return answers

    def test_follow_waits_for_the_end(self):
        done, polls, said = self.follow(self.drawn(43, until=54))
        self.assertEqual((done, polls), (True, 54))
        self.assertNotIn("the budget ends before", said)
        # Without any progress it waits as long as the results leave time.
        self.assertEqual(self.follow(lambda n: says("bake"))[:2], (False, 56))

    def test_a_slow_connection_stops_the_render_in_time(self):
        def saved(ready, polls, speed):
            return (60 - polls) * 60 >= ready * 10_000 * 1024 / speed

        # 10 MB a minute at 100 kB a second: what an hour can draw takes more than another hour to copy.
        done, polls, said = self.follow(self.drawn(600), speed=1e5)
        self.assertFalse(done)
        self.assertIn("the budget ends before", said)
        self.assertTrue(saved(polls - 10, polls, 1e5))
        self.assertGreater(polls, 25)
        # On a fast one the last minutes are enough.
        self.assertEqual(self.follow(self.drawn(600), speed=1e8)[1], 56)
        # A film that will be ready in time goes on, for nobody has to copy its frames ...
        answers = self.drawn(40, until=52)
        self.assertEqual(self.follow(answers, speed=1e5)[:2], (True, 52))
        # ... unless they are what was asked for.
        self.assertLess(self.follow(answers, speed=1e5, keep=True)[1], 35)

    def test_frames_that_take_long_get_time_to_be_copied_too(self):
        # One frame in 20 minutes: before the second one nobody knows how long the film will take.
        self.assertEqual(self.follow(self.drawn(600, each=20, size=100_000), speed=1e5)[1], 40)

    def test_the_encoding_counts_too(self):
        # 40 frames are drawn after 50 minutes. At 5 seconds for a million pixels they take 7 more to encode ...
        self.assertLess(self.follow(self.drawn(40), speed=2e5, encode=5)[1], 36)
        # ... and at half a second only one.
        self.assertEqual(self.follow(self.drawn(40, until=54), speed=2e5, encode=0.5)[:2], (True, 54))

    def test_every_film_has_a_pace_of_its_own(self):
        def answers(n):
            if n < 20:  # A slow film, and then one that draws ten frames a minute.
                return says("one", 1, n // 5, n, 4)
            return says("two", 2, (n - 20) * 10, (n - 20) * 100_000, 300, code="0" if n > 52 else "")

        done, polls, said = self.follow(answers, speed=1e6)
        self.assertEqual((done, polls), (True, 53))
        self.assertNotIn("the budget ends before", said)

    def test_a_slow_start_is_no_reason_to_worry_the_user(self):
        def answers(n):
            ready = n if n < 3 else min(250, n * 20 - 38)
            return says("draws", 1, ready, ready, 250, code="0" if n > 20 else "")

        done, _, said = self.follow(answers)
        self.assertTrue(done)
        self.assertNotIn("the budget ends before", said)

    def test_a_film_too_big_for_the_disk_ends_early(self):
        with self.assertRaisesRegex(RuntimeError, "--disk 97 at least"):
            self.follow(self.drawn(600, size=100_000, free=30_000_000))
        self.assertTrue(self.follow(self.drawn(40, size=100_000, free=30_000_000, until=52))[0])
        # The frames alone would fit, but the film needs its place as well.
        with self.assertRaisesRegex(RuntimeError, "does not fit"):
            self.follow(self.drawn(80, size=100_000, free=8_000_000), budget=120)
        answers = self.drawn(80, size=100_000, free=8_000_000, until=92)
        self.assertTrue(self.follow(answers, budget=120, encode=0)[0])
        # Once much is paid for, it is worth a try.
        answers, tight = self.drawn(40, until=52), self.drawn(40, until=52, free=10_000)
        self.assertTrue(self.follow(lambda n: (answers if n < 30 else tight)(n))[0])

    def test_the_clock_of_the_card_decides(self):
        # The one here stood still for half an hour while the computer slept.
        self.assertEqual(self.follow(lambda n: says("bake", left=(60 - 30 - n) * 60))[:2], (False, 26))

        # Then it is put right, and the time that seemed to be gone is there again.
        def answers(n):
            return self.drawn(600, left=(20 if n < 5 else 60 - n) * 60)(n)

        self.assertEqual(self.follow(answers, speed=1e8)[1], 56)

    def test_a_folder_too_big_for_the_disk_costs_nothing(self):
        service = Service()
        with mock.patch.object(vast, "pack", return_value={"input/studio/scene.yaml": 40e9}):
            self.assertRegex(self.render(service)[1]["message"], "needs 45 GB on the card: .* --disk 65")
        self.assertNotIn("PUT", [method for method, *_ in service.asked])

    def test_finished_films_count_in_full(self):
        # A film that will be ready after 52 minutes, on a line that takes 24 more for the ones before it.
        answers, before = (
            self.drawn(40, until=52, others=1_400_000),
            self.drawn(40, until=52, others=100_000),
        )
        self.assertLess(self.follow(answers, speed=1.2e6)[1], 38)
        self.assertEqual(self.follow(before, speed=1.2e6)[:2], (True, 52))

    def test_a_film_that_gets_late_after_all_goes_on(self):
        def draw(ready):
            return lambda n: says(f"{n}", 1, ready(n), ready(n) * 10_000, 42, code="0" if n > 57 else "")

        # It loses five minutes when there is no time left to copy its frames: only the film can save the work.
        answers = draw(lambda n: max(0, n - 10) if n < 45 else min(42, max(34, n - 15)))
        done, polls, said = self.follow(answers, speed=3e5)
        self.assertEqual((done, polls), (True, 58))
        self.assertIn("stopping now would lose frames", said)
        answers = draw(lambda n: min(41, max(0, n - 10)) if n < 57 else 42)
        self.assertEqual(self.follow(answers, speed=1e6)[:2], (True, 58))
        # Known early enough, all frames come back instead of a film that would be a close call.
        self.assertIn(self.follow(self.drawn(46, until=57), speed=3e5)[1], range(38, 42))

    def test_little_room_here_is_worth_a_word(self):
        with mock.patch.object(vast.shutil, "disk_usage", return_value=mock.Mock(free=15e9)):
            with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
                self.render(Service())
        self.assertIn(
            "only 15 GB are free here", " ".join(call.args[0] for call in vast.log.call_args_list)
        )

    def test_a_film_whose_frames_are_deleted_is_not_behind(self):
        def answers(n):
            ready = min(40, n - 1) if n < 45 else 20  # The film is there, and its frames go.
            return says(f"{n}", 1, ready, ready * 10_000, 40, code="0" if n > 48 else "")

        done, _, said = self.follow(answers, speed=2e5)
        self.assertTrue(done)
        self.assertNotIn("the budget ends before", said)

    def test_one_bad_moment_of_the_connection_does_not_stop_a_render(self):
        answers, asked = self.drawn(600), []

        def once(minute):
            asked.append(minute)
            return 1 if asked.count(12) == 1 and minute == 12 else 1e8

        self.assertEqual(self.follow(answers, speed=once)[1], 56)
        self.assertEqual(asked.count(12), 2)
        self.assertEqual(self.follow(answers, speed=lambda n: 1 if n > 11 else 1e8)[1], 12)

    def test_the_connection_gets_measured(self):
        shell, now = vast.Shell([("direct", 22), ("proxy", 23)], Path("key"), Path("known"), 1e12), [1000]
        waits = [9, 2, 3]  # A slow first connection says nothing about the speed.
        speeds = {"root@direct": 2e6, "root@proxy": 1e6}

        def run(command, **_):
            sample, speed = "urandom" in command, speeds[shell.ways[0][-1]]
            now[0] += waits.pop(0) if waits else 2
            now[0] += 5 if sample else 0
            if sample and not speed:
                shell.turn()
                raise RuntimeError("no route")
            return "x" * int(speed * 5) if sample else ""

        with (
            mock.patch.object(shell, "run", side_effect=run) as asked,
            mock.patch.object(vast.time, "time", side_effect=lambda: now[0]),
        ):
            self.assertAlmostEqual(shell.speed(), 2e6)
            shell.turn()
            self.assertAlmostEqual(shell.speed(), 1e6)
            self.assertEqual(
                asked.call_count, 8
            )  # Not each time, but as the hours go by. The faster way returns.
            now[0] += 700
            self.assertAlmostEqual(shell.speed(), 2e6)
            shell.checked, speeds["root@direct"] = 0, 0
            self.assertAlmostEqual(shell.speed(), 1e6)
            shell.checked, speeds["root@proxy"] = 0, 0
            self.assertIn(shell.speed(), (1e6, 2e6))  # No answer at all: what was known stays.

    def test_a_lost_answer_does_not_lose_the_rental(self):
        service, shell = Service(), card()
        service.trouble = dict(PUT=[lost])
        shell.run.side_effect = at_once
        with mock.patch.object(vast, "reach", return_value=shell) as reach:
            self.assertEqual(self.render(service)[0], 0)
        self.assertEqual(reach.call_args.args[1:3], (41, "ssh-ed25519 AAAA"))
        self.assertEqual(service.running, [])
        # An answer without a number does not mean that there is no rental.
        service = Service()
        service.trouble = dict(PUT=[lambda: io.BytesIO(b"")])
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            self.assertEqual(self.render(service)[1]["message"], "no ssh")
        self.assertEqual(service.running, [])
        # Nor does a list that cannot be read.
        service = Service()
        service.trouble = dict(PUT=[lambda: io.BytesIO(b"")])
        with mock.patch.object(vast.Vast, "mine", side_effect=[[], *[RuntimeError("429")] * 4]):
            self.assertIn("vast down", self.render(service)[1]["message"])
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
        # So new that the list does not show it yet, and the service refuses to end it.
        service, late = Service(), []

        def not_yet():
            late.append(service.running.pop() if service.running else None)
            raise HTTPError("", 400, "Bad Request", None, io.BytesIO(b"not ready"))

        def there():
            service.running.append(dict(id=41))
            raise HTTPError("", 400, "Bad Request", None, io.BytesIO(b"not ready"))

        service.running, service.trouble = [dict(id=41)], dict(DELETE=[not_yet, there])
        vast.Vast("secret", service).destroy(41)
        self.assertEqual((service.running, service.trouble["DELETE"]), ([], []))
        # Offline for longer than all the first attempts take: it goes on, for the rental does so too.
        service = Service()
        service.trouble = dict(DELETE=[lost] * 50)
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            self.assertEqual(self.render(service)[1]["message"], "no ssh")
        self.assertEqual(service.running, [])
        for more in (dict(), dict(until=vast.time.time() + 3600, stopped=[True])):
            with self.assertRaisesRegex(RuntimeError, "still runs and costs money"):
                service = Service(stubborn=100)
                service.running = [dict(id=41)]
                vast.Vast("secret", service).destroy(41, **more)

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

        # Right before ending: that must not skip it.
        service, real = Service(), vast.held
        hits = [KeyboardInterrupt, KeyboardInterrupt]

        def held():
            if service.running and hits:
                raise hits.pop()
            return real()

        with (
            mock.patch.object(vast, "held", side_effect=held),
            mock.patch.object(vast, "reach", side_effect=vast.Unusable("no OpenGL")),
        ):
            service.offers = [OFFER, dict(OFFER, id=9, machine_id=2)]
            self.assertEqual(self.render(service)[1]["error"], "KeyboardInterrupt")
        self.assertEqual((service.running, hits), ([], []))
        self.assertEqual(sum(method == "PUT" for method, *_ in service.asked), 1)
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
        # Nobody knows whether there is a rental: that must not get lost behind the Ctrl+C.
        service = Service()
        service.trouble = dict(PUT=[lambda: press() and lost()])
        with mock.patch.object(vast.Vast, "find", return_value=None):
            self.assertIn("vast down", self.render(service)[1]["message"])

    def test_a_closed_window_does_not_stop_the_tool(self):
        mock.patch.stopall()
        broken = mock.Mock()
        broken.write.side_effect = BrokenPipeError
        with redirect_stderr(broken):
            vast.log("ending rental 41")
        with redirect_stderr(io.StringIO()) as shown:
            vast.log("\x1b]0;title\x07 1/2")  # A foreign computer gets no control over the terminal.
        self.assertEqual(shown.getvalue(), "]0;title 1/2\n")

    @unittest.skipIf(os.name == "nt", "needs SIGHUP")
    def test_a_window_may_close_twice(self):
        for name in ("SIGHUP", "SIGINT"):
            before = signal.signal(getattr(signal, name), vast.closed)
            try:
                with self.assertRaises(KeyboardInterrupt):
                    signal.raise_signal(getattr(signal, name))
                if name == "SIGINT":
                    with self.assertRaises(KeyboardInterrupt):
                        signal.raise_signal(signal.SIGINT)
                else:
                    signal.raise_signal(signal.SIGHUP)  # Nothing happens: the frames are still copied.
            finally:
                signal.signal(getattr(signal, name), before)

    def test_a_rental_that_cannot_end_itself_goes_back(self):
        service, shell = Service(), card()
        shell.run.side_effect = lambda command, **_: "" if "watchdog.armed" in command else "yes"
        with mock.patch.object(vast, "reach", return_value=shell):
            self.assertEqual(self.render(service)[0], 3)
        self.assertEqual(service.running, [])
        self.assertFalse(any("job.sh" in call.args[0] for call in shell.run.call_args_list))

    def test_a_failed_render_still_copies_the_results(self):
        service, shell = Service(), card()
        shell.run.side_effect = lambda command, **_: (
            says("boom", code="1") if command == vast.PROGRESS.format("/work") else at_once(command)
        )
        # A connection that breaks and a file that is locked for a moment.
        shell.fetch.side_effect = [RuntimeError("connection lost"), PermissionError("in use"), None]
        with mock.patch.object(vast, "reach", return_value=shell):
            self.assertIn("the render failed (1)", self.render(service)[1]["message"])
        self.assertEqual(shell.fetch.call_count, 3)
        asked = [call.args[0] for call in shell.run.call_args_list]
        self.assertEqual(asked.count(vast.gather(["."])), 3)  # Without it the frames would stay behind.
        self.assertEqual(service.running, [])

    def test_the_first_ctrl_c_does_not_throw_away_a_finished_film(self):
        for follow, presses, copies in (
            (None, 1, 2),
            (None, 2, 2),
            (KeyboardInterrupt, 0, 1),
            (KeyboardInterrupt, 1, 1),
        ):
            service, shell = Service(), card()
            shell.run.side_effect = at_once
            shell.fetch.side_effect = [KeyboardInterrupt] * presses + [None]
            with (
                self.subTest(follow=follow, presses=presses),
                mock.patch.object(vast, "reach", return_value=shell),
                mock.patch.object(vast, "follow", side_effect=follow, return_value=True),
            ):
                self.assertEqual(self.render(service)[1]["ok"], (follow, presses) == (None, 1))
                self.assertEqual(shell.fetch.call_count, copies)
                self.assertEqual(service.running, [])

    def test_a_slow_upload_does_not_change_the_card(self):
        service, shell = Service(), card()
        shell.run.side_effect = at_once
        with mock.patch.object(vast, "reach", return_value=shell):
            self.assertEqual(self.render(service)[0], 0)
        self.assertEqual(shell.resume.call_count, 1)

    @unittest.skipIf(shutil.which("dd") is None or sys.platform != "linux", "needs dd as on the card")
    def test_an_upload_goes_on_where_it_stopped(self):
        source, there = self.root / "input", self.root / "there"
        source.write_bytes(os.urandom(300_000))
        shell, asked = vast.Shell([("host", 22)], Path("key"), Path("known"), vast.time.time() + 60), []

        def ssh(command, stdin, **more):
            asked.append(command[-1])
            return run(["sh", "-c", command[-1]], stdin=stdin, **more)

        run = subprocess.run
        with (
            mock.patch.object(vast.subprocess, "run", side_effect=ssh),
            mock.patch.object(vast, "PIECE", 120_000),
        ):
            self.assertEqual([shell.resume(source, there) for _ in range(3)], [120_000, 240_000, 300_000])
            self.assertEqual(there.read_bytes(), source.read_bytes())
            there.write_bytes(
                source.read_bytes()[:200_001]
            )  # The connection broke in the middle of a piece.
            self.assertEqual(shell.resume(source, there), 300_000)
        self.assertEqual(there.read_bytes(), source.read_bytes())
        self.assertIn("seek=200001 ", asked[-1])

    def test_an_upload_that_eats_the_budget_ends_early(self):
        # The budget pays for two hours. Sent in ten pieces, one may take a little more than five minutes.
        for each, pieces in ((900, 1), (300, 10)):
            service, shell, now, sent = Service(), card(), [vast.time.time()], []
            service.offers = [OFFER, dict(OFFER, id=9, machine_id=2)]
            shell.run.side_effect = at_once

            def resume(path, _, now=now, each=each, sent=sent):
                now[0] += each
                sent.append(path.stat().st_size / 10)
                return sum(sent) if len(sent) < 10 else path.stat().st_size

            shell.resume.side_effect = resume
            with (
                self.subTest(each),
                mock.patch.object(vast, "reach", return_value=shell),
                mock.patch.object(vast.time, "time", side_effect=lambda now=now: now[0]),
            ):
                result = self.render(service)[1]
                self.assertEqual((result["ok"], len(sent)), (pieces == 10, pieces), result)
                self.assertEqual("too much of the budget" in result.get("message", ""), pieces == 1)
                self.assertEqual(sum(method == "PUT" for method, *_ in service.asked), 1)
                self.assertEqual(service.running, [])

    def test_the_credit_has_to_last(self):
        service = Service()
        service.user = dict(credit=0.4)
        self.assertIn("$0.40 of credit", self.render(service)[1]["message"])
        self.assertNotIn("PUT", [method for method, *_ in service.asked])
        service.user = dict(credit=1.5)
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            self.assertEqual(self.render(service)[1]["message"], "no ssh")
        self.assertIn(
            "$1.50 of credit may not last", " ".join(call.args[0] for call in vast.log.call_args_list)
        )
        for more, warned in ((dict(has_billing=True), True), (dict(autobill_threshold=5), False)):
            vast.log.reset_mock()
            service.user = dict(credit=0.4, **more)
            with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
                self.assertEqual(self.render(service)[1]["message"], "no ssh")
            said = " ".join(call.args[0] for call in vast.log.call_args_list)
            self.assertEqual("$0.40 of credit may not last" in said, warned)

    def test_a_host_that_stops_before_the_budget_shortens_the_rental(self):
        service = Service()
        service.offers = [dict(OFFER, duration=3600)]
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")) as reach:
            self.render(service)
        self.assertLess(reach.call_args.args[5], vast.time.time() + 3600 + 1)
        # Too soon even for that: no reason to blame the budget, the next one is fine.
        service = Service()
        soon = [dict(OFFER, id=number, machine_id=number, duration=600) for number in range(10, 16)]
        service.offers = [*soon, dict(OFFER, id=9, machine_id=2)]
        with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
            self.assertEqual(self.render(service)[1]["message"], "no ssh")
        self.assertEqual([path for method, path, *_ in service.asked if method == "PUT"], ["/v0/asks/9/"])
        # One that lasts as long as the budget comes first. Else the reason tells what it was.
        service, shell = Service(), card()
        shell.run.return_value = "yes"
        service.offers = [dict(OFFER, duration=3600), dict(OFFER, id=9, machine_id=2, duration=9000)]
        with (
            mock.patch.object(vast, "reach", return_value=shell),
            mock.patch.object(vast, "follow", return_value=False),
        ):
            self.assertIn("the budget is used up", self.render(service)[1]["reason"])
            shutil.rmtree(self.root / "out")
            service.offers.pop()
            self.assertIn("this offer ends", self.render(service)[1]["reason"])
        rented = [path for method, path, *_ in service.asked if method == "PUT"]
        self.assertEqual(rented, ["/v0/asks/9/", "/v0/asks/7/"])
        # But it may not cost much more, and one that is too dear for the budget does not hide the others.
        for price in (0.6, 5):
            service = Service()
            service.offers = [dict(OFFER, id=9, machine_id=2, dph_total=price), dict(OFFER, duration=3600)]
            with mock.patch.object(vast, "reach", side_effect=RuntimeError("no ssh")):
                self.render(service)
            rented = [path for method, path, *_ in service.asked if method == "PUT"]
            self.assertEqual(rented, ["/v0/asks/7/"])
        service.offers.pop()
        self.assertEqual(
            self.render(service)[1]["message"], "the budget is too small for this graphics card"
        )

    def test_the_options_tell_what_there_will_be_to_copy(self):
        for options, keep, encode in (
            (["--height", "1080", "--shutter", "180"], False, vast.ENCODE),
            (["--hdr"], False, vast.ENCODE * 3),
            (["--frames", "0:3"], True, 0),
            (["--frame=0:3"], True, 0),  # Shortened, as the studio allows it.
            (["--shot", "one"], True, 0),
        ):
            shell = card()
            shell.run.return_value = "yes"
            with (
                self.subTest(options),
                mock.patch.object(vast, "reach", return_value=shell),
                mock.patch.object(vast, "follow", return_value=True) as follow,
            ):
                self.render(Service(), "--", *options)
                self.assertEqual(follow.call_args.args[3:], (keep, encode))

    def test_setting_up_takes_a_second_try_and_then_the_next_card(self):
        service, shaky, good = Service(), card(), card()
        service.offers = [OFFER, dict(OFFER, id=9, machine_id=2)]
        misses = [RuntimeError("connection reset")]

        def once(command, **_):
            if command == vast.INSTALL and misses:
                raise misses.pop()
            return at_once(command)

        shaky.run.side_effect, good.run.side_effect = once, at_once
        with mock.patch.object(vast, "reach", return_value=shaky):
            self.assertEqual(self.render(service)[0], 0)
        self.assertEqual(sum(method == "PUT" for method, *_ in service.asked), 1)
        (self.root / "out").rmdir()
        shaky.resume.side_effect = RuntimeError("no space left over there")
        with mock.patch.object(vast, "reach", side_effect=[shaky, good]):
            self.assertEqual(self.render(service)[0], 0)
        self.assertEqual(sum(method == "PUT" for method, *_ in service.asked), 3)
        self.assertEqual(service.running, [])

    def test_the_key_never_shows(self):
        with mock.patch.dict(os.environ, VAST_API_KEY="secret\r\n"):
            service = Service()
            self.assertEqual(self.run_tool(service, "offers", "--json")[0], 0)
            self.assertEqual(service.asked[0][3], "Bearer secret")
        for key in ("sec\rret", "se cret", "sécret"):
            with mock.patch.dict(os.environ, VAST_API_KEY=key):
                code, result = self.run_tool(vast.urlopen, "offers", "--json")
            self.assertEqual(code, 3)
            self.assertIn("characters that no key has", result["message"])
            self.assertNotIn("ret", result["message"])
        # Whatever the settings of the user say, a stranger's computer gets no environment variable.
        shell = vast.Shell([("host", 22)], Path("key"), Path("known"), 0)
        self.assertEqual(shell.base[1:3], ["-F", "none"])

    def test_the_studio_checks_film_and_options_before_the_rental(self):
        with mock.patch.object(vast, "CHECK", CHECK.replace("sys.exit()", "sys.exit('no packages')")):
            try:
                vast.check(
                    vast.HOME, ["projects/orbital"], ["--profile", "draft", "--frames", "0:3", "--json"]
                )
            except ValueError as exc:
                if "no packages" in str(exc):
                    self.skipTest("needs the packages of the studio")
                raise
            for options in (
                ["--profile", "mastr"],
                ["--heigth", "1080"],
                ["--height", "1081"],
                ["--frames", "x"],
            ):
                with self.subTest(options), self.assertRaisesRegex(ValueError, "projects/orbital: "):
                    vast.check(vast.HOME, ["projects/orbital"], options)

    def test_films_have_the_same_name_on_the_card(self):
        for film in ("./one", str(self.film / "one"), os.path.join("one", "")):
            service, shell = Service(), card()
            shell.run.side_effect = at_once
            with (
                self.subTest(film),
                mock.patch.object(vast, "reach", return_value=shell),
                mock.patch.object(vast, "job", return_value="") as job,
            ):
                self.assertEqual(self.render(service, "--film", film)[0], 0)
                self.assertEqual(job.call_args.args[0], ["one"])
            shutil.rmtree(self.root / "out")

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
        # An odd answer of the service is no reason to give up at once.
        card.instance.side_effect, action = (
            RuntimeError("403"),
            mock.Mock(side_effect=[RuntimeError("lost")] * 3 + ["back"]),
        )
        self.assertEqual(vast.persist(card, 41, end, action, most=3), "back")
        card.instance.side_effect = None
        # A shaky connection that brings a file each time is not silent.
        card.instance.return_value, got = dict(id=41), []

        def copy():
            got.append("frame")
            if len(got) < 30:
                raise RuntimeError("lost")

        vast.persist(card, 41, end, copy, most=3, got=got)
        self.assertEqual(len(got), 30)

    def test_reach_survives_a_bad_connection_but_not_a_bad_key(self):
        card, end = mock.Mock(), vast.time.time() + 3600
        running = dict(actual_status="running", ssh_host="proxy", ssh_port=5)
        early = RuntimeError("Vast.ai says 404")  # Not every server there knows a new rental at once.
        card.instance.side_effect = [URLError("no route"), early, dict(actual_status="loading"), running]
        with mock.patch.object(vast.Shell, "run", return_value=""):
            shell = vast.reach(card, 41, "ssh-ed25519 AAAA", Path("key"), Path("known"), end)
        self.assertIn("root@proxy", shell.ways[0])
        card.call.assert_called_once()
        # Its own port is blocked and the answer to the key got lost: the way through Vast.ai still works.
        both = running | dict(public_ipaddr="1.2.3.4", ports={"22/tcp": [dict(HostPort="40022")]})
        card.instance.side_effect, card.call.side_effect = [both], RuntimeError("key already there")
        blocked, fine = (
            mock.Mock(returncode=255, stdout=b"", stderr=b"no route"),
            mock.Mock(returncode=0, stdout=b""),
        )
        with mock.patch.object(vast.subprocess, "run", side_effect=[blocked, fine]):
            shell = vast.reach(card, 41, "ssh-ed25519 AAAA", Path("key"), Path("known"), end)
        self.assertIn("root@proxy", shell.ways[0])
        card.instance.side_effect = None
        card.instance.return_value = running
        # Later on it may be the other way round, as in another network. A command that fails changes nothing.
        failed = mock.Mock(returncode=1, stdout=b"", stderr=b"no such file")
        with mock.patch.object(vast.subprocess, "run", side_effect=[failed, blocked, fine]) as run:
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    shell.run("true")
            shell.run("true")
        used = [call.args[0][-2] for call in run.call_args_list]
        self.assertEqual(used, ["root@proxy", "root@proxy", "root@1.2.3.4"])
        with (
            mock.patch.object(vast.Shell, "run", side_effect=RuntimeError("Permission denied (publickey)")),
            self.assertRaisesRegex(RuntimeError, "passphrase") as caught,
        ):
            vast.reach(card, 41, "ssh-ed25519 AAAA", Path("key"), Path("known"), end)
        self.assertNotIsInstance(caught.exception, vast.Unusable)  # No other card gets rented for that.

    def test_nothing_waits_much_longer_than_the_budget(self):
        shell = vast.Shell([("host", 22)], Path("key"), Path("known"), vast.time.time() + 100)
        with mock.patch.object(vast.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout=b"")
            for left in (100, -1000):  # The clock here may be wrong, so the card is asked all the same.
                shell.until = vast.time.time() + left
                shell.run("true")
                self.assertAlmostEqual(run.call_args.kwargs["timeout"], max(60, left), delta=2)

    def test_a_clock_put_right_does_not_lose_the_frames(self):
        service, shell = Service(), card()
        shell.run.side_effect, shell.fetch.side_effect = at_once, [RuntimeError("connection reset"), None]
        shell.until, later = (
            0,
            vast.time.time() + 9000,
        )  # As if the budget were gone. The card knows better.
        shell.renew.side_effect = lambda *_: setattr(shell, "until", later)
        with (
            mock.patch.object(vast, "reach", return_value=shell),
            mock.patch.object(vast, "follow", return_value=False),
            mock.patch.object(vast, "give_back", return_value=False) as back,
        ):
            self.render(service)
        self.assertEqual((shell.fetch.call_count, back.call_args.args[2]), (2, later))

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
                    if "drawn" in self.ask() and (name == "budget" or not self.ask().startswith("\n")):
                        break
                    wait(0.1)
                gather = vast.gather(["my film"]).replace("/work", folder)
                for _ in range(2):  # Again after a lost connection: that changes nothing.
                    said = subprocess.run(
                        ["bash", "-c", gather], capture_output=True, check=True, timeout=30
                    )
                    self.assertGreater(int(said.stdout), 0)  # The time that is left
                shell = vast.Shell([("host", 22)], Path("key"), Path("known"), vast.time.time() + 30)
                shell.base, shell.ways, got = ["bash", "-c"], [[]], []
                with mock.patch.object(vast, "RESULTS", vast.RESULTS.replace("{0}", folder)):
                    shell.fetch(Path(folder, "back"), got)
                    self.assertEqual(len(got), len(set(got)))
                    if expected:  # Only what is missing comes again.
                        (lost,) = [name for name in got if name.endswith("000002.png")]
                        shell.fetch(Path(folder, "again"), [name for name in got if name != lost])
                        self.assertEqual(
                            [p.name for p in Path(folder, "again").rglob("*.*")], ["000002.png"]
                        )
                found = Path(folder, "back/my film")
                self.assertEqual(sorted(p.name for p in found.glob("frames/key/*")), expected)
                self.assertEqual((found / "render/film.mp4").exists(), name in ("film", "frames"))
                with self.assertRaises(ProcessLookupError):
                    os.killpg(int(Path(folder, "group").read_text()), 0)

    @unittest.skipIf(os.name == "nt", "needs bash")
    def test_copying_ends_with_the_budget(self):
        (self.root / "out").mkdir()
        (self.root / "out/film.mp4").write_text("x")
        results = vast.RESULTS.replace("{0}", str(self.root))
        for stays in (results + "; exec sleep 60", "exec sleep 60"):
            began = vast.time.time()
            shell = vast.Shell([("host", 22)], Path("key"), Path("known"), began + 1)
            shell.base, shell.ways = ["bash", "-c"], [[]]
            with (
                mock.patch.object(vast, "RESULTS", stays),
                self.assertRaises((RuntimeError, tarfile.TarError)),
            ):
                shell.ways.append(["other way"])
                shell.fetch(self.root / "back", [])
            self.assertEqual(shell.ways[0], ["other way"])
            self.assertLess(vast.time.time() - began, 10)
        self.assertTrue((self.root / "back/film.mp4").exists())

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
            def answer(self):
                asked.append((self.command, self.path, self.headers["Authorization"]))
                self.send_response(403 if "wrong" in asked[-1][2] else 500 if len(asked) == 2 else 200)
                self.end_headers()

            do_GET = do_DELETE = answer

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        end, armed = self.root / "watchdog.end", self.root / "watchdog.armed"

        def run(count, seconds=1, key="only this one"):
            api = f"http://127.0.0.1:{server.server_port}"
            script = vast.WATCHDOG.format(seconds=seconds, api=api)
            script = script.replace("/watchdog", (self.root / "watchdog").as_posix())
            script = script.replace("else 60)", "else 0.1)").replace("sleep(5 ", "sleep(0.1 ")
            keys = dict(CONTAINER_ID="41", CONTAINER_API_KEY=key) if key else {}
            began = vast.time.time()
            command, quiet = [sys.executable, "-c", script], subprocess.DEVNULL
            process = subprocess.Popen(command, env=os.environ | keys, stdout=quiet, stderr=quiet)
            while process.poll() is None and len(asked) < count:
                wait(0.05)
            process.kill()
            process.wait()
            return vast.time.time() - began

        run(1, key=None)  # Without its key it cannot end anything, and it says so at once.
        run(3, seconds=60, key="wrong")
        self.assertEqual({method for method, *_ in asked}, {"GET"})
        self.assertFalse(armed.exists())
        for file in (end, armed):
            file.unlink(missing_ok=True)
        asked.clear()
        self.assertGreaterEqual(run(3), 1)
        self.assertEqual([method for method, *_ in asked[:3]], ["GET", "DELETE", "DELETE"])
        self.assertEqual(asked[0][1:], ("/v0/instances/41/", "Bearer only this one"))
        self.assertTrue(armed.exists())
        first = end.read_text()
        asked.clear()
        run(1)  # The host has restarted: the budget does not start anew.
        self.assertEqual((end.read_text(), asked[0][0]), (first, "DELETE"))
        end.unlink()
        asked.clear()
        run(1, seconds=60)
        # The tool tells what is really left, by the clock of the card.
        files = (self.root / "watchdog").as_posix()
        (self.root / "watchdog.pid").write_text(str(os.getpid()))
        if os.name != "nt":
            command = vast.ARMED.format(1).replace("/watchdog", files)
            done = subprocess.run(["sh", "-c", command], capture_output=True, text=True, timeout=5)
            self.assertEqual(done.stdout, "yes\n")
            self.assertLess(float(end.read_text()), vast.time.time() + 2)
            # A clock here that is behind must not make the rental longer.
            longer = vast.ARMED.format(9999).replace("/watchdog", files)
            subprocess.run(["sh", "-c", longer], capture_output=True, timeout=5, check=True)
            self.assertLess(float(end.read_text()), vast.time.time() + 2)
            asked.clear()
            self.assertLess(run(2, seconds=60), 10)
            self.assertIn("DELETE", [method for method, *_ in asked])

    def test_address_prefers_the_direct_port(self):
        proxy = dict(ssh_host="proxy", ssh_port=5)
        self.assertEqual(vast.addresses(proxy), [("proxy", 5)])
        ports = {"22/tcp": [dict(HostPort="40022")]}
        both = vast.addresses(proxy | dict(ports=ports, public_ipaddr="1.2.3.4"))
        self.assertEqual(both, [("1.2.3.4", 40022), ("proxy", 5)])
        self.assertEqual(vast.addresses({}), [])


if __name__ == "__main__":
    unittest.main()
