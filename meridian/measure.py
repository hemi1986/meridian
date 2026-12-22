"""Exact point queries for agents and a compact, optional offline diagnostic for humans."""

import base64
import hashlib
import zlib
from contextlib import ExitStack

import numpy as np
from PIL import Image

from .delivery import verify_video
from .guides import audit, calibration, channels, check_data, manifest, require, subject
from .io import checksum, local
from .proxy import movie

# Equal log depth always receives the same colour, even across a hard cut.
# A separate movie preserves both the linear PNGs and the original preview.
STOPS = (
    (0.0, "fff6ce"),
    (0.21, "ffcf80"),
    (0.38, "eea35c"),
    (0.53, "76a398"),
    (0.69, "2b7884"),
    (0.86, "344263"),
    (1.0, "191c35"),
)


def palette():
    x = np.arange(4097, dtype="f") / 4096
    stops = [u for u, _ in STOPS]
    rgb = np.array([list(bytes.fromhex(c)) for _, c in STOPS])
    return np.stack([np.interp(x, stops, plane) for plane in rgb.T], axis=-1).round().astype("u1")


COLOURS = palette()

# Direction is clockwise from screen right. Use a cyclic ramp and put speed
# on brightness so even a fractional shift can be distinguished from rest.
DIRECTIONS = ("fc9166", "ffd86b", "5ddbc1", "95a0ff")


def wheel():
    stops = np.array([list(bytes.fromhex(c)) for c in (*DIRECTIONS, DIRECTIONS[0])])
    return np.stack(
        [np.interp(np.arange(1024) / 256, np.arange(5), line) for line in stops.T], axis=-1
    ).astype("f")


FLOW_COLOURS = wheel()


def depth_view(z, near, far):
    """False colour from raw camera Z, with black reserved for missing surfaces."""
    lo, hi = np.log2([near, far])
    t = np.log2(np.maximum(z.astype("f8"), near))
    ix = np.rint(np.clip((t - lo) / (hi - lo), 0, 1) * 4096).astype("i4")
    image = COLOURS[ix]
    image[z <= 0] = 0
    return image


def motion_view(flow, valid):
    """Nonlinear false colour and a sparse grid of direction arrows for review only."""
    h, w = valid.shape
    dx, dy = flow[:, :, 0], flow[:, :, 1]
    theta = np.arctan2(dy, dx)
    idx = np.rint(theta * (512 / np.pi)).astype("i4") % 1024
    strength = np.minimum(np.log2(1 + np.hypot(dx, dy) * 2) * 0.25, 1)
    rgb = FLOW_COLOURS[idx]
    dark = np.array([28, 34, 41], dtype="f")
    rgb = dark + (rgb - dark) * strength[:, :, None]
    # One sample per cell. Analytical pixel coverage keeps fine arrows legible
    # without tying the grid to a particular render or a platform font.
    pitch = max(16, round(min(h, w) / 9))
    y, x = np.ogrid[:h, :w]
    oy, ox = y % pitch - pitch // 2, x % pitch - pitch // 2
    cy, cx = y - oy, x - ox
    sy, sx = cy.clip(0, h - 1), cx.clip(0, w - 1)
    angle = theta[sy, sx]
    scale = strength[sy, sx]
    use = (cx < w) & (cy < h) & valid[sy, sx] & (scale >= 0.08)
    sin, cos = np.sin(angle), np.cos(angle)
    u = ox.astype("f") * cos + oy.astype("f") * sin
    v = np.abs(oy.astype("f") * cos - ox.astype("f") * sin)
    radius = (0.108 + 0.20 * scale) * pitch
    head = np.maximum(2.5, radius * 0.48)
    shaft = np.maximum(v, np.abs(u) - radius)
    diagonal = np.maximum(np.abs(0.78 * v - 0.62 * (radius - u)), np.maximum(u - radius, radius - head - u))
    dist = np.minimum(shaft, diagonal)
    rgb *= (1 - 0.76 * np.clip(2.07 - dist, 0, 1) * use)[:, :, None]
    rgb += (239 * np.clip(1.19 - dist, 0, 1) * use)[:, :, None]
    rgb[~valid] = 0
    return np.minimum(rgb, 255).astype("u1")


def point(row, data, names, x, y):
    """Unproject at pixel centres. z_m measures along the camera axis, not along the ray."""
    label = int(data["object_id"][y, x])
    z = float(data["z_m"][y, x])
    cam = row["camera"]
    valid = bool(data["valid"][y, x])
    ray_length = position = normal = displacement = None
    if label:
        k = cam["K"]
        p = np.array([(x - k[0][2]) / k[0][0], (y - k[1][2]) / k[1][1], 1.0]) * z
        m = np.asarray(cam["camera_to_world"])
        position = (m[:3, :3] @ p + m[:3, 3]).tolist()
        ray_length = float(np.linalg.norm(p))
        normal = data["normal_world"][y, x].tolist()
        if valid:
            displacement = data["flow_px"][y, x].tolist()
    return dict(
        frame=row["frame"],
        shot=row["shot"],
        world=row.get("world"),
        source_frame=row.get("source_frame", row["frame"]),
        source_shot=row.get("source_shot", row["shot"]),
        pixel=[x, y],
        object=names.get(label),
        object_id=label,
        z_m=z if label else None,
        distance_m=ray_length,
        world_xyz_m=position,
        normal_world=normal,
        valid=valid,
        flow_px=displacement,
        next_frame=row["next_frame"],
    )


def probe(path, frame, x, y, follow=0):
    """Check only the referenced records. Run guides for an audit of a complete exchange."""
    src, doc = manifest(path)
    require(doc["guides"], "no guides, run proxy --guides first")
    w, h = doc["size"]
    require(type(x) is int and type(y) is int and 0 <= x < w and 0 <= y < h, "pixel outside guide")
    require(type(follow) is int and follow >= 0, "follow must be a non-negative number of frames")
    require(type(frame) is int and frame >= 0, "frame must be a non-negative integer")
    rows = doc["samples"]
    ids = [r["frame"] for r in rows]
    require(
        all(type(i) is int and i >= 0 for i in ids) and all(a < b for a, b in zip(ids, ids[1:])),
        "frame order",
    )
    require(frame in ids, "frame absent from reference")
    first = ids.index(frame)
    subject(doc["objects"], doc.get("parents", {}), None, False)
    names = {i: name for name, i in doc["objects"].items()}
    settings = doc["channels"]["near_m"], doc["channels"]["far_m"]

    def asset(key, field):
        require(row[field] == key, "unexpected guide path")
        f = local(src.parent, key)
        require(doc["files"].get(key) == checksum(f), f"checksum mismatch for {key}")
        return f

    samples = []
    prev = None
    stop = "limit"
    for i in range(first, min(first + follow + 1, len(rows))):
        row = rows[i]
        f = row["frame"]
        end = i + 1 == len(rows) or ids[i + 1] != f + 1 or rows[i + 1]["shot"] != row["shot"]
        calibration(row["camera"], w, h)
        data = channels(asset(f"data/{f:07d}.npz", "data"), (h, w))
        with Image.open(asset(f"depth/{f:07d}.png", "depth")) as im:
            require(
                im.format == "PNG" and im.size == (w, h) and im.mode in ("I;16", "I"), "invalid depth PNG"
            )
            prev = check_data(data, row, end, np.array(im), settings, prev, len(names))
        sample = point(row, data, names, x, y)
        samples.append(sample)
        if not sample["object_id"]:
            stop = "sky"
            break
        if end:
            stop = "boundary"
            break
        if not sample["valid"]:
            stop = "invalid"
            break
        # The nearest actual pixel at each step is also used for guide validation.
        dx, dy = sample["flow_px"]
        x, y = int(np.floor(x + dx + 0.5)), int(np.floor(y + dy + 0.5))
    return dict(ok=True, reference=src, size=[w, h], stop=stop, samples=samples)


def pack(data):
    """Offline pick buffer, 4 delta-coded little-endian uint16 planes, one horizontal predictor per row.

    Object IDs are exact. A step in Z is 1/2048 of a stop, a step in motion is
    1/16 of a guide pixel. A missing flow has a dedicated out-of-range code.
    """
    z, ids, valid = data["z_m"], data["object_id"], data["valid"]
    code = np.rint((np.log2(np.where(ids != 0, z, 1.0).astype("f8")) + 12) * 2048)
    code[ids == 0] = 0
    require(code.max() <= 65535 and (code[ids != 0] > 0).all(), "depth outside inspection range")
    m = np.rint(data["flow_px"] * 16)
    require((np.abs(m) < 32768).all(), "motion outside inspection range")
    m[~valid] = -32768
    planes = np.stack((ids, code, m[:, :, 0], m[:, :, 1])).astype("<u2")
    planes[:, :, 1:] -= planes[:, :, :-1]
    return zlib.compress(planes.tobytes(), level=2)


# A sandboxed file frame can post a data packet over file:// without HTTP,
# directory permissions or cross-origin access to the parent document. Only
# the fixed script is executable. The payload is base64, never source text.
_POST = "parent.postMessage(document.getElementById('b').textContent,'*')"
_HASH = base64.b64encode(hashlib.sha256(_POST.encode()).digest()).decode()
_HEAD = (
    "<!doctype html><meta charset=utf-8>"
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
    f"script-src 'sha256-{_HASH}'\"><div hidden id=b>"
).encode()
_TAIL = f"</div><script>{_POST}</script>".encode()


def measures(src, expected, dest):
    """Make on-demand pixel data and two diagnostic movies during the audit."""
    require(checksum(src) == expected, "reference changed before measurement")
    _, doc = manifest(src)
    require(doc["guides"], "pixel measurement requires proxy --guides")
    near, far = doc["channels"]["near_m"], doc["channels"]["far_m"]
    dest.mkdir(parents=True)
    clip = dest / "depth.mp4"
    movement = dest / "flow.mp4"
    digests = []
    with ExitStack() as stack:
        send = movie(stack, clip, tuple(doc["size"]), doc["fps"])
        arrows = movie(stack, movement, tuple(doc["size"]), doc["fps"])

        def visit(i, row, data):
            require(i == row["frame"], "non-contiguous measurement guide")
            send(depth_view(data["z_m"], near, far).tobytes())
            arrows(motion_view(data["flow_px"], data["valid"]).tobytes())
            payload = pack(data)
            digests.append(hashlib.sha256(payload).hexdigest())
            (dest / f"{i:07d}.html").write_bytes(_HEAD + base64.b64encode(payload) + _TAIL)

        audit(src, on_sample=visit)
    require(checksum(src) == expected, "reference changed during measurement")
    verify_video(clip, tuple(doc["size"]), doc["fps"], len(digests))
    verify_video(movement, tuple(doc["size"]), doc["fps"], len(digests))
    return dict(
        near=near,
        far=far,
        stops=STOPS,
        directions=DIRECTIONS,
        hashes=digests,
        names=[None] + sorted(doc["objects"], key=doc["objects"].get),
    )
