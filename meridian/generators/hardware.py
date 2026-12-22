"""Mechanical construction kit in metres. Z is the default axis of a barrel."""

from ..geo import *

# These slots agree with surface.frag. Colors are sRGB until the shader.
(
    PAINT,
    STEEL,
    FOIL,
    CELLS,
    GLASS,
    LIGHT,
    INK,
    ALLOY,
    TILE,
    GRILLE,
    FIBRE,
    FLASH,
    PV_BACK,
    CABIN,
    HOT,
    COAT,
) = range(16)
SHELL = "d5d4cb"
CHALK = "efede4"
COLD = "a6b0bc"
SILVER = "bbc2c8"
DURAL = "818a95"
LEAD = "44505b"
GRAPHITE = "2b343e"
RUBBER = "12191f"
CARBON = "212833"
COBALT = "1b294e"
BRONZE = "a16030"
GOLD = "e9ad53"
SAFFRON = "ffae30"
VERMILION = "b4321e"
OXYGEN = "4e818e"
NAVY = "243646"
GLINT = "cbdff4"
WARM = "ffcb87"
GREY = ["929ba1", "707b83", "465762", "65707a", "abafb1", "65686f"]
SKIN = ["d9dbd9", "bcbbb3", "d4cfc2", "cfceca", "e6e3db", "bfc4cd", "d8d6ce", "aeb5bd"]


def radial(n, phase=0):
    return [RZ(a * tau / n + phase) for a in range(n)]


def zlathe(profile, m=ALLOY, c=DURAL, n=64, hard=True, span=(0, tau)):
    with tr(O, RX(pi / 2)):
        lathe(O, profile, m, c, n, angle=span, hard=hard)


def drum(r, z0, z1, m=ALLOY, c=DURAL, n=64, caps=True):
    rod(Z * z0, Z * z1, r, m, c, n, caps=caps, up=Y)


def collar(r, z, width, depth, m=STEEL, c=SILVER, n=64):
    a, b = z - depth * 0.5, z + depth * 0.5
    zlathe([(r - width, a), (r, a), (r, b), (r - width, b), (r - width, a)], m, c, n)


def torus(r, z, thick, m=STEEL, c=SILVER, n=56, s=6, span=(0, tau)):
    with tr(Z * z, RX(pi / 2)):
        ring(O, r, thick, m, c, n, s, span)


def bevel_rect(w, h, cut):
    a, b = w / 2, h / 2
    d = min(a * 0.97, b * 0.97, cut)
    return np.array(
        [
            [-a + d, -b],
            [a - d, -b],
            [a, -b + d],
            [a, b - d],
            [a - d, b],
            [-a + d, b],
            [-a, b - d],
            [-a, -b + d],
        ]
    )


def casing(p, size, m=PAINT, c=SHELL, chamfer=0.12, lip=0.012):
    """Octagonal, bevelled service cover. The front is at p.z + depth/2."""
    w, h, d = size
    k = min(lip, d * 0.44, w * 0.19, h * 0.19)
    pts = bevel_rect(w, h, chamfer)
    inner = bevel_rect(w - 2 * k, h - 2 * k, max(k * 0.15, chamfer - k * 0.58))
    with tr(p):
        poly(inner, d * 0.5, 0, m, c)
        if not k:
            return
        emit(np.c_[pts, np.full(8, -d * 0.5)], [[0, j + 1, j] for j in range(1, 7)], -Z, m, c, pts)
        for i, j, z0, z1 in [(pts, pts, -d * 0.5, d * 0.5 - k), (pts, inner, d * 0.5 - k, d * 0.5)]:
            p0 = np.c_[i, np.full(8, z0)]
            p1 = np.c_[j, np.full(8, z1)]
            vs = np.stack([p0, np.roll(p0, -1, axis=0), p1, np.roll(p1, -1, axis=0)], axis=1)
            u, v = vs[:, 1] - p0, vs[:, 2] - p0
            ns = np.broadcast_to(unit(np.cross(u, v))[:, None, :], vs.shape)
            uv = (
                griduv(2, 2).reshape(1, 4, 2)
                * np.stack([np.linalg.norm(u, axis=1), np.linalg.norm(v, axis=1)], axis=-1)[:, None, :]
            )
            emit(vs, quads(2, 2)[None, :, :] + 4 * np.arange(8)[:, None, None], ns, m, c, uv)


def stamp(p, letters, height, c=GRAPHITE, aspect=0.67, angle=0):
    """Extruded machinery is independent of lettering. Glyphs share an atlas."""
    pitch = height * aspect
    with tr(p, RZ(angle)):
        for j, ch in enumerate(letters.upper()):
            if ch == " ":
                continue
            k = ord(ch)
            if not 33 <= k <= 126:
                raise ValueError("use printable ASCII for decals")
            sheet(
                X * ((j - (len(letters) - 1) * 0.5) * pitch),
                pitch * 1.1,
                height * 1.18,
                INK,
                c,
                uv=((k % 16) / 16, (7 - k // 16) / 8, 1 / 16, 1 / 8),
            )


def lamp(p, scale=0.12, c=GLINT, blink=False):
    box(p, [scale * 1.8, scale * 1.42, scale * 0.54], ALLOY, GRAPHITE)
    box(
        np.asarray(p) + Z * scale * 0.41,
        [scale * 1.22, scale * 0.88, scale * 0.32],
        FLASH if blink else LIGHT,
        c,
    )


def fixes(w, h, z, r=0.018, m=STEEL, c=SILVER):
    for x in (-w / 2, w / 2):
        for y in (-h / 2, h / 2):
            with tr([x, y, z]):
                drum(r, -r * 0.25, r * 0.4, m, c, 6)


def cable(p, q, r=0.035, c=GRAPHITE):
    rod(p, q, r, FIBRE, c, 6)


def access(p, w, h, c=SHELL, detail=2):
    """Latch, recessed grip, inspection placard and raised face fasteners."""
    with tr(p):
        casing(O, [w, h, 0.092], ALLOY, GRAPHITE, min(w, h) * 0.15, 0.011)
        casing(Z * 0.05, [w * 0.944, h * 0.948, 0.074], PAINT, c, min(w, h) * 0.124, 0.016)
        if detail < 1:
            return
        box([w * 0.26, h * 0.29, 0.089], [w * 0.21, h * 0.14, 0.009], PAINT, CARBON)
        for y in (0.32, 0.28):
            box([w * 0.25, h * y, 0.094], [w * 0.138, h * 0.012, 0.006], PAINT, COLD)
        for x in (-0.38, 0.38):
            with tr([w * x, -h * 0.13, 0.09]):
                box(O, [w * 0.082, h * 0.20, 0.022], ALLOY, LEAD)
                box(Z * 0.018, [w * 0.027, h * 0.14, 0.024], ALLOY, SILVER)
        if detail >= 2:
            fixes(w * 0.78, h * 0.78, 0.088, min(w, h) * 0.018)
            box([0, -h * 0.356, 0.088], [w * 0.29, h * 0.028, 0.005], PAINT, SAFFRON)


def vent(p, w, h):
    with tr(p):
        casing(O, [w, h, 0.082], ALLOY, DURAL, 0.025)
        box(Z * 0.045, [w * 0.908, h * 0.93, 0.01], GRILLE, RUBBER)
        for i in np.linspace(-0.4, 0.4, 6):
            with tr([0, h * i, 0.06], RX(-0.36)):
                box(O, [w * 0.91, 0.022, 0.036], STEEL, LEAD)


def lattice(length, width, height, bays, gauge=0.082, cap=SILVER, cross=DURAL, base=0):
    """Open Warren girder along +Y, centered on the axis at its foot."""
    x, z = width * 0.5, height * 0.5
    lo, hi = base, base + length
    for a in (-1, 1):
        for b in (-1, 1):
            box([a * x, (hi + lo) / 2, b * z], [gauge * 1.5, length, gauge * 1.5], ALLOY, cap)
    for i in range(bays + 1):
        t = lo + i * length / bays
        u = t + length / bays
        for s in (-1, 1):
            box([s * x, t, 0], [gauge, gauge * 1.2, height], ALLOY, cross)
            box([0, t, s * z], [width, gauge * 1.2, gauge], ALLOY, cross)
            if i == bays:
                continue
            k = 1 if i % 2 else -1
            beam([-k * x, t, s * z], [k * x, u, s * z], gauge, gauge, ALLOY, cross)
            beam([s * x, t, -k * z], [s * x, u, k * z], gauge, gauge, ALLOY, cross)


def cells(p, w, h, nx=2, ny=4, edge=DURAL, color=COBALT):
    """Individual laminates and a central structural hinge, not a single texture."""
    sx, sy = w / nx, h / ny
    with tr(p):
        for i in range(nx):
            x = sx * (i + 0.5) - w * 0.5
            for j in range(ny):
                y = sy * (j + 0.5) - h * 0.5
                dx, dy = sx - 0.048, sy - 0.06
                box([x, y, 0], [dx, dy, 0.066], ALLOY, edge)
                sheet(
                    [x, y, 0.036], dx - 0.056, dy - 0.064, CELLS, colorvar(color, 0.081), uv=(0, 0, dx, dy)
                )
                panel(
                    [x, y, -0.036], -X * (dx - 0.06), Y * (dy - 0.066), PV_BACK, BRONZE, uv=(0, 0, dx, dy)
                )
                for sign in (-1, 1):
                    box([x + sign * dx * 0.41, y + sy * 0.49, -0.007], [0.123, 0.133, 0.122], STEEL, SILVER)
        box([0, 0, -0.106], [0.129, h, 0.15], STEEL, LEAD)
        for s in (-1, 1):
            box([s * w * 0.498, 0, 0.0], [0.045, h, 0.105], ALLOY, SILVER)
            beam([0, -h * 0.5, -0.35], [s * w * 0.495, -h * 0.28, -0.058], 0.066, 0.064, STEEL, DURAL)


def high_gain(r=1.0):
    """A stitched parabolic dish pointing in +Z."""
    with tr(O, scale=r):
        zlathe(
            [(0.045, 0.0), (0.25, 0.02), (0.5, 0.071), (0.75, 0.16), (1, 0.293)], PAINT, SHELL, 40, False
        )
        torus(1, 0.293, 0.015)
        drum(0.086, -0.27, 0.086, STEEL, LEAD, 12)
        for a in radial(4):
            with tr(O, a):
                rod([0, 0.93, 0.256], [0, 0.055, 0.78], 0.013, STEEL, DURAL, 5)
        drum(0.094, 0.706, 0.843, FOIL, GOLD, 12)
        drum(0.048, 0.83, 0.942, ALLOY, SILVER, 10)


LABEL, PADDED, ACCESS, TITANIUM, SIGNAL, PORTHOLE = range(16, 22)
OXIDE, WALNUT, BRUSH, CHROME, METER, FELT = range(22, 28)
# 28 is reserved for video plates, 29/30 for the grove. glTF begins at 32.
NEON = 31


def label(p, index, width, angle=0, c=WHITE):
    u, v = (index % 4) / 4, (3 - index // 4) / 4
    with tr(p, RZ(angle)):
        sheet(O, width, width * 0.375, LABEL, c, uv=(u + 0.0006, v + 0.0014, 0.2488, 0.2472))


def bolt(p, r=0.027, c=SILVER, quality=1):
    """Washer, chamfered head and a recessed black six-sided socket."""
    with tr(p):
        if quality > 0:
            drum(r * 1.34, -r * 0.122, r * 0.171, ALLOY, LEAD, 10)
            drum(r * 0.998, r * 0.145, r * 0.705, STEEL, c, 6)
            drum(r * 0.48, r * 0.691, r * 0.72, ALLOY, RUBBER, 6)
        else:
            drum(r, -r * 0.14, r * 0.49, ALLOY, c, 6)


def bank(w, h, z, r=0.018, quality=1):
    for x in (-w * 0.5, w * 0.5):
        for y in (-h * 0.5, h * 0.5):
            bolt([x, y, z], r, quality=quality)


def witness(p, r, face=CHALK):
    """Concentric optical docking target with four quadrants."""
    opposite = GRAPHITE if face == CHALK else CHALK
    with tr(p):
        drum(r, -0.004, 0.003, PAINT, face, 22)
        drum(r * 0.373, 0.003, 0.006, PAINT, opposite, 18)
        for k in (-1, 1):
            box([k * r * 0.731, 0, 0.005], [r * 0.529, r * 0.052, 0.004], PAINT, opposite)
            box([0, k * r * 0.732, 0.005], [r * 0.055, r * 0.513, 0.004], PAINT, opposite)


def trunk(path, r=0.021, count=3, clip=True):
    """Conformal service loom with a ferrule on each end."""
    points = path_curve(path, (len(path) - 1) * 5 + 1)
    direction = unit(np.gradient(points, axis=0))
    up = np.eye(3)[np.argmin(np.max(np.abs(direction), axis=0))]
    ortho = unit(np.cross(direction, up))
    for j in range(count):
        pos = points + ortho * (j - (count - 1) * 0.5) * 2.19 * r
        tube(pos, r, FIBRE, ["161a22", "494f53", "833a24", "bbbcb2"][j % 4], 8, up=up)
        for a, b in [(0, 1), (-1, -2)]:
            k = unit(pos[b] - pos[a])
            u = pos[a]
            rod(u, u + k * r * 3.4, r * 1.29, TITANIUM, DURAL, 8, caps=True)
            rod(u + k * r * 2.7, u + k * r * 3.4, r * 1.31, ALLOY, SILVER, 8)
    if clip:
        for i in range(3, len(points) - 1, 5):
            beam(
                points[i] - direction[i] * r * 0.661,
                points[i] + direction[i] * r * 0.661,
                r * 0.98 + count * r * 2.197,
                r * 2.485,
                ALLOY,
                pick([DURAL, SILVER, LEAD]),
                up=up,
            )
