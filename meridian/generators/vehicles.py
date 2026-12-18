"""Paired active and passive port standard, automated ferry and modular tug."""

from .hardware import *


def flange(active=False):
    """Facing +Z. End face at z = 0. Active and passive sides share a bore."""
    drum(1.411, -0.846, -0.174, ALLOY, LEAD)
    for z in (-0.762, -0.608, -0.454):
        collar(1.49, z, 0.124, 0.088, STEEL, DURAL, 80)
    for z in (-0.677, -0.523, -0.369):
        torus(1.426, z, 0.042, STEEL, GRAPHITE, 80)
    drum(1.057, -0.199, -0.141, PAINT, COLD, 72)
    collar(1.132, -0.069, 0.137, 0.129, STEEL, LEAD, 88)
    collar(1.316, -0.052, 0.169, 0.104, STEEL, SILVER, 88)
    collar(1.728, -0.103, 0.372, 0.171, ALLOY, DURAL, 88)
    torus(1.343, -0.027, 0.023, STEEL, RUBBER, 88)
    torus(1.678, -0.023, 0.014, STEEL, CHALK, 88)
    for i, r in enumerate(radial(40)):
        with tr(O, r):
            with tr([0, 1.576, -0.018]):
                drum(0.047, -0.021, 0.009, ALLOY, GRAPHITE, 8)
                drum(0.034, 0.009, 0.017, STEEL, SILVER, 6)
            if i % 5 == 1:
                box([0, 1.724, -0.094], [0.244, 0.018, 0.151], PAINT, SAFFRON if active else VERMILION)
            if i % 2 == 0:
                box([0, 1.421, -0.024], [0.127, 0.075, 0.016], STEEL, LEAD)
    for i, r in enumerate(radial(8, pi / 8)):
        with tr(O, r):
            casing([0, 0.863, -0.111], [0.41, 0.173, 0.066], ALLOY, LEAD, 0.031, 0.009)
            box([0, 0.86, -0.07], [0.264, 0.063, 0.029], STEEL, SILVER)
            if not active:
                box([0, 1.485, -0.305], [0.226, 0.141, 0.184], ALLOY, DURAL)
    collar(0.74, -0.133, 0.106, 0.064, PAINT, SHELL, 48)
    drum(0.439, -0.156, -0.12, GLASS, COBALT, 40)
    collar(0.544, -0.104, 0.118, 0.049, STEEL, LEAD, 48)


def berth(code="A1"):
    flange(True)
    ports_detail(True)
    drum(2.184, -3.913, -1.617, TILE, SHELL)
    for z, c in [(-3.489, DURAL), (-3.07, GRAPHITE), (-2.893, DURAL), (-2.15, VERMILION), (-1.733, SILVER)]:
        collar(2.25, z, 0.122, 0.119, ALLOY if c != VERMILION else PAINT, c)
    zlathe([(2.229, -1.68), (2.245, -1.52), (1.872, -0.875), (1.31, -0.811)], FOIL, GOLD, 64)
    drum(1.787, -0.934, -0.817, ALLOY, DURAL)
    collar(1.882, -0.861, 0.21, 0.122, STEEL, LEAD)
    for i, r in enumerate(radial(16)):
        with tr(O, r):
            with tr([0, 2.184, -2.548], RX(-pi / 2)):
                box(O, [0.756, 0.542, 0.065], PAINT, NAVY if i % 4 == 0 else pick(SKIN))
                if i % 4 == 0:
                    stamp(Z * 0.037, code, 0.391, CHALK)
                else:
                    box([-0.213, 0.075, 0.043], [0.213, 0.147, 0.025], PAINT, GRAPHITE)
                    for x in (-0.286, 0.286):
                        box([x, -0.185, 0.052], [0.066, 0.051, 0.041], STEEL, DURAL)
            rod([0, 2.216, -1.464], [0, 1.815, -0.85], 0.057, STEEL, SILVER, 8)
    for i, r in enumerate(radial(8)):
        with tr(O, r):
            # Grounded actuator body and its rails. The shoe is animated separately.
            # Open U-channel. The shoe, its cover and indicators clear the
            # fixed actuator through the entire radial stroke.
            casing([0, 1.882, -0.872], [0.525, 0.624, 0.817], ALLOY, GRAPHITE, 0.08, 0.019)
            casing([0, 1.686, -0.259], [0.569, 0.127, 0.427], STEEL, LEAD, 0.036, 0.009)
            for x in (-0.224, 0.224):
                casing([x, 1.977, -0.279], [0.094, 0.521, 0.471], TITANIUM, DURAL, 0.031, 0.011)
                box([x, 2.025, -0.04], [0.073, 0.305, 0.015], ALLOY, GRAPHITE)
                for y in (1.825, 2.209):
                    bolt([x, y, -0.041], 0.022)
                box([x, 2.207, -0.458], [0.068, 0.217, 0.826], STEEL, DURAL)
                box([x, 2.196, -0.507], [0.078, 0.098, 0.42], PAINT, SAFFRON)
                rod([x, 1.755, -0.109], [x, 2.19, -0.109], 0.045, STEEL, SILVER, 8)
            box([0, 2.128, -0.824], [0.639, 0.338, 0.49], ALLOY, SILVER)
            box([0, 2.344, -0.822], [0.382, 0.099, 0.321], PAINT, LEAD)
            lamp([0.226, 2.024, -0.035], 0.055, WARM)
            for x in (-0.087, 0, 0.087):
                rope(
                    [[x, 2.196, -0.838], [x, 2.226, -1.244], [x, 2.323, -1.404], [x, 2.283, -1.714]],
                    0.03,
                    FIBRE,
                    VERMILION if not x else GRAPHITE,
                )
            with tr(O, RZ(pi / 8)):
                casing([0, 1.677, -0.765], [0.613, 0.461, 0.376], PAINT, pick(SKIN), 0.065)
                with tr([0, 1.685, -0.556]):
                    drum(0.168, -0.027, 0.041, STEEL, LEAD, 20)
                    drum(0.112, 0.044, 0.061, GLASS, COBALT, 20)
                    if i % 2:
                        torus(0.146, 0.051, 0.019, LIGHT, GLINT, 20)
                    for x in (-0.248, 0.248):
                        box([x, 0, 0.0], [0.041, 0.319, 0.025], ALLOY, DURAL)
            with tr([0, 2.231, -3.371], RX(-pi / 2)):
                access(O, 0.91, 0.58, pick(SKIN), 1)
            for x in (-0.226, 0.226):
                with tr([x, 2.143, -0.053]):
                    drum(0.027, -0.02, 0.049, STEEL, CHALK, 6)


def latch():
    """Rail origin at inner tip of hook. Closed radius 1.58, open 1.90."""
    hook_detail()
    casing([0, 0.341, -0.164], [0.314, 0.308, 0.494], ALLOY, DURAL, 0.057, 0.019)
    box([0, 0.358, 0.112], [0.277, 0.229, 0.424], STEEL, SILVER)
    casing([0, 0.218, 0.289], [0.329, 0.426, 0.184], PAINT, SAFFRON, 0.053, 0.014)
    box([0, 0.083, 0.1945], [0.254, 0.166, 0.012], ALLOY, LEAD)
    with tr([0, 0.333, 0.369]):
        drum(0.078, -0.027, 0.027, STEEL, LEAD, 10)
        drum(0.048, 0.026, 0.037, ALLOY, SILVER, 6)
    for x in (-0.098, 0, 0.098):
        box([x, 0.433, 0.289], [0.049, 0.011, 0.123], PAINT, GRAPHITE)


def passive():
    with tr(O, RY(pi)):
        flange()
        ports_detail(False)
    zlathe([(1.49, 0.79), (1.682, 1.094), (1.873, 1.317), (1.89, 1.466)], ALLOY, DURAL)
    torus(1.638, 1.034, 0.062, STEEL, SILVER)
    collar(1.91, 1.442, 0.101, 0.181, PAINT, CHALK)
    for i, r in enumerate(radial(16)):
        with tr(O, r):
            beam([0, 1.473, 0.84], [0, 1.936, 1.406], 0.066, 0.064, STEEL, LEAD)
            if i % 4 == 2:
                lamp([0, 1.821, 1.283], 0.072, GLINT)


def nozzle(r):
    """Carbon bell. Outer jacket, copper coolant bands and a recessed throat."""
    with tr(O, scale=r):
        zlathe(
            [
                (0.386, -0.58),
                (0.413, -0.111),
                (0.49, 0.315),
                (0.85, 1.061),
                (1.0, 1.362),
                (1.0, 1.412),
                (0.954, 1.401),
                (0.433, 0.189),
                (0.25, -0.11),
            ],
            STEEL,
            GRAPHITE,
            32,
            False,
        )
        drum(0.448, -0.231, -0.124, ALLOY, RUBBER, 24)
        for z, rad_ in [(-0.091, 0.461), (0.249, 0.502), (0.528, 0.62), (1.29, 0.964), (1.405, 0.99)]:
            torus(rad_, z, 0.039, STEEL, BRONZE if z < 1 else DURAL, 30)
        for a in radial(8):
            with tr(O, a):
                rod([0, 0.59, -0.342], [0, 0.49, 0.273], 0.041, STEEL, SILVER, 6)
                rod([0, 0.49, 0.273], [0, 0.764, 0.751], 0.034, STEEL, BRONZE, 6)


def engine_pack(radius, cnt):
    if radius > 1.3:
        exhaust_frame(radius, cnt)
    drum(radius, 0.0, 0.551, FOIL, GOLD, 48)
    collar(radius + 0.04, 0.398, 0.156, 0.198, ALLOY, LEAD, 48)
    collar(radius * 0.683, 0.697, radius * 0.291, 0.563, ALLOY, DURAL, 48)
    drum(radius * 0.47, 0.499, 1.118, STEEL, GRAPHITE, 32)
    with tr(Z * 1.013):
        nozzle(radius * 0.393)
    for i, r in enumerate(radial(cnt)):
        with tr(O, r):
            with tr([0, radius * 0.779, 0.62], RX(-0.115)):
                drum(radius * 0.168, -0.219, 0.201, ALLOY, LEAD, 16)
                with tr(Z * 0.228):
                    nozzle(radius * 0.139)
            for s in (-1, 1):
                cable([s * 0.143, radius * 0.618, 0.897], [s * 0.246, radius * 0.721, 0.681], 0.04, BRONZE)


def tug(code="HT-04"):
    passive()
    drum(2.042, 1.501, 10.789, ALLOY, LEAD, 56)
    drum(2.23, 1.774, 3.763, TILE, COLD, 48)
    zlathe([(1.89, 1.508), (1.946, 1.677), (2.25, 1.789)], PAINT, SHELL, 48)
    for z in (1.863, 2.225, 3.514, 3.922, 9.98, 10.49):
        collar(2.31, z, 0.335, 0.167, ALLOY, DURAL if z != 2.225 else BRONZE, 48)
    for i, r in enumerate(radial(12)):
        with tr(O, r):
            with tr([0, 2.265, 2.872], RX(-pi / 2)):
                casing(O, [1.116, 1.002, 0.177], PAINT, pick(SKIN), 0.103, 0.015)
                bank(0.942, 0.842, 0.091, 0.022)
                for s in (-1, 1):
                    box([s * 0.444, 0, 0.108], [0.066, 0.701, 0.036], ALLOY, DURAL)
                if i % 3 == 0:
                    box(Z * 0.087, [1.004, 0.41, 0.026], PAINT, GRAPHITE)
                    stamp(Z * 0.112, code, 0.233, CHALK, 0.69)
                    label([0, 0.328, 0.093], 11, 0.505)
                    label([0, -0.339, 0.093], 8, 0.404)
                else:
                    vent(Z * 0.114, 0.717, 0.616)
                    label([-0.197, -0.389, 0.091], 2, 0.247)
            rod([0, 2.22, 3.585], [0, 2.556, 4.088], 0.073, STEEL, SILVER, 7)
    for i, r in enumerate(radial(8)):
        with tr(O, r):
            for j in (0, 1):
                z = 5.561 + 2.852 * j
                with tr([0, 2.161, z], RX(-pi / 2)):
                    container(i, j)
            freight_service(i)
            for x in (-0.94, 0.94):
                rod([x, 2.275, 3.762], [x, 2.275, 10.531], 0.093, ALLOY, LEAD, 8)
            for z in [4.013, 6.986, 9.965]:
                box([0, 2.419, z], [1.819, 0.688, 0.159], ALLOY, SILVER)
            with tr([0, 2.082, 10.57], RX(-pi / 2)):
                casing(O, [1.481, 1.17, 0.774], FOIL, GOLD, 0.142, 0.024)
                access(Z * 0.384, 0.715, 0.571, pick(GREY), 1)
                lamp([0.534, 0.259, 0.412], 0.098, "ff4723" if i % 2 else GLINT, True)
    with tr(Z * 10.991):
        engine_pack(2.02, 6)
    for side in (-1, 1):
        with tr([0, side * 2.35, 9.923], RZ(pi if side < 0 else 0)):
            rod(O, Y * 2.66, 0.111, STEEL, LEAD, 8)
            beam([0, 0.344, -0.047], [0, 1.671, -1.071], 0.116, 0.13, ALLOY, DURAL)
            with tr(Y * 1.977, RX(-0.42)):
                cells([0, 2.3, 0], 3.02, 4.61, 2, 3, SILVER, COBALT)
            lamp([0, 1.828, 0.091], 0.111, "ff4533", True)


def ferry(code="AURORA"):
    """Biconic transfer vehicle, dark flight deck, swept keel and twin engine pods."""
    passive()
    ferry_skin()
    zlathe(
        [
            (1.89, 1.505),
            (1.926, 1.63),
            (2.265, 2.214),
            (2.46, 2.864),
            (2.61, 4.0),
            (2.701, 5.472),
            (2.7, 8.48),
            (2.527, 9.849),
            (2.127, 10.99),
            (1.71, 11.67),
        ],
        COAT,
        CHALK,
        88,
        False,
    )
    drum(1.71, 11.61, 11.72, STEEL, GRAPHITE, 40)
    for r, z, d in [
        (2.262, 2.234, 0.09),
        (2.714, 5.644, 0.18),
        (2.719, 8.263, 0.08),
        (2.659, 8.977, 0.132),
    ]:
        collar(r + 0.025, z, 0.068, d, ALLOY, LEAD if z < 8 else DURAL, 88)
    # Inclined glazing across the dorsal arc. Each pane has a frame and a sun visor.
    for i in range(-4, 5):
        with tr(O, RZ(i * 0.233)):
            with tr([0, 2.519, 3.456], RX(-pi / 2 - 0.138)):
                casing(O, [0.605, 1.673, 0.14], ALLOY, GRAPHITE, 0.08, 0.019)
                casing(Z * 0.076, [0.521, 1.507, 0.057], PORTHOLE, "162531", 0.13, 0.027)
                for x in (-0.182, 0.182):
                    for y in (-0.51, -0.338, -0.166, 0.006, 0.178, 0.35, 0.522):
                        box([x * 1.52, y, 0.072], [0.027, 0.007, 0.012], STEEL, DURAL)
                box([0, -0.743, 0.109], [0.475, 0.034, 0.064], ALLOY, DURAL)
                box([0, 0.71, 0.108], [0.441, 0.022, 0.026], PAINT, pick(GREY))
            box([0, 2.647, 4.881], [0.609, 0.143, 0.873], COAT, pick([CHALK, SHELL]))
    for side in (-1, 1):
        with tr(O, np.diag([side, 1, 1])):
            with tr([2.671, 0.119, 6.792], RY(pi / 2)):
                for j in range(4):
                    with tr(X * ((j - 1.5) * 0.568)):
                        casing(O, [0.497, 0.645, 0.136], ALLOY, LEAD, 0.12)
                        casing(Z * 0.067, [0.422, 0.573, 0.034], PORTHOLE, NAVY, 0.098)
                        box([0, -0.251, 0.085], [0.243, 0.024, 0.021], STEEL, SILVER)
                for k in (-1, 1):
                    box([0, k * 0.46, -0.012], [2.566, 0.079, 0.114], PAINT, VERMILION)
            # Flight deck stripe. Read outwards on both sides.
            with tr([2.288, 1.434, 6.966], RZ(0.56) @ RY(pi / 2)):
                casing(O, [2.955, 1.137, 0.128], COAT, SHELL, 0.112, 0.033)
                with tr(Z * 0.075, np.diag([side, 1, 1])):
                    stamp([0, 0.076, 0], code, 0.493, GRAPHITE, 0.822)
                    stamp([0.14, -0.329, 0], "MERIDIAN   /   07", 0.128, LEAD, 0.781)
                    box([-1.117, -0.332, 0], [0.315, 0.096, 0.011], PAINT, VERMILION)
            with tr([2.286, -1.257, 4.614], RZ(-0.501) @ RY(pi / 2)):
                casing(O, [1.445, 1.145, 0.146], PAINT, SHELL, 0.093, 0.017)
                for k in [-0.356, 0, 0.356]:
                    with tr([k, 0, 0.077]):
                        drum(0.137, -0.017, 0.051, STEEL, LEAD, 12)
                        drum(0.092, 0.04, 0.064, ALLOY, RUBBER, 12)
            # Longitudinal wing spar and independent propulsion nacelle.
            with tr([0, -0.76, 0], RX(pi / 2)):
                poly(
                    [(1.73, 6.049), (2.43, 6.421), (4.282, 9.851), (4.348, 11.69), (1.937, 10.27)],
                    0.264,
                    0.516,
                    ALLOY,
                    DURAL,
                )
                poly(
                    [(1.827, 6.531), (2.335, 6.803), (3.948, 9.945), (3.841, 10.826), (1.942, 10.024)],
                    0.31,
                    0.221,
                    COAT,
                    CHALK,
                )
            with tr([3.466, -0.82, 0]):
                zlathe(
                    [
                        (0.05, 7.991),
                        (0.474, 8.548),
                        (0.741, 9.429),
                        (0.787, 10.563),
                        (0.734, 11.679),
                        (0.693, 12.129),
                    ],
                    COAT,
                    COLD,
                    36,
                    False,
                )
                drum(0.451, 8.534, 8.653, ALLOY, GRAPHITE, 28)
                for z in [9.629, 9.734, 10.984, 11.661]:
                    collar(0.821, z, 0.137, 0.092, PAINT, VERMILION if z < 9.91 else LEAD, 36)
                for a in radial(8):
                    with tr(O, a):
                        box([0, 0.748, 11.289], [0.281, 0.114, 0.464], GRILLE, LEAD)
                with tr(Z * 11.977):
                    engine_pack(0.748, 4)
                lamp([0.617, 0.465, 10.347], 0.087, "ff3322" if side < 0 else "23ff9b", True)
    with tr([0, 0, 9.538], RY(-pi / 2)):
        poly(
            [(-1.59, 2.18), (-0.643, 2.66), (1.497, 4.254), (2.448, 4.264), (1.811, 2.581), (1.347, 1.356)],
            0.151,
            0.302,
            COAT,
            CHALK,
        )
        for side in (-1, 1):
            poly(
                [(0.936, 3.746), (1.501, 4.249), (2.449, 4.249), (2.263, 3.748)],
                side * 0.169,
                0.015,
                PAINT,
                VERMILION,
            )
        lamp([1.98, 4.268, 0], 0.086, GLINT, True)
    with tr(Z * 11.727):
        engine_pack(1.592, 6)
    for a in radial(10, pi):
        with tr(O, a):
            with tr([0, 2.534, 9.917], RX(-pi / 2 + 0.24)):
                vent(O, 0.719, 0.522)
    for x in (-0.394, 0.394):
        lamp([x, 2.642, 5.257], 0.115, GLINT)


def guide_fixture(index):
    """The serviceable side of one capture unit. Local Y points outboard."""
    with tr([0, 2.376, -0.812], RX(-pi / 2)):
        casing(O, [0.501, 0.367, 0.043], TITANIUM, DURAL, 0.041, 0.006)
        casing(Z * 0.021, [0.461, 0.327, 0.023], PAINT, pick([SHELL, COLD, CARBON]), 0.036, 0.004)
        bank(0.383, 0.251, 0.034, 0.014)
        label([0, 0.034, 0.037], 5, 0.304)
        for x in (-0.087, -0.029, 0.029, 0.087):
            with tr([x, -0.078, 0.034]):
                drum(0.017, -0.005, 0.011, STEEL, LEAD, 8)
                drum(0.012, 0.009, 0.012, PAINT, BRONZE, 6)
    with tr([0, 2.384, -0.553], RX(-pi / 2)):
        box(O, [0.416, 0.182, 0.056], STEEL, GRAPHITE)
        for x in (-0.14, 0, 0.14):
            box([x, 0, 0.036], [0.126, 0.138, 0.025], TITANIUM, SILVER)
            bolt([x, 0, 0.05], 0.024)
    for s in (-1, 1):
        with tr([s * 0.234, 2.222, -0.446], RX(-pi / 2)):
            for y in (-0.277, 0.277):
                bolt([0, y, 0.097], 0.017, LEAD)
            box([0, 0.12, 0.099], [0.075, 0.383, 0.017], TITANIUM, LEAD)
            box([0, 0.122, 0.115], [0.057, 0.344, 0.025], TITANIUM, SILVER)
        with tr([0.285 * s, 1.916, -0.511], RY(s * pi / 2)):
            casing(O, [0.829, 0.36, 0.078], ALLOY, LEAD, 0.076, 0.008)
            casing(Z * 0.044, [0.756, 0.286, 0.041], ACCESS, pick([DURAL, COLD]), 0.054, 0.005)
            bank(0.66, 0.213, 0.066, 0.015)
            label([0, -0.013, 0.067], 4, 0.435)
        with tr([s * 0.359, 2.062, -0.571]):
            drum(0.085, -0.448, 0.258, STEEL, LEAD, 14)
            collar(0.094, 0.089, 0.022, 0.13, TITANIUM, SILVER, 14)
            drum(0.057, 0.241, 0.374, STEEL, SILVER, 10)
            bolt(Z * 0.379, 0.033)
            rod([-0.05 * s, 0, 0.226], [-0.103 * s, -0.067, 0.226], 0.03, STEEL, SILVER, 7)
            for k in (-0.236, -0.14, -0.044):
                collar(0.089, k, 0.013, 0.024, TITANIUM, DURAL, 14)
            if s == 1:
                trunk(
                    [
                        [0, 0.032, -0.291],
                        [0.112, 0.03, -0.176],
                        [0.163, -0.079, -0.054],
                        [0.143, -0.059, 0.234],
                        [0.011, -0.051, 0.286],
                    ],
                    0.013,
                    2,
                )
    for x in (-0.087, 0, 0.087):
        for y, z in [(2.283, -1.711), (2.29, -1.322), (2.192, -0.947)]:
            with tr([x, y, z]):
                drum(0.043, -0.055, 0.046, STEEL, SILVER, 10)
                drum(0.046, -0.016, 0.008, ALLOY, LEAD, 10)
    # Piping across the gold skirt and downstream panel.
    with tr([0.0, 2.247, -1.881], RX(-pi / 2)):
        box(O, [0.81, 0.249, 0.072], ALLOY, LEAD)
        bank(0.723, 0.181, 0.036, 0.023)
        casing(Z * 0.041, [0.51, 0.222, 0.082], PADDED, SHELL, 0.037, 0.006)
        label(Z * 0.087, 7, 0.334)
    with tr([0.621, 2.132, -1.927], RZ(-0.275) @ RX(-pi / 2)):
        casing(O, [0.321, 0.467, 0.15], PAINT, SHELL, 0.046, 0.017)
        label([0, -0.127, 0.0751], 8, 0.245)
        witness([0, 0.038, 0.077], 0.088)
        bank(0.246, 0.383, 0.078, 0.012)


def ports_detail(active):
    for i, r in enumerate(radial(8)):
        with tr(O, r):
            if active:
                guide_fixture(i)
            with tr(O, RZ(pi / 8)):
                # Self-contained optical unit, traversable fasteners and harnessing.
                if active:
                    with tr([0, 1.927, -0.848], RX(-pi / 2)):
                        casing(O, [0.525, 0.37, 0.11], PADDED, pick([CHALK, COLD]), 0.062, 0.019)
                        box([-0.046, 0, 0.057], [0.341, 0.234, 0.021], TITANIUM, LEAD)
                        label([-0.043, 0.038, 0.069], 10, 0.297)
                        label([-0.043, -0.054, 0.069], 14, 0.168)
                        bank(0.415, 0.269, 0.059, 0.013)
                        for x in (0.189, -0.206):
                            box([x, -0.047, 0.062], [0.037, 0.119, 0.042], ALLOY, DURAL)
                    with tr([0, 1.685, -0.556]):
                        bank(0.524, 0.317, 0.008, 0.015)
                        for a in radial(10):
                            with tr(O, a):
                                bolt([0, 0.146, 0.048], 0.009, quality=0)
                        torus(0.1, 0.065, 0.012, TITANIUM, SILVER, 28)
                        drum(0.069, 0.063, 0.071, GLASS, "080f17", 20)
                    for sign in (-1, 1):
                        trunk(
                            [
                                [sign * 0.146, 1.922, -0.87],
                                [sign * 0.182, 2.016, -0.981],
                                [sign * 0.253, 2.077, -1.146],
                                [sign * 0.38, 2.17, -1.336],
                                [sign * 0.532, 2.189, -1.675],
                            ],
                            0.0125,
                            2,
                        )
            # External retention plates on the unbroken metal belt.
            for j in (-1, 1):
                with tr(O, RZ(j * (0.24 if active else 0.19))):
                    with tr([0, 1.733, -0.102], RX(-pi / 2)):
                        box(O, [0.383, 0.124, 0.015], TITANIUM, pick([LEAD, SILVER, DURAL]))
                        label(Z * 0.008, (14 + i % 2) if active else (4 if i % 2 else 8), 0.209)
                        for x in (-0.153, 0.153):
                            bolt([x, 0, 0.013], 0.013)
                    if not active:
                        # Keep clear of the claw swept volume.
                        with tr([0, 1.474, -0.718], RX(-pi / 2)):
                            casing(O, [0.254, 0.223, 0.201], TITANIUM, pick(GREY), 0.051, 0.016)
                            bolt(Z * 0.103, 0.037)
                            for x in (-0.104, 0.104):
                                box([x, 0, 0.101], [0.031, 0.163, 0.019], PAINT, SILVER)
            if not active:
                with tr([0, 1.483, -0.572], RX(-pi / 2)):
                    casing(O, [0.336, 0.261, 0.143], TITANIUM, DURAL, 0.049, 0.01)
                    bank(0.262, 0.193, 0.072, 0.013)
                    label(Z * 0.074, 7, 0.212)
                for x in (-0.146, 0.146):
                    rod([x, 1.746, -1.318], [x, 1.435, -0.666], 0.027, STEEL, SILVER, 9)
            # Positive bore surface with an optical target and three release valves.
            with tr(O, RZ(0.14)):
                with tr([0, 1.463, -0.024]):
                    box(O, [0.217, 0.129, 0.012], ALLOY, pick([CARBON, SHELL]))
                    witness(Z * 0.007, 0.052, GRAPHITE)
                for x in (-0.173, 0.173):
                    with tr([x, 1.208, -0.007]):
                        drum(0.029, -0.011, 0.004, PAINT, GRAPHITE, 10)
    for r in radial(4):
        with tr(O, r):
            with tr([0, 0.633, -0.104]):
                box(O, [0.091, 0.617, 0.041], STEEL, LEAD)
                for y in (-0.206, 0.206):
                    bolt([0, y, 0.021], 0.019)
            with tr([0, 0.273, -0.086]):
                box(O, [0.651, 0.131, 0.045], PAINT, SHELL)
                label(Z * 0.024, 4, 0.204)
    with tr([0, 0, -0.078]):
        drum(0.351, -0.057, 0.022, ALLOY, LEAD, 32)
        drum(0.271, 0.017, 0.031, PAINT, SILVER, 32)
        witness(Z * 0.034, 0.238)


def hook_detail():
    # The rail shoe remains constrained to a single radial degree of freedom.
    with tr([0, 0.493, -0.151], RX(-pi / 2)):
        casing(O, [0.324, 0.496, 0.051], TITANIUM, DURAL, 0.044, 0.009)
        casing(Z * 0.03, [0.29, 0.452, 0.031], TITANIUM, SILVER, 0.051, 0.003)
        bank(0.221, 0.366, 0.046, 0.014)
        label([0, 0.052, 0.048], 1, 0.248, pi)
        label([0, -0.049, 0.048], 6, 0.192, pi)
        casing([0, -0.154, 0.049], [0.181, 0.058, 0.022], ALLOY, GRAPHITE, 0.015, 0.003)
        for k in range(-2, 3):
            box([k * 0.029, -0.154, 0.061], [0.023, 0.024, 0.004], SIGNAL, CHALK)
    with tr([0, 0.477, 0.094], RX(-pi / 2)):
        box(O, [0.249, 0.188, 0.021], ALLOY, LEAD)
        for x in [-0.091, -0.045, 0, 0.045, 0.091]:
            box([x, 0, 0.023], [0.032, 0.158, 0.061], TITANIUM, SILVER)
    with tr([0, 0.429, 0.285], RX(-pi / 2)):
        box(O, [0.236, 0.115, 0.029], PAINT, GRAPHITE)
        label(Z * 0.018, 4, 0.236)
        for s in (-1, 1):
            bolt([0.135 * s, 0, 0.009], 0.013)
    with tr([0, 0.222, 0.379]):
        bolt([-0.108, 0.047, 0.009], 0.016)
        bolt([0.108, 0.047, 0.009], 0.016)
        label([0, -0.071, 0.003], 7, 0.197)
    for side in (-1, 1):
        rod([side * 0.137, 0.377, -0.027], [side * 0.137, 0.377, 0.224], 0.034, TITANIUM, LEAD, 8)


def container(index, position):
    serial = index * 2 + position + 1
    chilled = serial % 4 == 0
    equipment = serial % 5 == 1
    base = pick([SHELL, COLD, CARBON, OXYGEN, SILVER, NAVY])
    casing(O, [1.736, 2.714, 1.121], PAINT, base, 0.177, 0.066)
    casing(
        [0, 0, 0.58],
        [1.468, 2.369, 0.066],
        PADDED if chilled else ACCESS,
        pick([LEAD, COLD, DURAL, NAVY]) if equipment else pick(SKIN + GREY),
        0.08,
    )
    for x in (-0.738, 0.738):
        box([x, 0, 0.614], [0.082, 2.496, 0.104], ALLOY, GRAPHITE)
        box([x, 0, 0.667], [0.042, 2.391, 0.027], TITANIUM, DURAL)
        for y in (-0.862, 0.862):
            casing([x, y, 0.664], [0.14, 0.229, 0.074], TITANIUM, LEAD, 0.031, 0.009)
            bolt([x, y, 0.707], 0.032)
        if x > 0:
            rod([x + 0.068, -1.13, 0.554], [x + 0.068, 1.128, 0.554], 0.036, STEEL, BRONZE, 8)
    for y in (-1.132, 1.132):
        box([0, y, 0.628], [1.339, 0.063, 0.078], ALLOY, LEAD)
        for x in (-0.481, -0.296, 0.296, 0.481):
            bolt([x, y, 0.67], 0.023, quality=0)
    for x in (-0.678, 0.678):
        for y in (-1.209, 1.209):
            casing([x, y, 0.655], [0.216, 0.194, 0.13], STEEL, DURAL, 0.031, 0.01)
            bolt([x, y, 0.721], 0.047)
    if chilled:
        # Cryogenic pair with external retaining straps and purge lines.
        for x in (-0.322, 0.322):
            with tr([x, -0.306, 0.592]):
                tube(
                    [[0, y, 0] for y in (-0.71, -0.647, -0.507, -0.401, 0.41, 0.536, 0.678, 0.727)],
                    [0.078, 0.188, 0.261, 0.269, 0.269, 0.255, 0.162, 0.065],
                    TITANIUM,
                    pick([SILVER, DURAL]),
                    18,
                    caps=True,
                )
                for y in (-0.44, 0.0, 0.44):
                    ring([0, y, 0], 0.263, 0.022, ALLOY, GRAPHITE, 18, 6)
                    box([0, y, 0.261], [0.117, 0.076, 0.064], ALLOY, LEAD)
                rod([0, 0.639, 0], [0, 0.864, 0], 0.057, STEEL, LEAD, 8)
        trunk(
            [
                [-0.353, -0.93, 0.711],
                [-0.218, -0.978, 0.786],
                [0, -0.967, 0.8],
                [0.167, -0.975, 0.806],
                [0.327, -0.966, 0.671],
            ],
            0.016,
            2,
        )
    elif equipment:
        with tr([-0.119, -0.221, 0.659]):
            access(O, 0.902, 1.44, pick(SKIN), 2)
            label([0, 0.044, 0.091], 11, 0.59)
            label([-0.12, -0.229, 0.09], 2, 0.309)
            for x in (-0.261, 0.261):
                box([x, -0.59, 0.111], [0.131, 0.12, 0.064], STEEL, SILVER)
                bolt([x, -0.59, 0.146], 0.033)
        trunk(
            [
                [0.294, -0.772, 0.716],
                [0.494, -0.636, 0.768],
                [0.524, -0.292, 0.779],
                [0.491, 0.268, 0.71],
                [0.26, 0.381, 0.669],
            ],
            0.022,
            3,
        )
    else:
        for i in range(5):
            casing(
                [0, -0.976 + i * 0.354, 0.633],
                [1.305, 0.084, 0.093],
                STEEL,
                LEAD if index % 3 else COLD,
                0.026,
                0.008,
            )
        for y in (-0.808, -0.091, 0.284):
            box([-0.39, y, 0.618], [0.343, 0.149, 0.017], PAINT, pick([GRAPHITE, LEAD, COLD]))
            label([-0.394, y, 0.631], pick([7, 8, 2, 4, 10]), 0.307)
        for x in (-0.45, 0.45):
            for y in (-0.624, 0.078):
                bolt([x, y, 0.679], 0.018)
        with tr([0.262, -0.333, 0.636]):
            casing(O, [0.45, 0.621, 0.13], ALLOY, DURAL, 0.041, 0.013)
            bank(0.368, 0.527, 0.065, 0.016)
            label([0, 0.126, 0.069], 11, 0.328)
            label([0, -0.094, 0.069], 9, 0.266)
    with tr([0, 0.806, 0.642]):
        casing(O, [1.263, 0.519, 0.102], PAINT, GRAPHITE if position else NAVY, 0.044, 0.009)
        bank(1.143, 0.401, 0.053, 0.018)
        stamp([-0.333, 0.026, 0.055], "%02d" % serial, 0.341, CHALK, 0.813)
        box([-0.047, 0.001, 0.056], [0.013, 0.443, 0.01], PAINT, DURAL)
        stamp(
            [0.242, 0.119, 0.056],
            "L O X" if chilled else "HAB-02" if equipment else "DRY-HT",
            0.086,
            CHALK,
            0.893,
        )
        label([0.235, -0.048, 0.059], 8 if not chilled else 3, 0.432)
        box([0.241, -0.158, 0.057], [0.413, 0.022, 0.01], PAINT, VERMILION if position else SAFFRON)
    for y in (-1.273, 1.259):
        with tr([0, y, 0.607]):
            box(O, [0.85, 0.108, 0.107], ALLOY, GRAPHITE)
            for x in (-0.327, 0.327):
                box([x, 0, 0.061], [0.084, 0.124, 0.062], STEEL, DURAL)
            rod([-0.284, 0, 0.089], [0.284, 0, 0.089], 0.027, STEEL, BRONZE, 10)


def freight_service(i):
    # Recessed couplings along the rail between bays.
    for z in (4.063, 6.99, 9.94):
        for x in (-0.557, 0, 0.557):
            with tr([x, 2.746, z], RX(-pi / 2)):
                box(O, [0.314, 0.14, 0.088], ALLOY, DURAL)
                for sign in (-1, 1):
                    bolt([sign * 0.086, 0, 0.046], 0.024, quality=0)
    with tr([0, 2.396, 10.521], RX(-pi / 2)):
        for x in (-0.536, 0.536):
            rod([x, -0.384, 0.088], [x, 0.424, 0.088], 0.039, TITANIUM, SILVER, 10)
            for y in (-0.357, 0.066):
                box([x, y, 0.076], [0.117, 0.074, 0.113], ALLOY, GRAPHITE)
        label([-0.083, 0.029, 0.162], pick([2, 5, 7]), 0.343)
        label([0, -0.223, 0.116], 4, 0.277)
    with tr([0, 2.141, 10.998]):
        casing(O, [1.178, 0.58, 0.227], ALLOY, pick(GREY), 0.047)
        bank(1.077, 0.468, 0.119, 0.022)
        box([0, 0, 0.119], [0.748, 0.407, 0.083], ACCESS, LEAD)
        for x in (-0.274, 0, 0.274):
            with tr([x, 0, 0.147]):
                drum(0.119, 0, 0.061, TITANIUM, SILVER, 12)
                drum(0.085, 0.061, 0.084, ALLOY, RUBBER, 12)
                drum(0.058, 0.084, 0.089, STEEL, BRONZE, 8)
        label([0.467, 0.021, 0.12], 8, 0.306, pi / 2)
        for s in (-1, 1):
            trunk(
                [
                    [s * 0.383, -0.177, 0.122],
                    [s * 0.414, -0.309, 0.27],
                    [s * 0.494, -0.384, 0.197],
                    [s * 0.716, -0.379, -0.048],
                ],
                0.023,
                2,
            )
    for x in (-0.947, 0.947):
        rod([x, 2.4, 4.14], [x, 2.4, 9.997], 0.035, STEEL, SILVER, 9)
        for z in (4.455, 5.709, 6.544, 7.297, 8.678, 9.638):
            box([x, 2.339, z], [0.204, 0.233, 0.061], ALLOY, pick([DURAL, SILVER]))
    if i % 2 == 0:
        trunk(
            [
                [0.571, 2.251, 3.719],
                [0.846, 2.437, 4.119],
                [0.89, 2.481, 4.555],
                [0.836, 2.48, 5.224],
                [0.861, 2.464, 6.175],
                [0.714, 2.512, 6.944],
            ],
            0.024,
            2,
        )


def exhaust_frame(radius, cnt):
    for i, r in enumerate(radial(cnt)):
        with tr(O, r):
            for x in (-0.233, 0.233):
                beam(
                    [x, radius * 0.46, 0.946],
                    [x * 1.52, radius * 0.922, 0.508],
                    0.049,
                    0.064,
                    TITANIUM,
                    DURAL,
                )
            with tr(O, RZ(pi / cnt)):
                with tr([0, radius * 0.79, 0.519]):
                    casing(O, [radius * 0.35, 0.31, 0.16], PADDED, COLD, 0.041)
                    bank(radius * 0.273, 0.231, 0.086, 0.013, 0)
                    label(Z * 0.084, 7, radius * 0.188)
                trunk(
                    [
                        [-0.251, radius * 0.58, 0.75],
                        [-0.216, radius * 0.517, 0.933],
                        [0, radius * 0.571, 1.004],
                        [0.27, radius * 0.567, 0.93],
                        [0.299, radius * 0.764, 0.612],
                    ],
                    0.022,
                    2,
                )


def cabin_hatch():
    casing(O, [1.744, 1.932, 0.237], ALLOY, LEAD, 0.38, 0.043)
    casing(Z * 0.116, [1.687, 1.854, 0.132], STEEL, SILVER, 0.367, 0.043)
    casing(Z * 0.188, [1.593, 1.751, 0.104], PAINT, pick(SKIN), 0.336, 0.04)
    with tr([0, 0.164, 0.243]):
        drum(0.481, -0.034, 0.052, STEEL, LEAD, 32)
        drum(0.431, 0.05, 0.083, GLASS, "203444", 36)
        torus(0.451, 0.074, 0.016, STEEL, DURAL, 40)
        for z in radial(14):
            with tr([0, 0, 0.066], z):
                bolt(Y * 0.466, 0.015, quality=0)
    label([0, -0.469, 0.244], 13, 0.596)
    for s in (-1, 1):
        for y in (-0.487, 0.411):
            with tr([0.663 * s, y, 0.233]):
                casing(O, [0.116, 0.315, 0.092], TITANIUM, DURAL, 0.026, 0.008)
                for k in (-0.089, 0.089):
                    bolt([0, k, 0.047], 0.019)
        box([0.541 * s, 0.086, 0.25], [0.023, 0.387, 0.034], STEEL, DURAL)
    for y in (-0.733, 0.738):
        box([0, y, 0.251], [0.654, 0.041, 0.046], TITANIUM, DURAL)


def ferry_skin():
    # Keep the broad ceramic shell continuous. Access doors interrupt only the service strips.
    with tr([0, 2.573, 6.972], RX(-pi / 2)):
        cabin_hatch()
    for i, r in enumerate(radial(20)):
        with tr(O, r):
            with tr([0, 2.696, 5.599], RX(-pi / 2)):
                for x in (-0.222, 0.222):
                    bolt([x, 0, 0.046], 0.02, quality=0)
                box([0, 0, 0.066], [0.158, 0.213, 0.093], STEEL, pick([LEAD, COLD]))
            with tr([0, 2.588, 9.337], RX(-pi / 2 + 0.154)):
                casing(O, [0.819, 0.562, 0.11], PAINT, pick(SKIN), 0.069)
                bank(0.675, 0.421, 0.063, 0.02, 0)
                if i % 2 == 0:
                    with tr(Z * 0.056):
                        box(O, [0.474, 0.234, 0.041], TITANIUM, LEAD)
                        for x in (-0.166, 0, 0.166):
                            bolt([x, 0, 0.024], 0.037)
                else:
                    label(Z * 0.058, 12, 0.428)
            with tr([0, 2.192, 10.586], RX(-pi / 2 + 0.33)):
                for x in (-0.229, 0.229):
                    box([x, 0, 0.116], [0.046, 0.574, 0.068], ALLOY, LEAD)
                box([0, 0.216, 0.098], [0.578, 0.133, 0.123], ALLOY, pick(GREY))
            if 5 <= i <= 15:
                with tr([0, 2.537, 3.713], RX(-pi / 2 - 0.117)):
                    access(O, 0.711, 0.973, pick(SKIN), 1)
                    stamp([0, 0.087, 0.093], "R%02d" % i, 0.203, LEAD)
            with tr([0, 2.028, 1.873], RX(-pi / 2 - 0.42)):
                casing(O, [0.524, 0.353, 0.142], TITANIUM, LEAD, 0.046)
                bank(0.411, 0.219, 0.075, 0.016, 0)
                if i % 2:
                    witness(Z * 0.077, 0.105)
                else:
                    label(Z * 0.075, 8, 0.308)
        if i % 3 == 0:
            with tr(O, r):
                with tr([0, 1.673, 1.164], RX(-pi / 2 - 0.64)):
                    casing(O, [0.527, 0.315, 0.115], PADDED, COLD, 0.036)
                    label(Z * 0.061, 2, 0.341)
    for j in range(-4, 5):
        with tr(O, RZ(j * 0.233)):
            with tr([0, 2.676, 4.876], RX(-pi / 2 - 0.057)):
                casing(O, [0.529, 0.731, 0.112], PAINT, pick(SKIN), 0.056)
                bank(0.458, 0.593, 0.058, 0.015, 0)
                for y in (-0.194, -0.139, -0.086):
                    box([0, y, 0.057], [0.309, 0.031, 0.023], STEEL, LEAD)
                if j % 2 == 0:
                    label([0, 0.133, 0.062], 2, 0.277)
            with tr([0, 2.561, 3.451], RX(-pi / 2 - 0.138)):
                for x in (-0.247, 0.247):
                    box([x, 0.07, 0.07], [0.027, 1.111, 0.031], TITANIUM, LEAD)
                # Recessed gold heaters cross the outer margin, away from the pilot sightline.
                for y in (-0.529, -0.58):
                    box([0, y, 0.064], [0.413, 0.009, 0.014], STEEL, BRONZE)
    for side in (-1, 1):
        with tr(O, np.diag([side, 1, 1])):
            with tr([2.286, 1.433, 6.967], RZ(0.56) @ RY(pi / 2)):
                for x in (-1.326, 1.326):
                    for y in (-0.391, 0.391):
                        bolt([x, y, 0.071], 0.023, LEAD, 0)
            for a in (0.311, 0.899):
                with tr(O, RZ(a)):
                    with tr([2.691, 0, 6.887], RY(pi / 2)):
                        for x in (-1.123, -0.738, 0.738, 1.123):
                            casing([x, 0, 0.031], [0.212, 0.177, 0.071], ALLOY, COLD, 0.034)
                            bolt([x, 0, 0.071], 0.028)
                        rod([-0.994, 0, 0.068], [0.986, 0, 0.068], 0.022, TITANIUM, BRONZE, 10)
                        box([-0.011, 0, 0.077], [0.296, 0.096, 0.057], PAINT, VERMILION)
            with tr([2.423, 0.251, 4.827], RY(pi / 2)):
                casing([0, 0, 0.189], [1.121, 0.729, 0.293], PAINT, SHELL, 0.116, 0.039)
                with tr([0, 0, 0.343]):
                    bank(0.931, 0.563, 0, 0.021)
                    casing(O, [0.681, 0.461, 0.024], ALLOY, LEAD, 0.103, 0.007)
                    for x in (-0.211, 0, 0.211):
                        with tr([x, 0, 0.021]):
                            drum(0.088, 0, 0.045, TITANIUM, SILVER, 14)
                            drum(0.066, 0.045, 0.051, ALLOY, RUBBER, 12)
                    label([0, 0.172, 0.016], 7, 0.216)
            with tr([3.466, -0.82, 10.239]):
                for i, r in enumerate(radial(8)):
                    with tr(O, r @ RX(-pi / 2)):
                        with tr([0, 0, 0.784]):
                            casing(O, [0.516, 0.78, 0.062], COAT, pick(SKIN), 0.054, 0.015)
                            bank(0.432, 0.612, 0.039, 0.014, 0)
                            if i % 2:
                                vent(Z * 0.033, 0.346, 0.469)
                            else:
                                label(Z * 0.039, 2, 0.337)
            with tr([0, 0, 9.538], RY(pi / 2)):
                with tr([-1.248, 3.302, 0.152]):
                    # A twin crescent on the dorsal stabilizer.
                    for k in (-1, 1):
                        oval(
                            0.029 * k,
                            0,
                            0.248,
                            0.291,
                            0.006,
                            0.029,
                            PAINT,
                            NAVY,
                            22,
                            6,
                            0.093 * pi if k < 0 else 1.093 * pi,
                            0.98 * pi if k < 0 else 1.98 * pi,
                        )
                    oval(0, 0, 0.169, 0.204, 0.008, 0.014, PAINT, VERMILION, 18, 4)
                    box([0, 0, 0.017], [0.081, 0.127, 0.017], PAINT, LEAD)
