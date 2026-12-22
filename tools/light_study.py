"""Reproducible, matched-camera light check. Use python -m tools.light_study --help."""

import argparse
import hashlib
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image

from meridian.hdr import LUT
from meridian.io import checksum, digest, publish, read, write_json
from meridian.pacing import limit_gpu
from meridian.render import Profile, Renderer
from tools.light_chart import BALLS, BANDS, FRAMES, LIGHTS, RADIUS, prepare

# Consecutive frames, rather than a collection of unconnected stills.
CENTRE = range(FRAMES // 2 - 3, FRAMES // 2 + 4)
Y709 = np.array([0.2126, 0.7152, 0.0722])
Y2020 = np.array([0.2627, 0.6780, 0.0593])


def witnesses():
    """Track fixed points in metres. Stay away from silhouettes, swatch edges and supports."""
    x, y = np.meshgrid(np.linspace(-0.124, 0.124, 37), np.linspace(-0.047, 0.047, 15))
    samples = {k: np.column_stack((x.ravel(), y.ravel() + h, np.zeros(x.size))) for k, h in BANDS.items()}
    xx, yy = np.meshgrid(*[np.linspace(-0.81, 0.81, 97)] * 2)
    disk = xx**2 + yy**2 <= 0.81**2
    x, y = xx[disk], yy[disk]
    unit = np.column_stack((x, y, np.sqrt(1 - x * x - y * y)))
    samples.update({k: np.array(p) + RADIUS * unit for k, p in BALLS.items()})
    return samples


def sample_at(camera, image, points):
    """Project world positions and bilinearly sample pixel centres in top-left order."""
    h, w = image.shape[:2]
    off = points - camera.eye
    depth = off @ camera.ahead
    scale = h * 0.5 / (depth * np.tan(np.deg2rad(camera.fov) * 0.5))
    u = (w - 1) * 0.5 + scale * (off @ camera.right)
    v = (h - 1) * 0.5 - scale * (off @ camera.up)
    if not ((depth > 0) & (u >= 0) & (u < w - 1) & (v >= 0) & (v < h - 1)).all():
        raise ValueError("outside light chart")
    x, y = u.astype(int), v.astype(int)
    a, b = (u - x)[:, None], (v - y)[:, None]
    return (1 - b) * ((1 - a) * image[y, x] + a * image[y, x + 1]) + b * (
        (1 - a) * image[y + 1, x] + a * image[y + 1, x + 1]
    )


def observations(camera, linear, pq):
    if linear.shape != pq.shape or linear.ndim != 3 or linear.shape[2] != 3 or pq.dtype != np.uint16:
        raise ValueError("invalid RGB readback")
    if not np.isfinite(linear).all():
        raise ValueError("nonfinite chart")
    # Convert ST 2084 to light first. Interpolating code values would darken highlights.
    values = np.stack([linear @ Y709, LUT[pq] @ Y2020], axis=2)
    return {k: sample_at(camera, values, v) for k, v in witnesses().items()}


def rms(a):
    return float(np.sqrt(np.mean(np.square(a, dtype=np.float64))))


def difference(measured, reference):
    """Log-luma error and change of that error, measured at corresponding surface points."""
    if (
        measured.shape != reference.shape
        or measured.ndim != 3
        or measured.shape[0] < 2
        or measured.shape[2] != 2
    ):
        raise ValueError("need consecutive readings of the same regions")
    if not (np.isfinite(measured).all() and np.isfinite(reference).all()):
        raise ValueError("nonfinite measurement")
    # Preserve the influence of dim patches, without unbounded errors in blacks.
    delta = np.log2(np.maximum(0, measured[:, :, 0]) + 0.01) - np.log2(
        np.maximum(0, reference[:, :, 0]) + 0.01
    )
    pq = measured[:, :, 1] - reference[:, :, 1]
    return dict(
        log_rmse=rms(delta),
        temporal_log_rmse=rms(np.diff(delta, axis=0)),
        nits_rmse=rms(pq),
        temporal_nits_rmse=rms(np.diff(pq, axis=0)),
        bias_nits=float(pq.mean()),
        points=delta.shape[1],
        frames=delta.shape[0],
    )


def describe(patches):
    out = {}
    for name, pair in patches.items():
        linear, nits = pair.T
        out[name] = dict(
            median=float(np.median(linear)),
            mean=float(linear.mean()),
            peak=float(linear.max()),
            p999=float(np.quantile(linear, 0.999)),
            nits_median=float(np.median(nits)),
            nits_peak=float(nits.max()),
        )
    return out


def layers(renderer, index):
    image = renderer.frame(index)
    w, h = image.size
    linear = np.frombuffer(renderer.accum.read(), dtype=np.float32).reshape(h, w, 4)[::-1, :, :3].copy()
    pq = renderer.pq_readback()[::-1, :, :3].copy()
    return image, linear, pq


def stamp(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def capture(renderer, folder, version, i, repeat=False):
    """Keep compact patch arrays as well as a visual trace. Reuse complete records after interruption."""
    folder.mkdir(exist_ok=True, parents=True)
    file = folder / f"{i:03}.png"
    data = file.with_suffix(".npz")
    metadata = file.with_suffix(".json")
    if not repeat and metadata.is_file() and file.is_file() and data.is_file():
        try:
            row = read(metadata)
            if (
                row["key"] == version
                and row["index"] == i
                and row["png"] == checksum(file)
                and row["readings"] == checksum(data)
            ):
                with np.load(data, allow_pickle=False) as archive:
                    return row, {name: archive[name] for name in witnesses()}
        except (ValueError, KeyError, TypeError, OSError):
            pass
    start = time.perf_counter()
    image, linear, pq = layers(renderer, i)
    elapsed = time.perf_counter() - start
    patches = observations(renderer.p.rig.camera(i), linear, pq)
    row = dict(
        index=i,
        key=version,
        seconds=elapsed,
        linear=stamp(linear),
        pq=stamp(pq),
        sdr=stamp(image),
        chart=describe(patches),
    )
    if not repeat:
        with publish(file) as tmp:
            image.save(tmp)
        with publish(data) as tmp:
            np.savez_compressed(tmp, **patches)
        row.update(png=checksum(file), readings=checksum(data))
        write_json(metadata, row)
    return row, patches


def measure(project, folder, profile, reference_samples):
    stacks = {}
    results = {}
    for mode, config, indices in (
        ("move", profile, range(FRAMES)),
        ("reference", replace(profile, samples=reference_samples), CENTRE),
    ):
        with Renderer(project, config) as engine:
            gpu = dict(renderer=engine.gpu, driver=engine.ctx.info["GL_VERSION"])
            key = digest(config.key(project, "pass"), gpu, checksum(Path(__file__)))
            readings = []
            rows = []
            for i in indices:
                row, samples = capture(engine, folder / mode, key, i)
                rows.append(row)
                if i in CENTRE:
                    readings.append(samples)
            stacks[mode] = {k: np.stack([r[k] for r in readings]) for k in readings[0]}
            results[mode] = dict(settings=vars(config), gpu=gpu, frames=rows)
            if mode == "move":
                mid = FRAMES // 2
                again, _ = capture(engine, folder / mode, key, mid, repeat=True)
                results["repeat"] = {
                    channel: rows[mid][channel] == again[channel] for channel in ("linear", "sdr", "pq")
                }
        print(f"{project.scene.id} {mode} {len(rows)}", file=sys.stderr, flush=True)
    move = results["move"]["frames"]
    results["gray_order"] = all(
        r["chart"]["black"]["median"] < r["chart"]["gray"]["median"] < r["chart"]["white"]["median"]
        for r in move
    )
    results["lobe_ratio"] = float(
        np.median([r["chart"]["polish"]["p999"] / max(1e-8, r["chart"]["satin"]["p999"]) for r in move])
    )
    results["errors"] = {k: difference(stacks["move"][k], stacks["reference"][k]) for k in stacks["move"]}
    for m in ("move", "reference"):
        frames = results[m]["frames"]
        results[m]["median_seconds"] = float(np.median([r["seconds"] for r in frames[1:]]))
    return results


def overview(folder):
    image = None
    for row, name in enumerate(LIGHTS):
        for column, i in enumerate((0, FRAMES // 2, FRAMES - 1)):
            with Image.open(folder / name / "move" / f"{i:03}.png") as src:
                w, h = src.size
                if image is None:
                    image = Image.new("RGB", (w * 3 + 12, h * 3 + 12), "#1b2022")
                image.paste(src, (column * (w + 6), row * (h + 6)))
    with publish(folder / "chart.png") as tmp:
        image.save(tmp)


def run(root, config, reference_samples, render):
    if config.portrait or not config.hdr or config.shutter != 0:
        raise ValueError("use landscape PQ with a closed shutter interval")
    if not config.samples < reference_samples <= 256:
        raise ValueError("reference samples must exceed samples and be at most 256")
    root = root.resolve()
    marker = root / ".light-study"
    if root.exists() and any(root.iterdir()) and not marker.exists():
        raise ValueError("choose a new or empty light study folder")
    root.mkdir(exist_ok=True, parents=True)
    marker.touch()
    projects, plan = prepare(root)
    if not render:
        return plan
    dest = (
        root
        / "runs"
        / digest(config.key(projects["sun"], "pass"), reference_samples, plan, checksum(Path(__file__)))[
            :16
        ]
    )
    report = dict(chart=plan, frames_compared=list(CENTRE), results={})
    for name, p in projects.items():
        report["results"][name] = measure(p, dest / name, config, reference_samples)
    overview(dest)
    report["valid"] = all(r["gray_order"] and all(r["repeat"].values()) for r in report["results"].values())
    write_json(dest / "study.json", report)
    return dict(valid=report["valid"], report=dest / "study.json", preview=dest / "chart.png")


def main():
    from meridian.io import dumps

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--render", action="store_true", help="Render all three lights using the graphics card"
    )
    parser.add_argument("--gpu-duty", type=int, default=20, help="target activity during rendering, 1..100")
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--reference-samples", type=int, default=96)
    parser.add_argument("--height", type=int, default=288)
    parser.add_argument("--rays", type=int, default=128)
    parser.add_argument("--gi", choices=("hybrid", "baked", "path"), default="hybrid")
    args = parser.parse_args()
    try:
        config = Profile(args.height, args.samples, args.rays, 1024, shutter=0, hdr=True, gi=args.gi)
        with limit_gpu(args.gpu_duty):
            result = run(args.out, config, args.reference_samples, args.render)
    except ValueError as exc:
        parser.error(str(exc))
    print(dumps(result, True))
    return 0 if result.get("valid", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
