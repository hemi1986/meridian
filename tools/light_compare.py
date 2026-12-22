"""Verify two matched light studies, compare both to B's reference and make an offline viewer."""

import argparse
import base64
import math
from pathlib import Path

import numpy as np
from PIL import Image

from meridian.io import PACKAGE, checksum, dumps, local, read, write, write_json
from tools.light_study import CENTRE, FRAMES, LIGHTS, difference, witnesses

REGIONS = tuple(witnesses())


def load_capture(root, light, mode, samples, size, images, rows, used):
    measured = []
    expected = list(range(FRAMES)) if mode == "move" else list(CENTRE)
    if [r["index"] for r in rows] != expected:
        raise ValueError(f"{light}/{mode} missing or non-sequential frames")
    for row in rows:
        index = row["index"]
        base = f"{light}/{mode}/{index:03}"
        frame = local(root, base + ".png")
        sha = checksum(frame)
        if sha != row["png"]:
            raise ValueError(f"altered {base}.png")
        if sha not in images:
            if (
                frame.stat().st_size > 12 * 1024**2
                or sum(map(len, images.values())) + frame.stat().st_size * 4 / 3 > 240 * 1024**2
            ):
                raise ValueError("preview larger than 240 MiB, use fewer lines")
            with Image.open(frame) as im:
                if im.size != size or im.format != "PNG" or im.mode != "RGB":
                    raise ValueError("unexpected proof image")
                im.verify()
            images[sha] = base64.b64encode(frame.read_bytes()).decode("ascii")
        used.append(sha)
        if index in CENTRE:
            path = local(root, base + ".npz")
            if checksum(path) != row["readings"]:
                raise ValueError(f"altered {base}.npz")
            with np.load(path, allow_pickle=False) as archive:
                item = {k: archive[k] for k in REGIONS}
            if any(item[k].shape != (len(samples[k]), 2) for k in REGIONS):
                raise ValueError("unexpected number of light probes")
            measured.append(item)
    return {k: np.stack([item[k] for item in measured]) for k in REGIONS}


def compare(a, b, out, *, label_a="Ausgang", label_b="Variante"):
    labels = {"A": label_a.strip(), "B": label_b.strip()}
    if not all(1 <= len(s) <= 64 for s in labels.values()):
        raise ValueError("use short comparison labels (1 to 64 characters)")
    inputs = [a.resolve(), b.resolve()]
    out = out.resolve()
    measurements = out.with_suffix(".metrics.json")
    if measurements.resolve() in inputs:
        raise ValueError("choose a separate output for the comparison")
    studies = [read(path) for path in inputs]
    if out.suffix.lower() != ".html":
        raise ValueError("comparison output must be an .html file")
    if any(not s.get("valid") or s["frames_compared"] != list(CENTRE) for s in studies):
        raise ValueError("each study must first pass its own replay and gray ordering checks")
    chart = studies[1]["chart"]
    if studies[0]["chart"] != chart or len(set(chart["camera_sha256"].values())) != 1:
        raise ValueError("need the same geometry, camera and lighting plan")
    first = studies[0]["results"]["sun"]["move"]["settings"]
    fine = studies[1]["results"]["sun"]["reference"]["settings"]
    if fine["samples"] <= first["samples"] or fine != {**first, "samples": fine["samples"]}:
        raise ValueError("only the sampling count may differ for the reference")
    h = first["height"]
    if type(h) is not int or h < 144 or h > 1080:
        raise ValueError("the offline viewer supports 144–1080 lines")
    size = (2 * round(h * 8 / 9), h)
    images = {}
    summary = dict(
        version=1,
        frames=FRAMES,
        window=list(CENTRE),
        camera=chart["camera_sha256"]["sun"],
        settings=first,
        reference=fine["samples"],
        sources=[checksum(path) for path in inputs],
        labels=labels,
        lights={},
    )
    samples = witnesses()
    for name in LIGHTS:
        rows = {}
        traces = {}
        for label, j, mode in (("A", 0, "move"), ("B", 1, "move"), ("R", 1, "reference")):
            stream = studies[j]["results"][name][mode]
            if stream["settings"] != (first if mode == "move" else fine):
                raise ValueError("match resolution, sample count, shutter and GI")
            frames = stream["frames"]
            if not all(math.isfinite(f["seconds"]) and f["seconds"] >= 0 for f in frames):
                raise ValueError("invalid render time")
            used = []
            traces[label] = load_capture(inputs[j].parent, name, mode, samples, size, images, frames, used)
            rows[label] = dict(
                images=used,
                renderer=stream["gpu"],
                key=frames[0]["key"],
                seconds=float(np.median([f["seconds"] for f in frames[1:]])),
                gray=[f["chart"]["gray"]["median"] for f in frames],
            )
        metrics = {
            label: {k: difference(traces[label][k], traces["R"][k]) for k in REGIONS}
            for label in ("A", "B")
        }
        summary["lights"][name] = dict(rows=rows, metrics=metrics)

    def asset(name):
        return (PACKAGE / "viewer" / ("light." + name)).read_text(encoding="utf-8")

    page = asset("html").replace("/*STYLES*/", asset("css")).replace("/*APP*/", asset("js"))
    data = dumps(dict(summary=summary, images=images)).replace("<", r"\u003c")
    write(out, page.replace("/*DATA*/", data))
    write_json(measurements, summary)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("a", type=Path)
    cli.add_argument("b", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--label-a", default="Ausgang")
    cli.add_argument("--label-b", default="Variante")
    opt = cli.parse_args()
    try:
        result = compare(opt.a, opt.b, opt.out.resolve(), label_a=opt.label_a, label_b=opt.label_b)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        cli.error(str(exc))
    print(dumps(dict(ok=True, file=opt.out, camera=result["camera"])))
