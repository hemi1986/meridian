"""A self-contained linear-light mixer. Assets never leave the local frame."""

import base64
import io
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

from .exr import scan_blocks
from .io import PACKAGE, dumps, write
from .passes import VERSION, display, files, record, selection


def png(image):
    if not isinstance(image, Image.Image):
        image = Image.fromarray(np.rint(np.clip(image, 0, 1) * 255).astype(np.uint8))
    temp = io.BytesIO()
    image.save(temp, format="PNG")
    return "data:image/png;base64," + base64.b64encode(temp.getvalue()).decode("ascii")


def small_planes(file, spec):
    """Integer box reduction in linear light. Consume one EXR block at a time."""
    w, h = spec["size"]
    step = 1
    while max(w, h) > 1024 * step or w * h > 560000 * step**2:
        step *= 2
    shape = ((h + step - 1) // step, (w + step - 1) // step)
    reduced = {k: np.empty(shape, dtype=np.float32) for k in spec["channels"]}
    # EXR ZIP stores 16 lines per block and step divides 16 at supported sizes.
    for y, block in scan_blocks(file, (w, h), spec["channels"]):
        for k, b in block.items():
            if step > 1:
                if k == "depth.Z" or k.startswith("normal."):
                    b = b * block["coverage.Y"]
                elif k in ("motion.X", "motion.Y"):
                    b = b * block["motion.valid"]
                rows = b.shape[0]
                b = np.add.reduceat(b, np.arange(0, w, step), axis=1)
                b = np.add.reduceat(b, np.arange(0, rows, step), axis=0)
                heights = np.minimum(step, rows - np.arange(0, rows, step))
                widths = np.minimum(step, w - np.arange(0, w, step))
                b /= heights[:, None] * widths
            reduced[k][y // step : y // step + len(b)] = b
    if step > 1:
        for k in ("depth.Z", "normal.X", "normal.Y", "normal.Z"):
            reduced[k] /= np.maximum(1e-8, reduced["coverage.Y"])
        for k in ("motion.X", "motion.Y"):
            reduced[k] /= np.maximum(1e-8, reduced["motion.valid"])
    return reduced


def pack(values):
    raw = values.astype("<f4", copy=False).tobytes()
    # Correlated mantissas and exponents compress better in separate streams.
    stream = b"".join(raw[i::4] for i in range(4))
    return base64.b64encode(zlib.compress(stream, level=5)).decode("ascii")


def payload(file, spec, frame):
    layers = small_planes(file, spec)
    planes = {}
    active = {}
    for name in ("beauty", *spec["additive"]):
        prefix = "" if name == "beauty" else name + "."
        rgb = np.stack([layers[prefix + c] for c in "RGB"], axis=2)
        planes[name] = pack(rgb)
        active[name] = bool(np.max(np.abs(rgb)) > 1.0e-7)
        if name == "beauty":
            proof = png(display(rgb))
    z = layers["depth.Z"]
    coverage = layers["coverage.Y"]
    near, far = (
        [float(x) for x in np.quantile(z[coverage > 0], [0.01, 0.99])] if coverage.any() else (0.0, 1.0)
    )
    depth = coverage * (1.0 - np.clip((z - near) / max(1e-6, far - near), 0, 1))
    normal = np.stack([layers["normal." + c] for c in "XYZ"], axis=2)
    normal = coverage[:, :, None] * (0.5 + 0.5 * normal)
    motion = np.stack([layers["motion." + c] for c in "XY"], axis=2)
    valid = layers["motion.valid"]
    level = (
        max(0.001, float(np.quantile(np.linalg.norm(motion[valid > 0], axis=1), 0.98)))
        if valid.any()
        else 1.0
    )
    motion = np.dstack((0.5 + 0.5 * motion / level, np.full_like(valid, 0.5))) * valid[:, :, None]
    maps = dict(
        depth=png(depth),
        normal=png(normal),
        mask=png(layers["mask.Y"]),
        coverage=png(coverage),
        motion=png(motion),
        valid=png(valid),
        visible=png(layers["motion.visible"]) if "motion.visible" in layers else None,
    )
    return dict(
        version=VERSION,
        source=spec["key"],
        size=spec["size"],
        frame=frame,
        fps=spec["fps"],
        width=z.shape[1],
        height=z.shape[0],
        components=spec["additive"],
        active=active,
        selected=spec["selected"],
        planes=planes,
        maps=maps,
        depth=[near, far],
        level=level,
        proof=proof,
    )


def viewer(source, frame, out):
    out = Path(out).resolve()
    if out.suffix.lower() != ".html":
        raise ValueError("use an .html file for the mixer")
    folder = Path(source).resolve()
    spec, _ = selection(folder, frame)
    if record(folder, frame, spec["key"]) is None:
        raise ValueError(f"missing or changed film pass {frame}, resume passes")
    data = payload(files(folder, frame)[0], spec, frame)

    def asset(ext):
        return (PACKAGE / "viewer" / ("mixer." + ext)).read_text(encoding="utf-8")

    page = asset("html").replace("/*STYLES*/", asset("css")).replace("/*APP*/", asset("js"))
    write(out, page.replace("/*DATA*/", dumps(data).replace("<", r"\u003c")))
    return dict(
        file=out,
        frame=frame,
        preview=[data["width"], data["height"]],
        active=[k for k in spec["additive"] if data["active"][k]],
        bytes=out.stat().st_size,
    )
