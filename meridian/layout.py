"""A metric ground plane shared by the set, surveyed points and prop packing.

No model calls. The four reference corners must lie on the *same* plane.
Positions are footprint centres, not mesh pivots.
"""

import math
import random
from dataclasses import dataclass
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator

from .io import digest
from .spec import Name, Record, RefId

Pair = tuple[float, float]
Rect = tuple[float, float, float, float]
Distance = Annotated[float, Field(gt=0.01, le=500)]
Zone = Literal[
    "any",
    "back-left",
    "back",
    "back-right",
    "left",
    "center",
    "right",
    "front-left",
    "front",
    "front-right",
]
ZONES = (
    ("back-left", "back", "back-right"),
    ("left", "center", "right"),
    ("front-left", "front", "front-right"),
)
EPS = 1e-7
NEIGHBOUR_TOLERANCE = 0.04


class Survey(Record):
    """Image positions of back left, back right, front right, front left, in that order."""

    source: RefId
    corners: tuple[Pair, Pair, Pair, Pair]

    def transform(self, size, pixels):
        points = np.asarray(self.corners)
        if np.any(points < 0) or np.any(points > np.subtract(pixels, 1)):
            raise ValueError(f"{self.source}: surveyed corners must be inside the source image")
        edge = np.roll(points, -1, axis=0) - points
        cross = edge[:, 0] * np.roll(edge[:, 1], -1) - edge[:, 1] * np.roll(edge[:, 0], -1)
        if min(cross) < 1:
            raise ValueError(f"{self.source}: supply four clockwise corners of a convex floor polygon")
        # Normalize both domains before solving the eight independent equations.
        uv = points / pixels
        dst = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
        matrix = []
        for (u, v), (x, z) in zip(uv, dst, strict=True):
            matrix.append([u, v, 1, 0, 0, 0, -u * x, -v * x])
            matrix.append([0, 0, 0, u, v, 1, -u * z, -v * z])
        if np.linalg.cond(matrix) > 1e8:
            raise ValueError(f"{self.source}: unstable floor calibration")
        h = np.append(np.linalg.solve(matrix, np.ravel(dst)), 1.0).reshape(3, 3)
        return np.diag([*size, 1.0]) @ h @ np.diag([1 / pixels[0], 1 / pixels[1], 1])


def from_pixel(matrix, pixel, size):
    if matrix is None:
        raise ValueError("pixel placements require a floor survey")
    x, z, w = matrix @ [*pixel, 1.0]
    if abs(w) < 1e-10 or not np.isfinite([x, z, w]).all():
        raise ValueError("floor point lies on the horizon")
    result = (float(x / w), float(z / w))
    if any(abs(v) > s * 0.5 + EPS for v, s in zip(result, size)):
        raise ValueError(f"pixel {pixel} falls outside the surveyed floor")
    return result


class Floor(Record):
    size: tuple[Distance, Distance]
    height: Distance
    gap: float = Field(0.08, ge=0, le=20)
    keep_clear: list[Rect] = Field(default_factory=list, max_length=128)
    survey: Survey | None = None

    @model_validator(mode="after")
    def ordered(self):
        w, d = self.size
        for x, z, u, v in self.keep_clear:
            if not (-w / 2 <= x < u <= w / 2 and -d / 2 <= z < v <= d / 2):
                raise ValueError("keep_clear rectangles must be ordered and inside the floor")
        if min(self.size) <= self.gap * 2:
            raise ValueError("no room for objects between wall margins")
        return self


@dataclass(frozen=True)
class Footprint:
    name: str
    size: Pair
    zone: Zone = "any"
    at: Pair | None = None

    def bounds(self, floor):
        pad = np.array(self.size) * 0.5 + floor.gap
        high = np.array(floor.size) * 0.5 - pad
        low = -high
        if self.zone != "any":
            col, row = next((r.index(self.zone), i) for i, r in enumerate(ZONES) if self.zone in r)
            a = (np.array((col, row)) / 3 - 0.5) * floor.size
            low = np.maximum(low, a)
            high = np.minimum(high, a + np.array(floor.size) / 3)
        if (high < low - EPS).any():
            raise ValueError(f"{self.name}: measured footprint {self.size} does not fit in {self.zone}")
        return tuple(map(float, (*low, *high)))

    def box(self, x, z):
        a, b = self.size
        return (x - a / 2, z - b / 2, x + a / 2, z + b / 2)


def overlap(a, b, gap):
    return not (
        a[2] + gap <= b[0] + EPS
        or b[2] + gap <= a[0] + EPS
        or a[3] + gap <= b[1] + EPS
        or b[3] + gap <= a[1] + EPS
    )


class Relative(Record):
    """One optional placement preference in the support's local frame."""

    lit_by: Name | None = Field(None, exclude_if=lambda q: q is None)
    beside: Name | None = Field(None, exclude_if=lambda q: q is None)
    side: Literal["left", "right", "front", "back"] | None = Field(None, exclude_if=lambda q: q is None)

    @model_validator(mode="after")
    def preference(self):
        if self.lit_by and self.beside:
            raise ValueError("choose a single placement goal, lit_by or beside")
        if self.side and not self.beside:
            raise ValueError("side requires beside")
        return self

    @property
    def partner(self):
        return self.lit_by or self.beside


def depths(partners):
    """Rank the directed placement chains, rejecting cycles before packing."""
    level = {}
    for name in sorted(partners):
        path = []
        while name not in level and name in partners:
            if name in path:
                raise ValueError(f"{name}: cyclic placement relationship")
            path.append(name)
            name = partners[name]
        height = level.setdefault(name, 0)
        for key in reversed(path):
            height += 1
            level[key] = height
    return level


@dataclass(frozen=True)
class PlacementGoal:
    """A preferred displacement from another prop on the same support.

    For a short prop only the part of its partner that reaches down to
    this height can collide. The reduced bounds are relative to its centre.
    """

    partner: str
    offset: Pair
    lower_box: Rect | None = None
    either_side: bool = False

    def choices(self, center, reverse=False):
        dx, dz = self.offset
        if reverse:
            dx, dz = -dx, -dz
        # If either side is valid, start with the one offering more room.
        if self.either_side and center[0] > 0:
            dx = -abs(dx)
        elif self.either_side:
            dx = abs(dx)
        yield center[0] + dx, center[1] + dz
        if self.either_side:
            yield center[0] - dx, center[1] + dz

    def occupied(self, box):
        if self.lower_box is None:
            return box
        x, z = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        a, b, c, d = self.lower_box
        return x + a, z + b, x + c, z + d


def neighbours(items, footprints, gap):
    """Use envelope centres in support axes, including turned objects and handles."""
    sizes = {item.name: item.size for item in footprints}
    result = {}
    for g in items:
        partner = g.instruction.beside
        if not partner:
            continue
        side = g.instruction.side
        axis = int(side in ("front", "back"))
        distance = (sizes[partner][axis] + sizes[g.name][axis]) / 2 + max(gap, 0.036)
        if side in ("left", "back"):
            distance = -distance
        offset = (0.0, distance) if axis else (distance, 0.0)
        result[g.name] = PlacementGoal(partner, offset, either_side=side is None)
    return result


def compare_neighbour(goal, subject, other):
    delta = np.subtract(subject["center_m"], other["center_m"])
    lo, hi = np.array([subject["lower_m"], subject["upper_m"]])[:, [0, 2]]
    a, b = np.array([other["lower_m"], other["upper_m"]])[:, [0, 2]]
    choices = list(goal.choices(other["center_m"]))
    error = min(float(np.linalg.norm(np.subtract(point, subject["center_m"]))) for point in choices)
    axis = int(goal.offset[1] != 0)
    positive, negative = ("front", "back") if axis else ("right", "left")
    side = positive if lo[axis] >= b[axis] - EPS else negative if hi[axis] <= a[axis] + EPS else None
    requested = None if goal.either_side else positive if goal.offset[axis] > 0 else negative
    return dict(
        other=goal.partner,
        requested=requested,
        side=side,
        gap_m=float(np.linalg.norm(np.maximum(0, np.maximum(a - hi, lo - b)))),
        offset_m=delta.tolist(),
        error_m=error,
        matched=bool(side and side == (requested or side) and error <= NEIGHBOUR_TOLERANCE + EPS),
    )


def closest(item, bounds, ideal, blocked, gap):
    """Project onto a rectangle with rectangular obstacles, nearest first."""
    from heapq import merge

    x0, z0, x1, z1 = bounds
    tx, tz = ideal
    xs = {x0, x1, max(x0, min(x1, tx))}
    zs = {z0, z1, max(z0, min(z1, tz))}
    dx, dz = (v / 2 + gap for v in item.size)
    for a, b, c, d in blocked:
        xs.update((a - dx, c + dx))
        zs.update((b - dz, d + dz))
    xs = sorted(x for x in xs if x0 - EPS <= x <= x1 + EPS)
    zs = sorted((z for z in zs if z0 - EPS <= z <= z1 + EPS), key=lambda z: ((z - tz) ** 2, z))

    def column(x):
        for z in zs:
            yield (x - tx) ** 2 + (z - tz) ** 2, x, z

    # Lazy merge keeps memory linear even for densely dressed shelves.
    for _, x, z in merge(*(column(x) for x in xs)):
        yield x, z


def arrange(floor, items, seed, *, fit=None, goals=None, clearances=None):
    """Pinned first, then large constrained objects. Stable order even if the brief is reordered."""
    blocked = {f"aisle #{i + 1}": r for i, r in enumerate(floor.keep_clear)}
    ordered = sorted(items, key=lambda x: (x.at is None, x.zone == "any", -math.prod(x.size), x.name))
    if len(ordered) != len({item.name for item in ordered}):
        raise ValueError("duplicate floor placement id")
    limits = {item.name: item.bounds(floor) for item in ordered}
    goals = goals or {}
    if goals:
        rank = depths({name: goal.partner for name, goal in goals.items()})
        if rank.keys() - limits.keys():
            raise ValueError("use partners on the same surface")
        ordered.sort(key=lambda i: (i.at is None, rank.get(i.name, len(rank) + 1)))

    def obstacle_box(name, other, rect):
        goal = goals.get(name)
        if goal and other == goal.partner:
            return goal.occupied(rect)
        mask = clearances.get((name, other)) if clearances else None
        return mask.occupied(rect) if mask else rect

    def conflicts(item, rect, other, box):
        if clearances:
            if (mask := clearances.get((item.name, other))) is not None:
                return mask.blocked(rect, box)
            if (mask := clearances.get((other, item.name))) is not None:
                return mask.blocked(box, rect)
        if goals:
            # The fixed member may be either the source or the subject.
            rect = obstacle_box(other, item.name, rect)
            box = obstacle_box(item.name, other, box)
        return overlap(rect, box, floor.gap)

    def candidates(item):
        x0, z0, x1, z1 = limits[item.name]
        if item.at is not None:
            x, z = item.at
            if not (x0 - EPS <= x <= x1 + EPS and z0 - EPS <= z <= z1 + EPS):
                raise ValueError(f"{item.name}: pinned footprint crosses the floor margin")
            yield x, z
            return
        if goals:
            goal = goals.get(item.name)
            if goal:
                targets = list(goal.choices(result[goal.partner]))
                obstacles = [obstacle_box(item.name, k, r) for k, r in blocked.items()]
            else:
                fixed = [
                    list(q.choices(result[k], True))
                    for k, q in goals.items()
                    if q.partner == item.name and k in result
                ]
                targets = (
                    []
                    if not fixed
                    else fixed[0]
                    if len(fixed) == 1
                    else [np.mean([p[0] for p in fixed], axis=0)]
                )
                obstacles = blocked.values()
            if targets:
                for x, z in targets:
                    if x0 - EPS <= x <= x1 + EPS and z0 - EPS <= z <= z1 + EPS:
                        yield x, z
                yield from closest(item, (x0, z0, x1, z1), targets[0], obstacles, floor.gap)
        rng = random.Random(digest("placement-1", seed, item.name))
        # Prefer legible groupings, then probe free space. Include exact edge contacts
        # so a tight fit does not depend on a lucky floating-point sample.
        if item.zone != "any":
            yield (x0 + x1) / 2, (z0 + z1) / 2
        for _ in range(24):
            yield rng.uniform(x0, x1), rng.uniform(z0, z1)
        xs, zs = {x0, x1}, {z0, z1}
        dx, dz = (v / 2 + floor.gap for v in item.size)
        for a, b, c, d in blocked.values():
            xs.update((a - dx, c + dx))
            zs.update((b - dz, d + dz))
        for x in sorted(xs):
            if x0 - EPS <= x <= x1 + EPS:
                for z in sorted(zs):
                    if z0 - EPS <= z <= z1 + EPS:
                        yield x, z

    result = {}
    attempts = 0
    deepest = 0
    last = ""

    def place(i):
        nonlocal attempts, deepest, last
        if i == len(ordered):
            return True
        item = ordered[i]
        for x, z in candidates(item):
            attempts += 1
            if attempts > 50000:
                return False
            rect = item.box(x, z)
            obstacle = next((k for k, r in blocked.items() if conflicts(item, rect, k, r)), None)
            if not obstacle and fit is not None:
                obstacle = fit(item, x, z)
            if obstacle:
                if item.at is not None:
                    raise ValueError(f"{item.name}: pinned footprint conflicts with {obstacle}")
                if i >= deepest:
                    deepest, last = i, obstacle
                continue
            result[item.name] = (x, z)
            blocked[item.name] = rect
            if place(i + 1):
                return True
            del blocked[item.name], result[item.name]
        return False

    if not place(0):
        item = ordered[deepest]
        raise ValueError(
            f"{item.name}: no layout found in {item.zone} after {attempts} candidates "
            f"(last obstruction {last}). Adjust the zone, size, gap or count."
        )
    return result
