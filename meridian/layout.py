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
from .spec import Record, RefId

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


def arrange(floor, items, seed, *, fit=None):
    """Pinned first, then large constrained objects. Stable order even if the brief is reordered."""
    blocked = {f"aisle #{i + 1}": r for i, r in enumerate(floor.keep_clear)}
    ordered = sorted(items, key=lambda x: (x.at is None, x.zone == "any", -math.prod(x.size), x.name))
    if len(ordered) != len({item.name for item in ordered}):
        raise ValueError("duplicate floor placement id")
    limits = {item.name: item.bounds(floor) for item in ordered}

    def candidates(item):
        x0, z0, x1, z1 = limits[item.name]
        if item.at is not None:
            x, z = item.at
            if not (x0 - EPS <= x <= x1 + EPS and z0 - EPS <= z <= z1 + EPS):
                raise ValueError(f"{item.name}: pinned footprint crosses the floor margin")
            yield x, z
            return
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
            obstacle = next((k for k, r in blocked.items() if overlap(rect, r, floor.gap)), None)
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
