"""LAST STOP, Lark Bend. Deterministic workshop, vehicle and exterior geometry, cast in metres.
Built for an unassisted storyboard trial. Y is up, the truck points along +Z.
"""

from .finishes import (
    ASPHALT,
    BRASS,
    CARPAINT,
    CAST,
    CERAMIC,
    CONCRETE,
    DIAL,
    ENAMEL,
    FASCIA,
    GUM,
    LEATHER,
    LIVERY,
    MASONRY,
    PHENOLIC,
    PLINTH,
    PUDDLE,
    STEELWORK,
    TEXTILE,
    ZINC,
)
from .hardware import *

STEELY = "969990"
RIM = "B7C0BD"
BRIGHT = "E0E2DC"
IRON = "494D4A"
DARK = "1E2322"
BLACK = "0D1215"
OX = "873923"
REAM = "E6DDC1"
TEAL = "166062"
RED = "B53824"
YEL = "ECBB5A"
GASKET = "201E1E"


def cornerloop(w, h, r, n=5):
    r = min(w * 0.4999, h * 0.4999, r)
    return np.concatenate(
        [
            arc2d(s * (w * 0.5 - r), t * (h * 0.5 - r), r, r, j * pi * 0.5, (j + 1) * pi * 0.5, n)
            for j, (s, t) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
        ]
    )


def rounded(p, sz, r, m, c, lip=0.006, n=5):
    w, h, d = sz
    b = min(lip, d * 0.48, r * 0.70, w * 0.25, h * 0.25)
    with tr(p):
        ring2 = cornerloop(w - 2 * b, h - 2 * b, r - b, n)
        for s in (-1, 1):
            with tr(O, RY((1 - s) * pi / 2)):
                poly(ring2, d / 2, 0, m, c)
        if b:
            profile = [
                (b, -d / 2),
                (0.26 * b, -d / 2 + 0.24 * b),
                (0, -d / 2 + b),
                (0, d / 2 - b),
                (0.26 * b, d / 2 - 0.24 * b),
                (b, d / 2),
            ]
        else:
            profile = [(0, -d / 2), (0, d / 2)]

        def row(delta, z):
            a = cornerloop(w - 2 * delta, h - 2 * delta, r - delta, n)
            return np.c_[np.vstack([a, a[0]]), np.full(len(a) + 1, z)]

        g = np.array([row(*pair) for pair in profile])
        theta = np.concatenate([np.linspace(k * pi / 2, (k + 1) * pi / 2, n) for k in range(4)] + [[tau]])
        phi = np.array([-pi / 2, -pi / 4, 0, 0, pi / 4, pi / 2] if b else [0, 0])[:, None]
        normals = coord(np.cos(theta) * np.cos(phi), np.sin(theta) * np.cos(phi), np.sin(phi))
        grid(g, m, c, n=normals)


def rimline(p, w, h, r, th, m, c, n=5, sides=6):
    pts = cornerloop(w, h, r, n)
    pts = np.vstack((pts, pts[0]))
    tube(p + np.c_[pts, pts[:, 0] * 0], th, m, c, sides, up=Z)


def pin(p, r=0.006, m=CHROME, c=RIM, slot=True):
    with tr(p):
        drum(r, 0, r * 0.62, m, c, 10)
        if slot:
            with tr(Z * r * 0.63, RZ(rr(0, pi))):
                box(O, [r * 1.54, r * 0.22, r * 0.06], GUM, DARK)


def bolt4(p, w, h, r=0.005):
    for a in (-1, 1):
        for b in (-1, 1):
            pin(np.asarray(p) + V(a * w * 0.5, b * h * 0.5, 0), r)


def enamel_sign(p, w, h, s, lines, base=TEAL, ink=REAM):
    with tr(p):
        rounded(O, [w, h, 0.023], min(0.04, h * 0.12), ENAMEL, base, 0.004)
        rimline(Z * 0.012, w - 0.026, h - 0.026, min(0.03, h * 0.096), 0.003, PAINT, ink)
        for j, word in enumerate(lines):
            stamp([0, ((len(lines) - 1) / 2 - j) * s * 1.19, 0.0145], word, s, ink, 0.64)
        bolt4(Z * 0.012, w - 0.048, h - 0.041, 0.005)


def irregular(p, rx, rz, m, c, n=38, amp=0.13):
    a = np.linspace(0, tau, n, endpoint=False)
    rs = (
        1
        + np.random.uniform(-amp, amp, n)
        + amp * np.cos(5 * a + rr(0, tau))
        + 0.09 * np.sin(3 * a + rr(0, tau))
    )
    with tr(p, RX(-pi / 2)):
        poly(np.c_[np.cos(a) * rx * rs, np.sin(a) * rz * rs], 0, 0, m, c)


def cabled(p, q, depth, r=0.005, c=DARK):
    a, b = np.array(p), np.array(q)
    rope([p, 0.5 * (a + b) - Y * depth, q], r, GUM, c, 5, density=6)


def tyre(full=True):
    """Radial dark sidewall, four rain grooves, individual chamfered tread blocks."""
    dark = "232728"
    profile = [
        (0.202, -0.081),
        (0.219, -0.1),
        (0.264, -0.106),
        (0.295, -0.11),
        (0.317, -0.103),
        (0.337, -0.096),
        (0.349, -0.091),
        (0.358, -0.078),
        (0.363, -0.056),
        (0.365, 0),
    ]
    profile += [(r, -d) for r, d in profile[-2::-1]]
    profile += [(0.202, -0.081)]
    zlathe(profile, GUM, dark, 68 if full else 46, False)
    for j in [-1, 1] if not full else [1]:
        with tr(O, RY((1 - j) * pi / 2)):
            for r, z, w in (
                (0.224, 0.102, 0.003),
                (0.235, 0.104, 0.0015),
                (0.261, 0.106, 0.002),
                (0.313, 0.104, 0.002),
                (0.331, 0.097, 0.0017),
            ):
                torus(r, z, w, GUM, "292D2D", 66 if full else 44, 4)
            if full:
                # Fine raised moulding and a warm off-white factory stripe.
                zlathe([(0.24, 0.106), (0.258, 0.1073)], GUM, "C1B99F", 88)
                for off, txt in ((pi * 0.5, "6.70 - 15"), (pi * 1.5, "ALL WEATHER")):
                    for k, ch in enumerate(txt):
                        a = off + ((len(txt) - 1) * 0.5 - k) * 0.079
                        stamp(
                            [0.288 * cos(a), 0.288 * sin(a), 0.111], ch, 0.026, "B2AB93", 0.76, a - pi / 2
                        )
                for i in range(84):
                    if i % 21 in (8, 9, 10, 11, 12, 13):
                        continue
                    with tr(O, RZ(i * tau / 84)):
                        box([0.323, 0, 0.1015], [0.014, 0.0025, 0.0017], GUM, "343739")
    steps = 54 if full else 43
    for i in range(steps):
        with tr(O, RZ(tau * i / steps)):
            for j in range(4 if full else 3):
                zz = (j - 1.5) * 0.043 if full else (j - 1) * 0.052
                angle = (-1 if zz < 0 else 1) * (0.31 if i % 2 else 0.26)
                with tr([0.361 - 0.004 * abs(zz) / 0.065, 0, zz], RX(angle)):
                    box(
                        O,
                        [0.018, tau * 0.366 / steps * 0.86, 0.039 if full else 0.047],
                        GUM,
                        colorvar("232626", 0.072),
                    )
            for s in (-1, 1):
                with tr([0.349, 0, s * 0.081], RY(s * 0.53) @ RX(0.28 * s)):
                    box(O, [0.023, 0.031, 0.023], GUM, dark)


def wheel(rim, caps):
    tyre()
    drum(0.204, -0.079, 0.047, CAST, IRON, 40)
    zlathe(
        [
            (0.024, 0.068),
            (0.075, 0.067),
            (0.104, 0.091),
            (0.137, 0.101),
            (0.151, 0.081),
            (0.169, 0.071),
            (0.188, 0.074),
            (0.195, 0.096),
            (0.205, 0.1),
            (0.211, 0.108),
            (0.222, 0.102),
            (0.221, 0.082),
        ],
        CARPAINT,
        rim,
        64,
        False,
    )
    for r, z, w, m, c in (
        (0.211, 0.107, 0.005, CHROME, BRIGHT),
        (0.174, 0.078, 0.003, ZINC, STEELY),
        (0.132, 0.102, 0.004, CHROME, RIM),
        (0.115, 0.109, 0.0026, STEEL, STEELY),
    ):
        torus(r, z, w, m, c, 60, 6)
    for i in range(10):
        with tr(O, RZ(i * tau / 10)):
            with tr([0.156, 0, 0.086], RY(0.51)):
                oval(0, 0, 0.011, 0.029, 0.001, 0.0024, CHROME, RIM, 20, 5)
                poly(arc2d(0, 0, 0.010, 0.028, 0, tau, 18), 0.0008, 0, GUM, "111612")
    for i in range(6):
        with tr(O, RZ(i * tau / 6)):
            with tr([0.098, 0, 0.095]):
                drum(0.017, 0, 0.013, STEELWORK, IRON, 12)
                drum(0.013, 0.012, 0.031, CHROME, STEELY, 6)
                drum(0.008, 0.031, 0.034, CAST, IRON, 8)
    if caps:
        zlathe(
            [
                (0.103, 0.082),
                (0.098, 0.102),
                (0.092, 0.115),
                (0.085, 0.124),
                (0.075, 0.133),
                (0.062, 0.139),
                (0.041, 0.144),
                (0.028, 0.145),
                (0.001, 0.146),
            ],
            CHROME,
            "DADFD9",
            56,
            False,
        )
        torus(0.079, 0.131, 0.0022, CHROME, RIM, 42, 5)
        drum(0.037, 0.142, 0.146, CARPAINT, "263F40", 32)
        torus(0.035, 0.146, 0.002, CHROME, SILVER, 32, 5)
        for i in range(3):
            box([0, 0.009 * (i - 1), 0.147], [0.046 - abs(i - 1) * 0.014, 0.003, 0.001], BRUSH, BRIGHT)
    with tr([0.18, 0, 0.079], RY(0.24)):
        drum(0.005, 0, 0.025, GUM, DARK, 8)
        drum(0.0055, 0.025, 0.032, BRASS, STEELY, 6)


def axle(rim, caps):
    rod([-0.806, 0, 0], [0.806, 0, 0], 0.052, STEELWORK, "343633", 14, caps=True)
    ball(O, [0.21, 0.13, 0.134], CAST, "333734", 14)
    mesh = template(wheel, rim, caps)
    for s in (-1, 1):
        with tr([s * 0.809, 0, 0], RY(s * pi / 2)):
            world.reuse(mesh)


def tyres(count, upright):
    mesh = template(tyre, False)
    if upright:
        with tr([0, 0.37, 0], RZ(rr(0, tau))):
            world.reuse(mesh)
    else:
        for i in range(count):
            with tr(
                [rr(-0.035, 0.035), 0.111 + i * 0.222, rr(-0.029, 0.029)], RY(rr(0, tau)) @ RX(-pi / 2)
            ):
                world.reuse(mesh)


def wing(a, b, ax, s, paint):
    # Punch a true wheel opening through each stamped side and roll its lip back into the arch.
    zz = np.unique(
        np.r_[
            np.linspace(a, b, 22),
            ax + 0.473 * np.sin(np.linspace(-pi / 2, pi / 2, 37)),
            ax + np.array([-0.522, -0.509, -0.492, -0.481, 0.481, 0.492, 0.509, 0.522]),
        ]
    )
    zz = zz[(zz >= a) & (zz <= b)]
    t = np.abs(zz - ax)
    base = 0.339 + np.sqrt(np.maximum(0, 0.473**2 - t * t)) + 0.025 * np.exp(-np.power(t / 0.56, 6))
    base = np.where(
        t > 0.473,
        np.interp(t, [0.473, 0.482, 0.49, 0.513, 0.533], [0.354, 0.35, 0.328, 0.315, 0.311]),
        base,
    )
    base = np.where(t >= 0.532, 0.311, base)
    zr = np.maximum(0, abs(zz + 0.03) - 2.34)
    corners = 0.119 - np.sqrt(np.maximum(0.001, 0.119**2 - (np.minimum(0.115, zr * 0.58)) ** 2))

    def row(y, x):
        return coord(s * (x - corners), y, zz)

    shell = [
        row(base + 0.007, 0.895),
        row(base, 0.928),
        row(base + 0.011, 0.937),
        row(base + 0.035, 0.947),
        row(0.76 * base + 0.24 * 0.938, 0.955),
        row(0.51 * base + 0.49 * 0.938, 0.962),
        row(0.19 * base + 0.81 * 0.914, 0.964),
        row(0.907, 0.957),
        row(0.928, 0.947),
        row(0.942, 0.938),
        row(0.949, 0.919),
        row(0.962, 0.91),
        row(0.995, 0.926),
        row(1.038, 0.947),
        row(1.083, 0.95),
        row(1.102, 0.942),
        row(1.116, 0.919),
        row(1.12, 0.876),
    ]
    grid(np.array(shell), CARPAINT, paint, flip=s == 1)
    arch = t <= 0.513
    tube(row(base + 0.013, 0.943)[arch], 0.0068, CARPAINT, tint(paint, 0.89), 8, up=X)
    grid(np.stack([row(base + 0.006, 0.925)[arch], row(base + 0.006, 0.678)[arch]]), GUM, "1C2120")
    # Dark arch liners keep any hidden cabin structure off the well silhouette.
    with tr([s * 0.677, 0, ax], RY(s * pi / 2)):
        poly([(-0.527, 0.351), (0.527, 0.351), (0.527, 0.914), (-0.527, 0.914)], 0, 0.023, GUM, "181B19")
    polyline = row(0.957, 0.937)
    tube(polyline, 0.0082, CHROME, RIM, 7, up=Y)
    tube(row(0.941, 0.938), 0.0025, GUM, DARK, 5)
    for q in (a, b):
        if abs(q) < 1:
            box([s * 0.944, 0.637, q], [0.022, 0.564, 0.004], GUM, DARK)
    # Interior darkness behind the opening, high enough for the tyre to rotate.
    with tr([s * 0.656, 0, ax], RY(s * pi / 2)):
        poly([[-0.59, 0.334], [0.59, 0.334], [0.59, 0.988], [-0.59, 0.988]], 0, 0.045, CAST, "222524")
    tube(
        [
            [s * 0.687, 0.352, ax - 0.487],
            [s * 0.686, 0.74, ax - 0.43],
            [s * 0.686, 0.893, ax - 0.24],
            [s * 0.686, 0.897, ax + 0.24],
            [s * 0.686, 0.74, ax + 0.43],
            [s * 0.687, 0.34, ax + 0.487],
        ],
        0.021,
        CAST,
        IRON,
        7,
    )


def bonnet(paint):
    zz = np.r_[np.linspace(0.57, 2.25, 14), 2.31, 2.36, 2.394, 2.423, 2.448, 2.465, 2.476]
    x = np.r_[-0.934, -0.925, -0.9, -0.866, np.linspace(-0.82, 0.82, 35), 0.866, 0.9, 0.925, 0.934]
    Xs, Zs = np.meshgrid(x, zz)
    sides = np.maximum(0, abs(Xs) - 0.803)
    front = np.maximum(0, Zs - 2.27)
    Yh = (
        1.179
        - 0.036 * (Xs / 0.91) ** 2
        - 0.025 * (Zs - 0.6) / 1.9
        - 0.034 * (sides / 0.129) ** 2
        - 0.09 * (front / 0.213) ** 2
    )
    Yh += 0.017 * np.exp(-(((abs(Xs) - 0.54) / 0.053) ** 2))
    Yh += 0.0105 * np.exp(-((Xs / 0.035) ** 2))
    Zs = Zs - 0.072 * (abs(Xs) / 0.935) ** 8 * (front / 0.206)
    grid(coord(Xs, Yh, Zs), CARPAINT, paint, flip=True)
    rim = [(x, y, z) for x, y, z in zip(Xs[-1], Yh[-1], Zs[-1])]
    grid(np.array([coord(Xs[-1], 0.982, Zs[-1] - 0.012), rim]), CARPAINT, paint)
    tube(rim, 0.0055, CHROME, RIM, 7, up=Y)
    for i in [0, -1]:
        grid(
            np.array([coord(Xs[:, i], 1.082, Zs[:, i]), coord(Xs[:, i], Yh[:, i], Zs[:, i])]),
            CARPAINT,
            paint,
        )
    for i in range(37):
        box(
            [-0.702 + i * 0.039, 1.173 - 0.021 * (abs(-0.702 + i * 0.039) / 0.7) ** 2, 0.688],
            [0.012, 0.003, 0.088],
            GUM,
            DARK,
        )


def nose(paint, trim):
    rounded([0, 0.72, 2.396], [1.84, 0.546, 0.118], 0.131, CARPAINT, paint, 0.019)
    rounded([0, 0.748, 2.456], [1.724, 0.391, 0.055], 0.105, CHROME, BRIGHT, 0.013)
    rounded([0, 0.748, 2.474], [1.662, 0.327, 0.055], 0.091, CARPAINT, trim, 0.012)
    rounded([0, 0.748, 2.499], [1.12, 0.286, 0.018], 0.034, GUM, DARK, 0.006)
    for j in range(5):
        y = 0.639 + j * 0.053
        box([0, y, 2.519], [1.093, 0.018, 0.021], BRUSH, RIM)
        box([0, y + 0.006, 2.532], [1.092, 0.004, 0.004], CHROME, BRIGHT)
    for j in range(21):
        box([-0.525 + j * 0.0525, 0.758, 2.508], [0.009, 0.275, 0.009], STEELWORK, IRON)
    for s in (-1, 1):
        with tr([s * 0.694, 0.768, 2.494]):
            drum(0.135, 0, 0.016, GUM, DARK, 44)
            collar(0.135, 0.021, 0.022, 0.03, CHROME, BRIGHT, 44)
            drum(0.111, 0.016, 0.034, LIGHT, "FFEAB1", 44)
            ball([0, 0, 0.035], [0.102, 0.102, 0.012], HOT, "FFE9B3", 24)
            for x in np.linspace(-0.094, 0.094, 12):
                h = sqrt(0.0106 - x * x)
                rod([x, -h, 0.046], [x, h, 0.046], 0.0016, LIGHT, "FADDAC", 4)
            torus(0.109, 0.041, 0.004, BRUSH, RIM, 44)
        rounded([s * 0.746, 1.009, 2.449], [0.22, 0.066, 0.029], 0.025, STEELWORK, DARK, 0.006)
        rounded([s * 0.746, 1.009, 2.469], [0.154, 0.039, 0.018], 0.016, LIGHT, "FF9A2B", 0.004)
        box([s * 0.61, 0.384, 2.434], [0.095, 0.071, 0.241], CAST, IRON)
    for j in range(3):
        box(
            [0, 0.755 + 0.023 * (j - 1), 2.546], [0.145 - 0.034 * abs(j - 1), 0.013, 0.018], BRASS, "DDB970"
        )
    rounded([0, 0.398, 2.465], [1.894, 0.172, 0.177], 0.065, CHROME, "D6DAD7", 0.039)
    for x in (-0.68, -0.321, 0.321, 0.68):
        pin([x, 0.392, 2.552], 0.0145, ZINC, STEELY, False)
    rounded([0, 0.394, 2.556], [0.333, 0.157, 0.012], 0.013, FASCIA, "243B3C", 0.002)
    stamp([0, 0.389, 2.563], "J9-318", 0.072, REAM, 0.63)
    bolt4([0, 0.393, 2.565], 0.267, 0.117, 0.006)


def cabin(paint, trim):
    # The window apertures remain open. Real camera panes are mounted on the truck in the venue.
    with tr([0, 1.746, -0.086], RX(-pi / 2)):
        rounded(O, [1.894, 1.403, 0.093], 0.222, CARPAINT, trim, 0.038, 9)
        rimline(-Z * 0.031, 1.891, 1.401, 0.218, 0.009, CHROME, RIM, 8)
    phi = np.linspace(-pi / 2, pi / 2, 17)
    grid(
        np.array(
            [
                coord(
                    np.sin(phi) * (0.82 + 0.037 * cos(y * 2)),
                    1.784 + 0.061 * np.cos(phi) * cos(y),
                    -0.085 + 0.64 * sin(y),
                )
                for y in np.linspace(-pi / 2, pi / 2, 16)
            ]
        ),
        CARPAINT,
        trim,
        flip=True,
    )
    rounded([0, 1.678, 0.556], [1.68, 0.083, 0.101], 0.036, CARPAINT, trim, 0.02)
    rounded([0, 1.186, 0.694], [1.79, 0.084, 0.085], 0.031, CARPAINT, paint, 0.011)
    rounded([0, 0.728, -0.736], [1.807, 0.92, 0.106], 0.086, CARPAINT, paint, 0.024)
    rounded([0, 1.179, -0.725], [1.788, 0.126, 0.112], 0.023, CARPAINT, trim, 0.015)
    rounded([0, 1.655, -0.707], [1.748, 0.147, 0.122], 0.041, CARPAINT, trim, 0.019)
    rimline([0, 1.41, -0.779], 1.358, 0.367, 0.063, 0.021, GUM, DARK, 8)
    for s in (-1, 1):
        with tr([s * 0.87, 0, 0], RY(s * pi / 2)):
            poly(
                [
                    (s * 0.55, 1.13),
                    (s * 0.756, 1.126),
                    (s * 0.748, 1.69),
                    (s * 0.648, 1.744),
                    (s * 0.496, 1.721),
                ],
                0.041,
                0.125,
                CARPAINT,
                trim,
            )
            poly(
                [(-s * 0.768, 1.128), (s * 0.74, 1.128), (s * 0.74, 1.218), (-s * 0.747, 1.218)],
                0.041,
                0.125,
                CARPAINT,
                paint,
            )
            poly(
                [(-s * 0.516, 1.645), (s * 0.72, 1.642), (s * 0.698, 1.738), (-s * 0.499, 1.724)],
                0.037,
                0.123,
                CARPAINT,
                trim,
            )
            poly(
                [(-s * 0.77, 1.148), (-s * 0.663, 1.19), (-s * 0.412, 1.66), (-s * 0.534, 1.688)],
                0.036,
                0.117,
                CARPAINT,
                trim,
            )
            glass = [
                (-s * 0.636, 1.21, 0.04),
                (s * 0.45, 1.21, 0.04),
                (s * 0.514, 1.23, 0.04),
                (s * 0.531, 1.28, 0.04),
                (s * 0.531, 1.56, 0.04),
                (s * 0.50, 1.615, 0.04),
                (s * 0.454, 1.636, 0.04),
                (-s * 0.396, 1.636, 0.04),
                (-s * 0.447, 1.594, 0.04),
                (-s * 0.623, 1.26, 0.04),
                (-s * 0.636, 1.21, 0.04),
            ]
            tube(glass, 0.017, GUM, "181B1D", 8, up=Z)
            tube(np.array(glass) + 0.011 * Z, 0.0052, CHROME, RIM, 6, up=Z)
            rod([-s * 0.356, 1.214, 0.05], [-s * 0.356, 1.638, 0.05], 0.012, CHROME, RIM, 7)
            tube([[-s * 0.747, 1.187, 0.046], [s * 0.724, 1.187, 0.046]], 0.01, CHROME, RIM, 7)
        with tr([s * 0.954, 0, 0], RY(s * pi / 2)):
            for y in (-0.643, 0.754):
                # Lay the seam exactly on the pressed surface, including its recessed waist.
                profile = [
                    (0.323, 0.937),
                    (0.346, 0.947),
                    (0.46148, 0.955),
                    (0.61823, 0.962),
                    (0.79943, 0.964),
                    (0.907, 0.957),
                    (0.928, 0.947),
                    (0.942, 0.938),
                    (0.949, 0.919),
                    (0.962, 0.91),
                    (0.995, 0.926),
                    (1.038, 0.947),
                    (1.083, 0.95),
                    (1.102, 0.942),
                    (1.116, 0.919),
                ]
                tube([[s * y, h, x - 0.9538] for h, x in profile], 0.0032, GUM, DARK, 6, up=X)
            tube([[-s * 0.643, 0.324, -0.016], [s * 0.755, 0.324, -0.016]], 0.0033, GUM, DARK, 6)
            for x in (s * 0.417, s * 0.594):
                pin([x, 1.051, -0.002], 0.022, CHROME, RIM, False)
            tube(
                [
                    [s * 0.414, 1.05, 0.001],
                    [s * 0.422, 1.05, 0.028],
                    [s * 0.533, 1.05, 0.033],
                    [s * 0.593, 1.05, 0.017],
                ],
                0.012,
                CHROME,
                BRIGHT,
                9,
                caps=True,
            )
            pin([s * 0.541, 0.998, -0.009], 0.013, ZINC, RIM)
            rounded([-s * 1.03, 1.04, -0.005], [0.225, 0.052, 0.016], 0.018, CHROME, RIM, 0.005)
            stamp([-s * 1.03, 1.04, 0.005], "10", 0.046, TEAL, 0.65)
        rounded([s * 0.791, 1.423, -0.725], [0.216, 0.535, 0.113], 0.042, CARPAINT, trim, 0.023)
        beam([s * 0.85, 1.177, 0.718], [s * 0.798, 1.684, 0.497], 0.082, 0.083, CARPAINT, trim)
        rope(
            [[s * 0.9, 1.167, 0.597], [s * 0.967, 1.246, 0.61], [s * 1.083, 1.335, 0.611]],
            0.013,
            CHROME,
            BRIGHT,
            8,
        )
        with tr([s * 1.087, 1.352, 0.611], RY(-s * 0.31)):
            drum(0.079, -0.018, 0.021, CHROME, RIM, 24)
            drum(0.071, -0.021, -0.018, GLASS, "9DAEB1", 24)
            ball([0, 0, 0.017], [0.075, 0.075, 0.025], CHROME, STEELY, 16)
    with tr([0, 1.418, 0.609], RX(-0.403)):
        rimline([0, 0, 0.007], 1.612, 0.479, 0.072, 0.024, GUM, DARK, 8)
        rimline([0, 0, 0.023], 1.615, 0.484, 0.079, 0.0065, CHROME, RIM, 8)
        for x in (-0.29, 0.43):
            tube(
                [[x, -0.223, 0.042], [x - 0.073, -0.139, 0.048], [x - 0.248, -0.132, 0.049]],
                0.0067,
                CHROME,
                RIM,
                6,
            )
            tube([[x - 0.466, -0.097, 0.045], [x - 0.073, -0.155, 0.044]], 0.0095, GUM, DARK, 7)
        for i in range(99):
            x, y = rr(-0.759, 0.759), rr(-0.19, 0.204)
            r = rr(0.0009, 0.0038)
            ball([x, y, 0.004], [r, r * rr(1.0, 2.1), r * 0.64], GLASS, "75848E", 5, 3)
    # Interior with bench, dashboard brow, rear-view mirror and steering column.
    rounded([0, 1.077, 0.525], [1.72, 0.217, 0.418], 0.068, LEATHER, "272C2B", 0.032)
    rounded([0, 0.983, -0.476], [1.587, 0.645, 0.182], 0.118, LEATHER, "4F3930", 0.041)
    rounded([0, 0.712, -0.186], [1.605, 0.243, 0.594], 0.074, LEATHER, "513932", 0.039)
    for x in np.linspace(-0.746, 0.746, 18):
        tube([[x, 0.801, -0.375], [x, 1.25, -0.375]], 0.006, LEATHER, "765448", 5)
    rod([0.445, 0.865, 0.49], [0.445, 1.26, 0.116], 0.032, STEELWORK, DARK)
    with tr([0.445, 1.256, 0.112], RX(0.65)):
        torus(0.193, 0, 0.015, PHENOLIC, "523E32", 39, 7)
        for j in range(3):
            with tr(O, RZ(j * tau / 3 - 0.5)):
                box([0, 0.092, 0], [0.021, 0.18, 0.012], CHROME, STEELY)
        drum(0.041, -0.027, 0.023, STEEL, DARK, 17)
    rod([0, 1.681, 0.527], [0, 1.548, 0.443], 0.009, CHROME, RIM)
    rounded([0, 1.545, 0.446], [0.229, 0.077, 0.034], 0.025, STEELWORK, DARK, 0.008)


def pickup(paint, trim):
    for s in (-1, 1):
        wing(-2.542, -0.826, -1.47, s, paint)
        wing(-0.805, 2.402, 1.55, s, paint)
        box([s * 0.503, 0.329, 0], [0.114, 0.137, 4.71], CAST, DARK)
        rounded([s * 0.874, 0.308, 0.018], [0.125, 0.059, 1.638], 0.023, CARPAINT, tint(paint, 0.77), 0.011)
        tube(
            [
                [s * 0.93, 0.306, -0.786],
                [s * 0.935, 0.296, -0.706],
                [s * 0.935, 0.296, 0.704],
                [s * 0.93, 0.306, 0.799],
            ],
            0.0067,
            CHROME,
            "989B93",
            7,
            up=X,
        )
        box([s * 0.874, 0.814, -1.668], [0.093, 0.575, 1.696], CARPAINT, tint(paint, 0.66))
        rounded([s * 0.908, 1.11, -1.677], [0.082, 0.05, 1.718], 0.021, CARPAINT, paint, 0.009)
        for z in (-2.404, -1.779, -0.965):
            box([s * 0.904, 1.136, z], [0.048, 0.002, 0.071], GUM, DARK)
        for z in (-1.47, 1.55):
            rope(
                [[s * 0.525, 0.306, z - 0.568], [s * 0.525, 0.245, z], [s * 0.525, 0.306, z + 0.568]],
                0.022,
                CAST,
                IRON,
                6,
            )
        for z in (-2.116, 1.031):
            box([s * 0.805, 0.26, z], [0.207, 0.342, 0.016], GUM, "272728")
    box([0, 0.385, 0.89], [1.279, 0.23, 2.804], CAST, DARK)
    box([0, 0.904, 0.049], [1.792, 0.402, 1.66], CARPAINT, paint)
    box([0, 0.634, -1.677], [1.72, 0.101, 1.695], CAST, IRON)
    for i in range(13):
        box([-0.768 + 0.128 * i, 0.675, -1.675], [0.125, 0.03, 1.682], WALNUT, colorvar("60432D"))
    for s in (-1, 1):
        rounded([s * 0.742, 0.763, -1.47], [0.259, 0.231, 1.146], 0.078, CARPAINT, tint(paint, 0.65), 0.05)
    rounded([0, 0.821, -0.839], [1.79, 0.552, 0.033], 0.014, CARPAINT, paint, 0.006)
    with tr([0, 0, -2.523], RY(pi)):
        rounded([0, 0.773, 0.015], [1.82, 0.64, 0.098], 0.067, CARPAINT, paint, 0.018)
        rounded([0, 0.818, 0.067], [1.521, 0.339, 0.036], 0.079, CARPAINT, tint(paint, 0.9), 0.012)
        rimline([0, 0.817, 0.089], 1.391, 0.248, 0.041, 0.0055, CHROME, STEELY)
        for s in (-1, 1):
            rounded([s * 0.821, 0.758, 0.082], [0.092, 0.236, 0.043], 0.041, CHROME, STEELY, 0.014)
            rounded([s * 0.821, 0.758, 0.106], [0.07, 0.211, 0.028], 0.032, LIGHT, "E52C11", 0.01)
            pin([s * 0.756, 1.024, 0.066], 0.021, CHROME, RIM)
        rounded([0, 0.371, 0.097], [1.865, 0.155, 0.187], 0.047, CHROME, RIM, 0.021)
        rounded([0, 0.375, 0.193], [0.336, 0.151, 0.01], 0.011, FASCIA, TEAL, 0.002)
        stamp([0, 0.375, 0.199], "J9-318", 0.065, REAM, 0.63)
        rod([-0.546, 0.257, -0.973], [-0.546, 0.228, 0.119], 0.038, STEELWORK, IRON, 12)
        pin([0, 0.792, 0.092], 0.014, ZINC, STEELY)
    bonnet(paint)
    nose(paint, trim)
    cabin(paint, trim)
    # Dome-headed beads and short rain trails on the horizontal chrome crease.
    for s in (-1, 1):
        for j in range(262):
            z = rr(-2.342, 2.284)
            y = rr(0.958, 0.962)
            r = rr(0.0005, 0.0029)
            ball([0.944 * s, y, z], [r * 0.477, r * rr(0.87, 2.49), r], GLASS, "739398", 5, 3)
    # Stone chips concentrate behind each arch and around the rocker seam.
    for s in (-1, 1):
        for i in range(166):
            z = pick([rr(-0.898, 0.962), rr(-2.34, -2.01)])
            y = rr(0.356, 0.60)
            x = 0.945 + 0.019 * (1 - exp(-(y - 0.35) * 15))
            with tr([s * x, y, z], RY(s * pi / 2) @ RZ(rr(-0.3, 0.24))):
                w = rr(0.002, 0.009)
                sheet(O, w * rr(0.8, 2.1), w * 0.51, STEELWORK, pick([IRON, "6C5037", "7F6D4B"]))


def roller(x, y, digit, cream=False, offset=0):
    """Grooved Bakelite odometer drum with curved type wrapped over a real cylinder."""
    with tr([x, y, 0.216]):
        rod([-0.018, 0, 0], [0.018, 0, 0], 0.0525, PHENOLIC, REAM if cream else "1F2523", 44, caps=True)
        for k in (-1, 0, 1):
            t = np.linspace(-0.445, 0.445, 10) + offset + 1.013 * k
            u = np.array([-0.016, 0.016])
            code = 48 + (int(digit) + k) % 10
            st = griduv(2, len(t))
            uv = st * [1 / 16, 1 / 8] + [(code % 16) / 16, (7 - code // 16) / 8]
            grid(
                coord(u, 0.0531 * np.sin(t[:, None]), 0.0531 * np.cos(t[:, None])),
                INK,
                RED if cream else "F1E9CC",
                uv,
            )
        for s in (-1, 1):
            rod([s * 0.0179, 0, 0], [s * 0.0184, 0, 0], 0.05265, STEELWORK, IRON, 30)


def mechanical_meter(trim, grade):
    # Avoid a luminous wall behind the drums: the carrier sits 48 mm behind the glyph fronts.
    rounded([0, 1.176, 0.224], [0.511, 0.467, 0.026], 0.043, FASCIA, trim, 0.007)
    rounded([0, 1.176, 0.239], [0.486, 0.446, 0.016], 0.039, DIAL, "F0E7CA", 0.004)
    rimline([0, 1.176, 0.252], 0.482, 0.442, 0.038, 0.0078, BRASS, "997249")
    rimline([0, 1.176, 0.264], 0.501, 0.461, 0.043, 0.018, CHROME, "C8CAC0", 8, 8)
    rimline([0, 1.176, 0.275], 0.469, 0.425, 0.034, 0.008, GUM, GASKET)
    # Odometer apertures, sheet folds, red and black printing.
    for j in range(22):
        x = -0.179 + j * 0.017
        box([x, 1.361, 0.248], [0.006, 0.002, 0.001], BRASS, "9E8154")
    # These are mechanical rolls. Both prices must agree with the volume sold.
    price = 378 if grade == "REGULAR" else 412
    hundredths = 1894
    sale = (price * hundredths + 500) // 1000
    for j, (digits, title) in enumerate(((f"{sale:04d}", "THIS SALE"), (str(hundredths), "GALLONS"))):
        y = 1.279 - j * 0.127
        with tr([-0.042, y, 0]):
            rounded([0, 0, 0.248], [0.208, 0.091, 0.012], 0.012, STEELWORK, "413C33", 0.002)
            rounded([0, 0, 0.256], [0.194, 0.076, 0.01], 0.009, PHENOLIC, DARK, 0.001)
            for k, ch in enumerate(digits):
                roller(
                    (k - 1.5) * 0.041 + (0.006 if k > 1 else -0.006),
                    0,
                    ch,
                    k > 1,
                    0.121 if k == 3 else -0.02 * k,
                )
            with tr([0, -0.017, 0.269]):
                drum(0.0036, 0, 0.0013, ENAMEL, REAM, 10)
            for s in (-1, 1):
                box([0, s * 0.035, 0.269], [0.201, 0.009, 0.012], CHROME, STEELY)
                box([s * 0.096, 0, 0.269], [0.008, 0.076, 0.012], CHROME, STEELY)
                pin([s * 0.109, 0, 0.247], 0.0042, BRASS, "B99C6A")
            stamp([0, 0.059, 0.255], title, 0.022, DARK, 0.65)
            stamp([-0.142, 0, 0.248], "$" if j == 0 else "US", 0.028, RED, 0.615)
        for s in (-1, 1):
            box([-0.042 + s * 0.099, y + 0.059, 0.2478], [0.054, 0.0018, 0.0006], FASCIA, RED)
    # Mechanical sight glass with tick marks and a real red indicator needle.
    with tr([0.145, 1.283, 0.246]):
        drum(0.053, 0, 0.012, BRASS, "AD9267", 42)
        drum(0.045, 0.012, 0.014, DIAL, REAM, 38)
        torus(0.045, 0.016, 0.0024, CHROME, RIM, 34)
        for i in range(19):
            with tr(O, RZ(-2.2 + i * 0.24444)):
                box([0, 0.034, 0.015], [0.0014, 0.01 if i % 3 == 0 else 0.006, 0.0008], GUM, DARK)
        with tr(O, RZ(0.932)):
            poly([(-0.0023, -0.013), (0.0023, -0.013), (0.0006, 0.036)], 0.016, 0.0006, ENAMEL, RED)
        pin([0, 0, 0.017], 0.004, BRASS, "B28551")
    stamp([0.145, 1.202, 0.248], "FLOW", 0.016, DARK)
    stamp([0.145, 1.156, 0.248], "NO. 2" if grade == "REGULAR" else "NO. 1", 0.017, RED)
    for y in (1.084, 1.081):
        box([0, y, 0.248], [0.419, 0.0013, 0.0006], STEELWORK, "403C34")
    stamp([-0.106, 1.046, 0.248], "PRICE PER", 0.019, DARK)
    stamp([-0.106, 1.018, 0.248], "GALLON", 0.019, DARK)
    rounded([0.082, 1.033, 0.252], [0.179, 0.055, 0.013], 0.005, STEELWORK, "796E56", 0.002)
    rounded([0.082, 1.033, 0.26], [0.166, 0.045, 0.009], 0.004, PHENOLIC, DARK, 0.001)
    stamp([0.082, 1.033, 0.266], f"{price / 10:.1f}", 0.032, REAM, 0.74)
    stamp([0.196, 1.033, 0.248], "C", 0.028, RED)
    stamp([0, 0.984, 0.251], "STATE INSPECTED  /  LARK BEND", 0.0121, "5D4830", 0.64)
    bolt4([0, 1.176, 0.267], 0.449, 0.401, 0.0052)
    # Inspection paper is pasted onto the outside of the protective glass.
    # Offset a lower torn corner of last year's paper below the new seal.
    with tr([-0.188, 1.024, 0.28265], RZ(0.065 if grade == "REGULAR" else -0.04)):
        poly(
            [
                (-0.021, -0.024),
                (-0.019, -0.034),
                (-0.009, -0.031),
                (0.001, -0.034),
                (0.003, -0.03),
                (0.017, -0.032),
                (0.018, -0.015),
            ],
            0.0001,
            0.00012,
            DIAL,
            "A0895F",
        )
        box(O, [0.046, 0.058, 0.00042], DIAL, "D9C08B")
        seal = "1D695F" if grade == "REGULAR" else "954223"
        for side in (-1, 1):
            box([side * 0.0206, 0, 0.00027], [0.0014, 0.053, 0.00008], FELT, seal)
            box([0, side * 0.0255, 0.00027], [0.042, 0.0014, 0.00008], FELT, seal)
        box([0, 0.017, 0.00028], [0.041, 0.014, 0.0001], FELT, seal)
        stamp([0, 0.017, 0.00042], "TESTED", 0.0085, REAM, 0.69)
        stamp([0, -0.0005, 0.0004], "62", 0.02, seal, 0.78)
        stamp([0, -0.0167, 0.0004], "A-4713" if grade == "REGULAR" else "A-4712", 0.0074, DARK)


def bird_badge(y, z, r, paint):
    with tr([0, y, z]):
        drum(r, 0, 0.006, CHROME, RIM, 58)
        drum(r * 0.954, 0.006, 0.008, FASCIA, REAM, 55)
        torus(r * 0.871, 0.008, r * 0.018, ENAMEL, paint, 54)
        bird = [
            (-0.78, 0.41),
            (-0.34, 0.25),
            (-0.02, 0.105),
            (0.22, 0.485),
            (0.64, 0.613),
            (0.268, 0.336),
            (0.105, -0.004),
            (0.622, 0.049),
            (0.25, -0.107),
            (0.042, -0.277),
            (-0.149, -0.211),
            (-0.435, 0.095),
        ]
        poly(np.array(bird) * r, 0.01, 0.0015, LIVERY, paint)
        stamp([0, -0.5 * r, 0.009], "LARK", 0.23 * r, TEAL)


def gun(paint):
    """Pump side in three planes. The trigger guard surrounds an actual void."""
    with tr([0.335, 0, 0]):
        # Hanger cradle and lock.
        rounded([0.015, 1.183, 0.031], [0.043, 0.327, 0.16], 0.016, STEELWORK, "51493A", 0.006)
        for y in (1.084, 1.248):
            beam([0, y, 0.06], [0.139, y, 0.06], 0.043, 0.017, CAST, IRON)
            box([0.138, y + 0.025, 0.058], [0.021, 0.052, 0.045], BRASS, "93683A")
        # Nozzle curves into the upper holster.
        rope(
            [[0.025, 1.286, 0.019], [0.076, 1.323, 0.047], [0.126, 1.302, 0.069], [0.154, 1.226, 0.075]],
            0.018,
            CHROME,
            "C5C6BA",
            12,
            density=6,
        )
        rod([0.006, 1.276, 0.004], [0.044, 1.304, 0.027], 0.036, CAST, "574B3A", 17, caps=True)
        with tr([0.162, 1.201, 0.074], RZ(0.26)):
            tube(
                [
                    [0, 0.062, 0],
                    [0, 0.049, 0],
                    [0, 0.022, 0],
                    [0, 0.018, 0],
                    [0, -0.029, 0],
                    [0, -0.056, 0],
                ],
                [0.021, 0.027, 0.028, 0.041, 0.046, 0.039],
                CAST,
                "817E68",
                22,
                caps=True,
            )
            for y in (0.022, 0.036, 0.047):
                rod([0, y, 0], [0, y + 0.004, 0], 0.03, BRASS, "C6AC77", 16)
            pin([0, -0.019, 0.044], 0.013, BRASS, "C8AA6A")
            with tr([0.015, -0.053, 0], RZ(0.13)):
                rounded([0, -0.088, 0], [0.054, 0.187, 0.055], 0.026, PHENOLIC, "252A25", 0.01)
                for k in range(13):
                    rounded(
                        [0, -0.028 - k * 0.011, 0], [0.056, 0.004, 0.058], 0.0018, GUM, "41433B", 0.001, 3
                    )
                tube(
                    [
                        [0, -0.168, 0],
                        [-0.044, -0.172, 0],
                        [-0.102, -0.151, 0],
                        [-0.102, -0.05, 0],
                        [-0.076, -0.023, 0],
                        [-0.021, 0.02, 0],
                    ],
                    0.0095,
                    BRUSH,
                    "BBB49F",
                    8,
                    up=Z,
                )
                tube(
                    [[-0.022, 0, 0], [-0.038, -0.049, 0], [-0.056, -0.109, 0], [-0.081, -0.121, 0]],
                    0.0068,
                    STEEL,
                    "D4D0B9",
                    7,
                )
                for y, r, m in (
                    (-0.173, 0.032, BRASS),
                    (-0.188, 0.033, CHROME),
                    (-0.201, 0.03, BRASS),
                    (-0.222, 0.026, STEELWORK),
                ):
                    rod([0, y, 0], [0, y - 0.024, 0], r, m, "B3A078", 12, caps=True)
                for j in range(6):
                    rod([0, -0.226 - j * 0.007, 0], [0, -0.231 - j * 0.007, 0], 0.027, ZINC, STEELY, 12)
    # Nested hanging loops and hose bend. Radius 22 mm.
    # Resolve the hose coupling from the same two angles as the pistol, 7 mm into its collar.
    swivel = V(0.497, 1.201, 0.074) + RZ(0.26) @ V(0.015, -0.053, 0) + RZ(0.39) @ V(0, -0.254, 0)
    hose = [
        swivel,
        swivel + RZ(0.39) @ V(0, -0.036, 0),
        [0.658, 0.806, 0.071],
        [0.658, 0.663, 0.062],
        [0.626, 0.501, 0.048],
        [0.589, 0.274, 0.021],
        [0.51, 0.147, -0.035],
        [0.417, 0.149, -0.111],
        [0.374, 0.284, -0.159],
        [0.387, 0.67, -0.17],
        [0.447, 1.156, -0.15],
        [0.525, 1.434, -0.097],
        [0.477, 1.536, -0.04],
        [0.386, 1.532, -0.014],
        [0.313, 1.496, -0.006],
    ]
    rope(hose, 0.0225, GUM, "272927", 14, density=5, caps=True)
    with tr(swivel, RZ(0.39)):
        for y in (0.006, -0.008, -0.021):
            rod([0, y, 0], [0, y - 0.007, 0], 0.0255, BRASS, "8F784F", 14, caps=True)
    for i in range(9):
        x = 0.319 + 0.008 * i
        rod(
            [x, 1.495 + (x - 0.319) * 0.49, -0.006],
            [x + 0.005, 1.497 + (x - 0.319) * 0.49, -0.006],
            0.033,
            BRASS,
            "957747",
            14,
            caps=True,
        )
    # Reset crank opposite the nozzle.
    with tr([-0.32, 1.221, 0.023], RY(-pi / 2)):
        drum(0.061, 0, 0.041, ZINC, STEELY, 24)
        drum(0.029, 0.04, 0.062, CHROME, RIM, 18)
        beam([0, 0, 0.059], [0, -0.161, 0.059], 0.019, 0.022, ZINC, RIM)
        with tr([0, -0.161, 0]):
            drum(0.021, 0.055, 0.145, PHENOLIC, "3A2416", 15)
            drum(0.014, 0.144, 0.146, BRASS, STEELY, 12)


def pump(paint, trim, grade):
    with tr(O, RX(-pi / 2)):
        rounded([0, 0, 0.035], [0.755, 0.584, 0.07], 0.085, CAST, "3E4037", 0.011)
        rounded([0, 0, 0.079], [0.702, 0.535, 0.053], 0.081, ZINC, STEELY, 0.009)
        rounded([0, 0, 0.527], [0.635, 0.468, 0.868], 0.086, LIVERY, paint, 0.041, 8)
        rounded([0, 0, 1.262], [0.647, 0.473, 0.79], 0.085, LIVERY, paint, 0.047, 8)
        rounded([0, 0, 1.62], [0.659, 0.491, 0.135], 0.085, LIVERY, paint, 0.04, 8)
        rounded([0, 0, 1.688], [0.596, 0.435, 0.081], 0.127, LIVERY, paint, 0.035, 8)
        for y in (0.145, 0.863, 0.887, 0.914, 1.594):
            rounded([0, 0, y], [0.661, 0.49, 0.013], 0.089, CHROME, RIM, 0.005)
    for a in (0, pi):
        with tr(O, RY(a)):
            rounded([0, 0.491, 0.233], [0.487, 0.631, 0.018], 0.041, LIVERY, paint, 0.006)
            rimline([0, 0.491, 0.244], 0.484, 0.62, 0.042, 0.003, STEELWORK, tint(paint, 0.46))
            bird_badge(0.551, 0.244, 0.157, paint)
            rounded([0, 0.248, 0.246], [0.21, 0.053, 0.01], 0.006, BRASS, "987447", 0.003)
            stamp([0, 0.248, 0.253], "LB 385  /  59", 0.015, "222220", 0.654)
            bolt4([0, 0.493, 0.244], 0.424, 0.561, 0.007)
            rounded([0, 1.479, 0.244], [0.519, 0.137, 0.037], 0.039, CHROME, RIM, 0.011)
            rounded([0, 1.479, 0.264], [0.482, 0.104, 0.015], 0.031, METER, "EEDABB", 0.004)
            stamp([0, 1.48, 0.274], grade, 0.071, "432F21", 0.68)
            mechanical_meter(trim, grade)
            # Clear, worn glass with perimeter sealant and a few fine condensation beads.
            for i in range(117):
                x, y = rr(-0.219, 0.219), rr(0.985, 1.371)
                if abs(x) < 0.203 and 0.998 < y < 1.346 and i % 8:
                    continue
                r = rr(0.0004, 0.00152)
                ball([x, y, 0.2822], [r, r * 1.52, r * 0.52], GLASS, "68757A", 5, 3)
            for y in (0.864, 0.893, 0.916):
                box([0, y, 0.247], [0.514, 0.007, 0.008], CHROME, BRIGHT)
            for k in range(66):
                x = rr(-0.234, 0.234)
                y = pick([rr(0.325, 0.756), rr(1.551, 1.591), rr(0.924, 1.386)])
                if 0.925 < y < 1.389 and abs(x) < 0.205:
                    continue
                z = 0.2445 if y < 0.8 else 0.2369 if y > 1.55 else 0.263
                w = rr(0.0008, 0.003)
                sheet([x, y, z], w * rr(1, 2.4), w, STEELWORK, pick([IRON, "6E5032", "A1815F"]))
    gun(paint)
    for s in (-1, 1):
        with tr([s * 0.32, 0.56, 0], RY(s * pi / 2)):
            for i in range(6):
                rounded([0, i * 0.029, 0], [0.197, 0.016, 0.014], 0.007, GUM, "3B2E24", 0.003, 3)
                box([0, i * 0.029 + 0.006, 0.009], [0.199, 0.008, 0.015], ENAMEL, paint)
            rimline([0, 0.478, 0.003], 0.245, 0.861, 0.031, 0.003, STEELWORK, tint(paint, 0.56))


def bent_path(points, r, m, c, rad=0.049):
    """Cold-bent glass tubes with short-radius elbows, open at both ceramic sockets."""
    p = np.asarray(points)
    g = [p[0]]
    for a, b, d in zip(p, p[1:], p[2:]):
        d1, d2 = a - b, d - b
        i = b + unit(d1) * min(np.linalg.norm(d1) * 0.39, rad)
        j = b + unit(d2) * min(np.linalg.norm(d2) * 0.39, rad)
        g.extend((1 - t) ** 2 * i + 2 * t * (1 - t) * b + t * t * j for t in (0, 0.25, 0.5, 0.75, 1))
    g.append(p[-1])
    tube(np.asarray(g), r, m, c, 7, up=Z, caps=True)


def routes(height):
    # A complete, independently drawn two-line wordmark, bent in a single plane.
    letters = {
        "L": [[(0.05, 1), (0.05, 0), (0.93, 0)]],
        "A": [[(0, 0), (0.4, 1), (0.59, 1), (1, 0)], [(0.21, 0.36), (0.81, 0.36)]],
        "R": [
            [(0.06, 0), (0.06, 1), (0.71, 1), (0.91, 0.884), (0.908, 0.68), (0.73, 0.54), (0.09, 0.54)],
            [(0.49, 0.53), (0.966, 0)],
        ],
        "K": [[(0.052, 0), (0.052, 1)], [(0.96, 1), (0.052, 0.396)], [(0.42, 0.64), (0.964, 0)]],
        "B": [
            [(0.04, 0), (0.04, 1), (0.665, 1), (0.875, 0.88), (0.87, 0.64), (0.642, 0.52), (0.109, 0.52)],
            [(0.637, 0.52), (0.941, 0.425), (0.933, 0.135), (0.718, 0), (0.087, 0)],
        ],
        "E": [[(0.936, 1), (0.06, 1), (0.06, 0), (0.939, 0)], [(0.09, 0.523), (0.819, 0.523)]],
        "N": [[(0.04, 0), (0.04, 1), (0.924, 0.015), (0.924, 1)]],
        "D": [[(0.038, 0), (0.038, 1), (0.578, 1), (0.923, 0.82), (0.923, 0.188), (0.619, 0), (0.099, 0)]],
    }
    for y, word in ((0.096, "LARK"), (-0.531, "BEND")):
        for i, k in enumerate(word):
            for path in letters[k]:
                points = [
                    [0.278 + (i - 1.5) * 0.546 + (x - 0.5) * 0.392 + t * 0.039, y + t * 0.489, height]
                    for x, t in path
                ]
                yield points, 1.0, 0.048, True
    # Large wayfinding arrow under the letters.
    arrow = [
        (1.422, -0.72),
        (-1.266, -0.72),
        (-1.266, -0.61),
        (-1.782, -0.85),
        (-1.266, -1.099),
        (-1.266, -0.978),
        (1.418, -0.978),
        (1.54, -0.862),
        (1.427, -0.72),
    ]
    yield [[x, y, height] for x, y in arrow], 0.81, 0.034, False
    # The four-pointed lark. A separate tube avoids a continuous join crossing the type.
    for d in (-1, 1):
        star = [(-1.118, 0.75), (-1.199, 0.176), (-1.427, 0.038), (-1.199, -0.068), (-1.118, -0.49)]
        yield [[-1.118 + d * (x + 1.118), y, height] for x, y in star], 0.75, 0.026, False
    for k in range(3):
        y = 0.892 - k * 0.106
        yield [[1.18 - 0.116 * k, y, height], [1.458, y, height]], 0.725, 0.025, False


def lettering(height, m, color, th):
    for points, ratio, turn, sockets in routes(height):
        bent_path(points, th * ratio, m, color, turn)
        if sockets and m != LIGHT:
            for q in (points[0], points[-1]):
                pin(np.asarray(q) - Z * 0.026, 0.029, PHENOLIC, IRON, False)


def neon(color):
    lettering(0.028, LIGHT, color, 0.0235)


def marquee(paint, trim):
    # Twin posts anchored to a raised concrete curb, conduit elbow and transformer.
    with tr(O, RX(-pi / 2)):
        rounded([0, 0, 0.057], [1.836, 0.71, 0.114], 0.245, CONCRETE, "87806C", 0.018)
    for d in (-1, 1):
        x = 0.534 * d
        rod([x, 0.07, 0], [x, 1.76, 0], 0.085, ENAMEL, trim, 22)
        rod([x, 0.099, 0], [x, 0.373, 0], 0.107, CAST, paint, 23)
        for y in (0.142, 0.354, 1.139, 1.319):
            rod([x, y, 0], [x, y + 0.026, 0], 0.117, ZINC, STEELY, 20)
        box([x, 0.12, 0], [0.331, 0.031, 0.331], STEELWORK, IRON)
        for j in (-1, 1):
            for k in (-1, 1):
                q = V(x + j * 0.129, 0.134, k * 0.129)
                rod(q, q + 0.031 * Y, 0.021, BRASS, IRON, 6, caps=True)
    rope(
        [
            [0.287, 0.03, -0.076],
            [0.283, 0.85, -0.051],
            [0.313, 1.11, -0.086],
            [0.437, 1.26, -0.097],
            [0.481, 1.624, 0],
        ],
        0.018,
        STEELWORK,
        IRON,
        8,
    )
    with tr([0, 2.435, 0]):
        rounded([0, 0.021, 0], [3.254, 1.524, 0.287], 0.212, ENAMEL, paint, 0.023, 8)
        rounded([-1.052, 0.133, 0], [0.83, 1.782, 0.288], 0.28, ENAMEL, paint, 0.017, 8)
        rounded([1.156, 0.762, 0], [0.876, 0.48, 0.286], 0.108, ENAMEL, paint, 0.024, 7)
        arrow = [
            (1.491, -0.651),
            (-1.21, -0.651),
            (-1.21, -0.517),
            (-1.95, -0.85),
            (-1.207, -1.197),
            (-1.207, -1.041),
            (1.47, -1.041),
            (1.627, -0.866),
        ]
        poly(arrow, 0.146, 0.292, FASCIA, "733828")
        for a in (0, pi):
            with tr([0, 0, 0], RY(a)):
                rimline([0, 0.03, 0.146], 3.16, 1.417, 0.17, 0.013, BRASS, "B59A65", 7)
                rimline([0, 0.03, 0.146], 3.105, 1.362, 0.15, 0.008, ENAMEL, trim, 7)
                for x in np.linspace(-1.46, 1.46, 10):
                    for y in (-0.622, 0.711):
                        pin([x, y, 0.146], 0.009, BRASS, STEELY)
        lettering(0.146, ENAMEL, "784033", 0.017)
        with tr([0, 0, -0.153], RY(pi)):
            stamp([0, 0.202, 0], "LARK BEND", 0.318, "AFA584", 0.704)
            stamp([0, -0.246, 0], "GAS  /  OIL", 0.207, "AC9674", 0.7)
            for x in (-1.336, 1.336):
                box([x, 0, 0.003], [0.021, 1.065, 0.017], STEELWORK, IRON)
            rounded([-0.713, 0.861, 0.023], [0.426, 0.182, 0.123], 0.046, CAST, DARK, 0.011)


def canopy(paint, trim, *, lettering=stamp):
    # The central raised island and its independent enamel curb.
    with tr([0, 0, -0.89], RX(-pi / 2)):
        rounded([0, 0, 0.057], [9.766, 1.078, 0.114], 0.513, CONCRETE, "888475", 0.012, 10)
        rounded([0, 0, 0.097], [9.785, 1.088, 0.041], 0.52, ENAMEL, YEL, 0.009, 10)
        rounded([0, 0, 0.124], [9.691, 1.008, 0.016], 0.49, PLINTH, "9B9382", 0.006, 9)
    for x in (-3.576, 3.576):
        for y1, y2, r, m, c in (
            (0.132, 0.227, 0.303, CAST, IRON),
            (0.226, 1.286, 0.211, ENAMEL, paint),
            (1.286, 1.398, 0.212, LIVERY, RED),
            (1.398, 3.694, 0.205, LIVERY, trim),
            (3.694, 3.795, 0.256, BRUSH, STEELY),
            (3.795, 3.86, 0.356, CAST, paint),
        ):
            rod([x, y1, -0.89], [x, y2, -0.89], r, m, c, 32, caps=True, step=0.427)
        for y in (0.238, 1.255, 1.405, 3.639):
            rod([x, y, -0.89], [x, y + 0.027, -0.89], 0.224, CHROME, RIM, 26)
        for i in range(8):
            q = V(x, 0.222, -0.89) + rad(tau * i / 8) * 0.262
            rod(q, q + 0.026 * Y, 0.021, BRASS, IRON, 6, caps=True)
        for s in (-1, 1):
            with tr([x, 0, -0.89], RY((1 - s) * pi / 2)):
                enamel_sign([0, 2.127, 0.211], 0.326, 0.416, 0.196, ["2" if x > 0 else "1"], paint, trim)
                enamel_sign([0, 1.68, 0.209], 0.329, 0.172, 0.051, ["NO", "SMOKING"], trim, RED)
        tube(
            [[x + 0.191, 0.154, -1.035], [x + 0.194, 3.539, -1.022], [x + 0.239, 3.767, -1.009]],
            0.017,
            ZINC,
            STEELY,
            8,
        )
    for x in (-4.571, 4.571):
        # Polished rubs on the yellow protective post.
        rod([x, 0.124, -0.89], [x, 0.845, -0.89], 0.082, ENAMEL, YEL, 18, caps=True)
        ball([x, 0.841, -0.89], [0.082, 0.057, 0.082], ENAMEL, YEL, 16)
        for y in (0.452, 0.601):
            rod([x, y, -0.89], [x, y + 0.067, -0.89], 0.084, GUM, DARK, 18)
    # Freestanding steel service bin, water pot, folded towels.
    x = -3.064
    rounded([x, 0.492, -0.888], [0.537, 0.709, 0.424], 0.058, FASCIA, paint, 0.016)
    rounded([x, 0.735, -0.888], [0.594, 0.181, 0.469], 0.06, STEELWORK, IRON, 0.021)
    for d in (-1, 1):
        with tr([x, 0, -0.888], RY((1 - d) * pi / 2)):
            rounded([0, 0.729, 0.232], [0.416, 0.111, 0.022], 0.029, GUM, BLACK, 0.009)
            stamp([0, 0.535, 0.214], "WASTE", 0.048, REAM)
            pin([0, 0.41, 0.214], 0.012, BRASS, STEELY, False)
    for x in (-0.481, 3.06):
        rod([x, 0.14, -0.94], [x, 0.475, -0.94], 0.116, CAST, IRON, 18, caps=True)
        rod([x, 0.443, -0.94], [x, 0.476, -0.94], 0.124, ZINC, STEELY, 18)
        rod([x, 0.36, -0.94], [x + 0.112, 0.817, -0.91], 0.014, WALNUT, "836144", 8)
        box([x + 0.112, 0.814, -0.91], [0.236, 0.058, 0.038], GUM, DARK)
    # Rolled layered roof. Different glints on each metal band, no animated lighting on the fascia.
    with tr([0, 0, 0.04], RX(-pi / 2)):
        rounded([0, 0, 4.014], [12, 8, 0.417], 0.557, ENAMEL, trim, 0.048, 11)
        for y, th, m, c in (
            (3.85, 0.068, STEELWORK, IRON),
            (3.897, 0.038, CHROME, RIM),
            (4.009, 0.122, LIVERY, paint),
            (4.103, 0.059, LIVERY, RED),
            (4.174, 0.025, ZINC, STEELY),
            (4.221, 0.056, CAST, "474C46"),
        ):
            rounded([0, 0, y], [12.041, 8.041, th], 0.56, m, c, 0.009, 10)
        rimline([0, 0, 4.147], 12.051, 8.055, 0.563, 0.014, LIGHT, "BE7241", 12)
        rimline([0, 0, 3.898], 12.046, 8.05, 0.561, 0.0075, LIGHT, "659E98", 11)
    for z in np.arange(-3.64, 3.72, 0.24):
        box([0, 3.803, z], [11.74, 0.008, 0.0055], STEELWORK, "7C7A68")
    for x in (-4.9, -2.445, 0, 2.445, 4.9):
        box([x, 3.792, 0.04], [0.045, 0.027, 7.757], ZINC, STEELY)
    for x in (-3.576, 3.576):
        beam([x, 3.723, -3.63], [x, 3.723, 3.71], 0.152, 0.146, LIVERY, trim)
    for x in (-4.605, -1.55, 1.55, 4.605):
        for z in (-2.364, 0.16, 3.058):
            rounded([x, 3.758, z], [1.592, 0.087, 0.438], 0.037, ENAMEL, "D8D5BE", 0.021)
            rounded([x, 3.712, z], [1.48, 0.027, 0.341], 0.011, ALLOY, "756F5D", 0.005)
            for s in (-1, 1):
                rod(
                    [x - 0.673, 3.687, z + s * 0.082],
                    [x + 0.673, 3.687, z + s * 0.082],
                    0.027,
                    LIGHT,
                    "D5F9EF" if (x * z) < 0 else "FFF2CB",
                    10,
                    caps=True,
                )
                box([x + s * 0.696, 3.687, z], [0.045, 0.051, 0.281], PHENOLIC, REAM)
    # Gutter spout over a real drain point and small pull-chain bells.
    for x in (-5.53, 5.53):
        cabled([x, 3.805, -2.441], [x * 0.65, 3.699, -0.85], 0.242, 0.011, IRON)
        rod([x, 3.838, 3.778], [x, 3.722, 3.778], 0.057, ZINC, IRON, 16)
    for d in (-1, 1):
        with tr([0, 0, 0.04], RY((1 - d) * pi / 2)):
            rounded([0, 4.091, 4.032], [4.766, 0.677, 0.125], 0.224, METER, "AEA792", 0.026, 8)
            rimline([0, 4.089, 4.097], 4.654, 0.578, 0.161, 0.014, CHROME, RIM)
            lettering([0, 4.105, 4.101], "LARK BEND", 0.405, paint, 0.725)
            for s in (-1, 1):
                for i in range(3):
                    rounded(
                        [s * (1.842 + 0.094 * i), 4.048 + i * 0.087, 4.1],
                        [0.507, 0.039, 0.017],
                        0.013,
                        LIVERY,
                        RED,
                        0.004,
                        3,
                    )
            for x in (-2.089, 2.089):
                for a in (-1, 1):
                    pin([x, 4.089 + 0.191 * a, 4.098], 0.018)
    for d in (-1, 1):
        with tr([d * 6.034, 4.02, 0.04], RY(d * pi / 2)):
            enamel_sign(O, 3.64, 0.369, 0.254, ["GAS  -  OIL"], paint, trim)


def pool(x, z, w, d, height=0.003, n=111, rows=46, rough=0.008):
    """Metric wet pockets. Only the large contours belong to the mesh. Rain drives the ripples."""
    a = np.linspace(0, tau, n + 1)
    r = np.linspace(0.0001, 1, rows)[:, None]
    edge = (
        1
        + 0.096 * np.sin(3 * a + rr(0, tau))
        + 0.033 * np.sin(8 * a + rr(0, tau))
        + 0.025 * np.sin(19 * a + 0.4)
    )
    edge += 0.014 * np.cos(31 * a + rr(0, tau)) + 0.012 * np.sin(42 * a + rr(0, tau))
    xx = x + w * np.cos(a) * r * (1 + r**3 * (edge - 1)) * 0.5
    zz = z + d * np.sin(a) * r * (1 + r**3 * (edge - 1)) * 0.5
    yy = (
        height
        + 0.00018 * np.sin(xx * 31 + zz * 14)
        + 0.0001 * np.sin(zz * 28 - xx * 4)
        - height * np.maximum((r - 0.978) * 46.4, 0) ** 2
    )
    normal = coord(
        rough * (np.sin(xx * 9 + zz * 13) + 0.58 * np.cos(xx * 31 - zz * 29)),
        1,
        rough
        * (np.sin(zz * 12.7 - xx * 4.6) + 0.82 * np.sin(xx * 5 + zz * 36) + 0.9 * np.cos(xx * 7 + zz * 64)),
    )
    normal[:, :, [0, 2]] += np.random.uniform(-rough, rough, (*xx.shape, 2))
    normal[:, :, [0, 2]] *= 1 + np.maximum(0, (r - 0.809) * 12)[:, :, None]
    normal[:, -1] = normal[:, 0]
    grid(coord(xx, yy, zz), PUDDLE, "162129", n=unit(normal))


def pavement():
    with tr([0, 0, 1.245], RY(pi / 2)):
        panel(O, 55 * X, -74 * Z, ASPHALT, "424142", step=0.61)
    # Shallow, discontinuous water rather than a fully mirrored plane.
    pool(7.088, 14.412, 11.985, 5.418, 0.0061, 177, 76, 0.0087)
    pool(7.407, 8.851, 5.963, 4.438, 0.0042, 189, 81, 0.0081)
    pool(-2.66, 6.268, 7.694, 3.947, 0.0029, 108, 38, 0.0165)
    pool(1.251, 2.822, 5.37, 1.628, 0.0035, 117, 43, 0.009)
    pool(-2.113, 2.255, 3.57, 1.338, 0.0027, 111, 42, 0.014)
    pool(2.093, -3.363, 5.861, 1.601, 0.003, 96, 39, 0.019)
    pool(-7.805, 1.12, 5.891, 2.973, 0.0033, 83, 32, 0.014)
    for i in range(149):
        x, z = rr(-12, 12), rr(-4.9, 14.55)
        if abs(z + 0.89) < 0.73 and abs(x) < 4.89:
            continue
        irregular(
            [x, rr(0.00055, 0.00254), z],
            rr(0.089, 0.93),
            rr(0.029, 0.263),
            PUDDLE,
            pick(["1C2227", "273336", "343838"]),
            24,
            0.16,
        )
    # Exposed concrete and drops breaking the puddle edges.
    for i in range(1437):
        x, z = rr(-3, 10), rr(1.93, 15.6)
        r = rr(0.0034, 0.042)
        irregular(
            [x, rr(0.001, 0.0065), z], r, r * rr(0.328, 0.97), CONCRETE, colorvar("474742", 0.32), 7, 0.27
        )
    for i in range(244):
        x, z = rr(-2.778, 3.616), rr(2.147, 3.658)
        r = rr(0.0034, 0.0182)
        irregular(
            [x, rr(0.00363, 0.0047), z],
            r,
            r * rr(0.19, 0.62),
            CONCRETE,
            pick(["5A5D5A", "434A4F", "422F23", "494F4A"]),
            7,
            0.21,
        )
    # Damp margins left by the two front tyres and a worn stripe breaking up the low-angle view.
    for s in (-1, 1):
        for j in range(231):
            x, z = rr(-5.4, 1.671), 1.175 + s * 0.808 + rr(-0.116, 0.116)
            irregular(
                [x, rr(0.00352, 0.00389), z], rr(0.024, 0.121), rr(0.003, 0.026), GLASS, "162227", 7, 0.29
            )
    for x, z in ((5.576, 5.228), (-5.41, 4.418), (0.138, -4.41)):
        with tr([x, 0.008, z]):
            box(O, [0.824, 0.015, 0.443], GUM, "100F0F")
            for j in range(18):
                box([-0.39 + j * 0.046, 0.009, 0], [0.021, 0.014, 0.402], CAST, "484945")
            for s in (-1, 1):
                box([0, 0.009, s * 0.215], [0.858, 0.015, 0.03], STEELWORK, IRON)
                box([s * 0.418, 0.009, 0], [0.034, 0.015, 0.457], STEELWORK, IRON)
    # Match the transverse expansion strips and cracked bitumen repairs through both camera directions.
    for x in (-8.56, -4.786, -0.218, 4.724, 8.762):
        box([x, 0.0009, 4.27], [0.016, 0.0017, 18.16], GUM, "27251E")
    for i in range(42):
        x, z = rr(-11, 11), rr(-3, 14)
        length = rr(0.176, 1.945)
        pts = np.array(
            [
                [x + j * length * 0.109 + rr(-0.043, 0.044), 0.0014, z + rr(-0.041, 0.041) + j * 0.014]
                for j in range(9)
            ]
        )
        tube(pts, np.linspace(rr(0.002, 0.009), 0.0016, 9), GUM, "20211D", 4, up=Y)
    for x in range(-23, 25, 5):
        box([x, 0.0021, 16.661], [2.935, 0.004, 0.119], CONCRETE, "BA9F62")
    for z in (13.77, 19.55):
        box([0, 0.0013, z], [51, 0.002, 0.091], CONCRETE, "998F77")


def lamppost(height, reach, color):
    """Timber utility pole with a braced arm, a prismatic bowl and a fused supply."""
    foot = "554335"
    rod(O, Y * (height + 0.16), (0.128, 0.088), WALNUT, foot, 19, caps=True, step=0.37)
    for y in (0.22, 1.786, height - 1.09, height - 0.96, height - 0.136, height + 0.083):
        r = 0.132 - y * 0.006
        rod(Y * y, Y * (y + 0.032), r, ZINC, STEELY, 17, caps=True)
        for side in (-1, 1):
            pin([0, y + 0.016, side * (r + 0.002)], 0.014, CAST, IRON, False)
    rounded([0, 1.392, 0.137], [0.205, 0.352, 0.108], 0.027, CAST, "686D68", 0.012)
    rounded([0, 1.392, 0.202], [0.206, 0.356, 0.025], 0.013, ZINC, "898D7C", 0.007)
    for y in (1.255, 1.535):
        pin([0, y, 0.218], 0.009, BRASS, IRON)
    box([0, 1.39, 0.217], [0.123, 0.042, 0.005], LIVERY, "D7C477")
    stamp([0, 1.39, 0.221], "CAUTION", 0.018, "33291F")
    tube(
        [
            [0, 0.008, 0.142],
            [0, 1.31, 0.142],
            [0, 1.494, 0.142],
            [0, height - 0.21, 0.117],
            [0.067, height + 0.123, 0.096],
            [0.171, height + 0.161, 0.035],
        ],
        0.018,
        ZINC,
        "80796D",
        9,
    )
    elbow = height + 0.177
    tube(
        [
            [0.077, height - 0.01, 0],
            [0.36, elbow, 0],
            [reach * 0.648, elbow + 0.154, 0],
            [reach - 0.237, elbow + 0.19, 0],
            [reach - 0.123, elbow + 0.152, 0],
            [reach, elbow + 0.082, 0],
            [reach, elbow + 0.056, 0],
        ],
        0.036,
        ZINC,
        "7B817E",
        11,
    )
    rod([0.071, height - 1.015, 0], [reach * 0.678, elbow + 0.154, 0], 0.024, STEELWORK, "5B605E", 11)
    cabled([0.076, height + 0.063, 0.047], [reach - 0.055, elbow + 0.085, 0.05], 0.224, 0.009)
    with tr([reach, height, 0]):
        lathe(
            O,
            [
                (0.306, 0.203),
                (0.314, 0.227),
                (0.251, 0.248),
                (0.196, 0.282),
                (0.089, 0.326),
                (0.072, 0.351),
                (0.048, 0.36),
                (0.01, 0.362),
            ],
            ENAMEL,
            "707D72",
            38,
        )
        rod(Y * 0.218, Y * 0.374, 0.055, CAST, IRON, 14, caps=True)
        lathe(
            O,
            [(0.003, 0.083), (0.072, 0.089), (0.146, 0.124), (0.193, 0.157), (0.236, 0.209)],
            HOT,
            color,
            44,
        )
        ring([0, 0.209, 0], 0.298, 0.012, ZINC, RIM, 44)
        ring([0, 0.212, 0], 0.236, 0.008, BRASS, STEELY, 44)
        for i in range(6):
            with tr(O, RY(tau * i / 6)):
                tube(
                    [[0, 0.213, 0.252], [0, 0.157, 0.208], [0, 0.077, 0.053], [0, 0.078, 0.01]],
                    0.0048,
                    ZINC,
                    IRON,
                    5,
                )
        for radius, y in ((0.189, 0.151), (0.211, 0.177), (0.229, 0.199)):
            ring([0, y, 0], radius, 0.0031, GLASS, "CEC3AE", 30, 3)
    # A few broken weeds have rooted under the junction box.
    for j in range(57):
        angle = rr(0, tau)
        with tr(rad(angle) * rr(0.128, 0.394), RY(angle)):
            h = rr(0.069, 0.344)
            tube(
                [O, [0.013, h * 0.611, 0.041], [0.016, h, rr(0.04, 0.11)]],
                [0.0036, 0.003, 0.0009],
                FELT,
                pick(["705935", "937447", "696132", "5C5C34"]),
                4,
            )


def wayside():
    """Dark buildings across the highway. Practical lights have a physical home."""
    for x, z, w, turn in [
        (-23.3, -10.51, 7.74, 0.47),
        (19.6, 28.17, 10.15, -3.04),
        (-15.27, 26.86, 8.35, 2.52),
    ]:
        with tr([x, 0, z], RY(turn)):
            box([0, 1.56, 0], [w, 3.12, 5.3], WALNUT, "382F28")
            for side in (-1, 1):
                with tr([0, 3.44, side * 1.41], RX(0.274 * side)):
                    box([0, 0, 0], [w + 0.68, 0.21, 3.04], STEELWORK, "292D2D")
            for side in (-1, 1):
                box([w * 0.46 * side, 2.4, 0.21], [0.44, 4.8, 0.61], MASONRY, "4B3D36")
            for j in range(5):
                xx = w * (j - 2) * 0.188
                box([xx, 1.673, 2.66], [1.098, 1.412, 0.041], FELT, "1B2124")
                for sx in (-0.233, 0.233):
                    for y in [1.459, 1.978]:
                        c = pick(["935531", "784C2C", "5E3F22", "624722"]) if j == 1 else "131B21"
                        box([xx + sx, y, 2.697], [0.407, 0.467, 0.02], LIGHT if j == 1 else GLASS, c)
                box([xx, 1.052, 2.736], [1.16, 0.037, 0.155], ZINC, "585658")
                if j == 1:
                    for m in range(7):
                        box([xx, 1.713 + 0.085 * m, 2.733], [0.944, 0.042, 0.022], WALNUT, "382C24")
                    box([xx - 0.345, 1.682, 2.73], [0.194, 1.375, 0.017], FELT, "564A38")
            # Eaves: reflector shade and an exposed lamp over the steps.
            box([w * 0.28, 1.18, 2.675], [1.347, 2.36, 0.091], ZINC, "4A4D46")
            rod([w * 0.28, 2.738, 2.59], [w * 0.28, 2.738, 3.11], 0.026, STEELWORK, IRON, 7)
            rod([w * 0.28, 2.583, 3.1], [w * 0.28, 2.729, 3.1], (0.206, 0.061), ENAMEL, IRON, 10)
            ball([w * 0.28, 2.541, 3.1], [0.086, 0.096, 0.086], HOT, "F9A450", 10)
            for i in range(4):
                box(
                    [w * 0.28, 0.062 + i * 0.131, 3.294 - i * 0.163],
                    [1.684, 0.125, 1.15 - 0.275 * i],
                    CONCRETE,
                    "666456",
                )

    # Open ribs, ring beams and the conical cap of a distant water tank.
    with tr([-23.24, 0, -18.34]):
        for i in range(6):
            with tr(O, RY(tau * i / 6)):
                rod([0, 0, 2.51], [0, 9.24, 1.717], (0.098, 0.069), STEELWORK, IRON, 7)
                for k in range(3):
                    a, b = 2.51 - 0.264 * k, 2.51 - 0.264 * (k + 1)
                    rod([0, k * 3.08, a], [0.866 * b, (k + 1) * 3.08, 0.5 * b], 0.042, STEELWORK, IRON, 5)
                    rod([0, (k + 1) * 3.08, b], [0.866 * a, k * 3.08, 0.5 * a], 0.022, STEELWORK, IRON, 5)
        for k in range(4):
            ring([0, 3.075 * k, 0], 2.519 - 0.264 * k, 0.063, STEELWORK, IRON, 18, 4)
        lathe(
            O,
            [
                (0.165, 8.292),
                (1.796, 9.157),
                (2.248, 9.736),
                (2.248, 12.673),
                (2.395, 12.688),
                (0.061, 13.43),
            ],
            ZINC,
            "47504F",
            23,
        )
        rod([0, 0, 0], [0, 8.498, 0], 0.154, STEELWORK, IRON, 9)
        for y in [9.837, 10.796, 11.754, 12.639]:
            ring(Y * y, 2.247, 0.037, CAST, IRON, 24, 5)
        rod([0, 13.31, 0], [0, 13.77, 0], 0.057, STEELWORK, IRON, 7)
        ball([0, 13.75, 0], [0.073, 0.099, 0.073], LIGHT, "98190D", 8)
    # The highway is flanked by aged posts with two narrow reflector strips.
    for i in range(-9, 10):
        x = i * 2.67 + 0.12
        if abs(x - 7.5) < 2.33:
            continue
        box([x, 0.524, 22.58], [0.127, 1.048, 0.151], WALNUT, "4F4639")
        for y in (0.833, 0.875):
            box([x, y, 22.499], [0.109, 0.021, 0.013], LIGHT, "673B18")
        for y in (0.26, 0.671):
            rod([x - 1.339, y, 22.692], [x + 1.339, y, 22.692], 0.014, STEELWORK, IRON, 5)
    # Clusters of grass where rain washes fine silt up against the fence.
    for i in range(81):
        at = (
            V(rr(-17.58, -7.77), 0, rr(-4.313, -3.21))
            if i < 32
            else V(pick([-1, 1]) * rr(11.203, 11.617), 0, pick([rr(5.74, 9.35), rr(-11.63, -3.18)]))
        )
        with tr(at, RY(rr(0, tau))):
            for j in range(11):
                d = rad(rr(0, tau))
                p = d * rr(0.01, 0.125)
                tip = d * rr(0.019, 0.156) + Y * rr(0.087, 0.512)
                mid = p + tip * 0.562 + Y * 0.037
                leaf = pick(["746744", "6D613A", "444B28", "72613C"])
                tube([p, mid, p + tip], [0.008, 0.005, 0.00073], FELT, leaf, 3)


def verge():
    # Utility wires, insulators, narrow closed gate and the dark edge of the road.
    for i in range(4):
        x = -19 + i * 12.4
        z = -8.51 if i != 2 else -15
        if i == 1:
            z = -15
        rod([x, 0, z], [x, 7.018, z], (0.176, 0.113), WALNUT, "493527", 12, caps=True)
        for y in (5.847, 6.667):
            box([x, y, z], [0.129, 0.151, 2.307], WALNUT, "63503B")
            for a in (-1, 1):
                beam([x, y - 0.551, z], [x, y, z + a * 0.842], 0.048, 0.052, STEELWORK, IRON)
                q = V(x, y + 0.074, z + a * 0.926)
                rod(q, q + 0.205 * Y, 0.048, CERAMIC, "7B8C81", 8, caps=True)
                if i < 3:
                    nz = -15 if i < 2 else -8.51
                    cabled(
                        q + 0.172 * Y,
                        [x + 12.4, y + 0.246, nz + a * 0.926],
                        rr(0.4, 0.718),
                        0.009,
                        "181D22",
                    )
    for s in (-1, 1):
        # The western entrance and the eastern exit share a six-metre clear lane beside the canopy.
        for z in (-12.448, -10.338, -8.228, -6.118, -4.008, 6.389, 8.499):
            with tr([s * 11.382, 0, z], RY(s * pi / 2)):
                box([0, 0.577, 0], [0.133, 1.158, 0.133], WALNUT, "453725")
                for y in (0.48, 0.932):
                    box([0, y, 0.092], [2.12, 0.154, 0.084], WALNUT, colorvar("493A2D"))
    for j in range(7):
        x = -19.865 + j * 2.091
        box([x, 0.587, -3.61], [0.143, 1.174, 0.143], WALNUT, "453725")
        for y in (0.418, 0.845):
            box([x, y, -3.614], [2.109, 0.168, 0.088], WALNUT, "57452F")
    wayside()
    for s in (-1, 1):
        for i in range(33):
            x = rr(-38, 38)
            h = rr(1.858, 4.22)
            ball([x, -0.31, s * rr(28, 36)], [rr(5, 11), h, rr(3, 6)], FELT, colorvar("11191A", 0.23), 9)
            x = rr(-29, 29)
            z = s * rr(25, 34)
            for j in range(3):
                y = rr(3.14, 8.71)
                rod([x, 0, z], [x, y, z], (0.14, 0.052), WALNUT, "151D1C", 6)
                ball(
                    [x, y, z],
                    [rr(1.499, 3.941), rr(1.549, 3.189), 1.899],
                    FELT,
                    colorvar("111B19", 0.38),
                    8,
                    5,
                )


def oilcan(height=0.215, c=RED, label="30"):
    r = 0.067
    lathe(O, [(0.063, 0.003), (r, 0.008), (r, height - 0.01), (0.057, height - 0.003)], LIVERY, c, 22)
    for y in (0.006, height - 0.009):
        ring([0, y, 0], 0.0665, 0.0035, ZINC, STEELY, 21, 5)
    rod([0, height - 0.01, 0], [0, height - 0.004, 0], 0.062, ZINC, STEELY, 20, caps=True)
    rod([0.032, height - 0.004, 0], [0.032, height + 0.02, 0], 0.017, BRASS, IRON, 14, caps=True)
    for y in (0.247, 0.749):
        rod([0, height * y, 0], [0, height * (y + 0.057), 0], 0.0676, ENAMEL, REAM, 21)
    with tr([0, height * 0.508, 0.0675]):
        stamp(O, label, 0.053, REAM, 0.69)
        stamp([0, -0.041, 0], "MOTOR", 0.0105, REAM)


def tool_chest(color):
    rounded([0, 0.53, 0], [0.908, 0.831, 0.582], 0.037, FASCIA, color, 0.014)
    rounded([0, 0.959, 0], [0.94, 0.04, 0.612], 0.017, GUM, DARK, 0.006)
    y = 0.153
    for i in range(7):
        h = 0.151 if i < 2 else 0.092
        y += h * 0.5
        zz = 0.32 + (0.116 if i == 4 else 0.0)
        box([0, y, 0.292], [0.82, h - 0.007, 0.014], GUM, DARK)
        rounded([0, y, zz], [0.806, h - 0.011, 0.031], 0.011, ENAMEL, tint(color, rr(0.82, 1.08)), 0.005, 3)
        if i == 4:
            for s in (-1, 1):
                box([s * 0.383, y, 0.357], [0.013, h - 0.018, 0.157], STEELWORK, IRON)
            box([0, y - h * 0.39, 0.357], [0.77, 0.013, 0.157], CAST, DARK)
            for x in np.linspace(-0.31, 0.31, 7):
                rod([x, y, 0.323], [x, y, 0.415], 0.022, CHROME, STEELY, 8, caps=True)
        box([0, y + h * 0.218, zz + 0.027], [0.713, 0.017, 0.024], BRUSH, RIM)
        y += h * 0.5
    for x in (-0.371, 0.371):
        for z in (-0.219, 0.219):
            rod([x - 0.024, 0.063, z], [x + 0.024, 0.063, z], 0.063, GUM, DARK, 14, caps=True)
            box([x, 0.129, z], [0.079, 0.079, 0.053], CAST, IRON)
    for j in range(3):
        with tr([-0.32 + j * 0.176, 0.981, -0.102], RY(rr(-0.3, 0.5))):
            oilcan(rr(0.177, 0.237), pick([TEAL, OX, RED]), pick(["30", "40", "ATF"]))


def hoist():
    """Hydraulic engine crane, three sheaves and linked lifting chain."""
    red = "8E3323"
    for s in (-1, 1):
        a, b = [s * 0.247, 0.151, -0.412], [s * 0.496, 0.151, 1.406]
        beam(a, b, 0.099, 0.12, ENAMEL, red)
        for q in (a, b):
            with tr([q[0], 0.067, q[2]]):
                rod(-0.028 * X, 0.028 * X, 0.067, GUM, DARK, 14, caps=True)
                rod(-0.034 * X, 0.034 * X, 0.035, ZINC, STEELY, 12, caps=True)
                box([0, 0.061, 0], [0.081, 0.049, 0.093], STEELWORK, IRON)
        beam([s * 0.244, 0.152, -0.33], [s * 0.064, 1.239, -0.198], 0.059, 0.061, CAST, red)
    box([0, 0.151, -0.3], [0.761, 0.139, 0.174], ENAMEL, red)
    beam([0, 0.171, -0.212], [0, 2.218, -0.284], 0.166, 0.149, CAST, red)
    beam([0, 2.169, -0.385], [0, 2.641, 1.18], 0.132, 0.128, LIVERY, red)
    beam([0, 2.487, 0.71], [0, 2.765, 1.579], 0.081, 0.074, STEELWORK, IRON)
    rod([0, 0.532, -0.129], [0, 1.689, 0.456], 0.057, ENAMEL, OX, 18, caps=True)
    rod([0, 1.659, 0.439], [0, 2.528, 0.894], 0.029, CHROME, RIM, 17, caps=True)
    for z, y in ((-0.249, 2.171), (0.903, 2.541), (1.528, 2.719), (-0.132, 0.548)):
        rod([-0.107, y, z], [0.107, y, z], 0.045, BRUSH, RIM, 16, caps=True)
        for s in (-1, 1):
            rod([s * 0.107, y, z], [s * 0.14, y, z], 0.031, CAST, IRON, 6, caps=True)
    for j in range(18):
        with tr([0, 2.707 - j * 0.041, 1.53], RY(j * pi * 0.5 + 0.4)):
            oval(0, 0, 0.019, 0.032, 0, 0.0056, STEELWORK, STEELY, 14, 4)
    rope(
        [
            [0, 2.017, 1.53],
            [0.046, 1.943, 1.533],
            [0.019, 1.887, 1.518],
            [-0.054, 1.887, 1.524],
            [-0.071, 1.954, 1.53],
        ],
        0.013,
        BRASS,
        STEELY,
        8,
    )
    # Salvaged engine with double rocker covers, filter, pulleys and ignition harness.
    with tr([0, 1.438, 1.472], RY(-2.836)):
        for s in (-1, 1):
            cabled([0, 0.466, 0], [s * 0.282, 0.204, s * 0.243], 0.015, 0.009, RIM)
            with tr([s * 0.167, 0.065, 0], RZ(-s * 0.614)):
                rounded(O, [0.256, 0.326, 0.577], 0.022, CAST, IRON, 0.016)
                rounded([0, 0.194, 0], [0.208, 0.113, 0.624], 0.052, ENAMEL, "455D58", 0.022)
                for j in range(4):
                    z = -0.213 + 0.142 * j
                    rod([s * 0.133, 0.037, z], [s * 0.167, 0.059, z], 0.026, BRASS, STEELY, 8, caps=True)
                    rope(
                        [
                            [s * 0.151, 0.045, z],
                            [s * 0.192, 0.157, z],
                            [s * 0.114, 0.27, z],
                            [-s * 0.064, 0.326, z * 0.69],
                            [-s * 0.222, 0.297, -0.04],
                        ],
                        0.007,
                        GUM,
                        "181B18",
                        6,
                    )
        rounded([0, -0.135, 0], [0.363, 0.274, 0.543], 0.062, CAST, "28312F", 0.016)
        for x, y, r in (
            (-0.18, 0.055, 0.086),
            (0, -0.105, 0.106),
            (0.188, 0.039, 0.061),
            (0, 0.122, 0.058),
        ):
            with tr([x, y, 0.304]):
                drum(r, 0, 0.057, CAST, DARK, 22)
                torus(r - 0.007, 0.059, 0.006, ZINC, STEELY, 25, 5)
                drum(r * 0.53, 0.057, 0.068, STEELWORK, IRON, 17)
                drum(0.017, 0.068, 0.084, BRASS, RIM, 6)


def cage_light(q):
    with tr(q, RZ(-0.148)):
        rope(
            [[0, 0.155, 0], [0, 0.286, 0], [0.298, 0.565, 0.014], [0.367, 1.864, 0.123]],
            0.0085,
            GUM,
            DARK,
            6,
        )
        rod([0, 0.081, 0], [0, 0.255, 0], 0.031, GUM, DARK, 18, caps=True)
        for i in range(10):
            ring([0, 0.116 + i * 0.011, 0], 0.031, 0.0034, GUM, "393329", 17, 4)
        lathe(O, [(0.088, 0.058), (0.079, 0.072), (0.037, 0.115), (0.028, 0.122)], ENAMEL, OX, 22)
        ball([0, -0.008, 0], [0.047, 0.063, 0.047], LIGHT, "FFD18D", 18)
        rod([0, 0.024, 0], [0, 0.089, 0], 0.027, CHROME, STEELY, 16, caps=True)
        for y in (0.052, -0.015, -0.088):
            ring([0, y, 0], 0.079, 0.0028, STEELWORK, IRON, 20, 5)
        for i in range(9):
            with tr(O, RY(tau * i / 9)):
                tube(
                    [[0, 0.067, 0.078], [0, -0.088, 0.078], [0, -0.112, 0.055], [0, -0.127, 0.013]],
                    0.0026,
                    ZINC,
                    STEELY,
                    5,
                )
        # Rear half reflector.
        lathe(
            O,
            [(0.039, -0.104), (0.079, -0.067), (0.084, 0.046), (0.031, 0.084)],
            BRUSH,
            RIM,
            12,
            angle=(-1.42, 1.42),
        )


def _bench_wear():
    # Recessed vise, gears and ruled bill books come from the tool side of the bench.
    # Tool forms on the camera side of the table top, authored at deck height.
    for i in range(143):
        x, z = rr(-0.787, 0.785), rr(-0.337, 0.335)
        a = rr(-1.9, 1.9)
        v = V(cos(a), 0, sin(a)) * rr(0.007, 0.112)
        q = V(x, 0.00031, z)
        tube([q, q + v], rr(0.00025, 0.00108), STEELWORK, pick([IRON, "93714B", "B6A372", "443322"]), 3)
    for i in range(18):
        irregular(
            [rr(-0.762, 0.769), 0.0006 + i * 0.00001, rr(-0.33, 0.33)],
            rr(0.023, 0.132),
            rr(0.018, 0.083),
            LEATHER,
            pick(["46301E", "61462F", "66462E"]),
            17,
            0.172,
        )


def _concrete():
    box([0.48, 0.011, -4.012], [6.702, 0.022, 8.084], CONCRETE, "8A7359", step=0.59)
    for i in range(53):
        irregular(
            [rr(-2.39, 3.21), 0.0226 + i * 0.00001, rr(-6.69, -0.177)],
            rr(0.063, 0.649),
            rr(0.052, 0.524),
            pick([PLINTH, LEATHER, STEELWORK]),
            colorvar("584632", 0.32),
            16,
            0.22,
        )
    for x in (-1.409, 2.184):
        for j in range(19):
            box(
                [x, 0.024, -0.211 - j * 0.414],
                [rr(0.049, 0.082), 0.001, rr(0.293, 0.413)],
                CONCRETE,
                colorvar("C7974D", 0.263),
            )
    for j in range(126):
        x, z = rr(-2.283, 3.264), rr(-7.769, -0.151)
        q = V(x, 0.024, z)
        tube(
            [q, q + V(rr(-0.051, 0.051), 0, rr(0.091, 0.612))],
            rr(0.0014, 0.0068),
            CAST,
            colorvar("695039", 0.257),
            4,
        )


def _trails():
    # The road leaves a twin arc of dark tread marks on the sealer.
    for s in (-1, 1):
        for j in range(314):
            z = -rr(0.026, 5.461)
            x = 0.484 + s * 0.828 + 0.074 * sin(z * 0.684) + rr(-0.134, 0.134)
            irregular(
                [x, rr(0.02415, 0.02447), z],
                rr(0.0034, 0.0184),
                rr(0.023, 0.163),
                LEATHER,
                colorvar("715D4A", 0.126),
                7,
                0.15,
            )
        for j in range(124):
            z = -0.04 - j * 0.04
            x = 0.484 + s * 0.828 + 0.074 * sin(z * 0.684)
            for k in (-1, 1):
                if rr(0, 1) < 0.34:
                    continue
                q = V(x + k * 0.027, 0.02455, z)
                tube(
                    [q, q + V(k * rr(0.014, 0.067), 0, 0.017)],
                    rr(0.002, 0.005),
                    CAST,
                    colorvar("554934", 0.156),
                    4,
                )


def _skin(draw, renew):
    if renew:
        # Keep the draws in the original seed sequence when a continuous
        # replacement surface takes over the old projecting decals.
        template(draw)
    else:
        draw()


def bench_detail(renew=False):
    _skin(_bench_wear, renew)
    # A ribbed oil filter cannister, an enamel mug and a pair of steel gears in the foreground.
    with tr([0.321, 0.002, -0.116], RY(-0.42)):
        rod(O, Y * 0.106, 0.054, ENAMEL, REAM, 28, caps=True)
        ring([0, 0.106, 0], 0.053, 0.004, ENAMEL, "1D4146", 33, 5)
        rod([0, 0.103, 0], [0, 0.1065, 0], 0.048, GLASS, "2F2013", 28, caps=True)
        oval(-0.058, 0.054, 0.037, 0.036, 0, 0.006, ENAMEL, REAM, 18, 6)
    with tr([0.133, 0.063, 0.149], RY(0.643) @ RX(0.03)):
        drum(0.061, -0.092, 0.078, ENAMEL, "8A3523", 26)
        collar(0.062, 0.079, 0.005, 0.016, ZINC, STEELY, 33)
        for k in range(13):
            with tr(O, RZ(tau * k / 13)):
                box([0, 0.061, -0.051], [0.003, 0.003, 0.068], ENAMEL, "5B251B")
        for t in (-0.011, 0.019):
            drum(0.062, t, t + 0.009, ENAMEL, REAM, 26)
    for x, z, r in ((0.034, -0.112, 0.064), (0.432, -0.292, 0.048)):
        with tr([x, 0.003, z], RX(-pi / 2)):
            collar(r, 0.007, r * 0.59, 0.014, STEELWORK, "675D4F", 41)
            collar(r * 0.46, 0.013, 0.012, 0.026, ZINC, STEELY, 26)
            for i in range(24):
                with tr(O, RZ(tau * i / 24)):
                    box([r + 0.003, 0, 0.007], [0.012, r * 0.104, 0.014], BRUSH, "9C927F")
    # Stripped head gasket, loose sockets with hollow walls, turned steel plug and ratchet.
    with tr([-0.472, 0.005, -0.186], RY(0.369) @ RX(-pi / 2)):
        for i in range(4):
            with tr([-0.109 + i * 0.073, 0, 0]):
                collar(0.044, 0.002, 0.013, 0.004, BRASS, "7D5B3D", 19)
                torus(0.032, 0.004, 0.0016, CHROME, STEELY, 18, 4)
        for s in (-1, 1):
            box([0, s * 0.044, 0.003], [0.286, 0.011, 0.003], STEELWORK, IRON)
    with tr([-0.332, 0.019, -0.214], RY(0.353)):
        rod([-0.143, 0, 0], [0.142, 0, 0], 0.013, CHROME, RIM, 16, caps=True)
        rod([-0.09, 0, 0], [0.029, 0, 0], 0.0145, ZINC, STEELY, 14, caps=True)
        rod([0.104, -0.018, 0], [0.104, 0.018, 0], 0.034, CHROME, RIM, 22, caps=True)
        rod([0.104, 0.018, 0], [0.104, 0.022, 0], 0.022, CAST, IRON, 16, caps=True)
    for j in range(7):
        r = 0.013 + j * 0.0016
        with tr([-0.121 + j * 0.055, 0.002, -0.281], RX(-pi / 2)):
            collar(r, 0.0235, 0.005, 0.047, CHROME, RIM, 20)
            drum(r - 0.005, 0, 0.014, STEELWORK, DARK, 10)
            torus(r, 0.01, 0.0012, BRUSH, STEELY, 17, 5)
    for j in range(3):
        with tr([-0.657 + j * 0.086, 0.014, -0.044], RY(rr(-0.28, 0.393))):
            drum(0.014, -0.026, 0.006, ZINC, STEELY, 6)
            drum(0.009, 0.005, 0.032, ZINC, IRON, 10)
            drum(0.011, -0.066, -0.025, CERAMIC, REAM, 12)
            drum(0.006, -0.079, -0.065, STEELWORK, IRON, 8)
            for k in range(5):
                torus(0.009, 0.008 + k * 0.004, 0.0012, BRASS, STEELY, 12, 4)
                torus(0.011, -0.043 - k * 0.005, 0.0013, ENAMEL, REAM, 11, 4)
    # The loose oil tins are packed by the set designer on the desk socket.
    # Partly covered yellow job docket, pencil and a loose bearing.
    with tr([0.031, 0.003, 0.035], RY(-0.208) @ RX(-pi / 2)):
        poly([[-0.153, -0.119], [0.143, -0.119], [0.151, 0.103], [-0.145, 0.109]], 0, 0.001, DIAL, "C3A869")
        with tr(O, RZ(pi)):
            stamp([0, 0.076, 0.0008], "LARK BEND  /  REPAIR", 0.014, "443C32", 0.662)
            for y in np.linspace(-0.082, 0.054, 8):
                box([0, y, 0.001], [0.268, 0.0008, 0.0006], FELT, "725843")
            for x in (-0.11, 0.062, 0.105):
                box([x, -0.014, 0.001], [0.00063, 0.132, 0.00056], FELT, "725843")
            stamp([-0.051, 0.041, 0.0017], "FUEL LINE", 0.011, "4F584C")
            stamp([0.118, 0.041, 0.00172], "2.75", 0.009, "4F584C")
            stamp([-0.071, 0.003, 0.00174], "PAID", 0.022, "894533", 0.71, 0.123)
    with tr([-0.065, 0.009, 0.054], RY(0.396)):
        rod(X * -0.081, X * 0.076, 0.0047, ENAMEL, "D69D46", 6, caps=True)
        rod(X * 0.076, X * 0.098, (0.0047, 0.00067), WALNUT, "C29255", 6)
    with tr([0.053, 0.008, -0.228], RX(-pi / 2)):
        collar(0.038, 0.004, 0.006, 0.014, CHROME, RIM, 34)
        collar(0.022, 0.004, 0.006, 0.014, STEELWORK, STEELY, 23)
        for i in range(13):
            with tr(O, RZ(tau * i / 13)):
                ball([0.027, 0, 0.005], 0.0056, CHROME, BRIGHT, 7, 5)
    # Folded shop towel over the edge with a stitched border.
    u, v = np.meshgrid(np.linspace(-0.14, 0.14, 18), np.linspace(0, 1, 29))
    g = coord(
        0.404 + u + 0.02 * v,
        0.029 + 0.012 * np.cos(77 * u + 6 * v) - 0.166 * np.maximum(0, (v - 0.57) / 0.43),
        -0.205 - 0.194 * np.minimum(1, v / 0.57) - 0.011 * np.cos(51 * u) * v,
    )
    grid(g, TEXTILE, "8E3B2D")
    for j in (1, 16):
        tube(g[:, j] + V(0, 0.001, -0.002), 0.0014, TEXTILE, "BD7A67", 4)
    # Flanged steel vise, cast cheeks and ball-ended screw.
    with tr([0.667, 0.0, -0.204], RY(0.243)):
        rod(O, Y * 0.047, 0.132, CAST, TEAL, 24, caps=True)
        rounded([0, 0.104, 0], [0.14, 0.134, 0.159], 0.031, CAST, "2E5052", 0.017)
        box([0, 0.125, 0], [0.094, 0.071, 0.333], STEELWORK, STEELY)
        for z in (0.108, -0.123):
            rounded([0, 0.184, z], [0.198, 0.138, 0.093], 0.019, CAST, "355459", 0.011)
            box([0, 0.244, z], [0.219, 0.043, 0.095], STEELWORK, STEELY)
        drum(0.027, -0.252, 0.121, BRUSH, STEELY, 13)
        rod([-0.145, -0.012, -0.232], [0.058, 0.18, -0.232], 0.009, CHROME, RIM, 10)
        for p in ([-0.145, -0.012, -0.232], [0.058, 0.18, -0.232]):
            ball(p, 0.016, CHROME, RIM, 10)


def open_bay():
    # A steel drip hood bridges the central doorway to the canopy, leaving the two side gaps open.
    box([0.47, 3.546, 0.884], [6.79, 0.084, 1.652], STEELWORK, IRON)
    for j in range(21):
        box([-2.811 + j * 0.326, 3.501, 0.884], [0.034, 0.029, 1.652], ZINC, STEELY)
    for x in (-2.651, 3.579):
        beam([x, 2.84, 0.182], [x, 3.503, 1.295], 0.061, 0.059, CAST, IRON)
    # Door track, spring, three retracted panels and guides. Aperture from x=-2.39 to +3.35.
    for x in (-2.391, 3.355):
        box([x, 1.767, 0.025], [0.152, 3.54, 0.236], CAST, TEAL)
        for y in (0.647, 1.422, 2.245, 3.116):
            box([x, y, -0.149], [0.172, 0.104, 0.167], STEELWORK, IRON)
        for h in (0.33, 0.53, 0.73):
            with tr([x, h, 0.144], RZ(0.26)):
                box([0, 0, 0], [0.14, 0.073, 0.012], ENAMEL, YEL)
        rope(
            [
                [x, 0.176, -0.266],
                [x, 2.878, -0.266],
                [x, 3.423, -0.29],
                [x, 3.596, -0.655],
                [x, 3.584, -3.768],
            ],
            0.032,
            ZINC,
            RIM,
            8,
            density=6,
        )
        box([x - 0.098, 2.13, -0.218], [0.054, 0.253, 0.129], ENAMEL, IRON)
    for j in range(7):
        z = -0.643 - j * 0.457
        box([0.479, 3.624, z], [5.73, 0.062, 0.451], FASCIA, "7A806D")
        for x in (-2.117, -0.848, 0.479, 1.923, 3.1):
            box([x, 3.573, z], [0.052, 0.057, 0.447], ZINC, STEELY)
            box([x, 3.531, z - 0.206], [0.072, 0.035, 0.086], STEELWORK, IRON)
    rod([-2.412, 3.438, -0.163], [3.412, 3.438, -0.163], 0.044, STEELWORK, IRON, 22)
    for j in range(39):
        with tr([j * 0.031 - 0.216, 3.438, -0.168], RZ(pi / 2)):
            ring(O, 0.081, 0.013, CAST, "434B48", 13, 4)
    rounded([0.48, 3.757, 0.241], [5.31, 0.562, 0.171], 0.049, ENAMEL, "EFE0C1", 0.013)
    stamp([0.48, 3.756, 0.329], "SERVICE  -  REPAIRS", 0.247, TEAL, 0.665)
    rod([-2.261, 3.305, 0.146], [3.194, 3.305, 0.146], 0.017, LIGHT, "FFDD9A", 9)
    for s in (-1, 1):
        x = 0.48 + s * 2.568
        tube(
            [
                [x, 3.37, -0.29],
                [x, 1.32, -0.29],
                [x + 0.06, 1.23, -0.33],
                [x + 0.106, 1.281, -0.31],
                [x + 0.106, 3.37, -0.299],
            ],
            0.006,
            STEELWORK,
            IRON,
            6,
        )
        for j in range(34):
            with tr([x, 1.313 + j * 0.051, -0.292], RY(j * pi / 2 + 0.24)):
                oval(0, 0, 0.018, 0.036, 0, 0.0044, STEELWORK, STEELY, 8, 4)


def directions(h, center, band, paint, label, *, radius=None, depth=None):
    """Period paper labels. Each line and each letter follows the cylinder."""
    tone = pick(["50473C", "44332C", "383B32", "6A5143"])

    def line(y, width, thickness, color, offset=0):
        if radius is None:
            box([offset, y, -depth / 2 - 0.00054], [width, thickness, 0.00017], FELT, color)
        else:
            n = 5
            for i in range(n):
                angle = pi + ((i - (n - 1) * 0.5) * width / n + offset) / radius
                with tr([0, y, 0], RY(angle)):
                    box([0, 0, radius + 0.00112], [width / n + 0.00021, thickness, 0.00023], FELT, color)

    def print_line(y, text, sz, color):
        pitch = sz * 0.645
        for i, ch in enumerate(text):
            offset = (i - 0.5 * (len(text) - 1)) * pitch
            if radius is None:
                with tr([0, y, 0], RY(pi)):
                    stamp([offset, 0, depth / 2 + 0.00066], ch, sz, color, 0.64)
            else:
                with tr([0, y, 0], RY(pi + offset / radius)):
                    stamp([0, 0, radius + 0.00123], ch, sz, color, 0.64)

    width = min(0.083, radius * 1.73 if radius else 0.082)
    top = h * (center + band * 0.5)
    bottom = h * (center - band * 0.5)
    print_line(top - 0.146 * band * h, label, min(width / 6, 0.155 * h * band), paint)
    line(top - 0.265 * band * h, width, 0.00187, paint)
    for i in range(5):
        line(top - (0.35 + 0.079 * i) * band * h, width * rr(0.68, 0.976), 0.0014, tone, rr(-0.002, 0.002))
    line(bottom + 0.25 * band * h, width * 0.9, 0.00103, paint)
    print_line(
        bottom + 0.137 * band * h,
        pick(["LARK BEND", "MADE IN USA", "NO. 412"]),
        min(0.006, band * h * 0.104),
        tone,
    )


def stock(kind, paint, label):
    """One unit of shelf stock. The solver gets the measured bounds of each seeded variant."""
    paper = pick(["D8C89F", "DFCEAF", "E5D8B1", "EBD6A3"])
    if kind == "box":
        w, d, h = rr(0.104, 0.145), rr(0.071, 0.098), rr(0.117, 0.209)
        box([0, h * 0.5, 0], [w, h, d], DIAL, paint)
        box([0, h + 0.001, 0], [w + 0.002, 0.002, d + 0.001], DIAL, paper)
        for y, b, c in ((0.51, 0.44, paper), (0.829, 0.058, paper), (0.177, 0.037, IRON)):
            box([0, h * y, 0], [w + 0.0006, h * b, d + 0.0008], DIAL, c)
        stamp([0, h * 0.561, d * 0.5 + 0.00052], label, min(0.026, w * 0.132), DARK, 0.65)
        stamp([0, h * 0.374, d * 0.5 + 0.00051], "HEAVY DUTY", 0.009, RED, 0.69)
        directions(h, 0.51, 0.44, paint, label, depth=d)
        for i in range(3):
            box(
                [rr(-0.009, 0.009), h * 0.09 + 0.005 * i, d * 0.5 + 0.0002],
                [rr(0.044, 0.094), 0.0025, 0.00023],
                FELT,
                REAM,
            )
    elif kind == "jar":
        r, h = rr(0.048, 0.067), rr(0.11, 0.164)
        rod(O, Y * h, r, ENAMEL, paint, 17, caps=True)
        for y in [0, h - 0.006]:
            rod(Y * y, Y * (y + 0.007), r + 0.002, ZINC, "877E6E", 18, caps=True)
        rod(Y * h * 0.333, Y * h * 0.796, r + 0.0008, DIAL, paper, 17)
        with tr([0, h * 0.583, r + 0.001]):
            stamp(O, label, 0.013, DARK, 0.62)
        directions(h, 0.565, 0.455, paint, label, radius=r)
        ring([0, h - 0.0085, 0], r, 0.00141, ZINC, STEELY, 20, 4)
    elif kind == "quart":
        r, h = rr(0.038, 0.051), rr(0.168, 0.229)
        lathe(
            O,
            [
                (0.002, 0),
                (0.9 * r, 0),
                (r, 0.007),
                (r, h * 0.7),
                (0.78 * r, h * 0.787),
                (0.017, h * 0.843),
                (0.016, h),
            ],
            PHENOLIC,
            pick(["48301E", "523526", "322B20", "584223"]),
            20,
        )
        rod(Y * h * 0.925, Y * (h + 0.003), 0.019, STEELWORK, paint, 18, caps=True)
        rod(Y * h * 0.203, Y * h * 0.643, r + 0.00078, DIAL, paper, 21)
        rod(Y * h * 0.562, Y * h * 0.649, r + 0.0012, LIVERY, paint, 19)
        stamp([0, h * 0.451, r + 0.001], label, 0.011, DARK, 0.615)
        ring([0, h * 0.114, 0], r, 0.0015, GLASS, "A38147", 20, 3)
        directions(h, 0.383, 0.354, paint, label, radius=r)


def store_window(paint, trim):
    # Recessed display and a row of ribs just behind the glass. The bottles,
    # oil tins and cartons are independent articles placed on the shelves.
    x = 6.1
    box([x, 1.707, -1.882], [4.19, 1.812, 0.072], MASONRY, "825B3A")
    for j in range(17):
        xx = 4.127 + j * 0.247
        box([xx, 1.715, -1.802], [0.214, 1.434, 0.086], WALNUT, pick(["674939", "614634", "876846"]))
    for h in (1.021, 2.447):
        box([x, h, -0.781], [4.26, 0.072, 1.923], WALNUT, "62432F")
    for dx in (-2.133, 2.133):
        box([x + dx, 1.719, -0.817], [0.105, 1.442, 1.849], LIVERY, trim)
    for dx in (-1.949, -0.69, 0.693, 1.95):
        box([x + dx, 1.733, -0.562], [0.039, 1.352, 0.075], ZINC, IRON)
    for k in range(3):
        y = 1.156 + k * 0.354
        box([x, y - 0.021, -0.389], [4.116, 0.042, 0.381], WALNUT, "734B33")
        box([x, y - 0.019, -0.194], [4.126, 0.043, 0.013], STEELWORK, "7D6E4D")
        for j in range(11):
            if (j + k) % 4:
                xx = x - 1.833 + j * 0.352
                box([xx, y - 0.017, -0.186], [0.087, 0.035, 0.01], DIAL, trim)
                stamp([xx, y - 0.017, -0.18], pick([".39", ".78", "1.99", "1.65"]), 0.02, DARK, 0.61)
    for j in range(3):
        xx = 4.714 + j * 1.386
        box([xx, 0.529, 0.064], [1.401, 1.058, 0.212], MASONRY, "9F7652")
        box([xx, 3.225, 0.064], [1.401, 1.733, 0.212], MASONRY, "9F7652")
        for dy in (1.041, 2.407):
            box([xx, dy, 0.136], [1.398, 0.065, 0.124], ENAMEL, trim)
        for dx in (-0.664, 0.664):
            box([xx + dx, 1.703, 0.136], [0.053, 1.414, 0.124], ENAMEL, trim)
        box([xx, 2.494, 0.327], [1.321, 0.038, 0.05], LIGHT, "FFD18A")
        box([xx, 2.353, -0.38], [1.262, 0.027, 0.081], LIGHT, "FFCE82")
        # A few price cards are clipped to the cord, others are missing.
        if j == 1:
            for d in (-1, 1):
                rod([xx + 0.335 * d, 2.37, 0], [xx + 0.335 * d, 1.963, 0], 0.004, STEELWORK, STEELY, 6)
            with tr([xx, 1.897, 0.013], RZ(0.041)):
                enamel_sign(O, 0.834, 0.221, 0.079, ["PAY INSIDE"], RED, trim)
    # Blind slats, individual pull cords and the broken rightmost slat.
    for i in range(6):
        w = 1.33 if i != 5 else 1.03
        with tr([7.481, 2.366 - i * 0.058, -0.03], RX(0.52) @ RZ(0.009 * i)):
            box(O, [w, 0.06, 0.008], ENAMEL, trim)
    for xx in (7.02, 7.88):
        rod([xx, 2.392, -0.008], [xx, 2.011, -0.008], 0.004, TEXTILE, REAM, 5)


def garage(paint, trim, *, renew=False):
    # Self-contained workshop. Wall reveals go all the way through and receive their own finish.
    _skin(_concrete, renew)
    for x in (-2.706, 3.672):
        for h, cy, m, c in ((1.184, 0.593, CERAMIC, paint), (2.956, 2.662, MASONRY, trim)):
            box([x, cy, -3.978], [0.204, h, 8.154], m, c, step=0.513)
        for z in (-0.533, -2.62, -4.829, -7.276):
            box([x, 1.959, z], [0.358, 3.918, 0.245], CAST, IRON)
        rod([x, 1.32, -7.9], [x, 1.32, -0.069], 0.038, STEELWORK, STEELY, 12)
    box([0.48, 2.072, -8.006], [6.692, 4.144, 0.171], MASONRY, "827F6C")
    box([0.48, 3.869, 0], [6.697, 0.763, 0.319], MASONRY, trim)
    box([0.48, 4.107, -3.975], [17.815, 0.228, 8.312], CAST, IRON)
    for j in range(6):
        z = -0.416 - j * 1.363
        box([0.48, 3.896, z], [6.48, 0.162, 0.148], WALNUT, "483B31")
        for y in (3.799, 3.988):
            box([0.48, y, z], [6.532, 0.033, 0.219], STEELWORK, IRON)
    for j in range(4):
        x = -1.928 + j * 1.376
        cabled([x, 3.818, -0.171], [x - 0.214, 3.793, -3.921], 0.17, 0.009, DARK)
        cabled([x - 0.214, 3.793, -3.921], [x + 0.249, 3.909, -7.981], 0.319, 0.008, IRON)
    for x, z, h in ((0.108, -1.62, 3.172), (2.161, -3.081, 3.193), (-1.212, -5.992, 3.228)):
        box([x, h, z], [1.658, 0.098, 0.314], ENAMEL, trim)
        for s in (-1, 1):
            rod(
                [x - 0.745, h - 0.067, z + s * 0.082],
                [x + 0.745, h - 0.067, z + s * 0.082],
                0.023,
                LIGHT,
                "FFE2AA",
                9,
                caps=True,
            )
            tube([[x + s * 0.611, h, z], [x + s * 0.523, 3.593, z]], 0.006, STEELWORK, STEELY, 5)
    open_bay()
    _skin(_trails, renew)
    for j in range(3):
        with tr([3.447, 1.856 - j * 0.431, -0.978], RY(-pi / 2)):
            box([0, 0, 0], [0.874, 0.036, 0.321], WALNUT, "665031")
            for k in range(4):
                with tr([-0.32 + 0.223 * k, 0.021, 0.022], RY(rr(-0.52, 0.38))):
                    oilcan(rr(0.176, 0.247), pick([TEAL, OX, RED]), pick(["30", "40", "ATF"]))
    for s in (-1, 1):
        x = 3.276 if s > 0 else -2.443
        for y in (2.778, 2.838, 2.898):
            tube(
                [
                    [x, y, -7.856],
                    [x, y, -0.677],
                    [x + s * 0.017, y - 0.12, -0.379],
                    [x + s * 0.171, y - 0.316, -0.373],
                ],
                0.017,
                STEELWORK,
                STEELY,
                6,
            )
    # Service hardware, stop clock, inventory shelves and compressor hose.
    for x in (-2.375, 3.337):
        with tr([x, 0, -0.521], RY(pi)):
            enamel_sign([0, 2.638, 0], 0.384, 0.279, 0.057, ["BAY 2", "CLEAR"], RED)
            rounded([0, 1.421, 0.034], [0.217, 0.37, 0.11], 0.014, CAST, IRON, 0.006)
            for i, c in enumerate((RED, YEL, TEAL)):
                with tr([0, 1.329 + i * 0.094, 0.089]):
                    drum(0.029, 0, 0.027, CHROME, RIM, 12)
                    drum(0.023, 0.026, 0.038, ENAMEL, c, 12)
    with tr([3.514, 2.349, -1.758], RY(-pi / 2)):
        drum(0.264, 0, 0.092, ENAMEL, RED, 44)
        drum(0.236, 0.091, 0.097, DIAL, REAM, 42)
        torus(0.238, 0.098, 0.011, CHROME, RIM, 38)
        for i in range(12):
            with tr(O, RZ(tau * i / 12)):
                box([0, 0.197, 0.101], [0.009, 0.029, 0.006], FASCIA, DARK)
        rod([0, 0, 0.109], [0.117, 0.067, 0.109], 0.012, CAST, DARK, 7)
        rod([0, 0, 0.107], [0, 0.186, 0.107], 0.007, GUM, DARK, 6)
        pin([0, 0, 0.11], 0.021)
    for x, y, z in ((-2.606, 2.292, -1.219), (3.536, 2.278, -3.157)):
        with tr([x, y, z], RY(pi / 2 if x < 0 else -pi / 2)):
            enamel_sign(O, 1.586, 0.562, 0.207, [("BRAKES" if x < 0 else "TUNE UPS")], RED, trim)
            for j in range(4):
                oval(
                    -0.25,
                    -0.907,
                    0.27 + 0.016 * j,
                    0.391 + 0.021 * j,
                    0.086 + j * 0.026,
                    0.018,
                    GUM,
                    DARK,
                    36,
                    6,
                )
            rod([-0.25, -0.424, 0], [-0.25, -0.424, 0.246], 0.025, ZINC, STEELY, 12)
    with tr([-2.449, 2.164, -1.84], RY(1.238)):
        enamel_sign(O, 1.057, 0.412, 0.092, ["RECAPS", "4.95 EACH"], "D0B574", "432617")
    with tr([2.952, 0.023, -3.337], RY(-1.714)):
        tool_chest(RED)
    with tr([-2.071, 0.023, -3.177], RY(1.829)):
        tool_chest(TEAL)
    with tr([-1.991, 0.023, -2.139], RY(0.12)):
        hoist()
    with tr([0.59, 0.908, -4.41]):
        _skin(lambda: rounded([0, -0.048, 0], [1.658, 0.096, 0.767], 0.017, WALNUT, "815C3D", 0.009), renew)
        for s in (-1, 1):
            box([0, -0.094, s * 0.377], [1.695, 0.068, 0.025], CAST, IRON)
            for j in (-1, 1):
                box([s * 0.727, -0.49, j * 0.307], [0.065, 0.798, 0.065], ENAMEL, paint)
        bench_detail(renew)
    cage_light([0.39, 1.778, -4.039])
    # The adjacent shuttered bay and cashier's window remain legible on the reverse side of oblique reflections.
    for x, w in ((-8.034, 0.524), (-2.788, 0.728), (3.641, 0.596), (8.606, 0.923)):
        box([x, 2.013, 0], [w, 4.026, 0.536], MASONRY, "BE916E")
        box([x, 0.594, 0.04], [w + 0.042, 1.188, 0.574], CERAMIC, paint)
        box([x, 2.784, 0.231], [w * 0.67, 2.225, 0.138], CERAMIC, trim)
    box([-5.464, 2.006, -0.047], [4.776, 4.011, 0.18], CAST, "484D45")
    for j in range(38):
        y = 0.053 + j * 0.093
        box([-5.472, y, 0.06], [4.769, 0.079, 0.055], STEELWORK, "5B615D")
        box([-5.472, y + 0.034, 0.092], [4.751, 0.011, 0.036], ZINC, STEELY)
    enamel_sign([-5.456, 3.747, 0.118], 3.758, 0.444, 0.228, ["TIRES   /   OIL"], RED, trim)
    store_window(paint, trim)
    enamel_sign([6.117, 3.1, 0.195], 3.418, 0.628, 0.311, ["CASHIER"], paint, trim)
    for y, h, m, c in (
        (3.996, 0.054, CHROME, STEELY),
        (4.08, 0.085, LIVERY, RED),
        (4.208, 0.19, LIVERY, trim),
        (4.33, 0.092, CAST, paint),
    ):
        box([0.454, y, 0], [17.74, h, 0.687], m, c)
    for x in (-7.611, 7.932):
        box([x, 0.902, 0.824], [0.639, 1.76, 0.573], ENAMEL, IRON)
        for j in range(6):
            box([x, 0.714 + j * 0.116, 1.139], [0.513, 0.051, 0.041], STEELWORK, STEELY)
