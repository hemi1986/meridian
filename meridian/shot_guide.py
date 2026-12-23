"""Copy two projections from a resolved source shot into a reusable design guide."""

import re
import tempfile
from pathlib import Path

import numpy as np

from .artdirection import Guide
from .effects import transmittance
from .image_span import length
from .io import checksum, write_json, write_yaml
from .scout import Scout, trace


def projection(view, frame, portrait, target, span):
    """Measure one shutter centre using the same clearance tests as camera selection."""
    keys = list(dict.fromkeys([target, *(span or ())]))
    label = "9x16" if portrait else "16x9"
    aspect = 9 / 16 if portrait else 16 / 9
    poses = view.pose[frame]
    rig = view.p.rig
    camera = rig.camera(frame, portrait, matrices=poses)
    points = np.array([poses[k][:3, 3] for k in keys])
    samples = {}
    for key, point in zip(keys, points, strict=True):
        u, v, depth = camera.project(point, aspect)
        if depth <= 0.079 or min(u, v, 1 - u, 1 - v) < 0.025:
            raise ValueError(f"{label}: {key} behind camera or outside safe margin at frame {frame}")
        samples[key] = dict(uv=[float(u), float(v)], depth_m=float(depth))
    rays = points - camera.eye
    distances = np.linalg.norm(rays, axis=1)
    rays /= distances[:, None]
    nearest = np.full(len(keys), np.inf)
    blockers = [None] * len(keys)
    for name, tree in view.blockers.items():
        hit = trace(tree, poses.get(name), camera.eye, rays)
        for i in np.flatnonzero(hit < nearest):
            nearest[i] = hit[i]
            blockers[i] = name
    for i in np.flatnonzero(nearest + 0.0003 < distances):
        who = view.occluder(blockers[i], frame, camera.eye, rays[i], nearest[i])
        raise ValueError(
            f"{label}: {keys[i]} occluded by {who} at frame {frame}. Use a visible surface anchor"
        )
    cloud = rig.fx.all(frame) if rig.fx else None
    air = transmittance(cloud, camera.eye, points, view.p.scene.environment.haze)
    for key, amount in zip(keys, air, strict=True):
        samples[key]["transmission"] = float(amount)
        if amount < 0.55:
            raise ValueError(f"{label}: insufficient transmission for {key} at frame {frame}")
    # Output stores only image data. The new scene is free to change the move,
    # focal length, physical size, light, world transform and duration.
    record = dict(points=samples, fov_deg=float(camera.fov))
    shot = dict(screen=dict(at=samples[target]["uv"], basis="anchor"))
    if span:
        width = length([samples[key]["uv"] for key in span], aspect)
        if width < 0.005:
            raise ValueError(f"{label}: measured span smaller than 0.5 percent of the frame width")
        record["width"] = width
        shot["span"] = dict(anchors=span, width=width, adapt_lens=True)
    return record, shot


def shot_guide(project, frame, target, span=None, *, into=None, out=None):
    """A fixed composition for both formats. No images or lighting data are required."""
    rig = project.rig
    source = rig.shot(frame)
    if into is None:
        into = f"shot-{list(rig.spans).index(source) + 1:03}"
    if not re.fullmatch(r"shot-(?!000)[0-9]{3}", into):
        raise ValueError("use a destination shot ID from shot-001 to shot-999")
    dest = Path(out).resolve() if out is not None else None
    if dest is not None and (dest.exists() or project.cache.is_relative_to(dest)):
        raise ValueError("shot-guide requires a new output directory separate from the cache")
    if span is not None and (len(span) != 2 or span[0] == span[1]):
        raise ValueError("provide two different span anchors")
    poses = rig.matrices(frame)
    for key in [target, *(span or ())]:
        if key not in poses or "#" in key:
            raise ValueError(f"{source}: unknown visible anchor {key}")
    if (source, True) not in rig.lenses:
        raise ValueError(f"{source}: shot-guide needs both source camera formats")
    view = Scout(project, source, target, [])
    view.pose[frame] = poses
    view.pose_trees(frame)
    wide, take = projection(view, frame, False, target, span)
    tall, narrow = projection(view, frame, True, target, span)
    take.update(target=target, must_see=list(wide["points"]), portrait=narrow)
    doc = Guide(version=1, shots={into: take}).model_dump(
        mode="json", exclude_unset=True, exclude_none=True
    )
    evidence = dict(
        version=1,
        scene=project.identity,
        geometry=project.geometry,
        shot=source,
        frame=frame,
        local_frame=frame - rig.spans[source][0],
        into=into,
        target=target,
        span=span,
        landscape=wide,
        portrait=tall,
    )
    result = dict(guide=doc, measurement=evidence)
    if dest is not None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            root = Path(tmp) / "guide"
            write_yaml(root / "guide.yaml", doc)
            write_json(root / "capture.json", dict(**evidence, guide_sha256=checksum(root / "guide.yaml")))
            root.rename(dest)
        result["file"] = dest / "guide.yaml"
        result["capture"] = dest / "capture.json"
    return result
