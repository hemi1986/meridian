"""Freestanding maintenance equipment. Metric meshes stand at Y=0, facing +Z."""

from .fittings import *

# Down-facing hose connection. The water simulation reads this very same point.
SPOUT = (0.413, 0.565, 0.0)
BLACK = "252421"
STEEL_GREY = "828178"


def column_flange(radius, color):
    """Vertical post socket, local floor at zero."""
    with tr(O, RX(-pi / 2), scale=radius):
        cap(2.06, 0, 0.34, CAST, color, 0.055, 26)
        cap(1.43, 0.32, 0.62, CAST, color, 0.06, 25)
        turn([(1.35, 0.61), (1.2, 0.7), (1.1, 0.92), (1.0, 1.16)], CAST, color, 24)
        for rot in radial(6, pi / 6):
            pos = rot @ V(1.73, 0, 0.33)
            rod(pos, pos + 0.077 * Z, 0.221, STEELWORK, IRON, 10, caps=True)
            rod(pos + 0.076 * Z, pos + 0.276 * Z, 0.18, ZINC, GUN, 6, caps=True)


def stopwheel(radius, color, spokes=5):
    """Handwheel on a square stem. Outboard end is towards the operator."""
    with tr(O, scale=radius):
        cap(0.25, -0.2, 0.14, CAST, color, 0.047, 16)
        torus(1.0, 0.017, 0.09, ENAMEL, color, 40, 8)
        for r in radial(spokes):
            a = r @ V(0, 0.17, -0.059)
            b = r @ V(0.092, 0.981, 0.017)
            rod(a, b, 0.055, CAST, color, 8)
        hexhead(0.16, 0.131, 0.249, STEELWORK, NICKEL, 0.09)


def wash(color):
    """Isolator, flange, test plug, worn brass bibcock and short open nipple."""
    column_flange(0.069, color)
    with tr(O, RX(-pi / 2)):
        cap(0.069, 0.075, 0.789, CAST, color, 0.006, 36)
        for y in (0.22, 0.64):
            cap(0.092, y - 0.023, y + 0.022, CAST, color, 0.006, 32)
            cap(0.076, y - 0.045, y + 0.037, CAST, color, 0.01, 32)
            torus(0.091, y, 0.002, GUM, OAKUM, 36, 6)
        for y in (0.345, 0.397, 0.407):
            cap(0.0696, y, y + 0.007, ENAMEL, "c1a353", 0.001, 32)
        cap(0.086, 0.755, 0.825, CAST, color, 0.007, 36)
        cap(0.072, 0.816, 0.845, ZINC, GUN, 0.005, 28)
        hexhead(0.04, 0.843, 0.871, BRASS, "a57a48")
    # The valve bridge and wheel remain clear of the horizontal take-off.
    with tr([0, 0.508, 0]):
        cap(0.065, 0.04, 0.093, CAST, color, 0.009, 30)
        cap(0.071, 0.088, 0.119, BRASS, "967541", 0.006, 28)
        hexhead(0.045, 0.117, 0.148, BRASS, YELLOW, pi / 8)
        thread(0.018, 0.138, 0.218, 0.008, STEELWORK, "999182")
        with tr([0, 0, 0.217], RZ(0.281)):
            stopwheel(0.126, "923122")
    with tr([0, 0.72, 0], RY(pi / 2)):
        cap(0.061, 0.047, 0.117, CAST, color, 0.006, 28)
        hexhead(0.047, 0.112, 0.156, BRASS, YELLOW, 0.19)
        thread(0.033, 0.15, 0.182, 0.005, BRASS, YELLOW)
        cap(0.035, 0.176, 0.24, BRASS, "976936", 0.004, 26)
        ball([0, 0, 0.244], [0.047, 0.048, 0.057], BRASS, "a07b47", 28)
    with tr([0.244, 0.72, 0], RX(-pi / 2)):
        hexhead(0.038, 0.03, 0.067, BRASS, YELLOW)
        drum(0.012, 0.062, 0.1, ZINC, NICKEL, 16)
        cap(0.021, 0.093, 0.122, BRASS, "a07437", 0.003, 22)
        with tr([0, 0, 0.109], RZ(0.73)):
            rod([-0.075, 0, 0], [0.075, 0, 0], 0.011, BRASS, "ba8f56", 16)
            for s in (-1, 1):
                ball([0.069 * s, 0, 0], 0.016, BRASS, "bd9150", 16)
    a = np.linspace(0, pi / 2, 18)
    path = coord(0.33 + 0.083 * np.sin(a), 0.637 + 0.083 * np.cos(a), 0)
    tube(np.vstack(([0.27, 0.72, 0], path, [0.413, 0.611, 0])), 0.025, BRASS, "ae7e44", 24, up=Z)
    with tr(SPOUT, RX(-pi / 2)):
        # Open end with a dark return inside the bore.
        washer(0.027, 0.011, 0, 0.018, BRASS, YELLOW, 32, 0.001)
        thread(0.024, 0.017, 0.041, 0.004, BRASS, "b58a54")
        hexhead(0.033, 0.04, 0.059, BRASS, YELLOW, 0.31)
        washer(0.0112, 0.009, 0, 0.017, GUM, BLACK, 24)
        drum(0.009, 0.013, 0.014, GUM, BLACK, 24)
    box([0, 0.296, 0.065], [0.107, 0.046, 0.014], CAST, IRON)
    nameplate([0, 0.296, 0.072], 0.115, 0.051, "d0b680", "W-06", 0.024)


def spool_joint(r, color):
    with tr(O, scale=r):
        drum(1.405, -0.04, 0.04, GUM, OAKUM, 28)
        for sign in (-1, 1):
            with tr(O, RY(pi if sign == -1 else 0)):
                cap(1.52, 0.038, 0.228, CAST, color, 0.017, 32)
                drum(1.112, 0.222, 0.425, CAST, color, 24)
                for angle in radial(8, pi / 8):
                    p = angle @ V(1.293, 0, 0.227)
                    rod(p, p + Z * 0.046, 0.139, STEELWORK, GUN, 10, caps=True)
                    rod(p + 0.044 * Z, p + 0.197 * Z, 0.113, ZINC, STEEL_GREY, 6, caps=True)


def header(color, tag):
    """Return line going back into the slab with a gate valve and bleeder."""
    r = 0.121
    for s in (-1, 1):
        with tr([s * 0.716, 0, 0]):
            column_flange(r, color)
            a = np.linspace(0, pi / 2, 19)
            elbow = coord(-s * 0.256 * (1 - np.cos(a)), 1.42 + 0.256 * np.sin(a), 0)
            tube(
                np.vstack(([0, 0.095, 0], [0, 0.66, 0], elbow, [-s * 0.59, 1.676, 0])),
                r,
                CAST,
                color,
                27,
                up=Z,
            )
            for level in (0.394, 1.325):
                with tr([0, level, 0], RX(-pi / 2)):
                    spool_joint(r, color)
            with tr([0, 0, 0], RX(-pi / 2)):
                for j in range(3):
                    y = 0.565 + 0.034 * j
                    drum(0.122, y, y + 0.013, ENAMEL, "d0ac68", 28)
            with tr([-s * 0.381, 1.676, 0], RY(pi / 2)):
                spool_joint(r, color)
    with tr([0, 1.676, 0]):
        cap(0.208, -0.14, 0.167, CAST, color, 0.042, 32)
        cap(0.176, 0.15, 0.221, CAST, color, 0.013, 32)
        cap(0.133, 0.216, 0.247, STEELWORK, IRON, 0.016, 28)
        cap(0.083, 0.246, 0.353, CAST, color, 0.019, 29)
        hexhead(0.084, 0.342, 0.413, BRASS, "83673c", 0.115)
        drum(0.037, 0.41, 0.536, ZINC, "928574", 20)
        for rot in radial(8):
            stud(rot @ V(0, 0.173, 0.166), 0.0165)
        with tr([0, 0, 0.53], RZ(0.082)):
            stopwheel(0.263, "a53520", 6)
    for s in (-1, 1):
        x = s * 0.716
        with tr([x, 0.973, 0]):
            cap(0.098, 0.085, 0.15, CAST, color, 0.014, 28)
            hexhead(0.061, 0.14, 0.196, BRASS, YELLOW)
            cap(0.044, 0.193, 0.227, BRASS, "966f36", 0.01, 20)
            cap(0.015, 0.218, 0.277, ZINC, NICKEL, 0.003, 12)
            with tr([0, 0, 0.277], RZ(s * 0.44)):
                stopwheel(0.075, "b07927")
    # A thin control tube and clips link the two pressure ports.
    for sign in (-1, 1):
        x = sign * 0.716
        rod([x, 0.769, 0.084], [x, 0.769, 0.192], 0.025, BRASS, "8c6b41", 14, caps=True)
        box([x, 0.769, 0.191], [0.078, 0.086, 0.055], STEELWORK, "997e51")
    rod([-0.716, 0.769, 0.19], [0.716, 0.769, 0.19], 0.015, COPPER, "b67e54", 12)
    box([0, 0.769, 0.188], [0.498, 0.159, 0.05], CAST, IRON)
    nameplate([0, 0.769, 0.214], 0.453, 0.116, "cfb689", tag, 0.066)


def spanner(size):
    """Combination wrench. Ring at the origin, jaw opens towards -Y."""
    with tr(O, scale=size):
        washer(0.073, 0.043, -0.021, 0.021, ZINC, NICKEL, 20, 0.003)
        shell([0, -0.415, 0], [0.083, 0.752, 0.031], 0.03, 0.005, STEELWORK, NICKEL, 3)
        for s in (-1, 1):
            box([0, -0.433, 0.01565 * s], [0.051, 0.518, 0.0019], STEELWORK, "706e62")
        with tr([0, -0.853, 0], RZ(0.196)):
            poly(
                [
                    (-0.043, 0.082),
                    (-0.109, 0.021),
                    (-0.11, -0.053),
                    (-0.059, -0.118),
                    (-0.059, 0.007),
                    (0.059, 0.007),
                    (0.059, -0.118),
                    (0.11, -0.06),
                    (0.111, 0.027),
                    (0.042, 0.083),
                ],
                0.024,
                0.048,
                ZINC,
                NICKEL,
            )


def tin(pos, r, h, color, band, grade=46, yaw=0):
    with tr(pos, RX(-pi / 2)):
        drum(r, 0, h, ENAMEL, color, 23)
        for z in (0.004, h - 0.004):
            torus(r, z, 0.0031, STEELWORK, STEEL_GREY, 23, 5)
        for k in (0.19, 0.25, 0.72):
            drum(r + 0.0007, k * h, k * h + 0.021 * h, ENAMEL, band, 23)
        drum(r + 0.0006, h * 0.277, h * 0.68, TEXTILE, band, 23)
        with tr([0.39 * r, 0, h]):
            drum(r * 0.26, 0, 0.009, STEELWORK, GUN, 16)
            drum(r * 0.29, 0.009, 0.017, PHENOLIC, BLACK, 13)
    # Wrap individual printed glyphs to the arc of the paper sleeve.
    for label, level, size, ink in (
        ("TURBINE", 0.573, 0.098, "403529"),
        (f"ISO {grade}", 0.451, 0.126, "58261e"),
        ("MINERAL OIL", 0.344, 0.054, "4b3930"),
    ):
        for i, letter in enumerate(label):
            angle = yaw + (i - (len(label) - 1) * 0.5) * size * h * 0.64 / r
            with tr(pos, RY(angle)):
                stamp([0, h * level, r + 0.00095], letter, h * size, ink, 0.64)


def rag(pos, width, length, drop, tone, lip=0.0, stitch="883f2b"):
    # Arc length across the bend keeps weave spacing nearly constant over the lip.
    u, v = np.meshgrid(np.linspace(-0.5, 0.5, 20), np.linspace(0, 1, 25))
    length_m = length * v
    r = 0.008
    d = length_m - (length - drop)
    a = np.clip(d / r, 0, pi / 2)
    ripple = (
        0.008 * np.sin(23 * u + 3.1 * v) + 0.012 * np.cos(17 * u - 3.7 * v) + 0.004 * np.cos(39 * u + v)
    )
    bend = np.maximum(r, r + 0.016 + ripple)
    x = width * u * (1 - 0.138 * v) + 0.019 * np.sin(9 * v + 2 * u)
    y = (bend - 0.006) * np.cos(a) - np.maximum(0, d - pi * r / 2) + 0.003 + 0.012 * u * np.sin(a)
    z = np.minimum(0, d) + bend * np.sin(a) - 0.003
    # The inside flap drops into a tray, or settles in creases on the worktop.
    inner = np.clip((-d - 0.015) / 0.094, 0, 1)
    y = np.where(d <= 0, np.maximum(0.001, y - 0.015 * inner) - lip * inner * inner * (3 - 2 * inner), y)
    with tr(pos):
        grid(coord(x, y, z), TEXTILE, tone, flip=True)
        for i in [2, 16]:
            path = coord(x[:, i], y[:, i] + 0.0007 * np.cos(a[:, i]), z[:, i] + 0.0007 * np.sin(a[:, i]))
            tube(path, 0.0013, TEXTILE, stitch, 5, up=X)


def tray(w, d, y, h, color):
    box([0, y - 0.009, 0], [w, 0.018, d], CAST, color)
    for s in (-1, 1):
        box([0, y + 0.5 * h, s * d / 2], [w + 0.009, h, 0.01], ENAMEL, color)
        box([s * w / 2, y + 0.5 * h, 0], [0.01, h, d - 0.009], ENAMEL, color)
        rod([-0.5 * w, y + h, s * d / 2], [0.5 * w, y + h, s * d / 2], 0.006, STEELWORK, GUN, 8)


def vise(color):
    with tr(O, RX(-pi / 2)):
        cap(0.117, 0, 0.029, CAST, color, 0.007, 23)
        cap(0.093, 0.029, 0.057, CAST, color, 0.008, 23)
    shell([0, 0.086, 0.013], [0.126, 0.095, 0.212], 0.02, 0.007, CAST, color, 3)
    for z in (-0.019, 0.067):
        shell([0, 0.132, z], [0.142, 0.076, 0.061], 0.016, 0.005, CAST, color, 3)
        box([0, 0.166, z], [0.158, 0.032, 0.069], ZINC, STEEL_GREY)
    with tr([0, 0.079, 0.102]):
        cap(0.035, 0, 0.075, STEELWORK, IRON, 0.007, 24)
        with tr([0, 0, 0.045], RZ(-0.483)):
            rod([0, -0.09, 0], [0, 0.128, 0], 0.006, ZINC, NICKEL, 11)
            for y in (-0.09, 0.128):
                ball([0, y, 0], 0.013, ZINC, NICKEL, 12)


def bench(color):
    """Repair bench with drawers, vice, spanners, jugs and its own perforated tool rail."""
    for s in (-1, 1):
        x = s * 0.982
        for z in (-0.276, 0.276):
            box([x, 0.407, z], [0.046, 0.814, 0.049], CAST, color)
            box([x, 0.006, z], [0.112, 0.012, 0.097], STEELWORK, IRON)
        box([x, 0.231, 0], [0.042, 0.059, 0.562], CAST, color)
        box([x, 1.323, -0.27], [0.055, 1.04, 0.046], CAST, color)
        box([0, 0.774, s * 0.293], [2.06, 0.08, 0.048], CAST, color)
    tray(1.9, 0.525, 0.253, 0.03, color)
    for i in range(5):
        h = rr(0.182, 0.3)
        tin(
            [-0.788 + i * 0.183, 0.253, rr(-0.12, 0.1)],
            0.077,
            h,
            ("534638", "773e29", "254f4a")[i % 3],
            "b59f73",
            yaw=i * 0.83 - 0.8,
        )
    for x in (0.31, 0.61):
        with tr([x, 0.253, 0.03], RX(-pi / 2)):
            for j in range(3):
                washer(0.126, 0.072, j * 0.032, j * 0.032 + 0.031, ZINC, IRON, 17, 0.002)
    for i in range(4):
        box([0, 0.843, (i - 1.5) * 0.177], [2.22, 0.058, 0.175], WALNUT, colorvar("936841"))
    box([0, 0.822, 0.357], [2.228, 0.024, 0.011], STEELWORK, IRON)
    for x in (-0.667, 0, 0.667):
        box([x, 0.643, 0], [0.654, 0.194, 0.55], CAST, tint(color, 0.71))
        offset = rr(0, 0.039)
        box([x, 0.643, offset], [0.634, 0.157, 0.586], ENAMEL, color)
        z = 0.295 + offset
        nameplate(
            [x - 0.212, 0.64, z - 0.002], 0.111, 0.039, "bdb196", "S-0" + str(round(3 + x * 3)), 0.021
        )
        for a in (-0.083, 0.083):
            rod([x + a, 0.657, z - 0.004], [x + a, 0.657, z + 0.035], 0.007, ZINC, STEEL_GREY, 9)
        rod([x - 0.09, 0.657, z + 0.035], [x + 0.09, 0.657, z + 0.035], 0.009, ZINC, NICKEL, 10, caps=True)
    box([0, 1.404, -0.302], [1.984, 0.856, 0.021], WALNUT, "744b32")
    for y in (0.995, 1.566, 1.812):
        box([0, y, -0.254], [1.971, 0.045, 0.086], CAST, color)
        for x in (-0.978, 0.978):
            hexhead_at = V(x, y, -0.207)
            rod(hexhead_at - Z * 0.008, hexhead_at + Z * 0.01, 0.014, ZINC, NICKEL, 6, caps=True)
    for i in range(8):
        if i in (2, 6):
            continue
        with tr([-0.818 + 0.127 * i, 1.585, -0.195], RZ(rr(-0.034, 0.034))):
            rod([0, 0, -0.02], [0, 0, 0.023], 0.007, STEELWORK, IRON, 8)
            spanner(0.436 - i * 0.031)
    # Work order with ruled lines and binder clip.
    with tr([0.59, 1.379, -0.196], RZ(-0.068)):
        box(O, [0.324, 0.429, 0.016], WALNUT, "674027")
        box([0.004, 0, 0.009], [0.291, 0.393, 0.003], TEXTILE, "e2d5b9")
        for i in range(10):
            box([0, 0.09 - 0.025 * i, 0.011], [0.25, 0.002, 0.001], STEELWORK, STEEL_GREY)
        stamp([0, 0.13, 0.011], "LOG  /  04", 0.028, "302d26")
        for col in (-0.05, 0.041):
            box([col, -0.023, 0.011], [0.001, 0.226, 0.0005], STEELWORK, STEEL_GREY)
        for j, row in enumerate(
            (
                "SHIFT   UNIT      BAR",
                "04.00    P-14     5.2",
                "05.00    P-14     5.0",
                "06.00    P-14     4.8",
                "07.00    P-14     4.1",
                "08.00    P-14     3.9",
            )
        ):
            stamp([0, 0.078 - j * 0.025, 0.0119], row, 0.016, "232f37", 0.69, 0.008 * sin(3.21 * j))
        box([0, 0.193, 0.013], [0.153, 0.047, 0.018], STEELWORK, STEEL_GREY)
    with tr([-0.753, 0.872, 0.165], RY(0.12)):
        vise("425b59")
    tin([-0.016, 0.872, -0.086], 0.059, 0.178, colorvar("345356", 0.2), "beac83", 32, -0.54)
    tin([0.139, 0.872, -0.028], 0.069, 0.224, colorvar("a54726", 0.3), "d1c297", 46, 0.36)
    tin([0.346, 0.872, -0.084], 0.061, 0.193, colorvar("9c4527", 0.2), "ccb98d", 46, 1.98)
    rag([0.702, 0.872, 0.364], 0.335, 0.54, 0.236, "b9ad91")
    with tr([-0.171, 0.87894, 0.091], RY(0.93) @ RX(-pi / 2)):
        spanner(0.289)
    # Hooded task light hung from the uprights.
    box([0, 1.836, -0.189], [2.155, 0.054, 0.271], CAST, color)
    box([0, 1.802, -0.099], [1.91, 0.02, 0.045], DIAL, "d5c7ac")


def trolley(color):
    for x in (-0.348, 0.348):
        for z in (-0.216, 0.216):
            with tr([x, 0.061, z], RY(rr(-0.6, 0.6))):
                torus(0.044, 0, 0.017, GUM, BLACK, 18, 8)
                drum(0.034, -0.014, 0.014, ZINC, GUN, 16)
                for k in (-1, 1):
                    box([0, 0.034, k * 0.023], [0.043, 0.089, 0.009], STEELWORK, IRON)
                drum(0.009, -0.032, 0.032, ZINC, NICKEL, 12)
                box([0, 0.087, 0], [0.069, 0.018, 0.062], STEELWORK, GUN)
            box([x, 0.482, z], [0.025, 0.698, 0.03], STEELWORK, GUN)
    for i, y in enumerate((0.167, 0.467, 0.77)):
        tray(0.749, 0.491, y, 0.076, color)
        for j in range(2 if i == 2 else 4):
            tin(
                [-0.275 + j * 0.168, y, rr(-0.127, 0.106)],
                0.065,
                rr(0.143, 0.205),
                colorvar("544535", 0.47),
                "bdac83",
                68,
                j * 1.25 - i,
            )
    for s in (-1, 1):
        rod([-0.355, 0.754, s * 0.207], [-0.512, 0.898, s * 0.207], 0.012, STEELWORK, IRON, 9, caps=True)
    rod([-0.512, 0.898, -0.217], [-0.512, 0.898, 0.217], 0.014, GUM, BLACK, 11, caps=True)
    with tr([0.381, 0.852, 0.079], RY(pi / 2)):
        rag(O, 0.191, 0.398, 0.26, "934733", 0.082, "c8ad83")
    with tr([0.127, 0.77, -0.117], RX(-pi / 2)):
        for i in range(3):
            washer(0.097, 0.058, 0.031 * i, 0.031 + 0.031 * i, ZINC, STEEL_GREY, 21, 0.004)
    nameplate([0, 0.803, 0.251], 0.282, 0.05, "d7ccb2", "PUMP SERVICE", 0.026)


def coil(color):
    """A laid-down hose with an uncoiled tail, strain relief and brass fittings."""
    p = np.linspace(-0.71, 3.8 * tau, 257)
    r = 0.272 + 0.043 * (p + 0.71) / tau + 0.009 * np.sin(3 * p)
    path = coord(
        r * np.sin(p),
        0.0185 + 0.0009 * np.cos(5 * p) + 0.0055 * np.exp(-(((p + 0.71) * 2) ** 2)),
        r * np.cos(p),
    )
    tube(path, 0.0176, GUM, color, 12, up=Y)
    # Curve away from the pack without passing through it.
    direction = unit(path[-1] - path[-2])
    tail = path_curve(
        [
            path[-1],
            path[-1] + direction * 0.155,
            [-0.108, 0.023, 0.629],
            [0.449, 0.021, 0.517],
            [0.636, 0.027, 0.275],
            [0.661, 0.029, 0.109],
        ],
        43,
    )
    tail[:, 1] = np.maximum(0.0176, tail[:, 1])
    tube(tail, 0.0176, GUM, color, 12, up=Y)
    for end, out in ((tail[-1], unit(tail[-1] - tail[-2])), (path[0], unit(path[0] - path[1]))):
        with tr(end, RY(atan2(out[0], out[2]))):
            cap(0.0188, -0.028, 0.057, GUM, BLACK, 0.002, 16)
            for k in range(5):
                torus(0.019, -0.02 + k * 0.009, 0.0018, STEELWORK, GUN, 16, 5)
            hexhead(0.023, 0.024, 0.059, BRASS, "9a733d", 0.33)
            thread(0.017, 0.058, 0.083, 0.005, BRASS, YELLOW, 12)
            washer(0.017, 0.012, 0.082, 0.084, BRASS, YELLOW, 14)
            drum(0.012, 0.082, 0.0825, GUM, BLACK, 14)
    # Two web straps over the pack.
    for a in (0.536, 2.7):
        with tr(O, RY(a)):
            box([0, 0.04, 0.353], [0.046, 0.003, 0.195], TEXTILE, "66462b")
            for z in (0.241, 0.453):
                box([0, 0.021, z], [0.046, 0.042, 0.005], TEXTILE, "644127")
            box([0, 0.044, 0.361], [0.051, 0.008, 0.032], ZINC, GUN)


def kit(color):
    """Tools temporarily set down by a fitter."""
    for x, z, a, size in ((-0.257, 0.056, -1.621, 0.33), (0.025, -0.163, -1.27, 0.239)):
        with tr([x, 0.024 * size, z], RY(-a) @ RX(-pi / 2)):
            spanner(size)
    for i in range(5):
        with tr([-0.222 + 0.047 * i, 0, -0.116 + rr(-0.043, 0.032)], RX(-pi / 2)):
            washer(0.017, 0.008, 0, 0.036 if i % 2 else 0.006, STEELWORK, NICKEL, 6 if i % 2 else 15)
    with tr([0.218, 0, 0.067], RX(-pi / 2)):
        turn([(0.044, 0), (0.055, 0.007), (0.054, 0.084), (0.035, 0.102), (0.021, 0.11)], ENAMEL, color, 23)
        drum(0.023, 0.105, 0.127, ZINC, NICKEL, 17)
        drum(0.011, 0.124, 0.143, BRASS, GUN, 14)
        rope(
            [[0, 0, 0.137], [0, 0, 0.186], [0.046, 0, 0.238], [0.092, 0, 0.249]],
            [0.008, 0.006, 0.003, 0.002],
            BRASS,
            YELLOW,
            9,
            density=6,
        )
        rope(
            [[-0.05, 0, 0.014], [-0.091, 0, 0.026], [-0.091, 0, 0.094], [-0.04, 0, 0.096]],
            0.006,
            STEELWORK,
            IRON,
            8,
        )


def sweep(width, depth, count):
    """Windrows of crumbling plaster, small pieces of old gasket and rust scale."""
    clusters = np.random.uniform(-0.42, 0.42, (max(3, count // 29), 2))
    for j in range(count):
        cx, cz = clusters[j % len(clusters)]
        dx, dz = np.random.normal(0, 0.061 if j % 5 else 0.22, 2)
        x, z = np.clip([cx + dx, cz + dz], -0.475, 0.475) * [width, depth]
        r = min(0.0022 + 0.018 * rr(0, 1) ** 3, min(width, depth) * 0.024)
        h = r * rr(0.118, 0.57)
        dark = j % 6 == 1
        finish = STEELWORK if dark else PLINTH
        color = colorvar(
            pick(("643924", "845331", "4a3825") if dark else ("9d926e", "c9c0a3", "514c3c", "63594b")), 0.29
        )
        angle = np.linspace(0, tau, 6) + rr(0, pi)
        rim = coord(x + r * np.cos(angle), 0, z + r * np.sin(angle) * rr(0.4, 1.0))
        top = (rim - [x, 0, z]) * np.random.uniform(0.44, 0.9, (6, 1)) + [x, h, z]
        top[-1] = top[0]
        apex = np.broadcast_to([x, h * 1.22, z], top.shape)
        grid(np.stack([rim, top, apex]), finish, color, flip=True)
