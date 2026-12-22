"""Tie high-quality endpoint frames to an exact previsualization and its camera track."""

import json
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .delivery import RenderJob, frame_list
from .guides import audit, require
from .io import checksum, local, write_json
from .proxy import calibration


def selected(p, profile, doc, extra=None):
    """Match the original world and check the nominal projection at every sample."""
    require(p.identity == doc["scene"] and p.geometry == doc["geometry"], "wrong scene or geometry")
    require(profile.portrait == doc["portrait"], "choose the same orientation as the proxy")
    require(p.scene.fps == doc["fps"], "proxy frame rate mismatch")
    rows = doc["samples"]
    selected = set(frame_list(p, extra)) if extra else set()
    require(selected <= {s["frame"] for s in rows}, "requested frame absent from reference")
    frames = {}
    for i, row in enumerate(rows):
        frame = row["frame"]
        require(p.rig.shot(frame) == row["shot"], f"shot mismatch at frame {frame}")
        cam = p.rig.camera(frame, profile.portrait)
        reference = calibration(cam, doc["size"])
        for key in reference:
            require(
                np.allclose(reference[key], row["camera"][key], atol=1e-6, rtol=1e-6),
                f"{key} mismatch at frame {frame}",
            )
        if frame in selected or row.get("endpoints"):
            frames[frame] = dict(
                frame=frame,
                sample=i,
                shot=row["shot"],
                endpoints=row.get("endpoints", []),
                camera=calibration(cam, profile.size),
            )
    return frames


def anchors(p, reference, out, profile, *, extra=None, cached_only=False, portable=False):
    """Export checksum-verified SDR stills, optionally with a copy of the exact controls."""
    source = Path(reference).resolve()
    src = local(source, "reference.json") if source.is_dir() else source
    out = Path(out).resolve()
    require(
        not out.exists() and not out.is_relative_to(src.parent) and not p.cache.is_relative_to(out),
        "use a new anchors directory separate from the reference and cache",
    )
    sha = checksum(src)
    verified = audit(src)
    doc = json.loads(src.read_text(encoding="utf-8-sig"))
    require(sha == checksum(src), "reference changed during validation")
    plan = selected(p, profile, doc, extra)
    from .production import Edit

    timeline = isinstance(p, Edit)
    job = p.render_job(profile) if timeline else RenderJob(p, profile)
    ids = list(plan)
    if cached_only:
        missing = job.pending(ids)
        if missing:
            return dict(ok=False, stage="cache", missing=missing)
        created = 0
    else:
        stats = job.render(ids)
        if timeline:
            created = sum(row["created"] for row in stats.values())
            require(not job.pending(ids), "incomplete edit after rendering source frames")
        else:
            created = stats["created"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".anchors-") as work:
        root = Path(work) / "output"
        root.mkdir()
        if portable:
            for name, expected in {**doc["files"], "reference.json": sha}.items():
                target = local(root, "reference/" + name)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(local(src.parent, name) if name != "reference.json" else src, target)
                require(checksum(target) == expected, f"source changed during copy: {name}")
        for frame, record in plan.items():
            dest = root / f"{frame:07d}.png"
            shutil.copyfile(job.file(frame), dest)
            actual = checksum(dest)
            require(actual == job.receipts[frame]["sha256"], f"frame changed during copy: {frame}")
            record.update(file=dest.name, sha256=actual)
        manifest = dict(
            version=1,
            scene=p.identity,
            geometry=p.geometry,
            fps=doc["fps"],
            portrait=profile.portrait,
            reference_sha256=sha,
            reference="reference/reference.json" if portable else None,
            controls_size=doc["size"],
            size=profile.size,
            profile=asdict(profile),
            segments=verified["segments"],
            samples=list(plan.values()),
            description="SDR PNG. K and camera_to_world describe the pinhole at the shutter centre. "
            "Film samples can include aperture blur, shutter motion and glass.",
        )
        write_json(root / "anchors.json", manifest)
        require(not out.exists(), "anchors destination now exists")
        root.rename(out)
    return dict(
        ok=True,
        manifest=out / "anchors.json",
        frames=len(ids),
        created=created,
        reused=len(ids) - created,
        segments=len(verified["segments"]),
        size=profile.size,
        portable=portable,
    )
