"""Modular street furniture, clockwork and a city elevation. Units are metres.

The front of a cabinet or a sign faces +Z. Freestanding objects register on
the floor, hanging fittings register on the centre of their face.
"""

from .joinery import *

TEAL = "304b44"
CREAM = "e3d6af"
TAR = "302e2a"
GILT = "b6955a"


def town_bay(frame, trim, moulding):
    # Recessed sash, shutters and a water-shedding stone sill.
    box([0, 0, 0.045], [1.656, 2.351, 0.121], CONCRETE, trim)
    box([0, 0, 0.118], [1.479, 2.199, 0.045], ENAMEL, frame)
    for x in (-0.689, 0.689, 0):
        box([x, 0, 0.163], [0.061, 2.167, 0.053], ZINC, trim)
    for y in (-1.023, 0.323, 1.023):
        box([0, y, 0.163], [1.38, 0.059, 0.059], ZINC, trim)
    box([0, -1.161, 0.126], [1.889, 0.14, 0.471], CONCRETE, trim)
    if moulding:
        box([0, 1.153, 0.111], [1.84, 0.151, 0.365], CONCRETE, trim)
        box([0, 1.259, 0.145], [2.001, 0.063, 0.389], ZINC, "6d6257")
        for s in (-1, 1):
            box([s * 0.72, -1.277, 0.081], [0.177, 0.194, 0.269], CONCRETE, trim)


def block(bays, floors, wall, trim, roof, canopies):
    # This is a backdrop with depth, intended to be seen across a street.
    w = 2.86 * bays
    h = 3.352 * floors + 0.42
    box([0, h / 2, -3.3], [w, h, 6.6], MASONRY, wall, step=1.28)
    for y, thick, d, c in [
        (0.21, 0.42, 0.217, "76685d"),
        (3.43, 0.166, 0.152, trim),
        (h - 0.41, 0.12, 0.19, trim),
        (h - 0.19, 0.206, 0.246, trim),
        (h - 0.058, 0.092, 0.331, roof),
    ]:
        box([0, y, d * 0.16], [w + 0.025, thick, d], CONCRETE, c, step=1.73)
    sash = [template(town_bay, "655d52", trim, mode) for mode in (False, True)]
    for j in range(floors):
        y = j * 3.352 + 1.723
        for i in range(bays):
            x = (i - (bays - 1) / 2) * 2.86
            reuse(sash[0 < j < floors - 1], [x, y, 0])
            # Planar panes stand proud of the dark reveal. The external sun
            # sees the same relief from above as the interior camera does.
            shade = rr(0, 1)
            for s in (-1, 1):
                for v, dy in ((-0.36, 1.298), (0.674, 0.646)):
                    sheet([x + 0.342 * s, y + v, 0.144], 0.641, dy, GLASS, colorvar("425059", 0.29))
            if 0.26 < shade < 0.63:
                drop = 0.23 + (shade - 0.26) * 2.65
                box([x, y + 0.99 - drop * 0.5, 0.204], [1.315, drop, 0.026], TEXTILE, "bbac92")
                box([x, y + 0.99 - drop, 0.215], [1.365, 0.044, 0.063], ZINC, "766451")
            if canopies and j == 1 and i % 3 == 1:
                with tr([x, y + 0.717, 0.661], RX(0.382)):
                    for k in range(-4, 5):
                        box([0.239 * k, 0, 0], [0.239, 0.044, 1.376], TEXTILE, "874331" if k % 2 else IVORY)
                    box([0, -0.099, 0.654], [2.159, 0.176, 0.052], TEXTILE, "833525")
            if j == 0 or (canopies and j == 2 and i % 3 == 2):
                box([x, y - 1.248, 0.433], [2.308, 0.143, 1.187], CONCRETE, trim)
                rod([x - 1.071, y - 0.293, 0.946], [x + 1.071, y - 0.293, 0.946], 0.042, CAST, TAR, 5)
                for k in range(-6, 7):
                    box([x + 0.173 * k, y - 0.733, 0.946], [0.037, 0.89, 0.038], CAST, TAR)
                for k in (-1, 1):
                    box([x + 1.045 * k, y - 0.293, 0.473], [0.051, 0.051, 0.946], CAST, TAR)
    for sign in (-1, 1):
        x = sign * (w / 2 - 0.186)
        box([x, h / 2, 0.045], [0.235, h, 0.19], CONCRETE, trim, step=1.25)
        rod([x, h, 0.272], [x, 0.114, 0.272], 0.076, ZINC, "746358", 7)
        for k in range(floors):
            box([x, 0.74 + 3.352 * k, 0.258], [0.185, 0.144, 0.19], STEELWORK, TAR)
    for s in (-1, 1):
        with tr([0, h + 0.993, -3.3 + 1.68 * s], RX(0.553 * s)):
            box(O, [w + 0.088, 0.137, 4.163], ZINC, roof, step=1.462, axis=2)
            for x in np.arange(-w / 2 + 0.24, w / 2, 0.811):
                box([x, 0.082, 0], [0.051, 0.071, 4.141], ZINC, "705e53")
    for x in np.arange(-w / 2 + 1.43, w / 2 - 0.52, 5.72):
        box([x, h + 0.55, -0.953], [1.591, 1.147, 1.664], ZINC, roof)
        box([x, h + 0.524, -0.109], [1.117, 0.823, 0.104], GLASS, "3e5152")
        box([x, h + 0.524, -0.041], [0.057, 0.823, 0.058], ZINC, trim)
        box([x, h + 1.162, -0.94], [1.786, 0.119, 2.028], ZINC, "5a5142")
    for x in (-w * 0.29, w * 0.331):
        y = h + rr(2.19, 3.54)
        box([x, (h + y) / 2, -3.73], [1.07, y - h, 0.877], MASONRY, "95644d")
        box([x, y, -3.73], [1.214, 0.172, 1.012], CONCRETE, trim)
        for s in (-1, 1):
            with tr([x + s * 0.284, y, -3.73], RX(-pi / 2)):
                drum(0.153, 0, 0.562, MASONRY, "905539", 9, caps=True)
                drum(0.172, 0.445, 0.519, CERAMIC, "754a35", 9)
                drum(0.117, 0.561, 0.566, GUM, "221d1a", 9, caps=True)
    with tr([w * 0.09, h + 2, -3.276]):
        rod(O, Y * 2.761, 0.024, ZINC, TAR, 5)
        for k in range(4):
            rod([-0.692, 1.44 + 0.426 * k, 0], [0.601, 1.44 + 0.426 * k, 0], 0.014, ZINC, TAR, 5)


def pedestal(height, radius, frame):
    r = radius
    with tr(O, RX(-pi / 2)):
        turn(
            [
                (r * 2.86, 0),
                (r * 2.88, 0.059),
                (r * 2.27, 0.087),
                (r * 1.86, 0.163),
                (r * 1.39, 0.247),
                (r * 1.26, 0.352),
                (r * 1.21, 0.397),
                (r, 0.433),
                (r * 0.89, height - 0.194),
                (r * 1.26, height - 0.163),
                (r * 1.24, height - 0.072),
                (r * 1.59, height - 0.059),
                (r * 1.59, height),
            ],
            CAST,
            frame,
            18,
        )
        for y, diameter in [(0.178, 1.82), (0.382, 1.263), (0.434, 1.1), (height - 0.163, 1.299)]:
            torus(r * diameter, y, 0.009, BRASS, GILT, 18, 4)
        for j in range(8):
            with tr(O, RZ(j * tau / 8)):
                rod([0, r * 1.046, 0.448], [0, r * 0.929, height - 0.208], r * 0.073, ENAMEL, frame, 5)
                with tr(Y * 2.39 * r):
                    hexhead(0.012, 0.065, 0.092, STEELWORK, NICKEL)


def clock_face(hour, minute, frame, dial):
    # A true rim and recessed face, separate glass and second hand.
    cap(0.574, 0.072, 0.118, CAST, frame, 0.008, 80)
    turn(
        [
            (0.581, 0.096),
            (0.592, 0.133),
            (0.583, 0.155),
            (0.555, 0.174),
            (0.521, 0.179),
            (0.501, 0.169),
            (0.499, 0.121),
        ],
        ENAMEL,
        frame,
        92,
    )
    torus(0.567, 0.167, 0.008, BRASS, GILT, 76, 6)
    torus(0.504, 0.159, 0.006, BRASS, "b39a67", 78, 6)
    drum(0.498, 0.112, 0.12, DIAL, dial, 90, caps=True)
    torus(0.472, 0.121, 0.0019, DIAL, TAR, 96, 4)
    for j in range(60):
        with tr(O, RZ(-j * tau / 60)):
            a = 0.057 if j % 5 == 0 else 0.024
            box([0, 0.467 - a / 2, 0.1213], [0.019 if j % 5 == 0 else 0.0062, a, 0.002], DIAL, "201e1c")
            if not j % 5:
                drum_pin = V(0, 0.543, 0.186)
                if j % 15 == 0:
                    screw(drum_pin, 0.010, "8e7c56")
    for i in range(1, 13):
        t = i * tau / 12
        stamp([0.354 * sin(t), 0.354 * cos(t), 0.1222], str(i), 0.084, "211c19", 0.62)
    stamp([0, 0.182, 0.1223], "MERIDIAN", 0.028, TAR, 0.782)
    stamp([0, -0.205, 0.1225], "ZEITWERK", 0.018, "675b47", 0.72)
    torus(0.265, 0.1214, 0.0016, DIAL, "a5926c", 76, 4)
    cap(0.063, 0.121, 0.132, BRASS, GILT, 0.004, 20)
    for a, l, w, z in [
        ((hour + minute / 60) * tau / 12, 0.293, 0.029, 0.134),
        (minute * tau / 60, 0.404, 0.020, 0.143),
    ]:
        with tr(O, RZ(-a)):
            poly(
                [
                    (-w, -0.076),
                    (-w * 0.86, l * 0.72),
                    (0, l),
                    (w * 0.86, l * 0.72),
                    (w, -0.076),
                    (0, -0.085),
                ],
                z,
                0.006,
                ENAMEL,
                "20201d",
            )
            poly([(-w * 0.21, 0.04), (0.0, l * 0.817), (w * 0.21, 0.04)], z + 0.0007, 0.001, DIAL, "9b855e")
    cap(0.032, 0.132, 0.155, BRASS, "947447", 0.004, 22)


def clock(hour, minute, frame, dial, mount, drop):
    if mount == "pole":
        with tr(-Y * 3.014):
            pedestal(2.472, 0.093, frame)
            for s in (-1, 1):
                with tr([0.27 * s, 2.259, 0]):
                    torus(0.187, 0, 0.023, CAST, frame, 26, 6)
                beam([0.071 * s, 1.862, 0], [0.391 * s, 2.604, 0], 0.063, 0.068, ENAMEL, frame)
    elif mount == "pendant":
        for s in (-1, 1):
            x = 0.174 * s
            rod([x, 0.511, 0], [x, drop, 0], 0.027, CAST, frame, 10)
            for y in (0.607, drop - 0.052):
                with tr([x, y, 0], RX(-pi / 2)):
                    cap(0.071, -0.046, 0.043, BRASS, "887354", 0.009, 16)
        box([0, drop, 0], [0.603, 0.078, 0.178], CAST, frame)
    drum(0.546, -0.115, 0.115, CAST, frame, 80)
    for a in (0, pi):
        with tr(O, RY(a)):
            clock_face(hour, minute, frame, dial)
    for i in range(12):
        with tr(O, RZ(i * tau / 12)):
            box([0, 0.546, 0], [0.078, 0.031, 0.219], CAST, frame)
            box([0, 0.561, 0], [0.045, 0.012, 0.157], BRASS, "836d4d")


def second(ink):
    poly([(-0.012, -0.163), (-0.004, 0.429), (0.004, 0.429), (0.012, -0.163)], 0.002, 0.004, ENAMEL, ink)
    cap(0.033, -0.003, 0.003, ENAMEL, ink, 0.002, 24)
    with tr([0, -0.128, 0]):
        washer(0.047, 0.031, -0.003, 0.004, ENAMEL, ink, 24)
    with tr([0, 0.345, 0]):
        drum(0.023, -0.002, 0.003, ENAMEL, ink, 24, caps=True)
    cap(0.013, 0.003, 0.008, BRASS, GILT, 0.001, 18)


def sign(label, width, height, color, ink, mount, reach, arrow):
    r = height * 0.088
    if mount != "bare":
        for side in (-1, 1):
            x = width * 0.347 * side
            if mount == "pole":
                with tr([x, -reach, 0]):
                    pedestal(reach - height * 0.48, 0.064, color)
            else:
                rod([x, height * 0.446, 0], [x, reach, 0], 0.023, CAST, TAR, 9)
                for y in (height * 0.5 + 0.054, reach - 0.049):
                    with tr([x, y, 0], RX(-pi / 2)):
                        cap(0.057, -0.043, 0.044, BRASS, "876741", 0.005, 14)
    shell(O, [width, height, 0.087], r, 0.012, ENAMEL, color)
    for s in (-1, 1):
        with tr(O, RY(0 if s == 1 else pi)):
            edge = min(0.031, 0.071 * height)
            profile_loop(
                width - 2 * edge,
                height - 2 * edge,
                r * 0.78,
                [(0, 0.045), (-edge * 0.23, 0.045)],
                DIAL,
                ink,
            )
            d = (1 if arrow == "right" else -1) * s if arrow != "none" else 0
            mark = height * 0.761 if d else 0
            size = min(height * 0.619, (width - 2.91 * edge - mark) / (0.73 * len(label)))
            stamp([-0.5 * mark * d, 0, 0.0452], label, size, ink, 0.716)
            if d:
                with tr([(width / 2 - height * 0.423) * d, 0, 0.046], np.diag([d, 1, 1])):
                    poly(
                        height
                        * 0.498
                        * np.array(
                            [
                                (-0.53, -0.093),
                                (0.063, -0.093),
                                (-0.123, -0.289),
                                (0.043, -0.446),
                                (0.492, 0),
                                (0.043, 0.446),
                                (-0.123, 0.289),
                                (0.063, 0.093),
                                (-0.53, 0.093),
                            ]
                        ),
                        0,
                        0.003,
                        DIAL,
                        ink,
                    )
            for x in (-0.421 * width, 0.421 * width):
                for y in (-0.379 * height, 0.379 * height):
                    screw([x, y, 0.045], 0.007, "9e8e75")


def bench(length, frame, wood, arms):
    # Slat undersides are flush with the iron saddles. A separate noise
    # origin in each plank prevents the figure running across the gaps.
    o = length * 0.398
    for s in (-1, 1):
        with tr(X * (s * o)):
            box([0, 0.381, 0], [0.064, 0.061, 0.551], CAST, frame)
            beam([0, 0.274, 0.007], [0, 0.369, 0.187], 0.067, 0.073, CAST, frame)
            for d in (-1, 1):
                beam([0, 0.374, d * 0.144], [0, 0.024, d * 0.216], 0.049, 0.054, CAST, frame)
                box([0, 0.024, d * 0.214], [0.103, 0.048, 0.154], CAST, frame)
                with tr([0, 0.031, d * 0.251], RX(-pi / 2)):
                    hexhead(0.021, 0, 0.033)
            beam([0, 0.302, -0.21], [0, 0.941, -0.384], 0.053, 0.052, CAST, frame)
            if arms:
                path = [
                    [0, 0.376, 0.193],
                    [0, 0.498, 0.252],
                    [0, 0.613, 0.221],
                    [0, 0.627, 0.107],
                    [0, 0.623, -0.3],
                ]
                rope(path, 0.021, CAST, frame, 9, 4, up=X)
                with tr([0, 0.641, -0.006], RY(pi / 2)):
                    shell(O, [0.401, 0.037, 0.061], 0.017, 0.009, WALNUT, wood, 3)
            with tr([0, 0.285, -0.002], RY(pi / 2)):
                torus(0.068, 0, 0.009, ENAMEL, frame, 18, 5)
    rod([-o, 0.217, -0.18], [o, 0.217, -0.18], 0.019, STEELWORK, IRON, 9)
    for k in range(6):
        z = 0.218 - 0.0872 * k
        with tr([0, 0.438, z], RX(-pi / 2)):
            shell(O, [length, 0.078, 0.054], 0.009, 0.005, WALNUT, colorvar(wood, 0.14), 2)
            for s in (-1, 1):
                screw([s * o, 0, 0.028], 0.007, "9a8b76")
    for j in range(5):
        h = 0.547 + 0.087 * j
        with tr([0, h, -0.24 - 0.087 * j * 0.269], RX(-0.266)):
            shell(O, [length, 0.078, 0.047], 0.009, 0.006, WALNUT, colorvar(wood, 0.15), 3)
            for s in (-1, 1):
                screw([s * o, 0, 0.024], 0.008, "8b745a")
    if length >= 1.55:
        with tr([0, 0.722, -0.263], RX(-0.266)):
            plaque(O, 0.264, 0.061, "8e6e3a", "NORD", 0.037, CREAM)


def suitcase(color, strap, tag):
    w, h = 0.682, 0.411
    # Base registration is at the four short feet.
    for s in (-1, 1):
        for d in (-1, 1):
            box([0.241 * s, 0.009, 0.071 * d], [0.063, 0.018, 0.041], GUM, "30221b")
    with tr(Y * (0.018 + h / 2)):
        shell(O, [w, h, 0.22], 0.049, 0.022, LEATHER, color, 8)
        for z in (-0.099, 0.099):
            profile_loop(
                w - 0.018,
                h - 0.018,
                0.04,
                [(-0.006, z - 0.009), (0.004, z), (-0.006, z + 0.008)],
                GUM,
                strap,
            )
        profile_loop(w, h, 0.049, [(0, 0.013), (0.003, 0.022), (0.002, 0.026), (0, 0.031)], PHENOLIC, strap)
        for s in (-1, 1):
            with tr(O, RY(0 if s == 1 else pi)):
                for d in (-1, 1):
                    x = d * 0.219
                    shell([x, 0, 0.111], [0.053, h - 0.018, 0.009], 0.004, 0.003, LEATHER, strap, 3)
                    for dx in (-0.02, 0.02):
                        for y in np.linspace(-0.181, 0.181, 41):
                            sheet([x + dx, y, 0.1158], 0.0013, 0.0059, DIAL, colorvar("c29360", 0.143))
                    for y in (0.145, -0.143):
                        with tr([x, y, 0.116]):
                            cap(0.007, 0, 0.003, BRASS, GILT, 0.001, 8)
                    for sign in (-1, 1):
                        with tr([0.285 * d, 0.152 * sign, 0.093], np.diag([d, sign, 1])):
                            strip = arc2d(0, 0, 0.052, 0.049, 0, pi / 2, 8)
                            poly(
                                np.vstack(
                                    (
                                        [-0.027, 0.049],
                                        [-0.027, 0.019],
                                        [0.017, -0.021],
                                        [0.052, -0.021],
                                        strip,
                                    )
                                ),
                                0.02,
                                0.028,
                                BRASS,
                                "9a7649",
                            )
                            screw([-0.011, 0.034, 0.021], 0.005, "9c865e")
        with tr([0, h * 0.5, 0], RX(-pi / 2)):
            for s in (-1, 1):
                x = 0.219 * s
                box([x, 0, 0], [0.054, 0.211, 0.009], GUM, strap)
                shell([x, 0.011, 0.008], [0.071, 0.103, 0.015], 0.014, 0.004, BRASS, "a8834d", 3)
                box([x, 0.006, 0.02], [0.046, 0.043, 0.018], BRASS, "b99c68")
                for dx in (-0.026, 0.026):
                    screw([x + dx, 0.041, 0.016], 0.005, "a79068")
                box([0.099 * s, -0.031, 0.003], [0.034, 0.046, 0.017], BRASS, "906945")
                with tr([0.099 * s, -0.031, 0.024], RX(pi / 2)):
                    torus(0.014, 0, 0.005, BRASS, GILT, 14, 5)
            rope(
                [
                    [-0.097, -0.031, 0.032],
                    [-0.083, -0.031, 0.061],
                    [0, -0.031, 0.073],
                    [0.083, -0.031, 0.06],
                    [0.097, -0.031, 0.03],
                ],
                0.012,
                GUM,
                strap,
                8,
                4,
                up=Y,
            )
        if tag:
            rope(
                [
                    [-0.09, 0.242, -0.025],
                    [-0.09, 0.218, 0.048],
                    [-0.077, 0.206, 0.11],
                    [-0.046, 0.103, 0.126],
                ],
                0.002,
                TEXTILE,
                IVORY,
                5,
                4,
                up=X,
            )
            with tr([-0.032, 0.058, 0.124], RZ(0.26)):  # pre-punched card
                poly(
                    [
                        [-0.036, -0.074],
                        [0.036, -0.074],
                        [0.036, 0.041],
                        [0.016, 0.063],
                        [-0.016, 0.063],
                        [-0.036, 0.041],
                    ],
                    0.002,
                    0.003,
                    DIAL,
                    "d0b680",
                )
                with tr([0, 0.046, 0.002]):
                    washer(0.008, 0.003, 0, 0.002, BRASS, GILT, 12)
                stamp([0, 0.019, 0.003], "KAI", 0.018, TAR)
                stamp([0, -0.038, 0.003], "073", 0.017, TAR)
                for k in (0, -0.011, -0.023, -0.053):
                    box([0, k, 0.003], [0.057, 0.001, 0.001], DIAL, TAR)
            with tr([0.104, -0.041, 0.112], RZ(-0.132)):
                plaque(O, 0.108, 0.072, "743533", "WEST", 0.027, IVORY)


def barrow(color, wood):
    for s in (-1, 1):
        with tr(X * 0.343 * s):
            box([0, 0.438, 0], [0.071, 0.083, 1.653], CAST, color)
            for z in (-0.49, 0.49):
                with tr([0, 0.181, z], RY(s * pi / 2)):
                    torus(0.148, 0, 0.033, GUM, "241d17", 24, 8)
                    washer(0.153, 0.126, -0.019, 0.019, CAST, color, 22)
                    cap(0.042, -0.041, 0.049, STEELWORK, "7a6a55", 0.007, 18)
                    for i in range(6):
                        with tr(O, RZ(i * tau / 6)):
                            box([0, 0.088, 0], [0.029, 0.112, 0.024], CAST, color)
                    for sign in (-1, 1):
                        box([0, 0.104, 0.047 * sign], [0.06, 0.223, 0.022], STEELWORK, "615246")
                    hexhead(0.023, 0.045, 0.074, CAST, TAR)
                    box([0, 0.211, 0], [0.092, 0.039, 0.159], CAST, color)
            for sign in (-1, 1):
                rod([0, 0.46, 0.766 * sign], [0, 0.85, 0.793 * sign], 0.023, CAST, color, 8)
                with tr([0, 0.466, 0.766 * sign], RX(-pi / 2)):
                    drum(0.041, 0, 0.103, CAST, IRON, 9)
    for j in range(11):
        z = (j - 5) * 0.136
        box([0, 0.498, z], [0.833, 0.048, 0.127], WALNUT, colorvar(wood, 0.14))
        for s in (-1, 1):
            with tr([s * 0.344, 0.522, z], RX(-pi / 2)):
                hexhead(0.009, 0.001, 0.009, STEELWORK, GUN)
    for s in (-1, 1):
        for z, y in ((0.793, 0.85), (0.782, 0.681), (0.816, 0.463)):
            rod([-0.367, y, z * s], [0.367, y, z * s], 0.024, CAST, color, 9, caps=True)
        for dx in (-0.164, 0.164):
            beam([dx, 0.514, 0.764 * s], [dx, 0.857, 0.795 * s], 0.029, 0.028, CAST, color)
    rope(
        [
            [-0.261, 0.45, 0.81],
            [-0.253, 0.725, 1.013],
            [-0.237, 0.943, 1.13],
            [0, 0.961, 1.134],
            [0.237, 0.943, 1.13],
            [0.253, 0.725, 1.013],
            [0.261, 0.45, 0.81],
        ],
        0.023,
        CAST,
        color,
        10,
        5,
        up=Z,
    )
    rod([-0.221, 0.961, 1.134], [0.221, 0.961, 1.134], 0.031, GUM, "604326", 12)


def litter_bin(color, metal):
    with tr(O, RX(-pi / 2)):
        cap(0.189, 0, 0.055, CAST, color, 0.007, 18)
        drum(0.182, 0.054, 0.678, GUM, "322921", 23)
        drum(0.174, 0.057, 0.612, CAST, "44352b", 20, caps=True)
        for j in range(24):
            with tr(O, RZ(tau * j / 24)):
                box(
                    [0, 0.192, 0.367],
                    [0.046, 0.018, 0.641],
                    STEELWORK if metal else WALNUT,
                    colorvar(color, 0.105),
                )
        for y in (0.089, 0.522, 0.68):
            washer(0.212, 0.171, y - 0.013, y + 0.027, CAST, "4d473e", 24)
        for sign in (-1, 1):
            rod([0.192 * sign, 0, 0.691], [0.192 * sign, 0, 0.844], 0.021, CAST, TAR, 7)
        turn(
            [(0.221, 0.791), (0.228, 0.815), (0.211, 0.844), (0.122, 0.883), (0, 0.893)], ENAMEL, color, 26
        )
        cap(0.047, 0.886, 0.917, BRASS, "857054", 0.006, 9)


def press_sheet(issue, paper, title, accent):
    """Folded paper in the XY plane. Layout is generated, including the little woodcut."""
    ink = "3e352c"
    box([0, 0, -0.006], [0.245, 0.343, 0.012], DIAL, paper)
    sheet([0, 0.127, 0.0006], 0.223, 0.049, DIAL, accent)
    stamp([0, 0.127, 0.0012], title, min(0.041, 0.312 / len(title)), IVORY, 0.654)
    for y in (0.092, -0.109, -0.14):
        box([0, y, 0.0006], [0.219, 0.0018, 0.001], DIAL, ink)
    stamp([0, 0.071, 0.0011], issue, 0.022, ink, 0.68)
    box([0, 0.011, 0.0006], [0.213, 0.081, 0.001], ENAMEL, accent)
    if title in ("POST", "KURIER"):
        for j in range(9):
            x = (j - 4) * 0.022
            y = 0.018 + 0.035 * sin(j * 0.91 + 1.93) ** 2
            sheet([x, y * 0.5 - 0.026, 0.0014], 0.021, y, DIAL, "beaa82")
            if j in (3, 6):
                sheet([x - 0.003, y - 0.023, 0.0018], 0.004, 0.021, DIAL, CREAM)
    elif title == "ZEIT":
        poly([(-0.097, -0.022), (0.097, -0.022), (0.084, -0.006), (-0.088, -0.005)], 0.0015, 0, DIAL, IVORY)
        poly([(-0.044, -0.001), (0.038, 0), (0.059, 0.017), (-0.088, 0.017)], 0.0016, 0, DIAL, IVORY)
        for x in (-0.039, -0.014, 0.011):
            sheet([x, 0.028, 0.0016], 0.013, 0.018, DIAL, IVORY)
    else:
        poly(
            [(-0.101, -0.019), (-0.046, 0.029), (-0.012, 0.013), (0.023, 0.031), (0.084, -0.023)],
            0.0016,
            0,
            DIAL,
            "c8b188",
        )
        with tr([0.072, 0.022, 0.0011]):
            drum(0.014, 0, 0.001, DIAL, CREAM, 12, caps=True)
    for i in range(-1, 2):
        for j in range(8):
            w = 0.067 if j not in (2, 7) else 0.045
            box([i * 0.073 + (w - 0.067) * 0.5, -0.039 - 0.008 * j, 0.0008], [w, 0.0034, 0.001], DIAL, ink)
    stamp([0, -0.125, 0.001], "20 PF", 0.016, accent)
    for j in range(3):
        box([0, -0.147 - 0.006 * j, 0.0008], [0.208, 0.0031, 0.001], DIAL, ink)


def paper(title, issue, paper, accent):
    # Register on the underside so the paper can be stacked on a bench or counter.
    with tr(Y * 0.012, RX(-pi / 2)):
        press_sheet(issue, paper, title, accent)


def register():
    shell([0, 0.063, 0], [0.362, 0.126, 0.31], 0.021, 0.009, ENAMEL, "39544e")
    shell([0, 0.169, -0.053], [0.324, 0.168, 0.172], 0.027, 0.007, CAST, "31534b")
    with tr([0, 0.241, 0.001], RX(-0.196)):
        plaque(O, 0.193, 0.072, "efe4c8", "0.20", 0.047, TAR)
    for i in range(7):
        for j in range(3):
            with tr([0.041 * (i - 3), 0.15 - 0.007 * j, 0.045 + j * 0.039], RX(-pi / 2)):
                drum(0.017, 0, 0.009, BRASS, GILT, 10)
                drum(0.014, 0.009, 0.017, PHENOLIC, TAR if i < 5 else IVORY, 10, caps=True)
    box([0, 0.059, 0.157], [0.311, 0.069, 0.015], BRASS, "705535")
    with tr([0, 0.059, 0.174]):
        cap(0.018, -0.012, 0.013, BRASS, GILT, 0.004, 12)
    rod([-0.213, 0.158, -0.067], [-0.144, 0.158, -0.067], 0.018, BRASS, GILT, 9)
    rod([-0.212, 0.153, -0.066], [-0.211, 0.233, 0.041], 0.012, BRASS, GILT, 9)
    ball([-0.213, 0.233, 0.041], 0.022, WALNUT, "7c4c28")


def kiosk(frame, wood, trim, awning, title, closed):
    # Central selling window and fixed side displays. Roof rain cap and
    # lower timber panels turn the corners to permit a full reverse angle.
    box([0, 0.095, 0], [3.02, 0.19, 1.98], ZINC, "51473b")
    box([0, 0.194, 0], [3.113, 0.079, 2.079], CAST, frame)
    for s in (-1, 1):
        for d in (-1, 1):
            with tr([s * 1.436, 0, d * 0.912]):
                box([0, 1.397, 0], [0.146, 2.379, 0.146], ENAMEL, frame)
                for y, h in ((0.274, 0.082), (0.873, 0.106), (2.295, 0.09)):
                    box([0, y, 0], [0.184, h, 0.184], BRASS, "906943")
    for j in range(4):
        front = j == 0
        with tr(O, RY(j * pi / 2)):
            w = 2.877 if j % 2 == 0 else 1.821
            z = 0.91 if j % 2 == 0 else 1.436
            h = 0.68 if front else 2.101
            count = round(w / 0.131)
            box([0, 0.197 + h / 2, z - 0.066], [w, h, 0.035], WALNUT, "603726")
            for i in range(count):
                x = w * ((i + 0.5) / count - 0.5)
                box([x, 0.197 + h / 2, z], [w / count - 0.0038, h, 0.104], WALNUT, colorvar(wood, 0.147))
            for y, d, c in (
                (0.287, 0.142, frame),
                (0.794, 0.122, frame),
                (2.328, 0.115, frame),
                (2.404, 0.141, trim),
                (2.593, 0.228, frame),
            ):
                box([0, y, z], [w, 0.074, d], ENAMEL, c)
            if not front:
                with tr([0, 1.556, z + 0.074]):
                    box(O, [1.212, 1.268, 0.091], ENAMEL, frame)
                    box([0, 0, 0.045], [1.121, 1.181, 0.026], DIAL, "d3aa76")
                    stamp([0, 0.387, 0.059], "KAFFEE", 0.174, "673422", 0.751)
                    stamp([0, -0.418, 0.059], "30 PF", 0.121, "743b23", 0.758)
                    with tr(Z * 0.063):
                        torus(0.282, 0, 0.008, BRASS, "9a7642", 30, 4)
                        with tr([0.161, 0.0, 0]):
                            torus(0.071, 0.006, 0.02, DIAL, "633021", 21, 4)
                        poly(
                            [(-0.18, 0.063), (0.18, 0.063), (0.128, -0.132), (-0.122, -0.132)],
                            0.012,
                            0.008,
                            ENAMEL,
                            "733a24",
                        )
                        box([0, -0.16, 0.009], [0.418, 0.023, 0.012], DIAL, "643724")
                        for k in (-1, 0, 1):
                            rope(
                                [
                                    [k * 0.073, 0.092, 0.008],
                                    [k * 0.074 - 0.017, 0.131, 0.008],
                                    [k * 0.074 + 0.008, 0.167, 0.008],
                                    [k * 0.074, 0.203, 0.008],
                                ],
                                0.007,
                                DIAL,
                                IVORY,
                                5,
                                4,
                                up=Z,
                            )
    for k in (-1, 1):
        box([0, 1.971, k * 0.875], [2.751, 0.096, 0.106], CAST, frame)
    for y, c in [(0.889, wood), (0.942, trim)]:
        box([0, y, 0.871], [3.022, 0.052, 0.679], WALNUT if y < 0.93 else ZINC, c)
    box([0, 0.973, 1.197], [3.048, 0.019, 0.034], BRASS, "a77e42")
    for x in (-1.36, -0.712, 0.712, 1.36):
        box([x, 1.621, 0.896], [0.057, 1.312, 0.111], ENAMEL, frame)
    for j in range(3):
        y = 1.038 + 0.412 * j
        box([0, y, -0.618], [2.825, 0.036, 0.419], WALNUT, wood)
        x = -1.263
        while x < 1.239:
            w = rr(0.095, 0.186)
            h = rr(0.122, 0.345)
            box(
                [x + w * 0.5, y + 0.018 + 0.5 * h, -0.535],
                [w, h, 0.157],
                DIAL,
                pick([IVORY, trim, frame, "9b4533", "77503e"]),
            )
            box([x + w * 0.5, y + 0.038 + h * 0.59, -0.454], [w * 0.77, 0.048, 0.009], DIAL, "ccba91")
            x += w + 0.003
    for s in (-1, 1):
        for j in range(3):
            y = 1.251 + 0.334 * j
            box([s * 1.033, y - 0.152, 0.803], [0.622, 0.022, 0.184], WALNUT, wood)
            for d in (-1, 1):
                with tr([s * 1.033 + d * 0.135, y, 0.846], RX(-0.188)):
                    cover = pick(["264440", "9b3429", "36546b", "674131"])
                    press_sheet(
                        pick(["IM HAFEN", "REISE", "ABEND"]),
                        colorvar(IVORY, 0.139),
                        pick(["POST", "ZEIT", "SPORT"]),
                        cover,
                    )
            box([s * 1.033, y - 0.039, 0.913], [0.611, 0.019, 0.022], BRASS, GILT)
    if closed:
        for i in range(16):
            y = 1 + 0.061 * i
            box([0, y, 0.915], [1.404, 0.06, 0.052], ZINC, "746850")
        plaque([0, 1.421, 0.953], 0.647, 0.122, "8b3229", "GESCHLOSSEN", 0.066, CREAM)
    else:
        with tr([0.451, 0.968, 0.812], RY(-0.149)):
            register()
        for k in range(9):
            with tr([-0.441, 0.98 + 0.012 * k, 0.982], RY(0.12 + rr(-0.04, 0.04)) @ RX(-pi / 2)):
                if k == 8:
                    press_sheet("REISE", "dacaab", "KURIER", "763429")
                else:
                    box([0, 0, -0.006], [0.245, 0.343, 0.012], DIAL, colorvar("c6b89d", 0.156))
    for k in (-1, 1):
        with tr([0, 2.937, 0.944 * k], RY(0 if k == 1 else pi)):
            shell([0, 0, -0.045], [2.784, 0.397, 0.088], 0.049, 0.012, ENAMEL, frame)
            for x in (-1.015, 1.015):
                box([x, -0.213, -0.069], [0.087, 0.327, 0.088], CAST, frame)
            plaque(O, 2.707, 0.333, frame, title, min(0.228, 3.54 / len(title)), trim, pitch=0.829)
            for s in (-1, 1):
                with tr([1.197 * s, 0, 0.016]):
                    torus(0.059, 0, 0.006, BRASS, GILT, 14, 4)
    for y, w, d, h, c in [
        (2.452, 3.237, 2.22, 0.132, frame),
        (2.543, 3.419, 2.37, 0.054, trim),
        (2.612, 3.49, 2.415, 0.101, frame),
        (2.688, 3.552, 2.492, 0.071, "514c43"),
    ]:
        box([0, y, 0], [w, h, d], ZINC if y > 2.66 else ENAMEL, c)
    if awning:
        for s in (-1, 1):
            rod([s * 1.456, 1.859, 0.982], [s * 1.456, 2.277, 1.647], 0.016, STEELWORK, "735e41", 8)
        with tr([0, 2.353, 1.397], RX(0.264)):
            for j in range(-7, 8):
                x = 0.211 * j
                c = "964335" if j % 2 else IVORY
                box([x, 0, 0], [0.211, 0.018, 0.717], TEXTILE, c)
                with tr(X * x):
                    poly(
                        np.vstack(([-0.105, 0], arc2d(0, -0.072, 0.105, 0.052, pi, 2 * pi, 9), [0.105, 0])),
                        0.362,
                        0.011,
                        TEXTILE,
                        c,
                    )
    if not closed:
        for x in (-1.038, 1.038):
            beam([x, 2.411, 1.126], [x, 2.159, 1.352], 0.039, 0.044, CAST, frame)
        box([0, 2.152, 1.352], [2.566, 0.075, 0.132], CAST, frame)
        rod([-1.207, 2.101, 1.35], [1.207, 2.101, 1.35], 0.029, METER, "fff0ca", 10, caps=True)
