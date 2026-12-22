"""Metered service equipment. The pump is a pair of opposed mechanisms.

The housing is open behind each display. Drums are recessed, punches are
dimensioned from the counter pitch, and both faces share the same meter
reading. The safety glazing remains an independently rendered pane.
"""

from . import forming as die
from .finishes import (
    BRASS,
    BRIGHTWORK,
    CARDSTOCK,
    CAST,
    DIAL,
    PHENOLIC,
    PORCELAIN,
    PRESSED,
    STEELWORK,
    TINPLATE,
    VULCANIZED,
    ZINC,
)
from .hardware import *
from .layby import BLACK, BRIGHT, DARK, GASKET, IRON, RED, RIM, STEELY, TEAL, bolt4, rimline

ASH = "393D37"
HIDE = "251F19"
OLD = "B49765"
BRONZED = "C8AA6A"
NICKEL = "E4DFD0"
FLEET = "EEE5C4"


def _fix(p, r=0.005, c=STEELY):
    """A domed slotted screw head with a discoloured land under the head."""
    with tr(p, RZ(rr(0, pi))):
        drum(r * 1.27, -r * 0.23, r * 0.067, CAST, "574B39", 14)
        die.spin(
            [(r, 0.0), (r, 0.19 * r), (0.91 * r, 0.316 * r), (0.55 * r, 0.431 * r), (0.17 * r, 0.441 * r)],
            BRIGHTWORK,
            c,
            16,
        )
        drum(0.39 * r, 0.31 * r, 0.449 * r, STEELWORK, c, 10)
        box([0, 0, r * 0.44], [r * 1.52, r * 0.206, r * 0.087], VULCANIZED, BLACK)


def _roller(x, digit, cream, offset):
    """Ten characters at 36 degree pitch, printed around the cylinder."""
    with tr([x, 0, 0.195]):
        r = 0.0608
        hue = "E6D9BA" if cream else "24231E"
        with tr(O, RY(pi / 2)):
            die.spin(
                [
                    (0.052, -0.0188),
                    (0.058, -0.0188),
                    (0.06, -0.0183),
                    (r, -0.0172),
                    (r, 0.0172),
                    (0.06, 0.0183),
                    (0.058, 0.0188),
                    (0.052, 0.0188),
                ],
                PHENOLIC,
                hue,
                68,
            )
            drum(0.059, -0.0191, 0.0191, STEELWORK, "494335", 35)
            for s in (-1, 1):
                die.bead(0.0603, s * 0.0179, 0.00045, STEELWORK, "81735E" if cream else "393630", 42, 4)
        for k in (-1, 0, 1):
            t = np.linspace(-0.303, 0.303, 13) + offset + tau * 0.1 * k
            u = np.array([-0.01535, 0.01535])
            code = 48 + (int(digit) + k) % 10
            uv = griduv(2, len(t)) * [1 / 16, 1 / 8] + [(code % 16) / 16, (7 - code // 16) / 8]
            rr0 = r + 0.00033
            g = coord(u, rr0 * np.sin(t[:, None]), rr0 * np.cos(t[:, None]))
            grid(g, INK, "B51C12" if cream else "FFF2CB", uv, n=unit(g * [0, 1, 1]))


def reading(grade):
    # 37.8 or 41.2 cents per gallon, volume in hundredths of one gallon.
    price = 378 if grade == "REGULAR" else 412
    volume = 1894
    sale = (price * volume + 500) // 1000
    return price, volume, sale


def _counter(y, digits, title, unit_code):
    with tr([-0.042, y, 0]):
        rod([-0.117, 0, 0.195], [0.117, 0, 0.195], 0.0058, BRASS, OLD, 12)
        die.press([0, 0, 0.119], [0.208, 0.114, 0.008], 0.013, CAST, "151412", 0.002, 4)

        def bezel(size, corner, section, m, c, segments, flats=1):
            die.draw(
                [0, 0, 0.246], size, corner, [(w, 0.677 * z) for w, z in section], m, c, segments, flats
            )

        # Black internal cheek and raised escutcheon. The four drums sit
        # clear of the rim, so the two shadow lines follow its actual depth.
        bezel(
            [0.206, 0.09],
            0.014,
            [
                (0, 0.0001),
                (0, 0.009),
                (0.002, 0.012),
                (0.007, 0.012),
                (0.008, 0.011),
                (0.009, 0.0001),
                (0, 0.0001),
            ],
            PHENOLIC,
            BLACK,
            5,
        )
        bezel(
            [0.212, 0.092],
            0.015,
            [
                (0.002, 0.0003),
                (0.001, 0.002),
                (0.002, 0.012),
                (0.008, 0.021),
                (0.009, 0.028),
                (0.011, 0.03),
                (0.012, 0.0295),
                (0.013, 0.027),
                (0.013, 0.019),
                (0.006, 0.004),
                (0.002, 0.0003),
            ],
            BRIGHTWORK,
            "827D6F",
            7,
            2,
        )
        bezel(
            [0.189, 0.065],
            0.008,
            [
                (0, 0.018),
                (0.0, 0.029),
                (0.001, 0.03),
                (0.004, 0.029),
                (0.006, 0.025),
                (0.007, 0.011),
                (0.0, 0.018),
            ],
            PHENOLIC,
            "272823",
            5,
        )
        for k, ch in enumerate(digits):
            _roller(
                (k - 1.5) * 0.041 + (0.006 if k > 1 else -0.006), ch, k > 1, (0.0, -0.006, 0.002, 0.048)[k]
            )
        for x in (-0.047, 0, 0.047):
            die.press(
                [x, 0, 0.2615],
                [0.009 if not x else 0.0026, 0.057, 0.003],
                0.0012,
                PHENOLIC,
                "262526",
                0.00088,
                3,
            )
        with tr([0, -0.017, 0.2631]):
            drum(0.00357, 0, 0.0013, PORCELAIN, FLEET, 16)
        for s in (-1, 1):
            _fix([s * 0.113, 0, 0.2482], 0.0042, BRONZED)
            box([s * 0.103, 0.056, 0.248], [0.055, 0.00126, 0.00018], TINPLATE, RED)
        stamp([0, 0.056, 0.2486], title, 0.021, DARK, 0.648)
        stamp([-0.146, 0, 0.2486], unit_code, 0.026, RED, 0.615)


def _watch():
    with tr([0.145, 1.283, 0.2475]):
        drum(0.055, -0.004, 0.003, VULCANIZED, BLACK, 44)
        die.spin(
            [
                (0.054, 0),
                (0.055, 0.007),
                (0.0545, 0.012),
                (0.052, 0.018),
                (0.05, 0.0196),
                (0.047, 0.019),
                (0.046, 0.016),
                (0.046, 0.01),
                (0.048, 0.007),
            ],
            BRASS,
            "B99A68",
            56,
        )
        die.bead(0.051, 0.0197, 0.00165, BRIGHTWORK, NICKEL, 48, 6)
        drum(0.049, 0.006, 0.009, DIAL, "F3E9CA", 45)
        for i in range(31):
            with tr(O, RZ(-2.16 + i * 0.144)):
                box(
                    [0, 0.038, 0.0095],
                    [0.00152 if not i % 5 else 0.00091, 0.011 if not i % 5 else 0.0052, 0.00052],
                    PHENOLIC,
                    "943B2D" if i > 25 else DARK,
                )
                if i % 10 == 0:
                    with tr(O, RZ(2.16 - i * 0.144)):
                        t = 2.16 - i * 0.144
                        stamp(
                            [0.026 * sin(t), 0.026 * cos(t), 0.0099],
                            str(3 - i // 10),
                            0.008,
                            "463D2A",
                            0.64,
                        )
        stamp([0, -0.02, 0.0103], "GPM", 0.0082, RED, 0.607)
        with tr(O, RZ(0.932)):
            poly(
                [(-0.0029, -0.014), (0.0029, -0.014), (0.00033, 0.036), (-0.00045, 0.036)],
                0.016,
                0.002,
                PORCELAIN,
                RED,
            )
            box([0, -0.01, 0.0163], [0.006, 0.008, 0.0013], BRASS, OLD)
        _fix([0, 0, 0.017], 0.004, BRONZED)
    stamp([0.145, 1.206, 0.2485], "FLOW", 0.016, DARK)
    stamp([0.145, 1.184, 0.2485], "INDICATOR", 0.0094, "524438")
    for x in (0.12, 0.17):
        rod([x, 1.19, 0.2482], [x, 1.196, 0.2482], 0.00062, BRASS, "876343", 4)


def _inspection(regular):
    # Two independent torn papers and a lap on the outside of the safety pane.
    with tr([-0.191, 1.019, 0.28264], RZ(0.072 if regular else -0.045)):
        with tr([0.004, -0.002, 0], RZ(-0.082)):
            poly(
                [
                    (-0.022, -0.021),
                    (-0.021, -0.035),
                    (-0.014, -0.031),
                    (-0.002, -0.034),
                    (0.003, -0.03),
                    (0.013, -0.034),
                    (0.021, -0.025),
                    (0.02, 0.031),
                    (-0.022, 0.028),
                ],
                0.00007,
                0.00011,
                CARDSTOCK,
                "B8975F",
            )
            for z in np.linspace(-0.015, 0.01, 8):
                box([z, -0.03, 0.00016], [0.001, 0.002, 0.00005], PHENOLIC, "83654B")
        box([0, 0, 0.00036], [0.048, 0.059, 0.00042], CARDSTOCK, "E5C790")
        seal = "1D695F" if regular else "954223"
        for k in (-1, 1):
            box([k * 0.0213, 0, 0.00063], [0.0013, 0.053, 0.00008], FELT, seal)
            box([0, k * 0.026, 0.00063], [0.043, 0.0012, 0.00008], FELT, seal)
        box([0, 0.017, 0.00067], [0.043, 0.015, 0.00012], FELT, seal)
        stamp([0, 0.017, 0.00081], "TESTED", 0.0085, FLEET, 0.677)
        stamp([0, -0.0005, 0.00081], "62", 0.021, seal, 0.758)
        stamp([0, -0.0168, 0.00081], "A-4713" if regular else "A-4712", 0.0076, DARK)
        for i in (-1, 1):
            with tr([i * 0.0168, -0.002, 0.00078]):
                drum(0.0015, 0, 0.00007, TINPLATE, seal, 8)
        fold = np.array(
            [
                [[0.016, 0.029, 0.00064], [0.024, 0.022, 0.00064]],
                [[0.019, 0.029, 0.002], [0.024, 0.023, 0.002]],
                [[0.022, 0.028, 0.004], [0.024, 0.025, 0.004]],
            ]
        )
        die.skin(fold, CARDSTOCK, "CFB37F")


def _meter(trim, grade):
    price, hundredths, sale = reading(grade)
    # Back of the dial and lips surrounding the stamped face. The display is
    # 34 mm behind the glazing so the deep gasket casts a real contact shadow.
    die.draw(
        [0, 1.176, 0.224],
        [0.521, 0.47],
        0.05,
        [
            (0.006, -0.028),
            (0.001, -0.017),
            (0.0, 0.012),
            (0.003, 0.019),
            (0.008, 0.02),
            (0.015, 0.016),
            (0.019, 0.01),
            (0.02, -0.018),
            (0.006, -0.028),
        ],
        PORCELAIN,
        trim,
        8,
    )
    die.punch(
        [0, 1.176, 0.244],
        [0.487, 0.447, 0.007],
        0.039,
        [(-0.042, 0.103, 0.201, 0.086, 0.009), (-0.042, -0.024, 0.201, 0.086, 0.009)],
        DIAL,
        "F1E7C8",
        0.0013,
        6,
    )
    die.draw(
        [0, 1.176, 0.245],
        [0.509, 0.461],
        0.046,
        [
            (0.0, -0.016),
            (0.0, 0.002),
            (0.004, 0.011),
            (0.013, 0.012),
            (0.025, 0.001),
            (0.028, -0.016),
            (0.0, -0.016),
        ],
        STEELWORK,
        "645547",
        7,
    )
    die.draw(
        [0, 1.176, 0.251],
        [0.524, 0.48],
        0.059,
        [
            (0.007, -0.021),
            (0.003, -0.018),
            (0.0, -0.009),
            (0.001, 0.006),
            (0.004, 0.018),
            (0.006, 0.026),
            (0.009, 0.031),
            (0.013, 0.034),
            (0.019, 0.034),
            (0.022, 0.032),
            (0.023, 0.026),
            (0.022, 0.022),
            (0.021, 0.017),
            (0.026, 0.013),
            (0.03, 0.006),
            (0.031, -0.003),
            (0.019, -0.017),
            (0.007, -0.021),
        ],
        BRIGHTWORK,
        "DADFD0",
        10,
        5,
    )
    die.draw(
        [0, 1.176, 0.251],
        [0.48, 0.436],
        0.04,
        [
            (0, 0.006),
            (0, 0.026),
            (0.003, 0.031),
            (0.011, 0.034),
            (0.015, 0.032),
            (0.016, 0.03),
            (0.016, 0.026),
            (0.014, 0.022),
            (0.01, 0.008),
            (0.008, -0.002),
            (0, 0.006),
        ],
        VULCANIZED,
        GASKET,
        8,
        2,
    )
    rimline([0, 1.176, 0.263], 0.453, 0.411, 0.036, 0.0031, BRASS, "BA9357", 9, 7)
    rimline([0, 1.176, 0.285], 0.501, 0.457, 0.049, 0.0017, BRIGHTWORK, BRIGHT, 10, 7)
    _counter(1.279, f"{sale:04d}", "THIS SALE", "$")
    _counter(1.152, str(hundredths), "GALLONS", "US")
    _watch()
    regular = grade == "REGULAR"
    stamp([0.145, 1.151, 0.2484], "NO. 2" if regular else "NO. 1", 0.017, RED)
    for y in (1.084, 1.081):
        box([0, y, 0.248], [0.417, 0.00117, 0.00048], TINPLATE, "403C34")
    for s in (-1, 1):
        for t in (-1, 1):
            _fix([s * 0.203, 1.176 + t * 0.173, 0.248], 0.00465, "A5926E")
    stamp([-0.108, 1.049, 0.2485], "PRICE PER", 0.019, DARK)
    stamp([-0.108, 1.02, 0.2485], "GALLON", 0.019, DARK)
    die.press([0.08, 1.035, 0.25], [0.18, 0.058, 0.014], 0.009, BRASS, "A18754", 0.0035, 6)
    die.press([0.08, 1.035, 0.258], [0.168, 0.045, 0.009], 0.006, PHENOLIC, DARK, 0.0025, 5)
    stamp([0.08, 1.035, 0.263], f"{price / 10:.1f}", 0.033, FLEET, 0.74)
    stamp([0.192, 1.035, 0.2485], "C", 0.028, RED)
    box([0.192, 1.035, 0.2486], [0.0014, 0.029, 0.0003], TINPLATE, RED)
    stamp([0.014, 0.99, 0.2484], "STATE INSPECTED  /  LARK BEND", 0.0117, "623E27", 0.64)
    _inspection(regular)


def _emblem(y, z, r, paint):
    """Raised bird on a double rolled porcelain disc."""
    with tr([0, y, z]):
        drum(r * 0.97, -0.008, 0.006, CAST, ASH, 53)
        die.spin(
            [
                (0.916 * r, 0.008),
                (0.983 * r, 0.003),
                (r, 0.005),
                (0.999 * r, 0.01),
                (0.982 * r, 0.014),
                (0.955 * r, 0.014),
                (0.943 * r, 0.013),
            ],
            BRIGHTWORK,
            RIM,
            68,
        )
        drum(0.95 * r, 0.005, 0.012, PORCELAIN, FLEET, 63)
        die.bead(r * 0.86, 0.0124, r * 0.018, PORCELAIN, paint, 62)
        die.bead(r * 0.878, 0.0123, r * 0.0055, BRASS, OLD, 62, 4)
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
        poly(np.array(bird) * r, 0.0148, 0.003, PORCELAIN, paint)
        stamp([0, -0.466 * r, 0.013], "LARK", 0.241 * r, TEAL, 0.787)
        for k in (-1, 1):
            with tr([k * 0.093, -0.061, 0.0128]):
                drum(0.005, 0, 0.001, TINPLATE, paint, 9)


def _badge(grade):
    with tr([0, 1.485, 0.229]):
        die.press(O, [0.516, 0.135, 0.037], 0.05, PRESSED, GASKET, 0.016)
        die.press([0, 0, 0.018], [0.493, 0.114, 0.039], 0.041, METER, "EEDABB", 0.01, 8)
        die.draw(
            [0, 0, 0.019],
            [0.527, 0.14],
            0.052,
            [
                (0, -0.021),
                (0.001, 0.002),
                (0.004, 0.012),
                (0.009, 0.017),
                (0.016, 0.019),
                (0.019, 0.017),
                (0.023, 0.011),
                (0.023, -0.01),
                (0, -0.021),
            ],
            BRIGHTWORK,
            RIM,
            9,
            3,
        )
        rimline([0, 0, 0.037], 0.485, 0.103, 0.034, 0.003, BRIGHTWORK, "DAD8CF", 8)
        rimline([0, 0, 0.038], 0.462, 0.09, 0.024, 0.00086, TINPLATE, "8C7450", 7)
        stamp([0, 0, 0.0387], grade, 0.07, "382618", 0.679)
        # Decorative side wings are flush with the grade glass.
        for s in (-1, 1):
            for i in (-1, 0, 1):
                w = (0.028 if grade == "REGULAR" else 0.067) - abs(i) * 0.005
                die.press(
                    [s * (0.214 - w / 2), i * 0.011, 0.0384],
                    [w, 0.0029, 0.00058],
                    0.0013,
                    TINPLATE,
                    "A37B45",
                    0.00022,
                    3,
                )
            _fix([s * 0.253, 0, 0.0363], 0.0042)


def _service_door(paint):
    shade = tint(paint, 0.46)
    die.press([0, 0.487, 0.231], [0.495, 0.642, 0.013], 0.041, VULCANIZED, GASKET, 0.005)
    die.draw(
        [0, 0.487, 0.235],
        [0.487, 0.636],
        0.042,
        [
            (0.004, -0.009),
            (0.0, -0.004),
            (0.002, 0.005),
            (0.006, 0.01),
            (0.013, 0.012),
            (0.021, 0.012),
            (0.026, 0.01),
            (0.031, 0.01),
        ],
        PORCELAIN,
        paint,
        8,
        2,
    )
    rimline([0, 0.487, 0.247], 0.458, 0.604, 0.028, 0.0019, PRESSED, shade, 7)
    _emblem(0.543, 0.247, 0.155, paint)
    with tr([0, 0.251, 0.245]):
        die.press(O, [0.213, 0.057, 0.009], 0.008, BRASS, "A68452", 0.0028, 4)
        rimline([0, 0, 0.0048], 0.204, 0.05, 0.005, 0.00089, BRASS, BRONZED, 4, 5)
        stamp([0, 0.007, 0.0051], "LB 385  /  59", 0.016, "29251F", 0.692)
        stamp([0, -0.011, 0.0051], "LARK BEND MFG", 0.0097, "423327", 0.72)
        for x in (-0.093, 0.093):
            _fix([x, 0, 0.0045], 0.0032, IRON)
    for x in (-0.207, 0.207):
        for y in (0.22, 0.754):
            _fix([x, y, 0.2462], 0.0066, STEELY)
    with tr([0, 0.756, 0.246]):
        drum(0.025, -0.002, 0.003, VULCANIZED, GASKET, 21)
        die.spin(
            [(0.023, 0), (0.022, 0.007), (0.018, 0.012), (0.013, 0.013), (0.01, 0.004)], BRIGHTWORK, RIM, 29
        )
        drum(0.012, 0.002, 0.011, BRASS, OLD, 19)
        die.press([0, -0.002, 0.011], [0.0036, 0.0139, 0.001], 0.0013, PHENOLIC, BLACK, 0.0004, 3)


def _case(paint):
    with tr(O, RX(-pi / 2)):
        # Cast plinth and stepped screwed-down flange.
        die.press([0, 0, 0.033], [0.754, 0.574, 0.066], 0.091, CAST, "47463E", 0.017, 7, 3)
        die.loft(
            [
                (0.056, 0.728, 0.55, 0.09, 0, 0),
                (0.072, 0.727, 0.546, 0.091, 0, 0),
                (0.081, 0.716, 0.541, 0.091, 0, 0),
                (0.097, 0.681, 0.497, 0.085, 0, 0),
                (0.109, 0.664, 0.489, 0.086, 0, 0),
            ],
            PRESSED,
            "615D50",
            segments=7,
            flats=3,
            steps_per_span=2,
        )
        die.press([0, 0, 0.107], [0.667, 0.489, 0.027], 0.09, BRIGHTWORK, STEELY, 0.009, 7)
        for x in (-0.321, 0.321):
            for y in (-0.21, 0.21):
                _fix([x, y, 0.088], 0.012, IRON)
        die.loft(
            [
                (0.111, 0.607, 0.453, 0.076, 0, 0),
                (0.119, 0.632, 0.462, 0.082, 0, 0),
                (0.132, 0.637, 0.464, 0.084, 0, 0),
                (0.137, 0.637, 0.465, 0.083, 0, 0),
                (0.143, 0.633, 0.462, 0.081, 0, 0),
                (0.149, 0.633, 0.462, 0.081, 0, 0),
                (0.154, 0.635, 0.467, 0.083, 0, 0),
                (0.244, 0.634, 0.466, 0.083, 0, 0),
                (0.673, 0.633, 0.465, 0.082, 0, 0),
                (0.813, 0.633, 0.466, 0.082, 0, 0),
                (0.854, 0.64, 0.47, 0.085, 0, 0),
                (0.871, 0.638, 0.468, 0.084, 0, 0),
            ],
            PORCELAIN,
            paint,
            segments=8,
            flats=4,
            steps_per_span=2,
        )
        die.press([0, 0, 0.895], [0.644, 0.475, 0.085], 0.087, PHENOLIC, GASKET, 0.012)
        for y in (0.862, 0.887, 0.912):
            die.draw(
                [0, 0, y],
                [0.657, 0.487],
                0.092,
                [
                    (0.013, -0.009),
                    (0.009, -0.008),
                    (0.002, -0.006),
                    (0.0, -0.003),
                    (0.0, 0.003),
                    (0.002, 0.006),
                    (0.008, 0.009),
                    (0.014, 0.009),
                    (0.013, -0.009),
                ],
                BRIGHTWORK,
                NICKEL,
                9,
                3,
            )
        # Narrow recess and crown. The top has a gentle double curvature.
        die.press([0, 0, 1.51], [0.513, 0.472, 0.2], 0.067, PORCELAIN, paint, 0.011, 7, 5)
        die.press([0, 0, 1.575], [0.652, 0.48, 0.015], 0.089, VULCANIZED, GASKET, 0.006)
        die.press([0, 0, 1.564], [0.655, 0.48, 0.007], 0.091, BRIGHTWORK, RIM, 0.003)
        die.loft(
            [
                (1.578, 0.645, 0.471, 0.086, 0, 0),
                (1.581, 0.653, 0.484, 0.086, 0, 0),
                (1.59, 0.66, 0.491, 0.089, 0, 0),
                (1.619, 0.661, 0.492, 0.093, 0, 0),
                (1.646, 0.657, 0.49, 0.098, 0, 0),
                (1.672, 0.641, 0.479, 0.106, 0, 0),
                (1.697, 0.608, 0.455, 0.12, 0, 0),
                (1.716, 0.536, 0.409, 0.14, 0, 0),
                (1.727, 0.415, 0.32, 0.124, 0, 0),
                (1.732, 0.234, 0.195, 0.073, 0, 0),
                (1.734, 0.118, 0.089, 0.036, 0, 0),
            ],
            PORCELAIN,
            paint,
            segments=10,
            flats=6,
            steps_per_span=2,
        )
    # The upper sheet is open on both sides. Partial rolled doors bridge
    # the cheeks. Nothing crosses the working volume behind the registers.
    q = np.linspace(0, pi / 2, 15)
    x = 0.236 + 0.087 * np.sin(q)
    z = 0.15 + 0.087 * np.cos(q)
    xx = np.r_[0.222, x, x[::-1], 0.222]
    zz = np.r_[0.237, z, -z[::-1], -0.237]
    for s in (-1, 1):
        wrap = []
        for y, d in [
            (0.918, -0.003),
            (0.926, 0),
            (0.978, 0.0007),
            (1.12, -0.0001),
            (1.319, 0.00076),
            (1.433, 0.00049),
            (1.498, 0.0004),
            (1.582, 0.0004),
        ]:
            wrap.append(coord(s * xx * (1 + d * 3), y, zz * (1 + d * 3.9)))
        die.skin(wrap, PORCELAIN, paint, flip=s < 0)
        with tr([s * 0.3166, 0.57, 0], RY(s * pi / 2)):
            for j in range(6):
                with tr([0, 0.029 * j, 0]):
                    die.press(O, [0.192, 0.016, 0.006], 0.0078, CAST, BLACK, 0.002, 4)
                    with tr([0, 0.004, 0.006], RX(-0.43)):
                        die.press(O, [0.198, 0.011, 0.021], 0.005, PORCELAIN, paint, 0.004, 3)
            die.press([0, 0.581, 0.005], [0.259, 0.401, 0.007], 0.028, PRESSED, tint(paint, 0.55), 0.002, 6)
            die.press([0, 0.581, 0.0085], [0.252, 0.394, 0.007], 0.025, PORCELAIN, paint, 0.002, 6)
            bolt4([0, 0.581, 0.012], 0.215, 0.338, 0.0048)


def _cradle(paint):
    """Split mounting, safety fork, pivot and actual return spring."""
    with tr([0.321, 1.187, 0.027], RY(pi / 2)):
        die.press(O, [0.163, 0.321, 0.036], 0.037, PRESSED, tint(paint, 0.66), 0.012, 7)
        die.press([0, 0, 0.026], [0.146, 0.297, 0.035], 0.033, STEELWORK, "675E4B", 0.013, 7)
        for x in (-0.056, 0.056):
            for y in (-0.124, 0.124):
                _fix([x, y, 0.041], 0.007)
        with tr([0.002, 0.092, 0.044], RX(-0.226)):
            drum(0.043, -0.021, 0.02, CAST, "473B32", 21)
            die.spin(
                [
                    (0.045, 0.003),
                    (0.043, 0.024),
                    (0.038, 0.03),
                    (0.029, 0.032),
                    (0.024, 0.031),
                    (0.021, 0.017),
                ],
                BRIGHTWORK,
                STEELY,
                28,
            )
            drum(0.023, 0.016, 0.018, PHENOLIC, BLACK, 22)
        for s in (-1, 1):
            with tr([s * 0.047 - 0.036, -0.104, 0.057], RX(-0.287)):
                die.press([0, 0, 0.045], [0.017, 0.032, 0.144], 0.008, STEELWORK, "A98E60", 0.007, 5)
                die.press([0, 0.021, 0.111], [0.019, 0.046, 0.026], 0.009, BRASS, OLD, 0.008, 5)
                die.press([0, 0.018, 0.063], [0.021, 0.011, 0.078], 0.005, VULCANIZED, GASKET, 0.003, 4)
        with tr([0, -0.076, 0.046]):
            rod([-0.123, 0, 0], [0.052, 0, 0], 0.0116, BRIGHTWORK, RIM, 12, caps=True)
            t = np.linspace(0, 14 * pi, 83)
            tube(
                coord(-0.052 + t * 0.0009, 0.0152 * np.cos(t), 0.0152 * np.sin(t)),
                0.0025,
                STEELWORK,
                IRON,
                5,
                up=X,
            )


def _handpiece():
    """Split zinc casting, lever, swage, cams and injection moulded grip."""
    with tr([0.497, 1.201, 0.074], RZ(0.26)):
        with tr(O, RX(-pi / 2)):
            die.loft(
                [
                    (-0.065, 0.078, 0.073, 0.028, 0.012, 0),
                    (-0.052, 0.101, 0.084, 0.032, 0.004, 0),
                    (-0.035, 0.112, 0.09, 0.037, -0.004, 0),
                    (-0.007, 0.106, 0.091, 0.04, -0.003, 0),
                    (0.011, 0.094, 0.084, 0.037, -0.003, 0),
                    (0.021, 0.073, 0.071, 0.032, 0, 0),
                    (0.036, 0.066, 0.063, 0.029, 0, 0),
                    (0.052, 0.053, 0.051, 0.023, 0, 0),
                    (0.066, 0.041, 0.039, 0.018, 0, 0),
                ],
                ZINC,
                "B3AE99",
                segments=7,
                flats=2,
                steps_per_span=2,
            )
            die.spin(
                [
                    (0.027, 0.024),
                    (0.034, 0.026),
                    (0.034, 0.031),
                    (0.03, 0.033),
                    (0.029, 0.041),
                    (0.03, 0.042),
                    (0.03, 0.047),
                    (0.026, 0.05),
                    (0.022, 0.058),
                ],
                BRASS,
                "C0A46E",
                29,
            )
            for y in (0.037, 0.054):
                die.bead(0.0289 if y < 0.05 else 0.023, y, 0.00165, BRIGHTWORK, RIM, 25, 5)
            die.bead(0.046, -0.024, 0.00145, STEELWORK, IRON, 38, 5)
        for face in (0, pi):
            with tr(O, RY(face)):
                with tr([0, -0.02, 0.044]):
                    drum(0.025, -0.009, 0.0054, STEELWORK, "797461", 26)
                    die.bead(0.022, 0.005, 0.00247, BRASS, "AB8F5A", 26)
                    drum(0.017, 0.004, 0.012, BRASS, "D2B675", 6)
                    _fix([0, 0, 0.012], 0.0117, OLD)
                die.press([0, 0.009, 0.042], [0.045, 0.012, 0.004], 0.004, PRESSED, "7E775E", 0.0013, 3)
                stamp([0, 0.009, 0.0443], "15", 0.0098, "E2D6AF")
        with tr([0.015, -0.053, 0], RZ(0.13)):
            with tr(O, RX(-pi / 2)):
                die.loft(
                    [
                        (-0.189, 0.048, 0.053, 0.019, 0, 0),
                        (-0.168, 0.064, 0.064, 0.026, 0, 0),
                        (-0.148, 0.06, 0.062, 0.024, 0, 0),
                        (-0.084, 0.055, 0.057, 0.024, 0.002, 0),
                        (-0.041, 0.056, 0.058, 0.022, 0.001, 0),
                        (-0.025, 0.064, 0.061, 0.024, -0.002, 0),
                        (-0.009, 0.068, 0.064, 0.025, -0.003, 0),
                        (0.002, 0.063, 0.055, 0.022, 0, 0),
                    ],
                    VULCANIZED,
                    "2E302A",
                    segments=5,
                    flats=2,
                    steps_per_span=2,
                )
                for i in range(13):
                    y = -0.034 - i * 0.0093
                    w = 0.0595 + 0.0045 * abs(i - 5) / 7
                    die.draw(
                        [0.001, y * 0.012, y],
                        (w, w + 0.002),
                        0.023,
                        [(0.004, -0.003), (0.001, -0.002), (0.0, 0), (0.001, 0.002), (0.004, 0.003)],
                        VULCANIZED,
                        "42443B",
                        5,
                        cap=False,
                    )
                # The swivel collar is long enough to envelop the first hose ring.
                drum(0.026, -0.267, -0.143, STEELWORK, "90846A", 16)
                drum(0.033, -0.202, -0.174, BRASS, BRONZED, 8, caps=True)
                die.spin(
                    [
                        (0.022, -0.249),
                        (0.025, -0.246),
                        (0.028, -0.229),
                        (0.029, -0.218),
                        (0.029, -0.207),
                        (0.03, -0.205),
                        (0.032, -0.203),
                        (0.033, -0.196),
                    ],
                    BRIGHTWORK,
                    "968976",
                    22,
                )
                for k in range(9):
                    die.bead(0.0256, -0.222 - 0.0065 * k, 0.0024, BRASS, OLD if k % 4 else STEELY, 20, 5)
                die.bead(0.031, -0.171, 0.0032, BRIGHTWORK, NICKEL, 24)
            # Polished trigger bail is an open, round-edged channel. The
            # trigger, retaining tooth and the latch have separate pivots.
            path = die.rail(
                [
                    [0, -0.169],
                    [-0.038, -0.172],
                    [-0.086, -0.158],
                    [-0.102, -0.143],
                    [-0.105, -0.099],
                    [-0.101, -0.066],
                    [-0.094, -0.047],
                    [-0.067, -0.02],
                    [-0.025, 0.018],
                ],
                5,
            )
            side = unit(np.gradient(path, axis=0))
            normal = side[:, ::-1] * [1, -1]
            prof, _ = die.perimeter(0.015, 0.028, 0.005, 4)
            skin = np.array([coord(*(path + normal * r).T, z) for r, z in prof])
            die.skin(skin, BRIGHTWORK, "B9B398", wrap=True, flip=True)
            lever = die.rail(
                [
                    [-0.032, 0.012, 0],
                    [-0.037, -0.008, 0],
                    [-0.047, -0.034, 0],
                    [-0.057, -0.096, 0],
                    [-0.065, -0.115, 0],
                    [-0.08, -0.119, 0],
                ],
                5,
            )
            tube(lever, 0.0059, BRIGHTWORK, "DAD6C2", 9, up=Z, stretched=1.6, caps=True)
            with tr([-0.037, -0.011, 0]):
                drum(0.01, -0.018, 0.018, BRASS, OLD, 12)
                _fix([0, 0, 0.018], 0.008, IRON)
            for k in range(3):
                with tr([-0.095 + k * 0.006, -0.145 + k * 0.008, 0], RZ(0.37)):
                    die.press(O, [0.019, 0.006, 0.02], 0.0025, STEELWORK, STEELY, 0.002, 3)
            _fix([-0.097, -0.141, 0.017], 0.006, OLD)


def _line():
    # The fuel line endpoints share the grip pose and case fitting.
    start = V(0.497, 1.201, 0.074) + RZ(0.26) @ V(0.015, -0.053, 0) + RZ(0.39) @ V(0, -0.254, 0)
    hose = die.rail(
        [
            start,
            start + RZ(0.39) @ V(0, -0.036, 0),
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
        ],
        10,
    )
    path = die.equal_steps(hose, 0.023)
    tube(path, 0.0227, VULCANIZED, "292B28", 18, up=Z, caps=True)
    # The narrow coextruded stripe follows the hose around the bend.
    tangent = unit(np.gradient(path, axis=0))
    norm = unit(np.cross(tangent, Z))
    facing = unit(np.cross(norm, tangent))
    stripe = path + facing * 0.0219 - norm * 0.0056
    tube(stripe, 0.00077, VULCANIZED, "7B7058", 5, up=Z)
    with tr([0.318, 1.498, -0.006], RZ(0.422) @ RY(pi / 2)):
        drum(0.041, -0.027, 0.023, STEELWORK, "615B4E", 20)
        drum(0.038, 0.016, 0.042, BRASS, OLD, 6)
        drum(0.029, 0.029, 0.087, STEELWORK, STEELY, 20)
        for i in range(7):
            die.bead(0.0285, 0.044 + 0.0064 * i, 0.0026, BRASS, OLD, 21, 5)
    neck = die.rail(
        [
            [0.37, 1.282, 0.028],
            [0.407, 1.312, 0.041],
            [0.438, 1.33, 0.06],
            [0.469, 1.31, 0.074],
            [0.487, 1.237, 0.074],
        ],
        6,
    )
    tube(neck, 0.0175, BRIGHTWORK, "D1D1C9", 17, up=Z)
    for i in (0, 5, 14, 19):
        with tr(neck[i], basis(neck[i + 1] - neck[i], Z) @ RY(pi / 2)):
            die.bead(0.0174, 0, 0.00134, BRIGHTWORK, NICKEL, 20, 5)


def _crank():
    with tr([-0.32, 1.221, 0.023], RY(-pi / 2)):
        drum(0.065, -0.018, 0.013, VULCANIZED, GASKET, 36)
        die.spin(
            [
                (0.062, 0.0),
                (0.064, 0.012),
                (0.06, 0.018),
                (0.049, 0.021),
                (0.046, 0.025),
                (0.041, 0.032),
                (0.034, 0.036),
                (0.026, 0.037),
                (0.024, 0.041),
            ],
            ZINC,
            STEELY,
            41,
        )
        for rot in radial(4, 0.3):
            with tr(O, rot):
                _fix([0, 0.052, 0.022], 0.0053, BRONZED)
        drum(0.026, 0.01, 0.063, BRIGHTWORK, NICKEL, 22)
        die.press([0, -0.074, 0.054], [0.023, 0.166, 0.019], 0.01, ZINC, RIM, 0.005, 5)
        _fix([0, 0, 0.063], 0.012, STEELY)
        with tr([0, -0.161, 0]):
            drum(0.013, 0.041, 0.143, BRASS, "875E3A", 15)
            die.spin(
                [
                    (0.016, 0.06),
                    (0.02, 0.07),
                    (0.018, 0.087),
                    (0.018, 0.114),
                    (0.022, 0.134),
                    (0.019, 0.143),
                    (0.011, 0.147),
                ],
                PHENOLIC,
                "4D2B1D",
                21,
            )
            _fix([0, 0, 0.145], 0.011, BRONZED)


def pump(paint, trim, grade):
    _case(paint)
    with tr(O, RX(-pi / 2)):
        die.press([0, 0, 0.931], [0.627, 0.458, 0.046], 0.086, PORCELAIN, paint, 0.009, 7)
    for theta in (0, pi):
        with tr(O, RY(theta)):
            _service_door(paint)
            _badge(grade)
            _meter(trim, grade)
    _cradle(paint)
    _handpiece()
    _line()
    _crank()
