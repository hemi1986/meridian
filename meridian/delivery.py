"""Resumable content-addressed frames, exact-length footage and review sheets."""

import json
import os
import shutil
import subprocess
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import asdict
from pathlib import Path

import imageio_ffmpeg as ff
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import exposure
from .device import backend
from .io import checksum, digest, log, publish, safe_name, write, write_json
from .pacing import controlled
from .render import Renderer


def sheet_heading(title, fallback, size=21):
    """Use a readable local review font. Never substitute fonts on an in-scene surface."""
    title = " ".join(title.split())
    chars = {c for c in title if not c.isascii()}

    def covers(font):
        missing = bytes(font.getmask("\u0378"))  # Reserved code point, the font's .notdef glyph.
        return all(bytes(font.getmask(c)) != missing for c in chars)

    face = ImageFont.load_default(size=size)
    if not title:
        return fallback, face
    if not chars or covers(face):
        return title, face
    if os.name == "nt":
        folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        choices = [folder / f for f in ("segoeui.ttf", "arial.ttf", "YuGothM.ttc", "meiryo.ttc")]
    else:
        choices = [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
            Path("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"),
        ]
    for path in choices:
        if path.is_file():
            try:
                font = ImageFont.truetype(str(path), size)
                if covers(font):
                    return title, font
            except OSError:
                continue
    return fallback, face


def linear_exr(path, array):
    """Uncompressed, single-part scanline OpenEXR with three linear HALF channels."""
    height, width, channels = array.shape
    if channels != 3 or not np.isfinite(array).all():
        raise ValueError("bad linear RGB frame")

    from .exr import write_exr

    write_exr(path, {c: array[:, :, i] for i, c in enumerate("RGB")}, half=True)


def encode(args, cwd=None):
    cmd = [ff.get_ffmpeg_exe(), "-nostdin", "-hide_banner", "-v", "error", "-y", *map(str, args)]
    res = subprocess.run(
        cmd,
        cwd=cwd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if res.returncode:
        raise ValueError("ffmpeg failed " + res.stderr.decode("utf-8", "replace")[-1100:])


def measure(path):
    n, seconds = ff.count_frames_and_secs(str(path))
    it = ff.read_frames(str(path), input_params=["-threads", "2"])
    try:
        meta = next(it)
    finally:
        it.close()
    return dict(
        frames=n,
        seconds=seconds,
        width=meta["size"][0],
        height=meta["size"][1],
        fps=meta["fps"],
        audio=meta.get("audio_codec") or None,
        codec=meta.get("codec"),
        pix_fmt=meta.get("pix_fmt"),
    )


def verify_video(path, size, fps, frames):
    m = measure(path)
    if (
        m["frames"] != frames
        or (m["width"], m["height"]) != tuple(size)
        or abs(m["fps"] - fps) > 0.01
        or m["audio"]
        or abs(m["seconds"] - frames / fps) > 0.061
        or m["codec"] != "h264"
        or not m["pix_fmt"].startswith("yuv420p")
    ):
        raise ValueError(f"export mismatch {m}")
    return m


def atomic_copy(src, target):
    if src.resolve() == target.resolve():
        return
    with publish(target) as tmp:
        shutil.copyfile(src, tmp)


def frame_list(p, choice=None, cuts=None):
    if cuts:
        selection = cuts.split(",")
        if any(s not in p.rig.spans for s in selection):
            raise ValueError(f"unknown shot in {cuts}")
        if len(selection) != len(set(selection)):
            raise ValueError("duplicate shot in selection")
        names = [s for s in p.rig.spans if s in selection]
    else:
        names = list(p.rig.spans)
    if not choice:
        return [i for name in names for i in range(*p.rig.spans[name])]
    result = set()
    for part in choice.split(","):
        if ":" in part:
            fields = part.split(":")
            if not 2 <= len(fields) <= 3:
                raise ValueError("use a:b[:step] with exclusive end")
            a = int(fields[0] or 0)
            b = int(fields[1] or p.scene.length)
            step = int(fields[2]) if len(fields) == 3 else 1
            if not (0 <= a < b <= p.scene.length and 1 <= step <= p.scene.length):
                raise ValueError(f"invalid range {part}")
            result.update(range(a, b, step))
        else:
            result.add(int(part))
    result = sorted(i for i in result if p.rig.shot(i) in names)
    if not result:
        raise ValueError("empty frame selection")
    return result


def review_frames(project):
    indices = set()
    for a, b in project.rig.spans.values():
        indices.update([a, (a + b - 1) // 2, b - 1])
    for ap in project.rig.berths.values():
        m = ap.m
        indices.update(
            k
            for k in (m.contact - 1, m.contact, (m.contact + m.locked) // 2, m.locked)
            if 0 <= k < project.scene.length
        )
    return sorted(indices)


def metrics(pic):
    # Compute on a deterministic small sample grid to keep checking 4K footage cheap.
    thumb = np.asarray(
        pic.resize((128, 72) if pic.width >= pic.height else (72, 128), Image.Resampling.BOX), dtype=float
    )
    y = thumb @ np.array([0.2126, 0.7152, 0.0722]) / 255.0
    return dict(
        mean=round(float(y.mean()), 6),
        deviation=round(float(y.std()), 6),
        bright=round(float((y > 0.982).mean()), 6),
        black=round(float((y < 0.015).mean()), 6),
    )


def save_frame(path, pic, pq=None):
    with publish(path) as tmp:
        pic.save(tmp, format="PNG", compress_level=2)
        sha = checksum(tmp)
    data = dict(sha256=sha, bytes=path.stat().st_size, **metrics(pic))
    if pq is not None:
        from .hdr import cache

        data["pq"] = cache(path, pq)
    write_json(path.with_suffix(".json"), data)
    return data


def _commit(path, pic, pq, receipt):
    metadata = save_frame(path, pic, pq)
    if receipt is not None:
        receipt.finish()
    return metadata


def frame_valid(path, hdr=False):
    try:
        info = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if path.stat().st_size != info["bytes"] or checksum(path) != info["sha256"]:
            return None
        if not all(
            isinstance(info.get(k), (float, int)) and 0 <= info[k] <= 1
            for k in ("mean", "deviation", "bright", "black")
        ):
            return None
        if hdr:
            meta = info["pq"]
            f = path.with_suffix(".pqz")
            if f.stat().st_size != meta["bytes"] or checksum(f) != meta["sha256"]:
                return None
            if not 0 <= meta["fall"] <= meta["cll"] <= 1001:
                return None
        return info
    except (OSError, ValueError, TypeError, KeyError):
        return None


class RenderJob:
    def __init__(self, p, profile):
        self.p = p
        self.profile = profile
        self.fps = p.scene.fps
        self.keys = {shot: profile.key(p, shot) for shot in p.rig.spans}
        self.key = digest(self.keys)
        self.root = p.cache / "frames"
        self.delivery = p.cache / "renders" / self.key
        self.receipts = {}

    def file(self, i):
        return self.root / self.keys[self.p.rig.shot(i)] / f"{i:06}.png"

    def pending(self, ids):
        missing = []
        for i in ids:
            data = frame_valid(self.file(i), self.profile.hdr)
            if data:
                self.receipts[i] = data
            else:
                self.receipts.pop(i, None)
                missing.append(i)
        return missing

    def render(self, ids, force=False):
        start = time.perf_counter()
        todo = ids if force else self.pending(ids)
        if todo:
            # Driver work on llvmpipe can starve the Python writers for entire frames.
            # Commit both formats and the receipt before starting another expensive frame.
            with (
                Renderer(self.p, self.profile) as renderer,
                # For cooperative windows, any write error must be observed before
                # returning a retryable pause. Each finished frame gets its receipt.
                nullcontext()
                if backend() == "llvmpipe" or controlled()
                else ThreadPoolExecutor(max_workers=2) as pool,
            ):
                log(
                    f"{renderer.gpu} · {len(todo)} missing / {len(ids)} requested · {self.profile.size} × {self.profile.samples}"
                )
                q = deque()

                def drain():
                    i, f = q.popleft()
                    self.receipts[i] = f.result()

                for j, i in enumerate(todo):
                    receipt = exposure.Receipt(force) if exposure.active() else None
                    pic = renderer.frame(i, receipt=receipt) if receipt else renderer.frame(i)
                    pq = renderer.pq_readback() if self.profile.hdr else None
                    if pool is None:
                        self.receipts[i] = _commit(self.file(i), pic, pq, receipt)
                    else:
                        q.append((i, pool.submit(_commit, self.file(i), pic, pq, receipt)))
                        if len(q) >= 4:
                            drain()
                    if pool is None or (j + 1) % 24 == 0 or j + 1 == len(todo):
                        log(f"{j + 1}/{len(todo)} · frame {i} · {time.perf_counter() - start:.1f}s")
                while q:
                    drain()
        return dict(
            key=self.key,
            created=len(todo),
            reused=len(ids) - len(todo),
            requested=len(ids),
            elapsed=round(time.perf_counter() - start, 3),
            profile=asdict(self.profile),
        )

    def sheet(self, ids, path, columns=None, cell=426):
        portrait = self.profile.portrait
        columns = min(len(ids), columns or (5 if portrait else 3))
        if not (0 < columns <= 16 and 96 <= cell <= 2048 and 1 <= len(ids) <= 200):
            raise ValueError("sheet expects 1–200 frames, 1–16 columns, 96–2048 cell width")
        w, h = (int(cell * 9 / 16), cell) if portrait else (cell, int(cell * 9 / 16))
        pad, gap, caption = 18, 7, 31
        rows = (len(ids) + columns - 1) // columns
        dim = (2 * pad + columns * (w + gap) - gap, 2 * pad + 56 + rows * (h + caption))
        if dim[0] * dim[1] > 75_000_000:
            raise ValueError("split this sheet into smaller groups")
        bg = Image.new("RGB", dim, "#101419")
        d = ImageDraw.Draw(bg)
        title, hero = sheet_heading(self.p.scene.title, self.p.scene.id)
        font = ImageFont.load_default(size=13)

        def fit(width, face, *labels):
            for value in labels:
                if d.textlength(value, font=face) <= width:
                    return value
            value = labels[-1]
            while value and d.textlength(value + "…", font=face) > width:
                value = value[:-1]
            return value + "…"

        d.text((pad, pad), fit(dim[0] - pad * 2, hero, title, self.p.scene.id), font=hero, fill="#eee9e0")
        count = f"{len(ids)} frames   /   {self.fps} fps"
        full = f"{count}   /   {self.profile.size[0]} x {self.profile.size[1]}   /   {self.key[:12]}"
        d.text(
            (pad, pad + 28),
            fit(dim[0] - pad * 2, font, full, count, f"{self.fps} fps"),
            fill="#7fb5be",
            font=font,
        )
        for j, i in enumerate(ids):
            x = pad + (j % columns) * (w + gap)
            y = pad + 56 + (j // columns) * (h + caption)
            with Image.open(self.file(i)) as im:
                bg.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y))
            name = self.p.rig.shot(i)
            sec, idx = divmod(i, self.fps)
            clock = f"{sec // 60:02}:{sec % 60:02}:{idx:02}"
            d.text(
                (x + 1, y + h + 5),
                fit(w - 2, font, f"{name}    /    {clock}    /    {i:04}", f"{clock}  /  {i:04}", f"F {i}"),
                fill="#b5bfc7",
                font=font,
            )
        with publish(path) as tmp:
            bg.save(tmp, quality=95, subsampling=0)
        return path

    def sheets(self, ids, path):
        # Paginate long sequences instead of trying to allocate one huge bitmap.
        pages = []
        for start in range(0, len(ids), 160):
            name = path if start == 0 else path.with_name(f"{path.stem}-{start // 160 + 1:02}{path.suffix}")
            pages.append(self.sheet(ids[start : start + 160], name))
        return pages

    def encode(self, crf=15):
        if not 0 <= crf <= 30:
            raise ValueError("choose H.264 CRF 0–30")
        paths = {}
        completed = {}
        options = [
            "-an",
            "-vf",
            # develop() in film.frag applies sRGB after its shoulder. Tag the
            # actual transfer, primaries and the coefficients used for Y'CbCr.
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
            "setparams=range=limited:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709",
            "-c:v",
            "libx264",
            # Independent frame-thread rate control can drift even between repeated
            # SD shots. A single encoder thread fixes the ordering. GPU sampling is unchanged.
            "-threads",
            "1",
            "-preset",
            "medium",
            "-crf",
            crf,
            "-g",
            self.fps * 2,
            "-video_track_timescale",
            self.fps * 1000,
            "-color_primaries",
            "bt709",
            "-color_trc",
            "iec61966-2-1",
            "-colorspace",
            "bt709",
            "-movflags",
            "+faststart",
        ]
        delivery = self.delivery / f"avc-{crf}"
        for name, (a, b) in self.p.rig.spans.items():
            dest = delivery / f"{safe_name(name)}.mp4"
            ids = list(range(a, b))
            missing = self.pending([i for i in ids if i not in self.receipts])
            if missing:
                raise ValueError(f"missing frames {missing[:8]}")
            key = digest(
                ff.get_ffmpeg_version(), self.keys[name], options, [self.receipts[i]["sha256"] for i in ids]
            )
            if key in completed:
                # Duplicate cuts point to the same validated packet stream. Never re-encode
                # or silently accept an older second encoding from a different thread schedule.
                src = completed[key]
                if not self.encoded(dest, key) or checksum(src) != checksum(dest):
                    atomic_copy(src, dest)
                    atomic_copy(src.with_suffix(".json"), dest.with_suffix(".json"))
            elif not self.encoded(dest, key):
                log(f"encoding {name} [{a},{b})")
                with publish(dest) as tmp:
                    encode(
                        [
                            "-threads",
                            3,
                            "-framerate",
                            self.fps,
                            "-start_number",
                            int(self.file(a).stem),
                            "-i",
                            self.file(a).parent / "%06d.png",
                            "-frames:v",
                            b - a,
                            *options,
                            tmp,
                        ]
                    )
                    info = verify_video(tmp, self.profile.size, self.fps, b - a)
                self.receipt(dest, key, info)
            completed.setdefault(key, dest)
            paths[name] = dest
        listing = delivery / "join.ffconcat"
        # Shot identifiers have already been restricted to [a-z0-9_-].
        write(listing, "ffconcat version 1.0\n" + "".join(f"file '{p.name}'\n" for p in paths.values()))
        master = delivery / "_master.mp4"
        key = digest([(n, checksum(p)) for n, p in paths.items()])
        if not self.encoded(master, key):
            with publish(master) as tmp:
                encode(
                    [
                        "-f",
                        "concat",
                        "-safe",
                        "1",
                        "-i",
                        listing.name,
                        "-map",
                        "0:v:0",
                        "-c",
                        "copy",
                        "-video_track_timescale",
                        self.fps * 1000,
                        "-movflags",
                        "+faststart",
                        tmp.name,
                    ],
                    # Relative URLs also keep a '#' in Windows TEMP out of FFmpeg's concat resolver.
                    cwd=delivery,
                )
                info = verify_video(tmp, self.profile.size, self.fps, self.p.scene.length)
            self.receipt(master, key, info)
        return master, paths

    @staticmethod
    def encoded(dest, key):
        try:
            r = json.loads(dest.with_suffix(".json").read_text(encoding="utf-8"))
            return r["recipe"] == key and checksum(dest) == r["sha256"]
        except (OSError, ValueError, KeyError, TypeError):
            return False

    @staticmethod
    def receipt(dest, key, info):
        write_json(dest.with_suffix(".json"), dict(recipe=key, sha256=checksum(dest), video=info))

    def export(self, folder, crf=15):
        master, clips = self.encode(crf)
        folder = Path(folder).resolve()
        name = safe_name(self.p.scene.id)
        final = folder / f"{name}.mp4"
        atomic_copy(master, final)
        entries = {}
        for shot, path in clips.items():
            target = folder / "clips" / path.name
            atomic_copy(path, target)
            entries[shot] = dict(
                file=target.relative_to(folder).as_posix(),
                sha256=checksum(target),
                range=self.p.rig.spans[shot],
            )
        manifest = dict(
            id=name,
            key=self.key,
            source=self.p.identity,
            geometry=self.p.geometry,
            settings=asdict(self.profile),
            size=self.profile.size,
            fps=self.fps,
            frames=self.p.scene.length,
            clips=entries,
            master=final.name,
            sha256=checksum(final),
            references=list(self.p.refs.values()),
        )
        result = dict(master=final, clips=len(entries), manifest=folder / "manifest.json", key=self.key)
        if self.profile.hdr:
            from .hdr import movie

            hdr, stats = movie(self, crf)
            target = folder / f"{name}-hdr.mp4"
            atomic_copy(hdr, target)
            manifest["hdr"] = dict(**stats, file=target.name, sha256=checksum(target))
            result["hdr"] = target
        write_json(folder / "manifest.json", manifest)
        return result
