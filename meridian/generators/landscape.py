"""A continuous height field shared by terraces, streambed, paths and planting.

The local +Z axis runs downhill. All callers sample the same metric channel.
Building sites are level pads [x, z, ground y, half width, half depth].
"""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..geo import *
from ..spec import Color, Pose, Record
from .finishes import CANOPY, CERAMIC, CURRENT, LOAM, MOSS, SLATE
from .grove import BARK, blades

Level = Annotated[float, Field(ge=0, le=1)]
Extent = Annotated[float, Field(ge=0.1, le=90)]
Coordinate = Annotated[float, Field(ge=-160, le=160)]
SHOULDER = 2.45
Pad = tuple[Coordinate, Coordinate, Coordinate, Extent, Extent]
Trail = tuple[Coordinate, Coordinate, Coordinate, Coordinate, Extent]


class Channel(Record):
    x: Coordinate = -7.65
    z: Coordinate = 4.0
    level: Coordinate = -1.38
    length: float = Field(66, ge=4, le=136)
    width: float = Field(1.43, ge=0.44, le=8)
    slope: float = Field(0.026, ge=0.0001, le=0.125)
    bend: float = Field(0.86, ge=0, le=4)
    phase: float = Field(0.0, ge=-12, le=12)


class Site(Record):
    course: Channel | None = Field(default_factory=Channel)
    extent: float = Field(52, ge=12, le=120)
    grade: float = Field(0.039, ge=0.0, le=0.19)
    relief: float = Field(1, ge=0, le=2.2)
    pads: list[Pad] = Field(default_factory=list, max_length=32)
    paths: list[Trail] = Field(default_factory=list, max_length=48)

    @model_validator(mode="after")
    def measurable(self):
        for x, z, u, v, r in self.paths:
            if hypot(x - u, z - v) < 0.01:
                raise ValueError("trail segments must be at least one centimetre long")
        return self


class Ground(Site):
    soil: Color = "605443"
    moss: Color = "48592b"
    trail: Color = "8d7e68"
    detail: Literal[1, 2, 3] = 2


class Brook(Record):
    course: Channel = Field(default_factory=Channel)
    color: Color = "396159"
    stone: Color = "68665e"
    moss: Color = "526230"
    speed: float = Field(0.87, ge=0.06, le=4)
    boulders: int = Field(148, ge=0, le=768, strict=True)


class Stone(Record):
    radius: float = Field(0.48, ge=0.027, le=4.8)
    height: float = Field(0.42, ge=0.02, le=6)
    color: Color = "625f56"
    moss: Color = "566a31"
    growth: Level = 0.68


class Fern(Record):
    size: float = Field(0.58, ge=0.12, le=2.1)
    leaf: Color = "576d35"
    fronds: int = Field(11, ge=3, le=25, strict=True)
    pot: bool = False
    color: Color = "995735"
    wear: Level = 0.42


class Flora(Site):
    leaf: Color = "506c39"
    bark: Color = "513f31"
    grass: Color = "728447"
    trees: int = Field(77, ge=0, le=230, strict=True)
    tufts: int = Field(1550, ge=0, le=8800, strict=True)
    ferns: int = Field(21, ge=0, le=126, strict=True)
    shrubs: int = Field(87, ge=0, le=350, strict=True)
    density: float = Field(1, ge=0.14, le=1.7)
    reach: float = Field(37, ge=5, le=90)

    @model_validator(mode="after")
    def enough_space(self):
        if self.reach > self.extent:
            raise ValueError("planting must stay on the height field")
        if not (self.trees or self.tufts or self.ferns or self.shrubs):
            raise ValueError("choose at least one plant")
        return self


def smooth(a, b, q):
    v = np.clip((q - a) / (b - a), 0, 1)
    return v * v * (3 - 2 * v)


def channel(c, z):
    """X centre, Y free surface and half width at a downhill station."""
    t = z - c["z"]
    phase = c["phase"]
    center = c["x"] + c["bend"] * (np.sin(0.28 * t + phase) + 0.34 * np.sin(0.59 * t - phase))
    water = c["level"] - c["slope"] * (t + 0.74 * np.sin(0.9 * t) + 0.18 * np.sin(1.66 * t))
    radius = c["width"] * (0.50 + 0.061 * np.sin(t * 0.68 + phase) + 0.044 * np.cos(t * 1.72))
    return center, water, radius


def clearances(site, x, z):
    """Signed clearances to the closest terrace, walkway and active stream."""
    pad = track = bank = np.full(np.broadcast(x, z).shape, np.inf)
    for u, v, y, w, d in site["pads"]:
        pad = np.minimum(pad, np.maximum(np.abs(x - u) - w, np.abs(z - v) - d))
    for a, b, u, v, r in site["paths"]:
        dx, dz = u - a, v - b
        t = np.clip(((x - a) * dx + (z - b) * dz) / (dx * dx + dz * dz), 0, 1)
        track = np.minimum(track, np.hypot(x - a - t * dx, z - b - t * dz) - r)
    if c := site["course"]:
        center, _, radius = channel(c, z)
        bank = np.maximum(np.abs(x - center) - radius, np.abs(z - c["z"]) - c["length"] / 2)
    return pad, track, bank


def elevation(site, x, z):
    """No random draws. Identical location for support, grade and later brush passes."""
    rise = np.maximum(0, np.maximum(np.abs(x) * 0.84, -z) - 13)
    stone = 0.48 * np.sin(x * 0.44 + z * 0.14) * np.sin(z * 0.37) + 0.27 * np.cos(x * 0.88 - z * 0.27)
    ridge = (0.55 + 0.19 * np.sin(x * 0.24 - z * 0.08) + 0.14 * np.cos(z * 0.31 + x * 0.17)) * rise
    y = -0.44 - z * site["grade"] + site["relief"] * (stone + ridge)
    y += 0.036 * np.sin(x * 5.15 + z * 1.7) * np.cos(z * 3.59) + 0.021 * np.sin(z * 7.7 - x * 2.7)
    for u, v, h, w, d in site["pads"]:
        dist = np.maximum(np.abs(x - u) - w, np.abs(z - v) - d)
        y = h + (y - h) * smooth(0, SHOULDER, dist)
    if c := site["course"]:
        center, water, radius = channel(c, z)
        d = np.abs(x - center) - radius
        depth = np.clip(radius * 0.377, 0.16, 0.9)
        bed = water - depth + (depth + 0.71) * smooth(-0.74 * radius, 0.8, d)
        bed += (0.077 * np.sin(z * 2.8 + x * 4.8) + 0.053 * np.cos(x * 9.1 - z * 2.35)) * smooth(
            -radius, 0.32, d
        )
        blend = smooth(0.37, 1.95, d)
        rim = np.maximum(y, water + 0.19)
        gully = (bed + (rim - bed) * blend) * (1 - smooth(1.6, 2.75, d)) + y * smooth(1.6, 2.75, d)
        y = gully + (y - gully) * smooth(-0.1, 2.6, np.abs(z - c["z"]) - c["length"] / 2)
    return y


def terrain_axis(outer, detail):
    inner = min(17, outer * 0.76)
    edge = np.geomspace(inner, outer, 23 + detail * 9)[1:]
    return np.concatenate((-edge[::-1], np.linspace(-inner, inner, 75 * detail + 25), edge))


def terrain_samples(site, x, z):
    _, path, bank = clearances(site, x, z)
    y = elevation(site, x, z) - 0.017 * (1 - smooth(-0.15, 0.15, path))
    return y, path, bank


def surface_height(land: Ground, x, z):
    """Sample the two triangles of each rendered cell, including path erosion.

    X increases along columns, Z decreases along rows. The diagonal from
    the first to the last corner must match geo.quads, even on the coarser,
    nonuniform outer slopes. Only the local cell corners need evaluating.
    """
    line = terrain_axis(land.extent, land.detail)
    x, z = np.broadcast_arrays(np.asarray(x, dtype=float), np.asarray(z, dtype=float))
    if not np.all((np.abs(x) <= line[-1]) & (np.abs(z) <= line[-1])):
        raise ValueError("the support lies outside the ground. Increase ground.params.extent")
    i = np.clip(np.searchsorted(line, x), 1, len(line) - 1)
    j = np.clip(np.searchsorted(line, z), 1, len(line) - 1)
    left, right = line[i - 1], line[i]
    near, far = line[j], line[j - 1]
    u, v = (x - left) / (right - left), (near - z) / (near - far)
    xs = np.stack((left, right, right, left))
    zs = np.stack((near, near, far, far))
    heights, _, _ = terrain_samples(land.model_dump(), xs, zs)
    a, b, c, d = heights
    return (
        a * (1 - np.maximum(u, v))
        + b * np.maximum(u - v, 0)
        + c * np.minimum(u, v)
        + d * np.maximum(v - u, 0)
    )


def ground(soil, moss, trail, detail, **site):
    line = terrain_axis(site["extent"], detail)
    x, z = np.meshgrid(line, line[::-1])
    y, path, bank = terrain_samples(site, x, z)
    grit = np.random.uniform(0.85, 1.07, y.shape)
    damp = 1 - smooth(-0.13, 1.12, bank)
    mossy = 0.56 + 0.23 * np.sin(2.4 * x + 1.3 * z) + 0.15 * np.cos(z * 3.3 - x * 1.57) - damp * 0.44
    c = rgb(soil) + (rgb(moss) - rgb(soil)) * np.clip(mossy, 0, 1)[..., None]
    c = rgb(trail) + (c - rgb(trail)) * smooth(-0.24, 0.27, path)[..., None]
    grid(
        coord(x, y, z), LOAM, (c * (grit - 0.34 * damp)[..., None]).reshape(-1, 3), np.stack((x, z), axis=2)
    )
    retaining(site, trail, moss, detail)
    bank_shingle(site, detail, trail)


def retaining(site, stone, moss, detail):
    """Dry-stacked front faces on high terraces, irregular gravel on trails."""
    for x, z, h, w, d in site["pads"]:
        if w < 2.6 or h < 0.4:
            continue
        row = z + d + 0.774
        # The backs of the blocks are buried in the existing grade.
        for j in range(3 + detail):
            start = -w + rr(-0.226, 0.359)
            while start < w - 0.28:
                width = rr(0.367, 0.829)
                y = h - 0.132 - j * 0.21
                anchor = V(x + start + 0.5 * width, y, row + 0.104 * j)
                start += width
                # The stream carves through otherwise level platforms. At an
                # eroded bank, terminate a wall inside the hillside rather
                # than spanning the ravine with unsupported blocks.
                if clearances(site, anchor[0], anchor[2])[2] < width * 0.74 + 0.28:
                    continue
                if y > elevation(site, anchor[0], anchor[2] - 0.166) + 0.086:
                    continue
                if y < elevation(site, anchor[0], anchor[2] + 0.35) - 0.31:
                    continue
                rock(
                    anchor,
                    (width * 0.554, rr(0.203, 0.314), rr(0.24, 0.401)),
                    colorvar(stone, 0.244),
                    moss,
                    rr(0.15, 0.83),
                    7,
                )
    candidates = []
    for x, z, u, v, r in site["paths"]:
        length = hypot(u - x, v - z)
        across = (v - z) / length
        forward = -(u - x) / length
        for _ in range(round(detail * 5 * length)):
            t = rr(0, 1)
            offset = rr(-1.27, 1.27) * r
            candidates.append((x + (u - x) * t + across * offset, z + (v - z) * t + forward * offset))
    if not candidates:
        return
    x, z = np.asarray(candidates).T
    pads, _, banks = clearances(site, x, z)
    y = elevation(site, x, z)
    keep = (banks > 0.58) & (pads > -0.059)
    for k, p in enumerate(coord(x[keep], y[keep], z[keep])):
        radius = rr(0.034, 0.091) if k % 8 else rr(0.155, 0.323)
        height = rr(0.027, 0.051) + radius * 0.12
        rock(p - Y * 0.011, (radius, height, radius * rr(0.68, 1.28)), colorvar(stone, 0.271), moss, 0, 6)


def washed_ring(samples):
    """Periodic cubic sampling rounds eroded banks while preserving the original bedding."""
    a = np.roll(samples, 1, axis=-1)
    b = samples
    c = np.roll(b, -1, axis=-1)
    d = np.roll(b, -2, axis=-1)
    t = np.arange(3)[:, None] / 3
    curve = b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
    return curve.T.reshape(1, -1)


def bedding(p, material, color):
    normals = gridsurface(p)
    seam = unit(normals[:, 0] + normals[:, -1])
    normals[:, 0] = seam
    normals[:, -1] = seam
    grid(p, material, color, n=normals)


def rock(at, size, color, moss, growth, n=11):
    """Angular, bedded stone. Split the cap and put moss on upper faces only."""
    broken = np.random.uniform(0.71, 1.14, (1, n))
    stream = n == 8
    if stream:
        broken = washed_ring(broken)
    t = np.linspace(0, tau, broken.shape[1] + 1)[None, :]
    twist, skew = rr(0, tau), rr(0.14, 0.43)
    ridges = np.hstack((broken, broken[:, :1])) * (1.0 + skew * np.sin(2 * t + twist))
    a, b = rr(0.69, 0.97), rr(0.29, 0.62)
    if stream:
        profile = [0.48, 0.82, 0.96, 1, 0.997, 0.419 + 0.59 * a, a, 0.65 * a + 0.371 * b, b, b * 0.56, 0]
        elevations = [-0.61, -0.49, -0.29, -0.117, 0.038, 0.197, 0.32, 0.427, 0.49, 0.524, 0.539]
    else:
        profile = [0.49, 0.93, 1, a, b, 0]
        elevations = [-0.60, -0.38, 0.038, 0.32, 0.49, 0.53]
    radius = ridges * np.asarray(profile)[:, None]
    levels = np.asarray(elevations)[:, None]
    if stream:
        radius *= (
            1 + 0.014 * np.sin(9 * t + 1.37 * twist + levels * 11) + 0.019 * np.cos(t * 6 - 4 * levels)
        )
    tilt = np.sin(t + rr(0, tau)) * rr(0.056, 0.19)
    x = radius * np.sin(t) + levels * rr(-0.34, 0.32)
    z = radius * np.cos(t) + levels * rr(-0.23, 0.25)
    y = levels + tilt * radius + 0.057 * np.sin(4 * t + twist + levels * 4) * radius
    p = at + coord(x, y, z) * np.asarray(size)
    mask = np.clip((y - 0.4 * tilt + 0.04) * 1.46, 0, 1)
    c = rgb(color) * (1.0 - mask[..., None] * 0.21)
    bedding(p, SLATE, c.reshape(-1, 3))
    if growth > 0.02:
        start = (5 if growth > 0.56 else 6) if stream else (2 if growth > 0.56 else 3)
        base = p[start:].copy()
        wiggle = (np.sin(5 * t + twist) + np.cos(3 * t)) * 0.27
        base[0] += (p[start + 1] - base[0]) * np.clip(1 - growth + wiggle[0, :, None], 0, 0.95)
        # A thin, torn selvedge meets the parent stone. Keep the centre
        # of the moss only a few millimetres above the mineral surface.
        fold = np.sin(17 * t + twist) * 0.0031 + np.cos(11 * t - 3 * twist) * 0.0028
        base += (base - at) * (0.018 + 0.014 * wiggle)[..., None] + Y * min(size[1] * 0.023, 0.013)
        base[0] = at + (base[0] - at) * (0.97 + fold.T)
        base[0] -= Y * min(size[1] * 0.051, 0.012)
        bedding(base, MOSS, tint(moss, 0.56 + 0.497 * growth))


def stone(radius, height, color, moss, growth):
    rock(V(0, height * 0.6, 0), (radius, height, radius * 0.78), color, moss, growth, 15)


def river_marks(p):
    c = p.course.model_dump()
    targets = {}
    for key, t in (("upstream", -0.36), ("rapid", 0), ("downstream", 0.36)):
        z = c["z"] + c["length"] * t
        x, y, _ = channel(c, z)
        targets[key] = Pose(pos=(x, y + 0.093, z))
    return targets


def brook(course, color, stone, moss, speed, boulders):
    c = course
    n = ceil(c["length"] / 0.113) + 1
    z = np.linspace(c["z"] - c["length"] / 2, c["z"] + c["length"] / 2, n)[:, None]
    center, water, radius = channel(c, z)
    # Across in metres, along in seconds. Conservation of discharge speeds
    # streaks through constrictions. Keep phase continuous at section joints.
    f = np.linspace(1.38, -1.38, 21)[None, :]
    x = center + f * radius
    arc = np.hypot(np.diff(center[:, 0]), np.diff(z[:, 0]))
    delay = (radius[1:, 0] + radius[:-1, 0]) / (speed * c["width"])
    travel = np.r_[0, np.cumsum(arc * delay)][:, None]
    height = water + 0.008 * np.sin(19 * x + 5.2 * z) + 0.004 * np.cos(15 * z - x * 6.7)
    a = 0.83 + 0.17 * np.cos(x * 7.7 - z * 12) - 0.12 * f * f
    # Foam trails and upstream bow waves are attached to the actual obstacles.
    foam = np.zeros_like(height)
    for i in range(boulders):
        u = rr(c["z"] - c["length"] * 0.49, c["z"] + c["length"] * 0.49)
        mid, h, half = channel(c, u)
        # A local chute between exposed stones, continuous past the rapid.
        # Leave space for a lens near the surface and for the downstream jet.
        in_chute = -0.032 * c["length"] - 0.42 < u - c["z"] < 0.49
        shore = i % 4 != 0 or in_chute
        dx = pick((-1, 1)) * (half + rr(-0.15, 0.43)) if shore else rr(-0.79, 0.79) * half
        r = rr(0.137, 0.47) if shore else rr(0.074, min(0.33, half))
        if in_chute:
            r = min(r, half * 0.48)
            dx = np.sign(dx) * max(abs(dx), half * 0.97)
        where = V(mid + dx, h + (rr(0.012, 0.127) if shore else rr(-0.071, 0.044)), u)
        rock(
            where,
            (r, rr(0.78, 1.65) * r, r * rr(0.66, 1.31)),
            colorvar(stone, 0.27),
            colorvar(moss),
            rr(0.1, 0.87) if shore and i % 5 else 0,
            n=8,
        )
        row = np.abs(z[:, 0] - u) < 1.1 + r
        q = z[row] - u
        d = np.abs(x[row] - where[0]) - r
        wake = np.exp(-(((d - 0.23 * q) / (0.056 + r * 0.29)) ** 2) - (q - 0.06) ** 2 / (0.023 + r))
        foam[row] += wake * 0.68
        height[row] += (0.019 * np.cos(21 * q - 7 * d) + 0.012) * wake
    # A rock-free channel is useful in isolation and still has flow.
    tinting = rgb(color) * a[..., None] + np.clip(foam, 0, 1)[..., None] * 0.52
    u = f * c["width"] * 0.5
    uv = np.stack(np.broadcast_arrays(u, travel + 0.049 * np.sin(x * 5.7 + z * 0.87)), axis=2)
    grid(coord(x, height, z), CURRENT, tinting.reshape(-1, 3), uv)
    # Sedge clumps are rooted in bank stones, never in the central current.
    number = round(boulders * 1.77)
    if number:
        stations = np.random.uniform(-0.49, 0.49, (number, 1)) * c["length"] + c["z"]
        mid, h, half = channel(c, stations)
        side = np.random.choice([-1, 1], (number, 1))
        roots = coord(
            mid + side * (half + np.random.uniform(0.17, 0.41, (number, 1))), h + 0.026, stations
        ).reshape(-1, 3)
        count = number * 12
        pitch = np.random.uniform(0.26, 1.45, count)
        angle = np.random.uniform(0, tau, count)
        axis = coord(np.sin(angle) * pitch, np.ones_like(angle), np.cos(angle) * pitch)
        length = np.random.uniform(0.238, 0.793, count)
        foliage(
            np.repeat(roots, 12, axis=0),
            axis,
            length,
            np.random.uniform(0.0065, 0.022, count),
            np.random.uniform(-0.43, 0.43, count),
            rgb(moss) * np.random.uniform(0.89, 1.51, (count, 1)),
        )


def foliage(starts, axes, lengths, widths, rolls, colors):
    """Reuse the folded blade geometry but retain its root coordinate for wind."""
    if len(starts):
        model = template(
            blades,
            np.asarray(starts),
            np.asarray(axes),
            np.asarray(lengths),
            np.asarray(widths),
            np.asarray(rolls),
            np.asarray(colors),
        )
        model[0][:, 11] = CANOPY
        world.reuse(model)


def fern(size, leaf, fronds, pot, color, wear):
    h = min(0.32, size * 0.42) if pot else 0
    if pot:
        lathe(
            O,
            [
                (0, 0),
                (h * 0.43, 0),
                (h * 0.699, h * 0.87),
                (h * 0.737, h * 0.89),
                (h * 0.737, h),
                (h * 0.65, h),
                (h * 0.65, h * 0.9),
            ],
            CERAMIC,
            color,
            hard=True,
        )
        lathe(O, [(h * 0.65, h * 0.92), (0, h * 0.92)], LOAM, "473327", 24)
    starts, axes, lengths, widths, rolls, colors = [], [], [], [], [], []
    phase = rr(0, tau)
    for k in range(fronds):
        yaw = phase + k * 2.39996323
        out, right = rad(yaw), tanx(yaw)
        reach = size * rr(0.48, 0.93)
        lift = size * rr(0.33, 0.79)
        rise = lift * rr(0.42, 0.88)
        steps = np.linspace(0, 1, 14)[:, None]
        bend = rr(-0.13, 0.13)
        p = (
            Y * (h * 0.89 + lift * np.sin(steps * 2.51) + rise * steps * 0.45)
            + out * (reach * (0.079 + 0.96 * steps**1.63))
            + right * size * bend * steps**2
        )
        tube(p, size * np.linspace(0.008, 0.0014, len(steps)), BARK, tint(leaf, 1.27), 5)
        pale = colorvar(leaf, 0.28)
        for t in range(2, 14):
            s = (t - 1) / 13
            d = unit(p[t] - p[t - 1])
            for side in (-1, 1):
                starts.append(p[t])
                axes.append(d * (0.37 + 0.6 * s) + right * side * (1.24 - 0.82 * s) + rr(-0.26, 0.16) * Y)
                lengths.append(size * (0.202 - 0.14 * s) * (0.55 + 0.52 * sin(pi * s)))
                widths.append(size * (0.054 - 0.023 * s))
                rolls.append(rr(-0.42, 0.42))
                dry = wear * (0.46 if s > 0.8 else 0.11) > rr(0, 1)
                colors.append(colorvar("91622d" if dry else pale, 0.144))
    foliage(starts, axes, lengths, widths, rolls, colors)


def shrubs_at(points, radii, count, leaf, bark):
    """Fan out branchlets in clumps, grouping leaves by both age and exposure."""
    for p, r in zip(points, radii, strict=True):
        phase = rr(0, tau)
        seeds = []
        for j in range(7):
            ray = rad(j * 2.4 + phase)
            top = p + (ray * rr(0.25, 0.79) + Y * rr(0.55, 1.33)) * r
            tube([p, (p + top) / 2 - ray * 0.14 * r, top], [0.018 * r, 0.009 * r, 0.002 * r], BARK, bark, 4)
            seeds.append(top)
        roots = np.asarray(seeds)[np.arange(count) % 7]
        starts = roots + (p - roots) * np.random.uniform(0.01, 0.38, (count, 1))
        axes = roots - p + np.random.normal(0, r * 0.79, (count, 3)) - Y * r * 0.79
        size = np.random.uniform(0.13, 0.351, count) * min(1.3, r)
        foliage(
            starts,
            axes,
            size,
            size * np.random.uniform(0.34, 0.71, count),
            np.random.uniform(-1.18, 1.14, count),
            rgb(leaf) * np.random.uniform(0.62, 1.33, (count, 1)),
        )


def needle_sprays(starts, axes, lengths, leaf, near):
    """Comb-like shoots on a curved central spindle, denser near the camera.

    Each pair shares a branch node. Wind weights follow distance along
    the twig, so adjacent pieces of the silhouette cannot drift apart.
    """
    k = len(starts)
    if not k:
        return
    lengths = lengths * (0.804 if near else 0.936)
    f = unit(axes)
    across = unit(np.cross(f, Y))
    slope = np.random.uniform(-0.63, 0.69, (k, 1))
    across = unit(across + slope * np.cross(across, f))
    top = unit(np.cross(across, f))
    n = 7 if near else 4
    a = np.linspace(0, 1, n)[None, :, None]
    spine = starts[:, None] + lengths[:, None, None] * (f[:, None] * a - Y * 0.205 * a * a)
    side = across[:, None] * lengths[:, None, None]
    r = (0.011 if near else 0.037) * (1 - 0.91 * a)
    rail = np.stack([spine - r * side, spine + r * side], axis=2)
    normals = unit(top[:, None] + f[:, None] * a * 0.31)
    light = np.random.uniform(0.61, 1.235, (k, 1, 1)) * rgb(leaf)
    shade = light * (0.67 + 0.34 * a)
    color = np.repeat(shade[:, :, None], 2, axis=2)
    uv = np.broadcast_to(griduv(2, n), (k, n, 2, 2))
    emit(
        rail,
        quads(2, n)[None] + np.arange(k)[:, None, None] * 2 * n,
        np.repeat(normals[:, :, None], 2, axis=2),
        CANOPY,
        color.reshape(-1, 3),
        uv,
    )
    # A petiole widens, then tapers into a fine trailing tip.
    for sign in (-1, 1):
        reach = (
            np.random.uniform(0.59, 1.33, (k, n - 1, 1))
            * (0.148 if near else 0.209)
            * (1 - 0.549 * a[:, :-1])
        )
        edge = spine[:, :-1]
        point = edge + lengths[:, None, None] * reach * (
            sign * across[:, None] + 1.274 * f[:, None] - Y * 0.53
        )
        q = (edge + point) * 0.5
        width = lengths[:, None, None] * (0.018 if near else 0.047) * f[:, None]
        shape = np.stack((edge, q - width, point, q + width), axis=2)
        triangles = np.array([[0, 1, 3], [3, 1, 2]])
        indices = triangles[None] + 4 * np.arange(k * (n - 1))[:, None, None]
        normal = unit(normals[:, :-1] + across[:, None] * 0.42 * sign)
        c = shade[:, :-1, None] * np.array([0.88, 1.057, 1.291, 1.148])[None, None, :, None]
        station = np.repeat(a[:, :-1], 4, axis=2) + np.array([0, 0.058, 0.131, 0.058])
        uv = np.stack(np.broadcast_arrays(np.array([0.5, 0, 0.5, 1]), station), axis=-1)
        emit(
            shape,
            indices,
            np.repeat(normal[:, :, None], 4, axis=2),
            CANOPY,
            c.reshape(-1, 3),
            np.broadcast_to(uv, (k, n - 1, 4, 2)),
        )


def conifer(p, h, radius, count, bark, leaf, near):
    """Long exposed lower trunk, buttress roots, layered drooping boughs."""
    phase = rr(0, tau)
    r = h * rr(0.009, 0.019)
    lean = rad(phase) * rr(0.012, 0.063) * h
    axis = Y * h + lean
    heights = np.array([-0.069, 0.007, 0.033, 0.148, 0.61, 0.96, 1])[:, None]
    stem = p + axis * heights + np.sin(heights * 5.49) * 0.011 * h * X
    tube(stem, r * np.array([2.11, 1.64, 1.16, 1, 0.73, 0.21, 0.034]), BARK, bark, 13 if near else 7)
    if near:
        for i in range(6):
            ray = rad(phase + i * 1.03)
            tube(
                [p + Y * r * 3.4, p + ray * r * 1.8 + Y * r * 0.36, p + ray * rr(4, 8) * r - Y * r],
                [r * 0.54, r * 0.48, r * 0.097],
                BARK,
                colorvar(bark, 0.18),
                6,
            )
    low = rr(0.23, 0.49)
    if near:
        # Attach broken-off branches below the old canopy to the actual
        # polyline of the trunk. Use the existing phase for this secondary
        # detail so all subsequent trees keep their original positions.
        for j in range(13):
            yaw = phase + 2.4 * j + 0.33 * sin(1.34 * h + j)
            f = 0.052 + (low - 0.063) * (j + 0.55 + 0.424 * sin(j * 1.873 + phase)) / 13
            center = np.array([np.interp(f, heights[:, 0], c) for c in stem.T])
            size = r * (1.39 + 1.07 * (0.5 + 0.5 * cos(j * 3.07 + h)) ** 1.59)
            if j in (5, 10):
                size *= 2.13
            shoot = rad(yaw) + Y * (0.01 + 0.46 * cos(phase + j * 3.877))
            elbow = center + shoot * 0.76 * size
            point = center + shoot * size + (0.09 * Y + 0.07 * tanx(yaw)) * size
            tube(
                [center, elbow, point],
                [r * 0.31, r * 0.128, r * 0.066],
                BARK,
                tint(bark, 0.684),
                5,
                caps=True,
            )
            if j in (5, 10):
                end = elbow + (tanx(yaw) - 0.83 * Y + rad(yaw)) * 0.23 * size
                rod(elbow, end, (r * 0.078, r * 0.019), BARK, tint(bark, 0.69), 4)
    k = 26 if near else 15
    sprigs = []
    for j in range(k):
        f = j / k
        yaw = phase + 2.4 * j
        out = rad(yaw)
        where = low + (1 - low) * f
        base = p + axis * where + sin(where * 5.49) * 0.011 * h * X
        length = radius * rr(0.76, 1.37) * (1 - f * 0.86)
        end = base + (out + Y * rr(-0.15, 0.44)) * length
        elbow = base * 0.43 + end * 0.57 - Y * 0.13 * length
        tube([base, elbow, end], [0.178 * r, 0.085 * r, 0.014 * r], BARK, bark, 5)
        for side in (-1, 1):
            # Real lateral twigs, all leaf roots touching the branch.
            delta = tanx(yaw) * length * 0.227 * side
            shoot = elbow * 0.54 + end * 0.46 + delta - Y * 0.043 * length
            if near:
                rod(elbow, shoot, (r * 0.068, r * 0.011), BARK, bark, 3)
                sprigs.append((elbow, shoot))
            sprigs.append((elbow, end))
    arms = np.asarray(sprigs)[np.arange(count) % len(sprigs)]
    t = np.random.uniform(0.01, 1, (count, 1))
    vec = arms[:, 1] - arms[:, 0]
    starts = arms[:, 0] + t * vec
    side = np.random.normal(0, 1.24, (count, 1)) * np.cross(vec, Y)
    axes = vec + side - Y * radius * np.random.uniform(0.06, 0.43, (count, 1))
    lengths = np.random.uniform(0.213, 0.442 if near else 0.63, count) * radius
    needle_sprays(starts, axes, lengths, leaf, near)


def planting(site, reach, total, margin, spacing, bias=0.0):
    """Rejection follows the site contours. A grid keeps stem separation local."""
    if not total:
        return np.empty((0, 3))
    tries = max(120, total * 9)
    x, z = np.random.uniform(-reach, reach, (2, tries))
    if bias:
        # Keep low vegetation close to paths, buildings and damp banks.
        x *= 1 - bias + bias * np.random.uniform(0.16, 1, tries)
        z *= 1 - bias + bias * np.random.uniform(0.16, 1, tries)
    pad, path, bank = clearances(site, x, z)
    free = (pad > margin) & (bank > max(-0.16, margin * 0.66)) & (path > margin)
    x, z = x[free], z[free]
    if spacing:
        cells, take = {}, []
        for i in range(len(x)):
            a, b = floor(x[i] / spacing), floor(z[i] / spacing)
            if any(
                (x[i] - u) ** 2 + (z[i] - v) ** 2 < spacing**2
                for k in range(a - 1, a + 2)
                for l in range(b - 1, b + 2)
                for u, v in cells.get((k, l), ())
            ):
                continue
            cells.setdefault((a, b), []).append((x[i], z[i]))
            take.append(i)
            if len(take) == total:
                break
        x, z = x[take], z[take]
    x, z = x[:total], z[:total]
    return coord(x, elevation(site, x, z), z)


def ground_cover(site, reach, total, leaf, bark, grass):
    """Sasa in spreading colonies, fallen needles and leaf litter along margins."""
    if not total:
        return
    anchors = planting(site, min(reach, 16), min(180, 1 + total // 31), 0.201, 0.57, 0.79)
    if len(anchors):
        n = len(anchors) * 9
        offsets = np.random.normal(0, 0.271, (n, 3)) * V(1, 0, 1)
        offsets += np.repeat(anchors, 9, axis=0)
        x, z = offsets[:, 0], offsets[:, 2]
        offsets[:, 1] = elevation(site, x, z) - 0.057
        keep = (clearances(site, x, z)[0] > 0.022) & (clearances(site, x, z)[2] > 0.217)
        starts, axes, sizes, colors = [], [], [], []
        for stem in offsets[keep]:
            yaw = rr(-pi, pi)
            reach0 = rr(0.197, 0.718)
            v = (Y + rr(0.104, 0.88) * rad(yaw)) * reach0
            rod(stem, stem + v, (0.0049, 0.0019), BARK, tint(bark, 0.968), 3)
            c = colorvar(leaf, 0.24)
            for i in range(6):
                f = 0.323 + 0.135 * i
                starts.append(stem + v * f)
                axes.append(rad(yaw + 2.42 * i) + Y * (f - rr(0.44, 0.881)))
                sizes.append(rr(0.101, 0.298))
                colors.append(c * rr(0.828, 1.158))
        lengths = np.asarray(sizes)
        foliage(
            starts,
            axes,
            lengths,
            lengths * np.random.uniform(0.168, 0.321, len(sizes)),
            np.random.uniform(-0.761, 0.761, len(sizes)),
            colors,
        )

    # Narrow shoots rooted near the paths, biased away from the travel surface.
    if site["paths"]:
        points = []
        for a, b, u, v, r in site["paths"]:
            distance = hypot(u - a, v - b)
            for _ in range(round(min(35, total / 103) * distance)):
                t = rr(0, 1)
                shift = rr(0.631, 1.41) * r * pick((-1, 1)) / distance
                points.append((a + (u - a) * t + (v - b) * shift, b + (v - b) * t + (a - u) * shift))
        if points:
            x, z = np.array(points).T
            pads, _, banks = clearances(site, x, z)
            keep = (pads > -0.16) & (banks > 0.3)
            roots = coord(x, elevation(site, x, z) - 0.045, z)[keep]
            k = len(roots) * 6
            yaw = np.random.uniform(-pi, pi, k)
            slope = np.random.uniform(0.39, 1.68, k)
            axes = coord(np.sin(yaw) * slope, 1, np.cos(yaw) * slope)
            length = np.random.uniform(0.13, 0.317, k)
            foliage(
                np.repeat(roots, 6, axis=0),
                axes,
                length,
                length * np.random.uniform(0.085, 0.271, k),
                np.random.uniform(-0.91, 0.91, k),
                rgb(grass) * np.random.uniform(0.88, 1.391, (k, 1)),
            )


def tree_line(site, reach, total, leaf, bark):
    """Uneven cedar crowns on the far slope. Seed points respect all clearings."""
    if not total or reach < 14:
        return
    limit = min(site["extent"] * 0.96, reach * 1.25)
    count = min(460, round(total * 2.7))
    n = 6 * count
    x = np.random.uniform(-limit, limit, n)
    z = np.random.uniform(-limit, limit, n)
    pad, trail, bank = clearances(site, x, z)
    clear = (pad > 1.47) & (trail > 1.13) & (bank > 0.86)
    keep = np.flatnonzero(clear & (np.hypot(x, z) > reach * 0.527) & (z < -8))[:count]
    x, z = x[keep], z[keep]
    points = coord(x, elevation(site, x, z), z)
    if not len(points):
        return
    # The shaded side of the valley is visible through and above the roofs.
    # Give each radial shoot a broken outline in three dimensions. There are
    # no solid crown shells, so the same gaps work in reflection, shadow and GI.
    k = len(points)
    heights = np.random.uniform(8.7, 18.3, (k, 1))
    axes = Y + np.random.normal(0, 0.039, (k, 3)) * V(1, 0, 1)
    diameters = np.random.uniform(0.137, 0.379, k)
    for p, ax, h, d0 in zip(points, axes, heights[:, 0], diameters, strict=True):
        rod(p - Y * 1.53, p + ax * h, (d0 * 0.62, 0.018), BARK, colorvar(bark, 0.36), 5)
    close = np.hypot(x, z) < min(28.0, reach * 0.94)
    # One common phase per trunk. Sparse knots below the first live limbs
    # preserve the long exposed shafts of the older plantation.
    counts = np.where(close, 63, 41)
    trees = np.repeat(np.arange(k), counts)
    index = np.arange(len(trees)) - np.repeat(np.cumsum(counts) - counts, counts)
    length = len(trees)
    fraction = (index + np.random.uniform(0, 0.82, length)) / counts[trees]
    low = np.random.uniform(0.23, 0.57, k)[trees]
    h = heights[trees, 0]
    distance = h * (low + (1 - low) * fraction)
    yaw = 2.399963 * index + np.random.uniform(0, tau, k)[trees] + np.random.uniform(-0.42, 0.42, length)
    origin = points[trees] + axes[trees] * distance[:, None]
    radial = coord(np.sin(yaw), 0, np.cos(yaw))
    radius = h * np.random.uniform(0.115, 0.193, k)[trees] * np.random.uniform(0.65, 1.17, length)
    radius *= (1 - 0.974 * fraction) ** 0.68
    fall = (-0.36 + 0.77 * fraction**2.5) + np.random.uniform(-0.16, 0.21, length)
    direction = radial + Y * fall[:, None]
    shade = rgb(leaf) * np.random.uniform(0.56, 0.945, (k, 1))[trees]
    shade *= np.random.uniform(0.76, 1.19, (length, 1))
    for detailed in (False, True):
        sample = close[trees] == detailed
        if sample.any():
            fans(origin[sample], direction[sample], radius[sample], shade[sample], 6 if detailed else 4)


def fans(origin, direction, radius, pigment, teeth):
    """Thin curved axis with individual, rolled sprays on alternating sides.

    Each spray shares an attachment vertex with the spine. Wind weight also
    agrees there, so no loose pieces open up against bright sky or fog.
    """
    k = len(origin)
    f = unit(direction)
    side = unit(np.cross(f, Y))
    twist = np.random.uniform(-0.58, 0.58, (k, 1))
    side = unit(side + twist * np.cross(side, f))
    up = unit(np.cross(side, f))
    q = np.linspace(0, 1, teeth + 1)[None, :, None]
    length = radius[:, None, None]
    curvature = np.random.uniform(0.059, 0.202, (k, 1, 1))
    rib = origin[:, None] + length * (q * f[:, None] - Y * (4 * q * (1 - q)) * curvature)
    u = q[:, :-1]
    tap = np.sin((u + 0.106) * 2.965) ** 0.64
    half = side[:, None] * length * (0.008 - 0.0065 * q)
    arc = unit(up[:, None] - f[:, None] * (q - 0.5) * 1.2)
    vertices, normals, coords, colors, faces = [], [], [], [], []

    def section(xyz, n, color, s, t):
        vertices.append(xyz)
        normals.append(n)
        colors.append(color)
        coords.append(np.broadcast_to(coord(s, t[..., 0], 0)[..., :2], (*xyz.shape[:2], 2)))

    for sign in (-1, 1):
        section(
            rib + sign * half,
            unit(arc + 0.38 * sign * side[:, None]),
            pigment[:, None] * (0.51 + 0.35 * q),
            0.5 + 0.015 * sign,
            q,
        )
    n = teeth + 1
    for j in range(teeth):
        faces.extend(((j, j + n, j + n + 1), (j, j + n + 1, j + 1)))
    for index, sign in enumerate((-1, 1)):
        width = tap * np.random.uniform(0.107, 0.293, (k, teeth, 1))
        lift = np.random.uniform(-0.183, 0.042, (k, teeth, 1))
        reach = np.random.uniform(0.141, 0.341, (k, teeth, 1)) * (1 - u * 0.53)
        level = np.random.uniform(0.81, 1.32, (k, teeth, 1))
        anchor = rib[:, :-1] + sign * half[:, :-1]
        shoot = sign * side[:, None] * width + Y * lift + reach * f[:, None]
        tip = anchor + length * shoot
        roll = np.sin(level * 22 + reach * 27)
        axis = unit(arc[:, :-1] + side[:, None] * roll * 0.86 + f[:, None] * (reach - lift) * 1.64)
        fan = sign * unit(np.cross(axis, shoot))
        size = length * (0.011 + 0.108 * width) * (1 + 0.3 * roll)
        mid = anchor + 0.414 * length * shoot - length * Y * (0.021 - 0.013 * roll)
        blade = pigment[:, None] * level
        section(mid - fan * size, unit(axis - fan * 0.52), blade * 0.867, 0.5 + sign * 0.18, u + 0.051)
        section(mid + fan * size, unit(axis + fan * 0.52), blade * 0.931, 0.5 + sign * 0.31, u + 0.051)
        section(tip, unit(axis + unit(shoot) * 0.79), blade * 1.121, 0.5 + sign * 0.5, u + 0.15)
        start = 2 * n + 3 * index * teeth
        for j in range(teeth):
            a = start + j
            roots = (n * index + j, a + teeth, a)
            tips = (a, a + teeth, a + 2 * teeth)
            faces.extend((roots, tips) if sign < 0 else (roots[::-1], tips[::-1]))
    v = np.concatenate(vertices, axis=1)
    tri = np.asarray(faces)[None] + np.arange(k)[:, None, None] * v.shape[1]
    emit(
        v,
        tri,
        np.concatenate(normals, axis=1),
        CANOPY,
        np.concatenate(colors, axis=1).reshape(-1, 3),
        np.concatenate(coords, axis=1),
    )


def understory(site, reach, total, density, leaf, grass):
    """Curved rushes at the edge of clearings, close to the earth and at the stream.

    The first two stations share a basal sheath. A single tapered point is
    enough for the distal half, where the leaf flops over in the rain.
    """
    if not total:
        return
    limit = min(reach, 19.0)
    roots = planting(site, limit, min(1120, round(total * 0.55)), 0.111, 0.185, 0.54)
    border = [roots[:, (0, 2)]]
    if c := site["course"]:
        a = max(-limit, c["z"] - c["length"] * 0.49)
        b = min(limit, c["z"] + c["length"] * 0.49)
        if b > a:
            z = np.random.uniform(a, b, min(round(total * 0.19), 435))
            x, _, w = channel(c, z)
            side = np.random.choice([-1, 1], len(z))
            bank = x + side * (w + 0.067 + 0.809 * np.random.random(len(z)) ** 1.74)
            border.append(np.column_stack((bank, z)))
    x, z = np.concatenate(border, axis=0).T
    pads, track, bank = clearances(site, x, z)
    clear = (pads > 0.061) & (track > 0.117) & (bank > 0.072) & (np.abs(x) < limit)
    x, z = x[clear], z[clear]
    if not len(x):
        return
    # Roll and size change coherently within a tussock. The lower old
    # leaves in the rosette are shorter and turn to a dull russet.
    n = len(x)
    blade_count = np.random.randint(max(4, round(12 * density)), max(10, round(23 * density)), n)
    index = np.repeat(np.arange(n), blade_count)
    k = len(index)
    yaw = np.random.uniform(0, tau, k)
    radial = coord(np.sin(yaw), 0, np.cos(yaw))
    angle = yaw + np.random.uniform(-0.84, 0.84, k)
    left = coord(np.cos(angle), 0, -np.sin(angle))
    size = (0.17 + np.random.uniform(0.04, 0.278, n) * (0.79 + 0.21 * np.sin(x * 0.96 + z * 0.55)))[
        index, None
    ]
    age = np.random.random((k, 1))
    arch = (0.76 + 0.31 * np.random.random((k, 1))) * size
    arch *= 1 - 0.41 * age
    offset = radial * age * size * 0.26
    bx = x[index] + offset[:, 0]
    bz = z[index] + offset[:, 2]
    base = coord(bx, elevation(site, bx, bz) - 0.037, bz)
    bow = (0.11 + age * 0.93 + 0.231 * np.random.random((k, 1))) * size
    drift = left * np.random.uniform(-0.243, 0.243, (k, 1)) * size
    a = base + 0.434 * arch * Y + 0.093 * bow * radial
    b = base + 0.832 * arch * Y + 0.48 * bow * radial + 0.32 * drift
    point = base + (1.091 - 0.83 * age**1.94) * arch * Y + bow * radial + drift
    edge = left * np.random.uniform(0.0028, 0.0097, (k, 1))
    curl = edge * 0.56 + 0.0013 * np.cross(radial, left)
    verts = np.stack((base - edge, base + edge, a - edge, a + edge, b - curl, b + curl, point), axis=1)
    tris = (
        np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4], [4, 5, 6]])[None]
        + np.arange(k)[:, None, None] * 7
    )
    normal = unit(np.cross(left[:, None], np.stack([a - base, b - base, point - a, point - b], axis=1)))
    normals = normal[:, [0, 0, 1, 1, 2, 2, 3]]
    live = np.random.random((n, 1))
    hues = (rgb(leaf) * live + rgb(grass) * (1 - live)) * np.random.uniform(0.62, 1.26, (n, 1))
    color = hues[index] * np.random.uniform(0.77, 1.21, (k, 1))
    brown = smooth(0.68, 1, age) * np.random.uniform(0.02, 1, (k, 1))
    color = color + (rgb("a67c4f") - color) * brown
    tinting = color[:, None] * np.array([0.32, 0.37, 0.681, 0.84, 1.02, 1.135, 1.315])[None, :, None]
    uv = np.array([[0, 0], [1, 0], [0, 0.32], [1, 0.32], [0, 0.64], [1, 0.64], [0.5, 0.9]])
    emit(verts, tris, normals, CANOPY, tinting.reshape(-1, 3), np.broadcast_to(uv, (k, 7, 2)))


def bank_shingle(site, detail, mineral):
    """Tiny wet chips in gullies beside the waterline, embedded along the bed slope."""
    c = site["course"]
    if not c:
        return
    k = min(367, round(c["length"] * 2.67 * detail))
    z0 = c["z"] + c["length"] * np.random.uniform(-0.489, 0.489, k)
    center, water, half = channel(c, z0)
    x0 = center + np.random.choice([-1, 1], k) * (half + np.random.uniform(-0.163, 0.464, k))
    x, z = np.repeat([x0, z0], 7, axis=1) + np.random.normal(0, 0.098, (2, k * 7))
    pad, _, bank = clearances(site, x, z)
    keep = (
        (pad > 0)
        & (np.abs(x) < site["extent"] - 0.21)
        & (np.abs(z) < site["extent"] - 0.21)
        & (bank > -0.234)
    )
    x, z = x[keep], z[keep]
    if not len(x):
        return
    k = len(x)
    y = elevation(site, x, z)
    grad_x = (elevation(site, x + 0.04, z) - elevation(site, x - 0.04, z)) / 0.08
    grad_z = (elevation(site, x, z + 0.04) - elevation(site, x, z - 0.04)) / 0.08
    up = unit(coord(-grad_x, 1, -grad_z))
    right = unit(np.cross(up, Z))
    back = unit(np.cross(right, up))
    radius = 0.019 + 0.079 * np.random.random((k, 1)) ** 2.39
    angles = np.arange(6)[None] * tau / 6 + np.random.uniform(0, tau, (k, 1))
    side = np.sin(angles) * np.random.uniform(0.71, 1.35, (k, 6))
    run = np.cos(angles) * np.random.uniform(0.41, 1.04, (k, 6))
    rim = right[:, None] * side[..., None] + back[:, None] * run[..., None]
    origin = coord(x, y, z) - Y * 0.01
    edges = origin[:, None] + radius[:, None] * (rim - up[:, None] * 0.16)
    top = origin + radius * (up * np.random.uniform(0.39, 1.08, (k, 1)) + 0.23 * right)
    bottom = origin - radius * 1.14 * up
    verts = np.concatenate((edges, top[:, None], bottom[:, None]), axis=1)
    normals = np.concatenate((unit(rim + 0.16 * up[:, None]), up[:, None], -up[:, None]), axis=1)
    faces = np.array([[i, (i + 1) % 6, 6] for i in range(6)] + [[(i + 1) % 6, i, 7] for i in range(6)])
    tris = faces[None] + np.arange(k)[:, None, None] * 8
    shades = rgb(mineral) * np.random.uniform(0.39, 1.22, (k, 1))
    shades[:, 0] *= np.random.uniform(0.84, 1.14, k)
    emit(verts, tris, normals, SLATE, np.repeat(shades, 8, axis=0), verts[..., (0, 2)])


def flora(leaf, bark, grass, trees, tufts, ferns, shrubs, density, reach, **site):
    trunks = planting(site, reach, trees, 1.06, 1.68)
    brush = planting(site, min(reach, 21), shrubs, 0.39, 0.6, 0.48)
    bracken = planting(site, min(reach, 14), ferns, 0.186, 0.47, 0.42)
    blades_at = planting(site, min(reach, 18), tufts, 0.037, 0, 0.4)
    if not any(map(len, (trunks, brush, bracken, blades_at))):
        raise ValueError("the terraces and walkways leave no room for planting")
    for p in trunks:
        h = rr(8.7, 22.0)
        near = bool(np.linalg.norm(p[[0, 2]]) < 15)
        conifer(
            p,
            h,
            h * rr(0.115, 0.187),
            round((302 if near else 105) * density),
            colorvar(bark, 0.23),
            colorvar(leaf, 0.24),
            near,
        )
    shrubs_at(brush - 0.075 * Y, np.random.uniform(0.52, 1.48, len(brush)), round(88 * density), leaf, bark)
    for p in bracken:
        with tr(p - 0.035 * Y):
            fern(rr(0.28, 0.86), colorvar(grass, 0.18), max(4, round(7 * density)), False, "", rr(0.1, 0.6))
    if len(blades_at):
        clump = max(3, round(7 * density))
        count = len(blades_at) * clump
        origin = np.repeat(blades_at, clump, axis=0) - 0.058 * Y
        yaw = np.random.uniform(0, tau, count)
        lean = np.random.uniform(0.06, 1.5, count)
        dirs = coord(np.sin(yaw) * lean, np.ones_like(yaw), np.cos(yaw) * lean)
        starts = origin + (dirs - Y) * np.random.uniform(0.01, 0.071, (count, 1))
        heights = np.repeat(np.random.uniform(0.16, 0.48, len(blades_at)), clump)
        lengths = heights * np.random.uniform(0.55, 1.21, count)
        shades = rgb(grass) * np.random.uniform(0.61, 1.25, (count, 1))
        shades[:, 1] *= np.random.uniform(0.79, 1.12, count)
        foliage(
            starts,
            dirs,
            lengths,
            lengths * np.random.uniform(0.048, 0.166, count),
            np.random.uniform(-1.26, 1.26, count),
            shades,
        )
        ground_cover(site, reach, tufts, leaf, bark, grass)
    tree_line(site, reach, trees, leaf, bark)
    understory(site, reach, tufts, density, leaf, grass)
