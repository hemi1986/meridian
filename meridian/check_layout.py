"""Independent measurements on the compiled rigid set, in metres."""

from itertools import combinations

import numpy as np

from .briefing import source_file
from .clearance import physical
from .discovery import evidence, lines
from .passage import Body, touches

AXES = ("width", "height", "depth")


def instances(ledger):
    """Placements in a surface ledger are local to the support, never world positions."""
    placed = {}

    def collect(host, items):
        for label, item in items.items():
            for member in item["members"]:
                placed[member] = (host, label)

    collect("floor", ledger["placements"])
    for surface, data in ledger["surfaces"].items():
        collect(surface, data["items"])
    return placed


def contact(points, support, limit):
    """Measure foot vertices in the datum of a finite, possibly rotated support."""
    pose, origin, size = support
    local = (points - pose[:3, 3]) @ pose[:3, :3] - origin
    bottom = float(local[:, 1].min())
    foot = local[local[:, 1] <= bottom + limit][:, [0, 2]]
    inside = bool(np.any((np.abs(foot) <= np.asarray(size) * 0.5 + limit).all(axis=1)))
    return bottom, inside


def deviation(size, expected, tolerances):
    return [k for k, target in expected.items() if abs(size[k] - target) > target * tolerances[k] + 1e-6]


def intersections(boxes, poses, nodes, limit):
    """An overlap of boxes only schedules a test. Require contact of real mesh triangles."""
    bodies = {}
    for a, b in combinations(sorted(boxes), 2):
        loa, hia = boxes[a]
        lob, hib = boxes[b]
        shared = np.minimum(hia, hib) - np.maximum(loa, lob)
        if np.any(shared <= limit):
            continue
        for key in (a, b):
            if key not in bodies:
                bodies[key] = Body(nodes[key])
        r = poses[a][:3, :3].T
        transform = np.column_stack((r @ poses[b][:3, :3], r @ (poses[b][:3, 3] - poses[a][:3, 3])))
        hit = touches(bodies[a], bodies[b], transform, transform)
        if hit:
            yield dict(
                code="intersection",
                object=a,
                other=b,
                face=hit["face"],
                other_face=hit["obstacle_face"],
                box_overlap_m=shared.tolist(),
            )


def layout(root, source, doc, project, ledger, plan):
    guide = source.guide
    _, hosts, _ = evidence(lines(doc, source_file(root / "Storyboard.md")), guide.props)
    placed = instances(ledger)
    poses = project.rig.matrices(0)
    supports = {"floor": (np.eye(4), np.zeros(3), ledger["floor"]["size"])}
    for key, surface in source.venue.surfaces.items():
        supports[key] = (poses[surface.on], np.array(ledger["surfaces"][key]["origin_m"]), surface.size)
    objects, boxes, issues = {}, {}, []
    groups = {}
    for name in project.nodes:
        label = placed.get(name, (None, name))[1]
        groups.setdefault(label, []).append(name)
    for key in sorted(plan.objects.keys() - groups.keys() - project.nodes.keys()):
        issues.append(dict(code="missing_object", object=key))
    for name, mesh in project.nodes.items():
        host, label = placed.get(name, (None, name))
        rule = plan.objects.get(name) or plan.objects.get(label)
        entry = guide.props.get(label)
        explicit = guide.objects.get(label)
        if host is None and not rule and not entry and not (explicit and explicit.pos):
            continue
        local = mesh.v[np.unique(mesh.f[physical(mesh)]), :3].astype(float)
        if not len(local):
            issues.append(dict(code="empty_mesh", object=name))
            continue
        world = local @ poses[name][:3, :3].T + poses[name][:3, 3]
        boxes[name] = (world.min(0), world.max(0))
        size = dict(zip(AXES, np.ptp(local, axis=0).tolist()))
        need = entry.need if entry else None
        expected = dict(need.size_m) if need else {}
        tolerances = {k: need.tolerance for k in expected}
        if rule:
            expected.update(rule.size_m)
            tolerances.update({k: rule.tolerance for k in rule.size_m})
        wrong = deviation(size, expected, tolerances)
        if wrong:
            issues.append(dict(code="scale", object=name, axes=wrong, expected_m=expected, actual_m=size))
        goals = sorted(hosts[label])
        target = rule.on if rule and rule.on else goals[0] if len(goals) == 1 else None
        opt = guide.objects.get(label)
        if not target and len(goals) > 1:
            issues.append(dict(code="ambiguous_support", object=name, choices=goals))
        actual = host or "world"
        if host is None and target in supports:
            # World coordinates can legitimately put a freestanding object on a support.
            gap, inside = contact(world, supports[target], plan.contact_m)
            if inside and abs(gap) <= plan.contact_m:
                actual = target
        if target and target != actual:
            issue = dict(code="support", object=name, actual=actual, expected=target)
            # Never override a declared attachment or invent a placement for a suspended prop.
            if (
                entry
                and "on" not in entry.model_fields_set
                and host == "floor"
                and (target in supports or target in project.nodes)
                and target in ("table", "drawers", "room")
                and not (opt and (opt.pos or opt.on or opt.zone))
                and len(groups[label]) == 1
            ):
                issue["suggestion"] = dict(path=f"props.{label}.on", value=target)
            issues.append(issue)
        row = dict(
            group=label,
            size_m=size,
            expected_m=expected,
            tolerance=tolerances,
            support=actual,
            story_support=goals,
            expected_support=target,
            gap_m=None,
        )
        datum = host or target
        if datum in supports:
            gap, inside = contact(world, supports[datum], plan.contact_m)
            row.update(gap_m=gap, foot_supported=inside)
            if abs(gap) > plan.contact_m:
                issues.append(dict(code="floating" if gap > 0 else "sunk", object=name, gap_m=gap))
            if not inside:
                issues.append(dict(code="off_support", object=name, support=datum))
        objects[name] = row
    issues.extend(intersections(boxes, poses, project.nodes, plan.contact_m))
    return objects, groups, issues
