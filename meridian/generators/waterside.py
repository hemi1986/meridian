"""Waterline, pilings and forested shore. The still level of the lake is local Y=0."""

from pydantic import Field, model_validator

from ..geo import *
from ..spec import Color, Pose, Record
from . import cordage
from .atelier import Level, scar
from .finishes import BRASS, CEDAR, DISTANT, LAKE, PIGMENT, REED, STEELWORK, TILE_ROOF, ZINC
from .rural import board


class Lake(Record):
    """Metric wind waves, ordered from the largest to the smallest wavelengths."""

    span: float = Field(570, ge=16, le=1200)
    color: Color = "274443"
    chop: float = Field(0.66, ge=0, le=1.65)
    phase: float | None = Field(None, ge=0, le=6.284)


def lake_axis(span):
    """12.5 cm cells at the hero, gradually widening under the far bank."""
    values = list(np.linspace(0.0, 6.0, 49))
    while values[-1] < span * 0.5:
        values.append(values[-1] + 0.125 + 0.094 * (values[-1] - 6))
    if values[-1] - span * 0.5 > 0.91 * (values[-1] - values[-2]):
        values.pop()
    values[-1] = span * 0.5
    return np.array([-x for x in values[:0:-1]] + values)


def lake(span, color, chop, phase):
    axis = lake_axis(span)
    x, z = np.meshgrid(axis, -axis)
    uv = np.empty((*x.shape, 2))
    uv[:] = [chop, rr(0, tau) if phase is None else phase]
    grid(coord(x, 0, z), LAKE, color, uv, n=Y)


def lake_marks(p):
    return {"ripple": Pose(pos=(0, 0.038, 0)), "reach": Pose(pos=(0, 0.08, -min(38, p.span * 0.34)))}


class Ridge(Record):
    """Three wooded ridges encircle the origin. Radius is the nominal distance to the first bank."""

    radius: float = Field(122, ge=48, le=152)
    relief: float = Field(27, ge=5, le=55)
    trees: int = Field(3720, ge=0, le=12000, strict=True)
    leaf: Color = "304633"
    rock: Color = "686256"
    detail: int = Field(2, ge=0, le=3, strict=True)
    saddle: float = Field(7, ge=-180, le=180)


def ridge_marks(p):
    # A stable bearing towards the low pass, with a nominal datum rather
    # than a promise of contact with the irregular bank.
    direction = RY(-radians(p.saddle)) @ (-Z)
    return {"shore": Pose(pos=tuple(p.radius * (direction + Y * 0.05)), rot=(0, -p.saddle, 0))}


def hill(theta, phase, bands):
    return sum(a * np.sin(theta * k + phi) for (a, k), phi in zip(bands, phase, strict=True))


def shore_mesh(i, radius, relief, detail, saddle):
    """Winding contours. Every section closes at the branch cut."""
    n = (354, 648, 948, 1314)[detail]
    rows = (10, 14, 19, 24)[detail]
    a = np.linspace(-pi, pi, n + 1)[None, :]
    u = np.linspace(0, 1, rows)[:, None]
    d = (1.0, 1.66, 2.52)[i]
    mix = hill(
        a, np.random.uniform(0, tau, 5), [(0.15, 3), (0.081, 5), (0.048, 9), (0.026, 18), (0.008, 37)]
    )
    bank = radius * d * (1.0 + mix)
    distance = bank + radius * (0.329 + 0.118 * i) * u
    t = a - radians(saddle)
    gap = 0.5 + 0.5 * np.cos(t * (2 + i) + 0.17 - 0.23 * i)
    low = 1 - 0.82 * gap ** (2.4 + i * 0.44)
    ridge = hill(
        a,
        np.random.uniform(0, tau, 7),
        [(0.15, 4), (0.126, 7), (0.079, 13), (0.044, 21), (0.023, 43), (0.012, 67), (0.006, 98)],
    )
    height = 2.61 + relief * (0.57, 1.12, 1.96)[i] * np.clip(low + ridge, 0.034, 1.22)
    # A steeper undercut at the shore keeps the waterline in a closed ring.
    # Break the radial symmetry of profile lines without inverting any triangle on the plateau.
    bend = 0.148 * np.cos(a * 8 + 1.98 * i) + 0.121 * np.sin(17 * a + 2.7 * i)
    rise = np.sin((u + u * (1 - u) * bend) * pi * 0.97) ** 1.17
    jitter = 0.5 + 0.25 * np.sin(61 * a + u * 5) + 0.25 * np.sin(29 * a - u * 7.5)
    # Stable ridgeline at any tessellation. Keep individual stones and crowns below the macro scale.
    detail_noise = hill(
        a + u * 0.026, np.random.uniform(0, tau, 4), [(0.023, 93), (0.018, 129), (0.012, 211), (0.013, 294)]
    )
    contours = 1 + (0.086 - 0.162 * jitter) * np.sin(pi * u) + detail_noise
    grain = np.random.default_rng(np.random.randint(2**30))
    contours += grain.uniform(-0.009, 0.012, (rows, n + 1))
    y = height * rise * contours - 1.6
    y += 0.57 * np.sin(5 * a + u * 19) * rise
    y = np.maximum(y, 1.97 * rise - 1.6)
    xyz = coord(np.sin(a) * distance, y, -np.cos(a) * distance)
    xyz[:, -1] = xyz[:, 0]
    return xyz


def foliage(roots, heights, radii, broad, colour, lean, detail):
    """Sunlit tufts around the crown. Crooked branch tips interrupt the tree silhouette."""
    n = len(roots)
    count = (0, 5, 11, 17)[detail]
    if not n or not count:
        return
    rng = np.random.default_rng(np.random.randint(2**30))
    index = np.arange(count)[None, :]
    # Branches spiral around the trunk. Distinct axes keep adjacent
    # crowns from sharing a common outline or stem direction.
    phi = rng.uniform(-pi, pi, (n, 1)) + index * 2.399963 + rng.uniform(-0.45, 0.45, (n, count))
    radial = coord(np.sin(phi), 0, np.cos(phi))
    side = coord(np.cos(phi), 0, -np.sin(phi))
    h = heights.reshape(n, 1)
    r = radii.reshape(n, 1)
    flat = broad.reshape(n, 1)
    u = (index + rng.random((n, count))) / count
    level = np.where(flat, 0.32 + 0.65 * u, 0.211 + 0.69 * u)
    distance = np.where(
        flat,
        0.97 * np.sqrt(np.maximum(0.032, 1.0 - ((level - 0.56) / 0.46) ** 2)),
        1.126 * (1.0 - level) ** 0.76,
    )
    distance *= r * rng.uniform(0.91, 1.33, (n, count))
    base = roots[:, None, :] + Y * (h * level)[..., None]
    base += lean.reshape(n, 1, 1) * level[..., None] ** 2 * V(1, 0, 0.49)
    mid = base + radial * distance[..., None]
    width = (r * rng.uniform(0.175, 0.484, (n, count)) * np.where(flat, 1.0, 1.0 - u * 0.49))[..., None]
    thick = (h * rng.uniform(0.041, 0.125, (n, count)) * np.where(flat, 1.0, 0.51))[..., None]
    extension = width * np.where(flat[..., None], 1.0, 1.62)
    tip = mid + radial * extension - Y * thick * rng.uniform(0.06, 1.45, (n, count, 1))
    top = mid + Y * thick * 1.117 - radial * extension * 0.45
    base += Y * thick * np.where(flat[..., None], -0.64, 0.56)
    star = np.stack([base, mid + side * width, tip, mid - side * width, top], axis=2)
    normals = unit(
        np.stack(
            [
                radial * 0.3 + Y,
                radial + side * 0.8 + Y * 0.35,
                radial + Y * 0.16,
                radial - side * 0.8 + Y * 0.37,
                radial * 0.43 + Y,
            ],
            axis=2,
        )
    )
    brightness = rng.uniform(0.66, 1.17, (n, count, 1, 1)) * (0.81 + 0.296 * level[:, :, None, None])
    paint = (
        colour[:, None, None, :]
        * brightness
        * np.array([0.56, 0.86, 0.776, 0.71, 1.038])[None, None, :, None]
    )
    uv = np.stack((np.sin(phi) - 4.0, level), axis=2)[:, :, None, :]
    faces = np.array([[0, 4, 1], [1, 4, 2], [2, 4, 3], [3, 4, 0]])
    faces = faces[None] + np.arange(n * count)[:, None, None] * 5
    emit(star, faces, normals, DISTANT, paint, np.broadcast_to(uv, (*star.shape[:-1], 2)))


def canopy(roots, heights, pigment, detail):
    """Grouped polygonal crowns sit on the actual triangulated surface."""
    count = len(roots)
    if not count:
        return
    jitter = np.random.uniform
    n = 6
    angle = tau / n * np.arange(n)[None, None, :] + jitter(0, tau, (count, 1, 1))
    h = heights[:, None, None]
    r = h * jitter(0.173, 0.307, (count, 1, 1))
    y = np.array([-0.13, 0.15, 0.37, 0.45, 0.69, 1.0])[None, :, None]
    width = np.array([0.22, 0.97, 0.56, 0.815, 0.412, 0.016])[None, :, None]
    angle = angle + jitter(-0.22, 0.22, (count, len(y[0]), n))
    # Stands occur in groups. The broad crowns close the ground cover while
    # individual cedars rise above the canopy.
    stand = np.sin(roots[:, 0] * 0.136 + roots[:, 2] * 0.317) + np.cos(roots[:, 2] * 0.217)
    broad = jitter(0, 1, (count, 1, 1)) > 0.374 + 0.148 * stand[:, None, None]
    r *= np.where(broad, 1.891, 1.0)
    h *= np.where(broad, 0.828, 1.26)
    width = np.where(broad, np.array([0.19, 0.47, 0.94, 1.05, 0.82, 0.16])[None, :, None], width)
    width = width * r * jitter(0.63, 1.26, angle.shape)
    cy = y + jitter(-0.059, 0.063, angle.shape)
    lean = h * y * y * jitter(-0.087, 0.087, (count, 1, 1))
    x, z = np.sin(angle), np.cos(angle)
    xyz = coord(width * x + lean, h * cy, width * z + lean * 0.49)
    xyz += roots[:, None, None, :]
    normal = unit(coord(x, 0.17 + cy * 0.58, z))
    shade = (0.53 + 0.66 * cy) * jitter(0.76, 1.27, (count, 1, 1))
    color = rgb(pigment) * shade[:, :, :, None]
    color *= np.where(broad[:, :, :, None], np.array([1.27, 1.21, 0.96]), np.array([0.89, 1.0, 1.02]))
    uv = np.stack((x - 4.0, cy), axis=-1)
    ids = np.arange(n * 6).reshape(6, n)
    strip = np.column_stack([ids, ids[:, 0]]).ravel()
    f = strip[quads(n + 1, 6)]
    emit(xyz, f[None, ...] + np.arange(count)[:, None, None] * n * 6, normal, DISTANT, color, uv)
    foliage(roots, h, r, broad, color[:, 4, 0, :], lean[:, -1, :], detail)


def ridge(radius, relief, trees, leaf, rock, detail, saddle):
    # Draw terrain before trees. Their number must never change a ridge.
    surfaces = [shore_mesh(i, radius, relief, detail, saddle) for i in range(3)]
    for i, coords in enumerate(surfaces):
        n, m, _ = coords.shape
        normal = gridsurface(coords)
        normal[:, -1] = normal[:, 0] = unit(normal[:, 0] + normal[:, -1])
        a = np.clip(0.72 - normal[:, :, 1], 0, 1) * 0.86
        rgb0 = (1 - a[..., None]) * rgb(leaf) + a[..., None] * rgb(rock)
        shade = 1.0 + 0.101 * np.sin(coords[:, :, 0] * 0.225 + coords[:, :, 2] * 0.149)
        shade += np.random.uniform(-0.173, 0.13, (n, m))
        pigment = rgb0 * shade[..., None] * [0.83, 0.77, 0.71][i]
        pigment[:, -1] = pigment[:, 0]
        grid(coords, DISTANT, pigment, n=normal)
    for i, xyz in enumerate(surfaces):
        n, m, _ = xyz.shape
        size = round(trees * (0.69, 0.23, 0.08)[i])
        if size == 0:
            continue
        # A continuous fringe at the shoreline and clumps climbing the slopes.
        col = np.random.uniform(0, m - 1, size)
        near = np.argmax(xyz[:, col.astype(int), 1] > 0.04, axis=0)
        row = near + np.random.random(size) ** 2 * np.maximum(0.04, (n - 1) * 0.612 - near)
        row = np.clip(row, 0.01, n - 1.001)
        j = row.astype(int)
        k = col.astype(int)
        y, x = (row - j)[:, None], (col - k)[:, None]
        # The grid diagonal runs from top left to bottom right.
        roots = xyz[j, k] * (1 - np.maximum(x, y)) + xyz[j + 1, k + 1] * np.minimum(x, y)
        roots += xyz[j, k + 1] * np.maximum(x - y, 0) + xyz[j + 1, k] * np.maximum(y - x, 0)
        roots = roots[roots[:, 1] > -0.18]
        if len(roots):
            h = np.random.uniform(2.07, 4.097, len(roots)) * (1.0 + 0.178 * np.cos(roots[:, 0] * 0.38))
            canopy(roots, h, leaf, max(0, detail - i))


class Watergate(Record):
    """Fixed at mean water level. Opening is the horizontal clearance between the posts."""

    height: float = Field(4.52, ge=2.2, le=7.6)
    opening: float = Field(2.94, ge=1.48, le=6.9)
    paint: Color = "bb3824"
    cap: Color = "2d302f"
    wear: Level = 0.57
    braces: bool = True


def torii_marks(p):
    h = p.height
    return {
        "opening": Pose(pos=(0, 0.413 * h, 0)),
        "cap": Pose(pos=(0, 0.943 * h, 0.067 * h)),
        "waterline": Pose(pos=(p.opening * 0.5 + 0.074 * h, 0.113, 0.032 * h)),
        "left": Pose(pos=(-p.opening * 0.5 - 0.041 * h, 0.597 * h, 0.047 * h)),
        "right": Pose(pos=(p.opening * 0.5 + 0.041 * h, 0.597 * h, 0.047 * h)),
    }


def watergate(height, opening, paint, cap, wear, braces):
    h = height
    r = 0.042 * h
    d = 0.5 * opening + r
    end = d + 0.314 * h
    axis = 0.716 * h
    y0 = 0.881 * h
    cold = "39383b"
    for side in (-1, 1):
        p = X * side * d
        # The supports pass through the water. A run of closely spaced rings
        # establishes the tide line and keeps bounce light clear of the seam.
        ys = h * np.array(
            [
                -0.31,
                -0.18,
                -0.045,
                -0.012,
                0.003,
                0.021,
                0.037,
                0.054,
                0.09,
                0.16,
                0.29,
                0.41,
                0.53,
                0.66,
                0.72,
                0.77,
                0.82,
                0.931,
            ]
        )
        taper = r * (1.0 - 0.048 * np.clip(ys / h, 0, 1.0))
        lathe(p, np.column_stack([taper, ys]), PIGMENT, paint, 48)
        lathe(
            p,
            [
                (0.86 * r, -0.012 * h),
                (1.02 * r, -0.012 * h),
                (1.024 * r, -0.004 * h),
                (1.012 * r, -0.002 * h),
            ],
            STEELWORK,
            cold,
            48,
        )
        for y in (0.028, 0.046):
            lathe(
                p,
                [(r * 1.001, (y - 0.0012) * h), (r * 1.008, y * h), (r * 1.001, (y + 0.0012) * h)],
                PIGMENT,
                tint(paint, 0.66),
                48,
            )
        lathe(
            p,
            [(r * 0.95, y0 - r * 0.34), (r * 1.05, y0 - r * 0.29), (r * 1.05, y0)],
            PIGMENT,
            tint(paint, 0.76),
            40,
        )
        box(p + Y * y0, (r * 3.14, 0.033 * h, 0.13 * h), PIGMENT, tint(paint, 0.88), step=0.064)
        # White primer and dull fibres in narrow notches. Tangent quads
        # break up the wood texture without lifting the metal fittings.
        for _ in range(round(128 * wear)):
            u, a = rr(0.045, 0.865), rr(-pi, pi)
            rr0 = r * (1 - u * 0.048)
            point = p + Y * u * h + rad(a) * (rr0 + 0.00049)
            scar(
                point,
                tanx(a) * rr(0.001, 0.008) * h * 0.38,
                Y * rr(0.005, 0.023) * h,
                CEDAR,
                pick(["783929", "633529", "a55e45", "74503a", "473227", "a28a6b"]),
            )
        for z in (-1, 1):
            # Paired wedges secure the lower crossbar on each side.
            with tr(p + X * side * z * r * 1.45 + Y * (axis + 0.0316 * h), RZ(0.054 * side * z)):
                box(O, (r * 1.03, r * 0.52, r * 0.86), PIGMENT, tint(paint, 0.94))
            if not braces:
                continue
            u = 0.307 * h
            a = p + Z * z * u
            box(
                a + Y * 0.102 * h,
                (1.22 * r, 0.745 * h, 1.17 * r),
                PIGMENT,
                colorvar(paint, 0.056),
                step=0.162,
            )
            box(a + Y * 0.479 * h, (1.63 * r, 0.022 * h, 1.52 * r), STEELWORK, cap)
            box(a + Y * 0.4915 * h, (1.704 * r, 0.006 * h, 1.66 * r), ZINC, cold)
            for k, y in enumerate((0.145, 0.416)):
                size = (0.86 * r, (1.03 + 0.086 * k) * r, u + r * 1.33)
                box(
                    p + Z * z * (u * 0.5 + r * 0.29) + Y * h * y,
                    size,
                    PIGMENT,
                    tint(paint, 0.852 + 0.08 * k),
                    axis=2,
                    step=0.115,
                )
                for f in (-1, 1):
                    head = a + X * f * 0.619 * r + Y * y * h
                    rod(
                        head - X * f * 0.007, head + X * f * 0.01, r * 0.118, STEELWORK, cold, 12, caps=True
                    )
                    rod(head + X * f * 0.01, head + X * f * 0.017, r * 0.071, BRASS, "69523d", 6, caps=True)
            for _ in range(round(19 * wear)):
                out = rr(-0.45, 0.45) * r
                scar(
                    a + Z * z * 0.589 * r + X * out + Y * h * rr(0.05, 0.46),
                    X * rr(0.0012, 0.006),
                    Y * rr(0.004, 0.072),
                    CEDAR,
                    "6e4535",
                )
    box(Y * axis, (end * 1.72, 0.059 * h, 0.047 * h), PIGMENT, paint, axis=0, step=0.14)
    box(Y * (axis + y0) * 0.5, (0.126 * h, y0 - axis, 0.074 * h), PIGMENT, tint(paint, 0.93))
    # A shallow swept lintel with a second, wider dark cap. Sloped ends.
    for y, span, rise, thick, width, mat, c in (
        (0.919, 0.928, 0.018, 0.058, 0.103, PIGMENT, paint),
        (0.954, 0.964, 0.022, 0.025, 0.129, PIGMENT, tint(paint, 0.82)),
        (0.981, 1.0, 0.026, 0.038, 0.151, TILE_ROOF, cap),
    ):
        f = np.linspace(-1.0, 1.0, 51)
        hi = h * (y + thick * 0.5) + rise * end * f**4
        low = hi - h * thick
        poly(
            [*zip(end * f * span, hi), *zip(end * f[::-1] * (span - 0.018), low[::-1])],
            width * h * 0.5,
            width * h,
            mat,
            c,
        )
    for face in (-1, 1):
        origin = V(0, (axis + y0) * 0.5, 0.038 * h * face)
        box(origin, (h * 0.081, h * 0.122, 0.008 * h), STEELWORK, "413530")
        for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            at = origin + V(0.034 * a, 0.054 * b, face * 0.004) * h
            rod(at, at + Z * face * 0.002 * h, 0.0024 * h, BRASS, "8a6e3b", 12, caps=True)
        for rr0 in (0.021, 0.027):
            with tr(origin + Z * face * h * 0.0054, RX(pi / 2)):
                ring(O, h * rr0, h * 0.0017, BRASS, "9a7742", 36, 5)


class Pier(Record):
    """The outboard end is at z=0. Dry walking surface extends to z=length."""

    width: float = Field(2.16, ge=1.28, le=4.8)
    length: float = Field(7.84, ge=2.18, le=22.0)
    height: float = Field(0.54, ge=0.36, le=1.85)
    timber: Color = "846b50"
    rope: Color = "afa37d"
    wear: Level = 0.68
    line: bool = True


class Quayside(Pier):
    """Second construction with riven timber, fitted caps and a choice of tie."""

    hitch: bool = False
    fibre_detail: bool = Field(False, exclude_if=lambda x: not x)

    @model_validator(mode="after")
    def check_line(self):
        if self.hitch and not self.line:
            raise ValueError("pier.hitch requires line=true")
        if self.fibre_detail and not self.hitch:
            raise ValueError("pier.fibre_detail requires hitch=true")
        return self


def pier_marks(p):
    # The target sits just clear of the leading crossover, including loose yarns.
    x = -p.width * 0.5 - 0.101
    tie = (x, p.height + (0.54 if p.line else 0.25), 0.034)
    if isinstance(p, Quayside) and p.hitch:
        front = cordage.REST + 0.0281 + cordage.RAD + 0.012
        tie = (x + sin(cordage.FRONT) * front, p.height + 0.54, 0.154 - cos(cordage.FRONT) * front)
    return {
        "top": Pose(pos=(0, p.height, p.length / 2)),
        "edge": Pose(pos=(0, p.height, 0)),
        "tie": Pose(pos=tie),
        "foot": Pose(pos=(0, p.height, p.length)),
    }


def hawser(points, cord=0.0063):
    """Transport a cross-section along the line, including through the turns around a post."""
    tangent = unit(np.gradient(points, axis=0))
    u = np.empty_like(tangent)
    u[0] = unit(np.cross(tangent[0], Y if abs(tangent[0, 1]) < 0.9 else X))
    for j in range(1, len(points)):
        v = tangent[j - 1] + tangent[j]
        u[j] = unit(u[j - 1] - v * (2 * np.dot(u[j - 1], v) / max(1e-12, np.dot(v, v))))
    v = unit(np.cross(tangent, u))
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    a = tau * distance[:, None] / 0.115
    return [
        points + cord * 1.126 * (u * np.sin(a + tau * i / 3) + v * np.cos(a + tau * i / 3))
        for i in range(3)
    ]


def handline(posts, y, c, hitch=False, wear=0.68, detail=False, fibre_detail=False):
    for index, (p, q) in enumerate(zip(posts, posts[1:])):
        p = p + Y * y + Z * 0.091
        q = q + Y * y - Z * 0.091
        t = np.linspace(0, 1, 1 + ceil(np.linalg.norm(q - p) * 73))[:, None]
        # The end fitting has its own random sequence. Changing it must
        # leave all the spans and piles beyond the next eye untouched.
        sag = rr(0.128, 0.292)
        state = random.getstate() if detail and index == 0 else None
        arc = p + (q - p) * t - Y * (4 * t * (1 - t) * sag)
        # Tensioned hemp enters through a bored hole. Metal cheeks protect the wood.
        fittings = ((p, 1), (q, -1))
        for point, sign in fittings[::-1] if state is not None else fittings:
            if hitch and index == 0 and sign == 1:
                continue
            for r, d, m in ((0.036, 0.01, STEELWORK), (0.019, 0.011, BRASS)):
                rod(point - Z * 0.004 * sign, point + Z * d * sign, r, m, "58463c", 14, caps=True)
        if hitch and index == 0:
            anchor = posts[0] + Y * y
            cordage.tie(anchor, q[2] - anchor[2] - 0.004, sag, c, wear, fibre_detail)
            if state is not None:
                random.setstate(state)
            continue
        for k, path in enumerate(hawser(arc)):
            tube(path, 0.0063, REED, tint(c, 0.73 + k * 0.11), 6, up=X)
        if state is not None:
            random.setstate(state)
    if hitch:
        return
    # Turn around the free post and a loose frayed end.
    p = posts[0] + Y * y
    a = np.linspace(0, 4.5 * pi, 211)[:, None]
    coil = p - Z * 0.112 * np.cos(a) - X * 0.112 * np.sin(a) + Y * (0.023 - a * 0.00459)
    tail = coil[-1] + np.array(
        [
            [0, 0, 0],
            [0.008, -0.013, 0.071],
            [0.051, -0.052, 0.137],
            [0.115, -0.088, 0.143],
            [0.181, -0.132, 0.08],
            [0.194, -0.181, 0.037],
            [0.19, -0.244, 0.027],
            [0.188, -0.302, 0.041],
        ]
    )
    path = np.vstack([p - Z * 0.092, coil[:-1], path_curve(tail, 38)])
    ropes = hawser(path)
    for k, strand in enumerate(ropes):
        tube(strand, 0.00632, REED, tint(c, 0.68 + 0.15 * k), 8, caps=True)
        for _ in range(41):
            j = int(rr(4, len(strand) - 6))
            d = unit(strand[j] - path[j])
            start = strand[j] + 0.0058 * d
            end = strand[j + 2] + rr(0.0068, 0.012) * d + Y * rr(-0.011, 0.011)
            rod(start, end, 0.00041, REED, colorvar(c, 0.21), 4)
    for k in range(39):
        end = tail[-1] + V(rr(-0.024, 0.016), rr(-0.063, -0.017), rr(-0.004, 0.042))
        rope([ropes[k % 3][-4], ropes[k % 3][-1], end], rr(0.00057, 0.00175), REED, colorvar(c, 0.31), 4)


def pier(width, length, height, timber, rope, wear, line):
    _deck(width, length, height, timber, rope, wear, line, False, False)


def quayside(width, length, height, timber, rope, wear, line, hitch, fibre_detail=False):
    _deck(width, length, height, timber, rope, wear, line, True, hitch, fibre_detail)


def _deck(width, length, height, timber, rope, wear, line, detail, hitch, fibre_detail=False):
    w = width * 0.5
    joists = max(3, 1 + ceil((width - 0.28) / 0.84))
    supports = np.linspace(-w + 0.14, w - 0.14, joists)
    rows = round(length / 0.168)
    pitch = length / rows
    beam_height = height - 0.062 - 0.132
    for x in supports:
        board(
            V(x, beam_height + 0.066, length * 0.5),
            (0.112, 0.132, length - 0.015),
            tint(timber, rr(0.49, 0.73)),
            2,
        )
    for i in range(rows):
        z = (i + 0.5) * pitch
        left = rr(0, 0.013) * wear
        right = rr(0, 0.013) * wear
        size = pitch - 0.0043 - rr(0.0004, 0.0076) * wear
        board(
            V((left - right) / 2, height - 0.031, z),
            (width - left - right, 0.062, size),
            colorvar(timber, 0.109 + 0.16 * wear),
            0,
        )
        for x in supports:
            u = x + rr(-0.008, 0.008)
            for s in (-1, 1):
                at = V(u + rr(-0.004, 0.004), height, z + size * 0.285 * s + rr(-0.005, 0.005))
                # Grain bleeding from a countersunk head and a slightly raised iron lip.
                if rr(0, 1) < wear:
                    scar(at + Y * 0.00027, X * rr(0.011, 0.046), -Z * rr(0.008, 0.015), CEDAR, "57341f")
                rod(at - Y * 0.002, at + Y * 0.0011, 0.0059, STEELWORK, "3a302a", 9, caps=True)
        for _ in range(round(5 * wear)):
            sign = pick((-1, 1))
            length0 = rr(0.013, 0.113)
            tip = V(sign * (w - 0.027 - length0), height + 0.00018, z + rr(-0.417, 0.417) * size)
            scar(tip, X * length0, -Z * rr(0.001, 0.0035), CEDAR, tint(timber, rr(0.23, 0.67)))
    centres = np.linspace(0.154, length - 0.154, 1 + ceil((length - 0.308) / 1.82))
    for z in centres:
        board(V(0, beam_height - 0.066, z), (width + 0.024, 0.132, 0.148), tint(timber, 0.624), 0)
    for side in (-1, 1):
        posts = V((w + 0.101) * side, 0, 0) + Z * centres[:, None]
        for j, p in enumerate(posts):
            h = height + (0.72 if side < 0 and line else 0.295) + rr(-0.039, 0.044)
            if detail:
                piling(p, h, timber, wear, j == 0 and side < 0)
            else:
                plain_post(p, h, timber)
            at = p + Y * (beam_height - 0.067) + X * side * 0.098
            rod(at - X * 0.011 * side, at + X * 0.008 * side, 0.039, STEELWORK, "362f29", 16, caps=True)
            rod(at + X * 0.008 * side, at + X * 0.024 * side, 0.024, ZINC, "61594a", 6, caps=True)
            if j and height > 0.57:
                a = posts[j - 1] + X * side * 0.121
                b = p + X * side * 0.121
                beam(
                    a + Y * 0.085,
                    b + Y * (beam_height - 0.072),
                    0.074,
                    0.095,
                    CEDAR,
                    tint(timber, 0.52),
                    step=0.288,
                )
        if side < 0 and line:
            if detail:
                first = posts
            else:
                handline(posts, height + 0.54, rope)
    if detail and line:
        handline(first, height + 0.54, rope, hitch, wear, True, fibre_detail)


def plain_post(p, h, timber):
    r = 0.099
    lathe(
        p,
        [(r, -0.74), (r, -0.05), (r, 0.004), (r, 0.117), (r, 0.283), (r, h - 0.06), (r * 0.964, h)],
        CEDAR,
        tint(timber, rr(0.446, 0.728)),
        24,
    )
    lathe(p, [(0.1, -0.052), (0.101, 0.032), (0.0995, 0.089), (0.098, 0.169)], CEDAR, "302f20", 24)
    lathe(
        p,
        [
            (0.106, h - 0.083),
            (0.108, h - 0.078),
            (0.108, h - 0.065),
            (0.106, h - 0.052),
            (0.108, h - 0.011),
            (0.104, h + 0.005),
            (0.089, h + 0.012),
            (0.007, h + 0.016),
        ],
        STEELWORK,
        "463a33",
        24,
    )
    rod(p + Y * (h + 0.009), p + Y * (h + 0.02), 0.014, BRASS, "705241", 8, caps=True)


def piling(p, h, timber, wear, close):
    """Weather checks are a depression in the shaft. Its outside radius fits the line."""
    resolution = 64 if close else 32
    count = 9 if close else 4
    checks = sorted(random.sample(range(1, resolution), count))
    y = np.unique(
        np.r_[
            [-0.74, -0.14, -0.024, 0.012, 0.048, 0.083, 0.101, 0.137, 0.165],
            np.linspace(0.22, h - 0.052, 26 if close else 12),
        ]
    )
    bands = []
    cuts = []
    for i in range(resolution + 1):
        a = tau * i / resolution
        bands.append(a)
        cuts.append(0.0)
        if i in checks:
            # Three extra angular samples resolve the lips and valley of a split.
            bands[-1] -= 0.028
            bands.extend([a - 0.012, a, a + 0.012, a + 0.028])
            cuts.extend([0.21, 1.0, 0.26, 0.0])
    angle = np.array(bands)[None, :]
    along = y[:, None]
    phase = rr(0, tau)
    drift = wear * (
        0.0091 * np.sin(along * 19.0 + phase) + 0.006 * np.sin(along * 37 + np.cos(angle * 3.0))
    )
    a = angle + drift
    cut = np.asarray(cuts)[None, :] * wear
    waviness = 0.0018 + 0.0012 * np.sin(4 * a + phase) + 0.00049 * np.sin(9 * a + 3 * along)
    groove = (
        cordage.ramp(
            0.34 + 0.68 * np.sin(17.0 * a + phase + 4.91 * along) + 0.31 * np.sin(18.0 * along + 5 * a)
        )
        * cut
    )
    rad0 = cordage.PILE - wear * waviness - 0.00478 * groove
    pos = p + coord(rad0 * np.sin(a), along, rad0 * np.cos(a))
    uv = coord(0.099 * angle + phase, along, 0)[:, :, :2]
    base = np.array([0.59, 0.523, 0.48])
    body = tint(timber, rr(0.68, 0.945))
    # Salt marks the boundary of the splash zone. Blackened fibres wick up
    # along the grain and around the stem, across the join in the cylindrical UV.
    wet = 1.0 - cordage.ramp((along - 0.018 - 0.022 * np.sin(7.0 * angle + phase)) / 0.168)
    streak = cordage.ramp((np.sin(angle * 15 + phase) + np.cos(angle * 4 + along * 2.6)) * 0.53 - 0.08)
    salt = 0.29 * np.exp(-(((along - 0.114 - 0.021 * streak) / 0.014) ** 2)) * wear
    lightness = 1.0 - 0.41 * wet - 0.33 * wear * streak - 0.63 * groove
    color = body * np.maximum(0.104, lightness)[:, :, None] + salt[:, :, None] * base
    normals = gridsurface(pos)
    seam = unit(normals[:, 0] + normals[:, -1])
    normals[:, 0] = normals[:, -1] = seam
    grid(pos, CEDAR, color, uv, normals)
    # A folded iron cap with a lower return, top seam and a recessed pin.
    cap = np.array(
        [
            (0.092, -0.078),
            (0.103, -0.0815),
            (0.1068, -0.080),
            (0.1071, -0.076),
            (0.1052, -0.073),
            (0.105, -0.023),
            (0.1065, -0.016),
            (0.107, -0.011),
            (0.106, -0.004),
            (0.101, 0.004),
            (0.096, 0.006),
            (0.016, 0.011),
            (0.009, 0.009),
        ]
    )
    t = np.linspace(0, tau, resolution + 1)[None, :]
    d = 0.5 + 0.5 * np.sin(t * 7.0 + phase) * np.sin(t * 3.0)
    crush = wear * (0.0011 * d + 0.0021 * cordage.ramp((d - 0.77) / 0.2))
    r = cap[:, 0:1] - crush * np.clip((cap[:, 0:1] - 0.02) * 14, 0, 1)
    z = cap[:, 1:2] + 0.0012 * np.sin(t * 5 + phase) * wear
    shell = p + coord(np.sin(t) * r, h + z, np.cos(t) * r)
    uv = coord(t * 0.105, cap[:, 1:2], 0)[:, :, :2]
    metal = tint("604e3f", rr(0.79, 1.02))
    rust = cordage.ramp((d - 0.64) * 4) * wear
    dark = 1 - 0.33 * rust - 0.21 * np.exp(-(((z + 0.072) / 0.013) ** 2))
    shell_color = metal * dark[:, :, None] + rust[:, :, None] * V(0.088, 0.012, 0.002)
    normals = gridsurface(shell)
    edge = unit(normals[:, 0] + normals[:, -1])
    normals[:, 0] = normals[:, -1] = edge
    grid(shell, STEELWORK, shell_color, uv, normals)
    rod(p + Y * (h + 0.006), p + Y * (h + 0.018), 0.014, BRASS, "705241", 8, caps=True)
    for j in range(5 if close else 3):
        q = rad((j + 0.47) * tau / (5 if close else 3))
        loc = p + Y * (h - 0.049 + rr(-0.003, 0.003))
        rod(loc + 0.1007 * q, loc + 0.1068 * q, 0.0084, STEELWORK, "5d3c22", 10, caps=True)
        rod(loc + 0.1067 * q, loc + 0.1095 * q, 0.0054, ZINC, "757062", 7, caps=True)
