"""Horizontal pump skid, moving handwheel and mechanical manometer.

The dial, stem and discharge plane are interchangeable with the first
generation. The relief bore ends exactly at VENT, not above the particles.
"""

from .fittings import *
from .works import GAUGE, VENT


def valve(radius, spokes, color):
    """Dished casting with curved spokes, bosses, tapered bore and spinner."""
    with tr(O, scale=radius):
        # The shallow recess on the back of the handwheel is a finger grip.
        turn(
            [
                (0.941, -0.052),
                (0.984, -0.081),
                (1.028, -0.074),
                (1.062, -0.049),
                (1.077, -0.012),
                (1.071, 0.029),
                (1.046, 0.058),
                (1.013, 0.071),
                (0.978, 0.072),
                (0.942, 0.057),
                (0.922, 0.024),
                (0.919, -0.014),
                (0.941, -0.052),
            ],
            ENAMEL,
            color,
            104,
        )
        torus(1.075, 0.001, 0.0046, CAST, tint(color, 0.73), 104, 5)
        for rot in radial(spokes):
            with tr(O, rot):
                y = np.linspace(0.13, 0.974, 16)
                s = (y - 0.13) / 0.844
                curve = coord(-0.121 * np.maximum(0, np.sin(pi * s)) ** 1.21, y, -0.078 * (1 - s**1.3))
                width = 0.049 + 0.079 * (1 - s) ** 3 + 0.055 * s**7
                tube(curve, width, CAST, color, 13, up=Z, stretched=0.714)
                # Raised rib left by the two-part sand mould.
                tube(curve + coord(0, 0, width * 0.699), width * 0.214, ENAMEL, color, 7, up=Z)
        turn(
            [
                (0.105, -0.164),
                (0.189, -0.164),
                (0.214, -0.15),
                (0.246, -0.107),
                (0.244, -0.05),
                (0.214, 0.045),
                (0.191, 0.075),
                (0.11, 0.075),
            ],
            CAST,
            color,
            56,
        )
        washer(0.176, 0.084, 0.066, 0.094, STEELWORK, "675c4b", 36, 0.006)
        hexhead(0.141, 0.093, 0.198, ZINC, NICKEL, 0.261)
        thread(0.074, 0.184, 0.236, 0.026, STEELWORK, GUN, 22)
        cap(0.071, 0.23, 0.245, STEELWORK, NICKEL, 0.009, 30)
        with tr([0, 1, 0]):
            cap(0.112, -0.084, 0.093, CAST, color, 0.016, 24)
            hexhead(0.095, 0.092, 0.146, BRASS, NICKEL, pi / 6)
            drum(0.055, 0.105, 0.556, STEELWORK, TIN, 24)
            turn(
                [
                    (0.044, 0.17),
                    (0.071, 0.17),
                    (0.087, 0.206),
                    (0.091, 0.281),
                    (0.075, 0.421),
                    (0.086, 0.49),
                    (0.092, 0.527),
                    (0.089, 0.551),
                    (0.071, 0.566),
                    (0.041, 0.566),
                ],
                PHENOLIC,
                "292525",
                32,
            )
            for z in (0.232, 0.246, 0.5, 0.518):
                torus(0.09, z, 0.0042, GUM, "181713", 32)
            washer(0.064, 0.029, 0.565, 0.583, STEELWORK, IRON, 30, 0.005)
            screw([0, 0, 0.574], 0.058, TIN)
        # One contrasting stroke crosses the painted rim at a known angle.
        with tr(O, RZ(-pi / 2)):
            # A short arc following the existing rim profile.
            zlathe(
                [
                    (1.067, -0.051),
                    (1.082, -0.012),
                    (1.076, 0.027),
                    (1.053, 0.06),
                    (1.022, 0.076),
                    (0.982, 0.077),
                    (0.946, 0.064),
                    (0.925, 0.026),
                ],
                ENAMEL,
                IVORY,
                8,
                False,
                (pi - 0.05, pi + 0.05),
            )


def pointer():
    # Blackened needle with a red tip, short counterweight and friction nut.
    poly(
        [
            [-0.0065, -0.029],
            [0.0065, -0.029],
            [0.0042, 0.012],
            [0.00094, 0.098],
            [-0.00094, 0.098],
            [-0.0042, 0.012],
        ],
        0.0062,
        0.0016,
        ENAMEL,
        "242323",
    )
    poly(
        [[-0.0019, 0.070], [0.0019, 0.070], [0.00061, 0.102], [-0.00061, 0.102]],
        0.00645,
        0.00044,
        ENAMEL,
        "9d2616",
    )
    with tr([0, -0.031, 0]):
        cap(0.0108, 0.004, 0.0072, ENAMEL, "262421", 0.0006, 25)
    cap(0.0104, 0.002, 0.0092, STEELWORK, GUN, 0.001, 26)
    washer(0.0089, 0.004, 0.0084, 0.0106, BRASS, YELLOW, 26)
    screw([0, 0, 0.0095], 0.0058, NICKEL)


def instrument():
    """Crimped case, dial and scales. Glass is a separate 225 mm round Pane."""
    cap(0.132, -0.099, -0.009, CAST, "353b3a", 0.009, 80)
    turn(
        [
            (0.129, -0.094),
            (0.138, -0.091),
            (0.14, -0.087),
            (0.14, -0.079),
            (0.138, -0.075),
            (0.133, -0.073),
        ],
        STEELWORK,
        IRON,
        84,
    )
    cap(0.074, -0.112, -0.089, CAST, IRON, 0.004, 40)
    for z in (-0.072, -0.037, -0.024):
        torus(0.132, z, 0.0026, STEELWORK, IRON, 80)
    with tr([0, 0.119, -0.048], RX(-pi / 2)):
        hexhead(0.012, 0.008, 0.022, BRASS, GUN)
        drum(0.0064, 0.021, 0.027, GUM, RUBBER, 16)
    turn(
        [
            (0.113, -0.026),
            (0.131, -0.029),
            (0.135, -0.025),
            (0.138, -0.019),
            (0.138, 0.005),
            (0.137, 0.011),
            (0.133, 0.014),
            (0.127, 0.015),
            (0.12, 0.0145),
            (0.117, 0.0139),
            (0.116, 0.012),
            (0.116, -0.014),
        ],
        ZINC,
        NICKEL,
        96,
    )
    torus(0.1381, -0.005, 0.0013, STEELWORK, GUN, 96)
    torus(0.131, 0.0145, 0.0009, BRASS, TIN, 96)
    torus(0.120, 0.0144, 0.0011, ZINC, SILVER, 96)
    washer(0.117, 0.111, 0.010, 0.0134, GUM, RUBBER, 84)
    washer(0.1174, 0.109, -0.001, 0.0102, ZINC, "c4ba9e", 84)
    drum(0.115, -0.012, 0.0008, DIAL, "faf5df", 100)
    for a in radial(3, pi):
        with tr(O, a):
            screw([0, 0.129, 0.0148], 0.0032, TIN)
    # A narrow printed warning sector follows the scale.
    zlathe([(0.1081, 0.00116), (0.1036, 0.00116)], ENAMEL, "b0442d", 24, True, (pi - 2.31, pi - 1.383))
    for i, angle in enumerate(np.linspace(-2.31, 2.31, 101)):
        with tr(O, RZ(-angle)):
            big = i % 10 == 0
            ink = "962b1b" if i >= 80 else "1b1b19"
            length = 0.015 if big else 0.0091 if i % 5 == 0 else 0.0045
            width = 0.00212 if big else 0.00145 if i % 5 == 0 else 0.00088
            box([0, 0.103 - length * 0.5, 0.00111], [width, length, 0.00037], ENAMEL, ink)
        if i % 10 == 0:
            stamp([0.077 * sin(angle), 0.077 * cos(angle), 0.00121], str(i // 10), 0.0144, ink, 0.737)
    for r in (0.0868, 0.1032):
        torus(r, 0.00127, 0.00046, ENAMEL, "4b483d", 106, 4, span=(pi - 2.31, pi + 2.31))
    for i, angle in enumerate(np.linspace(-2.31, -2.31 + 4.62 * 140 / 145.038, 29)):
        with tr(O, RZ(-angle)):
            box([0, 0.060, 0.00131], [0.0011, 0.005 if i % 4 == 0 else 0.0026, 0.00052], ENAMEL, "9a391e")
        if i % 4 == 0:
            stamp([0.05 * sin(angle), 0.05 * cos(angle), 0.00149], str(i * 5), 0.0072, "933b27", 0.68)
    stamp([0, 0.0238, 0.00146], "BAR", 0.013, "30291e", 0.76)
    stamp([0, -0.0252, 0.00145], "PSI", 0.0083, "a03926", 0.73)
    stamp([0, -0.0514, 0.00145], "M / 04", 0.0103, "27241d", 0.73)
    stamp([0, -0.065, 0.00145], "EN 837-1", 0.0067, GUN, 0.73)
    stamp([0, -0.08, 0.00145], "CL 1.6", 0.0061, GUN, 0.72)
    for side in (-1, 1):
        screw([side * 0.032, -0.049, 0.00103], 0.0026, TIN)
    drum(0.01, 0.001, 0.004, STEELWORK, GUN, 24)


def relief():
    """Relief cartridge. The outlet is an actual blind bore with a radiused lip."""
    with tr(VENT, RX(-pi / 2)):
        # Saddle, seal, locknut and a few visible turns of the lower thread.
        turn(
            [
                (0.029, -0.169),
                (0.039, -0.151),
                (0.042, -0.144),
                (0.042, -0.14),
                (0.039, -0.136),
                (0.023, -0.136),
            ],
            COPPER,
            "965a3b",
            48,
        )
        washer(0.04, 0.023, -0.139, -0.132, GUM, OAKUM, 48)
        hexhead(0.049, -0.132, -0.104, STEELWORK, "7e7768", 0.42)
        thread(0.0281, -0.105, -0.094, 0.0031, BRASS, YELLOW, 34)
        washer(0.034, 0.024, -0.096, -0.092, COPPER, "bd6d46", 44)
        hexhead(0.0419, -0.092, -0.069, BRASS, "b77b35", 0.32)
        # Recessed spring housing, oil-black relief grooves and swaged upper neck.
        turn(
            [
                (0.024, -0.075),
                (0.032, -0.07),
                (0.034, -0.066),
                (0.034, -0.061),
                (0.033, -0.059),
                (0.033, -0.055),
                (0.034, -0.054),
                (0.034, -0.0505),
                (0.032, -0.049),
                (0.029, -0.048),
                (0.026, -0.045),
                (0.025, -0.04),
                (0.025, -0.03),
                (0.024, -0.029),
            ],
            BRASS,
            "cc944b",
            62,
        )
        for z, r in ((-0.058, 0.033), (-0.052, 0.034), (-0.042, 0.02545)):
            torus(r, z, 0.00077, STEELWORK, IRON, 64, 5)
        washer(0.027, 0.018, -0.039, -0.036, COPPER, "a85929", 48)
        thread(0.0222, -0.038, -0.023, 0.00264, STEELWORK, NICKEL, 36)
        drum(0.017, -0.036, -0.018, GUM, "0d0a08", 44)
        washer(0.028, 0.0165, -0.029, -0.026, STEELWORK, IRON, 54)
        turn(
            [
                (0.021, -0.026),
                (0.029, -0.026),
                (0.0301, -0.0254),
                (0.0306, -0.024),
                (0.0306, -0.014),
                (0.029, -0.013),
                (0.0274, -0.012),
                (0.0274, -0.009),
                (0.028, -0.008),
                (0.0302, -0.007),
                (0.0302, -0.0031),
                (0.0294, -0.001),
                (0.0278, 0),
                (0.026, 0),
                (0.0191, 0),
                (0.0178, -0.0007),
                (0.0168, -0.0022),
                (0.0168, -0.0048),
                (0.0168, -0.022),
            ],
            ZINC,
            "bdb8ab",
            72,
        )
        torus(0.0276, -0.0103, 0.00083, STEELWORK, "5d584d", 60, 6)
        for rot in radial(68):
            with tr([0, 0, -0.0196], rot):
                rod([-0.0011, 0.0305, -0.0041], [0.0011, 0.0305, 0.0041], 0.00057, STEELWORK, NICKEL, 5)
        # Bent tamper wire threaded through a cross-drilled lug, lead seal.
        with tr([-0.033, -0.002, -0.081], RY(-pi / 2)):
            cap(0.009, -0.005, 0.014, BRASS, "ba8242", 0.001, 18)
            screw([0, 0, 0.014], 0.005, TIN)
        rope(
            [
                [-0.04, -0.006, -0.079],
                [-0.059, 0.012, -0.079],
                [-0.066, 0.026, -0.104],
                [-0.063, 0.043, -0.144],
                [-0.052, 0.055, -0.155],
                [-0.041, 0.049, -0.125],
                [-0.044, 0.02, -0.102],
                [-0.039, 0.002, -0.09],
            ],
            0.00096,
            STEELWORK,
            "92836d",
            7,
            5,
        )
        with tr([-0.057, 0.051, -0.148], RX(-pi / 2) @ RY(-0.42)):
            cap(0.011, -0.004, 0.0035, ZINC, "978977", 0.0016, 26)
            torus(0.0088, 0.0034, 0.0005, STEELWORK, GUN, 22, 4)
            stamp([0, 0, 0.0036], "4", 0.009, IRON)


def union(sign, color):
    """Bolted flange pair around the bypass, with raised faces and a gasket."""
    with tr([sign * 0.217, 0.966, 0.322], RY(pi / 2)):
        drum(0.089, -0.005, 0.005, GUM, OAKUM, 48)
        for s in (-1, 1):
            with tr(O, RY(pi if s < 0 else 0)):
                turn(
                    [
                        (0.054, 0.002),
                        (0.084, 0.002),
                        (0.086, 0.004),
                        (0.098, 0.005),
                        (0.102, 0.009),
                        (0.102, 0.026),
                        (0.099, 0.03),
                        (0.083, 0.03),
                        (0.073, 0.03),
                        (0.069, 0.032),
                        (0.065, 0.037),
                        (0.061, 0.053),
                        (0.058, 0.055),
                        (0.054, 0.055),
                    ],
                    CAST,
                    color,
                    48,
                )
                torus(0.056, 0.055, 0.0022, COPPER, "80573c", 40, 6)
                for rot in radial(6, pi / 6):
                    p = rot @ V(0, 0.084, 0.03)
                    if s == sign:
                        stud(p, 0.0117, "958775", long=p[0] * sign > 0)
                    else:
                        with tr(p):
                            hexhead(0.012, -0.0002, 0.009, STEELWORK, GUN, rr(0, 1.04))


def bypass(color):
    for sign in (-1, 1):
        a = np.linspace(0, pi / 2, 18)
        p = coord(sign * (0.372 + 0.12 * np.cos(a)), 0.862 + 0.104 * np.sin(a), 0.261 + 0.061 * np.sin(a))
        run = np.vstack(
            (
                [sign * 0.492, 0.654, 0.139],
                [sign * 0.492, 0.85, 0.254],
                p,
                [sign * 0.361, 0.966, 0.322],
                [0, 0.966, 0.322],
            )
        )
        tube(run, 0.055, COPPER, "ac6941", 36, up=Z)
        with tr([sign * 0.492, 0.785, 0.216], RX(-1.04)):
            cap(0.077, -0.055, 0.019, CAST, color, 0.004, 34)
            hexhead(0.073, 0.016, 0.046, BRASS, "a87646", 0.11)
            torus(0.055, 0.048, 0.0022, COPPER, RUSSET, 36)
        union(sign, color)
    # Bell and gland under the handwheel.
    with tr([0, 0.966, 0.321]):
        cap(0.126, -0.166, 0.052, CAST, color, 0.027, 48)
        for side in (-1, 1):
            with tr([side * 0.107, 0, 0.001], RY(side * pi / 2)):
                cap(0.074, -0.047, 0.042, CAST, color, 0.007, 38)
                torus(0.068, 0.036, 0.004, CAST, tint(color, 0.8), 40)
        cap(0.114, 0.042, 0.054, GUM, OAKUM, 0.002, 46)
        cap(0.118, 0.052, 0.075, CAST, color, 0.004, 48)
        for rot in radial(8, pi / 8):
            stud(rot @ V(0, 0.098, 0.075), 0.0118, NICKEL)
        turn(
            [
                (0.084, 0.073),
                (0.076, 0.076),
                (0.067, 0.08),
                (0.062, 0.092),
                (0.061, 0.103),
                (0.058, 0.106),
                (0.031, 0.106),
            ],
            CAST,
            color,
            40,
        )
        washer(0.052, 0.02, 0.105, 0.111, GUM, OAKUM, 40)
        hexhead(0.051, 0.109, 0.13, BRASS, YELLOW, 0.13)
        thread(0.019, 0.12, 0.166, 0.0058, ZINC, NICKEL, 24)
    relief()
    # Vertical impulse tap into the bottom socket of the gauge.
    with tr([GAUGE[0], 0.966, 0.304], RX(-pi / 2)):
        cap(0.039, 0.032, 0.069, COPPER, "9c603a", 0.005, 32)
        hexhead(0.034, 0.064, 0.089, BRASS, YELLOW, 0.233)
        drum(0.019, 0.084, 0.215, BRASS, "af793b", 24)
        for z in (0.093, 0.17, 0.203):
            torus(0.019, z, 0.0023, BRASS, "97632d", 28)
        cap(0.028, 0.105, 0.165, CAST, color, 0.004, 30)
        hexhead(0.028, 0.19, 0.228, BRASS, YELLOW)
        casing([0, 0, 0.222], [0.055, 0.055, 0.041], BRASS, "b48147", 0.005, 0.002)
        with tr([0, 0.023, 0.139], RX(-pi / 2)):
            hexhead(0.019, -0.008, 0.01, BRASS, NICKEL)
            drum(0.009, 0.009, 0.025, BRASS, YELLOW, 16)
            rod([-0.043, 0, 0.024], [0.043, 0, 0.024], 0.0067, STEELWORK, "706955", 14, caps=True)
    with tr(GAUGE):
        instrument()


def drive(color):
    """Motor bell, longitudinal cooling fins, volute and inspection plug."""
    with tr([0, 0.656, -0.041], RY(pi / 2)):
        cap(0.311, -0.651, 0.607, CAST, color, 0.032, 64)
        for rot in radial(32):
            with tr([0, 0, -0.282], rot @ RY(pi / 2)):
                # One-piece cooling fin with a round-ended silhouette.
                shell([0, 0.329, 0], [0.655, 0.064, 0.012], 0.027, 0.004, CAST, colorvar(color, 0.055), 3)
        for z in (-0.641, 0.084, 0.576):
            with tr(Z * z):
                cap(0.378, -0.026, -0.003, CAST, color, 0.004, 64)
                drum(0.365, -0.004, 0.003, GUM, "181513", 50)
                cap(0.38, 0.002, 0.026, CAST, color, 0.005, 64)
                for rot in radial(12, pi / 12):
                    stud(rot @ V(0, 0.35, 0.026), 0.0145, "918673")
                    with tr(rot @ V(0, 0.35, -0.026), RY(pi)):
                        hexhead(0.014, -0.001, 0.013, STEELWORK, "7e7660")
        # A fan grille with a concentric wire guard in front of the inlet.
        with tr([0, 0, -0.646], RY(pi)):
            turn(
                [
                    (0.284, 0),
                    (0.305, 0.031),
                    (0.306, 0.059),
                    (0.295, 0.093),
                    (0.276, 0.111),
                    (0.26, 0.12),
                    (0.221, 0.12),
                    (0.216, 0.11),
                    (0.215, 0.067),
                ],
                CAST,
                color,
                54,
            )
            drum(0.227, 0.043, 0.069, GUM, "17191c", 54)
            for rot in radial(8):
                with tr(O, rot):
                    poly(
                        [[-0.036, 0.022], [0.024, 0.033], [0.09, 0.17], [0.029, 0.184]],
                        0.077,
                        0.01,
                        STEELWORK,
                        IRON,
                    )
                    rod([0, 0.04, 0.113], [0, 0.225, 0.113], 0.0042, STEELWORK, GUN, 8)
            for i in range(10):
                torus(0.067 + i * 0.0162, 0.117, 0.0035, STEELWORK, "858173", 48, 5)
            cap(0.063, 0.074, 0.127, CAST, color, 0.01, 40)
            torus(0.22, 0.122, 0.004, STEELWORK, GUN, 48)
            for rot in radial(8):
                screw(rot @ V(0, 0.244, 0.12), 0.007, "908574")
        # Radial pump casing.
        turn(
            [
                (0.29, 0.084),
                (0.326, 0.108),
                (0.339, 0.121),
                (0.342, 0.152),
                (0.34, 0.168),
                (0.328, 0.182),
                (0.315, 0.2),
                (0.314, 0.293),
                (0.339, 0.325),
                (0.351, 0.367),
                (0.357, 0.428),
                (0.354, 0.484),
                (0.348, 0.525),
                (0.329, 0.557),
            ],
            CAST,
            color,
            72,
        )
        for z in (0.121, 0.171, 0.312, 0.537):
            torus(0.331, z, 0.0071, CAST, tint(color, 1.08), 60)
        cap(0.255, 0.594, 0.631, CAST, color, 0.011, 56)
        drum(0.164, 0.628, 0.639, GUM, OAKUM, 48)
        cap(0.166, 0.638, 0.659, CAST, "79795f", 0.003, 46)
        for rot in radial(8):
            stud(rot @ V(0, 0.219, 0.631), 0.017, IRON)
            stud(rot @ V(0, 0.138, 0.659), 0.0145, "887961")
        with tr([0, 0.344, -0.323], RX(-pi / 2)):
            cap(0.054, -0.051, 0.023, CAST, color, 0.005, 26)
            hexhead(0.048, 0.019, 0.042, STEELWORK, IRON)
        with tr([0, 0.443, -0.324], RY(pi / 2)):
            torus(0.063, 0, 0.014, STEELWORK, "827866", 36, 9)
    # A short axial inlet elbow drops into a bolted sleeve in the plinth.
    angle = np.linspace(0, pi / 2, 19)
    elbow = coord(0.613 + 0.095 * np.sin(angle), 0.561 + 0.095 * np.cos(angle), -0.041)
    inlet = np.vstack((elbow, [0.708, 0.552, -0.041], [0.708, 0.175, -0.041]))
    tube(inlet, 0.077, CAST, "817f62", 32, up=Z)
    for pos, r, finish in (
        ([0.708, 0.172, -0.041], 0.077, "75745a"),
        ([0.052, 0.172, -0.083], 0.089, color),
    ):
        with tr(pos, RX(-pi / 2)):
            drum(r, 0, 0.187, CAST, finish, 32)
            cap(0.13, 0, 0.025, STEELWORK, GUN, 0.005, 40)
            washer(0.119, 0.077, 0.022, 0.033, GUM, OAKUM, 38)
            cap(0.128, 0.032, 0.054, CAST, finish, 0.004, 40)
            for rot in radial(8, pi / 8):
                stud(rot @ V(0, 0.107, 0.054), 0.0118, "968670")
    # Electrical enclosure & cable gland, including the flexible tail at the back.
    with tr([-0.32, 0.721, -0.396], RY(pi)):
        shell(O, [0.273, 0.228, 0.201], 0.021, 0.009, CAST, color)
        shell([0, 0, 0.104], [0.278, 0.234, 0.016], 0.018, 0.006, CAST, colorvar(color))
        for x in (-0.112, 0.112):
            for y in (-0.089, 0.089):
                stud([x, y, 0.112], 0.009, IRON)
        nameplate([0, 0.012, 0.112], 0.16, 0.058, "ceb887", "380 V", 0.03)
        with tr([0.12, -0.036, 0], RY(pi / 2)):
            hexhead(0.039, 0, 0.053, BRASS, "bc8444")
            cap(0.03, 0.053, 0.078, GUM, "1e1b19", 0.006, 24)
    rope(
        [
            [-0.516, 0.685, -0.396],
            [-0.584, 0.679, -0.407],
            [-0.648, 0.566, -0.433],
            [-0.68, 0.383, -0.453],
            [-0.572, 0.212, -0.458],
            [-0.336, 0.194, -0.45],
            [0.111, 0.192, -0.436],
            [0.323, 0.302, -0.256],
        ],
        0.018,
        GUM,
        "25221d",
        11,
        5,
        up=Z,
    )
    # Mechanical support between the bypass body and the main casing.
    with tr([0, 0.88, 0.204], RX(-0.74)):
        cap(0.108, -0.175, 0.04, CAST, color, 0.021, 38)
        cap(0.134, -0.067, -0.019, CAST, color, 0.007, 38)
    # Side access cover and oil level.
    with tr([0.355, 0.591, 0.301]):
        cap(0.102, -0.116, 0.034, CAST, color, 0.009, 42)
        cap(0.088, 0.032, 0.041, GUM, OAKUM, 0.002, 32)
        cap(0.094, 0.041, 0.058, CAST, color, 0.0035, 36)
        for rot in radial(6):
            stud(rot @ V(0, 0.074, 0.058), 0.009, "96836a")
        hexhead(0.053, 0.057, 0.076, BRASS, YELLOW, pi / 6)
        drum(0.038, 0.076, 0.081, GUM, "241b11", 38)
        poly(arc2d(0, 0, 0.034, 0.034, pi, tau, 22), 0.082, 0.002, ENAMEL, "76421e")
        torus(0.036, 0.081, 0.003, BRASS, NICKEL, 42)
        for x in (-0.023, 0.023):
            box([x, 0, 0.0826], [0.018, 0.002, 0.001], DIAL, IVORY)


def pump(color, tag):
    """Skid centred on the floor, controls towards the operator (+Z)."""
    casing([0, 0.086, 0], [1.68, 0.172, 1.033], PLINTH, "898475", 0.04, 0.008)
    for s in (-1, 1):
        with tr([0, 0.218, s * 0.349]):
            box(O, [1.49, 0.088, 0.032], STEELWORK, "574f43")
            for y in (-0.039, 0.039):
                shell([0, y, 0], [1.54, 0.014, 0.137], 0.005, 0.002, STEELWORK, "6b6353", 2)
        for x in (-0.69, -0.27, 0.14, 0.67):
            with tr([x, 0.264, s * 0.349], RX(-pi / 2)):
                stud(O, 0.026, "8d795f", long=True)
        for x in (-0.468, 0.389):
            with tr([x, 0.264, s * 0.228]):
                shell([0, 0.012, 0], [0.285, 0.026, 0.32], 0.009, 0.004, GUM, "191715", 2)
                shell([0, 0.04, 0], [0.284, 0.036, 0.319], 0.012, 0.004, CAST, color, 3)
                for i in (-1, 1):
                    with tr([i * 0.094, 0, 0], RY(pi / 2)):
                        poly(
                            [
                                [-0.146, 0.053],
                                [0.151, 0.053],
                                [0.146, 0.235],
                                [-0.046, 0.257],
                                [-0.119, 0.097],
                            ],
                            0.014,
                            0.028,
                            CAST,
                            color,
                        )
                    with tr([i * 0.066, 0.057, s * 0.127], RX(-pi / 2)):
                        stud(O, 0.017, NICKEL)
                box([0, 0.122, 0], [0.18, 0.18, 0.04], CAST, color)
    drive(color)
    bypass(color)
    # Pump serial / rating plate on stand-offs.
    with tr([-0.452, 0.555, 0.33]):
        for x in (-0.144, 0.144):
            with tr([x, 0, 0]):
                drum(0.026, -0.142, -0.009, STEELWORK, IRON, 18)
        shell(O, [0.389, 0.14, 0.021], 0.012, 0.003, CAST, IRON, 3)
        shell([0, 0, 0.012], [0.368, 0.123, 0.004], 0.006, 0.001, BRASS, "c3a76a", 3)
        for x in (-0.17, 0.17):
            for y in (-0.047, 0.047):
                screw([x, y, 0.014], 0.006, "898172")
        stamp([0, 0.021, 0.0143], tag, 0.048, "251e16", 0.64)
        box([0, -0.01, 0.01421], [0.305, 0.0018, 0.00027], ENAMEL, "392b1e")
        stamp([0, -0.032, 0.01432], "Q 110   /   1460 RPM", 0.014, "211b14")
