"""Render on a rented graphics card at Vast.ai: python -m tools.vast offers, then render with the card you chose.

The studio itself stays local and offline: this tool copies its code and one folder to the rented card, starts
`render` there, brings the results back and ends the rental, whatever happens. The rental also ends itself once
the budget is used up, in case this computer goes to sleep. The key comes from VAST_API_KEY and is sent to
Vast.ai only.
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
TRIES = 4  # Offers of the chosen card one after the other, until one can draw.
RESERVE = 300  # Seconds before the end of the budget in which only the results are copied.
DEAD = {"exited", "offline", "unknown"}
PACKAGES = "libegl1 libgl1 libgles2 libopengl0 build-essential libx11-dev fonts-dejavu-core"
# Some hosts install the driver for computing only. Others forget to tell EGL about it.
GRAPHICS = """ldconfig -p | grep -q libEGL_nvidia.so.0 || exit 0; echo yes
file=/usr/share/glvnd/egl_vendor.d/10_nvidia.json; mkdir -p $(dirname $file)
[ -e $file ] || echo '{"file_format_version": "1.0.0", "ICD": {"library_path": "libEGL_nvidia.so.0"}}' > $file"""
# Goes on by itself. Every output is redirected: one that stays open would keep the connection waiting for the end.
START = """cd {0} || exit 1
nohup sh -c 'bash -o pipefail job.sh > log 2>&1; echo $? > done' < /dev/null > /dev/null 2>&1 &"""
# First the exit code, empty until the end, then the last line of the log.
PROGRESS = """cd {0} || exit 1
echo $(cat done 2>/dev/null); tail -n 1 log | cut -c1-300"""
# Runs beside the rented card. The key there may only touch this one rental.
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
    """This card is gone, does not start or cannot draw. Another offer may."""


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
            text = exc.read(300).decode(errors="replace")
            # The list may still show an offer that nobody can rent any more.
            kind = Unusable if "no_such_ask" in text else RuntimeError
            raise kind(f"Vast.ai {method} {path}: {exc.code} {text}")
        return json.loads(text) if text else {}

    def offers(self, gpu=None, max_price=0.8, min_vram=8, country=None, only=None):
        """The cheapest first. A chosen offer is asked for by its number alone: the list changes with every call."""
        if only is not None:
            wanted = dict(ask_contract_id=dict(eq=only))
        else:
            wanted = dict(dph_total=dict(lte=max_price), gpu_ram=dict(gte=min_vram * 1000))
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
                disk_space=dict(gte=40),
                inet_down=dict(gte=300),
                inet_up=dict(gte=100),
                inet_up_cost=dict(lte=0.02),
                inet_down_cost=dict(lte=0.02),
                reliability=dict(gt=0.98),
                direct_port_count=dict(gte=1),
                order=[["dph_total", "asc"]],
                **wanted,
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
            raise RuntimeError(f"offer {offer} is gone, choose another one")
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
        """Asks until the rental is really over: only then it costs nothing any more."""
        for wait in (2, 5, 10, 20, 40, 60):
            try:
                self.call("DELETE", f"/v0/instances/{number}/")
                if all(i["id"] != number for i in self.instances()):
                    return
            except (OSError, RuntimeError) as exc:
                log(f"ending rental {number}: {exc}")
            time.sleep(wait)
        raise RuntimeError(f"rental {number} still runs and costs money: end it on cloud.vast.ai")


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
        """The filter `data` keeps a foreign computer from writing outside the folder."""
        out.mkdir(parents=True, exist_ok=True)
        with subprocess.Popen([*self.base, "tar -cf - -C /work/out ."], stdout=subprocess.PIPE) as process:
            with tarfile.open(fileobj=process.stdout, mode="r|") as tar:
                tar.extractall(out, filter="data")
        if process.returncode:
            raise RuntimeError("copying the results failed")


def reach(vast, number, public, identity, known, patience=600):
    """Waits until the rented card is ready and lets the key in."""
    end, attached = time.monotonic() + patience, False
    while time.monotonic() < end:
        instance = vast.instance(number) or {}
        state = instance.get("actual_status")
        if state in DEAD:
            raise Unusable(f"the rented card is {state}: {instance.get('status_msg')}")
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
    raise Unusable("the rented card did not start in time")


def follow(shell, deadline):
    """Shows the progress until the job ends; says whether the budget let it finish."""
    seen, misses = "", 0
    while time.monotonic() < deadline:
        try:
            code, _, text = shell.run(PROGRESS.format("/work"), timeout=60).partition("\n")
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
        if code:
            if code != "0":
                raise RuntimeError(f"the render failed: {shell.run('tail -c 1500 /work/log', timeout=60)}")
            return True
        time.sleep(10)
    return False


def key_pair(identity, folder):
    """The chosen SSH key, or a new one that nobody needs after this command."""
    if identity is None:
        identity = Path(folder) / "key"
        command = ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", LABEL, "-f", str(identity)]
        subprocess.run(command, stdin=subprocess.DEVNULL, check=True)
    identity = identity.expanduser()
    return identity, Path(f"{identity}.pub").read_text(encoding="utf-8").strip()


def render(vast, a, options, identity, public):
    if a.out.exists() and any(a.out.iterdir()):
        raise ValueError("choose a new or empty folder for --out")
    films = a.film or ["."]
    for film in films:
        if (
            not (a.folder / film).resolve().is_relative_to(a.folder.resolve())
            or not (a.folder / film).is_dir()
        ):
            raise ValueError(f"{film} is no folder inside {a.folder}")
    spent, tried = 0.0, set()
    for offer in vast.offers(a.gpu, a.max_price, a.min_vram, a.country, a.offer):
        if len(tried) == TRIES or offer.get("machine_id") in tried:
            continue
        tried.add(offer.get("machine_id"))
        began = time.monotonic()
        try:
            result = session(vast, offer, a.budget - spent, public, identity, films, a, options)
        except Unusable as exc:
            log(f"{exc}")
            spent += (time.monotonic() - began) / 3600 * offer["dph_total"]
            continue
        # Without traffic, at most $0.02 per GB.
        cost = spent + (time.monotonic() - began) / 3600 * offer["dph_total"]
        return dict(result, out=str(a.out), gpu=offer["gpu_name"], cost_usd=round(cost, 2))
    raise ValueError("no usable offer: choose another card from `offers`")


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


def session(vast, offer, budget, public, identity, films, a, options):
    """One rental from beginning to end."""
    price = offer["dph_total"]
    seconds = budget / price * 3600
    if seconds < RESERVE * 3:
        raise ValueError("the budget is too small for this graphics card")
    began = time.monotonic()
    number = vast.rent(offer["id"], seconds)
    log(f"rented {offer['gpu_name']} for ${price:.3f}/h, at most {seconds / 60:.0f} min (rental {number})")
    try:
        with tempfile.TemporaryDirectory() as folder:
            shell = reach(vast, number, public, identity, Path(folder) / "known_hosts")
            if "yes" not in shell.run(GRAPHICS):
                raise Unusable("the rented card has no OpenGL driver")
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
            try:
                shell.run(START.format("/work"), timeout=60)
                finished = follow(shell, began + seconds - RESERVE)
                rendered = time.monotonic() - started
            finally:
                log("copying the results")
                shell.fetch(a.out)
    finally:
        vast.destroy(number)
        log(f"rental {number} ended")
    more = {} if finished else dict(reason="the budget is used up, the results are incomplete")
    return dict(ok=finished, render_s=round(rendered), **more)


def parser():
    p = argparse.ArgumentParser(prog="python -m tools.vast", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--max-price", type=float, default=0.8, help="most US dollars per hour")
    shared.add_argument("--min-vram", type=float, default=8, help="least memory of the card in GB")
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
    c.add_argument("--frames", action="store_true", help="also bring back the single frames")
    sub.add_parser("down", help="end rentals of this tool that were left over")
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
            found = vast.offers(a.gpu, a.max_price, a.min_vram, a.country)
            found = found[:10] if a.gpu else cheapest(found)
            if not a.json:
                print(table(found))
                return 0
            fields = ("id", "gpu_name", "gpu_ram", "dph_total", "geolocation", "reliability", "inet_down")
            result = dict(ok=True, offers=[{f: o.get(f) for f in fields} for o in found])
        elif a.command == "down":
            found = [i["id"] for i in vast.instances() if i.get("label") == LABEL]
            for number in found:
                vast.destroy(number)
            result = dict(ok=True, destroyed=found)
        else:
            with tempfile.TemporaryDirectory() as folder:
                result = render(vast, a, options, *key_pair(a.identity, folder))
    except (KeyboardInterrupt, Exception) as exc:
        result = dict(ok=False, error=type(exc).__name__, message=str(exc))
    print(json.dumps(result))
    return 0 if result["ok"] else 3


if __name__ == "__main__":
    # Also when somebody ends this program, the rental has to end.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(main())
