"""Render on a rented graphics card at Vast.ai: python -m tools.vast offers, then render with the card you chose.

The studio itself stays local and offline: this tool copies its code and one folder to the rented card, starts
`render` there, brings the results back and ends the rental, whatever happens. The rental also ends itself once
the budget is used up, in case this computer goes to sleep. The key comes from VAST_API_KEY and is sent to
Vast.ai only.
"""

import argparse
import json
import math
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from contextlib import contextmanager, suppress
from http.client import HTTPException
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

HOME = Path(__file__).resolve().parents[1]
API = "https://console.vast.ai/api"
# Small, with SSH and Python 3.12 in /venv/main. An image without SSH never answers.
IMAGE = "vastai/base-image:stock-ubuntu26.04-py312-2026-12-18"
PYTHON = "/venv/main/bin/python"
LABEL = "meridian-render"
CODE = ("studio.py", "requirements.txt", "meridian", "schemas")
SKIP = {".git", ".ssh", ".meridian", ".work", ".venv", "__pycache__", "node_modules"}
MAX_PRICE = 0.8  # US dollars per hour, unless --max-price says otherwise.
DISK = 40  # GB, unless --disk says otherwise. Storage costs money too, so the offers are priced with it.
TRAFFIC = 0.02  # US dollars for each GB, at most.
TRIES = 4  # Offers of the chosen card one after the other, until one can draw.
RESERVE = 300  # Seconds at the end of the budget to copy the results, more on a slow connection.
FILM = 0.1  # A film with its clips needs less than this part of what its frames need.
ENCODE = 0.2  # Seconds for each frame and million pixels. Beside an RTX 3070 it was 0.12.
PIECE = 50_000_000  # Bytes to send at a time, so that a slow upload shows early.
DEAD = {"exited", "offline", "unknown"}
PACKAGES = "libegl1 libgl1 libgles2 libopengl0 build-essential libx11-dev fonts-dejavu-core"
# A first try whose connection broke may still be at work, or have left something half done.
INSTALL = f"""dpkg --configure -a; apt-get update -qq &&
apt-get install -y -qq -o DPkg::Lock::Timeout=300 --no-install-recommends {PACKAGES}"""
UNPACK = """[ -e /unpacked ] ||
{ mkdir -p /work && tar -xzf /input.tar.gz -C /work && touch /unpacked && rm /input.tar.gz; }"""
REQUIREMENTS = f"{PYTHON} -m pip install -q --root-user-action=ignore -r /work/studio/requirements.txt"
# Some hosts install the driver for computing only. Others forget to tell EGL about it.
GRAPHICS = """ldconfig -p | grep -q libEGL_nvidia.so.0 || exit 0; echo yes
file=/usr/share/glvnd/egl_vendor.d/10_nvidia.json; mkdir -p $(dirname $file)
[ -e $file ] || echo '{"file_format_version": "1.0.0", "ICD": {"library_path": "libEGL_nvidia.so.0"}}' > $file"""
# Goes on by itself. Every output is redirected: one that stays open would keep the connection waiting for the end.
# sshd makes this shell the leader of a process group, and the job stays in it.
# Asked twice, it starts only once.
START = """cd {0} || exit 1
[ ! -s group ] || exit 0
echo $$ > group
nohup sh -c 'bash -o pipefail job.sh > log 2>&1; echo $? > done' < /dev/null > /dev/null 2>&1 &"""
# The seconds until the card ends itself, by its own clock.
LEFT = "$(($(cut -d. -f1 /watchdog.end 2>/dev/null || echo 9999999999) - $(date +%s)))"
# First the exit code, empty until the end. A job that left none, as after a restart of the host, is `gone`: waiting
# for it would use up the whole budget. Then the number of the film, its finished frames, their KB, the KB of all there
# is to copy, the KB that are free and the seconds left, then what the studio said about the size of the film, then the
# last line of the log.
PROGRESS = """cd {0} && touch log || exit 1
kill -s 0 -- -$(cat group) 2>/dev/null || [ -s done ] || echo gone > done
echo $(cat done 2>/dev/null)
films=$(sed -n 's/^film //p' log)
frames="cache/$(printf '%s\\n' "$films" | tail -n 1)/frames"
kb() {{ find "$@" -type f \\( -path 'out/*' -o -path '*/frames/*' \\) -exec du -k {{}} + 2>/dev/null |
awk '{{s += $1}} END {{print s + 0}}'; }}
echo $(printf '%s\\n' "$films" | grep -c .) $(find "$frames" -name '[0-9]*.png' 2>/dev/null | wc -l) \\
$(kb "$frames") $(kb out cache) $(df -Pk . | awk 'NR == 2 {{print $4}}') LEFT
awk '/^film / {{size = ""}} / missing .* requested / {{size = $0}} {{last = $0}}
END {{print substr(size, 1, 300); print substr(last, 1, 300)}}' log""".replace("LEFT", LEFT)
STOP = """group=$(cat {0}/group 2>/dev/null) && kill -s TERM -- -$group 2>/dev/null &&
for i in 1 2 3 4 5 6; do sleep 0.5; kill -s 0 -- -$group 2>/dev/null || break; done
[ -z "$group" ] || kill -s KILL -- -$group 2>/dev/null"""
# The films first: should the time run out, only single frames are missing. What has arrived already is on the input.
RESULTS = """cd {0}/out && cat > ../have &&
{{ find . -type f ! -path '*/frames/*'; find . -type f -path '*/frames/*'; }} |
grep -vxFf ../have | tar -cf - --exclude='.pending-*' -T -"""
# Meridian itself knows best whether a film and its options are right. Without its packages only the card finds out.
CHECK = """import sys
try:
    from meridian.cli import parser, profile
    from meridian.delivery import RenderJob, frame_list
    from meridian.project import Project
except ImportError:
    sys.exit()
a = parser().parse_args(["render", *(word for word in sys.argv[1:] if word != "--json")])
p = Project(a.project, a.cache)
RenderJob(p, profile(a))
frame_list(p, a.frames, a.shots)
"""
# Runs beside the rented card. The key there may only touch this one rental, and a first question shows that it works.
# The end is kept in a file: a host that restarts runs this again, but the budget does not start anew.
WATCHDOG = """import os, time, urllib.request as r
url = "{api}/v0/instances/" + os.environ["CONTAINER_ID"] + "/"
head = {{"Authorization": "Bearer " + os.environ["CONTAINER_API_KEY"]}}
if not os.path.exists("/watchdog.end"):
    open("/watchdog.end", "w").write(str(time.time() + {seconds}))
armed = False
while True:
    left = 5
    try:
        left = float(open("/watchdog.end").read()) - time.time()
        if left <= 0 or not armed:
            r.urlopen(r.Request(url, method="GET" if left > 0 else "DELETE", headers=head), timeout=30)
            armed = True
            open("/watchdog.armed", "w").write("yes")
    except Exception as e: print(e, flush=True)
    time.sleep(5 if not armed else min(60, left) if left > 0 else 60)
"""
# The card may let the key in before it starts the watchdog. Then it learns what is left of the budget: the time it
# took to start counts too. That can only be less than it thought, and from then on its own clock decides.
ARMED = """for i in $(seq 30); do
if [ -s /watchdog.armed ] && kill -s 0 $(cat /watchdog.pid); then
end=$(($(date +%s) + {0})) old=$(cut -d. -f1 /watchdog.end)
[ "$end" -ge "$old" ] || {{ echo $end > /watchdog.new && mv /watchdog.new /watchdog.end; }}
echo yes; break; fi; sleep 2; done"""
STOPS = [
    getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK") if hasattr(signal, name)
]


class Unusable(RuntimeError):
    """This card is gone, does not start or cannot draw. Another offer may."""


class Late(RuntimeError):
    """No time is left for another try."""


def log(text):
    """The window may be closed by now, and that must not keep a rental from ending. Some text comes from the card."""
    with suppress(OSError, ValueError):
        print("".join(c for c in text if c.isprintable() or c == "\n"), file=sys.stderr, flush=True)


@contextmanager
def held():
    """Ctrl+C has to wait: stopping here would leave a rental behind that nobody ends. Tells whether it came."""
    came = []
    before = {name: signal.getsignal(name) for name in STOPS}
    before = {name: handler for name, handler in before.items() if handler not in (None, signal.SIG_IGN)}
    for name in before:
        signal.signal(name, lambda *_: came.append(True))
    try:
        yield came
    finally:
        for name, handler in before.items():
            signal.signal(name, handler)


def closed(number, _):
    """A window that closes may say so twice. Only a second Ctrl+C means that the frames are not wanted."""
    if number != signal.SIGINT:
        signal.signal(number, signal.SIG_IGN)
    raise KeyboardInterrupt


class Vast:
    def __init__(self, key, send=urlopen):
        self.key, self.send = key, send

    def call(self, method, path, body=None):
        head = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        data = None if body is None else json.dumps(body).encode()
        said = f"Vast.ai {method} {path}"
        try:
            with self.send(Request(API + path, data, head, method=method), timeout=60) as answer:
                found = json.loads(answer.read() or "{}")
            if not isinstance(found, dict):
                raise ValueError("an answer of another kind")
            return found
        except HTTPError as exc:
            text = ""
            with suppress(OSError, HTTPException):
                text = exc.read(300).decode(errors="replace")
            # The list may still show an offer that nobody can rent any more.
            if method == "PUT" and (exc.code in (404, 410) or "no_such_ask" in text):
                kind = Unusable
            else:
                # Busy or broken over there: worth another try, and the request may have worked all the same.
                kind = ConnectionError if exc.code == 429 or exc.code >= 500 else RuntimeError
            raise kind(f"{said}: {exc.code} {text}")
        except (HTTPException, ValueError) as exc:
            raise ConnectionError(f"{said}: {exc}")

    def offers(self, gpu=None, max_price=None, min_vram=8, country=None, disk=DISK, only=None):
        """The cheapest first. A chosen offer is asked for by its number alone: the list changes with every call."""
        if only is not None:
            wanted = dict(ask_contract_id=dict(eq=only))
            wanted |= dict(dph_total=dict(lte=max_price)) if max_price else {}
        else:
            wanted = dict(dph_total=dict(lte=max_price or MAX_PRICE), gpu_ram=dict(gte=min_vram * 1000))
            wanted |= dict(gpu_name={"in": gpu}) if gpu else {}
            wanted |= dict(geolocation={"in": country}) if country else {}
        return self.call(
            "POST",
            "/v0/bundles/",
            dict(
                limit=200,
                type="ondemand",
                verified=dict(eq=True),
                rentable=dict(eq=True),
                rented=dict(eq=False),
                num_gpus=dict(eq=1),
                cpu_cores_effective=dict(gte=8),
                disk_space=dict(gte=disk),
                allocated_storage=disk,
                inet_down=dict(gte=300),
                inet_up=dict(gte=100),
                inet_up_cost=dict(lte=TRAFFIC),
                inet_down_cost=dict(lte=TRAFFIC),
                reliability=dict(gt=0.98),
                direct_port_count=dict(gte=1),
                order=[["dph_total", "asc"]],
                **wanted,
            ),
        ).get("offers", [])

    def rent(self, offer, seconds, label, disk=DISK):
        script = WATCHDOG.format(seconds=int(seconds), api=API)
        start = f"nohup python3 -c {shlex.quote(script)} > /watchdog.log 2>&1 & echo $! > /watchdog.pid"
        wanted = dict(
            client_id="me",
            image=IMAGE,
            # Without `graphics` the container gets CUDA but no OpenGL driver.
            env=dict(NVIDIA_DRIVER_CAPABILITIES="all"),
            onstart=start,
            runtype="ssh_direc ssh_proxy",
            disk=disk,
            label=label,
            # Rather no rental than one that waits for its card and costs storage.
            cancel_unavail=True,
        )
        number = lost = None
        try:
            number = self.call("PUT", f"/v0/asks/{offer}/", wanted).get("new_contract")
        except OSError as exc:
            lost = exc
        if not number:
            # Only the answer is lost for sure. The label tells whether there is a rental.
            try:
                number = self.find(label)
            except OSError as exc:
                lost = exc
        if not number and lost:
            raise RuntimeError(
                f"no answer for offer {offer} and no sign of a rental ({lost}). Make sure with "
                "`python -m tools.vast down`: one that runs all the same costs money until the budget is used up"
            )
        if not number:
            raise Unusable(f"offer {offer} is gone")
        return number

    def find(self, label):
        for wait in (0, 5, 10, 20):
            time.sleep(wait)
            trouble = None
            try:
                for number in self.mine(re.escape(label)):
                    return number
            except Exception as exc:
                trouble = exc
        if trouble:
            raise ConnectionError(trouble)

    def afford(self, budget, disk):
        """Without credit Vast.ai stops a card, and the frames on it are lost."""
        user = self.call("GET", "/v0/users/current/")
        if user.get("autobill_threshold"):  # It loads more by itself.
            return
        credit = user.get("credit") or 0
        if credit < budget and not user.get(
            "has_billing"
        ):  # A card on file may help, but that is not certain.
            raise ValueError(
                f"${credit:.2f} of credit at Vast.ai is less than the budget: load more or lower it"
            )
        if credit < budget + disk * TRAFFIC:
            log(f"${credit:.2f} of credit may not last: copying costs up to ${TRAFFIC} for each GB on top")

    def mine(self, label=f"{LABEL}(-[0-9a-f]{{8}})?"):
        """The rentals of this tool, by their label."""
        return [i["id"] for i in self.instances() if re.fullmatch(label, i.get("label") or "")]

    def instances(self):
        found, after = [], ""
        while True:
            page = self.call("GET", "/v1/instances/" + (f"?after_token={quote(after)}" if after else ""))
            if "instances" not in page:
                raise ConnectionError("Vast.ai sent no list of rentals")
            found += page["instances"]
            after = page.get("next_token")
            if not after:
                return found

    def instance(self, number):
        found = self.call("GET", f"/v0/instances/{number}/").get("instances")
        return (found[0] if found else None) if isinstance(found, list) else found

    def destroy(self, number, until=0, stopped=()):
        """Asks until the rental is really over: only then it costs nothing any more. Without a connection that can
        take long, but not longer than the budget, and Ctrl+C gives up."""
        waits, clear = [2, 5, 10, 20, 40, 60], 0
        while waits or (time.time() < until and not stopped):
            trouble, sure = "still in the list", 1
            try:
                try:
                    self.call("DELETE", f"/v0/instances/{number}/")
                except (
                    RuntimeError
                ) as exc:  # It has ended itself already, or is so new that the list lags behind.
                    trouble, sure = exc, 3
                clear = clear + 1 if all(i["id"] != number for i in self.instances()) else 0
                if clear >= sure:
                    return
            except Exception as exc:  # Whatever it is, giving up would cost money.
                trouble = exc
            log(f"ending rental {number}: {trouble}")
            time.sleep(waits.pop(0) if waits else 15)
        raise RuntimeError(
            f"rental {number} still runs and costs money: end it with `python -m tools.vast down` or on cloud.vast.ai"
        )


def addresses(instance):
    """The card itself first. Where a network blocks its port, the way through Vast.ai still works."""
    ports, found = instance.get("ports"), []
    direct = ports.get("22/tcp") if isinstance(ports, dict) else None
    if direct and instance.get("public_ipaddr"):
        found.append((instance["public_ipaddr"].strip(), int(direct[0]["HostPort"])))
    if instance.get("ssh_host") and instance.get("ssh_port"):
        found.append((instance["ssh_host"], int(instance["ssh_port"])))
    return found


def left_out(path):
    """Secrets, caches and everything else that stays on this computer."""
    names = [part.lower() for part in path.parts]
    return any(name in SKIP or name.startswith(".env") or name.endswith((".env", ".pem")) for name in names)


def pack(target, root, code=HOME):
    """The studio's code and the folder; returns the names and sizes. A link that leads elsewhere is refused, and
    what is left out not looked at."""
    root = Path(root).resolve()

    def keep(item):
        item.uid = item.gid = 0
        item.uname = item.gname = ""  # Nobody over there needs the name of this account.
        return None if left_out(PurePosixPath(item.name)) else item

    def inside(item):
        if not keep(item):
            return None
        path = root.joinpath(*PurePosixPath(item.name).parts[1:])
        real, name = path.resolve(), path.relative_to(root)
        if not real.is_relative_to(root):
            raise ValueError(f"{name} leads out of the folder")
        if left_out(real.relative_to(root)):
            raise ValueError(f"{name} leads to {real.relative_to(root)}, and that is never copied")
        if path.is_symlink() and real in [folder.resolve() for folder in path.parents]:
            raise ValueError(f"{name} leads back to a folder it lies in")
        return item

    with tarfile.open(fileobj=target, mode="w|gz", dereference=True) as tar:
        for name in CODE:
            tar.add(code / name, f"studio/{name}", filter=keep)
        tar.add(root, "input", filter=inside)
        return {item.name: item.size for item in tar.getmembers()}


def places(film):
    """Where the rented card puts a film, and where the frames lie until it is done."""
    return PurePosixPath("/work/out", film), PurePosixPath("/work/cache", film)


def job(films, options, frames):
    """The script for the rented card: checks the card, renders one film after the other, stops at the first error."""
    lines = ["set -e", "cd /work/studio", "mkdir -p /work/out"]
    lines += [
        f"{PYTHON} studio.py doctor --json | tee /work/out/doctor.json",
        # `set -e` does not stop at a command negated with `!`.
        "if grep -qi llvmpipe /work/out/doctor.json; then",
        "  echo 'only LLVMpipe, no graphics card' >&2; exit 1",
        "fi",
    ]
    for film in films:
        place, cache = places(film)
        command = [PYTHON, "studio.py", "render", str(PurePosixPath("/work/input", film)), *options]
        command += ["--cache", str(cache), "--out", str(place / "render"), "--json"]
        lines += [f"echo film {shlex.quote(film)}", f"mkdir -p {shlex.quote(str(place))}"]
        lines += [f"{shlex.join(command)} | tee {shlex.quote(str(place / 'render.json'))}"]
        if not frames:
            # The film is there, so nobody needs its frames. A selection such as --frames 0:3 makes no film.
            film, single = shlex.quote(str(place / "render")), shlex.quote(str(cache / "frames"))
            lines += [f"[ ! -d {film} ] || rm -rf {single}"]
    return "\n".join(lines) + "\n"


def gather(films):
    """Stops the job and puts the frames that are left beside the films: they are paid for."""
    lines = [STOP.format("/work"), "mkdir -p /work/out"]
    for film in films:
        place, cache = (shlex.quote(str(path)) for path in places(film))
        lines += [f"[ ! -d {cache}/frames ] || {{ mkdir -p {place} && mv {cache}/frames {place}/; }}"]
    return "\n".join([*lines, f"echo {LEFT}"])


class Shell:
    def __init__(self, ways, identity, known, until):
        """Nothing here takes longer than `until`. The computer over there belongs to a stranger: without ~/.ssh/config
        it gets no SSH agent, no tunnel and no environment variable."""
        self.until = until
        self.ways = [("-p", str(port), f"root@{host}") for host, port in ways]
        self.speeds, self.checked = {}, 0
        self.base = [
            "ssh",
            "-F",
            "none",
            "-i",
            str(identity),
            "-o",
            f'UserKnownHostsFile="{known.as_posix()}"',
        ]
        for option in (
            "StrictHostKeyChecking=accept-new",
            "BatchMode=yes",
            "ConnectTimeout=15",
            "ServerAliveInterval=15",
            "ServerAliveCountMax=4",
            "LogLevel=ERROR",
            "IdentitiesOnly=yes",
        ):
            self.base += ["-o", option]

    def run(self, command, stdin=None, check=True, timeout=900):
        code = 255  # What ssh says when it is not the command that failed but the connection.
        try:
            done = subprocess.run(
                [*self.base, *self.ways[0], command],
                stdin=stdin or subprocess.DEVNULL,
                capture_output=True,
                # Even when the budget seems to be used up: the card knows better.
                timeout=min(timeout, max(60, self.until - time.time())),
            )
            code = done.returncode
        finally:
            if code == 255:
                self.turn()
        if check and code:
            raise RuntimeError(f"{command[:60]}: {done.stderr.decode(errors='replace')[-600:]}")
        return done.stdout.decode(errors="replace")

    def renew(self, asked, left):
        """The card says when it ends itself. The clock here may stand still for a while, as in a container."""
        if int(left) < 1e8:
            self.until = asked + int(left)

    def turn(self):
        """The other way to the card may work."""
        self.ways.append(self.ways.pop(0))

    def speed(self):
        """Bytes per second from the card to this computer, rather too low than too high. It changes with the hours,
        and the fastest way goes first. That a measurement fails is no reason to end a render."""
        if time.time() - self.checked > 600:
            broken = set()
            for way in list(self.ways):
                self.ways.sort(key=lambda other: other != way)
                try:
                    self.speeds[way] = self.measure()
                except (RuntimeError, OSError, subprocess.TimeoutExpired):
                    broken.add(way)
            self.ways.sort(key=lambda way: (way in broken, -self.speeds.get(way, 0)))
            self.checked = time.time()
        return self.speeds.get(self.ways[0], 1e5)

    def measure(self):
        waits = []
        for _ in range(3):
            began = time.time()
            self.run("true", timeout=60)
            waits.append(time.time() - began)
        began = time.time()
        sample = "timeout 20 sh -c 'base64 -w 0 /dev/urandom | head -c 10000000' || true"
        got = self.run(sample, timeout=120)
        return max(1, len(got)) / max(0.1, time.time() - began - min(waits))

    def send(self, path, command, timeout=900):
        with path.open("rb") as source:
            self.run(command, stdin=source, timeout=timeout)

    def resume(self, path, there):
        """Sends the next piece and tells how much has arrived by then. It goes on where a lost connection stopped, and
        what an old one still writes lands in the same place."""
        with path.open("rb") as source:
            begin = source.seek(int(self.run(f"stat -c %s {there} 2>/dev/null || echo 0")))
            place = f"of={there} oflag=seek_bytes seek={begin} conv=notrunc"
            piece = f"iflag=fullblock,count_bytes count={PIECE} bs=64K status=none"
            self.run(f"dd {place} {piece}", stdin=source, timeout=math.inf)
        return min(begin + PIECE, path.stat().st_size)

    def fetch(self, out, got):
        """The filter `data` keeps a foreign computer from writing outside the folder. `got` lists the files that have
        arrived: after a lost connection only the others follow."""
        command = [*self.base, *self.ways[0], RESULTS.format("/work")]
        pipes, said = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE), tempfile.TemporaryFile()
        with said, subprocess.Popen(command, stderr=said, **pipes) as process:
            whole = False
            end = threading.Timer(max(1, self.until - time.time()), process.kill)
            end.start()
            try:
                process.stdin.write("".join(f"{name}\n" for name in got).encode(errors="surrogateescape"))
                process.stdin.close()
                with tarfile.open(fileobj=process.stdout, mode="r|") as tar:
                    for item in tar:
                        tar.extract(item, out, filter="data")
                        got.append(item.name)
                while process.stdout.read(65536):
                    pass
                if process.wait():
                    said.seek(0)
                    raise RuntimeError(f"copying: {said.read(9999).decode(errors='replace')[-600:]}")
                whole = True
            finally:
                end.cancel()
                process.kill()
                if not whole:
                    self.turn()


def reach(vast, number, public, identity, known, until, patience=600):
    """Waits until the rented card is ready and lets the key in."""
    end, attached, denied = min(until, time.time() + patience), False, 0
    while time.time() < end:
        try:
            instance = vast.instance(number) or {}
            state = instance.get("actual_status")
            if state in DEAD:
                raise Unusable(f"the rented card is {state}: {instance.get('status_msg')}")
            if not attached:
                try:
                    vast.call("POST", f"/v0/instances/{number}/ssh/", dict(ssh_key=public))
                    attached = True
                except RuntimeError as exc:
                    # The key may be there all the same, if only an answer got lost.
                    log(f"{exc}")
        except Unusable:
            raise
        except (RuntimeError, OSError) as exc:  # A new rental may not be known everywhere yet.
            log(f"{exc}, trying again")
            time.sleep(10)
            continue
        refused, ways = False, addresses(instance) if state == "running" else []
        shell = Shell(ways, identity, known, until)
        for _ in ways:
            try:
                shell.run("true", timeout=30)
                return shell
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                refused = refused or "Permission denied" in str(exc)
        denied += refused
        # Two minutes are enough for the key. The next card would not take it either.
        if denied > 12:
            raise RuntimeError(f"the rented card refuses the key {identity}: does it need a passphrase?")
        time.sleep(10)
    raise Unusable("the rented card did not start in time")


def persist(vast, number, until, action, most=20, got=()):
    """Tries again after a lost connection. While this computer is offline the card goes on and costs the same, so
    only a card that is gone or stays silent is given up. New files in `got` show that it is not silent."""
    misses, seen = 0, len(got)
    while True:
        try:
            return action()
        except (RuntimeError, OSError, tarfile.TarError, subprocess.TimeoutExpired) as exc:
            try:
                there = vast.instance(number)
                misses += 1
            except OSError:
                there = True
            except RuntimeError:  # An odd answer says nothing about the rental.
                there, misses = True, misses + 1
            if len(got) > seen:
                misses, seen = 0, len(got)
            if time.time() + 10 > (until() if callable(until) else until):
                raise Late(f"out of time: {exc}")
            if not there or misses > most:
                raise
            log(f"{exc}, trying again")
        time.sleep(10)


def follow(vast, number, shell, keep, encode):
    """Shows the progress until the job ends; says whether the budget let it finish. A film that will not be ready in
    time stops early enough to copy its frames, however slow the connection. `keep`: they are wanted anyway.
    `encode`: seconds for each frame and million pixels, once all are drawn."""
    seen, share, film = "", 1 if keep else FILM, None

    def ask():
        asked = time.time()
        return asked, shell.run(PROGRESS.format("/work"), timeout=60), shell.speed()

    while True:
        try:
            asked, answer, speed = persist(vast, number, shell.until, ask)
        except Late:
            return False
        code, numbers, size, text = answer.split("\n", 3)
        if text != seen:
            log(text.strip())
            seen = text
        if code:
            if code != "0":
                last = shell.run("tail -c 1500 /work/log", timeout=60)
                raise RuntimeError(f"the render failed ({code}): {last}")
            return True
        now = time.time()
        current, ready, own, there, free, left = map(int, numbers.split())
        shell.renew(asked, left)
        end = shell.until
        if current != film:
            film, first, drawn, warned, past, doubt = current, None, None, False, False, False
        if ready and not first:
            first = now, ready, own  # The first frame takes much longer than the others.
        # Unknown yet: how long the film still takes, and how many KB its other frames need.
        rest, more, sure = math.inf, 0, False
        if first and (found := re.search(r" / (\d+) requested \D*(\d+), (\d+)", size)):
            frames, width, height = map(int, found.groups())
            coding = frames * width * height / 1e6 * encode
            if drawn or ready >= frames:  # Once the film is there, its frames go.
                drawn = drawn or now
                rest, sure = max(0, coding - (now - drawn)), True
            elif ready > first[1]:
                part = (frames - ready) / (ready - first[1])
                rest, more = part * (now - first[0]) + coding, part * (own - first[2])
                sure = ready - first[1] >= 10
                # The film gets encoded in one place and then copied to another.
                need = more + (own + more) * FILM * 2 * bool(encode)
                if sure and need > free and ready < frames / 4:  # Later on it is worth a try.
                    disk = math.ceil((there + need) / 1e6 * 1.2 + 10)
                    raise RuntimeError(
                        f"the film does not fit on the card, rent again with --disk {disk} at least"
                    )

        def copying(kb, least=RESERVE):
            return max(least, kb * 1024 / speed * 1.2)

        copied = now + copying(there)
        film_too = rest + copying(there - own + (own + more) * share, 60 if past else RESERVE)
        # Once there is no time left to save all frames, only the film can still save the work. That is worth a risk.
        fits = now + film_too * (0.8 if past else 1) <= end
        if sure and not fits and not warned:
            log(
                f"about {rest / 60:.0f} min to go, the budget ends before: only finished frames will come back"
            )
            warned = True
        if fits or copied <= end:
            if copied > end and not past:
                log(
                    "from here on only the finished film fits into the budget: stopping now would lose frames"
                )
            past, doubt = copied > end, False
            time.sleep(10)
        elif doubt:
            return False
        else:  # One bad moment of the connection must not stop a render.
            doubt = True
            shell.checked = 0


def key_pair(identity, folder):
    """The chosen SSH key, or a new one that nobody needs after this command."""
    if not shutil.which("ssh"):
        raise ValueError("install ssh, it is not on the PATH")
    if identity is None:
        identity = Path(folder) / "key"
        command = ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", LABEL, "-f", str(identity)]
        subprocess.run(command, stdin=subprocess.DEVNULL, check=True)
    identity = identity.expanduser()
    # Without the comment at its end, often a name or a mail address.
    return identity, " ".join(Path(f"{identity}.pub").read_text(encoding="utf-8").split()[:2])


def bring(shell, films, out, got):
    asked = time.time()
    shell.renew(asked, shell.run(gather(films), timeout=60))
    shell.fetch(out, got)


def check(root, films, options):
    with tempfile.TemporaryDirectory() as cache:
        for film in films:
            command = [sys.executable, "-c", CHECK, str(root / film), *options, "--cache", cache]
            done = subprocess.run(command, cwd=HOME, stdin=subprocess.DEVNULL, capture_output=True)
            if done.returncode:
                said = done.stderr.decode(errors="replace").strip().splitlines()
                raise ValueError(f"{film}: {said[-1] if said else 'Meridian refuses it'}")


def render(vast, a, options, identity, public):
    """What can go wrong on this computer goes wrong before the rental, while it costs nothing."""
    if a.out.exists() and any(a.out.iterdir()):
        raise ValueError("choose a new or empty folder for --out")
    root, films = a.folder.resolve(), []
    if identity.resolve().is_relative_to(root):
        raise ValueError(
            f"keep the SSH key out of {a.folder}: everything in there is copied to the rented card"
        )
    for film in a.film or ["."]:
        path = (root / film).resolve()
        if not path.is_relative_to(root) or not (path / "studio/scene.yaml").is_file():
            raise ValueError(f"{film} is no film inside {a.folder}: it needs studio/scene.yaml")
        films.append(path.relative_to(root).as_posix())
    films = list(dict.fromkeys(films))
    check(root, films, options)
    a.out.mkdir(parents=True, exist_ok=True)
    tempfile.TemporaryFile(dir=a.out).close()
    room = shutil.disk_usage(a.out).free / 1e9
    if room < a.disk:
        log(f"only {room:.0f} GB are free here: the frames of a film that does not get ready may need more")
    vast.afford(a.budget, a.disk)
    left = vast.mine()
    if left:
        log(f"still rented and costing money: {left}. `python -m tools.vast down` ends what was left over")
    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "input.tar.gz"
        with archive.open("wb") as target:
            names = pack(target, root)
        for film in films:
            if f"{PurePosixPath('input', film)}/studio/scene.yaml" not in names:
                raise ValueError(
                    f"{film} is not among the files to copy: look at its spelling and its folders"
                )
        log(f"packed {archive.stat().st_size / 1e6:.0f} MB")
        # The archive and what is in it lie there side by side, beside the packages of the studio.
        needs = math.ceil((archive.stat().st_size + sum(names.values())) / 1e9 + 5)
        if needs > a.disk:
            raise ValueError(
                f"the folder alone needs {needs} GB on the card: rent at least --disk {needs + 20}"
            )
        spent, tried = 0.0, set()
        offers = vast.offers(a.gpu, a.max_price, a.min_vram, a.country, a.disk, a.offer)
        why = "no usable offer: choose another card from `offers`"

        def price(offer):
            """A host that stops before the budget is used up may cost a film. That is worth a little more."""
            short = (offer.get("duration") or math.inf) < a.budget / offer["dph_total"] * 3600
            return offer["dph_total"] * (1.1 if short else 1)

        for offer in sorted(offers, key=price):
            if len(tried) == TRIES or offer.get("machine_id") in tried:
                continue
            if (offer.get("duration") or math.inf) < RESERVE * 3:  # Its host stops soon.
                continue
            if (a.budget - spent) / offer["dph_total"] * 3600 < RESERVE * 3:
                why = f"the {'rest of the ' if tried else ''}budget is too small for this graphics card"
                continue
            tried.add(offer.get("machine_id"))
            began = time.time()
            try:
                result = session(
                    vast, offer, a.budget - spent, public, identity, films, a, options, archive
                )
            except Unusable as exc:
                log(f"{exc}")
                spent += (time.time() - began) / 3600 * offer["dph_total"]
                continue
            # Without the traffic.
            cost = spent + (time.time() - began) / 3600 * offer["dph_total"]
            return dict(result, out=str(a.out), gpu=offer["gpu_name"], cost_usd=round(cost, 2))
    raise ValueError(why)


def cheapest(offers):
    """One offer for each kind of card."""
    kinds = {}
    for offer in offers:
        kinds.setdefault(offer["gpu_name"], offer)
    return list(kinds.values())


def table(offers):
    rows = [("offer", "graphics card", "memory", "price", "where", "reliable", "download")]
    for o in offers:
        rows.append(
            (
                str(o["id"]),
                o["gpu_name"],
                f"{o.get('gpu_ram', 0) / 1024:.0f} GB",
                f"${o['dph_total']:.3f}/h",
                o.get("geolocation") or "?",
                f"{o.get('reliability', 0) * 100:.1f} %",
                f"{o.get('inet_down', 0):.0f} Mbit/s",
            )
        )
    widths = [max(map(len, column)) for column in zip(*rows, strict=True)]
    return "\n".join(
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip()
        for row in rows
    )


def give_back(vast, number, until):
    """Ends a rental and tells whether Ctrl+C came meanwhile. Pressed just before `held`, it must not skip this."""
    pressed = False
    while True:
        try:
            with held() as stopped:
                log(f"ending rental {number}")
                vast.destroy(number, until, stopped)
                return pressed or bool(stopped)
        except KeyboardInterrupt:
            pressed = True


def upload(vast, number, shell, archive, end):
    """A slow connection of this computer would be no faster with the next card. But a budget that is nearly gone
    before the first frame is worth less than an error."""
    size, began, there = archive.stat().st_size, time.time(), 0
    while there < size:
        there = persist(vast, number, end - RESERVE, lambda: shell.resume(archive, "/input.tar.gz"))
        now = time.time()
        takes = (now - began) / there * (size - there)
        if takes:
            log(f"{there / 1e6:.0f} of {size / 1e6:.0f} MB, about {takes / 60:.0f} min to go")
        if takes > (end - now) / 2:
            raise ValueError(
                f"copying {size / 1e6:.0f} MB to the card takes too much of the budget: leave out files that the film "
                "does not need or raise --budget"
            )


def session(vast, offer, budget, public, identity, films, a, options, archive):
    """One rental from beginning to end."""
    price = offer["dph_total"]
    seconds = min(budget / price * 3600, offer.get("duration") or math.inf)
    # Not the monotonic clock: it stands still while this computer sleeps, the rental does not.
    began = time.time()
    end = began + seconds
    deadline = end - RESERVE
    number = shell = None

    def steady(action):
        """For the steps before the render: after a quarter of an hour the next card is the better choice."""
        return persist(vast, number, min(deadline, time.time() + 900), action, most=5)

    try:
        with held() as stopped:
            try:
                number = vast.rent(offer["id"], seconds, f"{LABEL}-{secrets.token_hex(4)}", a.disk)
            except Unusable:
                if not stopped:
                    raise
        if stopped:
            raise KeyboardInterrupt
        log(
            f"rented {offer['gpu_name']} for ${price:.3f}/h, at most {seconds / 60:.0f} min (rental {number})"
        )
        with tempfile.TemporaryDirectory() as folder:
            shell = reach(vast, number, public, identity, Path(folder) / "known_hosts", end)
            script = Path(folder) / "job.sh"
            script.write_bytes(job(films, options, a.frames).encode())
            try:
                if "yes" not in steady(
                    lambda: shell.run(ARMED.format(int(end - time.time())), timeout=120)
                ):
                    raise Unusable("the rental could not end itself")
                if "yes" not in steady(lambda: shell.run(GRAPHICS)):
                    raise Unusable("the rented card has no OpenGL driver")
                log(f"reached after {time.time() - began:.0f} s, copying")
                upload(vast, number, shell, archive, end)
                steady(lambda: shell.run(UNPACK))
                log("installing")
                steady(lambda: shell.run(INSTALL))
                steady(lambda: shell.run(REQUIREMENTS))
                steady(lambda: shell.send(script, "cat > /work/job.sh"))
                started = time.time()
                steady(lambda: shell.run(START.format("/work"), timeout=60))
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
                raise Unusable(f"{exc}")
            got, patient = [], True

            def copy():
                try:
                    persist(
                        vast, number, lambda: shell.until, lambda: bring(shell, films, a.out, got), got=got
                    )
                    return True
                except Late as exc:
                    log(f"{exc}")
                    return False

            try:
                # The studio takes shortened options too.
                single = any(option.startswith(("--fr", "--sho")) for option in options)
                encode = 0 if single else ENCODE * (3 if "--hd" in map(lambda o: o[:4], options) else 1)
                finished = follow(vast, number, shell, a.frames or single, encode)
                rendered = time.time() - started
            except KeyboardInterrupt:
                patient = False
                raise
            finally:
                log(f"copying the results to {a.out}")
                try:
                    whole = copy()
                except KeyboardInterrupt:
                    if not patient:
                        raise
                    log("still copying what is paid for, Ctrl+C once more gives it up")
                    whole = copy()
    finally:
        if number:
            stopped = give_back(vast, number, max(end, shell.until if shell else 0))
            used = time.time() - began
            log(f"rental {number} ended after {used / 60:.0f} min, about ${used / 3600 * price:.2f}")
            if stopped:  # Else the next card would follow one that was no use.
                raise KeyboardInterrupt
    finished = finished and whole
    why = (
        "the budget is used up" if seconds == budget / price * 3600 else "this offer ends before the budget"
    )
    more = {} if finished else dict(reason=f"{why}, the results are incomplete")
    return dict(ok=finished, render_s=round(rendered), **more)


def parser():
    p = argparse.ArgumentParser(prog="python -m tools.vast", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument(
        "--max-price", type=float, help=f"most US dollars per hour, else {MAX_PRICE} for a list"
    )
    shared.add_argument("--min-vram", type=float, default=8, help="least memory of the card in GB")
    shared.add_argument(
        "--disk", type=int, default=DISK, help=f"GB to rent for frames and films, else {DISK}"
    )
    shared.add_argument("--country", type=lambda s: s.split(","), help="only there, such as DE,NL,NO")
    cards = dict(type=lambda s: s.replace("_", " ").split(","), metavar="CARD")
    c = sub.add_parser("offers", parents=[shared], help="graphics cards to choose from, the cheapest first")
    c.add_argument(
        "--gpu", **cards, help="all offers of this card, such as RTX_4090; else one of each card"
    )
    c.add_argument("--json", action="store_true")
    c = sub.add_parser(
        "render", parents=[shared], help="render a folder; options for the studio follow after --"
    )
    c.add_argument(
        "folder", type=Path, help="everything the films need; all of it is copied to the rented card"
    )
    c.add_argument("--film", action="append", help="a project inside the folder, can be repeated")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--budget", type=float, required=True, help="most US dollars for the rental")
    card = c.add_mutually_exclusive_group(required=True)
    card.add_argument("--offer", type=int, help="exactly this offer, by its number from `offers`")
    card.add_argument("--gpu", **cards, help="the cheapest offer of this card, such as RTX_4090")
    c.add_argument("--identity", type=Path, help="SSH key, .pub beside it; else one only for this rental")
    c.add_argument("--frames", action="store_true", help="also bring back the frames of finished films")
    sub.add_parser("down", help="end rentals of this tool that were left over")
    return p


def main(argv=None, send=urlopen):
    argv = list(sys.argv[1:] if argv is None else argv)
    cut = argv.index("--") if "--" in argv else len(argv)
    a, options = parser().parse_args(argv[:cut]), argv[cut + 1 :]
    try:
        key = os.environ.get("VAST_API_KEY", "").strip()
        if not re.fullmatch("[!-~]+", key):  # Python would repeat a broken one in its message.
            raise ValueError(
                "set VAST_API_KEY" + (", this one has characters that no key has" if key else "")
            )
        vast = Vast(key, send)
        if a.command == "offers":
            found = vast.offers(a.gpu, a.max_price, a.min_vram, a.country, a.disk)
            found = found[:10] if a.gpu else cheapest(found)
            if not a.json:
                print(table(found))
                return 0
            fields = ("id", "gpu_name", "gpu_ram", "dph_total", "geolocation", "reliability", "inet_down")
            result = dict(ok=True, offers=[{f: o.get(f) for f in fields} for o in found])
        elif a.command == "down":
            found, left = vast.mine(), []
            for number in found:
                try:
                    vast.destroy(number)
                except RuntimeError as exc:
                    log(f"{exc}")
                    left.append(number)
            result = dict(ok=not left, destroyed=[n for n in found if n not in left], left=left)
        else:
            with tempfile.TemporaryDirectory() as folder:
                result = render(vast, a, options, *key_pair(a.identity, folder))
    except (KeyboardInterrupt, Exception) as exc:
        result = dict(ok=False, error=type(exc).__name__, message=str(exc))
    print(json.dumps(result))
    return 0 if result["ok"] else 3


if __name__ == "__main__":
    # Also when somebody ends this program or closes the window, the rental has to end.
    for name in STOPS:
        if signal.getsignal(name) != signal.SIG_IGN:
            signal.signal(name, closed)
    sys.exit(main())
