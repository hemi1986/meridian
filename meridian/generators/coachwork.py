"""Light truck body stampings. Rigid shell, +Z forward. All dimensions in metres.

The glass is mounted by the location at the original hardpoints. The two
wheelhouses and the interior tubs share the same profiles. Wheels are separate
rotating parts. There is no full-width box across the rear wheel openings.
"""

from scipy.interpolate import PchipInterpolator

from . import forming as die
from .finishes import (
    BRASS,
    BRIGHTWORK,
    CAST,
    HARDWOOD,
    LACQUER,
    LEATHER,
    PHENOLIC,
    PORCELAIN,
    PRESSED,
    STEELWORK,
    TINPLATE,
    VULCANIZED,
    ZINC,
)
from .hardware import *
from .layby import pin, rimline

NICKEL = "D5D4C9"
RIM = "B7BBB8"
IRON = "484B47"
SOOT = "282824"
SEAL = "191C1B"
BLACK = "101516"
CREAM = "E5DFC9"
BLUE = "1F3E44"
OCHRE = "DFAB50"
LIP = 0.329
FRONT = 1.55
REAR = -1.47

# Both shoulders are traced on the die. The rear cut is slightly lower
# and flatter than the front steering wheel opening.
_ARC = np.array(
    [0.0, 0.122, 0.226, 0.313, 0.375, 0.416, 0.444, 0.462, 0.478, 0.488, 0.503, 0.529, 0.565, 0.633, 0.701]
)
_ARCH = np.array(
    [0.827, 0.825, 0.81, 0.777, 0.731, 0.67, 0.593, 0.503, 0.409, 0.365, 0.346, 0.335, 0.329, 0.329, 0.329]
)
_WELL = {
    "front": PchipInterpolator(_ARC, _ARCH),
    "rear": PchipInterpolator(_ARC, _ARCH - 0.038 * np.clip(1.0 - (_ARC / 0.495) ** 4, 0.0, 1.0)),
}


def wheel_cut(z, front=True):
    t = np.abs(z - (FRONT if front else REAR))
    return _WELL["front" if front else "rear"](np.minimum(t, _ARC[-1]))


def _side(a, b, s, paint, accent, axle=None):
    """Press one uninterrupted panel and roll the opening back into the tub."""
    span = b - a
    z = np.r_[
        np.linspace(a + 0.041, b - 0.041, max(8, round(span * 11))),
        a,
        a + 0.004,
        a + 0.013,
        a + 0.023,
        b,
        b - 0.004,
        b - 0.013,
        b - 0.023,
    ]
    if axle is not None:
        q = die.steps(_ARC, 3)
        z = np.r_[z, axle + q, axle - q]
    # Avoid unnecessary slivers between a uniform station and an arch station.
    z = np.sort(z[(z >= a) & (z <= b)])
    z = z[np.r_[True, np.diff(z) > 0.00017]]
    z[-1] = b
    h = wheel_cut(z, axle == FRONT) if axle is not None else np.full_like(z, LIP)
    t = z - axle if axle is not None else np.full_like(z, 2.0)
    w = np.clip((0.625 - np.abs(t)) / 0.125, 0.0, 1.0)
    w = w * w * (3.0 - 2 * w)
    # Both nose corners and the bed return progressively into the end caps.
    end = np.maximum(0, (np.abs(z + 0.071) - 2.286))
    inset = 0.116 * (end / 0.202) ** 2.41
    gap = np.minimum(z - a, b - z)
    hem = 0.011 * np.exp(-gap / 0.006)
    camber = 0.0041 * (1.0 - ((z - (a + b) / 2) / (span * 0.5)) ** 2)
    draw = camber - inset - hem
    spread = np.clip(t / 0.445, -1, 1) * np.clip((0.637 - np.abs(t)) / 0.179, 0, 1)

    def course(y, x, flare=0, shift=0):
        return coord(s * (x + flare * w + draw), y, z + shift * spread)

    # Roll, upstand, radius into the broad side, waist recess and upper belt.
    # A small offset along the width of the curve keeps the raised arch lip
    # a constant *physical* width even on its steep sides.
    rows = [
        course(h + 0.029, 0.837, 0.048, -0.001),
        course(h + 0.007, 0.863, 0.069, -0.002),
        course(h + 0.001, 0.878, 0.081, 0.0),
        course(h, 0.89, 0.087, 0.001),
        course(h + 0.003, 0.899, 0.085, 0.003),
        course(h + 0.009, 0.909, 0.079, 0.007),
        course(h + 0.019, 0.918, 0.073, 0.014),
        course(h + 0.028, 0.924, 0.067, 0.024),
        course(h + 0.034, 0.928, 0.062, 0.032),
        course(h + 0.039, 0.931, 0.055, 0.038),
        course(h + 0.043, 0.934, 0.047, 0.044),
        course(h + 0.046, 0.936, 0.039, 0.049),
        course(h + 0.05, 0.938, 0.032, 0.054),
        course(h + 0.055, 0.94, 0.027, 0.063),
    ]
    for u, x, extra, shift in [
        (0.135, 0.946, 0.019, 0.065),
        (0.313, 0.953, 0.012, 0.065),
        (0.56, 0.959, 0.007, 0.065),
        (0.8, 0.96, 0.002, 0.065),
    ]:
        rows.append(course(h + 0.055 + (0.887 - h - 0.055) * u, x, extra, shift))
    for hh, x in [
        (0.887, 0.957),
        (0.898, 0.954),
        (0.909, 0.948),
        (0.917, 0.94),
        (0.924, 0.928),
        (0.928, 0.913),
        (0.934, 0.906),
        (0.94, 0.904),
        (0.949, 0.908),
        (0.96, 0.918),
        (0.986, 0.938),
        (1.021, 0.949),
        (1.064, 0.952),
        (1.092, 0.948),
        (1.108, 0.942),
        (1.118, 0.93),
        (1.124, 0.911),
        (1.125, 0.864),
    ]:
        rows.append(course(hh, x, shift=0.065))
    # Negative X faces the hero camera. A very shallow hollow in the pressed
    # wall catches a continuous reflection without deforming the trim.
    g = np.array(rows)
    g[:, :, 0] += (
        s * 0.0019 * np.sin((g[:, :, 2] - 0.26) * 7.0) * np.exp(-(((g[:, :, 1] - 0.604) / 0.167) ** 2))
    )
    if axle == FRONT:
        drop = np.clip((g[:, :, 2] - 1.89) / 0.485, 0.0, 1.0)
        g[:, :, 1] -= (
            0.078 * drop * drop * (3.0 - 2 * drop) * np.clip((g[:, :, 1] - 0.961) / 0.164, 0.0, 1.0)
        )
    die.skin(g, LACQUER, paint, flip=s == 1)
    for k in [0, -1]:
        outer = g[:, k]
        sign = 1 if k else -1
        with tr([0, 0, outer[0, 2]], RY(0 if sign == 1 else pi)):
            cap = np.vstack(
                [outer[:, :2], [[s * (0.801 + draw[k]), 1.107], [s * (0.802 + draw[k]), 0.375]]]
            )
            poly(cap * [sign, 1], 0, 0.003, PRESSED, tint(paint, 0.46))

    # Polished bright reveal. A small reveal on each end stops at each door.
    for hh, xx, rad, material, c in [
        (0.94, 0.926, 0.0073, BRIGHTWORK, NICKEL),
        (0.954, 0.928, 0.0022, BRIGHTWORK, RIM),
        (0.928, 0.925, 0.0023, VULCANIZED, BLACK),
    ]:
        tube(die.equal_steps(course(hh, xx), 0.021), rad, material, c, 8, up=Y, caps=True)
    die.skin(
        [
            course(0.931, 0.925),
            course(0.93, 0.938),
            course(0.932, 0.941),
            course(0.943, 0.941),
            course(0.947, 0.938),
            course(0.951, 0.925),
        ],
        BRIGHTWORK,
        RIM,
        flip=s > 0,
    )
    # Narrow factory coachline just above the shoulder.
    die.skin([course(1.008, 0.948), course(1.014, 0.9497)], TINPLATE, tint(accent, 0.887), flip=s > 0)
    if axle is None:
        return
    through = np.abs(t) < 0.555
    arc = g[0, through]
    deep = arc.copy()
    deep[:, 0] = s * 0.585
    deep[:, 1] += 0.008
    mid = arc * 0.53 + deep * 0.47
    mid[:, 1] += 0.014
    die.skin([arc, mid, deep], VULCANIZED, SOOT, flip=s == 1)
    # Air remains around the tyre. There is no wall at the outside of the tub.
    with tr([s * 0.584, 0, axle], RY(s * pi / 2)):
        at = np.linspace(-0.561, 0.561, 45)
        roof = wheel_cut(axle + at, axle == FRONT) + 0.053
        poly(np.vstack([[-0.561, 0.315], np.c_[at, roof], [0.561, 0.315]]), 0, 0.009, CAST, SOOT)
    curve = arc.copy()
    curve[:, 0] = s * 0.77
    curve[:, 1] += 0.016
    tube(die.equal_steps(curve, 0.021), 0.013, CAST, "353631", 7, up=X)
    take = np.abs(t) < 0.53
    tube(
        die.equal_steps(g[4, take] - Y * 0.003, 0.012),
        0.0039,
        LACQUER,
        tint(paint, 0.816),
        7,
        up=X,
        caps=True,
    )
    # Road grime follows the sill behind the opening, including the reflex
    # under the rolled return, rather than floating on a rectangular card.
    for i in np.flatnonzero((t < -0.539) & (t > -0.765) & (gap > 0.035)):
        for j in (7, 11, 13, 14):
            if i + 1 >= len(z) or rr(0, 1) > 0.57:
                continue
            u, v = rr(0.13, 0.88), rr(0.12, 0.87)
            p0, p1 = g[j, i : i + 2]
            p2, p3 = g[j + 1, i : i + 2]
            center = (p0 * (1 - u) + p1 * u) * (1 - v) + (p2 * (1 - u) + p3 * u) * v
            along = unit(p1 - p0)
            across = unit(p2 - p0)
            normal = unit(np.cross(along, across)) * (-s)
            r = rr(0.0009, 0.0031)
            panel(
                center + normal * 0.00025,
                along * r * 2.7,
                across * r,
                STEELWORK,
                pick(["955838", "553323", "724231"]),
                flip=s > 0,
            )


def _badge(z, s):
    """Die-cast crest and two tapered fins, with a paint-filled number."""
    with tr([s * 0.954, 1.055, z], RY(s * pi / 2)):
        die.press(O, [0.174, 0.061, 0.009], 0.015, BRIGHTWORK, NICKEL, 0.0025)
        die.press([0.0, 0.0, 0.0044], [0.166, 0.052, 0.003], 0.012, PORCELAIN, "1A343C", 0.001)
        die.press([s * 0.047, 0, 0.006], [0.057, 0.042, 0.0024], 0.0068, PORCELAIN, "982717", 0.0009)
        with tr([s * 0.047, 0.001, 0.0077]):
            for x in [-0.016, 0, 0.016]:
                with tr([x, 0, 0], RZ(-0.32)):
                    die.press(O, [0.005, 0.027, 0.0015], 0.00175, BRIGHTWORK, "EAE4D0", 0.00056, 4)
        stamp([-s * 0.029, 0, 0.0069], "110", 0.036, "F3E3BF", 0.732)
        for yy in (-0.009, 0.008):
            tube(
                [
                    [s * 0.075, yy, 0],
                    [s * 0.121, yy - 0.001, -0.003],
                    [s * 0.202, yy - 0.0015, -0.004],
                    [s * 0.256, yy + 0.001, -0.004],
                ],
                [0.0032, 0.0041, 0.0026, 0.001],
                BRIGHTWORK,
                NICKEL,
                8,
                caps=True,
                up=Y,
            )


def _door(paint, trim, s):
    _side(-0.801, -0.659, s, paint, trim)
    _side(-0.655, 0.682, s, paint, trim)
    for z in (-0.657, 0.684):
        # Recessed pinchweld behind the open seams.
        box([s * 0.907, 0.717, z], [0.033, 0.792, 0.027], VULCANIZED, BLACK)
    with tr([s * 0.958, 1.059, -0.425], RY(s * pi / 2)):
        die.press(O, [0.217, 0.053, 0.015], 0.021, BRIGHTWORK, "838B89", 0.006)
        die.press([0, -0.002, 0.008], [0.194, 0.042, 0.007], 0.016, CAST, "303735", 0.002)
        for j in (-1, 1):
            with tr([j * 0.078, 0, 0.009]):
                collar(0.017, 0.004, 0.006, 0.008, BRIGHTWORK, NICKEL, 21)
        handle = die.rail(
            [
                [-s * 0.079, 0.003, 0.009],
                [-s * 0.068, 0.011, 0.036],
                [-s * 0.026, 0.013, 0.043],
                [s * 0.039, 0.011, 0.041],
                [s * 0.081, 0.008, 0.027],
                [s * 0.087, 0.006, 0.012],
            ],
            4,
        )
        tube(
            handle,
            np.interp(np.linspace(0, 1, len(handle)), [0, 0.13, 0.61, 1], [0.012, 0.0135, 0.0105, 0.012]),
            BRIGHTWORK,
            "DBDED9",
            12,
            up=Y,
            caps=True,
            stretched=0.76,
        )
        with tr([s * 0.057, -0.054, -0.008]):
            drum(0.0148, 0, 0.006, BRIGHTWORK, NICKEL, 24)
            drum(0.009, 0.0059, 0.008, ZINC, IRON, 18)
            box([0, 0, 0.008], [0.0024, 0.012, 0.0013], VULCANIZED, BLACK)
    # Raised threshold with a worn tread insert and stainless drip rail.
    die.press(
        [s * 0.896, 0.308, -0.032], [0.122, 0.061, 1.568], 0.025, LACQUER, tint(paint, 0.73), 0.013, 5
    )
    for x in [-0.025, 0.008, 0.039]:
        rod([s * (0.899 + x), 0.338, -0.597], [s * (0.899 + x), 0.338, 0.617], 0.0041, VULCANIZED, SEAL, 6)
    tube(
        [
            [s * 0.923, 0.305, -0.784],
            [s * 0.96, 0.302, -0.694],
            [s * 0.96, 0.302, 0.657],
            [s * 0.929, 0.305, 0.732],
        ],
        0.0072,
        BRIGHTWORK,
        RIM,
        9,
        up=Y,
    )
    _badge(0.923, s)


def _frame():
    # Keep both the ladder frame and its outriggers clear of the swept tyres.
    for s in (-1, 1):
        die.press([s * 0.47, 0.323, 0], [0.117, 0.144, 4.90], 0.012, CAST, IRON, 0.009, 3)
        for z in (REAR, FRONT):
            with tr([s * 0.53, 0, z]):
                t = np.linspace(-1, 1, 16)
                for leaf in range(4):
                    f = 1 - 0.149 * leaf
                    spine = coord(0, 0.229 + 0.089 * (t * f) ** 2 + leaf * 0.0085, 0.556 * t * f)
                    die.skin(
                        [
                            spine - X * 0.027,
                            spine + X * 0.027,
                            spine + X * 0.027 + Y * 0.0076,
                            spine - X * 0.027 + Y * 0.0076,
                            spine - X * 0.027,
                        ],
                        STEELWORK,
                        "5F5545",
                        wrap=True,
                    )
                for x in (-1, 1):
                    rod(
                        [-0.063, 0.317, 0.556 * x],
                        [0.04, 0.317, 0.556 * x],
                        0.029,
                        STEELWORK,
                        IRON,
                        9,
                        caps=True,
                    )
                    rod([x * 0.028, 0.239, -0.047], [x * 0.028, 0.416, -0.047], 0.0065, ZINC, IRON, 6)
                tube(
                    [[0, 0.296, -0.059], [-0.016, 0.366, 0.105], [-0.037, 0.501, 0.212]],
                    0.023,
                    PRESSED,
                    "5E3928",
                    9,
                )
                die.press([0, 0.222, 0], [0.089, 0.013, 0.147], 0.004, CAST, SOOT, 0.003, 2)
        for z in (-2.116, 1.025):
            with tr([s * 0.804, 0.255, z], RX(0.096) @ RZ(0.009 * s)):
                die.press(O, [0.208, 0.312, 0.019], 0.024, VULCANIZED, "2E302F", 0.003, 5)
                for j in range(7):
                    x = -0.078 + 0.026 * j
                    rod([x, -0.128, 0.009], [x, 0.052, 0.009], 0.0025, VULCANIZED, "212421", 6)
                die.press([0, 0.095, 0.0094], [0.214, 0.027, 0.009], 0.006, ZINC, "79766B", 0.003, 3)
                for j in range(-1, 2):
                    pin([j * 0.078, 0.095, 0.014], 0.007, ZINC, IRON)
                for y in (-0.141, -0.134):
                    rod([-0.076, y, 0.009], [0.076, y, 0.009], 0.0018, VULCANIZED, SEAL, 5)
        box([s * 0.805, 0.47, 0.806], [0.124, 0.225, 0.312], PRESSED, SOOT)
    for z in [-2.316, -0.922, -0.617, 0.494, 1.15, 2.184]:
        box([0, 0.41, z], [1.13, 0.061, 0.135], CAST, SOOT)
    rod([0, 0.337, -1.47], [0, 0.354, 1.316], 0.061, STEELWORK, IRON, 13)
    # Dropped, seamed silencer with a hollow weathered tail pipe.
    with tr([-0.39, 0.226, -0.435]):
        die.press(O, [0.219, 0.143, 0.625], 0.065, STEELWORK, "6D6758", 0.02, 6)
        for z in (-0.241, 0.241):
            rimline([0, 0, z], 0.219, 0.143, 0.065, 0.005, ZINC, "62645C", 6)
    exhaust = die.rail(
        [
            [-0.39, 0.23, -0.59],
            [-0.394, 0.25, -0.994],
            [-0.354, 0.509, -1.347],
            [-0.355, 0.523, -1.667],
            [-0.396, 0.353, -1.926],
            [-0.517, 0.238, -2.36],
            [-0.526, 0.22, -2.622],
        ],
        4,
    )
    tube(exhaust, 0.032, STEELWORK, "685740", 12, up=X)
    with tr(exhaust[-1], RY(pi) @ RX(0.085)):
        drum(0.0301, -0.027, -0.023, CAST, "141415", 18)
        die.spin(
            [
                (0.032, -0.05),
                (0.036, -0.006),
                (0.036, 0.039),
                (0.04, 0.044),
                (0.038, 0.048),
                (0.032, 0.046),
                (0.029, -0.035),
            ],
            STEELWORK,
            "908575",
            22,
        )
    # Narrow floor beneath seat, gearbox and engine. Never pierce the arches.
    die.press([0, 0.526, 0.025], [1.735, 0.164, 1.673], 0.047, CAST, SOOT, 0.019, 3)
    die.press([0, 0.69, 1.548], [1.136, 0.53, 1.547], 0.094, CAST, SOOT, 0.052, 4)
    die.press([0, 0.701, 0.676], [1.779, 0.75, 0.132], 0.073, LACQUER, IRON, 0.039, 4)


def _bumper(front):
    # Local +Z points away from the grille or tailgate.
    x = np.r_[np.linspace(-0.928, -0.833, 7), np.linspace(-0.83, 0.83, 19), np.linspace(0.833, 0.928, 7)]
    back = 0.079 * (x / 0.928) ** 6 + 0.044 * np.clip((np.abs(x) - 0.833) / 0.095, 0, 1) ** 2
    y0 = 0.342 if front else 0.351
    profile = [
        (-0.053, -0.067),
        (-0.071, -0.033),
        (-0.074, -0.022),
        (-0.072, -0.011),
        (-0.063, -0.004),
        (-0.048, -0.002),
        (-0.019, 0.001),
        (-0.009, 0.003),
        (0.0, 0.004),
        (0.014, 0.002),
        (0.042, 0),
        (0.059, -0.004),
        (0.068, -0.009),
        (0.072, -0.019),
        (0.073, -0.031),
        (0.068, -0.087),
        (0.061, -0.133),
    ]
    rows = np.array([coord(x, y0 + y + 0.006 * (x / 0.91) ** 4, z - back) for y, z in profile])
    die.skin(rows, BRIGHTWORK, RIM)
    for j in (0, -1):
        sign = 1 if j else -1
        with tr([x[j], 0, 0], RY(sign * pi / 2)):
            cap = rows[:, j, 1:][:, ::-1]
            poly(np.vstack([cap, [cap[:, 0].min(), y0 - 0.048]]) * [-sign, 1], 0, 0.005, BRIGHTWORK, RIM)
    for s in (-1, 1):
        die.press([s * 0.51, 0.356, -0.161], [0.079, 0.088, 0.246], 0.01, CAST, SOOT, 0.007, 3)
        die.press([s * 0.522, 0.346, -0.021], [0.068, 0.219, 0.061], 0.024, BRIGHTWORK, "999B8E", 0.016, 6)
        for dx in [-0.058, 0.064]:
            pin([s * (0.522 + dx), y0, -0.001], 0.013, BRIGHTWORK, NICKEL)
        pin([s * 0.821, y0, -0.034], 0.013, BRIGHTWORK, NICKEL)
    # Embossed plate, small state line, recess behind the two carriage screws.
    die.press([0, y0, 0.007], [0.351, 0.157, 0.01], 0.013, BRIGHTWORK, NICKEL, 0.004, 4)
    die.press([0, y0, 0.012], [0.332, 0.142, 0.004], 0.011, PRESSED, "154048", 0.0012, 5)
    stamp([0, y0 - 0.011, 0.0148], "J9-318", 0.073, CREAM, 0.649)
    stamp([0, y0 + 0.042, 0.0149], "V A L L E Y", 0.017, CREAM, 0.63)
    rimline([0, y0, 0.0145], 0.327, 0.137, 0.01, 0.0019, TINPLATE, CREAM)
    for j in (-1, 1):
        pin([j * 0.123, y0 + 0.051, 0.014], 0.006, ZINC, IRON)


def _bed(paint):
    shade = tint(paint, 0.6)
    die.press([0, 0.62, -1.699], [1.134, 0.085, 1.665], 0.026, PRESSED, IRON, 0.013, 4)
    # Narrow oak strips on the centre deck. Cut the side pieces to the tubs.
    for i in range(-6, 7):
        ranges = [(-2.505, -0.869)] if abs(i) <= 4 else [(-2.505, -2.037), (-0.901, -0.869)]
        for a, b in ranges:
            with tr([i * 0.126, 0.6747, (a + b) * 0.5], RY(pi / 2)):
                die.press(O, [b - a, 0.029, 0.121], 0.008, HARDWOOD, colorvar("745138"), 0.005, 3)
                rod(
                    [-(b - a) * 0.49, 0.013, -0.062],
                    [(b - a) * 0.49, 0.013, -0.062],
                    0.0035,
                    BRIGHTWORK,
                    "868681",
                    6,
                )
    die.press([0, 0.848, -0.854], [1.786, 0.539, 0.044], 0.036, LACQUER, shade, 0.016, 5)
    for s in (-1, 1):
        # The inside rear wall stops at the shoulder, above the entire tyre.
        die.press([s * 0.861, 0.986, -1.702], [0.061, 0.26, 1.67], 0.023, LACQUER, shade, 0.013, 5)
        with tr([s * 0.726, 0, REAR], RY(s * pi / 2)):
            # An open-bottom channel. A solid rounded block here would
            # intersect both the inner fender and the rotating tyre.
            path = die.rail(
                [
                    [-0.572, 0.636],
                    [-0.562, 0.782],
                    [-0.514, 0.848],
                    [-0.449, 0.864],
                    [0, 0.866],
                    [0.449, 0.864],
                    [0.514, 0.848],
                    [0.562, 0.782],
                    [0.572, 0.636],
                ],
                4,
                monotone=True,
            )
            top = np.c_[path, np.zeros(len(path))]
            die.skin([top + Z * v for v in (0.162, 0.013, -0.106, -0.128, -0.142)], LACQUER, shade)
            poly(path, -0.14, 0.017, LACQUER, shade)
            for x in [-0.415, -0.214, 0, 0.214, 0.415]:
                die.press([x, 0.866, 0], [0.023, 0.009, 0.18], 0.003, PRESSED, shade, 0.0025, 3)
        die.press([s * 0.874, 1.115, -1.679], [0.122, 0.048, 1.709], 0.023, LACQUER, paint, 0.011, 4)
        for z in (-2.394, -1.793, -0.969):
            with tr([s * 0.872, 1.1393, z], RX(-pi / 2)):
                die.press(O, [0.064, 0.098, 0.002], 0.011, PRESSED, shade, 0.0009, 4)
                die.press([0, 0, 0.0011], [0.044, 0.076, 0.002], 0.007, CAST, BLACK, 0.0009, 3)
                rimline([0, 0, 0.0022], 0.047, 0.078, 0.007, 0.002, LACQUER, tint(paint, 0.89))
    with tr([0, 0, -2.524], RY(pi)):
        die.press([0, 0.73, 0.01], [1.744, 0.771, 0.102], 0.086, LACQUER, paint, 0.045, 7)
        die.press([0, 0.81, 0.065], [1.521, 0.452, 0.044], 0.061, LACQUER, shade, 0.02, 6)
        die.draw(
            [0, 0.81, 0.088],
            [1.439, 0.368],
            0.064,
            [
                (0.006, -0.007),
                (0.0, 0.002),
                (0.003, 0.007),
                (0.011, 0.013),
                (0.023, 0.011),
                (0.034, 0.004),
                (0.042, 0.002),
                (0.046, 0.002),
            ],
            LACQUER,
            paint,
            8,
            2,
            cap=False,
        )
        rimline([0, 0.81, 0.1], 1.402, 0.335, 0.044, 0.0029, BRIGHTWORK, RIM, 8)
        stamp([0, 0.812, 0.089], "B  E  N  D", 0.096, CREAM, 0.75)
        for s in (-1, 1):
            with tr([s * 0.804, 0.759, 0.057]):
                die.press(O, [0.112, 0.257, 0.048], 0.043, BRIGHTWORK, NICKEL, 0.02)
                die.press([0, 0, 0.024], [0.085, 0.211, 0.029], 0.032, LIGHT, "E52C11", 0.013)
                for y in np.linspace(-0.08, 0.08, 16):
                    rod([-0.033, y, 0.037], [0.033, y, 0.037], 0.0019, PORCELAIN, "9C2013", 5)
                for y in [-0.113, 0.113]:
                    pin([0, y, 0.024], 0.005, ZINC, IRON)
            die.press([s * 0.52, 0.566, 0.074], [0.142, 0.074, 0.025], 0.013, PRESSED, shade, 0.008, 3)
            rod(
                [s * 0.434, 0.563, 0.088],
                [s * 0.606, 0.563, 0.088],
                0.019,
                STEELWORK,
                "6F645B",
                11,
                caps=True,
            )
            pin([s * 0.752, 1.023, 0.067], 0.019, BRIGHTWORK, RIM)
        die.press([0, 1.056, 0.065], [0.203, 0.049, 0.05], 0.016, BRIGHTWORK, RIM, 0.011, 4)
        with tr([0, 0, 0.176]):
            _bumper(False)


def _window(side, paint, trim):
    """Press the window and both gutters around the unchanged glass pane."""

    def shape(w, h, r, start, end, offset):
        d, _ = die.perimeter(w, h, r, 9, 6)
        u, v = d.T
        t = v / h + 0.5
        a, b = start
        c, e = end
        rear = a + (c - a) * t
        front = b + (e - b) * t
        z = rear + (front - rear) * (0.5 + u / w)
        y = 1.419 + v
        x = side * (0.921 - 0.009 * t + 0.002 * np.cos(2.84 * z) + offset)
        return coord(x, y, z)

    def lip(b):
        return shape(
            1.09 + 2 * b, 0.419 + 2 * b, 0.06 + b, (-0.548 - b, 0.521 + b), (-0.519 - b, 0.324 + b), 0.0
        )

    def exterior(b):
        return shape(
            1.46 + 2 * b, 0.598 + 2 * b, 0.066 + b, (-0.771 - b, 0.744 + b), (-0.723 - b, 0.487 + b), 0.0
        )

    sign = side * X
    roll = exterior(0)
    opening = lip(0.021)
    ends = exterior(-0.027)
    band = [
        roll - sign * 0.087,
        roll - sign * 0.027,
        exterior(-0.003) - sign * 0.009,
        exterior(-0.009) + sign * 0.002,
        exterior(-0.017) + sign * 0.0053,
        ends + sign * 0.007,
        0.5 * ends + 0.5 * opening + sign * 0.007,
        opening + sign * 0.005,
        lip(0.012) + sign * 0.002,
        lip(0.008) - sign * 0.005,
        lip(0.007) - sign * 0.071,
    ]
    # The lower sill is body colour. A stainless reveal covers the joint.
    die.skin(band, LACQUER, trim, loop=True, flip=side > 0)
    die.skin([band[-1], band[0]], PRESSED, tint(trim, 0.53), loop=True, flip=side > 0)
    rim = lip(0)
    rim[:, 0] = side * 0.909
    black = rim.copy()
    black[:, 0] = side * 0.891
    die.skin(
        [
            lip(0.018) - sign * 0.005,
            lip(0.011) + sign * 0.006,
            lip(0.003) + sign * 0.006,
            rim,
            black,
            lip(0.011) - sign * 0.059,
        ],
        VULCANIZED,
        SEAL,
        loop=True,
        flip=side > 0,
    )
    tube(lip(0.013) + sign * 0.006, 0.0035, BRIGHTWORK, RIM, 8, up=X)
    with tr([side * 0.892, 1.139, -0.039], RY(side * pi / 2)):
        die.press(O, [1.506, 0.096, 0.092], 0.038, LACQUER, paint, 0.022, 6)
        die.press([0, 0.045, 0.009], [1.475, 0.018, 0.062], 0.008, BRIGHTWORK, RIM, 0.005, 4)
        die.press([-side * 0.557, -0.013, 0.003], [0.066, 0.153, 0.104], 0.027, LACQUER, paint, 0.011, 4)
        for z in (-0.658, 0.682):
            rod(
                [-side * (z + 0.039), -0.028, 0.045],
                [-side * (z + 0.039), 0.038, 0.046],
                0.0023,
                VULCANIZED,
                SEAL,
                6,
            )
    # Quarterlight post and the small cast turn latch on its inside.
    a = [side * 0.912, 1.194, 0.298]
    b = [side * 0.912, 1.646, 0.247]
    beam(a, b, 0.022, 0.028, VULCANIZED, SEAL, up=X)
    rod(a + sign * 0.014, b + sign * 0.014, 0.0074, BRIGHTWORK, NICKEL, 9)
    rod([side * 0.899, 1.284, 0.358], [side * 0.86, 1.284, 0.273], 0.009, BRIGHTWORK, RIM, 9, caps=True)
    # Mirror, mirror foot with three screws and a ball joint.
    with tr([side * 0.935, 1.176, 0.593], RY(side * pi / 2)):
        die.press(O, [0.086, 0.096, 0.028], 0.023, BRIGHTWORK, RIM, 0.009)
        for a, b in [(-0.024, -0.024), (0.024, -0.024), (0, 0.031)]:
            pin([a, b, 0.015], 0.0045, ZINC, IRON)
    stay = die.rail(
        [
            [side * 0.942, 1.18, 0.591],
            [side * 0.974, 1.219, 0.598],
            [side * 1.04, 1.30, 0.615],
            [side * 1.092, 1.325, 0.643],
            [side * 1.09, 1.353, 0.642],
        ],
        4,
    )
    tube(stay, 0.011, BRIGHTWORK, NICKEL, 9, up=Z)
    with tr([side * 1.087, 1.352, 0.611], RY(-side * 0.287)):
        ball([0, 0, 0.037], [0.022, 0.022, 0.018], CAST, IRON, 9)
        die.spin(
            [
                (0.069, -0.019),
                (0.076, -0.023),
                (0.081, -0.019),
                (0.081, -0.008),
                (0.077, 0.006),
                (0.069, 0.013),
                (0.051, 0.022),
                (0.028, 0.031),
                (0.009, 0.032),
            ],
            BRIGHTWORK,
            NICKEL,
            36,
        )
        drum(0.074, -0.019, -0.015, BRIGHTWORK, "A7BCBE", 30)
    # Inner upholstered door. Weather strip and crank are visible from outside.
    with tr([side * 0.837, 0.879, -0.031], RY(-side * pi / 2)):
        die.press(O, [1.31, 0.453, 0.055], 0.067, LEATHER, "4C3D35", 0.017, 4)
        rod([-0.229, 0.043, 0.045], [0.095, 0.043, 0.045], 0.026, LEATHER, "6D5945", 8, caps=True)
        for k in (-1, 1):
            with tr([k * 0.448, 0.066, 0.029]):
                drum(0.036, 0, 0.021, BRIGHTWORK, RIM, 17)
                rod([0, 0, 0.017], [k * 0.051, 0.048, 0.033], 0.009, BRIGHTWORK, NICKEL, 8)
                drum(0.013, 0.023, 0.043, PHENOLIC, SEAL, 12)


def _glazing(paint, trim):
    with tr([0, 1.419, 0.612], RX(-0.403)):
        # Curved annular surround. Its inward return catches the edge of
        # the glass. Leave the centre entirely transparent for the pane pass.
        die.draw(
            O,
            [1.798, 0.64],
            0.158,
            [
                (0.008, -0.099),
                (0.0, -0.061),
                (0.004, -0.027),
                (0.013, -0.009),
                (0.029, 0.004),
                (0.048, 0.011),
                (0.067, 0.009),
                (0.078, 0.003),
                (0.087, -0.008),
                (0.092, -0.088),
                (0.008, -0.099),
            ],
            LACQUER,
            trim,
            10,
            5,
        )
        rimline([0, 0, 0.005], 1.61, 0.475, 0.071, 0.020, VULCANIZED, SEAL, 10, 9)
        rimline([0, 0, 0.024], 1.618, 0.486, 0.078, 0.0044, BRIGHTWORK, NICKEL, 10)
        rimline([0, 0, -0.044], 1.619, 0.48, 0.074, 0.013, VULCANIZED, SOOT, 8)
        for x in (-0.249, 0.493):
            pin([x, -0.282, 0.024], 0.022, BRIGHTWORK, RIM, False)
            arm = die.rail(
                [
                    [x, -0.27, 0.043],
                    [x - 0.054, -0.193, 0.046],
                    [x - 0.169, -0.174, 0.043],
                    [x - 0.283, -0.151, 0.035],
                ],
                4,
            )
            tube(arm, 0.006, BRIGHTWORK, RIM, 7, up=Z, stretched=0.66)
            with tr([x - 0.279, -0.148, 0.008], RZ(-0.135)):
                die.press([0, 0, 0.002], [0.431, 0.013, 0.017], 0.005, VULCANIZED, SEAL, 0.003, 3)
                for j in (-1, 1):
                    beam([j * 0.016, 0, 0.026], [j * 0.184, 0, 0.009], 0.008, 0.007, STEELWORK, "7F7C72")
                die.press([0, 0, 0.021], [0.075, 0.012, 0.014], 0.004, BRIGHTWORK, RIM, 0.003, 3)
    with tr([0, 1.401, -0.782], RY(pi)):
        surround = []
        for w, h, r, z in [
            (1.775, 0.613, 0.138, -0.098),
            (1.796, 0.631, 0.146, -0.057),
            (1.785, 0.624, 0.153, -0.016),
            (1.753, 0.605, 0.155, 0.001),
            (1.673, 0.57, 0.137, 0.008),
            (1.442, 0.434, 0.093, 0.008),
            (1.397, 0.393, 0.078, 0.002),
            (1.385, 0.378, 0.071, -0.011),
            (1.385, 0.378, 0.071, -0.073),
            (1.775, 0.613, 0.138, -0.098),
        ]:
            d, _ = die.perimeter(w, h, r, 9, 5)
            surround.append(coord(*d.T, z))
        die.skin(surround, LACQUER, trim, loop=True, wrap=True)
        rimline([0, 0, 0.005], 1.378, 0.386, 0.066, 0.021, VULCANIZED, SEAL, 9)
        rimline([0, 0, 0.025], 1.389, 0.394, 0.071, 0.0045, BRIGHTWORK, NICKEL, 9)

    die.press([0, 0.787, -0.745], [1.771, 0.771, 0.113], 0.086, LACQUER, paint, 0.028)
    die.press([0, 1.181, 0.689], [1.735, 0.098, 0.142], 0.047, LACQUER, paint, 0.019)
    die.press([0, 1.177, -0.728], [1.74, 0.092, 0.121], 0.04, LACQUER, trim, 0.019)
    for s in (-1, 1):
        # A and B pillar corner fillets, overlapping only on the inside return.
        with tr([s * 0.831, 1.415, 0.602], RX(-0.403)):
            die.press(O, [0.159, 0.629, 0.114], 0.052, LACQUER, trim, 0.044, 8)
        die.press([s * 0.801, 1.398, -0.695], [0.208, 0.577, 0.168], 0.064, LACQUER, trim, 0.053)
        _window(s, paint, trim)


def _cabin(paint, trim):
    _glazing(paint, trim)
    with tr([0, 1.742, -0.086], RX(-pi / 2)):
        # Continuous crown, rolled drip rail and recessed headlining.
        die.loft(
            [
                (-0.046, 1.77, 1.27, 0.173, 0, 0),
                (-0.035, 1.818, 1.324, 0.152, 0, 0),
                (-0.019, 1.879, 1.403, 0.193, 0, 0),
                (0.002, 1.889, 1.415, 0.211, 0, 0),
                (0.022, 1.862, 1.399, 0.224, 0, 0),
                (0.048, 1.772, 1.321, 0.231, 0, 0),
                (0.064, 1.639, 1.22, 0.263, 0, 0.007),
                (0.082, 1.37, 0.996, 0.289, 0, 0.023),
                (0.097, 0.912, 0.702, 0.25, 0, 0.048),
                (0.104, 0.342, 0.221, 0.103, 0, 0.06),
            ],
            LACQUER,
            trim,
            segments=8,
            flats=5,
            steps_per_span=3,
        )
        die.draw(
            [0, 0, -0.022],
            [1.899, 1.431],
            0.188,
            [
                (0.0, -0.009),
                (0.0, 0.004),
                (0.003, 0.007),
                (0.007, 0.006),
                (0.007, 0.0),
                (0.022, -0.005),
                (0.048, -0.008),
                (0.047, -0.012),
                (0.011, -0.014),
                (0, -0.009),
            ],
            BRIGHTWORK,
            RIM,
            9,
            4,
        )
        die.press([0, 0, -0.063], [1.732, 1.217, 0.041], 0.156, LEATHER, "776854", 0.015, 5)
    die.press([0, 1.045, 0.499], [1.676, 0.211, 0.416], 0.082, LACQUER, paint, 0.051, 7)
    die.press([0, 1.141, 0.507], [1.659, 0.069, 0.391], 0.032, LEATHER, "362C26", 0.027, 6)
    with tr([0, 1.013, -0.467], RX(-0.174)):
        die.press(O, [1.566, 0.643, 0.183], 0.107, LEATHER, "543627", 0.056, 6)
        for x in np.linspace(-0.71, 0.71, 16):
            die.press(
                [x, 0.018, 0.089],
                [0.093, 0.501, 0.031],
                0.031,
                LEATHER,
                colorvar("654531", 0.035),
                0.014,
                4,
            )
        rimline([0, 0, 0.086], 1.499, 0.599, 0.088, 0.004, LEATHER, "8A6852", 6)
    die.press([0, 0.729, -0.168], [1.598, 0.189, 0.599], 0.075, LEATHER, "4B352F", 0.047)
    # Eye-level details break up the view through both side windows.
    for s in (-1, 1):
        die.press([s * 0.438, 1.64, 0.412], [0.514, 0.113, 0.026], 0.032, LEATHER, "796B58", 0.009, 4)
        rod([s * 0.683, 1.645, 0.412], [s * 0.683, 1.716, 0.411], 0.008, BRIGHTWORK, RIM, 8)
    rod([0, 1.671, 0.502], [0, 1.55, 0.427], 0.008, BRIGHTWORK, RIM, 8)
    with tr([0, 1.54, 0.427], RY(pi - 0.117)):
        die.press(O, [0.236, 0.079, 0.04], 0.019, PHENOLIC, SOOT, 0.014)
        die.press([0, 0, 0.019], [0.221, 0.067, 0.006], 0.017, BRIGHTWORK, "A9B6B7", 0.002)
    rod([0.445, 0.865, 0.49], [0.445, 1.26, 0.116], 0.028, PRESSED, SOOT, 12)
    with tr([0.445, 1.256, 0.112], RX(0.65)):
        die.bead(0.193, 0, 0.014, PHENOLIC, "634636", 53, 9)
        die.bead(0.14, -0.024, 0.0044, BRIGHTWORK, NICKEL, 41, 6)
        for j in range(3):
            with tr(O, RZ(j * tau / 3 - 0.5)):
                die.press([0, 0.101, 0.002], [0.027, 0.179, 0.014], 0.011, BRIGHTWORK, RIM, 0.005, 3)
                for y in (0.075, 0.091, 0.107):
                    drum(0.005, -0.006, 0.012, CAST, IRON, 8)
        drum(0.043, -0.027, 0.023, STEELWORK, IRON, 22)
        drum(0.036, -0.038, -0.014, BRIGHTWORK, NICKEL, 22)
        drum(0.028, -0.041, -0.021, PORCELAIN, BLUE, 18)
    with tr([0.441, 1.095, 0.292], RY(pi)):
        die.press(O, [0.398, 0.159, 0.059], 0.076, BRIGHTWORK, RIM, 0.023, 6)
        die.press([0, 0, 0.026], [0.38, 0.14, 0.026], 0.059, PHENOLIC, SEAL, 0.01, 6)
        for x in (-0.123, 0, 0.123):
            with tr([x, 0, 0.04]):
                drum(0.052, -0.014, 0.004, TINPLATE, CREAM, 22)
                die.bead(0.053, 0.002, 0.0031, BRIGHTWORK, RIM, 22, 6)
                rod([0, 0, 0.006], [0.03, 0.024, 0.006], 0.0023, PORCELAIN, "A32118", 6)


def _nose(paint, trim):
    # Horizontal stations across the hood. A shallow stamped crown follows
    # each side rib and falls into the nose above the marker lamps.
    u = np.r_[
        np.linspace(0, 0.241, 7),
        0.38,
        0.46,
        0.503,
        0.524,
        0.536,
        0.551,
        0.571,
        0.582,
        0.612,
        0.679,
        0.758,
        0.817,
        0.848,
        0.871,
        0.889,
        0.901,
        0.913,
        0.923,
        0.932,
        0.939,
        0.944,
        0.946,
        0.949,
    ]
    u = np.r_[-u[:0:-1], u]
    h = np.abs(u)
    rise = 0.051 * (1 - (h / 0.929) ** 2) - 0.026 * np.clip((h - 0.817) / 0.132, 0, 1) ** 2.4
    rise += 0.0081 * np.exp(-(((h - 0.534) / 0.026) ** 2)) + 0.0035 * np.exp(-(((h - 0.02) / 0.023) ** 2))
    edge = 0.001 + (h / 0.949) ** 23
    t = die.rail(
        [
            [0.663, 1.151],
            [0.761, 1.153],
            [1.281, 1.145],
            [1.789, 1.124],
            [2.116, 1.137],
            [2.302, 1.132],
            [2.399, 1.119],
            [2.441, 1.096],
            [2.462, 1.067],
            [2.457, 1.053],
            [2.447, 1.044],
            [2.425, 1.043],
        ],
        [3, 5, 6, 6, 5, 4, 4, 4, 2, 2, 2],
    )
    z, y = t.T
    # Keep both the front and lateral offsets monotone through the nose.
    down = np.clip((z - 2.117) / 0.335, 0.0, 1.0)
    zz = z[:, None] - 0.047 * down[:, None] ** 2 * (h / 0.95) ** 7
    sidez = np.maximum.accumulate(zz[:, -1])
    inset = 0.116 * (np.maximum(0, (sidez - 2.215)) / 0.202) ** 2.41
    xx = u * ((0.939 - inset) / 0.949)[:, None]
    drop = np.clip((sidez - 1.89) / 0.485, 0.0, 1.0)
    joint = 1.101 - 0.067 * drop**2 * (3.0 - 2 * drop)
    factor = np.clip((y - 1.045) / 0.072, 0.0, 1.0)
    center = y[:, None] + rise * factor[:, None]
    # Let the rolled nose turn back in Z, keeping the side stamp tucked
    # underneath it. Preserve the derivative on the final vertical section.
    lip = joint + 0.635 * np.minimum(0.0, y - 1.092)
    yy = center * (1.0 - edge * 0.94) + lip[:, None] * edge * 0.94
    die.skin(coord(xx, yy, zz), LACQUER, paint, flip=True)
    for k in (0, -1):
        side = coord(xx[:, k], yy[:, k], zz[:, k])
        tab = side.copy()
        tab[:, 1] -= 0.024 * np.clip((y - 1.071) / 0.043, 0, 1)
        tab[:, 0] *= 0.952
        die.skin([side, tab], LACQUER, tint(paint, 0.6), flip=k == 0)
    # Centre nose and the dark recess behind the louvres.
    die.press([0, 0.694, 2.369], [1.784, 0.724, 0.172], 0.102, LACQUER, paint, 0.07, 10)
    die.press([0, 0.749, 2.44], [1.71, 0.443, 0.078], 0.119, VULCANIZED, SEAL, 0.036, 10)
    die.press([0, 0.75, 2.467], [1.669, 0.394, 0.071], 0.127, PORCELAIN, trim, 0.027, 9)
    die.draw(
        [0, 0.75, 2.499],
        [1.687, 0.417],
        0.13,
        [
            (0.008, -0.034),
            (0.003, -0.024),
            (0.003, -0.001),
            (0.006, 0.008),
            (0.014, 0.013),
            (0.025, 0.01),
            (0.029, 0.002),
            (0.03, -0.014),
            (0.008, -0.034),
        ],
        BRIGHTWORK,
        NICKEL,
        9,
        4,
    )
    die.press([0, 0.748, 2.502], [1.098, 0.298, 0.012], 0.041, CAST, BLACK, 0.005, 7)
    for x in np.linspace(-0.515, 0.515, 29):
        die.press([x, 0.744, 2.512], [0.008, 0.263, 0.014], 0.0035, STEELWORK, "413C38", 0.003, 2)
    for y in np.linspace(0.636, 0.855, 6):
        with tr([0, y, 2.518], RX(0.154)):
            die.press(O, [1.091, 0.02, 0.026], 0.009, BRIGHTWORK, RIM, 0.007, 4)
            die.press([0, 0.003, 0.012], [1.081, 0.006, 0.003], 0.0021, BRIGHTWORK, NICKEL, 0.001, 2)
    for s in (-1, 1):
        with tr([s * 0.694, 0.768, 2.492]):
            drum(0.137, 0.001, 0.012, VULCANIZED, SEAL, 44)
            die.spin(
                [
                    (0.129, 0.002),
                    (0.135, 0.011),
                    (0.135, 0.022),
                    (0.132, 0.031),
                    (0.126, 0.038),
                    (0.119, 0.041),
                    (0.113, 0.037),
                    (0.112, 0.032),
                    (0.108, 0.029),
                    (0.109, 0.015),
                    (0.129, 0.002),
                ],
                BRIGHTWORK,
                NICKEL,
                56,
            )
            drum(0.11, 0.014, 0.032, LIGHT, "FFEAB1", 44)
            ball([0, 0, 0.03], [0.104, 0.104, 0.014], HOT, "FFE9B3", 28, 9)
            # Faceted sealed-beam glass. Ribs follow the cap, not a flat card.
            for x in np.linspace(-0.096, 0.096, 14):
                a = np.linspace(-0.94, 0.94, 7)
                y = a * sqrt(0.0107 - x * x)
                z = 0.03 + 0.0145 * np.sqrt(np.maximum(0, 1 - (y * y + x * x) / 0.010816))
                tube(coord(x, y, z), 0.0014, LIGHT, "F2C582", 4, up=X)
            die.bead(0.105, 0.034, 0.003, BRIGHTWORK, RIM, 39)
            for theta in radial(3, pi / 2):
                with tr(O, theta):
                    pin([0, 0.125, 0.039], 0.0042, ZINC, "8B8D88")
        with tr([s * 0.702, 1.002, 2.449]):
            die.press(O, [0.233, 0.074, 0.035], 0.033, BRIGHTWORK, NICKEL, 0.015, 8)
            die.press([0, 0, 0.014], [0.209, 0.057, 0.013], 0.027, VULCANIZED, SOOT, 0.005)
            die.press([0, 0, 0.021], [0.167, 0.036, 0.012], 0.017, LIGHT, "FFA035", 0.005)
            for x in np.linspace(-0.071, 0.071, 17):
                rod([x, -0.013, 0.027], [x, 0.013, 0.027], 0.0012, PORCELAIN, "BD521B", 5)
    die.press([0, 0.749, 2.535], [0.14, 0.093, 0.019], 0.031, BRIGHTWORK, NICKEL, 0.008)
    die.press([0, 0.749, 2.544], [0.126, 0.079, 0.011], 0.024, PORCELAIN, BLUE, 0.004)
    for j in range(3):
        die.press(
            [0, 0.749 + 0.018 * (j - 1), 2.551],
            [0.083 - 0.018 * abs(j - 1), 0.01, 0.006],
            0.004,
            BRASS,
            "F6D796",
            0.002,
            3,
        )
    with tr([0, 0.039, 2.551]):
        _bumper(True)
    # Cowl louvres, aerial ferrule and tapered whip.
    for s in (-1, 1):
        for i in range(19):
            x = s * (0.096 + 0.022 * i)
            with tr([x, 1.207 - 0.056 * x * x, 0.809], RZ(-0.112 * x)):
                die.press(O, [0.012, 0.003, 0.08], 0.0013, CAST, SOOT, 0.001, 2)
    with tr([-0.861, 1.135, 0.91], RX(-0.138) @ RZ(0.034)):
        with tr(O, RX(-pi / 2)):
            drum(0.022, -0.021, 0.009, VULCANIZED, SEAL, 16)
            drum(0.017, 0.007, 0.026, BRIGHTWORK, RIM, 16)
        rod([0, 0.016, 0], [0, 0.656, 0], [0.0036, 0.0017], BRIGHTWORK, NICKEL, 7)
        ball([0, 0.656, 0], 0.0045, BRIGHTWORK, RIM, 7)


def pickup(paint, trim):
    _frame()
    _bed(paint)
    for s in (-1, 1):
        _side(-2.542, -0.823, s, paint, trim, REAR)
        _side(0.686, 2.418, s, paint, trim, FRONT)
        _door(paint, trim, s)
    _nose(paint, trim)
    _cabin(paint, trim)


def _lugs(n, r0, r1, contact, shoulder, offset, c):
    """Staggered chevrons. Even the shoulder blocks follow the contact circle."""
    # The eight corner stations are local pitch and axial fractions. The
    # bevel is a second, smaller footprint. Make all pitches in one batch.
    outline = np.array(
        [
            [-0.31, -0.42],
            [0.32, -0.42],
            [0.414, -0.29],
            [0.414, 0.27],
            [0.307, 0.415],
            [-0.317, 0.415],
            [-0.416, 0.27],
            [-0.416, -0.275],
            [-0.31, -0.42],
        ]
    )
    pitches = np.arange(n)[:, None]
    width = r1 - r0
    z0 = (r1 + r0) * 0.5

    def grid_ring(k, rise):
        u, v = k * outline.T
        z = z0 + v * width
        skew = (np.sign(z0) or 1.0) * (0.315 + 0.045 * np.sin(pitches * 2.07))
        a = tau * (pitches + offset + u + v * skew) / n
        t = np.abs(z) / 0.088
        rad = contact - shoulder * t**2 - 0.0074 * t**7 + rise
        return coord(rad * np.cos(a), rad * np.sin(a), z)

    a = grid_ring(1.0, -0.013)
    b = grid_ring(0.987, -0.0017)
    d = grid_ring(0.891, 0.0)
    # Local tangent/axial frame has outward radial normal. The root is
    # buried in the carcass. The tread top is closed with a radial fan.
    shell = np.stack([a, b, d], axis=1)
    around = np.roll(shell[:, :, :-1], -1, axis=2) - np.roll(shell[:, :, :-1], 1, axis=2)
    normal = unit(np.cross(around, np.gradient(shell[:, :, :-1], axis=1)))
    normal = np.concatenate([normal, normal[:, :, :1]], axis=2)
    base = np.arange(n)[:, None, None] * 27
    faces = quads(9, 3)[None] + base
    emit(shell, faces, normal, VULCANIZED, c, shell[:, :, :, :2])
    center = grid_ring(0.0, 0.0)[:, :1]
    faces = np.array([[j, j + 1, 9] for j in range(8)])[None] + np.arange(n)[:, None, None] * 10
    p = np.concatenate([d, center], axis=1)
    s = p[:, :, 2] / 0.088
    nn = unit(
        coord(
            p[:, :, 0] / contact,
            p[:, :, 1] / contact,
            (2 * shoulder * s + 0.0518 * s**6 * np.sign(s)) / 0.088,
        )
    )
    emit(p, faces, nn, VULCANIZED, c, p[:, :, :2])


def _casing(drive):
    n = 100 if drive else 56
    dark = "252727"
    side = [
        (0.201, 0.079),
        (0.208, 0.091),
        (0.216, 0.094),
        (0.222, 0.098),
        (0.23, 0.101),
        (0.242, 0.104),
        (0.265, 0.108),
        (0.283, 0.1095),
        (0.301, 0.109),
        (0.315, 0.1065),
        (0.33, 0.102),
        (0.345, 0.096),
        (0.352, 0.09),
        (0.356, 0.082),
        (0.358, 0.065),
        (0.36, 0.039),
        (0.361, 0.021),
    ]
    carcass = [(r, -z) for r, z in side] + [(0.361, 0)] + side[::-1] + [(0.201, -0.079)]
    die.spin(carcass, VULCANIZED, dark, n)
    for k in (1,) if drive else (1, -1):
        with tr(O, RY((1 - k) * pi / 2)):
            for r, z, b in [
                (0.227, 0.1, 0.0018),
                (0.232, 0.102, 0.0012),
                (0.264, 0.108, 0.0014),
                (0.269, 0.1083, 0.0013),
                (0.309, 0.1079, 0.0019),
                (0.316, 0.106, 0.0009),
                (0.334, 0.1006, 0.0014),
            ]:
                die.bead(r, z, b, VULCANIZED, "343534", n, 5)
            if drive:
                # The whitewall strip stands just proud of the sidewall and
                # is tapered into the moulded retaining ribs at both edges.
                die.spin(
                    [
                        (0.26, 0.1072),
                        (0.259, 0.1086),
                        (0.256, 0.1084),
                        (0.241, 0.1059),
                        (0.239, 0.1044),
                        (0.238, 0.102),
                    ],
                    VULCANIZED,
                    "D3C7A7",
                    n,
                )
                for angle, txt, size, ink in [
                    (pi / 2, "6.70 - 15", 0.022, "969382"),
                    (pi * 1.5, "ALL WEATHER", 0.023, "AAA492"),
                    (pi, "4 PLY", 0.013, "706F64"),
                    (0, "SAFETY", 0.013, "706F64"),
                ]:
                    for i, ch in enumerate(txt):
                        t = angle + (0.5 * (len(txt) - 1) - i) * size * 2.763
                        stamp([0.288 * cos(t), 0.288 * sin(t), 0.1101], ch, size, ink, 0.741, t - pi / 2)
                for i in range(100):
                    if i % 25 in (9, 10, 11, 12, 13, 14, 15, 16):
                        continue
                    with tr(O, RZ(tau * i / 100)):
                        rod([0.317, -0.005, 0.106], [0.333, 0.004, 0.101], 0.0011, VULCANIZED, "444540", 4)
            else:
                die.bead(0.246, 0.105, 0.0018, VULCANIZED, SOOT, n, 5)
                for y in (-1, 1):
                    for i, ch in enumerate("HIGHWAY"):
                        t = pi * y * 0.5 + (0.5 * 6 - i) * 0.062
                        stamp([0.29 * cos(t), 0.29 * sin(t), 0.1103], ch, 0.022, "605F54", 0.72, t - pi / 2)
    steps = 59 if drive else 44
    for j in range(5 if drive else 4):
        w = 0.18 / (5 if drive else 4)
        _lugs(steps, -0.09 + w * j, -0.09 + w * (j + 1), 0.37, 0.0051, (0, 0.47, 0.2, 0.7, 0.431)[j], dark)


def tyres(count, upright):
    mesh = template(_casing, False)
    if upright:
        with tr([0, 0.37, 0], RZ(rr(0, tau))):
            world.reuse(mesh)
    else:
        for i in range(count):
            with tr(
                [rr(-0.035, 0.035), 0.111 + i * 0.222, rr(-0.029, 0.029)], RY(rr(0, tau)) @ RX(-pi / 2)
            ):
                world.reuse(mesh)


def _windows(rim):
    """An annular disc with ten actual swaged ventilation apertures.

    Map one rectangular cell to polar space. The outside edges coincide with
    the adjacent swages and concentric rim rings. No pasted black ovals.
    """
    sides = 10
    pitch = tau / sides
    u, v = np.array(
        [
            [1, -1],
            [1, -0.5],
            [1, 0],
            [1, 0.5],
            [1, 1],
            [0.5, 1],
            [0, 1],
            [-0.5, 1],
            [-1, 1],
            [-1, 0.5],
            [-1, 0],
            [-1, -0.5],
            [-1, -1],
            [-0.5, -1],
            [0, -1],
            [0.5, -1],
            [1, -1],
        ]
    ).T
    # The outer boundary spans a complete wheel sector, then rounds into a
    # drawn-through oval. There is a second return at its inside edge.
    grid = []
    for a, b, shape, depth in [
        (1.0, 1.0, 0.0, 0.0),
        (0.937, 0.84, 0.57, 0.0002),
        (0.789, 0.69, 1.0, 0.0018),
        (0.728, 0.647, 1.0, 0.003),
        (0.653, 0.608, 1.0, 0.0026),
        (0.601, 0.561, 1.0, 0.0004),
        (0.585, 0.543, 1.0, -0.0034),
        (0.595, 0.551, 1.0, -0.013),
    ]:
        k = np.arctan2(v, u)
        r = 0.154 + 0.019 * a * (u * (1 - shape) + np.cos(k) * shape)
        t = 0.5 * pitch * b * (v * (1 - shape) + np.sin(k) * shape)
        z = 0.09 - (r - 0.154) * 0.6947 + depth
        grid.append(coord(r * np.cos(t), r * np.sin(t), z))
    for rot in radial(sides):
        with tr(O, rot):
            die.skin(grid, LACQUER, rim, loop=True)
            tube(grid[3], 0.0016, BRIGHTWORK, NICKEL, 6, up=Z)


def _wheel(rim, caps):
    _casing(True)
    drum(0.198, -0.094, 0.036, CAST, "353532", 46)
    die.spin(
        [
            (0.185, -0.076),
            (0.199, -0.089),
            (0.215, -0.089),
            (0.218, -0.079),
            (0.205, -0.068),
            (0.2, -0.019),
            (0.2, 0.046),
            (0.211, 0.075),
            (0.221, 0.089),
            (0.222, 0.098),
            (0.221, 0.103),
            (0.216, 0.106),
            (0.209, 0.106),
            (0.203, 0.103),
            (0.198, 0.096),
            (0.195, 0.086),
            (0.191, 0.081),
            (0.182, 0.077),
            (0.171, 0.076),
            (0.168, 0.065),
        ],
        LACQUER,
        rim,
        100,
    )
    _windows(rim)
    die.spin(
        [
            (0.136, 0.082),
            (0.136, 0.1),
            (0.134, 0.105),
            (0.131, 0.107),
            (0.125, 0.107),
            (0.12, 0.106),
            (0.109, 0.099),
            (0.102, 0.097),
            (0.086, 0.098),
            (0.079, 0.094),
            (0.073, 0.086),
            (0.066, 0.082),
            (0.025, 0.081),
        ],
        LACQUER,
        rim,
        80,
    )
    for rad, z, w, k, c in [
        (0.212, 0.106, 0.0046, BRIGHTWORK, NICKEL),
        (0.205, 0.104, 0.0014, BRIGHTWORK, NICKEL),
        (0.182, 0.077, 0.0013, ZINC, "787A75"),
        (0.128, 0.107, 0.0028, BRIGHTWORK, NICKEL),
        (0.113, 0.102, 0.0015, BRIGHTWORK, RIM),
    ]:
        die.bead(rad, z, w, k, c, 84, 6)
    for rot in radial(6, 0.12):
        with tr([0, 0, 0.097], rot):
            with tr([0.096, 0, 0]):
                drum(0.0158, -0.012, 0.003, STEELWORK, "5B5B4E", 16)
                drum(0.0126, 0.002, 0.023, BRIGHTWORK, RIM, 6)
                die.spin(
                    [(0.012, 0.022), (0.01, 0.025), (0.007, 0.026), (0.006, 0.026)], BRIGHTWORK, NICKEL, 12
                )
                drum(0.006, 0.023, 0.027, CAST, "827969", 8)
    drum(0.062, 0.076, 0.102, PRESSED, SOOT, 28)
    if caps:
        die.spin(
            [
                (0.072, 0.093),
                (0.079, 0.102),
                (0.08, 0.111),
                (0.078, 0.118),
                (0.074, 0.123),
                (0.066, 0.13),
                (0.054, 0.136),
                (0.041, 0.14),
                (0.034, 0.141),
                (0.021, 0.141),
            ],
            BRIGHTWORK,
            "DADFD9",
            68,
        )
        die.bead(0.08, 0.11, 0.0027, BRIGHTWORK, RIM, 58, 5)
        die.bead(0.073, 0.124, 0.0015, BRIGHTWORK, RIM, 61, 6)
        drum(0.036, 0.131, 0.142, PORCELAIN, BLUE, 41)
        die.bead(0.035, 0.142, 0.0021, BRIGHTWORK, NICKEL, 47, 5)
        for i in range(3):
            with tr([0.011 * (i - 1), 0, 0.143], RZ(-0.298)):
                die.press(
                    O, [0.005, 0.041 - 0.009 * abs(i - 1), 0.002], 0.002, BRIGHTWORK, NICKEL, 0.0009, 3
                )
    else:
        drum(0.036, 0.099, 0.132, ZINC, IRON, 22)
        drum(0.018, 0.125, 0.141, STEELWORK, "715035", 6)
    with tr([0.179, 0, 0.077], RY(-0.311)):
        drum(0.0055, -0.002, 0.027, VULCANIZED, SOOT, 11)
        drum(0.0048, 0.025, 0.034, BRASS, "AD8F43", 6)
        die.bead(0.005, 0.032, 0.0012, BRIGHTWORK, RIM, 10, 5)


def axle(rim, caps):
    rod([-0.806, 0, 0], [0.806, 0, 0], 0.052, STEELWORK, "3A3730", 16, caps=True)
    ball(O, [0.211, 0.131, 0.137], CAST, "393B35", 18)
    mesh = template(_wheel, rim, caps)
    for s in (-1, 1):
        with tr([s * 0.809, 0, 0], RY(s * pi / 2)):
            world.reuse(mesh)
