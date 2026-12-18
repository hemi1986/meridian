"""Manual viewer test with synthetic colour bars. No project, filesystem server or network dependency."""

import base64
import io
import re
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import imageio_ffmpeg as ff
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from meridian.screen import page_html


def fixture():
    seconds = 12
    assets = {}
    for size, path in [("640x360", "/grid.mp4"), ("360x640", "/portrait.mp4")]:
        cmd = [
            ff.get_ffmpeg_exe(),
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size={size}:rate=24:duration={seconds}",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-f",
            "mp4",
            "-movflags",
            "frag_keyframe+empty_moov",
            "-",
        ]
        assets[path] = ("video/mp4", subprocess.check_output(cmd))
    cuts = []
    for i, name in enumerate(["Ursprung", "Bewegung", "Kontakt", "Annäherung", "Rückblick"]):
        img = io.BytesIO()
        Image.new("RGB", (192, 108), ["#33373e", "#817470", "#413b36", "#5e7882", "#2a2825"][i]).save(
            img, "PNG"
        )
        cuts.append(
            dict(
                name=str(i),
                title=name,
                note="Synthetische Sequenz zur Kontrolle der Bedienelemente. Das Motiv verändert sich zwischen den Bildern.",
                poster="data:image/png;base64," + base64.b64encode(img.getvalue()).decode("ascii"),
                file="grid.mp4",
                a=48 * i,
                b=(48 * (i + 1) if i < 4 else 288),
            )
        )
    views = [
        dict(
            src="portrait.mp4" if i == 2 else "grid.mp4",
            label=label,
            size=[360, 640] if i == 2 else [640, 360],
            start=2 / 24,
            audio=False,
            portrait=i == 2,
            samples=1,
            rays=64,
            gi="test",
            key="test",
        )
        for i, label in enumerate(["Full HD", "4K", "Hochformat", "Schnitt"])
    ]
    optics = [[39, 36.1, 25.5] for _ in range(288)]
    film = dict(
        id="demo",
        label="TESTBILD",
        title="Synthetische Kameraprobe",
        note="Testmuster",
        shots=cuts,
        fps=24,
        frames=288,
        links={},
        formats=views,
        optics=dict(wide=optics, vertical=optics),
    )
    docks = []
    for j, k in enumerate([96, 192]):
        values = [
            [
                "APPROACH" if i < k else "CONTACT" if i == k else "CAPTURE" if i < k + 24 else "LOCKED",
                max(0, k - i) / 10,
                min(100, max(0, int((i - k) * 100 / 24))),
            ]
            for i in range(288)
        ]
        docks.append(dict(code="T" + str(j), name="Prüfmuster", values=values, contact=k, locked=k + 24))
    doc = page_html(
        dict(films=[dict(film, docks=docks), {**film, "label": "ABSPANN", "docks": []}], links={})
    )
    assets["/"] = ("text/html; charset=utf-8", doc.encode("utf-8"))
    return assets


if __name__ == "__main__":
    data = fixture()

    class TestPattern(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in data:
                self.send_error(404)
                return
            mime, blob = data[self.path]
            r = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            start, end = (
                (int(r[1]), min(int(r[2]) + 1, len(blob)) if r[2] else len(blob)) if r else (0, len(blob))
            )
            if not 0 <= start < end <= len(blob):
                self.send_error(416)
                return
            self.send_response(206 if r else 200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(end - start))
            self.send_header("Accept-Ranges", "bytes")
            if r:
                self.send_header("Content-Range", f"bytes {start}-{end - 1}/{len(blob)}")
            self.end_headers()
            try:
                self.wfile.write(blob[start:end])
            except ConnectionError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), TestPattern) as server:
        server.timeout = 2
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        end = time.monotonic() + 120
        while time.monotonic() < end:
            server.handle_request()
