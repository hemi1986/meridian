"""Audit exported camera/depth/flow guides on CPU. Optionally extract a tracked matte."""

import contextlib
import json
import math
import tempfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

from .delivery import verify_video
from .io import checksum, local, write_json
from .proxy import depth_codes, movie

LAYERS = {
    "object_id": ("u2", ()),
    "z_m": ("f4", ()),
    "normal_world": ("f2", (3,)),
    "flow_px": ("f4", (2,)),
    "valid": ("?", ()),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def subject(objects, parents, mask, children):
    require(set(objects.values()) == set(range(1, len(objects) + 1)), "invalid object table")
    require(len(objects) < 65536, "too many object IDs")
    selected = set(mask.split(",")) if mask is not None else set()
    if not selected <= objects.keys():
        raise ValueError(f"unknown mask object {sorted(selected - objects.keys())}")
    for child in parents:
        node, seen = child, set()
        while node in parents:
            require(node not in seen and node in objects, "invalid parent chain")
            seen.add(node)
            node = parents[node]
            require(node in objects, "missing parent object")
            if children and node in selected:
                selected.add(child)
    return {name: objects[name] for name in sorted(selected)}


def calibration(camera, w, h):
    # Axes are right, down and forward. Inclined cameras can have a nonzero roll.
    f = float(camera["vertical_fov_deg"])
    require(0 < f < 180 and math.isfinite(camera["focus_m"]) and camera["focus_m"] > 0, "lens")
    fx = 0.5 * h / math.tan(math.radians(f) * 0.5)
    k = [[fx, 0, (w - 1) / 2], [0, fx, (h - 1) / 2], [0, 0, 1]]
    intrinsics = np.asarray(camera["K"], dtype=float)
    pose = np.asarray(camera["camera_to_world"], dtype=float)
    require(intrinsics.shape == (3, 3) and np.allclose(intrinsics, k), "invalid camera K")
    require(pose.shape == (4, 4) and np.isfinite(pose).all(), "invalid camera pose")
    basis = pose[:3, :3]
    require(
        np.allclose(pose[3], [0, 0, 0, 1])
        and np.allclose(basis.T @ basis, np.eye(3), atol=1e-5)
        and np.linalg.det(basis) > 0,
        "camera is not a rigid transform",
    )


def channels(path, shape):
    # Inspect sizes before decompressing the fixed layout of our own exports.
    with ZipFile(path) as src:
        require(sorted(src.namelist()) == sorted(k + ".npy" for k in LAYERS), "unexpected NPZ contents")
        for name, (dtype, tail) in LAYERS.items():
            n = math.prod(shape + tail) * np.dtype(dtype).itemsize
            require(n < src.getinfo(name + ".npy").file_size <= n + 4096, "bad NPZ size")
    result = {}
    with np.load(path, allow_pickle=False) as doc:
        for name, (dtype, tail) in LAYERS.items():
            a = doc[name]
            require(a.shape == shape + tail and a.dtype == np.dtype(dtype), f"invalid {name} layout")
            require(a.dtype.kind != "f" or np.isfinite(a).all(), f"invalid {name} samples")
            result[name] = a
    return result


def targets(data):
    ys, xs = np.nonzero(data["valid"])
    delta = data["flow_px"][ys, xs]
    # Match the nearest destination pixel used for the renderer's visibility test.
    dx = np.floor(xs + delta[:, 0] + 0.5)
    dy = np.floor(ys + delta[:, 1] + 0.5)
    h, w = data["valid"].shape
    require(((0 <= dx) & (dx < w) & (0 <= dy) & (dy < h)).all(), "valid flow leaves frame")
    return dy.astype(np.int32), dx.astype(np.int32), data["object_id"][ys, xs]


def check_data(data, row, last, depth, settings, previous, count):
    ids, z, valid = data["object_id"], data["z_m"], data["valid"]
    near, far = settings
    support = ids != 0
    require(ids.max() <= count and np.array_equal(support, z > 0) and z.min() >= 0, "depth/ID mismatch")
    normal = data["normal_world"].astype("f")
    norm = np.einsum("ijk,ijk->ij", normal, normal)
    require(np.max(np.abs(norm - support)) < 0.003, "invalid surface normal")
    require(np.array_equal(depth_codes(z, near, far), depth), "depth PNG does not match z_m")
    require(int(((z > 0) & ((z < near) | (z > far))).sum()) == row["outside_range"], "clipping report")
    require(int(valid.sum()) == row["valid_pixels"] and not (valid & ~support).any(), "validity mask")
    require(not np.any(data["flow_px"][~valid]), "motion on invalid pixels")
    if previous is not None:
        y, x, labels = previous
        require(np.array_equal(ids[y, x], labels), "flow changes object at destination")
    if last:
        require(row["next_frame"] is None and not valid.any(), "flow across boundary")
        return None
    require(row["next_frame"] == row["frame"] + 1, "wrong flow destination")
    return targets(data)


def manifest(path):
    """Read the fixed image geometry before allocating channel buffers."""
    path = Path(path).resolve()
    src = local(path, "reference.json") if path.is_dir() else path
    require(src.stat().st_size <= 96 * 1024**2, "oversize reference manifest")
    doc = json.loads(src.read_text(encoding="utf-8-sig"))
    require(doc["version"] == 1 and type(doc["guides"]) is bool, "unsupported guide manifest")
    rows, (w, h), fps = doc["samples"], doc["size"], doc["fps"]
    require(type(fps) is int and 1 <= fps <= 120 and len(rows) == doc["frames"] > 0, "clip length or fps")
    short, long = (w, h) if doc["portrait"] else (h, w)
    require(
        type(short) is int
        and type(long) is int
        and 144 <= short <= 1080
        and not short % 2
        and long == 2 * round(short * 8 / 9),
        "invalid proxy dimensions",
    )
    if doc["guides"]:
        near, far = doc["channels"]["near_m"], doc["channels"]["far_m"]
        require(0 < near < far <= 1600, "invalid depth range")
    return src, doc


def audit(path, *, mask=None, out=None, children=True, on_sample=None):
    """Check all records, including adjacency across the full sequence. Never call OpenGL."""
    require((mask is None) == (out is None), "provide both --mask and --out to export a matte")
    src, doc = manifest(path)
    require((mask is None and on_sample is None) or doc["guides"], "no guides, run proxy --guides first")
    rows, (w, h), fps = doc["samples"], doc["size"], doc["fps"]
    objects = doc["objects"]
    members = subject(objects, doc.get("parents", {}), mask, children)
    lut = np.zeros(len(objects) + 1, dtype="u1")
    if members:
        lut[list(members.values())] = 255
    if doc["guides"]:
        settings = doc["channels"]["near_m"], doc["channels"]["far_m"]

    pending = doc["files"].copy()

    def asset(name):
        item = local(src.parent, name)
        require(name in pending and checksum(item) == pending.pop(name), f"checksum mismatch for {name}")
        return item

    for movie_name in ["proxy"] + (["depth", "flow"] if doc["guides"] else []):
        verify_video(asset(movie_name + ".mp4"), (w, h), fps, len(rows))

    def bitmap(row, field, key, mode):
        require(row[field] == key, f"wrong file for {field}")
        with Image.open(asset(key)) as im:
            require(im.format == "PNG" and im.size == (w, h) and im.mode in mode, f"invalid {key}")
            return np.array(im)

    def swept(i, j):
        if j < 0 or j >= len(rows):
            return False
        return rows[i]["shot"] == rows[j]["shot"] and rows[j]["frame"] == rows[i]["frame"] + j - i

    segments, mattes = [], []
    previous = None
    clipped = valid = support = visible = 0
    with contextlib.ExitStack() as stack:
        if members:
            out = Path(out).resolve()
            require(
                not out.exists() and not out.is_relative_to(src.parent),
                "use a new, separate matte directory",
            )
            out.parent.mkdir(parents=True, exist_ok=True)
            folder = (
                Path(stack.enter_context(tempfile.TemporaryDirectory(dir=out.parent, prefix=".mask-")))
                / "output"
            )
            (folder / "mask").mkdir(parents=True)
            movie_path = folder / "mask.mp4"
            stream = contextlib.ExitStack()
            stack.enter_context(stream)
            emit = movie(stream, movie_path, (w, h), fps)
        for i, row in enumerate(rows):
            f = row["frame"]
            require(
                type(f) is int and f >= 0 and (not i or f > rows[i - 1]["frame"]), "invalid frame order"
            )
            start, end = not swept(i, i - 1), not swept(i, i + 1)
            endpoints = [k for k, v in (("start", start), ("end", end)) if v]
            require(row.get("endpoints", []) == endpoints, f"frame {f}: unexpected endpoint")
            calibration(row["camera"], w, h)
            if endpoints:
                bitmap(row, "image", f"ends/{f:07d}.png", ("RGB",))
            if start:
                segments.append(dict(shot=row["shot"], first=f, first_index=i))
            if end:
                segments[-1].update(last=f, last_index=i)
            if not doc["guides"]:
                continue
            key = f"data/{f:07d}.npz"
            require(row["data"] == key, f"frame {f}: wrong data file")
            data = channels(asset(key), (h, w))
            depth = bitmap(row, "depth", f"depth/{f:07d}.png", ("I;16", "I"))
            try:
                previous = check_data(data, row, end, depth, settings, previous, len(objects))
            except ValueError as exc:
                raise ValueError(f"frame {f}: {exc}") from exc
            if on_sample is not None:
                on_sample(i, row, data)
            clipped += row["outside_range"]
            if not end:
                support += int(np.count_nonzero(data["object_id"]))
                valid += row["valid_pixels"]
            if members:
                pixels = lut[data["object_id"]]
                name = f"mask/{f:07d}.png"
                Image.fromarray(pixels).save(folder / name, compress_level=2)
                n = int(np.count_nonzero(pixels))
                visible += int(n > 0)
                mattes.append(
                    dict(frame=f, shot=row["shot"], file=name, pixels=n, sha256=checksum(folder / name))
                )
                emit(np.repeat(pixels[:, :, None], 3, axis=2).tobytes())
        require(not pending, "unreferenced files in manifest")
        result = dict(
            ok=True,
            reference=src,
            fps=fps,
            size=[w, h],
            frames=len(rows),
            objects=len(objects),
            segments=segments,
        )
        if doc["guides"]:
            result.update(outside_range=clipped, valid_pixels=valid, eligible_pixels=support)
        if members:
            stream.close()
            verify_video(movie_path, (w, h), fps, len(rows))
            write_json(
                folder / "mask.json",
                dict(
                    version=1,
                    reference_sha256=checksum(src),
                    objects=members,
                    samples=mattes,
                    size=[w, h],
                    fps=fps,
                    preview="mask.mp4",
                    preview_sha256=checksum(movie_path),
                ),
            )
            require(not out.exists(), "matte destination now exists")
            folder.rename(out)
            result.update(mask=out / "mask.json", selected=list(members), visible_frames=visible)
        return result
