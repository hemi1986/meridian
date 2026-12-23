"""Place a prop in a lamp's beam and check the result after assembly.

All packing quantities use the support's horizontal frame. Only the lamp
and its named subject or the subject's directly attached neighbour
may share projected space below an overhang.
"""

import numpy as np

from .layout import EPS, PlacementGoal
from .prop_clearance import Clearance


def mounted(env, key):
    # Venue requires a single panel on the source's root or a named socket.
    return next(s for s in env.panels if s.attach and s.attach.partition(":")[0] == key)


def lower_points(project, source, pose, foot, height):
    """Enclose every triangle whose lowest point can reach the subject.

    Retaining whole crossing triangles is conservative even with inclined
    faces, long edges or a disconnected model. Never rely on vertex height
    alone to discard part of a triangle that crosses the limit.
    """
    corners = []
    for name in source.ids:
        if not project.rig.static[name]:
            return None
        mesh = project.nodes[name]
        m = pose[name]
        points = mesh.v[:, :3] @ m[:3, :3].T + (m[:3, 3] - foot)
        faces = mesh.f
        active = points[faces, 1].min(axis=1) <= height + EPS
        if active.any():
            corners.append(points[np.unique(faces[active])][:, [0, 2]])
    if not corners:
        return None
    return np.vstack(corners)


def envelope(corners):
    return tuple(map(float, (*corners.min(0), *corners.max(0))))


def lower_envelope(project, source, pose, foot, height):
    points = lower_points(project, source, pose, foot, height)
    return envelope(points) if points is not None else None


def goals(project, items, bounds, gap, unavailable=None):
    requests = {g.name: g.instruction.lit_by for g in items if g.instruction.lit_by}
    if not requests:
        return {}
    pose = project.rig.matrices(0)
    by_name = {g.name: g for g in items}
    out = {}
    for prop, name in requests.items():
        low, high = bounds[name]
        foot = (low + high) / 2
        foot[1] = low[1]
        height = bounds[prop][1, 1] - bounds[prop][0, 1]
        panel = mounted(project.scene.environment, name)
        m = pose[panel.attach]
        center = m[:3, :3] @ panel.pos + (m[:3, 3] - foot)
        beam = m[:3, :3] @ np.subtract(panel.aim, panel.pos)
        if beam[1] >= -EPS or center[1] <= height + EPS:
            if unavailable is None:
                raise ValueError(f"{prop}: {name} must shine down from above the prop")
            unavailable[prop] = dict(
                source=name,
                reason="above_light" if center[1] <= height + EPS else "aim_not_down",
                emitter_height_m=float(center[1]),
                subject_height_m=float(height),
            )
            continue
        ideal = center + beam * ((height - center[1]) / beam[1])
        reduced = lower_envelope(project, by_name[name], pose, foot, height + gap)
        out[prop] = PlacementGoal(name, (float(ideal[0]), float(ideal[2])), reduced)
    return out


def neighbour_masks(project, groups, bounds, lights, near, gap):
    """Test a low neighbour against the same lamp, at its own height."""
    extra = {}
    if not lights or not near:
        return extra
    poses = project.rig.matrices(0)
    by_name = {g.name: g for g in groups}
    for key, goal in near.items():
        link = lights.get(goal.partner)
        if not link:
            continue
        name = link.partner
        lo, hi = bounds[name]
        foot = (lo + hi) / 2
        foot[1] = lo[1]
        height = bounds[key][1, 1] - bounds[key][0, 1]
        base = lower_points(project, by_name[name], poses, foot, height + gap)
        center = bounds[key].mean(0)
        prop = lower_points(project, by_name[key], poses, center, np.inf)
        if base is not None and prop is not None:
            bound = PlacementGoal(name, (0, 0), envelope(base))
            extra[key, name] = Clearance.between(bound, base, prop, gap)
    return extra


def describe(goal, subject, light):
    """Compare the beam to the top of the measured envelope, including pins."""
    target = np.add(light["center_m"], goal.offset)
    lo, hi = np.array([subject["lower_m"], subject["upper_m"]])[:, [0, 2]]
    full = np.array([light["lower_m"], light["upper_m"]])[:, [0, 2]]
    low, high = np.reshape(goal.occupied(full.ravel()), (2, 2))
    clearance = np.maximum(0, np.maximum(low - hi, lo - high))
    return dict(
        source=goal.partner,
        axis_m=target.tolist(),
        offset_m=float(np.linalg.norm(target - subject["center_m"])),
        on_target=bool(((lo - EPS <= target) & (target <= hi + EPS)).all()),
        overhang=bool(((hi > full[0]) & (lo < full[1])).all()),
        clearance_m=float(np.linalg.norm(clearance)),
        obstacle_m=[low.tolist(), high.tolist()],
    )


def probe(view, mount, origin, item, panel, n=5):
    """Sample direct light just over the middle 60% of the upper envelope.

    A diffuse white witness plane separates geometric placement from the
    prop's reflectance. This is a geometric test, not photometry in lux.
    """
    from .geo import unit
    from .light import card_data

    project = view.p
    m = project.rig.matrices(0)
    env = project.scene.environment
    card = card_data([panel], np.eye(4), m, levels=env.levels(0))[0].astype(float)
    up = mount[:3, 1]
    lo, hi = np.array([item["lower_m"], item["upper_m"]])
    at = (np.arange(n) + 0.5) / n - 0.5
    grid = np.column_stack([a.ravel() for a in np.meshgrid(at, at)])
    points = np.tile((lo + hi) / 2, (len(grid), 1))
    points[:, [0, 2]] += grid * 0.6 * (hi - lo)[[0, 2]]
    points[:, 1] = hi[1] + 0.0004
    world = (points + origin) @ mount[:3, :3].T + mount[:3, 3]
    starts = np.repeat(world, len(grid), axis=0)
    ends = card[0, :3] + grid @ card[1:3, :3]
    delta = np.tile(ends, (len(grid), 1)) - starts
    distance = np.maximum(1e-8, np.linalg.norm(delta, axis=1))
    rays = delta / distance[:, None]
    normal = unit(np.cross(card[1, :3], card[2, :3]))
    incident = np.maximum(0, rays @ normal)
    weight = incident * np.maximum(0, rays @ up) * card[0, 3] / distance**2
    if panel.cone_deg:
        uv = (rays @ unit(card[1:3, :3]).T) * card[1:3, 3] / np.maximum(incident[:, None], 1e-8)
        r2 = np.sum(uv**2, axis=1)
        alpha = np.clip((r2 - 0.42) / 0.58, 0.0, 1.0)
        weight *= (1 - alpha**2 * (3 - 2 * alpha)) / (1 + 0.8 * r2)
    hit, _ = view.trace(starts, rays)
    visible = hit >= distance - 0.0001
    energy = float(card[3, :3] @ [0.2126, 0.7152, 0.0722])
    peak = float(np.mean(weight) * energy)
    result = float(np.mean(weight * visible) * energy)
    return dict(
        emitter_m=((card[0, :3] - mount[:3, 3]) @ mount[:3, :3] - origin).tolist(),
        rays=len(starts),
        clear_rays=int(visible.sum()),
        grid=(np.mean((weight * visible).reshape(n, n, n * n), axis=2) * energy).tolist(),
        relative_light=result,
        unblocked_light=peak,
        visibility=result / peak if peak > 0 else None,
    )


def beam_filter(project, groups, bounds):
    """Test candidate translations against the unplaced subject itself.

    All rotations are fixed. Transforming the rays back into the stored
    mesh has the same effect as moving and reindexing all of its faces.
    The final world-space test also checks occlusion by other objects.
    """
    by_name = {g.name: g for g in groups}

    def hit(subject, source, offsets):
        from .geo import unit
        from .light import accel
        from .studyprint import Imported, trace_cutouts

        pose = project.rig.matrices(0)
        panel = mounted(project.scene.environment, source)
        m = pose[panel.attach]
        a, b = bounds[source]
        base = (a + b) * 0.5
        base[1] = a[1]
        a, b = bounds[subject]
        center = (a + b) * 0.5
        center[1] = a[1]
        starts = np.tile(m[:3, :3] @ panel.pos + (m[:3, 3] - base) + center, (len(offsets), 1))
        starts[:, [0, 2]] -= offsets
        direction = unit(m[:3, :3] @ np.subtract(panel.aim, panel.pos))
        visible = np.zeros(len(offsets), dtype=bool)
        for part in by_name[subject].ids:
            if not project.rig.static[part]:
                return np.ones(len(offsets), dtype=bool)
            mesh = project.nodes[part]
            keep = ~np.isin(mesh.v[mesh.f[:, 0], 11], [6, 16])
            if not keep.any():
                continue
            nodes, tris, order = accel(mesh, project.cache, project.materials, ordered=True)
            imported = Imported(mesh, mesh.f[keep][order], project.materials) if project.materials else None
            transform = pose[part]
            local = (starts - transform[:3, 3]) @ transform[:3, :3]
            rays = np.tile(direction @ transform[:3, :3], (len(local), 1))
            distance, _ = trace_cutouts(local, rays, nodes, tris, imported)
            visible |= distance < 1400
        return visible

    return hit


def first_hit(view, panel, members, mount, origin):
    """Trace the optical axis through the actual final static triangles."""
    from .geo import unit
    from .impressions import vertex_ranges

    project = view.p
    m = project.rig.matrices(0)[panel.attach]
    center = m[:3, :3] @ panel.pos + m[:3, 3]
    ray = unit(m[:3, :3] @ np.subtract(panel.aim, panel.pos))
    info = np.full((1, 3), -1.0)
    distance, _ = view.trace(center[None, :], ray[None, :], info)
    face = int(info[0, 0])
    if face < 0:
        return dict(target=False, object=None)
    vertex = view.faces[face, 0]
    ranges = vertex_ranges(project, {"@world": 0})
    name = next(k for k, (_, a, b) in ranges.items() if a <= vertex < b)
    point = (center + distance[0] * ray - mount[:3, 3]) @ mount[:3, :3] - origin
    return dict(target=name in members, object=name, point_m=point.tolist(), distance_m=float(distance[0]))


def verify(project, surfaces):
    """Confirm real visibility in rigid sets at the opening state."""
    selected = [(s, r) for s in surfaces.values() for r in s["items"].values() if "light" in r]
    if not selected or set(project.draws) != {"@world"}:
        return
    from .studyview import View

    view = View(project)
    matrices = project.rig.matrices(0)
    for surface, row in selected:
        report = row["light"]
        panel = mounted(project.scene.environment, report["source"])
        mount = matrices[surface["on"]]
        origin = np.asarray(surface["origin_m"])
        report["axis_hit"] = first_hit(view, panel, row["members"], mount, origin)
        report["probe"] = probe(view, mount, origin, row, panel)


def summarize(ledger, review):
    result = {}
    for key, surface in ledger["surfaces"].items():
        for name, row in surface["items"].items():
            if unavailable := row.get("unavailable_light"):
                result[name] = dict(on=key, center_m=row["center_m"], **unavailable)
                review.append(
                    dict(
                        issue="prop_lighting",
                        object=name,
                        source=unavailable["source"],
                        reason=unavailable["reason"],
                    )
                )
                continue
            if "light" not in row:
                continue
            info = row["light"]
            result[name] = dict(on=key, center_m=row["center_m"], **info)
            q = info.get("probe")
            reason = None
            if not info["on_target"]:
                reason = "outside_beam_axis"
            elif not q:
                reason = "unchecked_motion"
            elif q["unblocked_light"] <= 0:
                reason = "no_light"
            elif q["visibility"] < 0.5:
                reason = "obstructed"
            elif info.get("axis_hit", {}).get("target") is False:
                reason = "missed_surface"
            if reason:
                review.append(
                    dict(issue="prop_lighting", object=name, source=info["source"], reason=reason)
                )
    return result
