"""Planar, bend-limited luminous tubing and its mounting hardware."""

from . import forming as die
from .finishes import (
    BRASS,
    BRIGHTWORK,
    CAST,
    CONCRETE,
    PHENOLIC,
    PORCELAIN,
    PRESSED,
    STEELWORK,
    TINPLATE,
    VULCANIZED,
    ZINC,
)
from .hardware import *
from .layby import (
    BLACK,
    GASKET,
    IRON,
    RIM,
    STEELY,
    bolt4,
    pin,
    rimline,
    routes,
)


def bends(points, radius, bend):
    """Circular elbows with straight tangent sections. Clip each setback
    to its half-span and reject paths that would turn through themselves.
    The input coordinates are the intersections of the straight runs.
    """
    pts = np.asarray(points, dtype=float)
    closed = np.array_equal(pts[0], pts[-1])
    spans = np.diff(pts, axis=0)
    lengths = np.linalg.norm(spans, axis=1)
    if len(pts) < 2 or lengths.min() < 2.01 * radius:
        raise ValueError("each neon run needs two distinct ends at least a tube diameter apart")
    if bend <= radius:
        raise ValueError("neon bend must be greater than the tube radius")
    dirs = spans / lengths[:, None]
    line = []
    for i, corner in enumerate(pts[:-1] if closed else pts):
        if not closed and i in (0, len(pts) - 1):
            line.append([corner])
            continue
        a, b = dirs[i - 1], dirs[i]
        turn = atan2(a[0] * b[1] - a[1] * b[0], a @ b)
        if abs(turn) < 0.00025:
            line.append([corner])
            continue
        run = tan(abs(turn) * 0.5)
        dist = min(run * bend, min(lengths[i - 1], lengths[i]) * 0.461)
        r = dist / run
        if r < radius * 1.02:
            raise ValueError(
                "the bend is tighter than a glass tube. Lengthen the short run or reduce radius"
            )
        first = corner - a * dist
        center = first + np.array([-a[1], a[0]]) * copysign(r, turn)
        ang = np.linspace(0, turn, 1 + max(3, ceil(abs(turn) * 5.5)))
        radial = first - center
        arc = np.column_stack([np.cos(ang), np.sin(ang)]) * radial[0]
        arc += np.column_stack([-np.sin(ang), np.cos(ang)]) * radial[1]
        line.append(arc + center)
    path = np.vstack(line)
    if closed:
        path = np.vstack([path, path[0]])
    return path


def _frame(path):
    u = unit(np.diff(path, axis=0))
    d = unit(np.concatenate([u[:1], u]) + np.concatenate([u, u[-1:]]))
    if np.array_equal(path[-1], path[0]):
        d[0] = d[-1] = unit(u[-1] + u[0])
    right = coord(d[:, 1], -d[:, 0], 0)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    return right, s


def _wire(path, radius, stand, color, material=NEON):
    # Uniformly spaced sections around the glass. U measures circumference,
    # V measures centreline length even on a closely spaced elbow.
    co, si = trig(14)
    right, s = _frame(path)
    normal = co[None, :, None] * Z + si[None, :, None] * right[:, None, :]
    pts = coord(*path.T, stand)[:, None, :] + radius * normal
    uv = coord(np.linspace(0, tau * radius, len(co)), s[:, None], 0)[:, :, :2]
    grid(pts, material, color, uv, n=normal)


def _posts(path, radius, stand, spacing, channel=False):
    right, s = _frame(path)
    if channel:
        # Thin vitreous reflector following the back of the lettering.
        half = radius * 1.49
        line = coord(*path.T, 0.003)
        die.skin(
            [
                line + right * half * u + Z * depth
                for u, depth in [
                    (1.0, -0.009),
                    (1.0, 0.002),
                    (0.92, 0.006),
                    (0.76, 0.002),
                    (0.0, 0.0),
                    (-0.76, 0.002),
                    (-0.92, 0.006),
                    (-1.0, 0.002),
                    (-1.0, -0.009),
                ]
            ],
            PRESSED,
            "9D5337",
            loop=np.array_equal(path[-1], path[0]),
        )
    closed = np.array_equal(path[-1], path[0])
    steps = max(1, int(ceil(s[-1] / spacing)))
    for i, t in enumerate(np.linspace(0, s[-1], steps + 1)):
        if closed and i == steps:
            continue
        q = np.array([np.interp(t, s, c) for c in path.T])
        side = unit(np.array([np.interp(t, s, c) for c in right.T]))
        direction = np.cross(Z, side)
        socket = (not closed) and i in (0, steps)
        w = radius * (1.243 if socket else 0.677)
        with tr([*q, 0]):
            drum(w * 1.22, -0.003, 0.009, PHENOLIC, GASKET, 12)
            die.spin(
                [
                    (w, 0.006),
                    (1.13 * w, 0.009),
                    (1.08 * w, 0.012),
                    (0.791 * w, 0.013),
                    (0.667 * w, stand - radius * 1.02),
                    (0.786 * w, stand - radius * 0.745),
                ],
                PORCELAIN,
                "B3AE8F",
                13,
            )
            die.bead(w * 0.994, 0.012, w * 0.121, BRIGHTWORK, STEELY, 13, 4)
            if socket:
                # The black heat sleeve and metal crimp surround the end.
                d = direction * (1 if i == 0 else -1)
                rod(
                    -d * radius * 0.345 + Z * stand,
                    d * radius * 0.283 + Z * stand,
                    1.043 * radius,
                    PHENOLIC,
                    "393127",
                    12,
                    caps=True,
                )
                rod(
                    0.282 * radius * d + Z * stand,
                    0.407 * radius * d + Z * stand,
                    1.077 * radius,
                    BRASS,
                    "A18051",
                    12,
                )
            else:
                theta = np.linspace(-2.51, 2.51, 13)
                clamp = Z * stand + radius * 1.037 * (
                    np.sin(theta)[:, None] * side + np.cos(theta)[:, None] * Z
                )
                tube(clamp, 0.00139, STEELWORK, "716754", 5, up=direction)


def tubing(points, radius, bend, stand, spacing, color, mounts):
    path = bends(points, radius, bend)
    _wire(path, radius, stand, color)
    if mounts:
        _posts(path, radius, stand, spacing)


def _paths():
    for index, (points, ratio, turn, _sockets) in enumerate(routes(0)):
        radius = 0.0157 * ratio
        p = np.array(points)[:, :2]
        if np.linalg.norm(p[-1] - p[0]) < 0.009:
            p[-1] = p[0]
        # Raise short crossing strokes one diameter past the main stroke.
        stand = 0.048
        if index in (2, 4, 6, 9, 11):
            stand += 0.032
        # The tips of the four-pointed star have two separate electrodes.
        if len(p) == 5 and p[0, 0] < -1.11:
            delta = np.sign(p[1, 0] - p[0, 0])
            p[[0, -1], 0] += delta * 0.014
        yield bends(p, radius, turn), radius, stand


def neon(color):
    for path, r, depth in _paths():
        _wire(path, r, depth, color)


def _pylon(x, paint, trim):
    with tr([x, 0, 0], RX(-pi / 2)):
        die.press([0, 0, 0.127], [0.334, 0.333, 0.032], 0.034, STEELWORK, IRON, 0.008, 4)
        for a in (-0.127, 0.127):
            for b in (-0.127, 0.127):
                with tr([a, b, 0.142]):
                    drum(0.025, 0.0, 0.004, ZINC, STEELY, 14)
                    drum(0.021, 0.004, 0.023, STEELWORK, IRON, 6)
                    drum(0.012, 0.023, 0.032, BRASS, "9E785B", 11)
        die.spin(
            [
                (0.124, 0.141),
                (0.128, 0.155),
                (0.127, 0.166),
                (0.115, 0.179),
                (0.106, 0.195),
                (0.101, 0.321),
                (0.106, 0.337),
                (0.114, 0.351),
                (0.116, 0.365),
                (0.098, 0.379),
                (0.083, 0.382),
            ],
            PRESSED,
            paint,
            28,
        )
        drum(0.086, 0.251, 1.82, PORCELAIN, trim, 28)
        for y in (0.173, 0.368, 1.162, 1.317):
            r = 0.111 if y < 0.38 else 0.092
            die.spin(
                [
                    (0.92 * r, y - 0.014),
                    (1.05 * r, y - 0.008),
                    (1.06 * r, y + 0.007),
                    (0.99 * r, y + 0.014),
                    (0.901 * r, y + 0.016),
                ],
                BRIGHTWORK,
                STEELY,
                24,
            )
        for height in (0.823, 0.872):
            drum(0.0866, height, height + 0.014, PRESSED, paint, 28)
        die.press([0, -0.018, 1.484], [0.271, 0.237, 0.281], 0.056, PRESSED, paint, 0.022, 5)


def _transformer():
    with tr([-0.74, 0.841, 0.037]):
        die.press(O, [0.491, 0.26, 0.119], 0.034, CAST, "35342F", 0.016, 6)
        die.press([0, 0, 0.059], [0.508, 0.266, 0.027], 0.037, PRESSED, "584B39", 0.008)
        bolt4([0, 0, 0.074], 0.436, 0.209, 0.009)
        for i in range(-4, 5):
            with tr([i * 0.041, 0.031, 0.072], RX(0.24)):
                die.press(O, [0.027, 0.073, 0.018], 0.013, VULCANIZED, GASKET, 0.003, 4)
        die.press([0, -0.055, 0.075], [0.301, 0.057, 0.003], 0.015, TINPLATE, "C3AC74", 0.001, 4)
        stamp([0, -0.055, 0.077], "HIGH VOLTAGE", 0.031, "642417", 0.657)
        for x in (-0.144, 0.144):
            tube(
                die.rail(
                    [
                        [x, 0.0, 0],
                        [x - 0.048, -0.11, 0.041],
                        [x - 0.033, -0.218, 0.059],
                        [x + 0.008, -0.243, 0.041],
                        [x + 0.013, -0.238, -0.016],
                    ],
                    5,
                ),
                0.0089,
                VULCANIZED,
                BLACK,
                8,
                up=X,
            )


def marquee(paint, trim):
    with tr(O, RX(-pi / 2)):
        die.press([0, 0, 0.057], [1.836, 0.71, 0.114], 0.245, CONCRETE, "87806C", 0.028, 9, 6)
        die.draw(
            [0, 0, 0.019],
            [1.839, 0.712],
            0.246,
            [
                (0.008, -0.009),
                (0, 0),
                (0.0, 0.018),
                (0.002, 0.021),
                (0.009, 0.024),
                (0.014, 0.024),
                (0.02, 0.021),
                (0.02, -0.002),
                (0.016, -0.009),
                (0.008, -0.009),
            ],
            PRESSED,
            "686559",
            8,
        )
    for x in (-0.534, 0.534):
        _pylon(x, paint, trim)
    tube(
        die.rail(
            [
                [0.334, 0.068, -0.077],
                [0.32, 0.481, -0.064],
                [0.306, 0.973, -0.086],
                [0.34, 1.069, -0.101],
                [0.455, 1.24, -0.117],
                [0.482, 1.623, -0.081],
            ],
            5,
        ),
        0.018,
        STEELWORK,
        IRON,
        8,
        up=Z,
    )
    with tr([0, 2.435, 0]):
        # A stepped edge, rolled wire seams and face screws sit clear of the glass.
        die.press([0, 0.021, 0], [3.254, 1.524, 0.285], 0.212, PORCELAIN, paint, 0.057, 10, 9)
        die.press([-1.052, 0.133, 0], [0.83, 1.782, 0.288], 0.28, PORCELAIN, paint, 0.038, 9, 5)
        die.press([1.156, 0.762, 0], [0.876, 0.48, 0.286], 0.108, PORCELAIN, paint, 0.033, 8, 4)
        arrow = np.array(
            [
                (1.491, -0.651),
                (-1.21, -0.651),
                (-1.21, -0.517),
                (-1.95, -0.85),
                (-1.207, -1.197),
                (-1.207, -1.041),
                (1.47, -1.041),
                (1.627, -0.866),
            ]
        )
        poly(arrow, 0.146, 0.292, PORCELAIN, "763728", side=PRESSED)
        for a in (0, pi):
            with tr(O, RY(a)):
                die.draw(
                    [0, 0.03, 0.146],
                    [3.241, 1.497],
                    0.195,
                    [
                        (0.0, -0.067),
                        (0.0, -0.041),
                        (0.009, -0.024),
                        (0.023, -0.01),
                        (0.043, 0.001),
                        (0.047, 0.004),
                        (0.056, 0.003),
                        (0.059, -0.012),
                        (0.064, -0.039),
                        (0.0, -0.067),
                    ],
                    BRIGHTWORK,
                    STEELY,
                    8,
                    9,
                )
                rimline([0, 0.03, 0.148], 3.103, 1.36, 0.152, 0.0067, TINPLATE, trim, 8)
                for x in np.linspace(-1.379, 1.379, 9):
                    for y in (-0.62, 0.695):
                        pin([x, y, 0.146], 0.0091, BRASS, STEELY)
        outline = bends(np.vstack([arrow, arrow[0]]), 0.012, 0.041)
        _wire(outline, 0.012, 0.146, RIM, BRIGHTWORK)
        for path, r, depth in _paths():
            with tr([0, 0, 0.148]):
                _posts(path, r, depth, 0.445, channel=True)
        with tr([0, 0, -0.153], RY(pi)):
            stamp([0, 0.202, 0], "LARK BEND", 0.318, "BEB08F", 0.704)
            stamp([0, -0.246, 0], "GAS  /  OIL", 0.207, "B9A281", 0.7)
            for x in (-1.336, 1.336):
                die.press([x, 0.061, 0.003], [0.034, 1.042, 0.022], 0.015, STEELWORK, IRON, 0.009, 4)
                for y in (-0.361, 0.481):
                    pin([x, y, 0.017], 0.012, BRASS, STEELY)
            _transformer()
