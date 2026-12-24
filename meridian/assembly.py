"""Deterministic set dressing. Expand a small library to ordinary scene objects before rigging."""

import math
import random
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .geo import RY, RZ
from .io import digest, local, read, safe_name
from .motion import pose, rigid
from .spec import Anchor, Name, Object, Pose, Record

Count = Annotated[int, Field(ge=1, le=512, strict=True)]
Size = Annotated[float, Field(gt=0.0001, le=10000)]
Angle = Annotated[float, Field(ge=-3600, le=3600)]
Parts = Annotated[list[Object], Field(min_length=1, max_length=512)]
Kinds = Annotated[list[Name], Field(min_length=1, max_length=64)]


def check_parts(name, parts):
    """First object is the root. Resolve internal anchors later using the normal rig."""
    ids = {p.id for p in parts}
    if len(ids) != len(parts):
        raise ValueError(f"{name} has duplicate part ids")
    if parts[0].attach:
        raise ValueError(f"{name}: attach the placement, not the first part")
    attached = {parts[0].id}
    for p in parts[1:]:
        if not p.attach or p.attach.partition(":")[0] not in attached:
            raise ValueError(f"{name}.{p.id} must attach to an earlier part of this prefab")
        attached.add(p.id)


class Prefabs(Record):
    """Shared project-local library. There are no nested includes."""

    version: Literal[1]
    prefabs: dict[Name, Parts] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def connected(self):
        for name, parts in self.prefabs.items():
            check_parts(name, parts)
        return self


class Placement(Pose):
    id: Name
    attach: Anchor | None = None
    prefab: Name | Kinds
    twist: tuple[Angle, Angle] = (0, 0)
    vary_seed: bool = False

    @model_validator(mode="after")
    def check_range(self):
        if self.twist[0] > self.twist[1]:
            raise ValueError(f"{self.id}: twist needs [min, max] in degrees")
        return self

    def kinds(self):
        return [self.prefab] if isinstance(self.prefab, str) else self.prefab

    def slots(self, rng):
        yield 1, (0, 0, 0), 0


class Single(Placement):
    type: Literal["single"]


class Grid(Placement):
    """Centred in XY. Number columns first, starting at negative X and negative Y."""

    type: Literal["grid"]
    columns: Count
    rows: Count
    step: tuple[Size, Size]
    skip: list[Count] = Field(default_factory=list, max_length=511)

    @model_validator(mode="after")
    def usable(self):
        n = self.columns * self.rows
        if (
            n > 512
            or len(set(self.skip)) != len(self.skip)
            or len(self.skip) >= n
            or any(i > n for i in self.skip)
        ):
            raise ValueError(
                f"{self.id}: expected 1–512 cells and unique one-based skip indices leaving at least one cell"
            )
        return self

    def slots(self, rng):
        skip = set(self.skip)
        for i in range(self.rows * self.columns):
            if i + 1 in skip:
                continue
            y, x = divmod(i, self.columns)
            yield (
                i + 1,
                ((x - (self.columns - 1) / 2) * self.step[0], (y - (self.rows - 1) / 2) * self.step[1], 0),
                0,
            )


class Ring(Placement):
    """XY ring, degrees from +X towards +Y. Partial arcs include both ends."""

    type: Literal["ring"]
    count: Count
    radius: Size
    start: Angle = 0
    sweep: float = Field(360, ge=-360, le=360)
    radial: bool = True

    @model_validator(mode="after")
    def usable(self):
        if not self.sweep and self.count > 1:
            raise ValueError(f"{self.id}: a zero arc would stack parts")
        return self

    def slots(self, rng):
        divisor = self.count if abs(self.sweep) == 360 else max(1, self.count - 1)
        for i in range(self.count):
            a = math.radians(self.start + self.sweep * i / divisor)
            yield i + 1, (self.radius * math.cos(a), self.radius * math.sin(a), 0), a if self.radial else 0


class Scatter(Placement):
    """Scatter on XZ. The supplied radius is the exclusion disc on the support plane."""

    type: Literal["scatter"]
    count: Count
    size: tuple[Size, Size]
    radius: Size
    twist: tuple[Angle, Angle] = (0, 360)
    blocked: list[tuple[float, float, float, float]] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def usable(self):
        if any(x1 >= x2 or z1 >= z2 for x1, z1, x2, z2 in self.blocked):
            raise ValueError(f"{self.id}: blocked needs [xmin,zmin,xmax,zmax]")
        w, d = self.size
        if 2 * self.radius > min(w, d) or self.count * math.pi * self.radius**2 > w * d:
            raise ValueError(f"{self.id}: exclusion discs too large for scatter area")
        return self

    def slots(self, rng):
        r = self.radius
        half_w, half_d = (s / 2 - r for s in self.size)
        grid = {}
        accepted = 0
        # A disc can touch only discs in the same or a neighbouring cell of side 2r.
        for _ in range(128 * self.count):
            x = rng.uniform(-half_w, half_w)
            z = rng.uniform(-half_d, half_d)
            if any(
                math.hypot(max(a - x, 0, x - c), max(b - z, 0, z - d)) < r for a, b, c, d in self.blocked
            ):
                continue
            u, v = math.floor(x / (2 * r)), math.floor(z / (2 * r))
            if any(
                math.hypot(s - x, t - z) < 2 * r
                for i in range(u - 1, u + 2)
                for j in range(v - 1, v + 2)
                for s, t in grid.get((i, j), ())
            ):
                continue
            grid.setdefault((u, v), []).append((x, z))
            accepted += 1
            yield accepted, (x, 0, z), 0
            if accepted == self.count:
                return
        raise ValueError(
            f"{self.id}: fitted {accepted}/{self.count} discs, enlarge the area or reduce the count"
        )


Pattern = Annotated[Single | Grid | Ring | Scatter, Field(discriminator="type")]


def _angles(m):
    """Inverse of Rz Ry Rx. At gimbal lock fix Rx to zero and solve for Rz."""
    cp = math.hypot(m[0, 0], m[1, 0])
    y = math.atan2(-m[2, 0], cp)
    if cp > 1e-12:
        x = math.atan2(m[2, 1], m[2, 2])
        z = math.atan2(m[1, 0], m[0, 0])
    else:
        x = 0
        z = math.atan2(-m[0, 1], m[1, 1])
    return tuple(round(math.degrees(a), 10) + 0.0 for a in (x, y, z))


class Assembly(Record):
    version: Literal[1]
    libraries: list[Name] = Field(default_factory=list, max_length=32)
    prefabs: dict[Name, Parts] = Field(default_factory=dict, max_length=128)
    placements: list[Pattern] = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.libraries)) != len(self.libraries):
            raise ValueError("duplicate prefab library")
        if len({p.id for p in self.placements}) != len(self.placements):
            raise ValueError("duplicate placement id")
        for name, parts in self.prefabs.items():
            check_parts(name, parts)
        return self

    def instantiate(self, seed: int, root: Path | None, capacity=512, *, cast=None):
        catalog = load_prefabs(root, self.libraries, self.prefabs)
        objects = []
        for pattern in self.placements:
            types = pattern.kinds()
            for name in types:
                if name not in catalog:
                    raise ValueError(f"{pattern.id}: unknown prefab {name}")
            origin = pose(pattern)
            rotation = RY if isinstance(pattern, Scatter) else RZ
            rng = random.Random(digest("assembly-v1", seed, pattern.id, "position"))
            for index, offset, angle in pattern.slots(rng):
                prefix = f"{pattern.id}-{index:03d}-"
                if cast is not None:
                    cast.setdefault(pattern.id, []).append(prefix)
                choice = random.Random(digest("assembly-v1", seed, prefix, "type")).choice(types)
                parts = catalog[choice]
                if len(objects) + len(parts) > capacity:
                    raise ValueError(f"{pattern.id}: expansion would exceed 512 scene objects")
                angle += math.radians(
                    random.Random(digest("assembly-v1", seed, prefix, "angle")).uniform(*pattern.twist)
                )
                frame = origin @ rigid(offset, rotation(angle))
                for part in parts:
                    obj = part.model_dump()
                    obj["id"] = prefix + part.id
                    if len(obj["id"]) > 48:
                        raise ValueError(f"shorten placement or part name: {obj['id']}")
                    if part.attach:
                        obj["attach"] = prefix + part.attach
                    else:
                        m = frame @ pose(part)
                        obj.update(
                            pos=tuple(round(float(v), 10) + 0.0 for v in m[:3, 3]),
                            rot=_angles(m),
                            attach=pattern.attach,
                        )
                    if part.seed is None:
                        key = prefix if pattern.vary_seed else choice
                        obj["seed"] = int(digest("assembly-v1", seed, key, part.id)[:8], 16)
                    objects.append(Object.model_validate(obj))
        return objects


def load_prefabs(root, libraries, inline=None):
    catalog = dict(inline or {})
    for lib in libraries:
        if root is None:
            raise ValueError("prefab libraries require a project directory")
        path = local(root, f"studio/prefabs/{safe_name(lib)}.yaml")
        data = Prefabs.model_validate(read(path))
        for name, parts in data.prefabs.items():
            if name in catalog:
                raise ValueError(f"{lib}: duplicate prefab {name}")
            catalog[name] = parts
    return catalog
