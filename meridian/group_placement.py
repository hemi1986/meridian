"""Joint fit for a light, its subject, and an optional neighbouring prop.

The ordinary packer is still the authority on pins, occupied surfaces, and
clearance. The calculation here proposes additional feasible positions for
the whole group, so that a later prop can influence earlier placements.
"""

from dataclasses import replace
from itertools import product

import numpy as np

from .layout import EPS, NEIGHBOUR_TOLERANCE, arrange

# Prefer a well-aligned row while allowing small offsets to improve light.
STAGGER_WEIGHT = 3.0


def domain(item, shelf):
    if item.at is not None:
        return np.array([item.at, item.at])
    return np.reshape(item.bounds(shelf), (2, 2))


def bands(z, x, obstacle, profile=None, offset=None):
    """Split a depth interval at the edges of an open exclusion box."""
    low, high = z
    a, b, c, d = obstacle
    if profile:
        span = profile.depth(x + offset[0])
        if span is None:
            yield low, high
            return
        b, d = np.subtract(span, offset[1])
    if profile or a + EPS < x < c - EPS:
        if low <= b + EPS:
            yield low, min(high, b)
        if high >= d - EPS:
            yield max(low, d), high
    else:
        yield low, high


def targets(source, local, goal, area, profile, offset):
    """Feasible offsets for the subject and optional neighbour.

    Work in a frame where the neighbour's *desired* offset has already
    been subtracted. X must agree exactly. Along Z we can stagger the two
    props to get past the foot of the lamp. The minimum stagger is the
    distance between two intervals, also limited by the absolute positions
    of pins or zones on the table.
    """
    box, block = local[0]
    other, skip = local[-1]
    lo = np.maximum(box[0] - source[1], goal - area)
    hi = np.minimum(box[1] - source[0], goal + area)
    left, bottom = other[0] - source[1]
    right, top = other[1] - source[0]
    x0 = max(lo[0], left)
    x1 = min(hi[0], right)
    if x1 < x0 - EPS or hi[1] < lo[1] - EPS or bottom > top + EPS:
        return
    # Only rectangle edges and the aim are needed for rectangular
    # footprints. Sample additional lateral positions along a curved foot.
    xs = {goal[0], x0, x1, block[0], block[2], skip[0], skip[2]}
    if profile:
        xs.update(np.linspace(x0, x1, 17))
    for x in sorted(xs):
        if not x0 - EPS <= x <= x1 + EPS:
            continue
        first = bands((lo[1], hi[1]), x, block)
        second = bands((bottom, top), x, skip, profile, offset)
        for (a, b), (c, d) in product(first, second):
            start = max(c - b, other[0, 1] - box[1, 1])
            end = min(d - a, other[1, 1] - box[0, 1])
            if start > end + EPS:
                continue
            # For fixed shift the best depth is the clamped beam centre.
            # The squared loss on this segment has just three possible
            # stationary points, plus the two endpoints.
            if start <= NEIGHBOUR_TOLERANCE and end >= -NEIGHBOUR_TOLERANCE:
                start = max(start, -NEIGHBOUR_TOLERANCE)
                end = min(end, NEIGHBOUR_TOLERANCE)
            for vertex in (0.0, (c - goal[1]) / (1 + STAGGER_WEIGHT), (d - goal[1]) / (1 + STAGGER_WEIGHT)):
                shift = min(end, max(start, vertex))
                depth = min(b, d - shift, max(goal[1], a, c - shift))
                yield np.array([x, depth]), shift


def options(shelf, items, key, light, near, preferred, additional):
    """Solve in relative coordinates before translating the group.

    Let s be the lamp centre and d the book centre minus s. A neighbour
    starts at s+d+u. Minimise alignment and beam errors within the
    allowed tolerance, then keep the lamp near its preferred zone.
    """
    base = items[light.partner]
    source = domain(base, shelf)
    home = np.mean(source, axis=0)
    if base.name in preferred and base.at is None:
        try:
            home = np.mean(domain(replace(base, zone=preferred[base.name]), shelf), axis=0)
        except ValueError:
            pass  # A default zone can be narrower than a turned lamp.
    subject = items[key]
    goal = np.array(light.offset)
    area = np.array(subject.size) / 2
    partners = [k for k, q in sorted(near.items()) if q.partner == key]
    if len(partners) > 1:
        return  # The general packer handles larger groups.

    displacements = [np.zeros(2)]
    if partners:
        displacements = [np.subtract(p, home + goal) for p in near[partners[0]].choices(home + goal)]
    for displacement in displacements:
        names = [key, *partners]
        local = []
        for i, name in enumerate(names):
            offset = displacement * i
            rect = base.box(0.0, 0.0)
            mask = light if name == key else additional.get((name, base.name))
            lo, hi = np.reshape(mask.occupied(rect) if mask else rect, (2, 2))
            gap = np.array(items[name].size) / 2 + shelf.gap
            obstacle = (*np.subtract(lo - gap, offset), *np.subtract(hi + gap, offset))
            local.append((domain(items[name], shelf) - offset, obstacle))
        profile = additional.get((partners[0], base.name)) if partners else None
        for delta, shift in targets(source, local, goal, area, profile, displacement):
            offsets = {}
            a, b = source
            for i, (name, (box, _)) in enumerate(zip(names, local, strict=True)):
                target = delta + [0, i * shift]
                offsets[name] = target + displacement * i
                a, b = np.maximum(a, box[0] - target), np.minimum(b, box[1] - target)
            if np.any(b < a - EPS):
                continue
            root = np.clip(home, a, b)
            positions = {base.name: tuple(root)}
            for name, offset in offsets.items():
                positions[name] = tuple(root + offset)
            error = delta - goal
            cost = float(error @ error + STAGGER_WEIGHT * shift**2)
            yield (
                (max(0.0, abs(shift) - NEIGHBOUR_TOLERANCE), cost, float(np.linalg.norm(root - home))),
                positions,
            )


def pack(shelf, footprints, seed, fits, lights, near, preferred, extra=None, check_beam=None):
    """Retain the original layout when the directions already agree."""
    goals = lights | near
    additional = extra or {}

    def place(items):
        return arrange(shelf, items, seed, fit=fits, goals=goals, clearances=additional)

    if not lights and not preferred:
        return place(footprints)
    requested = [
        replace(i, zone=preferred[i.name]) if i.name in preferred and i.at is None else i
        for i in footprints
    ]
    try:
        default = place(requested)
    except ValueError:
        default = None
    positions = {}
    by_id = {i.name: i for i in footprints}
    for key, light in sorted(lights.items()):
        root = light.partner
        if root in goals or sum(q.partner == root for q in lights.values()) != 1:
            continue
        if default is not None:
            offset = np.subtract(default[key], default[root])
            ready = np.linalg.norm(offset - light.offset) < EPS
            anchored = all(
                any(np.linalg.norm(np.subtract(default[n], pos)) < EPS for pos in q.choices(default[key]))
                for n, q in near.items()
                if q.partner == key
            )
            if ready and anchored:
                continue
        candidates = sorted(
            options(shelf, by_id, key, light, near, preferred, additional), key=lambda q: q[0]
        )
        if not candidates:
            continue
        best = candidates[0]
        if check_beam and len(candidates) > 1:
            # Remove duplicate solutions at clamped endpoints before tracing.
            offsets = [tuple(np.subtract(p[key], p[root])) for _, p in candidates]
            unique, back = np.unique(np.array(offsets), axis=0, return_inverse=True)
            hits = check_beam(key, root, unique)[back.ravel()]
            best = next(
                (c for c, hit in zip(candidates, hits, strict=True) if hit and c[0][0] <= best[0][0] + EPS),
                best,
            )
        for name, p in best[1].items():
            if by_id[name].at is None:
                positions[name] = p
    if positions:
        pinned = [replace(i, at=positions[i.name]) if i.name in positions else i for i in footprints]
        try:
            return place(pinned)
        except ValueError:
            pass  # The actual support or another group can invalidate a proposal.
    return default if default is not None else place(footprints)
