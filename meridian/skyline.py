"""Place a requested discharge in one free part of the sky shared by both shots."""

import math

import numpy as np

from .bolts import grow
from .io import digest
from .scout import Scout, trace
from .spec import Bolt

FORMATS = ("16x9", "9x16")


def proposals(views, seed):
    """Cloud positions are sampled in both focal planes, then fixed in world coordinates."""
    for side, (cam, aspect) in enumerate(views):
        gain = math.tan(math.radians(cam.fov) / 2)
        for i, x in enumerate(
            (0.33, 0.67, 0.5, 0.21, 0.79, 0.43, 0.57, 0.12, 0.88, 0.165, 0.835, 0.92, 0.08)
        ):
            for j, y in enumerate((0.085, 0.192, 0.295, 0.134)):
                ray = cam.ahead + gain * ((2 * x - 1) * aspect * cam.right + (1 - 2 * y) * cam.up)
                h = math.hypot(ray[0], ray[2])
                if h < 0.03 or not 0.027 < ray[1] / h < 1.6:
                    continue
                heading = ray / h
                right = np.array([-heading[2], 0.0, heading[0]])
                key = int(digest("sky-probe", seed, side, i, j)[:8], 16)
                rng = np.random.default_rng(key)
                distance = rng.uniform(1850.0, 2670.0)
                top = cam.eye + heading * distance
                bottom = cam.eye + heading * (distance * rng.uniform(0.94, 1.08))
                bottom[1] = cam.eye[1] - distance * 0.027
                bottom += right * rng.uniform(-0.255, 0.255) * (top[1] - bottom[1])
                if np.abs([top, bottom]).max() > 100000:
                    continue
                yield Bolt(
                    cloud_m=top.round(4),
                    ground_m=bottom.round(4),
                    seed=key,
                    branches=13,
                    wander=0.112,
                    radius_m=round(distance * 0.000384, 5),
                    radiance=199.0,
                )


def score_paths(points, cam, aspect, blockers, poses):
    """Ray-test one camera sample for every candidate. A small edge margin protects the core."""
    v = points - cam.eye
    depth = v @ cam.ahead
    scale = math.tan(math.radians(cam.fov) / 2) * np.maximum(depth, 0.001)
    x = 0.5 + 0.5 * (v @ cam.right) / (scale * aspect)
    y = 0.5 - 0.5 * (v @ cam.up) / scale
    covered = (depth > 0.0) & (x > 0.039) & (x < 0.961) & (y > 0.04) & (y < 0.94)
    good = np.zeros(covered.shape, bool)
    if covered.any():
        rays = v[covered].copy()
        far = np.minimum(np.linalg.norm(rays, axis=1), 1600.0)
        rays /= np.linalg.norm(rays, axis=1)[:, None]
        visible = np.ones(len(rays), bool)
        for name, tree in blockers.items():
            visible &= trace(tree, poses.get(name), cam.eye, rays) >= far
            if not visible.any():
                break
        good[covered] = visible
    # A visible channel can still graze a roof or a nearby trunk and read
    # like a strike on that object. Probe the two sides and the space
    # underneath, ignoring the distant horizon where it should disappear.
    open_margin = good & (x > 0.074) & (x < 0.926)
    if good.any():
        d = 2.0 * scale[good, None] * min(1.0, aspect)
        for offset in (-0.059 * cam.right, 0.059 * cam.right, -0.046 * cam.up):
            rays = v[good] + d * offset
            rays /= np.linalg.norm(rays, axis=1)[:, None]
            for name, tree in blockers.items():
                open_margin[good] &= trace(tree, poses.get(name), cam.eye, rays) >= 64.0
    margin = open_margin.sum(1)
    count = good.sum(axis=1)
    span = np.maximum(0.0, np.where(good, y, 0.0).max(1) - np.where(good, y, 1.0).min(1))
    # A small hole in foliage can expose a few isolated vertices. Prefer an
    # uninterrupted length of channel over the same number of scattered hits.
    run = np.zeros(len(points), int)
    longest = run.copy()
    for col in good.T:
        run = np.where(col, run + 1, 0)
        longest = np.maximum(longest, run)
    # Prefer the visible glow where the channel emerges from the cloud.
    # A portrait lens often sees higher into the sky than the wide lens.
    return dict(clear=count, chain=longest, height=span, origin=good[:, 0], margin=margin)


def weather_view(project, scout, t):
    f = max(0.0, min(float(project.scene.length - 1), t))
    shot = project.rig.shot(f)
    poses = project.rig.matrices(f)
    scout.pose_trees(f)
    views = [
        (project.rig.camera(f, tall, shot, poses), 9 / 16 if tall else 16 / 9) for tall in (False, True)
    ]
    return dict(frame=f, shot=shot, views=views, poses=poses, trees=scout.blockers.copy())


def stats(points, view):
    return [score_paths(points, c, a, view["trees"], view["poses"]) for c, a in view["views"]]


def choose(project, flash, scout, clock, fixed=None):
    """Place only when the main flash is visible at both lenses. Audit the echo separately."""
    fps = project.scene.fps
    at = (flash.at_s - clock) * fps
    if not 0 <= at < project.scene.length:
        return dict(at_s=flash.at_s, status="outside", applied=False)
    peak = weather_view(project, scout, at)
    scheduled = [peak]
    echo = at + flash.echo_s * fps
    if echo < project.scene.length:
        scheduled.append(weather_view(project, scout, echo))
    key = int(digest("strike", project.scene.seed, flash.at_s)[:8], 16)
    candidates = [fixed] if fixed is not None else list(proposals(peak["views"], key))
    info = dict(
        at_s=flash.at_s,
        shot=peak["shot"],
        frame=peak["frame"],
        candidates=len(candidates),
        status="no_common_sky",
        applied=False,
    )
    if not candidates:
        return info
    points = np.array(
        [
            grow(b.model_copy(update={"branches": 0}), project.scene.seed)[0].vertices[::4]
            for b in candidates
        ]
    )
    quality = [stats(points, s) for s in scheduled]
    rank = np.zeros(len(candidates))
    valid = np.ones(len(candidates), bool)
    for k, item in enumerate(quality):
        values = []
        for d in item:
            if k == 0:
                valid &= (d["chain"] >= 7) & (d["height"] >= 0.046)
            separation = d["margin"] / np.maximum(1, d["clear"])
            values.append(
                0.6 * d["chain"]
                + 0.4 * d["clear"]
                + 75 * d["height"]
                + 20 * d["origin"]
                + 16.0 * separation
                + 21.0 * (separation >= 0.975)
            )
        rank += (0.24 if k else 1.0) * (np.min(values, 0) + 0.2 * np.mean(values, 0))
    best = int(np.argmax(np.where(valid if valid.any() else True, rank, -1.0)))
    details = []
    for view, both in zip(scheduled, quality, strict=True):
        sample = dict(shot=view["shot"], frame=view["frame"])
        for name, k in zip(FORMATS, both, strict=True):
            sample[name] = dict(
                samples=points.shape[1],
                origin_clear=bool(k["origin"][best]),
                clear=int(k["clear"][best]),
                open_margin=int(k["margin"][best]),
                longest=int(k["chain"][best]),
                height=round(float(k["height"][best]), 6),
            )
        details.append(sample)
    info["probes"] = details
    if valid[best]:
        info.update(status="placed", applied=True, bolt=candidates[best].model_dump(mode="json"))
    return info


def directions(plan):
    """Only physical directions and optics belong to the signature. Framing is a shot decision."""
    return [(e["at_s"], e.get("bolt")) for e in plan]


def locked(requested, record):
    """Validate a previous solution without trusting any of its visibility diagnostics."""
    rows = record.get("lightning")
    if not isinstance(rows, list) or len(rows) != len(requested):
        raise ValueError("missing lightning decisions in --match")
    result = {}
    for item in rows:
        if not isinstance(item, dict):
            raise ValueError("invalid lightning decision in --match")
        t = item.get("at_s")
        if type(t) not in (int, float) or t not in requested or t in result:
            raise ValueError("different lightning times in --match")
        result[t] = Bolt.model_validate(item["bolt"]) if "bolt" in item else None
    return result


def place(project, requested, frozen=None):
    """Resolve sky directions after coverage. Leave the cameras and existing explicit bolts alone."""
    env = project.scene.environment
    clock = env.rain.offset_s if env.rain else 0.0
    shot = project.scene.shots[0].id
    scout = Scout(project, shot, project.rig.order[0].id, [])
    changes = []
    for flash in env.weather.flashes:
        if flash.at_s not in requested:
            continue
        if flash.bolt is not None:
            raise ValueError(f"{flash.at_s}: visible flash already has a fixed channel")
        if frozen is None:
            info = choose(project, flash, scout, clock)
        elif (fixed := frozen[flash.at_s]) is None:
            # Even a light-only decision is part of an approved sky.
            info = dict(at_s=flash.at_s, applied=False, status="matched_light_only")
        else:
            info = choose(project, flash, scout, clock, fixed=fixed)
            if info["status"] == "no_common_sky":
                info["status"] = "matched_hidden"
            elif info["status"] == "placed":
                info["status"] = "matched"
            info.update(applied=True, bolt=fixed.model_dump(mode="json"))
        changes.append(info)
        if info["applied"]:
            flash.bolt = Bolt.model_validate(info["bolt"])
    if any(change["applied"] for change in changes):
        project.identity = digest(project.scene, project.refs)
    return changes
