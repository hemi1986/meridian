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
        y = h + (y - h) * smooth(0, 2.45, dist)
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


def ground(soil, moss, trail, detail, **site):
    outer = site["extent"]
    inner = min(17, outer * 0.76)
    edge = np.geomspace(inner, outer, 23 + detail * 9)[1:]
    line = np.concatenate((-edge[::-1], np.linspace(-inner, inner, 75 * detail + 25), edge))
    x, z = np.meshgrid(line, line[::-1])
    y = elevation(site, x, z)
    _, path, bank = clearances(site, x, z)
    grit = np.random.uniform(0.85, 1.07, y.shape)
    damp = 1 - smooth(-0.13, 1.12, bank)
    y -= 0.017 * (1 - smooth(-0.15, 0.15, path))
    mossy = 0.56 + 0.23 * np.sin(2.4 * x + 1.3 * z) + 0.15 * np.cos(z * 3.3 - x * 1.57) - damp * 0.44
    c = rgb(soil) + (rgb(moss) - rgb(soil)) * np.clip(mossy, 0, 1)[..., None]
    c = rgb(trail) + (c - rgb(trail)) * smooth(-0.24, 0.27, path)[..., None]
    grid(
        coord(x, y, z), LOAM, (c * (grit - 0.34 * damp)[..., None]).reshape(-1, 3), np.stack((x, z), axis=2)
    )
    retaining(site, trail, moss, detail)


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


def rock(at, size, color, moss, growth, n=11):
    """Angular, bedded stone. Split the cap and put moss on upper faces only."""
    t = np.linspace(0, tau, n + 1)[None, :]
    broken = np.random.uniform(0.71, 1.14, (1, n))
    twist, skew = rr(0, tau), rr(0.14, 0.43)
    ridges = np.hstack((broken, broken[:, :1])) * (1.0 + skew * np.sin(2 * t + twist))
    radius = ridges * np.array([0.49, 0.93, 1, rr(0.69, 0.97), rr(0.29, 0.62), 0])[:, None]
    levels = np.array([-0.60, -0.38, 0.038, 0.32, 0.49, 0.53])[:, None]
    tilt = np.sin(t + rr(0, tau)) * rr(0.056, 0.19)
    x = radius * np.sin(t) + levels * rr(-0.34, 0.32)
    z = radius * np.cos(t) + levels * rr(-0.23, 0.25)
    y = levels + tilt * radius + 0.057 * np.sin(4 * t + twist + levels * 4) * radius
    p = at + coord(x, y, z) * np.asarray(size)
    mask = np.clip((y - 0.4 * tilt + 0.04) * 1.46, 0, 1)
    c = rgb(color) * (1.0 - mask[..., None] * 0.21)
    grid(p, SLATE, c.reshape(-1, 3))
    if growth > 0.02:
        start = 2 if growth > 0.56 else 3
        base = p[start:].copy()
        wiggle = (np.sin(5 * t + twist) + np.cos(3 * t)) * 0.27
        base[0] += (p[start + 1] - base[0]) * np.clip(1 - growth + wiggle[0, :, None], 0, 0.95)
        base += (base - at) * 0.028 + Y * min(size[1] * 0.046, 0.029)
        base[0] -= Y * min(size[1] * 0.119, 0.067)
        grid(base, MOSS, tint(moss, 0.65 + 0.46 * growth))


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
            np.random.uniform(0.018, 0.051, count),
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
    f = unit(axes)
    across = unit(np.cross(f, Y))
    slope = np.random.uniform(-0.63, 0.69, (k, 1))
    across = unit(across + slope * np.cross(across, f))
    top = unit(np.cross(across, f))
    n = 7 if near else 4
    a = np.linspace(0, 1, n)[None, :, None]
    spine = starts[:, None] + lengths[:, None, None] * (f[:, None] * a - Y * 0.205 * a * a)
    side = across[:, None] * lengths[:, None, None]
    r = (0.021 if near else 0.053) * (1 - 0.91 * a)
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
            * (0.196 if near else 0.247)
            * (1 - 0.549 * a[:, :-1])
        )
        edge = spine[:, :-1]
        point = edge + lengths[:, None, None] * reach * (
            sign * across[:, None] + 1.274 * f[:, None] - Y * 0.53
        )
        q = (edge + point) * 0.5
        width = lengths[:, None, None] * (0.037 if near else 0.076) * f[:, None]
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
    tube(stem, r * np.array([2.31, 1.73, 1.18, 1, 0.73, 0.21, 0.034]), BARK, bark, 9 if near else 6)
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
        tube([base, elbow, end], [0.26 * r, 0.119 * r, 0.018 * r], BARK, bark, 4)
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
    # Sparse trunks, each under a stack of downward-pointing whorls.
    k = len(points)
    heights = np.random.uniform(7.5, 16.3, (k, 1))
    axes = Y + np.random.normal(0, 0.039, (k, 3)) * V(1, 0, 1)
    for p, ax, h in zip(points, axes, heights[:, 0], strict=True):
        rod(p - Y * 0.83, p + ax * h * 0.86, (0.136, 0.041), BARK, colorvar(bark, 0.25), 4)
    for j in range(5):
        phase = np.random.uniform(0, tau, (k, 1))
        a = np.linspace(0, tau, 13)[None, :] + phase
        radius = heights * (0.194 - 0.034 * j) * np.random.uniform(0.773, 1.374, (k, 1))
        delta = np.random.uniform(0.55, 1.11, (k, 12))
        radius = radius * np.concatenate((delta, delta[:, :1]), axis=1)
        ring = coord(np.sin(a), np.zeros_like(a), np.cos(a))
        level = heights * (0.16 + 0.144 * j) + np.sin(a * 7) * 0.493
        rim = points[:, None] + axes[:, None] * level[..., None] + ring * radius[..., None]
        tip = points + axes * heights * (0.484 + 0.13 * j)
        taper = tip[:, None] + 0.012 * ring
        pts = np.stack([rim, taper], axis=1)
        normal = np.broadcast_to(unit(ring + 0.49 * Y)[:, None], pts.shape)
        tone = np.random.uniform(0.53, 1.094, (k, 1, 1, 1)) * rgb(leaf)
        colors = tone * np.random.uniform(0.762, 1.14, (k, 2, 13, 1)) * (0.778 + j * 0.063)
        uv = np.broadcast_to(griduv(13, 2), (k, 2, 13, 2))
        emit(
            pts,
            quads(13, 2)[None] + 26 * np.arange(k)[:, None, None],
            normal,
            CANOPY,
            colors.reshape(-1, 3),
            uv,
        )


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
