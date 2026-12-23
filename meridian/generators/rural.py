"""Timber construction on a bay grid. The sill of the open bay is the origin.

The front porch is outside (+Z), the raised floor extends toward -Z. A
shortened wall board never changes the structural or camera coordinates.
"""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..geo import *
from ..spec import Color, Pose, Record
from .atelier import Level, scar
from .finishes import BRASS, CANOPY, CEDAR, LIME, LINING, REED, SLATE, STEELWORK, TILE_ROOF, WASHI, ZINC
from .landscape import Ground, rock, surface_height

BAY = 1.82
LIFT = 0.53


class House(Record):
    bays: Literal[3, 5, 7] = 5
    depth: int = Field(3, ge=2, le=5, strict=True)
    wood: Color = "694735"
    plaster: Color = "c0ae85"
    roof: Color = "494e53"
    paper: Color = "c9bb9e"
    moss: Color = "526438"
    wear: Level = 0.62
    growth: Level = 0.46
    opening: float = Field(1.59, ge=0, le=1.69)
    pitch: float = Field(0.44, ge=0.28, le=0.74)
    finish: Literal["tile", "boards"] = "tile"
    detailed: bool = True
    dressed: bool = True
    washitsu: bool = Field(False, exclude_if=lambda value: not value)
    shutters: Literal["paper", "patched", "closed"] = "paper"
    footings: list[Annotated[float, Field(ge=0, le=18)]] = Field(default_factory=list, max_length=25)

    @model_validator(mode="after")
    def check_footings(self):
        if self.washitsu and not self.detailed:
            raise ValueError("washitsu requires detailed=true")
        if self.footings and len(self.footings) != 3 * (self.bays + 1) + 1:
            raise ValueError("supply three footing drops per post line and one for the door stone")
        return self


def foot_points(bays, depth):
    """Sole centres in house space. Front, sill and rear, then the entry stone."""
    return np.array(
        [((k - bays / 2) * BAY, -LIFT, z) for k in range(bays + 1) for z in (1.176, 0, -depth * BAY)]
        + [(0, -LIFT, 1.646)]
    )


def foundation(land: Ground, building: House, pos, yaw):
    points = foot_points(building.bays, building.depth) @ RY(radians(yaw)).T + pos
    x, y, z = points.T
    drop = y - surface_height(land, x, z)
    if np.min(drop) < -0.29:
        raise ValueError("terrain intersects the deck. Separate the terraces or change the brook course")
    if np.max(drop) > 18:
        raise ValueError("a footing would need more than 18 m. Move the house onto a terrace")
    # The stone's lower half already beds in paths and small surface ripples.
    return np.where(drop > 0.045, np.round(drop, 4), 0.0).tolist()


class Shrine(Record):
    wood: Color = "7c3d28"
    roof: Color = "445750"
    moss: Color = "526435"
    wear: Level = 0.67
    growth: Level = 0.51


RIBBONS = (6, 14, 28, 35, 42)
Knot = Annotated[int, Field(ge=5, le=43, strict=True)]


def rope_point(opening, height, index):
    u = (np.asarray(index) - 24) / 24
    return (u * (opening / 2 + 0.123), height - 0.569 - 0.224 * (1 - u * u), 0.093)


class Gate(Record):
    wood: Color = "986042"
    cap: Color = "343631"
    wear: Level = 0.57
    moss: Color = "526435"
    growth: Level = 0.57
    opening: float = Field(2.31, ge=1.47, le=5)
    height: float = Field(2.88, ge=2.1, le=5.1)
    rope: bool = True
    ribbons: tuple[Knot, Knot, Knot, Knot, Knot] = RIBBONS

    @model_validator(mode="after")
    def check_knots(self):
        if any(b - a < 4 for a, b in zip(self.ribbons, self.ribbons[1:])):
            raise ValueError("the five knots must be ordered with a spacing of four or more steps")
        return self


class Lantern(Record):
    color: Color = "888478"
    moss: Color = "606939"
    growth: Level = 0.66
    height: float = Field(1.42, ge=0.72, le=2.7)


class Bridge(Record):
    wood: Color = "68503f"
    width: float = Field(1.67, ge=0.81, le=3.68)
    length: float = Field(5.47, ge=1.92, le=12)
    wear: Level = 0.68
    rails: bool = True


def house_marks(p):
    d = p.depth * BAY
    return {
        "threshold": Pose(pos=(0, 0, 0)),
        "porch": Pose(pos=(0, 0, 0.66)),
        "door": Pose(pos=(0, 1.04, 0.014)),
        "room": Pose(pos=(0, 0, -d / 2)),
        "inside": Pose(pos=(0, 0.624, -d + 0.512)),
        "view": Pose(pos=(0, 1.03, 1.44)),
        "hearth": Pose(pos=(0, 0.08, -0.58 * d)),
        "roof": Pose(pos=(0, 2.37 + p.pitch * (d / 2 + 1.29), 0.36 - d / 2)),
        "eave": Pose(pos=(0, 2.35, 1.65)),
        "ridge": Pose(pos=(0, 2.71 + p.pitch * (d / 2 + 1.29), 0.36 - d / 2)),
        "gutter": Pose(pos=(0, 2.32, 1.806)),
        "beam": Pose(pos=(0, 2.43, -d / 2)),
    }


def board(p, size, c, axis=1, *, lining=False):
    """Align the longitudinal fibre in the +v direction on every long face.

    Long spars, posts and veranda boards need lighting probes clear of
    their joints. An octagonal profile removes the razor-sharp arrises.
    """
    s = np.asarray(size)
    material = LINING if lining else CEDAR
    if s[axis] < 1.16 or min(s) < (0.036 if lining else 0.053) or s[axis] < 3 * max(np.delete(s, axis)):
        box(p, size, material, c, axis=axis, step=100)
        return
    a, b = (axis + 1) % 3, (axis + 2) % 3
    x, y, r = 0.5 * s[a], 0.5 * s[b], min(0.0042, min(s) * 0.065)
    # Duplicated along the sides for gradual roll-off along the worn edges.
    curve = np.array(
        [
            [x - r, y],
            [-x + r, y],
            [-x, y - r],
            [-x, -y + r],
            [-x + r, -y],
            [x - r, -y],
            [x, -y + r],
            [x, y - r],
        ]
    )
    dirs = np.array([[0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1], [1, 0], [1, 1]])
    E = np.eye(3)
    w = curve @ E[[a, b]]
    tangent = E[axis]
    length = s[axis]
    ring = w[[0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 0]]
    width = np.linalg.norm(ring[1::2] - ring[::2], axis=1)
    slope = unit(dirs @ E[[a, b]])
    m = np.arange(8)
    normals = unit(0.84 * slope[:, None] + 0.16 * slope[np.stack([(m - 1) % 8, (m + 1) % 8], axis=1)])
    n = min(31, 2 + ceil(length / 0.081)) if lining else min(15, 2 + ceil(length / 0.588))
    z = np.linspace(-length / 2, length / 2, n)
    # Keep one shared grain origin per board, exactly like the uncut stock.
    origin = np.array([rr(0, 1), rr(0, 1)])
    u = np.column_stack([np.cumsum(width) - width, np.cumsum(width)]).ravel()
    uv = np.stack(np.meshgrid(u, z + length / 2), axis=-1) + origin
    verts = np.array(p) + ring[None] + tangent * z[:, None, None]
    faces = np.array([[0, 1, 17], [0, 17, 16]])[None] + 2 * np.arange(8 * (n - 1))[:, None, None]
    emit(verts, faces, np.broadcast_to(normals.reshape(16, 3), verts.shape), material, c, uv)
    for sign in (-1, 1):
        cap = p + w + sign * tangent * (length / 2)
        f = np.column_stack([np.zeros(6), np.arange(1, 7), np.arange(2, 8)])
        emit(cap, f[:, ::sign], tangent * sign, material, tint(c, 0.798), curve + origin)


def mulberry(p, dx, h, c, hem=None):
    """Gather GI on the paper itself. The corners sit inside the lattice.

    Torn edges curl out of the picture plane and show a darker tide line.
    All edge nodes touching a slat stay pinned.
    """
    damaged = hem is not None
    u = np.linspace(0, 1, 23) if damaged else np.array([0, 0.063, 0.365, 0.65, 0.933, 1.0])
    v = np.array([0, 0.071, 0.326, 0.666, 0.92, 1.0])[:, None]
    phase = (p[0] + p[1] * 0.883 + c[1]) * 83
    x = (u - 0.5) * dx
    if damaged:
        q = np.array(hem)
        torn = np.interp(x, q[:, 0], q[:, 1])
        torn += h * 0.035 * np.sin(np.arange(len(u)) * 7.7 + phase)
        y = torn * (1 - v) + v * h
        offset = (0.017 + 0.011 * np.sin(phase + u * 17)) * np.sin(u * pi) * (1 - v) ** 3
        start = np.zeros(2)
        fade = 0.99 - 0.29 * np.exp(-v * 18)
    else:
        start = np.array([rr(0, 1), rr(0, 1)])
        y = h * v
        offset = 0.0015 * np.sin(phase + 2.312 * u + v * 3.18) * np.sin(u * pi) * np.sin(v * pi)
        fade = 0.994 - 0.071 * (1 - v) ** 2
    pts = p + coord(x, y, offset)
    uv = coord(x + dx / 2, y, 0)[..., :2] + start
    colors = c * (fade * (0.994 + 0.019 * np.sin(phase + u * 17 + v * 6)))[..., None]
    grid(pts, WASHI, colors.reshape(-1, 3), uv)


def ivy(starts, axes, widths, rolls, colors):
    """Lobed leaves with a folded centre, curling sides and a short petiole."""
    k = len(starts)
    if not k:
        return
    f = unit(axes)
    side = unit(np.cross(f, Y))
    side = side * np.cos(rolls)[:, None] + np.cross(side, f) * np.sin(rolls)[:, None]
    up = unit(np.cross(side, f))
    # In-plane distance from the midrib, distance from the node and camber.
    shape = np.array(
        [
            [0, 0.222, 0.056],
            [-0.227, 0.129, 0.033],
            [-0.377, 0.168, -0.009],
            [-0.371, 0.332, -0.011],
            [-0.54, 0.497, 0.034],
            [-0.263, 0.491, 0.024],
            [-0.312, 0.739, 0.018],
            [-0.159, 0.681, 0.046],
            [-0.084, 0.858, -0.002],
            [0, 1.076, -0.104],
            [0.135, 0.743, 0.03],
            [0.281, 0.703, 0.023],
            [0.221, 0.566, 0.069],
            [0.443, 0.517, 0.01],
            [0.318, 0.334, 0.036],
            [0.348, 0.191, -0.017],
            [0.196, 0.107, 0.016],
            [0, 0.512, 0.133],
        ]
    )
    x, t, y = shape.T[:, :, None]
    length = widths[:, None, None]
    cross = side[:, None]
    top = up[:, None]
    axial = f[:, None]
    p = starts[:, None] + length * (x * cross + t * axial + y * top)
    n = unit(top + 0.531 * x * cross + 0.32 * t * axial)
    col = colors[:, None] * (1 - 0.29 * np.abs(x) + 0.13 * t)
    uv = np.broadcast_to(
        np.column_stack([0.5 + shape[:, 0] * 0.91, shape[:, 1] * 0.77]), (k, len(shape), 2)
    )
    edge = len(shape) - 1
    idx = np.arange(edge)
    tri = np.stack([idx, (idx + 1) % edge, idx * 0 + edge], axis=-1)[:, ::-1]
    faces = tri[None] + np.arange(k)[:, None, None] * len(shape)
    emit(p, faces, n, CANOPY, col.reshape(-1, 3), uv)
    arm = np.stack([starts, p[:, 0]], axis=1)
    petiole = arm[:, :, None] + 0.00115 * cross[:, :, None] * np.array([-1, 1])[None, None, :, None]
    emit(
        petiole,
        quads(2, 2)[None] + 4 * np.arange(k)[:, None, None],
        np.broadcast_to(top[:, :, None], petiole.shape),
        CEDAR,
        np.repeat(colors * 0.77, 4, axis=0),
        np.broadcast_to(griduv(2, 2), (k, 2, 2, 2)),
    )


def tendril(top, reach, moss, count=21):
    t = np.linspace(0, 1, count)[:, None]
    phase = abs(top[0]) * 13.24 + top[1] * 3.48 + 1.6 * reach
    bend = min(0.186, reach * 0.21)
    stem = (
        top
        + X * (bend * np.sin(t * (6.34 + 0.87 * sin(phase)) + phase) * t)
        - Y * t * reach
        + Z * (np.sin(t * 7) * 0.042 + 0.067 * (1 - np.exp(-6.19 * t)) - 0.014)
    )
    tube(stem, np.linspace(0.0044, 0.00092, count), CEDAR, "4c422a", 4)
    yaw = phase + 2.39996323 * np.arange(count)
    sizes = np.random.uniform(0.046, 0.125, count) * (1.21 - t[:, 0] * 0.62)
    rolls = np.random.uniform(-0.863, 0.863, count)
    colors = rgb(moss) * np.random.uniform(0.81, 1.49, (count, 1))
    colors[:, 0] *= 0.83
    axes = coord(np.cos(yaw), -0.47 - 0.34 * np.sin(yaw * 2.7), 0.48 + np.sin(yaw))
    ivy(stem, axes, sizes, rolls, colors)


def climbers(foot, head, side, moss, growth):
    """Climbing runners take root near a post. The central opening stays clear."""
    half = foot[0]
    for j in range(round(4 * growth)):
        phase = j * 4.83 + side * half * 0.56
        t = np.linspace(0, 1, 37)[:, None]
        height = (0.464 + 0.412 * cos(phase * 1.467)) * t
        if not j:
            height = t * 0.975
        theta = 0.968 + 0.776 * np.sin(phase + 8.112 * height) + 0.21 * np.cos(phase + 25 * height)
        normal = coord(side * np.sin(theta), 0, np.cos(theta))[:, 0]
        r = 0.167 - 0.029 * height
        stem = foot + (head - foot) * height + r * normal - 0.045 * Y
        tube(stem, np.linspace(0.0075, 0.0029, len(t)), CEDAR, "53432f", 4)
        mask = np.cos(13.517 * t[:, 0] + phase) + 0.721 * np.sin(t[:, 0] * 32.37 + phase * 2.09) > -0.61
        starts = stem[mask]
        q = np.arange(len(starts))
        direction = normal[mask] * 0.946 + coord(
            np.sin(q * 2.39 + phase), 0.62 * np.cos(q * 2.15) - 0.61, 0.64
        )
        sizes = (0.054 + 0.069 * (0.5 + 0.5 * np.cos(q * 2.7 + phase))) * min(1.0, 7.37 * height.max())
        shades = rgb(moss) * V(0.834, 1.166, 1.188) * (0.92 + 0.241 * np.sin(q * 2.13 + phase))[:, None]
        ivy(starts, direction, sizes, 0.92 * np.cos(q * 1.383), shades)


def bindings(post, side, radius, wood):
    """Coils and short whiskers where the shimenawa is hitched."""
    u = np.linspace(0, 1, 92)
    a = side * u * tau * 3.468
    path = post + coord(np.sin(a) * radius, 0.073 * (u - 0.5), np.cos(a) * radius)
    tube(path, 0.0119, REED, "958561", 6)
    for i in range(13):
        p = path[11 + i * 5]
        start = p + (p - post) * 0.035
        delta = V(sin(17 * i + side) * 0.04, -0.033 - 0.041 * cos(i * 4.9) ** 2, 0.027 * cos(i * 5.7))
        tube(
            [start, start + delta * 0.37 + X * 0.017, start + delta],
            [0.003, 0.0022, 0.0007],
            REED,
            tint(wood, 1.27),
            4,
        )
    for k in (-1, 1):
        p = post + X * side * (0.21 + k * 0.028) + 0.069 * Z
        rod(p, p + Z * 0.009, 0.0081, STEELWORK, "5a4232", 7, caps=True)


def split_board(width, height, c, wear):
    """Cut a few splinters from damp, exposed end grain."""
    w = width / 2
    loss = rr(0.034, 0.32) * wear
    bottom = [(-w + i * width / 9, rr(0.1, 1.24) * loss) for i in range(10)]
    poly([*bottom, (w, height), (-w, height)], 0.016, 0.032, CEDAR, c)
    for i in range(round(15 * wear)):
        x = rr(-w * 0.86, w * 0.86)
        scar(
            V(x, loss * 1.35 + rr(0.017, 0.48), 0.016 + rr(0.0001, 0.00034)),
            X * rr(0.0009, 0.006),
            Y * rr(0.008, 0.049),
            CEDAR,
            tint(c, rr(0.27, 0.71)),
        )


def paper_screen(width, wood, paper, wear, detailed):
    w = width / 2
    box((0, 0.167, 0), (width - 0.007, 0.332, 0.032), CEDAR, tint(wood, 1.1))
    for side in (-1, 1):
        board((side * (w - 0.019), 1.013, 0), (0.038, 2.026, 0.047), wood)
    for y in (0.028, 0.33, 2.005):
        board((0, y, 0), (width, 0.045, 0.053), wood, 0)
    y0, h, dx = 0.338, 1.661 / 7, (width - 0.064) / 4
    for i in range(3):
        board(((i - 1) * dx, 1.168, 0), (0.012, 1.668, 0.023), tint(wood, 1.17))
    for j in range(6):
        board((0, y0 + (j + 1) * h, 0), (width - 0.051, 0.016, 0.028), tint(wood, 1.13), 0)
    for i in range(4):
        for j in range(7):
            p = V((i - 1.5) * dx, y0 + j * h, -0.005)
            c = tint(paper, rr(0.912, 1.031) * (1 - 0.034 * wear * (6 - j)))
            if rr(0, 1) < wear * 0.124:
                if detailed:
                    hem = [(-dx / 2 + dx * k / 8, h * rr(0.089, 0.74)) for k in range(9)]
                    mulberry(p, dx, h, c, hem)
                continue
            mulberry(p, dx, h, c)
    if detailed:
        box((w - 0.023, 0.927, 0.024), (0.018, 0.121, 0.004), STEELWORK, "4a392b")
        for y in (0.879, 0.975):
            ball((w - 0.023, y, 0.026), (0.003, 0.003, 0.002), BRASS, "87714a", 6)


def roof_half(width, run, pitch, roof, wood, moss, wear, growth, detailed, finish):
    """Ridge origin. Tile courses lap uphill. Underside stays continuous in rain."""
    length = run * hypot(1, pitch)
    with tr(O, RX(atan(pitch))):
        board((0, -0.043, length / 2), (width, 0.064, length), tint(wood, 0.68), 0)
        board((0, -0.088, length - 0.034), (width, 0.152, 0.078), wood, 0)
        for x in np.linspace(-width / 2 + 0.05, width / 2 - 0.05, round(width / 0.345)):
            board((x, -0.122, length / 2), (0.074, 0.121, length + 0.049), colorvar(wood, 0.16), 2)
        n = max(4, round(width / 0.262))
        count = round(length / 0.246)
        dx, dz = width / n, length / count
        if finish == "boards":
            for i in range(n):
                board(
                    ((i + 0.5) * dx - width / 2, 0, length / 2),
                    (dx - 0.003, 0.044, length),
                    colorvar(roof, 0.111),
                    2,
                )
        else:
            # One trough and one rolled side per tile. The lower edge exposes
            # a real vertical return instead of fading to a single plane.
            strips = np.array([0, 0.13, 0.32, 0.54, 0.73, 0.86, 0.93, 1])
            wave = np.array([0.042, 0.018, 0.005, 0, 0.011, 0.043, 0.056, 0.042])
            if not detailed:
                strips, wave = strips[::2], wave[::2]
                strips = np.r_[strips, 1]
                wave = np.r_[wave, 0.042]
            course = np.arange(n)[:, None]
            x = -width / 2 + (course + strips) * dx
            for j in range(count):
                lo = j * dz
                end = lo + dz + np.random.uniform(0.012, 0.031, (n, 1))
                base = wave[None, :] + np.random.uniform(-0.003, 0.007, (n, 1)) * wear
                edge = end + 0 * x
                pts = np.stack(
                    (
                        coord(x, base, lo),
                        coord(x, base + 0.023, edge),
                        coord(x, base - 0.002, edge + 0.003),
                    ),
                    axis=1,
                )
                # Retain sharp joints and separate colours across neighbouring tiles.
                nn = unit(np.cross(np.gradient(pts, axis=1), np.gradient(pts, axis=2)))
                palette = np.random.uniform(0.79, 1.13, (n, 1, 1, 1)) * rgb(roof)
                g = np.random.random((n, 1, 1, 1)) < growth * (0.035 + 0.18 * (j == count - 1))
                colors = np.where(g, 0.51 * rgb(moss) + 0.4 * palette, palette)
                keep = np.random.random(n) > wear * (0.009 if j != count - 1 else 0.051)
                size = len(strips) * 3
                indices = quads(len(strips), 3)[None, :, ::-1] + np.arange(n)[:, None, None] * size
                emit(
                    pts,
                    indices[keep],
                    nn,
                    TILE_ROOF,
                    np.broadcast_to(colors, pts.shape).reshape(-1, 3),
                    pts[..., [0, 2]],
                )
        if growth and detailed:
            for _ in range(round(growth * width * 4)):
                x = rr(-width / 2 + 0.088, width / 2 - 0.088)
                rock(
                    V(x, 0.032, length - rr(0.01, 0.18)),
                    (rr(0.046, 0.21), 0.071, 0.078),
                    "444638",
                    colorvar(moss),
                    0.82,
                    6,
                )


def rice_lamp(center, paper, wood, wear):
    """Unlit pendant, horizontal hoops under a crimped washi shade."""
    profile = []
    for i, t in enumerate(np.linspace(-1, 1, 45)):
        r = (0.092 + 0.222 * (1 - t * t) ** 0.715) * (1.0 - 0.017 * (i % 2))
        profile.append((r, 0.177 * t))
    lathe(center, profile, WASHI, tint(paper, 0.92), 40)
    for i, (radius, y) in enumerate(profile[::2]):
        ring(center + Y * y, radius + 0.001, 0.0019 if 0 < i < 22 else 0.006, REED, tint(wood, 1.34), 36, 4)
    rod(center - Y * 0.158, center + Y * 0.151, 0.017, CEDAR, wood, 9)
    rod(center + Y * 0.136, center + Y * 0.214, 0.045, STEELWORK, "413a30", 12, caps=True)
    rope(
        [center + Y * 0.185, center + Y * 0.23, V(center[0], 2.332, center[2])],
        0.0042,
        STEELWORK,
        "4c4032",
        5,
    )
    cord = center + X * 0.063 - Y * 0.162
    rod(cord + Y * 0.06, cord - Y * 0.236, 0.00193, REED, tint(wood, 1.28), 5)
    ball(cord - Y * 0.228, V(0.008, 0.015, 0.008), CEDAR, wood, 8)
    for _ in range(round(48 * wear)):
        a = rr(-pi, pi)
        u = rr(-0.97, 0.97)
        r = 0.092 + 0.222 * (1 - u * u) ** 0.715
        scar(
            center + Y * u * 0.177 + rad(a) * (r + 0.001),
            tanx(a) * rr(0.001, 0.007),
            Y * 0.005,
            WASHI,
            tint(paper, 0.46),
        )


def scroll(wood, paper, wear):
    """A faded ink landscape. Three cut ridges and dry strokes on a hanging roll."""
    color = tint(paper, 0.86)
    for y in (-0.615, 0.615):
        rod(V(-0.313, y, 0), V(0.313, y, 0), 0.0145, CEDAR, wood, 10, caps=True)
        for side in (-1, 1):
            rod(V(side * 0.303, y, 0), V(side * 0.334, y, 0), 0.019, STEELWORK, "4d4034", 10, caps=True)
    rope([V(-0.211, 0.622, 0), V(0, 0.761, -0.03), V(0.211, 0.622, 0)], 0.0024, REED, "716043", 5)
    sheet(O, 0.561, 1.23, WASHI, "67573f")
    sheet(Z * 0.001, 0.472, 1.02, WASHI, color, step=0.107)
    for i, pigment in enumerate(("9c9884", "7f7e71", "555750")):
        path = [
            (
                -0.236 + 0.472 * j / 40,
                0.245
                - i * 0.118
                + 0.093 * sin(j * 0.228 + i * 3)
                + 0.047 * cos(j * 0.46 + i * 2.91)
                + rr(-0.021, 0.031),
            )
            for j in range(41)
        ]
        poly(
            [(-0.236, -0.374), (0.236, -0.374), *path[::-1]], 0.0016 + 0.00042 * i, 0.00017, WASHI, pigment
        )
    for i in range(8):
        x = rr(-0.19, 0.18)
        top = rr(-0.112, 0.169)
        rod(V(x, -0.379, 0.003), V(x, top, 0.003), 0.0032, WASHI, "4b4a3e", 5)
        for f in np.linspace(0.2, 0.98, 13):
            scar(
                V(x, top - f * (0.379 + top) * 0.72, 0.004),
                X * rr(0.018, 0.064) * f,
                Y * 0.009,
                WASHI,
                "454437",
            )
    sheet(V(0.16, -0.435, 0.004), 0.031, 0.049, WASHI, "8f4234")
    for _ in range(round(113 * wear)):
        scar(
            V(rr(-0.218, 0.218), rr(-0.47, 0.47), 0.006),
            X * rr(0.001, 0.012),
            Y * rr(0.002, 0.021),
            WASHI,
            tint(paper, rr(0.37, 0.86)),
        )


def wall_age(mid, wear, plaster, wood, coat=None):
    """Flaking lime at timber junctions, a missing patch exposing narrow battens."""
    for side in (-1, 1):
        for j in range(round(56 * wear)):
            edge = rr(0.0, 1.0) ** 2
            p = mid + X * side * (0.786 - 0.389 * edge) + Y * rr(0.791, 2.139) + Z * 0.0238
            a, b = X * rr(0.004, 0.045), Y * rr(0.009, 0.128)
            c = tint(plaster, rr(0.38, 0.855))
            if coat is None:
                scar(p, a, b, LIME, c)
            else:
                coat.stain(p, a, b, c)
        y = rr(1.34, 2.14)
        x = side * 0.838
        for j in range(round(16 * wear)):
            a = mid + V(x, y, 0.0244)
            x -= side * rr(0.002, 0.048)
            y -= rr(0.002, 0.047)
            b = mid + V(x, y, 0.0244)
            if coat is None:
                rod(a, b, 0.0025, CEDAR, tint(wood, 0.55), 4)
            else:
                coat.split(a, b)
    if wear > 0.46 and rr(0, 1) < wear * 0.73:
        center = mid + V(pick((-1, 1)) * 0.619, rr(1.07, 1.87), 0.024)
        radius = rr(0.119, 0.25) * wear
        rim = [
            (cos(a) * radius * rr(0.81, 1.13), sin(a) * radius * rr(0.8, 1.28))
            for a in np.linspace(0, tau, 22)[:-1]
        ]
        with tr(center):
            if coat is None:
                poly(rim, 0.001, 0.0005, LIME, "4c3f31")
            else:
                coat.broken(center, rim)
            for y in np.arange(-radius * 0.75, radius * 0.76, 0.043):
                length = 2 * sqrt(max(0.001, (radius * 0.906) ** 2 - y * y))
                c = colorvar(wood)
                if coat is None:
                    board((0, y, 0.003), (length, 0.022, 0.0031), c, 0)
                else:
                    coat.batten(c)


def room_details(w, d, wood, paper, plaster, wear):
    # A full open bay beyond the veranda. A low transom leaves a clear sight
    # line to the furniture. The joist is also the pendant support.
    mid = -d * 0.344
    board((0, 2.258, mid), (2 * w, 0.176, 0.143), wood, 0)
    board((0, 2.047, mid), (2 * w, 0.071, 0.11), wood, 0)
    for i in range(round(2 * w / 0.113)):
        x = (i + 0.5) * (2 * w / round(2 * w / 0.113)) - w
        board((x, 2.122, mid), (0.022, 0.151, 0.035), tint(wood, 0.8))
    # Keep furniture surfaces clear of the pendant.
    rice_lamp(V(1.527, 1.822, mid), paper, wood, wear)
    with tr(V(0.311, 1.408, -d + 0.105), RZ(rr(-0.037, 0.038) * wear)):
        scroll(wood, paper, wear)
    # Broken slatted reed blind at an outside corner, beyond the main approach.
    for side in (-1, 1):
        center = V((w - 0.903) * side, 2.249, 1.226)
        board(center, (1.59, 0.047, 0.045), tint(wood, 0.736), 0)
        length = rr(0.45, 1.48)
        sag = rr(0.026, 0.27) * wear
        for x in (-0.607, 0.444):
            a = center + X * x + Z * 0.018
            rod(a, a - Y * (length + sag * x / 1.49 + 0.114), 0.0031, REED, "4e3821", 5)
        for j in range(round(length / 0.022)):
            f = (j + 1) * 0.022 / length
            a = center - Y * (length * f) + Z * (0.026 + 0.036 * sin(f * 2.95))
            left, right = rr(-0.753, -0.726), rr(0.719, 0.742)
            if rr(0, 1) < wear * 0.156:
                right -= rr(0.13, 0.57)
            with tr(a + X * ((left + right) * 0.5), RZ(-sag * f / 1.49)):
                box(O, (right - left, 0.017, 0.007), REED, colorvar("977856", 0.22), axis=0)
    # Dust and fragments drift into the otherwise sheltered front edge.
    for _ in range(round(95 * wear)):
        x = rr(-w + 0.18, w - 0.18)
        z = -rr(0.129, 0.896)
        if abs(x) > 0.76:
            yaw = rr(-pi, pi)
            p = V(x, rr(0.001, 0.004), z)
            scar(
                p, rad(yaw) * rr(0.008, 0.069), tanx(yaw) * rr(0.004, 0.022), REED, colorvar("755939", 0.33)
            )


def house(
    bays,
    depth,
    wood,
    plaster,
    roof,
    paper,
    moss,
    wear,
    growth,
    opening,
    pitch,
    finish,
    detailed,
    dressed,
    shutters,
    footings=(),
    washitsu=False,
):
    w, d = bays * BAY / 2, depth * BAY
    eave = 2.37
    run = d / 2 + 1.29
    ridge = V(0, eave + run * pitch, 0.36 - d / 2)
    span = 2 * w + 1.23
    for side in (-1, 1):
        with tr(ridge, RY(0 if side > 0 else pi)):
            roof_half(span, run, pitch, roof, wood, moss, wear, growth, detailed, finish)
    for k in range(3):
        board(
            ridge + Y * (0.039 + k * 0.058),
            (span + 0.086 * k, 0.067, 0.327 - 0.034 * k),
            tint(wood, 0.56),
            0,
        )
    rod(
        ridge + Y * 0.219 - X * (w + 0.77),
        ridge + Y * 0.219 + X * (w + 0.77),
        0.098,
        TILE_ROOF,
        roof,
        16,
        caps=True,
    )
    for side in (-1, 1):
        # Gable with louvres and posts. Below it a rear wall of overlapping cedar.
        with tr(V(side * w, 0, ridge[2]), RY(side * pi / 2)):
            g = ridge[1]
            poly([(-run + 0.32, 2.24), (run - 0.32, 2.24), (0, g - 0.04)], -0.023, 0.058, LIME, plaster)
            for x in np.linspace(-run + 0.43, run - 0.43, 9):
                top = g - abs(x) * pitch
                board((x, (top + 2.21) / 2, 0.026), (0.079, top - 2.21, 0.09), wood)
            for k in range(6):
                with tr(V(0, g - 0.96 + 0.075 * k, 0.092), RX(0.52)):
                    board(O, (0.68, 0.089, 0.043), tint(wood, 0.48), 0)
            for sign in (-1, 1):
                beam(
                    V(0, g - 0.108, 0.618),
                    V(sign * run, eave - 0.082, 0.618),
                    0.148,
                    0.224,
                    CEDAR,
                    tint(wood, 0.72),
                )
        for k in range(depth + 1):
            board((w * side, 1.027, -k * BAY), (0.142, 2.88, 0.146), colorvar(wood, 0.13))
        for y in (0.17, 1.11, 2.272):
            board((side * w, y, -d / 2), (0.104, 0.093, d), wood, 2)
        for k in range(depth):
            mid = -BAY * (k + 0.5)
            if k == depth - 1 or (k == 0 and side > 0):
                for i in (-1, 1):
                    with tr(V(w * side, 0, mid + i * 0.433), RY(side * pi / 2)):
                        paper_screen(0.86, wood, paper, wear, detailed)
                box((w * side, 2.166, mid), (0.11, 0.316, BAY - 0.11), LIME, plaster)
            else:
                for i in range(10):
                    with tr(V(w * side, -0.085, mid + (i - 4.5) * 0.173), RY(side * pi / 2)):
                        board((0, 1.188, 0), (0.17, 2.366, 0.072), colorvar(wood, 0.149))
    # Room and porch deck. The woven surface is flush for supported props.
    box((0, -0.11, -d / 2), (2 * w, 0.13, d), CEDAR, tint(wood, 0.43))
    if washitsu:
        from . import washitsu as room

        room.floor(bays, depth, BAY)
    else:
        for i in range(bays):
            for j in range(depth * 2):
                x, z = (i - (bays - 1) / 2) * BAY, (-0.5 - j) * BAY / 2
                box(
                    (x, -0.023, z),
                    (BAY - 0.002, 0.046, BAY / 2 - 0.002),
                    REED,
                    colorvar("b3a072", 0.109),
                    step=0.186 if detailed else 10,
                    axis=0,
                )
                for s in (-1, 1):
                    box(
                        (x, 0.00026, z + s * (BAY / 4 - 0.016)),
                        (BAY - 0.002, 0.00049, 0.030),
                        REED,
                        colorvar("43463d"),
                    )
    for i in range(bays * 2):
        x = (i - bays + 0.5) * BAY / 2
        board((x, -0.14, 0.643), (0.094, 0.16, 1.351), wood, 2)
    for i in range(bays * 10):
        x = (i - bays * 5 + 0.5) * BAY / 10
        with tr(V(x, -0.031, 0.64), RX(rr(-0.032, 0.014) * wear if abs(x) > 1.5 else 0)):
            length = rr(1.218, 1.26) - (rr(0.08, 0.5) * wear if abs(x) > 1.4 and rr(0, 1) < 0.12 else 0)
            board(
                (0, 0, (length - 1.26) * 0.5), (BAY / 10 - 0.004, 0.053, length), colorvar(wood, 0.163), 2
            )
            if detailed:
                for z in (-0.511, 0.511):
                    for u in (-0.061, 0.061):
                        rod(V(u, 0.0265, z), V(u, 0.028, z), 0.0042, STEELWORK, "383830", 7, caps=True)
                for _ in range(round(5 * wear)):
                    scar(
                        V(rr(-0.069, 0.069), 0.0269, rr(-0.45, 0.45)),
                        X * rr(0.002, 0.01),
                        -Z * rr(0.019, 0.139),
                        CEDAR,
                        tint(wood, 0.57),
                    )
    feet = foot_points(bays, depth)
    if footings:
        feet[:, 1] -= footings
    for k in range(bays + 1):
        x = (k - bays / 2) * BAY
        for foot in feet[k * 3 : k * 3 + 3]:
            z = foot[2]
            rock(foot, (0.227, 0.38, 0.23), colorvar("79746b"), moss, growth * 0.62, 8)
            board((x, 1.051, z), (0.128, 2.947, 0.128), colorvar(wood))
            box((x, -0.319, z), (0.14, 0.137, 0.14), CEDAR, tint(wood, 0.54))
        board((x, 2.36, 0.39 - d / 2), (0.139, 0.184, d + 1.91), colorvar(wood), 2)
        if detailed:
            beam(V(x, 1.986, 1.171), V(x, 2.32, 0.782), 0.066, 0.089, CEDAR, wood)
    for z in (1.172, 0, -d):
        board((0, -0.133, z), (2 * w + 0.08, 0.16, 0.153), tint(wood, 0.8), 0)
        board((0, 2.329, z), (2 * w + 0.29, 0.212, 0.188), wood, 0)
    for i in range(bays):
        x = (i - (bays - 1) / 2) * BAY
        if washitsu:
            mid = V(x, 0, -d)
            colour = colorvar(plaster)
            backing = (room.BACK - 0.069) * 0.5
            box((x, 1.164, -d + backing), (BAY - 0.082, 2.339, room.BACK + 0.069), LIME, colour, step=0.119)
            coat = room.Wall(mid, colour, wear)
            wall_age(mid, wear, plaster, wood, coat)
            coat.draw()
        else:
            box(
                (x, 1.164, -d - 0.023),
                (BAY - 0.082, 2.339, 0.092),
                LIME,
                colorvar(plaster),
                step=0.119 if detailed else 10,
            )
            if detailed:
                wall_age(V(x, 0, -d), wear, plaster, wood)
        for j in range(4):
            board(
                (x, 0.091 + j * 0.197, -d + 0.038),
                (BAY - 0.119, 0.19, 0.04),
                colorvar(wood),
                0,
                lining=washitsu,
            )
        if detailed:
            for j in range(11):
                board((x + (j - 5) * 0.161, 1.138, -d - 0.104), (0.158, 2.368, 0.043), colorvar(wood))
        board((x, 2.047, 0), (BAY, 0.08, 0.202), wood, 0)
        box((x, 2.195, 0), (BAY - 0.11, 0.234, 0.118), LIME, tint(plaster, 0.83))
        board((x, 0.011, 0), (BAY, 0.025, 0.193), wood, 0)
        if not x:
            for side in (-1, 1):
                with tr(V(side * (opening / 2 + 0.425), 0.015, 0.093)):
                    paper_screen(0.85, wood, paper, wear, detailed)
        elif abs(x) < 1.5 * BAY and (shutters == "paper" or shutters == "patched" and x > 0):
            for side in (-1, 1):
                with tr(V(x + side * 0.43, 0.015, -0.007)):
                    paper_screen(0.857, wood, paper, wear, detailed)
        else:
            for j in range(11):
                with tr(V(x + (j - 5) * 0.157, -0.013, 0.054)):
                    split_board(0.154, 2.074, colorvar(wood, 0.18), wear)
            for y in (0.21, 1.18, 1.87):
                board((x, y, -0.009), (BAY - 0.08, 0.076, 0.115), wood, 0)
    if detailed and dressed:
        room_details(w, d, wood, paper, plaster, wear)
    # Rain gutter, drain elbow and downpipe. No post, chain or decoration in the door span.
    rod(V(-w - 0.53, 2.282, 1.71), V(w + 0.53, 2.282, 1.71), 0.061, ZINC, "42403c", 14)
    rope(
        [
            V(w - 0.25, 2.288, 1.7),
            V(w - 0.25, 2.107, 1.64),
            V(w - 0.117, 1.943, 1.28),
            V(w - 0.117, 0.411, 1.28),
            V(w - 0.117, -0.21, 1.48),
        ],
        0.042,
        ZINC,
        "4c5049",
        10,
    )
    rock(feet[-1] + Y * 0.067, (0.739, 0.341, 0.431), "847f71", moss, growth * 0.34)
    for _ in range(round(growth * (28 if detailed else 9))):
        x = pick((-1, 1)) * rr(1.44, w + 0.41)
        tendril(V(x, 2.376, 1.684), rr(0.23, 2.17), colorvar(moss), 17 if detailed else 9)
    if footings:
        trestle(feet[:-1].reshape(-1, 3, 3), wood)


def trestle(feet, wood):
    """Wet sill posts and transverse ties, fitted after all wear draws."""
    for k, row in enumerate(feet):
        for j, p in enumerate(row):
            x, base, z = p
            if base >= -LIFT:
                continue
            low, high = base + 0.057, -0.205
            girth = 0.164 if base > -1.78 else 0.214
            board((x, (low + high) / 2, z), (girth, high - low, girth), tint(wood, 0.674))
            for y in (low + 0.122, high - 0.058):
                box((x, y, z), (girth + 0.014, 0.047, girth + 0.014), STEELWORK, "43372a")
            if base > -1.15:
                continue
            # A knee brace meets the load-bearing sill, including at a corner
            # where the next footing is already on dry ground.
            for sign in (-1, 1):
                if 0 <= k + sign < len(feet):
                    arm = min(0.813, (-base - 0.47) * 0.59)
                    beam(
                        V(x, -0.18 - arm, z),
                        V(x + sign * arm, -0.157, z),
                        0.111,
                        0.134,
                        CEDAR,
                        tint(wood, 0.74),
                    )
            for neighbor in (feet[k - 1, j] if k else None, row[j - 1] if j else None):
                if neighbor is None:
                    continue
                bottom = max(base, neighbor[1]) + 0.28
                if bottom > -1.38:
                    continue
                a = V(x, bottom, z)
                b = V(neighbor[0], bottom, neighbor[2])
                beam(a, b, 0.145, 0.152, CEDAR, tint(wood, 0.48))
                sections = max(1, ceil((-0.57 - bottom) / 2.04))
                for i in range(sections):
                    left, right = (a, b) if (k + i + j) % 2 else (b, a)
                    span = (-0.57 - bottom) / sections
                    beam(
                        left + Y * (i * span),
                        right + Y * ((i + 1) * span),
                        0.11,
                        0.124,
                        CEDAR,
                        tint(wood, 0.66),
                    )


def gate(wood, cap, wear, moss, growth, opening, height, rope, ribbons=RIBBONS):
    h = height
    arm = opening * 0.815 + 0.317
    half = opening / 2 + 0.123
    cross = h - 0.524
    for side in (-1, 1):
        p = X * side * (half + 0.078)
        rock(p, (0.312, 0.339, 0.335), "807869", moss, growth, 10)
        foot = p + Y * 0.068
        head = X * side * half + Y * h
        rod(foot, head, (0.153, 0.124), CEDAR, colorvar(wood, 0.077), 18, step=0.25, caps=True)
        rod(p, p + Y * 0.32, 0.165, STEELWORK, "4d4438", 18, caps=True)
        rod(head - Y * 0.139, head - Y * 0.089, 0.174, CEDAR, tint(wood, 0.73), 16, caps=True)
        climbers(foot, head, side, moss, growth)
        if rope:
            station = (cross - 0.045 - foot[1]) / (h - foot[1])
            bindings(foot + (head - foot) * station, side, 0.164 - 0.029 * station, wood)
        for _ in range(round(54 * wear)):
            u, a = rr(0.133, 0.934), rr(-pi, pi)
            radius = 0.153 - u * 0.029
            scar(
                foot + (head - foot) * u + rad(a) * radius,
                tanx(a) * rr(0.004, 0.016),
                Y * rr(0.021, 0.137),
                CEDAR,
                tint(wood, rr(0.37, 1.49)),
            )
    board((0, cross, 0), (arm * 1.837, 0.162, 0.134), wood, 0)
    board((0, 0.5 * (cross + h), 0), (0.25, h - cross, 0.147), wood)
    # Continuous curved crossbeam and dark rain cap.
    xs = np.linspace(-arm, arm, 31)
    for y, width, thick, mat, c in (
        (-0.108, 0.179, 0.283, CEDAR, wood),
        (0.021, 0.115, 0.384, TILE_ROOF, cap),
    ):
        ys = y + h + 0.193 * (xs / arm) ** 4
        poly([*zip(xs, ys + width / 2), *zip(xs[::-1], ys[::-1] - width / 2)], thick / 2, thick, mat, c)
    if rope:
        u = np.linspace(-1, 1, 49)
        pts = coord(u * half, cross - 0.045 - 0.224 * (1 - u * u), 0.093)
        for j in range(3):
            a = u * 71 + tau * j / 3
            tube(
                pts + 0.009 * coord(np.zeros_like(u), np.cos(a), np.sin(a)),
                0.012,
                REED,
                colorvar("9c8356"),
                5,
            )
        # Shift only the knots. The rope and all randomly drawn angles stay in place.
        for i in ribbons:
            p = pts[i]
            with tr(p, RZ(rr(-0.15, 0.15))):
                for j in range(3):
                    with tr(V(0.012, -0.065, 0) * j):
                        poly(
                            [(0, 0), (0.049, 0), (0.037, -0.084), (-0.023, -0.058)],
                            0.012,
                            0.001,
                            WASHI,
                            "c4b998",
                        )
    for _ in range(round(growth * 9)):
        x = rr(-arm + 0.04, arm - 0.04)
        tendril(V(x, h + 0.063 + 0.193 * (x / arm) ** 4, 0.196), rr(0.14, 0.94), colorvar(moss), 11)
    for i in range(round(growth * 86)):
        locus = (0.61 + 0.162 * cos(i * 2.7)) * pick((-1, 1))
        x = arm * min(0.944, max(-0.944, locus + rr(-0.242, 0.242)))
        y = h + 0.073 + 0.193 * (x / arm) ** 4
        rock(
            V(x, y, rr(-0.173, 0.169)),
            (rr(0.044, 0.124), rr(0.012, 0.06), rr(0.024, 0.081)),
            tint(moss, 0.58),
            colorvar(moss, 0.45),
            0.86,
            6,
        )


def lantern(color, moss, growth, height):
    with tr(scale=height / 1.42):
        lathe(
            O,
            [
                (0, 0),
                (0.341, 0),
                (0.341, 0.106),
                (0.29, 0.126),
                (0.243, 0.205),
                (0.161, 0.213),
                (0.126, 0.268),
                (0.081, 0.665),
                (0.112, 0.686),
                (0.112, 0.74),
                (0.197, 0.758),
                (0.26, 0.816),
                (0.26, 0.867),
                (0, 0.867),
            ],
            SLATE,
            color,
            8,
            hard=True,
        )
        box((0, 0.989, 0), (0.274, 0.286, 0.274), SLATE, tint(color, 0.37))
        for i in range(4):
            with tr(O, RY(pi * i / 2)):
                box((0.145, 0.986, 0.145), (0.067, 0.276, 0.067), SLATE, color)
                for x in (-0.061, 0, 0.061):
                    box((x, 0.986, 0.145), (0.011, 0.258, 0.019), CEDAR, "30291d")
                box((0, 1.04, 0.151), (0.273, 0.014, 0.019), CEDAR, "30291d")
        lathe(
            O,
            [
                (0, 1.116),
                (0.268, 1.116),
                (0.327, 1.149),
                (0.33, 1.184),
                (0.192, 1.219),
                (0.075, 1.32),
                (0, 1.323),
            ],
            SLATE,
            color,
            6,
            hard=True,
        )
        ball(Y * 1.359, V(0.073, 0.089, 0.073), SLATE, color)
        for _ in range(round(37 * growth)):
            u = rr(0.04, 0.281)
            rock(
                Y * (1.315 - 0.53 * u) + rad(rr(0, tau)) * u,
                (0.083, rr(0.029, 0.121), 0.071),
                tint(moss, 0.66),
                colorvar(moss),
                0.86,
                6,
            )


def sanctuary(wood, roof, moss, wear, growth):
    # Stone plinth and the small timber inner sanctuary.
    for i in range(5):
        w = 3.48 - 0.201 * i
        box(
            (0, 0.078 + i * 0.152, -0.28 - 0.126 * i),
            (w, 0.154, 3.11 - 0.252 * i),
            SLATE,
            colorvar("817d71", 0.137),
        )
    for sign in (-1, 1):
        for z in (-1.481, -0.316, 0.416):
            p = V(sign * 0.786, 0.737, z)
            rod(p, p + Y * 1.99, 0.101, CEDAR, colorvar(wood), 12, caps=True)
            rod(p, p + Y * 0.194, 0.119, STEELWORK, "4b4134", 12, caps=True)
            for i in range(3):
                board(p + Y * (1.596 + i * 0.118), (0.261 + i * 0.163, 0.115, 0.241 + i * 0.066), wood, 0)
                board(p + Y * (1.657 + i * 0.118), (0.198, 0.102, 0.36 + i * 0.113), tint(wood, 0.82), 2)
        for k in range(12):
            board((sign * 0.736, 1.541, -1.533 + 0.111 * k), (0.064, 1.56, 0.108), colorvar(wood))
        for z in (-0.45, -0.131, 0.366):
            board((sign * 1.008, 1.081, z), (0.068, 0.619, 0.068), wood)
        for y in (0.954, 1.309):
            board((sign * 1.008, y, -0.033), (0.075, 0.055, 1.202), wood, 2)
        for j in range(6):
            board((sign * (0.059 + 0.116 * j), 1.531, -0.321), (0.113, 1.54, 0.078), colorvar(wood))
        for y in (0.96, 1.94):
            box((sign * 0.385, y, -0.271), (0.673, 0.076, 0.046), BRASS, "92794a")
        ball(V(sign * 0.069, 1.557, -0.214), V(0.052, 0.054, 0.027), BRASS, "ab8b57", 12)
    box((0, 1.604, -1.5), (1.507, 1.7, 0.054), CEDAR, wood)
    board((0, 2.393, 0.42), (2.47, 0.193, 0.212), wood, 0)
    for i in range(22):
        board(((i - 10.5) * 0.111, 0.789, -0.675), (0.109, 0.073, 2.492), colorvar(wood), 2)
    for z in (0.426, -1.431):
        with tr(V(0, 2.514, z)):
            poly([(-1.178, 0), (1.178, 0), (0, 0.838)], 0.018, 0.057, CEDAR, tint(wood, 0.71))
            board(Y * 0.304, (1.594, 0.097, 0.169), wood, 0)
            board(Y * 0.38, (0.124, 0.769, 0.172), wood)
    for sign in (-1, 1):
        with tr(V(0, 3.588, -0.499), RY(sign * pi / 2)):
            roof_half(3.606, 1.571, 0.641, roof, wood, moss, wear, growth, True, "tile")
    rod(V(0, 3.69, -2.382), V(0, 3.69, 1.391), 0.123, TILE_ROOF, roof, 16, caps=True)
    for i in range(4):
        t = np.linspace(0, 1, 64)
        a = i * tau / 4 + t * 64
        tube(
            coord(0.021 * np.cos(a), 2.392 - 1.312 * t, 0.51 + 0.021 * np.sin(a)), 0.016, REED, "ae9159", 5
        )
    ball(V(0, 2.177, 0.515), V(0.157, 0.163, 0.157), BRASS, "8c7039", 20)
    for _ in range(round(growth * 37)):
        u = pick((-1, 1)) * rr(0.81, 1.71)
        rock(
            V(u, 0.082, rr(0.312, 1.455)), (0.236, 0.316, 0.188), "6c6d54", colorvar(moss), rr(0.43, 1.0), 8
        )
    for _ in range(round(growth * 19)):
        u = rr(-1.54, 1.54)
        tendril(V(u, 3.565 - abs(u) * 0.639, 1.308), rr(0.11, 0.91), colorvar(moss), 13)


def bridge(wood, width, length, wear, rails):
    # Long axis X. The midpoint of the walkable surface is the origin.
    n = round(length / 0.181)
    step = length / n
    h = length / 2
    for i in range(n):
        x = (i + 0.5) * step - h
        with tr(X * x, RX(rr(-0.021, 0.022) * wear)):
            board(
                (0, -0.031, 0),
                (step - 0.006, 0.062, width + rr(-0.045, 0.044) * wear),
                colorvar(wood, 0.17),
                2,
            )
            for s in (-1, 1):
                z = s * (width / 2 - 0.171)
                rod(V(0, 0, z), V(0, 0.005, z), 0.012, STEELWORK, "4b3425", 8, caps=True)
    for sign in (-1, 1):
        z = (width / 2 - 0.128) * sign
        board((0, -0.17, z), (length + 0.31, 0.221, 0.178), tint(wood, 0.73), 0)
        if rails:
            for x in np.linspace(-h + 0.134, h - 0.134, 1 + ceil(length / 1.655)):
                board((x, 0.371, z), (0.107, 0.851, 0.107), colorvar(wood, 0.16))
            for y in (0.319, 0.818):
                board((0, y, z), (length - 0.04, 0.061, 0.117), colorvar(wood), 0)


class Chest(Record):
    width: float = Field(1.239, ge=0.76, le=2.1)
    wood: Color = "78442c"
    wear: Level = 0.63


def chest(width, wood, wear):
    """Low cedar tansu with separate rails, fitted panels and iron drop pulls."""
    w = width / 2
    metal = "302d26"
    box((0, 0.421, -0.037), (width - 0.052, 0.84, 0.391), CEDAR, tint(wood, 0.34))
    for sign in (-1, 1):
        board((sign * (w - 0.024), 0.43, 0), (0.046, 0.86, 0.482), colorvar(wood))
        for y in (0.089, 0.736):
            p = V(sign * (w - 0.024), y, 0.246)
            box(p, (0.049, 0.174, 0.009), STEELWORK, metal)
            for s in (-1, 1):
                ball(p + Z * 0.005 + Y * 0.061 * s, V(0.006, 0.006, 0.002), STEELWORK, "5c5343", 6)
    board((0, 0.852, 0), (width + 0.013, 0.036, 0.493), wood, 0)
    board((0, 0.041, 0), (width, 0.082, 0.491), tint(wood, 0.79), 0)
    for row in range(4):
        h = 0.188
        y = 0.082 + (0.5 + row) * h
        board((0, y - h / 2, 0.192), (width - 0.084, 0.016, 0.102), wood, 0)
        cols = 1 if row < 2 else 2 if row == 2 else 3
        dx = (width - 0.102) / cols
        for col in range(cols):
            amount = wear * rr(0.048, 0.19) if rr(0, 1) < 0.24 else 0
            with tr(V((col + 0.5 - cols / 2) * dx, y, 0.243 + amount)):
                board((0, 0, -0.027), (dx - 0.005, 0.169, 0.054), colorvar(wood, 0.18), 0)
                for side in (-1, 1):
                    box((side * (dx / 2 - 0.014), 0, -0.12), (0.018, 0.143, 0.168), CEDAR, wood)
                    for top in (-1, 1):
                        box(
                            (side * (dx / 2 - 0.034), top * 0.062, 0.002),
                            (0.066, 0.038, 0.006),
                            STEELWORK,
                            metal,
                        )
                box((0, 0.043, 0.004), (0.051, 0.057, 0.009), STEELWORK, metal)
                ball(V(0, 0.048, 0.011), V(0.009, 0.009, 0.004), BRASS, "957a50", 8)
                for u in (-0.248, 0.248) if cols == 1 else (0,):
                    for sign in (-1, 1):
                        a = V(u + sign * 0.052, 0.011, 0)
                        rod(a, a + Z * 0.027, 0.012, STEELWORK, metal, 9, caps=True)
                    rope(
                        [
                            V(u - 0.052, 0.016, 0.026),
                            V(u - 0.058, -0.017, 0.031),
                            V(u, -0.041, 0.043),
                            V(u + 0.058, -0.017, 0.031),
                            V(u + 0.052, 0.016, 0.026),
                        ],
                        0.006,
                        STEELWORK,
                        "443d31",
                        7,
                        4,
                    )
                for _ in range(round(12 * wear)):
                    scar(
                        V(rr(-dx * 0.34, dx * 0.34), rr(-0.081, -0.065), rr(0.0001, 0.00033)),
                        X * rr(0.007, 0.028),
                        Y * rr(0.001, 0.004),
                        CEDAR,
                        tint(wood, 1.49),
                    )


class Seat(Record):
    color: Color = "465456"
    wear: Level = 0.51


def cushion(color, wear):
    """Compressed, tufted floor cushion with an uneven stitched border."""
    from .finishes import TEXTILE

    coords = np.linspace(-1, 1, 27)
    x, z = np.meshgrid(coords, coords[::-1])
    bulge = np.maximum(0, (1 - x * x) * (1 - z * z)) ** 0.37
    warp = (0.006 * np.cos(x * 17 + z * 11) + 0.005 * np.sin(z * 31 - x)) * wear
    dip = np.exp(-13 * (x * x + z * z)) * (0.039 + 0.014 * wear)
    p = coord(
        x * 0.286 * (1 - 0.09 * z * z),
        0.043 + bulge * (0.071 + warp - dip),
        z * 0.263 * (1 - 0.081 * x * x),
    )
    c = rgb(color) * (1 - 0.24 * bulge + 0.14 * np.sin(7 * x + z) * wear)[..., None]
    grid(p, TEXTILE, c.reshape(-1, 3))
    bottom = p.copy()
    bottom[..., 1] = 0.043 * (1 - bulge) ** 3
    grid(bottom, TEXTILE, tint(color, 0.76), flip=True)
    for edge in (p[0], p[-1], p[:, 0], p[:, -1]):
        tube(edge, 0.0031, TEXTILE, tint(color, 1.41), 5)
    ball(Y * (0.117 - 0.039 - 0.014 * wear), V(0.018, 0.007, 0.018), TEXTILE, tint(color, 0.72), 10)
