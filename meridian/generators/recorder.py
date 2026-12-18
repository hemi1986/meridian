"""A fictional broadcast recorder. Metres, +Z toward the operator, +Y up."""

from .hardware import *

CHARCOAL = "202226"
BLACK = "090b0e"
INK_BLACK = "141012"
BRASS = "c99d69"
ORANGE = "ec572c"
IVORY = "e3ded0"
ALUMINIUM = "c8c8c4"
FACE = "9fa4a4"
SLATE = "303739"
METER_PAPER = "ffc572"
HUB = 0.139
HEIGHT = 0.359
AXIS = 0.033
POINTER = 0.132
PITCH = 0.050


def bearings(p, r=0.0031):
    """Countersunk slotted screw with a millimetre-scale shadow line."""
    with tr(p, RZ(rr(0, pi))):
        drum(r * 1.14, -0.00075, 0.00042, TITANIUM, CHARCOAL, 16)
        drum(r, 0.00042, 0.00099, BRUSH, FACE, 16)
        box(Z * 0.001, [r * 1.56, r * 0.212, 0.00015], FELT, BLACK)


def triangle(p, w, h, c=IVORY):
    with tr(p):
        poly([(-w, -h), (w, 0), (-w, h)], 0, 0.00013, PAINT, c)


def points(r, start=0, end=tau, n=128):
    angles = np.linspace(start, end, n, endpoint=end - start < tau - 0.0001)
    return r * np.array([np.cos(angles), np.sin(angles)]).T


def flange_plate(outer, holes, z, depth, finish):
    """Pierced aluminium, including a dark cut face around every window."""
    curves = [outer] + holes
    pts = np.concatenate(curves)
    ends = np.cumsum([len(x) for x in curves], dtype=np.uint32)
    tri = mapbox_earcut.triangulate_float64(pts.astype("d"), ends).reshape(-1, 3).astype("i")
    for front in (True, False):
        vs = np.c_[pts, np.full(len(pts), z if front else z - depth)]
        emit(vs, tri if front else tri[:, ::-1], Z if front else -Z, BRUSH, finish, pts)
    for curve in curves:
        a = np.c_[curve, np.full(len(curve), z)]
        b = np.roll(a, -1, axis=0)
        v = np.stack([a - depth * Z, b - depth * Z, a, b], axis=1)
        n = unit(np.cross(b - a, Z))
        uv = (
            griduv(2, 2).reshape(1, 4, 2)
            * np.stack([np.linalg.norm(b - a, axis=1), np.full(len(a), depth)], axis=-1)[:, None, :]
        )
        f = quads(2, 2)[None, :, :] + 4 * np.arange(len(a))[:, None, None]
        emit(v, f, np.broadcast_to(n[:, None, :], v.shape), CHROME, FACE, uv)
        # A slender rolled edge catches a line of the softbox.
        tube(np.vstack([a, a[0]]), 0.00042, BRUSH, finish, 6, up=Z)


def reel(pack=0.093, finish="c7c9c7", tape="43281f", stripes="b63a24"):
    """Nominal 10.5-inch reel. Three tapered radial windows and a 1/4-inch tape pack."""
    drum(pack, -0.00318, 0.00318, OXIDE, tape, 184)
    drum(0.051, -0.0056, 0.0056, ALLOY, BLACK, 112)
    outside = points(0.13335, n=200)
    window = np.concatenate([points(0.114, -0.684, 0.684, 19), points(0.052, 0.497, -0.497, 9)])
    # Cut the corners of each tapered radial window.
    for factor in (0.279, 0.24, 0.25):
        future = np.roll(window, -1, axis=0)
        window = np.stack(
            [window * (1 - factor) + future * factor, window * factor + future * (1 - factor)], axis=1
        ).reshape(-1, 2)
    holes = []
    for rot in radial(3, pi / 2):
        holes.append((window @ rot[:2, :2].T)[::-1])
    for z in (-0.0056, 0.0076):
        flange_plate(outside, holes, z, 0.0018, finish)
    # Hairline circles in the visible tape pack.
    for i, offset in enumerate(np.linspace(0.052, pack - 0.0005, 23)):
        torus(offset, 0.00319, 0.000112, OXIDE, pick(["30221b", "655043", "211913"]), 128, 4)
    for r in (0.047, 0.1211, 0.1299):
        torus(r, 0.0076, 0.00038, STEEL, LEAD, 192, 6)
    for i, rot in enumerate(radial(3, pi / 3)):
        with tr(O, rot):
            bearings([0, 0.045, 0.0077], 0.00233)
            if i == 0:
                stamp([0, 0.091, 0.00791], "M E R I D I A N", 0.00685, CHARCOAL, 0.59, 0)
                stamp([0, 0.081, 0.00792], "HIGH OUTPUT    /    26", 0.0031, SLATE, 0.64)
                box([0, 0.102, 0.008], [0.049, 0.0024, 0.00032], PAINT, stripes)
            elif i == 1:
                for j in range(13):
                    y = 0.061 + j * 0.00465
                    major = j % 3 == 0
                    box([0, y, 0.00788], [0.017 if major else 0.009, 0.00076, 0.00021], PAINT, CHARCOAL)
                    if major:
                        stamp([0.013, y, 0.00795], str(3 + j // 3), 0.0037, CHARCOAL)
            else:
                for j in (-1, 0, 1):
                    box(
                        [j * 0.007, 0.092, 0.008],
                        [0.005, 0.047, 0.00036],
                        PAINT,
                        stripes if j == 0 else SLATE,
                    )
        with tr(O, rot @ RZ(pi / 3)):
            # Marks around the retaining rim.
            for j in range(-4, 5):
                with tr(O, RZ(j * 0.019)):
                    box(
                        [0, 0.1253, 0.00796],
                        [0.00063, 0.00577 if j % 4 == 0 else 0.00297, 0.00034],
                        PAINT,
                        CHARCOAL,
                    )
    drum(0.0398, 0.0068, 0.012, ALLOY, CHARCOAL, 90)
    drum(0.0359, 0.011, 0.0158, CHROME, ALUMINIUM, 84)
    drum(0.0327, 0.0156, 0.0202, BRUSH, CHARCOAL, 84)
    for i, rot in enumerate(radial(3)):
        with tr(O, rot):
            casing([0, 0.03, 0.021], [0.014, 0.016, 0.009], ALLOY, SLATE, 0.003, 0.00071)
            box([0, 0.032, 0.0258], [0.007, 0.0017, 0.00067], PAINT, IVORY)
            bearings([0, 0.024, 0.021], 0.0017)
    for r in (0.015, 0.021, 0.027):
        torus(r, 0.0204, 0.00047, CHROME, ALUMINIUM, 72)
    drum(0.0153, 0.02, 0.0262, BRUSH, FACE, 60)
    drum(0.0064, 0.0256, 0.0282, TITANIUM, BLACK, 40)
    drum(0.0037, 0.0281, 0.0288, CHROME, IVORY, 28)


def tangent(a, b):
    """Outer common tangent following counter-clockwise travel."""
    p, r = a
    q, s = b
    ray = q - p
    length = np.linalg.norm(ray)
    e = (r - s) / length
    t = ray / length
    n = t * e + V(t[1], -t[0], 0) * sqrt(1 - e * e)
    return p + r * n, q + s * n


def thread(left, right):
    guides = [
        (V(-HUB, HEIGHT, AXIS), left),
        (V(-0.241, 0.222, AXIS), 0.0123),
        (V(-0.146, 0.182, AXIS), 0.0108),
        (V(0.146, 0.182, AXIS), 0.0108),
        (V(0.241, 0.222, AXIS), 0.0123),
        (V(HUB, HEIGHT, AXIS), right),
    ]
    edges = [tangent(a, b) for a, b in zip(guides, guides[1:])]
    # The guide wraps and straight runs form one continuous ribbon.
    path = [edges[0][0]]
    for j, (pivot, r) in enumerate(guides[1:-1]):
        a, b = edges[j][1] - pivot, edges[j + 1][0] - pivot
        a0 = atan2(a[1], a[0])
        a1 = atan2(b[1], b[0])
        if a1 < a0:
            a1 += tau
        path.extend([pivot + V(r * cos(t), r * sin(t), 0) for t in np.linspace(a0, a1, 22)])
        with tr(pivot):
            drum(0.007, -0.036, 0.009, CHROME, SILVER, 36)
            drum(r - 0.00015, -0.00342, 0.00342, FELT, BLACK, 44)
            for z in (-0.0044, 0.0044):
                drum(r + 0.002, z - 0.00092, z + 0.00092, CHROME, FACE, 44)
            drum(0.0082, 0.0055, 0.009, BRUSH, ALUMINIUM, 36)
            bearings([0, 0, 0.009], 0.002)
    path.append(edges[-1][1])
    g = np.asarray(path)
    grid(np.stack([g - 0.003175 * Z, g + 0.003175 * Z]), FIBRE, "321c15")
    for s in (-1, 1):
        tube(g + s * 0.003175 * Z, 0.000126, BRUSH, "6f4130", 4, up=Z)
    for x in (-0.188, 0.192):
        with tr([x, 0.189, 0.013], RZ(0.37 if x < 0 else -0.37)):
            casing(O, [0.072, 0.009, 0.007], BRUSH, FACE, 0.004, 0.0012)
            bearings([0, 0, 0.0036])


def meter(x, channel):
    """Warm backlit VU dial. Needle is a separate, pivoted part."""
    with tr([x, 0.104, 0.003]):
        casing(O, [0.097, 0.068, 0.015], ALLOY, BLACK, 0.005, 0.0019)
        casing(Z * 0.008, [0.092, 0.062, 0.007], BRUSH, SLATE, 0.004, 0.0012)
        sheet(Z * 0.0122, 0.086, 0.055, METER, METER_PAPER, uv=(0, 0, 1, 1))
        pivot = V(0, -0.021, 0.0133)
        for i in range(-23, 24):
            angle = -i * 0.0296
            with tr(pivot, RZ(angle)):
                major = i % 5 == 0
                hi = 0.0418 if major else 0.0406
                col = "c3301e" if i >= 12 else INK_BLACK
                box(
                    [0, hi, 0],
                    [0.00055 if major else 0.00032, 0.006 if major else 0.003, 0.00009],
                    FELT,
                    col,
                )
                box([0, 0.03781, 0], [0.00127, 0.00058, 0.00008], FELT, col)
                if i >= 12:
                    box([0, 0.0359, 0], [0.00119, 0.00163, 0.000081], PAINT, col)
                if major:
                    k = (i + 20) // 5
                    stamp(
                        [0, 0.046, 0.0001],
                        ["-20", "-10", "-7", "-5", "-3", "-1", "0", "+1", "+3"][k],
                        0.00333,
                        col,
                        0.739,
                    )
        stamp([0, -0.002, 0.013], "VU", 0.008, INK_BLACK)
        stamp([0, -0.009, 0.013], "LEVEL    " + channel, 0.00277, INK_BLACK)
        for i in (-1, 1):
            bearings([i * 0.043, -0.027, 0.012], 0.00142)
        casing([0, -0.025, 0.018], [0.038, 0.0138, 0.005], PAINT, CHARCOAL, 0.003, 0.0006)
        bearings([0, -0.024, 0.0207], 0.00214)


def needle():
    poly([(-0.00087, 0), (-0.00031, 0.042), (0.00031, 0.042), (0.00087, 0)], 0, 0.00045, FELT, BLACK)
    drum(0.003, -0.00063, 0.00052, CHROME, SLATE, 16)


def dial(p, r, code, turn):
    """Grooved cap with a recessed index, knurled sides and silk screen."""
    with tr(p):
        drum(r * 1.094, -0.001, 0.0023, ALLOY, BLACK, 52)
        drum(r, 0.002, 0.0037, CHROME, IVORY, 52)
        drum(r * 0.932, 0.0037, 0.021, ALLOY, SLATE, 64)
        with tr(O, RZ(turn)):
            for a in radial(44):
                with tr(O, a):
                    box([0, r * 0.91, 0.012], [r * 0.06, r * 0.084, 0.012], BRUSH, FACE)
            drum(r * 0.919, 0.020, 0.0231, CHROME, FACE, 64)
            drum(r * 0.814, 0.023, 0.0241, BRUSH, ALUMINIUM, 60)
            torus(r * 0.764, 0.0241, 0.00023, STEEL, SILVER, 58)
            box([0, r * 0.653, 0.02437], [0.00107, r * 0.553, 0.00044], PAINT, CHARCOAL)
        for k in range(-10, 11):
            with tr(Z * 0.001, RZ(k * pi / 13.0)):
                major = k % 2 == 0
                box([0, r + 0.0043, 0], [0.00054, 0.0034 if major else 0.00192, 0.00017], PAINT, IVORY)
                if major:
                    stamp([0, r + 0.009, 0.0001], str((10 - k) // 2), 0.0031, IVORY, 0.723)
        stamp([0, -r - 0.012, 0.0012], code, 0.0047, IVORY, 0.78)


def transport():
    for i, desc in enumerate(["REW", "FWD", "STOP", "PLAY", "REC"]):
        with tr([0.032 * (i - 2), 0.041, 0.006]):
            casing(O, [0.0312, 0.028, 0.011], ALLOY, BLACK, 0.0014, 0.00063)
            press = 0.0039 if i == 3 else 0.0091
            color = ORANGE if i == 4 else pick([FACE, ALUMINIUM])
            casing([0, 0, press], [0.0286, 0.0247, 0.012], BRUSH, color, 0.002, 0.00121)
            top = 0.00631 + press
            if i == 3:
                triangle([0, 0, top], 0.0042, 0.00494, CHARCOAL)
            if i == 2:
                box([0, 0, top], [0.0061, 0.0061, 0.00019], PAINT, CHARCOAL)
            if i == 4:
                with tr([0, 0, top]):
                    drum(0.00357, 0, 0.00013, FELT, IVORY, 24)
            if i < 2:
                with tr([0, 0, top], RZ(pi if i == 0 else 0)):
                    for j in [-1, 1]:
                        triangle(X * (j * 0.00329), 0.0029, 0.00348, SLATE)
            stamp([0, 0.020, -0.004], desc, 0.00369, IVORY, 0.73)
            box(
                [0, -0.015, 0.002],
                [0.014, 0.00142, 0.001],
                LIGHT if i == 3 else FELT,
                "68ec96" if i == 3 else BLACK,
            )


def deck(left=0.093, right=0.071, wood="784226", paint="424e4c", stripe="c8432a"):
    # Footprint 59 x 25 cm. The two hubs and needles are explicit anchors.
    for x in (-0.211, 0.211):
        for z in (-0.184, -0.039):
            rod([x, 0, z], [x, 0.015, z], 0.021, FELT, BLACK, 28, caps=True)
    box([0, 0.262, -0.12], [0.554, 0.5, 0.228], ALLOY, CHARCOAL)
    for sign in (-1, 1):
        with tr([sign * 0.284, 0.262, -0.118]):
            casing(O, [0.020, 0.5, 0.246], WALNUT, wood, 0.005, 0.00247)
            for y in (-0.19, 0.19):
                bearings([0, y, 0.123], 0.0032)
        box([sign * 0.269, 0.261, -0.0009], [0.005, 0.489, 0.006], CHROME, ALUMINIUM)
    casing([0, 0.335, -0.004], [0.536, 0.351, 0.008], BRUSH, paint, 0.008, 0.0013)
    casing([0, 0.085, -0.004], [0.536, 0.144, 0.008], BRUSH, "3b3e40", 0.008, 0.0013)
    finish_details()
    box([0, 0.155, 0.001], [0.532, 0.002, 0.003], BRUSH, ALUMINIUM)
    for x in (-0.258, 0, 0.258):
        for y in (0.502, 0.147, 0.165, 0.025):
            bearings([x, y, 0.00021], 0.0026)
    for x in (-0.139, 0.139):
        with tr([x, HEIGHT, 0]):
            drum(0.108, -0.0003, 0.006, ALLOY, BLACK, 104)
            drum(0.059, 0.004, 0.014, CHROME, ALUMINIUM, 84)
            drum(0.041, 0.011, 0.035, FELT, CHARCOAL, 72)
            torus(0.1, 0.0061, 0.00084, BRUSH, FACE, 88, 6)
    # Head block. The tape passes behind its removable front shield.
    casing([0, 0.193, 0.018], [0.235, 0.06, 0.035], ALLOY, BLACK, 0.008, 0.002)
    casing([0, 0.192, 0.0418], [0.226, 0.053, 0.009], BRUSH, ALUMINIUM, 0.006, 0.0017)
    strip = 0.04639
    for s in (-1, 1):
        for y in (0.176, 0.209):
            bearings([0.102 * s, y, strip], 0.0023)
    stamp([-0.012, 0.198, 0.04668], "S T U D I O    M", 0.0108, CHARCOAL, 0.731)
    stamp([-0.012, 0.182, 0.04668], "2 TRACK    /    19 CM-S    /    STEREO", 0.00405, CHARCOAL, 0.67)
    for j in range(3):
        box([0.065 + j * 0.007, 0.193, 0.04665], [0.004, 0.028, 0.00045], PAINT, stripe)
    for y in np.linspace(0.241, 0.48, 34):
        box([0, y, 0.0007], [0.052, 0.0026, 0.001], FELT, BLACK)
        box([0, y - 0.0015, 0.0013], [0.051, 0.00047, 0.00063], BRUSH, FACE)
    thread(left, right)
    transport()
    for i, side in enumerate((-1, 1)):
        meter(side * PITCH, "L" if i == 0 else "R")
        dial(
            [side * 0.149, 0.090, 0.00027],
            0.027,
            "INPUT" if i == 0 else "OUTPUT",
            0.722 if i == 0 else -0.28,
        )
        dial(
            [side * 0.225, 0.104, 0.00027],
            0.0145,
            "BIAS" if i == 0 else "BALANCE",
            -0.232 if i == 0 else 0.119,
        )
        for j in (-1, 1):
            with tr([side * 0.229 + 0.016 * j, 0.044, 0]):
                drum(0.009, 0, 0.003, BRUSH, BLACK, 24)
                drum(0.0074, 0.003, 0.0067, CHROME, ALUMINIUM, 12)
                drum(0.0033, 0.0067, 0.007, FELT, BLACK, 24)
                stamp([0, -0.015, 0.001], "1" if j < 0 else "2", 0.0036, IVORY)
    # Top louvers, wood sides and a rear identification strip for reverse views.
    for s in (-1, 1):
        for i in range(-10, 11):
            box([s * 0.143, 0.5126, -0.114 + i * 0.007], [0.153, 0.0014, 0.0035], FELT, BLACK)
        for x in (-0.232, 0.232):
            with tr([x, 0.392, -0.235], RY(pi)):
                bearings(O, 0.003)
    with tr([0, 0.104, -0.235], RY(pi)):
        box(O, [0.164, 0.068, 0.004], BRUSH, FACE)
        stamp([0, 0.012, 0.00245], "STUDIO M  /  MR-26", 0.0082, CHARCOAL, 0.746)
        stamp([0, -0.012, 0.00245], "BROADCAST DIVISION   008-0291", 0.0051, CHARCOAL, 0.638)
    for j in range(19):
        box([0, 0.29 + j * 0.01, -0.236], [0.32, 0.004, 0.002], FELT, BLACK)


def booth(finish="61341f", felt="303331"):
    """Mixing room. A slatted absorber, wood surface, cable, booklets and patch rack."""
    box([0, -0.036, -0.1], [2.12, 0.0718, 1.31], WALNUT, finish)
    for i in range(-4, 5):
        box([0, -0.00033, -0.114 + i * 0.145], [2.122, 0.0006, 0.00091], FELT, BLACK)
    box([0, 0.438, -0.737], [3.6, 2.0, 0.054], FELT, felt)
    for i in range(-28, 29):
        w = 0.037 + rr(-0.002, 0.002)
        box([i * 0.059, 0.5, -0.69], [w, 2.0, 0.046], WALNUT, colorvar(finish, 0.26))
    for j in (-1, 1):
        with tr([j * 1.23, 0.33, -0.16], RY(-pi / 2 * j)):
            box(O, [2, 2.0, 0.05], FELT, felt)
        with tr([j * 0.538, 0.012, -0.193], RY(j * -0.22)):
            # Dark outboard signal chain behind the deck.
            box([0, 0.162, -0.152], [0.36, 0.346, 0.291], ALLOY, CHARCOAL)
            for k in range(5):
                with tr([0, 0.029 + k * 0.066, 0]):
                    casing(O, [0.363, 0.062, 0.032], BRUSH, pick([SLATE, CHARCOAL, "36322e"]), 0.003, 0.002)
                    for i in range(7):
                        with tr([-0.129 + 0.025 * i, 0.003, 0.014]):
                            drum(0.0098, 0, 0.018, ALLOY, BLACK, 36)
                            drum(0.0084, 0.018, 0.0189, BRUSH, FACE, 36)
                            with tr(Z * 0.019, RZ(rr(-1.2, 1.2))):
                                box([0, 0.005, 0], [0.001, 0.005, 0.0004], PAINT, BLACK)
                    for i in range(12):
                        for side in (-1, 1):
                            on = rr(0, 1) < 0.54
                            box(
                                [0.051 + i * 0.007, 0.006 * side, 0.016],
                                [0.004, 0.006, 0.003],
                                LIGHT if on else FELT,
                                ("ba6631" if k % 2 else "378367") if on else BLACK,
                            )
                    stamp([0.148, 0.002, 0.0165], "R0" + str(k), 0.008, FACE)
                    for side in (-1, 1):
                        bearings([side * 0.172, 0, 0.0165], 0.0028)
    for j in range(2):
        with tr([0.389 + j * 0.005, 0.0114 + 0.022 * j, 0.214], RY(0.17 - j * 0.13)):
            box(O, [0.186, 0.0216, 0.194], PAINT, ["b8ad91", SLATE, "96866e"][j])
            box([0, -0.0008, 0.097], [0.174, 0.013, 0.0007], PAINT, IVORY)
            stamp([0, -0.0003, 0.0975], "TAPE   /    M - 0" + str(8 - j), 0.0062, CHARCOAL, 0.67)
            with tr([0, 0.011, 0], RX(-pi / 2)):
                for i in range(6):
                    box([0, -0.061 + 0.009 * i, 0.00014], [0.136, 0.00083, 0.00024], PAINT, SLATE)
                stamp([0, 0.041, 0.00034], "M  26", 0.026, CHARCOAL, 0.79)
                box([0, 0.003, 0.00022], [0.186, 0.019, 0.00037], PAINT, ORANGE)
    for i in range(2):
        with tr([-0.373 - 0.098 * i, 0.004 + i * 0.002, 0.216], RY(-0.38 + i * 0.84)):
            rope(
                [
                    [-0.152, 0, -0.253],
                    [-0.171, 0, -0.113],
                    [-0.112, 0.003, 0.034],
                    [0.031, 0, 0.059],
                    [0.064, 0.003, -0.032],
                    [-0.044, 0.006, -0.086],
                    [-0.069, 0.008, 0.013],
                    [-0.008, 0.001, 0.114],
                    [0.172, 0.001, 0.147],
                ],
                0.0033,
                FELT,
                CHARCOAL if i == 0 else "64261b",
                10,
                8,
            )
            with tr([0.171, 0.002, 0.147], RY(1.48)):
                drum(0.0054, -0.014, 0.016, ALLOY, BLACK, 20)
                drum(0.0059, 0.016, 0.029, CHROME, FACE, 20)
                drum(0.00323, 0.029, 0.056, CHROME, ALUMINIUM, 24)
                for z in [0.043, 0.052]:
                    collar(0.00329, z, 0.00025, 0.0013, FELT, BLACK, 20)


def finish_details():
    """Mechanical counter, guides, independent meter bezels and toggle banks."""
    for side in (-1, 1):
        for x in (0.189, 0.109):
            box([side * x, 0.081, 0.00047], [0.00039, 0.095, 0.00021], PAINT, FACE)
        with tr([side * 0.149, 0.035, 0.001]):
            casing(O, [0.051, 0.023, 0.003], BRUSH, SLATE, 0.003, 0.0004)
            for x in (-0.014, 0, 0.014):
                with tr([x, 0.002, 0.001]):
                    drum(0.0044, 0, 0.0036, CHROME, FACE, 12)
                    drum(0.0024, 0.0036, 0.0039, FELT, BLACK, 16)
                    rod(
                        Z * 0.0037,
                        [0, 0.0056 * pick([-1, 1]), 0.013],
                        0.00135,
                        CHROME,
                        ALUMINIUM,
                        12,
                        caps=True,
                    )
            stamp([0, -0.006, 0.002], "I     II    III", 0.003, IVORY, 0.67)
            stamp([0, -0.015, 0.0003], "SELECT", 0.00348, IVORY, 0.791)
        with tr([side * 0.04999, 0.104, 0.0157]):
            for x in (-0.044, 0.044):
                box([x, 0, 0], [0.00159, 0.055, 0.0022], BRUSH, FACE)
            for y in (-0.028, 0.028):
                box([0, y, 0], [0.089, 0.00153, 0.0022], BRUSH, FACE)
        with tr([side * 0.255, 0.187, 0.001]):
            bearings(O)
        # Keep the lever behind the tape, with pivots at both ends.
        with tr([side * 0.188, 0.189, 0.013], RZ(-side * 0.37)):
            for x in (-0.031, 0.031):
                with tr([x, 0, 0.0035]):
                    drum(0.004, 0, 0.0036, CHROME, ALUMINIUM, 20)
                    bearings(Z * 0.004, 0.00164)
        with tr([side * 0.13, 0.196, 0.006]):
            for j in range(3):
                box([0, 0.0073 * j, 0.003], [0.017, 0.003, 0.017], BRUSH, SLATE)
    # Roller counter in the gap between the reels, including reset plunger.
    with tr([0, 0.263, 0.004]):
        casing(O, [0.058, 0.033, 0.014], BRUSH, SLATE, 0.002, 0.00062)
        casing(Z * 0.007, [0.053, 0.026, 0.004], CHROME, FACE, 0.004, 0.0004)
        casing(Z * 0.0096, [0.051, 0.024, 0.0021], ALLOY, BLACK, 0.00136, 0.00016)
        for j, c in enumerate("0248"):
            with tr([0.011 * (j - 1.5), 0, 0.01069]):
                box(O, [0.0102, 0.017, 0.00061], FELT, "1c1c19" if j < 3 else "7d3822")
                stamp(Z * 0.00043, c, 0.0114, IVORY, 0.767)
        stamp([0, 0.023, 0.0021], "TAPE LENGTH", 0.0041, IVORY, 0.717)
        with tr([0, -0.025, 0.002]):
            casing(O, [0.026, 0.009, 0.006], ALLOY, BLACK, 0.0022, 0.00065)
            casing(Z * 0.005, [0.019, 0.005, 0.006], BRUSH, FACE, 0.0008, 0.00047)
    for x in (-0.244, 0.244):
        stamp([x, 0.466, 0.00091], "26", 0.0083, FACE, 0.73)
    with tr([0, 0.47, 0.0037]):
        casing(O, [0.047, 0.031, 0.011], BRUSH, CHARCOAL, 0.0021, 0.00069)
        for k in (-1, 0, 1):
            box([k * 0.008, 0.002, 0.00596], [0.005, 0.014, 0.0008], PAINT, ORANGE)
        stamp([0, -0.011, 0.0059], "MR  26", 0.00384, IVORY)
