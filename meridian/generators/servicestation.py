"""Service equipment and construction details around the original hard points."""

from . import finishes, layby, letterpress, stockroom
from . import forming as die
from .finishes import (
    BRASS,
    BRIGHTWORK,
    CARDSTOCK,
    CAST,
    PHENOLIC,
    PORCELAIN,
    PRESSED,
    STEELWORK,
    TINPLATE,
    VULCANIZED,
    ZINC,
)
from .hardware import *
from .layby import BLACK, DARK, IRON, OX, RIM, STEELY, pin, rimline


def _shell(model, paint, trim, **parts):
    # Reuse the surveyed structure, including all its fixture and lighting
    # positions. Reversing legacy torus indices leaves the smooth normals,
    # UVs and vertex colours untouched.
    with finish_edges(2.4, finishes.edge_surfaces()):
        v, f = template(model, paint, trim, **parts)
    slots = finishes.slots(np.unique(v[:, 11]))
    finishes.substitute(v, finishes.defaults(slots))
    p = v[f, :3]
    face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    inside = np.sum(face * v[f, 3:6].mean(1), axis=1) < 0
    f[inside] = f[inside, ::-1]
    world.reuse((v, f))


def _pulley(radius, small):
    # Two flanges and a belt land. The crank and generator also have
    # lightening holes in the front pressed web, under the central nut.
    r = radius
    die.turn(
        [
            (0.359, r + 0.0025),
            (0.365, r + 0.0025),
            (0.368, r),
            (0.388, r),
            (0.391, r + 0.003),
            (0.397, r + 0.003),
        ],
        r - 0.009,
        0.00135,
        STEELWORK,
        "867966",
        40,
    )
    die.bead(r, 0.397, 0.0015, BRIGHTWORK, "D4CDBC", 40, 4)
    die.turn([(0.359, 0.026), (0.395, 0.026), (0.4, 0.023)], 0.014, 0.0018, ZINC, "877E6C", 24)
    drum(0.017, 0.379, 0.407, CAST, IRON, 6)
    drum(0.0125, 0.406, 0.411, BRASS, "9F8E78", 6)
    drum(0.006, 0.409, 0.413, STEELWORK, "5B5241", 9)
    for rot in radial(4 if small else 6, 0.261):
        with tr(O, rot):
            box([0, r * 0.622, 0.377], [r * 0.235, r * 0.658, 0.012], CAST, "625746")
            pin([0, r * 0.55, 0.383], 0.0058, BRASS, "B5A488", False)
    if not small:
        die.bead(0.032, 0.388, 0.0027, STEELWORK, "AD956D", 28, 5)


def _engine():
    wheels = [(-0.18, 0.055, 0.086), (0, -0.105, 0.106), (0.188, 0.039, 0.061), (0, 0.122, 0.058)]
    for x, y, r in wheels:
        with tr([x, y, 0]):
            _pulley(r, r < 0.07)
    with tr([0, 0, 0.378]):
        die.belt(wheels, 0.02, 0.0084, VULCANIZED, "2E302C", 86)
        # Exposed canvas weave at the worn front edge.
        with tr([0, 0, 0.0087]):
            die.belt([(x, y, r + 0.0082) for x, y, r in wheels], 0.0016, 0.00083, VULCANIZED, "867758", 80)
    for s in (-1, 1):
        with tr([s * 0.167, 0.065, 0], RZ(-s * 0.614)):
            # Flanged rocker covers with their own sealing wire and retaining screws.
            with tr([0, 0.233, 0], RX(-pi / 2)):
                die.press(O, [0.201, 0.617, 0.055], 0.047, PRESSED, "395952", 0.021, 6)
                rimline([0, 0, -0.014], 0.214, 0.633, 0.041, 0.0045, ZINC, "777563")
                for i in (-1, 0, 1):
                    die.press(
                        [i * 0.036, 0, 0.027], [0.023, 0.479, 0.014], 0.009, PORCELAIN, "5D7061", 0.005, 3
                    )
                for x in (-0.09, 0.09):
                    for z in (-0.217, 0, 0.217):
                        pin([x, z, 0.018], 0.009, ZINC, "B3A58F", False)
            # Inspection plate, gasket ledge and corner studs below each head.
            die.press([0, 0.187, 0.31], [0.193, 0.103, 0.015], 0.034, PRESSED, "43635D", 0.005)
            die.press([0, 0.191, 0.32], [0.125, 0.05, 0.007], 0.009, TINPLATE, "A89770", 0.002, 4)
            stamp([0, 0.191, 0.324], "V 8", 0.026, "271F17", 0.72)
            for x in (-0.072, 0.072):
                pin([x, 0.187, 0.318], 0.007, BRASS, "C0A578")
            for y in (0.143, -0.094):
                box([0, y, 0.289], [0.214, 0.011, 0.016], STEELWORK, "908975")
            # Four swept exhaust branches converge on the cast collector.
            for j in range(4):
                z = -0.213 + 0.142 * j
                with tr([s * 0.116, -0.024, z], RY(s * pi / 2)):
                    drum(0.038, 0, 0.035, STEELWORK, "886545", 14)
                    die.bead(0.034, 0.033, 0.004, BRASS, "8F6544", 14, 4)
                pts = die.rail(
                    [
                        [s * 0.146, -0.024, z],
                        [s * (0.207 + 0.009 * (j % 2)), -0.046, z * 0.93 - 0.007],
                        [s * (0.24 + 0.008 * j), -0.122, z * 0.744 - 0.035],
                        [s * (0.231 + 0.004 * j), -0.188, z * 0.538 - 0.077],
                        [s * 0.227, -0.239, z * 0.397 - 0.125],
                    ],
                    3,
                )
                tube(pts, 0.024, CAST, "77533F", 10, up=Z)
            with tr([s * 0.227, -0.244, -0.137], RY(-s * 0.08)):
                die.turn(
                    [(-0.207, 0.065), (-0.193, 0.065), (-0.187, 0.052), (0.077, 0.058), (0.091, 0.054)],
                    0.035,
                    0.004,
                    CAST,
                    "5C453A",
                    22,
                )
                drum(0.045, 0.078, 0.099, CAST, "4D3D32", 16)
            # A row of core plugs visible from the side.
            with tr([s * 0.129, 0.098, 0], RY(s * pi / 2)):
                for z in (-0.21, -0.07, 0.07, 0.21):
                    with tr([z, 0, 0]):
                        drum(0.026, -0.004, 0.003, BRASS, "9F724A", 14)
                        pin([0, 0, 0.002], 0.008, ZINC, STEELY, False)
    # Bare central intake, distributor and its two retaining clamps.
    with tr([0, 0.152, -0.082], RX(-pi / 2)):
        die.turn(
            [(0, 0.074), (0.104, 0.074), (0.113, 0.091), (0.122, 0.091)], 0.047, 0.003, CAST, "64645D", 28
        )
        drum(0.06, 0.018, 0.023, CAST, BLACK, 24)
        die.bead(0.083, 0.123, 0.0025, BRIGHTWORK, RIM, 30, 4)
    with tr([0, 0.177, 0.162], RX(-pi / 2)):
        drum(0.048, 0, 0.071, PHENOLIC, "412B20", 20)
        die.bead(0.049, 0.009, 0.003, BRASS, "99816A", 22, 4)
        for rot in radial(8, 0.137):
            with tr([0, 0, 0.068], rot):
                with tr([0, 0.035, 0]):
                    drum(0.011, 0, 0.021, VULCANIZED, DARK, 8)
    # Take the two original ignition looms to the eight distributor boots.
    for sign in (-1, 1):
        source = V(sign * 0.167, 0.065, 0) + RZ(-sign * 0.614) @ V(-sign * 0.222, 0.297, -0.04)
        mount = V(sign * 0.282, 0.204, sign * 0.243)
        rod(mount, mount + Y * 0.074, 0.011, STEELWORK, RIM, 9, up=X)
        with tr(mount + Y * 0.055, RY(sign * 0.359)):
            die.bead(0.019, 0, 0.0055, ZINC, "99896D", 20, 5)
        ball(source, [0.018, 0.013, 0.021], VULCANIZED, BLACK, 12)
        socket = V(sign * 0.098, 0.425, 0.051)
        guide = die.rail([source, [sign * 0.108, 0.441, -0.017], socket], 4)
        tube(guide, 0.0145, VULCANIZED, "262621", 8, up=Y)
        for i, rot in enumerate(radial(8, 0.137)):
            pin_pos = V(0, 0.264, 0.162) + RX(-pi / 2) @ rot @ V(0, 0.035, 0)
            if sign * pin_pos[0] <= 0:
                continue
            j = i % 4
            wire = die.rail(
                [
                    socket,
                    [sign * (0.087 + j * 0.009), 0.408, 0.083],
                    [sign * (0.076 - 0.009 * j), 0.372 - 0.008 * j, pin_pos[2]],
                    pin_pos + [0, 0.037, 0.006],
                    pin_pos,
                ],
                4,
            )
            tube(wire, 0.0055, VULCANIZED, "291D17" if j == 1 else "131818", 7, up=X)
    # The oil pan has a pressed seam, a drain plug and drilled fasteners.
    with tr([0, -0.238, 0], RX(pi / 2)):
        die.press(O, [0.385, 0.572, 0.019], 0.057, PRESSED, IRON, 0.006)
        die.press([0, 0.012, 0.042], [0.35, 0.512, 0.119], 0.066, PRESSED, "3C4745", 0.021)
        for s in (-1, 1):
            for i in range(6):
                pin([s * 0.18, i * 0.088 - 0.22, 0.009], 0.0085, ZINC, "97816C", False)
        with tr([0.072, 0.168, 0.099]):
            drum(0.022, 0, 0.015, BRASS, "946946", 6)


def _crane():
    # The arm is a telescopic section. A row of vacant pin holes precedes
    # the locking pin and its split retainer.
    for s in (-1, 1):
        with tr([s * 0.066, 2.405, 0.398], RY(s * pi / 2) @ RZ(-s * 0.293)):
            die.press(O, [0.473, 0.094, 0.005], 0.009, TINPLATE, "C7A75F", 0.002, 3)
            stamp([0, 0.008, 0.003], "CAP.  1 TON", 0.05, "371D13", 0.665)
            for x in (-0.211, 0.211):
                pin([x, 0, 0.002], 0.0058, BRASS, IRON)
        with tr([s * 0.041, 2.653, 1.226], RY(s * pi / 2) @ RZ(-s * 0.31)):
            for x in [-0.114, 0, 0.114]:
                with tr([x, 0, 0]):
                    drum(0.017, -0.002, 0.002, CAST, BLACK, 14)
                    die.bead(0.017, 0.002, 0.003, ZINC, STEELY, 14, 4)
        with tr([s * 0.084, 1.71, -0.261], RY(s * pi / 2)):
            die.press(O, [0.087, 0.298, 0.008], 0.014, PRESSED, "AA8C60", 0.003, 4)
            for i in range(5):
                box([0, 0.053 - 0.023 * i, 0.0043], [0.058, 0.009, 0.001], CAST, IRON)
            for y in (-0.124, 0.124):
                pin([0, y, 0.003], 0.0075, ZINC, STEELY, False)
        for z, y in ((-0.249, 2.171), (0.903, 2.541), (1.528, 2.719), (-0.132, 0.548)):
            with tr([s * 0.098, y, z], RY(s * pi / 2)):
                die.bead(0.043, 0.001, 0.0058, ZINC, "ADA490", 22, 5)
                drum(0.017, 0.04, 0.055, BRASS, STEELY, 10)
                rod([0, -0.041, 0.048], [0, 0.049, 0.048], 0.0029, STEELWORK, RIM, 5, up=Z)
                die.bead(0.01, 0.048, 0.0025, STEELWORK, RIM, 15, 4, span=(0, pi))
    with tr([0, 0.535, -0.127], RX(0.469)):
        for y in (0.17, 1.146, 1.215):
            with tr([0, y, 0], RX(-pi / 2)):
                drum(0.069, -0.018, 0.018, ZINC, "74776D", 24)
                die.bead(0.066, 0.017, 0.005, BRIGHTWORK, RIM, 24, 5)
    pts = die.rail(
        [
            [0.043, 0.602, -0.104],
            [0.137, 0.691, -0.026],
            [0.146, 1.074, 0.146],
            [0.123, 1.566, 0.355],
            [0.05, 1.607, 0.414],
        ],
        5,
    )
    tube(pts, 0.012, VULCANIZED, "2E2925", 9, up=X)
    rod([0.081, 0.541, -0.122], [0.179, 1.214, -0.445], 0.014, STEELWORK, RIM, 9, up=X)
    rod([0.166, 1.127, -0.406], [0.19, 1.287, -0.477], 0.021, VULCANIZED, BLACK, 12, up=X, caps=True)
    with tr([0, 1.438, 1.472], RY(-2.836)):
        _engine()


def _display():
    # Returned steel channels sit behind the measured stock footprints.
    # Small inward-facing inventory cards are visible from the clerk's side.
    for x in (4.151, 5.41, 6.793, 8.05):
        with tr([x, 1.733, -0.602], RY(pi)):
            for s in (-1, 1):
                box([s * 0.018, 0, 0], [0.005, 1.351, 0.013], BRIGHTWORK, "848071")
            for y in np.arange(-0.64, 0.65, 0.053):
                box([0, y, -0.002], [0.009, 0.024, 0.004], CAST, BLACK)
            for y in (-0.6, -0.246, 0.108):
                die.press([0, y, 0.009], [0.063, 0.093, 0.017], 0.009, PRESSED, "6C6650", 0.003, 3)
                for u in (-0.032, 0.032):
                    pin([0, y + u, 0.017], 0.008, BRASS, STEELY)
    cards = [("1.20", "0.39", "0.69"), ("0.39", "0.95", "1.15"), ("0.89", "0.65", "1.25")]
    for k in range(3):
        y = 1.156 + k * 0.354 - 0.021
        with tr([6.1, y, -0.582], RY(pi)):
            for a in (-1, 1):
                box([0, a * 0.018, 0], [4.12, 0.004, 0.009], ZINC, "887A5B")
            for x in np.linspace(-1.91, 1.91, 11):
                pin([x, 0, -0.002], 0.0042, BRASS, STEELY, False)
            for i in range(3):
                x = (1 - i) * 1.336 + (0.243 if k != 1 else -0.316)
                with tr([x, 0, 0.008], RZ(rr(-0.027, 0.023))):
                    die.press(O, [0.131, 0.046, 0.006], 0.006, TINPLATE, "917449", 0.002, 3)
                    box([0, 0, 0.0036], [0.121, 0.038, 0.0015], CARDSTOCK, "DFCB9D")
                    stamp([0, 0, 0.0048], cards[k][i], 0.027, "452817", 0.648)
                    for dx in (-0.057, 0.057):
                        box([dx, 0, 0.0049], [0.005, 0.044, 0.002], BRASS, "827455")
    # Folded metal strip at the window sill and the two sliding channels.
    for i in range(3):
        x = 4.714 + i * 1.386
        for sign in (-1, 1):
            box([x + 0.628 * sign, 1.701, 0.081], [0.019, 1.287, 0.014], VULCANIZED, DARK)
            box([x + 0.64 * sign, 1.701, 0.069], [0.012, 1.311, 0.018], BRIGHTWORK, "BDAF8D")
            box([x, 1.706 + 0.633 * sign, 0.072], [1.27, 0.015, 0.02], ZINC, "918878")


def garage(paint, trim):
    _shell(layby.garage, paint, trim, renew=True)
    with tr([0.48, 0.022, -4.012]):
        stockroom.slab(
            [6.702, 0.022, 8.084], "sealer", "8A7359", 82, [(-0.828, 0.076, 0.219), (0.828, 0.076, 0.219)]
        )
    with tr([0.59, 0.908, -4.41]):
        stockroom.slab([1.658, 0.096, 0.767], "hardwood", "815C3D", 29, [])
    with tr([-1.991, 0.023, -2.139], RY(0.12)):
        _crane()
    _display()


def _letters(p, text, height, paint, aspect):
    # Match the advance and the cap height of the old decal. Keep the
    # centre of the original lettering and seat each return on the enamel.
    cap = height * (1.18 * 68 / 104)
    with tr(np.asarray(p) - 0.007 * Z):
        letterpress.relief(text, cap, 0.039, height * aspect / cap, "porcelain", paint)


def _extinguisher():
    with tr(O, RX(-pi / 2)):
        drum(0.086, 0, 0.048, CAST, IRON, 30)
        die.spin(
            [
                (0.086, 0.022),
                (0.086, 0.059),
                (0.083, 0.068),
                (0.083, 0.417),
                (0.081, 0.435),
                (0.072, 0.451),
                (0.038, 0.474),
                (0.033, 0.497),
            ],
            PORCELAIN,
            "9C3322",
            36,
        )
        for z in (0.104, 0.355):
            drum(0.085, z - 0.013, z + 0.013, STEELWORK, "7C735B", 28, caps=False)
            die.bead(0.085, z + 0.012, 0.0019, BRIGHTWORK, RIM, 28, 4)
        drum(0.034, 0.49, 0.539, BRASS, "B79962", 16)
        die.bead(0.036, 0.493, 0.0045, BRIGHTWORK, RIM, 24, 5)
    die.press([0, 0.233, 0.083], [0.119, 0.174, 0.009], 0.016, TINPLATE, "C7A861", 0.003, 4)
    for i, t in enumerate(("FIRE", "PULL PIN", "PRESS")):
        stamp([0, 0.277 - 0.046 * i, 0.0882], t, 0.03 if not i else 0.018, "60241B", 0.629)
    with tr([-0.073, 0.545, 0], RZ(-0.175)):
        die.press(O, [0.195, 0.03, 0.027], 0.012, PRESSED, "984131", 0.005, 3)
    with tr([0.031, 0.54, 0.044]):
        drum(0.038, -0.048, 0.002, BRASS, "AB9467", 20)
        drum(0.034, 0.001, 0.005, PHENOLIC, "E1CEA4", 20)
        die.bead(0.036, 0.004, 0.004, BRIGHTWORK, RIM, 22, 5)
        rod([-0.011, -0.017, 0.006], [0.013, 0.018, 0.006], 0.003, CAST, OX, 5, up=Z)
    tube(
        die.rail(
            [[0.029, 0.523, 0], [0.103, 0.537, -0.013], [0.154, 0.419, 0.01], [0.137, 0.193, 0.055]], 5
        ),
        0.014,
        VULCANIZED,
        DARK,
        8,
        up=Z,
    )
    rod([0.137, 0.204, 0.054], [0.123, 0.091, 0.065], [0.019, 0.048], PHENOLIC, BLACK, 14, up=Z)
    for y in (0.104, 0.355):
        box([0, y, -0.101], [0.056, 0.065, 0.057], ZINC, STEELY)


def _support(x, paint):
    with tr([x, 0, -0.89]):
        with tr(O, RX(-pi / 2)):
            die.spin(
                [
                    (0.293, 0.178),
                    (0.293, 0.211),
                    (0.284, 0.226),
                    (0.253, 0.239),
                    (0.225, 0.247),
                    (0.217, 0.268),
                    (0.215, 0.284),
                ],
                PRESSED,
                paint,
                36,
            )
            die.bead(0.229, 0.237, 0.0055, BRIGHTWORK, RIM, 40, 5)
            for h in (0.271, 1.241, 1.443, 3.613):
                die.bead(0.212, h, 0.0051, STEELWORK, IRON, 40, 4)
            die.spin(
                [
                    (0.207, 3.541),
                    (0.213, 3.59),
                    (0.23, 3.647),
                    (0.259, 3.666),
                    (0.267, 3.681),
                    (0.267, 3.738),
                    (0.282, 3.751),
                    (0.31, 3.765),
                    (0.323, 3.793),
                ],
                PRESSED,
                paint,
                40,
            )
            for rot in radial(8):
                with tr([0, 0, 0.222], rot):
                    with tr([0, 0.263, 0]):
                        drum(0.026, 0.002, 0.013, BRASS, "6A5D45", 9)
                        drum(0.02, 0.012, 0.034, ZINC, STEELY, 6)
                        drum(0.011, 0.033, 0.044, STEELWORK, IRON, 8)
        for side in (-1, 1):
            with tr(O, RY((1 - side) * pi / 2)):
                for dx in (-0.127, 0.127):
                    for y in (1.687, 2.127):
                        rod([dx, y, 0.151], [dx, y, 0.203], 0.012, ZINC, STEELY, 7, caps=True)
                # A shallow junction box and conduit clips above the number.
                die.press([0, 2.881, 0.214], [0.192, 0.264, 0.076], 0.029, PRESSED, "817F70", 0.01, 4)
                rimline([0, 2.881, 0.253], 0.167, 0.229, 0.02, 0.004, BRIGHTWORK, STEELY)
                for dy in (-0.095, 0.095):
                    pin([0, 2.881 + dy, 0.25], 0.0078, ZINC, IRON)
                rod([0, 3.008, 0.216], [0, 3.681, 0.216], 0.012, ZINC, STEELY, 9)
                for y in (3.184, 3.452):
                    box([0, y, 0.217], [0.078, 0.026, 0.031], BRIGHTWORK, "A19889")
        if x > 0:
            with tr([0.322, 0.372, 0], RY(0.737)):
                _extinguisher()


def _fluorescent():
    # Keep the radiating cylinders separate. Rolled lips, end caps and
    # spring clips shade their surroundings and reflect the canopy lights.
    for sign in (-1, 1):
        with tr([0.69 * sign, 0, 0], RY(sign * pi / 2)):
            for offset in (-0.082, 0.082):
                with tr([offset, 0, -0.031]):
                    drum(0.032, -0.005, 0.014, BRIGHTWORK, "A9ABA0", 16, caps=False)
                    drum(0.034, 0.009, 0.021, PHENOLIC, "B9B497", 16, caps=False)
            pin([0, 0.021, 0.023], 0.0078, ZINC, STEELY)
        with tr([0, 0.016, 0.184 * sign], RX(sign * 0.547)):
            box(O, [1.488, 0.058, 0.012], PORCELAIN, "CBC8AF")
            rod([-0.741, -0.028, 0], [0.741, -0.028, 0], 0.0065, BRIGHTWORK, "C5C6B9", 7)
        for a in (-1, 1):
            box([a * 0.525, 0.044, sign * 0.221], [0.041, 0.051, 0.011], ZINC, "747067")
            box([a * 0.525, 0.018, sign * 0.203], [0.041, 0.012, 0.042], BRIGHTWORK, RIM)


def canopy(paint, trim):
    _shell(layby.canopy, paint, trim, lettering=_letters)
    for x in (-3.576, 3.576):
        _support(x, paint)
    lamp = template(_fluorescent)
    for x in (-4.605, -1.55, 1.55, 4.605):
        for z in (-2.364, 0.16, 3.058):
            with tr([x, 3.687, z]):
                world.reuse(lamp)
    # Folded eaves, overlapping splices and a gutter receiver on each face.
    for side in (-1, 1):
        with tr([0, 0, 0.04], RY((1 - side) * pi / 2)):
            for x in (-5.312, -4.144, -2.962, -1.777, -0.599, 0.599, 1.777, 2.962, 4.144, 5.312):
                with tr([x, 3.922, 4.024]):
                    box([0, 0.06, 0], [0.021, 0.319, 0.009], PRESSED, "666454")
                    for y in (-0.079, 0.106, 0.176):
                        pin([0, y, 0.003], 0.0072, ZINC, "797866", False)
            box([0, 3.815, 3.963], [10.824, 0.033, 0.078], BRIGHTWORK, "8B8879")
            for x in (-5.005, 5.005):
                with tr([x, 3.813, 3.721], RX(pi / 2)):
                    die.turn(
                        [(0, 0.1), (0.029, 0.086), (0.061, 0.055), (0.119, 0.04)],
                        0.032,
                        0.003,
                        ZINC,
                        IRON,
                        18,
                    )
            for x in (-2.308, 2.308):
                with tr([x, 4.078, 4.042]):
                    box([0, 0.205, 0], [0.066, 0.119, 0.162], PRESSED, IRON)
                    pin([0, -0.04, 0.054], 0.012, ZINC, RIM)
    # External bumper sleeves, sacrificial metal rings and painted cap.
    for x in (-4.571, 4.571):
        with tr([x, 0, -0.89], RX(-pi / 2)):
            drum(0.141, 0.128, 0.16, CAST, "686353", 22)
            die.bead(0.121, 0.162, 0.006, ZINC, IRON, 26, 4)
            for level in (0.18, 0.413, 0.567, 0.787):
                die.bead(0.0815, level, 0.0047, BRIGHTWORK, "A49873", 24, 5)
            for rot in radial(4, 0.623):
                with tr([0, 0, 0.155], rot):
                    pin([0.111, 0, 0], 0.012, ZINC, RIM, False)
