"""Render on a rented graphics card at Vast.ai. Run with python -m tools.vast offers or render.

The studio itself stays local and offline: this tool copies its code and one folder to a rented machine,
starts `render` there, brings the results back and destroys the machine, whatever happens. The machine
also destroys itself once the budget is used up, in case this computer goes to sleep. The key comes from
VAST_API_KEY and is sent to Vast.ai only.
"""

import argparse
import json
import os
import shlex
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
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
SKIP = {".git", ".meridian", ".work", ".venv", "__pycache__", "node_modules"}
TRIES = 4  # Machines one after the other, until one can draw.
RESERVE = 300  # Seconds before the end of the budget in which only the results are copied.
DEAD = {"exited", "offline", "unknown"}
PACKAGES = "libegl1 libgl1 libgles2 libopengl0 build-essential libx11-dev fonts-dejavu-core"
# Some hosts install the driver for computing only. Others forget to tell EGL about it.
GRAPHICS = """ldconfig -p | grep -q libEGL_nvidia.so.0 || exit 0; echo yes
file=/usr/share/glvnd/egl_vendor.d/10_nvidia.json; mkdir -p $(dirname $file)
[ -e $file ] || echo '{"file_format_version": "1.0.0", "ICD": {"library_path": "libEGL_nvidia.so.0"}}' > $file"""
# Runs on the machine. The key there may only touch this one instance.
WATCHDOG = """import os, time, urllib.request as r
time.sleep({seconds})
url = "{api}/v0/instances/" + os.environ["CONTAINER_ID"] + "/"
head = {{"Authorization": "Bearer " + os.environ["CONTAINER_API_KEY"]}}
while True:
    try: r.urlopen(r.Request(url, method="DELETE", headers=head), timeout=30)
    except Exception as e: print(e, flush=True)
    time.sleep(60)
"""


class Unusable(RuntimeError):
    """This machine does not start or cannot draw. Another one may."""


def log(text):
    print(text, file=sys.stderr, flush=True)


class Vast:
    def __init__(self, key, send=urlopen):
        self.key, self.send = key, send

    def call(self, method, path, body=None):
        head = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        data = None if body is None else json.dumps(body).encode()
        try:
            with self.send(Request(API + path, data, head, method=method), timeout=60) as answer:
                text = answer.read()
        except HTTPError as exc:
            raise RuntimeError(
                f"Vast.ai {method} {path}: {exc.code} {exc.read(300).decode(errors='replace')}"
            )
        return json.loads(text) if text else {}

    def offers(self, gpu, max_price, country=None, only=None):
        return self.call(
            "POST",
            "/v0/bundles/",
            dict(
                limit=10,
                type="ondemand",
                verified=dict(eq=True),
                rentable=dict(eq=True),
                rented=dict(eq=False),
                num_gpus=dict(eq=1),
                gpu_name={"in": gpu},
                cpu_cores_effective=dict(gte=8),
                disk_space=dict(gte=40),
                inet_down=dict(gte=300),
                inet_up=dict(gte=100),
                inet_up_cost=dict(lte=0.02),
                inet_down_cost=dict(lte=0.02),
                reliability=dict(gt=0.98),
                direct_port_count=dict(gte=1),
                dph_total=dict(lte=max_price),
                order=[["dph_total", "asc"]],
                # The list changes from one call to the next, so a chosen offer is asked for by itself.
                **({} if country is None else dict(geolocation={"in": country})),
                **({} if only is None else dict(ask_contract_id=dict(eq=only))),
            ),
        ).get("offers", [])

    def rent(self, offer, seconds):
        script = WATCHDOG.format(seconds=int(seconds), api=API)
        start = f"nohup python3 -c {shlex.quote(script)} > /watchdog.log 2>&1 &"
        answer = self.call(
            "PUT",
            f"/v0/asks/{offer}/",
            dict(
                client_id="me",
                image=IMAGE,
                # Without `graphics` the container gets CUDA but no OpenGL driver.
                env=dict(NVIDIA_DRIVER_CAPABILITIES="all"),
                onstart=start,
                runtype="ssh_direc ssh_proxy",
                disk=40,
                label=LABEL,
            ),
        )
        if not answer.get("new_contract"):
            raise RuntimeError(f"offer {offer} gave no machine")
        return answer["new_contract"]

    def instances(self):
        found, after = [], ""
        while True:
            page = self.call("GET", "/v1/instances/" + (f"?after_token={quote(after)}" if after else ""))
            found += page["instances"]
            after = page.get("next_token")
            if not after:
                return found

    def instance(self, number):
        found = self.call("GET", f"/v0/instances/{number}/").get("instances")
        return (found[0] if found else None) if isinstance(found, list) else found

    def destroy(self, number):
        """Asks until the machine is really gone: only then it costs nothing any more."""
        for wait in (2, 5, 10, 20, 40, 60):
            try:
                self.call("DELETE", f"/v0/instances/{number}/")
                if all(i["id"] != number for i in self.instances()):
                    return
            except (OSError, RuntimeError) as exc:
                log(f"destroy {number}: {exc}")
            time.sleep(wait)
        raise RuntimeError(f"machine {number} still exists and costs money: destroy it on cloud.vast.ai")


def address(instance):
    ports = instance.get("ports")
    direct = ports.get("22/tcp") if isinstance(ports, dict) else None
    if direct and instance.get("public_ipaddr"):
        return instance["public_ipaddr"].strip(), int(direct[0]["HostPort"])
    if instance.get("ssh_host") and instance.get("ssh_port"):
        return instance["ssh_host"], int(instance["ssh_port"])
    return None


def pack(target, root, code=HOME):
    """The studio's code and the folder. A link that leaves the folder is refused, nothing else follows it."""
    root = Path(root).resolve()

    def keep(item):
        parts = PurePosixPath(item.name).parts
        return None if SKIP & set(parts) or parts[-1].startswith(".env") else item

    for path in root.rglob("*"):
        if path.is_symlink() and not path.resolve().is_relative_to(root):
            raise ValueError(f"{path.relative_to(root)} leads out of the folder")
    with tarfile.open(fileobj=target, mode="w|gz", dereference=True) as tar:
        for name in CODE:
            tar.add(code / name, f"studio/{name}", filter=keep)
        tar.add(root, "input", filter=keep)


def job(films, options, frames):
    """The script for the machine: checks the card, renders one film after the other, stops at the first error."""
    lines = ["set -e", "cd /work/studio", "mkdir -p /work/out"]
    lines += [
        f"{PYTHON} studio.py doctor --json | tee /work/out/doctor.json",
        "! grep -qi llvmpipe /work/out/doctor.json",
    ]
    for film in films:
        place = PurePosixPath("/work/out", film)
        cache = PurePosixPath("/work/cache", film)
        command = [PYTHON, "studio.py", "render", str(PurePosixPath("/work/input", film)), *options]
        command += ["--cache", str(cache), "--out", str(place / "render"), "--json"]
        lines += [f"echo film {shlex.quote(film)}", f"mkdir -p {shlex.quote(str(place))}"]
        lines += [f"{shlex.join(command)} | tee {shlex.quote(str(place / 'render.json'))}"]
        if frames:
            lines += [f"cp -r {shlex.quote(str(cache / 'frames'))} {shlex.quote(str(place / 'frames'))}"]
    return "\n".join(lines) + "\n"


class Shell:
    def __init__(self, host, port, identity, known):
        self.base = ["ssh", "-p", str(port), "-o", f"UserKnownHostsFile={known}"]
        self.base += [
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=15",
        ]
        self.base += ["-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4", "-o", "LogLevel=ERROR"]
        self.base += ["-o", "IdentitiesOnly=yes", "-i", str(identity), f"root@{host}"]

    def run(self, command, stdin=None, check=True, timeout=900):
        done = subprocess.run(
            [*self.base, command], stdin=stdin or subprocess.DEVNULL, capture_output=True, timeout=timeout
        )
        if check and done.returncode:
            raise RuntimeError(f"{command[:60]}: {done.stderr.decode(errors='replace')[-600:]}")
        return done.stdout.decode(errors="replace")

    def fetch(self, out):
        """The filter `data` keeps a foreign machine from writing outside the folder."""
        out.mkdir(parents=True, exist_ok=True)
        with subprocess.Popen([*self.base, "tar -cf - -C /work/out ."], stdout=subprocess.PIPE) as process:
            with tarfile.open(fileobj=process.stdout, mode="r|") as tar:
                tar.extractall(out, filter="data")
        if process.returncode:
            raise RuntimeError("copying the results failed")


def reach(vast, number, public, identity, known, patience=600):
    """Waits until the machine runs and lets the key in."""
    end, attached = time.monotonic() + patience, False
    while time.monotonic() < end:
        instance = vast.instance(number) or {}
        state = instance.get("actual_status")
        if state in DEAD:
            raise Unusable(f"the machine is {state}: {instance.get('status_msg')}")
        if not attached:
            vast.call("POST", f"/v0/instances/{number}/ssh/", dict(ssh_key=public))
            attached = True
        where = address(instance) if state == "running" else None
        if where:
            shell = Shell(*where, identity, known)
            try:
                shell.run("true", timeout=30)
                return shell
            except (RuntimeError, subprocess.TimeoutExpired):
                pass
        time.sleep(10)
    raise Unusable("the machine did not start in time")


def follow(shell, deadline):
    """Shows the progress until the job ends; says whether the budget let it finish."""
    seen, misses = "", 0
    while time.monotonic() < deadline:
        try:
            text = shell.run("tail -n 1 /work/log | cut -c1-300; cat /work/done 2>/dev/null", timeout=60)
            misses = 0
        except (RuntimeError, subprocess.TimeoutExpired):
            misses += 1
            if misses > 10:
                raise
            time.sleep(10)
            continue
        if text != seen:
            log(text.strip())
            seen = text
        code = shell.run("cat /work/done 2>/dev/null || true", timeout=60).strip()
        if code:
            if code != "0":
                raise RuntimeError(f"the render failed: {shell.run('tail -c 1500 /work/log', timeout=60)}")
            return True
        time.sleep(10)
    return False


def render(vast, a, options):
    if a.out.exists() and any(a.out.iterdir()):
        raise ValueError("choose a new or empty folder for --out")
    identity = a.identity.expanduser()
    public = Path(f"{identity}.pub").read_text(encoding="utf-8").strip()
    films = a.film or ["."]
    for film in films:
        if (
            not (a.folder / film).resolve().is_relative_to(a.folder.resolve())
            or not (a.folder / film).is_dir()
        ):
            raise ValueError(f"{film} is no folder inside {a.folder}")
    spent, tried = 0.0, set()
    for offer in vast.offers(a.gpu, a.max_price, a.country, a.offer):
        if len(tried) == TRIES or offer.get("machine_id") in tried:
            continue
        tried.add(offer.get("machine_id"))
        began = time.monotonic()
        try:
            result = session(vast, offer, a.budget - spent, public, identity, films, a, options)
        except Unusable as exc:
            log(f"{exc}, trying another one")
            spent += (time.monotonic() - began) / 3600 * offer["dph_total"]
            continue
        # Without traffic, at most $0.02 per GB.
        cost = spent + (time.monotonic() - began) / 3600 * offer["dph_total"]
        return dict(result, out=str(a.out), gpu=offer["gpu_name"], cost_usd=round(cost, 2))
    raise ValueError("no usable offer. Try another --gpu, --country or a higher --max-price")


def session(vast, offer, budget, public, identity, films, a, options):
    """One machine from renting to destroying it."""
    price = offer["dph_total"]
    seconds = budget / price * 3600
    if seconds < RESERVE * 3:
        raise ValueError("the budget is too small for this machine")
    began = time.monotonic()
    number = vast.rent(offer["id"], seconds)
    log(f"machine {number}: {offer['gpu_name']}, ${price:.3f}/h, at most {seconds / 60:.0f} min")
    try:
        with tempfile.TemporaryDirectory() as folder:
            shell = reach(vast, number, public, identity, Path(folder) / "known_hosts")
            if "yes" not in shell.run(GRAPHICS):
                raise Unusable("the machine has no OpenGL driver")
            log(f"reached after {time.monotonic() - began:.0f} s, copying")
            archive = Path(folder) / "input.tar.gz"
            with archive.open("wb") as target:
                pack(target, a.folder)
            with archive.open("rb") as source:
                shell.run("mkdir -p /work && tar -xzf - -C /work", stdin=source, timeout=1800)
            log("installing")
            shell.run(f"apt-get update -qq && apt-get install -y -qq --no-install-recommends {PACKAGES}")
            shell.run(
                f"{PYTHON} -m pip install -q --root-user-action=ignore -r /work/studio/requirements.txt"
            )
            script = Path(folder) / "job.sh"
            script.write_bytes(job(films, options, a.frames).encode())
            with script.open("rb") as source:
                shell.run("cat > /work/job.sh", stdin=source)
            started = time.monotonic()
            shell.run(
                "cd /work && nohup bash -c 'bash -o pipefail job.sh > log 2>&1; echo $? > done' > /dev/null 2>&1 &"
            )
            try:
                finished = follow(shell, began + seconds - RESERVE)
                rendered = time.monotonic() - started
            finally:
                log("copying the results")
                shell.fetch(a.out)
    finally:
        vast.destroy(number)
        log(f"machine {number} destroyed")
    more = {} if finished else dict(reason="the budget is used up, the results are incomplete")
    return dict(ok=finished, render_s=round(rendered), **more)


def parser():
    p = argparse.ArgumentParser(prog="python -m tools.vast", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--gpu", type=lambda s: s.split(","), default=["RTX 4090", "RTX 5090"])
    shared.add_argument("--max-price", type=float, default=0.8, help="most US dollars per hour")
    shared.add_argument("--country", type=lambda s: s.split(","), help="only there, such as DE,NL,NO")
    sub.add_parser("offers", parents=[shared], help="the cheapest fitting machines")
    c = sub.add_parser(
        "render", parents=[shared], help="render a folder; options for the studio follow after --"
    )
    c.add_argument(
        "folder", type=Path, help="everything the films need; all of it is copied to the machine"
    )
    c.add_argument("--film", action="append", help="a project inside the folder, can be repeated")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--budget", type=float, required=True, help="most US dollars for the machine")
    c.add_argument("--offer", type=int, help="an id from offers, else the cheapest")
    c.add_argument(
        "--identity", type=Path, default=Path("~/.ssh/id_ed25519"), help="SSH key, .pub beside it"
    )
    c.add_argument("--frames", action="store_true", help="also bring back the single frames")
    sub.add_parser("down", help="destroy machines of this tool that were left over")
    return p


def main(argv=None, send=urlopen):
    argv = list(sys.argv[1:] if argv is None else argv)
    cut = argv.index("--") if "--" in argv else len(argv)
    a, options = parser().parse_args(argv[:cut]), argv[cut + 1 :]
    try:
        key = os.environ.get("VAST_API_KEY")
        if not key:
            raise ValueError("set VAST_API_KEY")
        vast = Vast(key, send)
        if a.command == "offers":
            fields = (
                "id",
                "gpu_name",
                "dph_total",
                "geolocation",
                "cpu_cores_effective",
                "inet_down",
                "inet_up",
            )
            result = dict(
                ok=True,
                offers=[{f: o.get(f) for f in fields} for o in vast.offers(a.gpu, a.max_price, a.country)],
            )
        elif a.command == "down":
            found = [i["id"] for i in vast.instances() if i.get("label") == LABEL]
            for number in found:
                vast.destroy(number)
            result = dict(ok=True, destroyed=found)
        else:
            result = render(vast, a, options)
    except (KeyboardInterrupt, Exception) as exc:
        result = dict(ok=False, error=type(exc).__name__, message=str(exc))
    print(json.dumps(result))
    return 0 if result["ok"] else 3


if __name__ == "__main__":
    # Also when somebody ends this program, the machine has to go.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(main())
