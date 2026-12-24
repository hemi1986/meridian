"""Versioned, resumable film passes and a CPU-only additive EXR mixer."""

import math
import shutil
import struct
import zlib
from dataclasses import asdict
from pathlib import Path

import numpy as np
from PIL import Image

from .delivery import frame_list
from .exr import scan_blocks, write_exr
from .film_channels import LIGHT, SIGNALS, layers, select
from .io import checksum, digest, local, log, publish, read, revision, write_json
from .render import Renderer

VERSION = 1
EFFECTS = ("diffusion", "runoff", "rain", "particles", "panes", "plates", "haze")


def names(components):
    return sorted(["R", "G", "B", *SIGNALS, *(k + "." + c for k in components for c in "RGB")])


def plan(p, profile, frames=None, shots=None, mask=None, children=True):
    ids = frame_list(p, frames, shots)
    chosen = select(p, mask, children)
    lights = layers(p)
    channels = names(lights)
    w, h = profile.size
    parts = sorted({p.rig.shot(i) for i in ids})
    key = digest(
        VERSION,
        revision("film_channels.py", "passes.py", "exr.py"),
        p.identity,
        [profile.key(p, part) for part in parts],
        chosen,
        ids,
        channels,
    )
    per_frame = w * h * len(channels) * 4
    return dict(
        version=VERSION,
        key=key,
        project=p.identity,
        frames=ids,
        shots=parts,
        profile=asdict(profile),
        fps=p.scene.fps,
        size=list(profile.size),
        selected=list(chosen),
        additive=list(lights),
        channels=channels,
        frame_bytes_raw=per_frame,
        total_bytes_raw=per_frame * len(ids),
        extra_texture_bytes=(16 * (len(lights) + 2) + 72) * w * h,
        extra_skin_bytes=sum(len(p.rig.actors[name].skin.bind) * 24 for name in p.rig.actors),
        extra_cloth_bytes=sum(len(panel.flat) * 24 for panel in p.rig.cloths.values()),
        extra_crowd_bytes=sum(player.vertex_count * 24 for player in p.rig.crowds.values()),
        encoding="OpenEXR single-part ZIP FLOAT, linear Rec.709 after exposure",
        motion="forward to matching shutter and lens sample, pixels right and down, visible tests next opaque depth",
        geometry="first opaque or cutout hit, positive camera depth in metres, world normals",
        effects="signed changes in draw order, interaction lighting stays in the scene",
    )


def files(folder, index):
    stem = f"{index:06d}"
    return local(folder, stem + ".exr"), local(folder, stem + ".json")


def record(folder, i, key):
    file, meta = files(folder, i)
    if file.is_file() and meta.is_file():
        try:
            row = read(meta)
            if (
                isinstance(row, dict)
                and row.get("key") == key
                and row.get("frame") == i
                and row.get("sha256") == checksum(file)
            ):
                return row
        except (ValueError, OSError, UnicodeError):
            pass
    return None


def prepare(folder, spec, title):
    folder = Path(folder).resolve()
    index = local(folder, title)
    if index.exists():
        if read(index) != spec:
            raise ValueError(f"{title} differs, choose a new output directory")
    elif not folder.exists() or (folder.is_dir() and not any(folder.iterdir())):
        write_json(index, spec)
    else:
        raise ValueError(f"use an empty directory or a matching {title}")
    return folder


def save(folder, spec, index, planes, **metadata):
    path, meta = files(folder, index)
    if shutil.disk_usage(folder).free < spec["frame_bytes_raw"] + 16 * 1024**2:
        raise ValueError("insufficient free space for the next EXR")
    if set(planes) != set(spec["channels"]):
        raise ValueError("film planes do not match plan")
    write_exr(path, planes)
    row = dict(key=spec["key"], frame=index, sha256=checksum(path), bytes=path.stat().st_size, **metadata)
    write_json(meta, row)
    return row


def render(p, profile, folder, *, frames=None, shots=None, mask=None, children=True, plan_only=False):
    spec = plan(p, profile, frames, shots, mask, children)
    if plan_only:
        return spec
    if not folder:
        raise ValueError("passes needs --out or --plan-only")
    folder = prepare(folder, spec, "passes.json")
    todo = [i for i in spec["frames"] if record(folder, i, spec["key"]) is None]
    if todo:
        with Renderer(p, profile, film_mask=tuple(spec["selected"])) as engine:
            for i in todo:
                log(f"passes · {i:06d}")
                shot = engine.film_channels(i)
                planes = {ch: shot.beauty[:, :, j] for j, ch in enumerate("RGB")}
                planes.update(shot.fields)
                save(folder, spec, i, planes, peak_error=shot.peak_error, gpu=engine.gpu)
                del shot, planes
    return dict(
        plan=folder / "passes.json",
        count=len(spec["frames"]),
        rendered=len(todo),
        channels=spec["channels"],
        cached=len(spec["frames"]) - len(todo),
    )


def settings(values, allowed):
    result = {}
    for s in values:
        name, eq, value = s.partition("=")
        if not eq or name not in allowed or name in result:
            raise ValueError("choose a single gain for each named pass from " + ", ".join(allowed))
        factor = float(value)
        if not math.isfinite(factor) or not 0 <= factor <= 8:
            raise ValueError("pass gains must be finite multipliers in [0,8]")
        result[name] = factor
    return result


def composite(file, spec, gains):
    """Apply differences relative to beauty. Unity is bit-identical even after many shutter samples."""
    size = spec["size"]
    w, h = size
    if not (1 <= w <= 8192 and 1 <= h <= 8192 and w * h <= 34000000):
        raise ValueError("invalid film dimensions")
    result = np.empty((h, w, 3), np.float32)
    try:
        for y, block in scan_blocks(file, size, spec["channels"]):
            for i, c in enumerate("RGB"):
                dest = result[y : y + len(block[c]), :, i]
                dest[:] = block[c]
                for layer, factor in sorted(gains.items()):
                    if factor != 1:
                        dest += block[layer + "." + c] * (factor - 1)
    except (zlib.error, struct.error) as error:
        raise ValueError(f"unreadable film blocks in {file.name}") from error
    return result


def display(image):
    """Simple SDR proof of linear RGB. No lens effects, temporal filter, grain or PQ."""
    x = np.maximum(image, 0.0)
    luma = (x @ np.array([0.2126, 0.7152, 0.0722], np.float32))[:, :, None]
    t = np.clip((luma - 1.48) / (5 - 1.48), 0, 1)
    x = x + (luma - x) * (0.078 + 0.223 * t * t * (3 - 2 * t))
    x = np.maximum(0, (x * (2.43 * x + 0.106)) / (x * (2.472 * x + 0.806) + 0.274) - 0.00052)
    y = np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)
    return Image.fromarray(np.rint(np.clip(y, 0, 1) * 255).astype(np.uint8))


def selection(source, frame=None):
    source = Path(source).resolve()
    inputs = read(local(source, "passes.json"))
    if not isinstance(inputs, dict) or inputs.get("version") != VERSION:
        raise ValueError("expected film pass manifest")
    lights = inputs.get("additive")
    if (
        not isinstance(lights, list)
        or lights[: len(LIGHT)] != list(LIGHT)
        or not all(isinstance(s, str) for s in lights)
        or len(lights) != len(set(lights))
        or set(lights) - set(LIGHT + EFFECTS)
        or inputs.get("channels")
        not in (names(lights), [c for c in names(lights) if c != "motion.visible"])
    ):
        raise ValueError("invalid film pass names")
    ids = inputs.get("frames")
    if not isinstance(ids, list) or not ids or not all(type(i) is int and i >= 0 for i in ids):
        raise ValueError("invalid source frames")
    if frame is not None:
        if frame not in ids:
            raise ValueError("requested frame outside pass selection")
        ids = [frame]
    size = inputs.get("size")
    if (
        not isinstance(size, list)
        or len(size) != 2
        or not all(type(i) is int and 1 <= i <= 8192 for i in size)
    ):
        raise ValueError("invalid size")
    if size[0] * size[1] > 34_000_000 or not isinstance(inputs.get("key"), str):
        raise ValueError("invalid film pass manifest")
    return inputs, ids


def look_settings(file, inputs):
    spec = read(Path(file))
    if (
        not isinstance(spec, dict)
        or set(spec) != {"version", "source", "gains"}
        or spec.get("version") != VERSION
        or spec.get("source") != inputs["key"]
    ):
        raise ValueError("choose a look exported from this pass sequence")
    gains = spec["gains"]
    if not isinstance(gains, dict) or any(type(v) not in (float, int) for v in gains.values()):
        raise ValueError("expected numeric gains")
    return settings([f"{k}={v}" for k, v in gains.items()], inputs["additive"])


def mix(source, out, gains=(), frame=None, look=None):
    if look and gains:
        raise ValueError("choose --look or explicit --gain values")
    source = Path(source).resolve()
    inputs, ids = selection(source, frame)
    factors = look_settings(look, inputs) if look else settings(gains, inputs["additive"])
    size = inputs["size"]
    w, h = size
    spec = dict(
        version=VERSION,
        key=digest(inputs, factors, ids, revision("passes.py", "exr.py")),
        gains=factors,
        frames=ids,
        channels=sorted("RGB"),
        fps=inputs["fps"],
        size=size,
        frame_bytes_raw=w * h * 12,
        source=inputs["key"],
        png="SDR quick look only, no optical effects or grain",
    )
    folder = prepare(out, spec, "mix.json")
    count = 0
    for i in ids:
        original = record(source, i, inputs["key"])
        if original is None:
            raise ValueError(f"missing or changed film pass {i}, resume passes")
        prior = record(folder, i, spec["key"])
        png = local(folder, f"{i:06d}.png")
        if (
            prior
            and prior.get("source_sha256") == original["sha256"]
            and png.is_file()
            and checksum(png) == prior.get("preview_sha256")
        ):
            continue
        file, _ = files(source, i)
        image = composite(file, inputs, factors)
        with publish(png) as tmp:
            display(image).save(tmp)
        save(
            folder,
            spec,
            i,
            {c: image[:, :, j] for j, c in enumerate("RGB")},
            source_sha256=original["sha256"],
            preview_sha256=checksum(png),
        )
        count += 1
    return dict(plan=folder / "mix.json", count=len(ids), mixed=count, cached=len(ids) - count)
