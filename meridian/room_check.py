"""Check the particular wall requested in an interior, not just its object ID.

All four walls, floor, ceiling, trim and casework can share one mesh. A
silhouette test on that mesh alone cannot tell an index drawer from a
different wall. Sample pinhole rays through the staged *world* and classify
their nearest static hits. Glass colour, exposure and motion blur are separate
film checks. Results are geometric samples, not exact pixel masks.
"""

from math import radians, tan

import numpy as np

from .generators.reading import Plan
from .geo import unit


def owner_map(view):
    """Vertex intervals of the ordered static batch, through the BVH permutation."""
    start = 0
    bounds = {}
    for key, mesh in view.p.nodes.items():
        end = start + len(mesh.v)
        bounds[key] = (start, end)
        start = end
    if start != len(view.v):
        raise ValueError("room checks require a static scene")
    vertex = view.faces[:, 0]
    return {
        name: (vertex >= lo) & (vertex < hi)
        for name, (lo, hi) in bounds.items()
        if name in ("hall", "court-west", "court-east")
    }


def grid(tall):
    # Portrait and landscape probes cover the same fractional sensor area.
    u = 2 * (np.arange(23) + 0.5) / 23 - 1
    v = 2 * (np.arange(17) + 0.5) / 17 - 1
    x, y = np.meshgrid(v if tall else u, u if tall else v)
    return (x.ravel()[:, None] * (9 / 16 if tall else 16 / 9), y.ravel()[:, None])


def sample(view, owners, plan, target, camera, sensor):
    x, y = sensor
    s = tan(radians(camera.fov) / 2)
    rays = unit(camera.ahead + s * (x * camera.right + y * camera.up))
    info = np.full((len(rays), 3), -1.0)
    d, _ = view.trace(camera.eye[None, :], rays, info)
    tri = info[:, 0].astype(int)
    valid = (tri >= 0) & (d < 1400)
    near = camera.eye + rays * np.minimum(d[:, None], 1400)
    hit = valid & owners["hall"][tri]
    a, b, c = near.T
    if target.endswith("_window"):
        # Check both faces of the reveal, including opaque bars. Sky is a
        # valid view through the opening, but never counts as a building.
        sign = 1 if target == "right_window" else -1
        z = sign * plan.window(plan.windows // 2)
        depth = plan.width * 0.5 + 0.522
        speed = sign * rays[:, 0]
        exit_m = (depth - sign * camera.eye[0]) / np.maximum(speed, 1e-8)
        out = camera.eye + rays * exit_m[:, None]
        half = plan.depth / (2 * plan.windows) - 0.166
        through = (
            (speed > 0)
            & (exit_m < d)
            & (np.abs(out[:, 2] - z) < half)
            & (out[:, 1] > 0.955)
            & (out[:, 1] < plan.lintel)
        )
        key = "court-east" if sign > 0 else "court-west"
        outside = through & valid & owners[key][tri] if key in owners else None
        return float(through.mean()), None if outside is None else float(outside.mean())
    if target == "entrance":
        hit &= (c > plan.depth / 2) & (np.abs(a) < 1.17) & (b > 0.0) & (b < 2.712)
    elif target == "shelves":
        hit &= (c < -plan.depth / 2) & (np.abs(a) < plan.span / 2) & (b > 0.898) & (b < plan.top)
    elif target == "index":
        mid = plan.center((plan.stacks - 1) // 2)
        dx = mid - (plan.bay - 0.056) / 4
        hit &= (c < -plan.depth / 2) & (abs(a - dx) < (plan.bay - 0.068) / 4) & (abs(b - 0.497) < 0.122)
    else:
        raise ValueError(f"unknown room feature {target}")
    return float(hit.mean()), None


def inspect(root, work, report, view=None):
    from .project import Project
    from .studyview import View

    checks = {}
    shell = report["analysis"].get("architecture", {})
    if shell.get("asset") != "room.archive@1":
        return checks, view
    owners = None
    for shot, label in report["targets"].items():
        obj, _, target = label.partition(":")
        if obj != "hall" or target in ("", "center"):
            continue
        if view is None:
            view = View(Project(root / "shoot/sets/set", work))
        if owners is None:
            owners = owner_map(view)
            hall = view.p.rig.ids["hall"].params
            plan = Plan(hall["width"], hall["depth"], hall["height"])
        rig = view.p.rig
        start, stop = rig.spans[shot]
        record = checks[shot] = dict(target=target, min_fraction=0.024)
        for tag, tall in [("landscape", False), ("portrait", True)]:
            sensor = grid(tall)
            coverage, background = [], []
            for frame in range(start, stop):
                cam = rig.camera(frame, tall)
                fraction, street = sample(view, owners, plan, target, cam, sensor)
                coverage.append(fraction)
                if street is not None:
                    background.append(street)
            row = record[tag] = dict(
                frames=stop - start,
                rays_per_frame=len(sensor[0]),
                minimum=min(coverage),
                weakest=start + int(np.argmin(coverage)),
            )
            if background:
                row["court_minimum"] = min(background)
            flags = {}
            if row["minimum"] < record["min_fraction"]:
                flags["feature"] = start + next(
                    i for i, v in enumerate(coverage) if v < record["min_fraction"]
                )
            if background and not max(background):
                flags["no_court"] = start
            if flags:
                row["first_failures"] = flags
                report["analysis"]["review"].append(
                    dict(
                        shot=shot,
                        object=label,
                        issue="room_visibility",
                        format=tag,
                        first_failures=flags,
                        frame=min(flags.values()),
                    )
                )
    return checks, view
