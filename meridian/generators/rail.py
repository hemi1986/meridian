"""An original suburban rail motor. Rail head at y=0, floor 1.10, cab faces +Z.

Body length 17.12 m excluding couplers. Side openings are real cutouts.
Door pairs move along the car, not through the sidewall. Wheels are separate.
"""

from .joinery import *

AXLES = (-7.15, -4.65, 4.65, 7.15)
BAYS = (-5.45, 0.0, 5.45)
WINDOWS = (
    (-7.241, 1.42),
    (-4.085, 1.10),
    (-2.725, 1.10),
    (-1.365, 1.10),
    (1.365, 1.10),
    (2.725, 1.10),
    (4.085, 1.10),
    (7.241, 1.42),
)
BLACK = "242526"
SEAL = "211f1a"
CORN = "deac53"
OXIDE_RED = "922b27"
TRIM = "362b24"
RIM = "b1a38e"


def headlamp(beam):
    # The cast bowl, plated rims, two adjusters and fluted glass are separate.
    turn(
        [
            (0.02, -0.018),
            (0.113, -0.018),
            (0.144, 0.02),
            (0.139, 0.086),
            (0.122, 0.114),
            (0.10, 0.117),
            (0.093, 0.029),
        ],
        CAST,
        BLACK,
        44,
    )
    torus(0.127, 0.103, 0.015, ENAMEL, "383732", 44)
    torus(0.111, 0.118, 0.0085, CHROME, "dcc8aa", 48)
    drum(0.108, 0.105, 0.114, CHROME, "cbbb94" if beam else "777873", 32)
    if beam:
        # Keep the hot filament and a cooler, translucent rim in HDR.
        # Coordinates belong to this reflector even when the car moves.
        a = np.linspace(0, tau, 49)[None, :]
        b = np.linspace(0, pi / 2, 17)[:, None]
        r = np.cos(b)
        dome = coord(r * np.sin(a), -r * np.cos(a), np.sin(b))
        hue = 0.31 + 0.76 * np.exp(-4.2 * r * r) + 0.052 * np.cos(35 * r) + 0.038 * np.cos(24 * a) * r**2
        grid(
            dome * [0.105, 0.105, 0.021] + Z * 0.115,
            LIGHT,
            hue[..., None] * rgb("ffdfaa"),
            n=unit(dome / [0.105, 0.105, 0.021]),
        )
    else:
        ball([0, 0, 0.115], [0.105, 0.105, 0.021], GLASS, "536065", 32, 10)
    for i in range(-8, 9):
        x = i * 0.0112
        y = sqrt(0.102**2 - x * x)
        pts = np.array(
            [
                [x, v, 0.115 + 0.0209 * sqrt(max(0, 1 - (v * v + x * x) / 0.105**2))]
                for v in np.linspace(-y, y, 9)
            ]
        )
        tube(pts, 0.00115, METER if beam else ZINC, "dda764" if beam else "827c70", 4, up=X)
    for s in (-1, 1):
        screw([s * 0.143, 0, 0.079], 0.009, GUN)
    with tr([0, 0.12, 0.064], RX(-pi / 2)):
        hexhead(0.012, 0, 0.033, STEELWORK, GUN)


def trumpet(p):
    with tr(p):
        turn(
            [
                (0.012, 0),
                (0.04, 0.023),
                (0.041, 0.045),
                (0.032, 0.053),
                (0.024, 0.12),
                (0.04, 0.19),
                (0.072, 0.24),
                (0.079, 0.25),
                (0.074, 0.262),
                (0.067, 0.253),
                (0.035, 0.19),
                (0.022, 0.14),
            ],
            BRASS,
            "94784e",
            24,
        )
        drum(0.023, 0.12, 0.144, GUM, SEAL, 18)


def coupling():
    shell([0, 0, 0.136], [0.386, 0.26, 0.56], 0.03, 0.024, CAST, "35302b", 3)
    with tr([0, 0, 0.35]):
        shell([0, 0, 0.048], [0.525, 0.342, 0.158], 0.068, 0.022, CAST, "5e554a", 4)
        torus(0.114, 0.129, 0.013, STEELWORK, "675f52", 24, 5)
        with tr([-0.104, 0, 0.097]):
            turn(
                [
                    (0.11, 0),
                    (0.117, 0.025),
                    (0.111, 0.074),
                    (0.073, 0.159),
                    (0.061, 0.177),
                    (0.024, 0.163),
                    (0.025, 0.107),
                ],
                STEELWORK,
                "6b6458",
                18,
            )
        with tr([0.114, -0.01, 0.115]):
            washer(0.111, 0.085, 0, 0.068, STEELWORK, "847768", 22)
            drum(0.085, 0.01, 0.017, GUM, RUBBER, 18)
        for i in (-1, 1):
            box([i * 0.18, -0.226, 0.07], [0.093, 0.135, 0.18], CAST, IRON)
            hexhead(0.021, 0.158, 0.174, STEELWORK, NICKEL)
        box([0, 0.192, 0.054], [0.325, 0.051, 0.157], CAST, "372f2a")
        for i in range(-4, 5):
            box([0.032 * i, 0.193, 0.141], [0.022, 0.026, 0.015], BRASS, "827458")
    for s in (-1, 1):
        with tr([0.612 * s, 0.004, 0]):
            drum(0.094, -0.056, 0.113, CAST, IRON, 14)
            drum(0.039, 0.108, 0.223, ZINC, GUN, 16)
            torus(0.056, 0.118, 0.012, BRASS, NICKEL, 16, 5)
            rope(
                [
                    [0, 0, 0.21],
                    [s * 0.029, -0.174, 0.241],
                    [-s * 0.16, -0.30, 0.26],
                    [-s * 0.283, -0.085, 0.356],
                ],
                0.029,
                GUM,
                RUBBER,
                9,
                10,
            )
            box([-s * 0.28, -0.091, 0.356], [0.108, 0.109, 0.123], STEELWORK, RUSSET)
            box([s * 0.069, 0.028, 0.165], [0.141, 0.03, 0.025], ENAMEL, "c74624")
            for x in (-0.11, 0.11):
                with tr([x, 0.082, 0.006]):
                    hexhead(0.018, 0.012, 0.031, STEELWORK, GUN)


def windscreen(width, driver):
    jamb(width, 1.046, 0.102, 0.056, ENAMEL, "cc994a")
    seal(width, 1.046, 0.102, STEELWORK, "898479", width=0.056)
    if driver:
        # Pivot, arm, blade carrier and rubber wiper.
        with tr([-0.22, 0.556, 0]):
            drum(0.029, 0, 0.077, ZINC, RIM, 12)
            hexhead(0.023, 0.072, 0.089)
        beam([-0.22, 0.556, 0.071], [0.005, -0.04, 0.082], 0.019, 0.025, GUM, "1e2426")
        beam([-0.18, 0.54, 0.07], [0.035, -0.028, 0.079], 0.011, 0.011, STEELWORK, GUN)
        with tr([0.018, -0.04, 0.066], RZ(0.326)):
            box(O, [0.026, 0.65, 0.023], GUM, "222529")
            box(Z * 0.018, [0.013, 0.48, 0.015], STEELWORK, "605e55")
            for y in (-0.144, 0.137):
                box([0, y, 0.011], [0.034, 0.036, 0.025], STEELWORK, GUN)


def front(paint, cream, route, number, lit, primary):
    # Built in the nominal face plane. Three lights, a chamfered headboard
    # and individual rubber seals sit forward of the 56 mm metal shell.
    w = 2.686
    for y0, y1, color in [(0.938, 1.901, paint), (1.901, 1.967, cream), (3.013, 3.349, cream)]:
        box([0, (y0 + y1) / 2, -0.028], [w, y1 - y0, 0.056], LIVERY, color, step=0.19)
    x0 = -w / 2
    for x, breadth in [(-0.871, 0.735), (0, 0.738), (0.871, 0.735)]:
        x1 = x - breadth / 2
        box([(x0 + x1) / 2, 2.49, -0.028], [x1 - x0, 1.046, 0.056], LIVERY, cream, step=0.13)
        x0 = x + breadth / 2
        with tr([x, 2.49, 0]):
            windscreen(breadth, abs(x) > 0.1)
    box([(x0 + w / 2) / 2, 2.49, -0.028], [w / 2 - x0, 1.046, 0.056], LIVERY, cream, step=0.13)
    for y, thick, c in [
        (1.878, 0.052, TRIM),
        (1.912, 0.012, "b89961"),
        (1.838, 0.012, "d2b279"),
        (1.117, 0.027, TRIM),
        (1.08, 0.017, TRIM),
        (3.265, 0.042, TRIM),
    ]:
        box([0, y, 0.013], [w, thick, 0.032], ENAMEL, c, step=0.2)
    for y in [1.158, 1.798, 3.218]:
        rivet_strip([-1.302, y, 0.001], X * 0.1085, 25, LIVERY, paint if y < 1.85 else cream, 0.0105)
    for s in (-1, 1):
        with tr([s * 0.93, 1.404, 0.008]):
            headlamp(lit and primary)
        with tr([s * 1.163, 1.655, 0.006]):
            cap(0.068, 0, 0.051, ENAMEL, BLACK, 0.012, 24)
            torus(0.054, 0.051, 0.004, CHROME, RIM, 26)
            ball(Z * 0.055, [0.052, 0.052, 0.025], LIGHT if not primary and lit else GLASS, "9b210f", 16)
        with tr([s * 0.47, 1.409, 0.002]):
            box([0, 0, 0.004], [0.214, 0.29, 0.015], GUM, BLACK)
            for i in range(7):
                beam(
                    [-0.096, i * 0.034 - 0.111, 0.014],
                    [0.096, i * 0.034 - 0.111, 0.014],
                    0.028,
                    0.014,
                    LIVERY,
                    paint,
                    0.43,
                )
        with tr([s * 1.28, 1.532, 0]):
            tube(
                [
                    [0, -0.254, 0],
                    [0, -0.227, 0.061],
                    [0, -0.178, 0.075],
                    [0, 0.451, 0.075],
                    [0, 0.494, 0.055],
                    [0, 0.51, 0],
                ],
                0.015,
                BRASS,
                "a69676",
                9,
                up=X,
            )
        box([s * 0.793, 0.831, -0.045], [1.101, 0.215, 0.225], CAST, "38332c")
        box([s * 0.78, 0.855, 0.075], [1.054, 0.06, 0.02], ENAMEL, "6b3f2a")
        for k in range(6):
            with tr([s * (0.355 + 0.168 * k), 0.852, 0.082]):
                hexhead(0.024, 0, 0.018, STEELWORK, GUN)
        for j in range(4):
            box([s * 0.88, 0.475 + j * 0.054, -0.057], [0.793, 0.025, 0.139], CAST, "35302a")
        for x in [0.589, 1.18]:
            box([s * x, 0.559, 0.01], [0.039, 0.332, 0.038], STEELWORK, GUN)
    plaque([0, 1.299, 0.004], 0.586, 0.145, BLACK, number, 0.087, "e8e1cd", pitch=0.635)
    # Winged brass insignia and two small class marks.
    with tr([0, 1.596, 0.017]):
        for s in (-1, 1):
            for i in range(3):
                beam(
                    [s * 0.062, 0.008 - 0.029 * i, 0.003],
                    [s * (0.286 - 0.062 * i), 0.061 - 0.048 * i, 0.01],
                    0.014,
                    0.016,
                    BRASS,
                    "cc9f58",
                )
        torus(0.083, 0, 0.009, BRASS, "dab176", 30)
        stamp(Z * 0.012, "N", 0.115, "edd6a0")
    shell([0, 3.237, 0.028], [1.699, 0.385, 0.149], 0.07, 0.024, CAST, TRIM)
    shell([0, 3.237, 0.102], [1.595, 0.302, 0.027], 0.044, 0.009, FASCIA, "1b2221", 4)
    stamp([0, 3.243, 0.116], route, 0.208, "fff4d5", 0.68)
    for x in (-0.819, 0.819):
        screw([x, 3.237, 0.102], 0.012, GUN)
    if primary:
        for x in (-1, 1):
            trumpet([x * 0.998, 3.296, -0.059])
    with tr([0, 0.79, 0]):
        coupling()


def leaf(side, paint, cream, secondary=False):
    """One leaf facing +Z with origin at the centre seam on the saloon floor."""
    k = 0.332 * side
    with tr([k, 0, 0]):
        shell([0, 0.424, 0], [0.655, 0.826, 0.072], 0.017, 0.006, LIVERY, paint, 2)
        box([0, 0.855, 0], [0.655, 0.036, 0.068], LIVERY, cream)
        box([0, 1.99, 0], [0.655, 0.17, 0.07], LIVERY, cream)
        for s in (-1, 1):
            box([s * 0.288, 1.389, 0], [0.079, 1.032, 0.07], LIVERY, cream, step=0.17)
        with tr([0, 1.389, 0.035]):
            jamb(0.497, 1.032, 0.078, 0.07, LIVERY, cream)
            seal(0.497, 1.032, 0.078, STEELWORK, "ada690", width=0.034)
        box([-side * 0.326, 1.044, 0], [0.012, 2.066, 0.081], GUM, "2a221c")
        box([0, 0.779, 0.04], [0.642, 0.052, 0.022], ENAMEL, TRIM)
        box([0, 0.805, 0.053], [0.639, 0.008, 0.006], BRASS, "c4af86")
        shell([0, 0.146, 0.039], [0.607, 0.192, 0.014], 0.014, 0.005, ZINC, "978c76", 2)
        profile_loop_at = [(0.002, 0.041), (0.0, 0.049), (-0.012, 0.051), (-0.02, 0.04)]
        with tr([0, 0.458, 0]):
            profile_loop(0.51, 0.315, 0.044, profile_loop_at, LIVERY, paint)
        with tr([-0.205 * side, 1.13, 0.036]):
            shell(O, [0.06, 0.36, 0.025], 0.018, 0.007, BRASS, "aa8f5a", 3)
            tube(
                [
                    [0, -0.134, 0],
                    [0, -0.13, 0.045],
                    [0, -0.11, 0.061],
                    [0, 0.11, 0.061],
                    [0, 0.13, 0.045],
                    [0, 0.134, 0],
                ],
                0.014,
                BRASS,
                "c69957",
                10,
                up=X,
            )
            if not secondary:
                for y in (-0.159, 0.159):
                    screw([0, y, 0.014], 0.006, GUN)
        if side > 0:
            plaque([0, 1.994, 0.036], 0.47, 0.085, "e9ddd2", "EINSTIEG", 0.049, "402e27")
        if not secondary:
            for y in (0.072, 0.219):
                rivet_strip([-0.265, y, 0.047], X * 0.1325, 5, ZINC, NICKEL, 0.006)
            rivet_strip([-0.293, 0.28, 0.036], Y * 0.091, 6, LIVERY, paint, 0.009)
        # Recessed pull on the inside. It passes within the narrow clearance
        # between the coach and the sliding leaf, including its window seal.
        with tr([-0.296 * side, 1.115, -0.036], RY(pi)):
            shell(O, [0.052, 0.286, 0.008], 0.014, 0.004, BRASS, "977241", 3)
            shell(Z * 0.0045, [0.028, 0.24, 0.003], 0.011, 0.001, GUM, "352821", 2)
            for y in (-0.133, 0.133):
                screw([0, y, 0.004], 0.003, RIM)


def leaves(hand, paint, cream):
    for x in BAYS:
        with tr(X * x):
            leaf(-1 if hand == "left" else 1, paint, cream)


def flank(paint, cream, opening, detailed):
    # Local +Z points outwards. Seven wall panels between the door pockets.
    z = -0.04
    for a, b in [(-8.393, -6.12), (-4.78, -0.67), (0.67, 4.78), (6.12, 8.393)]:
        x = (a + b) * 0.5
        w = b - a
        box([x, 1.42, z], [w, 0.963, 0.08], LIVERY, paint, step=0.245)
        box([x, 1.942, z], [w, 0.081, 0.08], LIVERY, cream, step=0.21)
        box([x, 3.1515, z], [w, 0.345, 0.08], LIVERY, cream, step=0.21)
        # Beading and the brass flash line just below the window sills.
        for y, thick, c in [
            (1.878, 0.052, TRIM),
            (1.912, 0.012, "b89961"),
            (1.838, 0.012, "d2b279"),
            (1.117, 0.027, TRIM),
            (1.08, 0.017, TRIM),
        ]:
            box([x, y, 0.009], [w, thick, 0.021], ENAMEL, c, step=0.27)
        if detailed:
            for y in (1.157, 1.8):
                count = floor(w / 0.134)
                rivet_strip(
                    [a + 0.075, y, 0.001], X * ((w - 0.15) / (count - 1)), count, LIVERY, paint, 0.011
                )
        plaque([x, 1.557, 0.005], 0.38, 0.242, paint, "II", 0.142, "e7d5ac", raised=False)
        last = a
        for offset, width in WINDOWS:
            if a < offset < b:
                gap = offset - width / 2 - last
                box([last + 0.5 * gap, 2.48075, z], [gap, 0.9965, 0.08], LIVERY, cream, step=0.195)
                last = offset + width / 2
                with tr([offset, 2.48075, 0]):
                    jamb(width, 0.9965, 0.081, 0.08, LIVERY, cream)
                    seal(width, 0.9965, 0.081, ZINC, RIM, width=0.041, n=3)
                    box([0, 0.222, -0.025], [width, 0.043, 0.073], BRASS, "9d885f")
                    box([0, 0.23, 0.012], [width, 0.009, 0.004], CHROME, "989182")
                    box([0, -0.519, 0.005], [width + 0.072, 0.026, 0.067], STEELWORK, "7e7565")
                    if detailed:
                        for k in (-1, 1):
                            box(
                                [k * (width / 2 - 0.078), 0.178, -0.014],
                                [0.046, 0.048, 0.045],
                                BRASS,
                                "bdab89",
                            )
        box([(last + b) / 2, 2.48075, z], [b - last, 0.9965, 0.08], LIVERY, cream, step=0.19)
    for x in BAYS:
        with tr([x, 1.1, 0]):
            box([0, -0.081, -0.035], [1.34, 0.161, 0.106], STEELWORK, GUN)
            box([0, 2.15, -0.04], [1.342, 0.148, 0.08], LIVERY, cream)
            box([0, -0.022, 0.028], [1.412, 0.041, 0.161], ZINC, NICKEL)
            for i in range(6):
                box([0, -0.003, 0.009 + i * 0.018], [1.371, 0.008, 0.008], STEELWORK, "746554")
            box([0, 2.103, 0.053], [2.774, 0.053, 0.138], CAST, IRON)
            box([0, 2.137, 0.062], [2.843, 0.071, 0.126], LIVERY, cream)
            box([0, 2.096, 0.125], [2.782, 0.011, 0.014], BRASS, RIM)
            for side in (-1, 1):
                box([side * 0.665, 1.036, -0.02], [0.021, 2.072, 0.106], GUM, "251f1b")
                tube(
                    [
                        [side * 0.708, 0.321, -0.074],
                        [side * 0.708, 0.321, -0.155],
                        [side * 0.708, 0.36, -0.18],
                        [side * 0.708, 1.718, -0.18],
                        [side * 0.708, 1.766, -0.144],
                        [side * 0.708, 1.766, -0.076],
                    ],
                    0.0175,
                    BRASS,
                    "c1a477",
                    10,
                    up=X,
                )
                if not opening:
                    with tr(Z * 0.071):
                        leaf(side, paint, cream, True)
            with tr([0, 2.164, 0.121]):
                ball(O, [0.034, 0.024, 0.021], GLASS, "db7c19", 10)
    box([0, 3.295, 0.017], [16.785, 0.073, 0.064], ENAMEL, TRIM, step=0.3)
    box([0, 0.979, 0.012], [16.783, 0.065, 0.044], CAST, BLACK, step=0.35)


def axle():
    # Nominal 900 mm treads on 1435 mm track. Flanges run inside the rail heads.
    rod(-X * 0.988, X * 0.988, 0.077, STEELWORK, "554c41", 12, caps=True)
    for side in (-1, 1):
        with tr(O, RY(side * pi / 2)):
            turn(
                [
                    (0.061, 0.712),
                    (0.218, 0.713),
                    (0.36, 0.697),
                    (0.452, 0.685),
                    (0.471, 0.69),
                    (0.475, 0.706),
                    (0.45, 0.721),
                    (0.45, 0.81),
                    (0.433, 0.82),
                    (0.38, 0.82),
                    (0.361, 0.775),
                    (0.259, 0.766),
                    (0.134, 0.823),
                    (0.067, 0.839),
                    (0.061, 0.712),
                ],
                STEELWORK,
                "72685c",
                48,
                smooth=False,
            )
            turn([(0.447, 0.723), (0.451, 0.729), (0.451, 0.794), (0.449, 0.801)], CHROME, "bdb5a8", 56)
            drum(0.142, 0.802, 0.858, CAST, "473e38", 24)
            for k in range(8):
                with tr(RZ(k * tau / 8) @ (Y * 0.112)):
                    hexhead(0.014, 0.857, 0.878)
            box([0, 0.235, 0.787], [0.022, 0.132, 0.029], ENAMEL, "bd995f")


def lower():
    # Bogies, journal boxes, dampers, spring leaves and service trunking.
    box([0, 0.933, 0], [2.824, 0.218, 16.938], CAST, "302e2b", step=0.49)
    for s in (-1, 1):
        box([s * 1.257, 0.804, 0], [0.195, 0.214, 16.91], CAST, "242222")
        for z in (-5.9, 5.9):
            with tr([s * 1.003, 0.481, z], RY(s * pi / 2)):
                box([0, 0.058, 0], [3.62, 0.243, 0.236], CAST, "3a3832")
                for x in (-1.25, 1.25):
                    shell([x, 0, 0.104], [0.492, 0.401, 0.163], 0.064, 0.026, CAST, "504941", 3)
                    with tr([x, 0, 0.181]):
                        cap(0.155, 0, 0.063, CAST, "393e3d", 0.012, 18)
                        for k in range(5):
                            with tr(RZ(k * tau / 5) @ (Y * 0.118)):
                                hexhead(0.019, 0.059, 0.084)
                for x in (-0.6, 0.6):
                    for j in range(6):
                        box(
                            [x, -0.171 + 0.033 * j, 0.151],
                            [0.67 + 0.067 * j, 0.024, 0.084],
                            STEELWORK,
                            "493c36",
                        )
                    box([x, -0.078, 0.204], [0.151, 0.214, 0.057], CAST, "342f2b")
                for sign in (-1, 1):
                    box([sign * 0.964, 0.275, 0.015], [0.088, 0.35, 0.19], CAST, GUN)
        for z in (-3.377, -1.272, 0.421, 2.753):
            with tr([s * 1.067, 0.551, z], RY(s * pi / 2)):
                box([0, 0, -0.266], [1.273, 0.531, 0.714], CAST, "3f413f")
                for y in (-0.216, -0.131, -0.046, 0.039, 0.124, 0.209):
                    box([0, y, 0.098], [1.235, 0.048, 0.04], ZINC, GUN)
        rod([s * 1.346, 0.706, -7.3], [s * 1.346, 0.706, 7.3], 0.033, STEELWORK, "665147", 9)


def inside(detailed, seat):
    # Continuous lino floor, timber stiles and the lit passenger ceiling.
    box([0, 1.068, 0], [2.86, 0.064, 16.871], GUM, "72634b", step=0.24)
    box([0, 3.267, 0], [2.849, 0.063, 16.841], ENAMEL, "dec7a0", step=0.24)
    for s in (-1, 1):
        with tr([s * 1.374, 0, 0], RY(s * pi / 2)):
            for a, b in [(-8.409, -6.12), (-4.78, -0.67), (0.67, 4.78), (6.12, 8.409)]:
                w = b - a
                x = 0.5 * (a + b)
                box([x, 1.533, 0.006], [w, 0.845, 0.067], WALNUT, "915d35")
                box([x, 1.959, -0.01], [w, 0.041, 0.135], WALNUT, "6b3b20")
                box([x, 3.097, 0.01], [w, 0.206, 0.07], WALNUT, "885e35")
            # Longitudinal seats flanking the centre entrance.
            for x in (-2.72, 2.72):
                box([x, 1.302, -0.256], [3.62, 0.4, 0.512], WALNUT, "784129", step=0.35)
                for j in range(7):
                    k = x + (j - 3) * 0.517
                    if detailed:
                        with tr([k, 1.54, -0.27], RX(pi / 2)):
                            shell(O, [0.508, 0.514, 0.106], 0.039, 0.02, TEXTILE, colorvar(seat, 0.084), 4)
                        shell([k, 1.792, -0.075], [0.508, 0.485, 0.127], 0.052, 0.024, TEXTILE, seat, 4)
                    else:
                        box([k, 1.54, -0.26], [0.506, 0.098, 0.524], TEXTILE, seat)
                        box([k, 1.793, -0.075], [0.508, 0.49, 0.123], TEXTILE, seat)
                for sign in (-1, 1):
                    k = x + sign * 1.887
                    box([k, 1.547, -0.26], [0.073, 0.889, 0.57], WALNUT, "8a5432")
                    rod([k, 1.81, -0.518], [k, 3.238, -0.518], 0.017, CHROME, "a29578", 10)
                    box([k, 1.996, -0.253], [0.084, 0.062, 0.601], BRASS, "b59560")
                rod([x - 1.888, 2.845, -0.514], [x + 1.888, 2.845, -0.514], 0.017, BRASS, "c9a770", 9)
                if detailed:
                    for k in range(-3, 4):
                        u = x + k * 0.51
                        box([u, 2.786, -0.514], [0.026, 0.111, 0.032], GUM, "694128")
                        with tr([u, 2.691, -0.514], RY(pi / 2)):
                            torus(0.071, 0, 0.011, PHENOLIC, "e5cdaa", 32, 7)
    for z in np.arange(-7.2, 8, 1.8):
        # Frosted covers retain a warm glow along the entire ceiling.
        with tr([0, 3.237, z], RX(pi / 2)):
            drum(0.213, 0, 0.055, BRASS, "be944a", 20)
            ball(Z * 0.055, [0.192, 0.192, 0.076], METER, "ffde96", 18, 6)
    for side in (-1, 1):
        with tr([0, 1.1, side * 6.654], RY(0 if side > 0 else pi)):
            box([0, 0.61, 0], [2.817, 1.22, 0.079], WALNUT, "79472b")
            for x in (-1.207, -0.392, 0.392, 1.207):
                box([x, 1.657, 0], [0.117, 0.871, 0.078], WALNUT, "67442b")
            box([0, 2, 0], [2.823, 0.265, 0.082], WALNUT, "88613a")
            with tr([0, 2, -0.048], RY(pi)):
                plaque(O, 1.399, 0.143, "e8dcbe", "NORDKAI    /    07", 0.083, BLACK)
            box([0, 0.831, 1.369], [2.34, 0.156, 0.618], CAST, "34302b")
            for x in (-0.69, -0.38, 0.19, 0.59):
                with tr([x, 0.92, 1.334], RX(-pi / 2)):
                    drum(0.073, 0, 0.082, ZINC, IRON, 14)
            if detailed:
                rod([0.468, 0.865, 1.365], [0.627, 1.045, 1.268], 0.021, BRASS, NICKEL, 9)
                ball([0.626, 1.045, 1.268], 0.042, PHENOLIC, BLACK)
                shell([0.817, 1.011, 0.471], [0.443, 0.59, 0.109], 0.071, 0.029, GUM, "4e3827")
                rod([0.817, 0.05, 0.611], [0.817, 0.801, 0.611], 0.066, STEELWORK, GUN, 9)
                box([0.817, 0.732, 0.638], [0.483, 0.136, 0.48], GUM, "503628")


def crown(cream):
    angles = np.linspace(0, pi, 39)
    cross = np.stack([np.cos(angles) * 1.525, 3.319 + 0.582 * np.sin(angles)], axis=1)
    lengths = np.linspace(-8.477, 8.477, 35)
    shell_pts = np.array([np.c_[cross, np.full(len(cross), z)] for z in lengths])
    grid(shell_pts, ZINC, "65625c")
    for s in (-1, 1):
        with tr(O, RY(0 if s == 1 else pi)):
            poly(cross, 8.493, 0.03, LIVERY, cream)
            tube(np.c_[cross, np.full(len(cross), 8.5)], 0.039, CAST, "353532", 7, up=Z)
            rod([1.511, 3.307, -8.416], [1.511, 3.307, 8.416], 0.034, STEELWORK, "54504b", 9)
    for z in np.linspace(-7.88, 7.88, 12):
        tube(np.c_[cross, np.full(len(cross), z)], 0.018, STEELWORK, "6e685f", 6, up=Z)
    for z in [-6, -4, -2, 0, 2, 4, 6]:
        with tr([0, 3.885, z], RX(-pi / 2)):
            drum(0.179, -0.05, 0.077, CAST, GUN, 16)
            drum(0.188, 0.061, 0.092, GUM, BLACK, 16)
            ball(Z * 0.095, [0.236, 0.236, 0.078], ZINC, "6a6964", 16, 6)
    for s in (-1, 1):
        for z in (-7.15, -3.9, 3.9, 7.15):
            box([s * 0.27, 3.952, z], [0.133, 0.116, 0.27], CAST, GUN)
        rod([s * 0.277, 3.997, -7.176], [s * 0.277, 3.997, 7.176], 0.024, STEELWORK, "584f4a", 8, caps=True)


def motor(paint, cream, seat, route, number, opening, lit):
    lower()
    for side in (-1, 1):
        with tr([1.486 * side, 0, 0], RY(side * pi / 2)):
            flank(paint, cream, opening and side > 0, side > 0)
        with tr([0, 0, side * 8.536], RY(0 if side > 0 else pi)):
            front(paint, cream, route, number, lit, side > 0)
            for s in [-1, 1]:
                with tr([s * 1.343, 0, -0.143], np.diag([s, 1, 1])):
                    for y0, y1, c in [(0.938, 1.9, paint), (1.90, 3.32, cream)]:
                        for rad, rev in ((0.143, False), (0.064, True)):
                            pts = np.array(
                                [
                                    [[sin(a) * rad, y, cos(a) * rad] for a in np.linspace(0, pi / 2, 10)]
                                    for y in np.linspace(y0, y1, 8)
                                ]
                            )
                            grid(pts, LIVERY, c, flip=rev)
                    for y, r, t, c in [
                        (1.878, 0.154, 0.023, TRIM),
                        (1.12, 0.152, 0.014, TRIM),
                        (3.292, 0.162, 0.026, TRIM),
                    ]:
                        tube(
                            [[sin(a) * r, y, cos(a) * r] for a in np.linspace(0, pi / 2, 9)],
                            t,
                            ENAMEL,
                            c,
                            7,
                            up=Y,
                        )
    crown(cream)
    inside(opening, seat)


def sleeper():
    box([0, -0.238, 0], [2.569, 0.154, 0.237], WALNUT, "504134")
    for s in (-1, 1):
        with tr([0.751 * s, -0.165, 0], RX(-pi / 2)):
            box(O, [0.306, 0.182, 0.027], CAST, "544035")
            for sign in (-1, 1):
                with tr(X * sign * 0.113):
                    drum(0.043, 0.008, 0.027, CAST, "695347", 6)
                    drum(0.025, 0.026, 0.057, STEELWORK, GUN, 6)


def way(length):
    # The running edge is ±.7175, with a continuous polished rail head.
    box([0, -0.515, 0], [3.364, 0.421, length], CONCRETE, "554d44", step=0.61)
    sleeper_template = template(sleeper)
    count = round(length / 0.64)
    for i in range(count):
        z = length * ((i + 0.5) / count - 0.5)
        reuse(sleeper_template, [0, 0, z], RY(rr(-0.005, 0.005)))
    for s in (-1, 1):
        with tr(X * s * 0.751):
            for yc, w, h in [(-0.141, 0.163, 0.024), (-0.084, 0.023, 0.09), (-0.027, 0.067, 0.048)]:
                box([0, yc, 0], [w, h, length], CAST, "674739", step=0.56)
            box([0, -0.002, 0], [0.067, 0.004, length], CHROME, "ada69a", step=0.56)
            for z in np.arange(2 - length / 2, length / 2, 7):
                box([0.028 * s, -0.077, z], [0.03, 0.069, 0.521], STEELWORK, "674939")
                for k in (-0.193, -0.082, 0.082, 0.193):
                    rod(
                        [-0.056, -0.077, z + k], [0.056, -0.077, z + k], 0.023, STEELWORK, GUN, 6, caps=True
                    )
    # Individual fragments break the otherwise unoccluded plane between ties.
    count = int(length * 112)
    p = np.array(
        [
            [0, 0.7, 0],
            [-0.71, 0.19, -0.66],
            [0.86, 0.42, -0.57],
            [0.65, 0.18, 0.63],
            [-0.44, 0.14, 0.77],
            [0, -0.52, 0],
        ]
    )
    triangles = np.array(
        [[0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 1, 4], [1, 2, 5], [2, 3, 5], [3, 4, 5], [4, 1, 5]]
    )
    q = p[triangles]
    scale = np.random.uniform([0.034, 0.046, 0.039], [0.137, 0.135, 0.122], (count, 1, 1, 3))
    r = np.random.uniform(-pi, pi, (count, 1, 1))
    v = (q[None] + np.random.uniform(-0.255, 0.255, (count, 6, 3))[:, triangles]) * scale
    x = v[:, :, :, 0] * np.cos(r) + v[:, :, :, 2] * np.sin(r)
    v[:, :, :, 2] = v[:, :, :, 2] * np.cos(r) - v[:, :, :, 0] * np.sin(r)
    v[:, :, :, 0] = x
    center = np.random.uniform(
        [-1.54, -0.352, -length * 0.5 + 0.15], [1.54, -0.285, length * 0.5 - 0.15], (count, 1, 1, 3)
    )
    points = v + center
    normal = unit(np.cross(points[:, :, 1] - points[:, :, 0], points[:, :, 2] - points[:, :, 0]))
    colors = rgb("685d50") * np.random.uniform(0.49, 1.33, (count, 1, 1, 1))
    emit(
        points,
        np.arange(count * 24).reshape(-1, 3),
        np.broadcast_to(normal[:, :, None, :], points.shape),
        CONCRETE,
        np.broadcast_to(colors, points.shape),
        [0, 0],
    )
