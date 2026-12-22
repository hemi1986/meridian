"""Retail stock in metres. Die-cut cartons, drawn tins and moulded bottles.

Choose the blank size before drawing any graphic details. A change to a
label, a crimp or the number of folds must not resize the other articles.
The two faces of a package advertise the same product.
"""

from . import forming as die
from .finishes import (
    BRASS,
    BRIGHTWORK,
    CARDSTOCK,
    PRESSED,
    STEELWORK,
    TINPLATE,
    ZINC,
)
from .hardware import *
from .layby import DARK, IRON, REAM, RED, RIM, STEELY

WHEAT = "F4D691"
PAPER = "F7EDCF"
PRINT = "382D20"
CLARET = "902B22"
OCHRE = "B09053"
CAP = "A59B82"
SOOT = "26221F"

# A design is keyed to the product. Manufacturing variation (and the lot
# stamp) is keyed to the seed, never to the current camera or frame.
VARIANTS = {
    "WAX": ("POLISH", "8 OZ", "PASTE WAX", "RUB TO A SHINE"),
    "GREASE": ("CHASSIS", "12 OZ", "HEAVY DUTY", "FOR BEARINGS"),
    "BRAKE": ("HYDRAULIC", "1 QT", "BRAKE FLUID", "KEEP SEALED"),
    "OIL": ("MOTOR", "1 QT", "SAE 30", "ALL SEASON"),
    "NORTH": ("TOURING", "1 QT", "COLD START", "WINTER BLEND"),
    "PLUGS": ("IGNITION", "6 PCS", "SPARK PLUGS", "COPPER CORE"),
    "BELTS": ("FAN", "1 PC", "V BELT", "REINFORCED"),
    "FILTER": ("OIL", "1 PC", "CARTRIDGE", "CHANGE OFTEN"),
}


def _copy(label):
    return VARIANTS.get(label, ("LARK BEND", "1 PC", "HEAVY DUTY", "TRADE MARK"))


def _line(text, y, r, height, c, aspect=0.677, at=0):
    """Orient every glyph to the local tangent across the full paper band."""
    for k, g in enumerate(text):
        u = (k - 0.5 * (len(text) - 1)) * height * aspect
        with tr([0, y, 0], RY(at + u / r)):
            stamp([0, 0, r], g, height, c, aspect)


def _wrap(r, a, b, m, c, n=29, angle=(-pi, pi), curl=0.0):
    # Phase and wrinkle are tied to the bottle. A lapped side seam is
    # separate from the printed field. End stations may stand proud.
    t = np.linspace(*angle, n + 1)
    x, z = np.sin(t), np.cos(t)
    dr = curl * np.linspace(0, 1, len(t)) ** 18
    g = np.array([coord(x * (r + dr), y, z * (r + dr)) for y in [a, b]])
    die.skin(g, m, c, normal=np.broadcast_to(coord(x, 0, z), g.shape))


def _paper(r, a, b, paint, label, paper, variant):
    height = b - a
    title, amount, line1, line2 = _copy(label)
    front = paint if variant != 2 else DARK
    gold = OCHRE if variant != 1 else CLARET
    # Ivory glue stock, an overlapping paper edge and narrow register rules.
    _wrap(r, a, b, CARDSTOCK, paper, 57, (-1.58, 4.745), 0.00032)
    _wrap(r + 0.0002, a + height * 0.759, b, CARDSTOCK, front, 49)
    _wrap(r + 0.0002, a, a + height * 0.106, CARDSTOCK, front, 49)
    for k in (0.147, 0.715):
        _wrap(r + 0.00022, a + height * k, a + height * k + 0.0011, CARDSTOCK, gold, 49)
    _wrap(r + 0.00028, a + height * 0.018, a + height * 0.086, CARDSTOCK, paper, 8, (-0.53, 0.53))
    # Header, main wordmark and weight. Preflight shrinks long names to the arc.
    size = min(height * 0.306, r * 2.365 / (len(label) * 0.74))
    _line(title, a + height * 0.878, r + 0.00058, min(0.0115, height * 0.134), PAPER, 0.67)
    _line(label, a + height * 0.514, r + 0.00064, size, front, 0.73)
    _line(amount, a + height * 0.265, r + 0.00063, height * 0.105, PRINT, 0.735)
    for s in (-1, 1):
        for i in range(-1, 2):
            angle = 0.69 + 0.033 * abs(i)
            y = a + height * (0.278 + i * 0.046)
            _wrap(
                r + 0.00041,
                y - 0.00073,
                y + 0.00073,
                CARDSTOCK,
                gold,
                5,
                (s * angle - 0.15 + 0.031 * abs(i), s * angle + 0.15 - 0.031 * abs(i)),
            )
    # Reverse side, deliberately readable in the through-the-shelf shot.
    with tr(O, RY(pi)):
        _line(label, a + height * 0.868, r + 0.00065, min(0.0144, height * 0.161), PAPER, 0.716)
        _line(line1, a + height * 0.613, r + 0.00061, min(0.0103, height * 0.128), DARK, 0.648)
        if variant == 0:
            with tr([0, a + height * 0.425, r + 0.00029]):
                drum(height * 0.095, -0.002, 0.00029, TINPLATE, paint, 17)
                stamp([0, 0, 0.00048], "L", height * 0.133, PAPER, 0.674)
            for s in (-1, 1):
                for i in (-1, 0, 1):
                    end = 1.006 - 0.124 * abs(i)
                    y = a + height * (0.43 + 0.041 * i)
                    _wrap(
                        r + 0.00039,
                        y - 0.00065,
                        y + 0.00065,
                        CARDSTOCK,
                        paint,
                        6,
                        (0.211, end) if s == 1 else (-end, -0.211),
                    )
        else:
            for j in range(3):
                y = a + height * (0.47 - 0.052 * j)
                _wrap(r + 0.00038, y, y + 0.00108, CARDSTOCK, PRINT, 13, (-0.809, rr(0.45, 0.816)))
        _line(line2, a + height * 0.247, r + 0.00061, min(0.008, height * 0.091), PRINT, 0.647)
        _line("LARK BEND", a + height * 0.056, r + 0.00061, height * 0.078, REAM, 0.735)
    # Lot number running vertically at the side of the wrap.
    with tr([0, a + height * 0.454, 0], RY(1.37)):
        stamp([0, 0, r + 0.0006], f"LB {int(rr(104, 883))}", 0.0067, PRINT, 0.645, pi / 2)


def _jar(r, h, paint, label, paper):
    variant = int(rr(0, 2.999))
    # Leave space for the seam inside the nominal envelope of the older cans.
    r -= 0.0021
    cap = tint(paint, 0.62) if variant != 1 else CAP
    with tr(O, RX(-pi / 2)):
        die.spin(
            [
                (r * 0.76, 0.0028),
                (r - 0.004, 0.0015),
                (r - 0.0016, 0.0001),
                (r, 0.0013),
                (r + 0.00043, 0.004),
                (r, 0.0072),
                (r - 0.0013, 0.01),
                (r - 0.0012, 0.013),
                (r, 0.018),
                (r, h * 0.758),
                (r - 0.0013, h - 0.028),
                (r - 0.0013, h - 0.021),
                (r, h - 0.019),
                (r - 0.0005, h - 0.014),
                (r - 0.0027, h - 0.008),
            ],
            TINPLATE,
            paint,
            27,
        )
        drum(r - 0.0036, 0.003, 0.006, ZINC, "756956", 25)
        die.bead(r - 0.00034, 0.0023, 0.0023, BRIGHTWORK, STEELY, 29, 8)
        for y in (0.013, h - 0.023):
            die.bead(r - 0.00077, y, 0.00145, TINPLATE, tint(paint, 0.86), 26, 5)
        # Separate friction lid with two rolled beads. Slightly recessed centre.
        die.spin(
            [
                (r - 0.0024, h - 0.016),
                (r + 0.0008, h - 0.015),
                (r + 0.0017, h - 0.0115),
                (r + 0.0017, h - 0.0036),
                (r + 0.0012, h - 0.0011),
                (r - 0.001, h + 0.001),
                (r - 0.004, h + 0.001),
                (r - 0.006, h - 0.002),
                (r - 0.009, h - 0.003),
            ],
            TINPLATE,
            cap,
            31,
        )
        drum(r - 0.008, h - 0.007, h - 0.003, TINPLATE, cap, 31)
        die.bead(r - 0.0011, h - 0.013, 0.0016, BRIGHTWORK, STEELY, 28, 5)
        die.bead(r - 0.0063, h - 0.0023, 0.0009, TINPLATE, IRON, 27, 4)
        stamp([0, 0, h - 0.0027], label, 0.0128, PAPER, 0.714)
        _wrap_lid(r, h, variant, paint)
    _paper(r + 0.00048, h * 0.194, h * 0.74, paint, label, paper, variant)


def _wrap_lid(r, h, variant, paint):
    if variant == 0:
        die.bead(r * 0.544, h - 0.0029, 0.00072, TINPLATE, tint(paint, 0.86), 21, 5)
    elif variant == 1:
        stamp([0, -0.015, h - 0.0023], "TRADE MARK", 0.0059, DARK)
    else:
        die.press([0.0, -0.013, h - 0.0029], [0.051, 0.004, 0.00093], 0.0017, TINPLATE, REAM, 0.00036, 3)


def _bottle(r, h, paint, label, paper):
    r -= 0.00172
    # Coloured pressed glass with a thick foot, rounded shoulder, neck bead
    # and a scored metal cap. Shoulder height and taper vary by mould.
    glass = pick(["875323", "684121", "584024", "713C20"])
    variant = int(rr(0, 2.999))
    neck = (0.0183, 0.0168, 0.0152)[variant]
    y = h * (0.661, 0.693, 0.654)[variant]
    with tr(O, RX(-pi / 2)):
        outline = [
            (r * 0.57, 0.004),
            (r * 0.754, 0.0017),
            (r * 0.86, 0.0),
            (r * 0.93, 0.00077),
            (r - 0.0012, 0.004),
            (r, 0.008),
            (r, 0.012),
            (r - 0.0008, 0.0156),
            (r, 0.024),
            (r, y),
        ]
        if variant == 0:
            outline += [(r - 0.0037, y + 0.008), (r * 0.674, h * 0.793), (neck, h * 0.842)]
        elif variant == 1:
            outline += [
                (r - 0.0022, y + 0.0062),
                (r - 0.0076, y + 0.0091),
                (r * 0.62, h * 0.777),
                (neck, h * 0.79),
            ]
        else:
            outline += [
                (r - 0.0008, h * 0.722),
                (r * 0.906, h * 0.762),
                (r * 0.73, h * 0.804),
                (r * 0.49, h * 0.824),
                (neck, h * 0.847),
            ]
        outline += [
            (neck - 0.0013, h * 0.866),
            (neck - 0.0012, h * 0.893),
            (neck + 0.0004, h * 0.902),
            (neck - 0.0004, h * 0.915),
            (neck - 0.001, h - 0.009),
        ]
        die.spin(outline, GLASS, glass, 32)
        drum(r * 0.673, 0.003, 0.006, GLASS, glass, 25)
        for level, w in [(0.092, 0.00113), (0.126, 0.00105), (0.637, 0.0008)]:
            die.bead(r - 0.00039, h * level, w, GLASS, "A47A48", 28, 5)
        die.bead(neck - 0.00043, h * 0.89, 0.0013, GLASS, "977346", 23, 5)
        # A pressed knurl, with a different sheen on each crest.
        theta = np.linspace(0, tau, 49)
        bump = (np.cos(theta * 24) + 1) * 0.00043
        rad = neck + 0.0026
        cap = (paint, "CAA360", "75604A")[variant]
        shell = []
        for z, outer, ridge in [
            (-0.013, -0.0012, 0),
            (-0.012, 0.0, 0),
            (-0.009, 0.0, 0.9),
            (0.0, 0.0, 1),
            (0.0019, 0.0, 0.0),
            (0.003, -0.0025, 0),
        ]:
            radius = rad + outer + ridge * bump
            shell.append(coord(radius * np.cos(theta), radius * np.sin(theta), h + z))
        die.skin(shell, TINPLATE, cap, loop=True)
        drum(rad - 0.0022, h - 0.002, h + 0.00298, TINPLATE, cap, 26)
        die.bead(rad - 0.0006, h - 0.0127, 0.0011, BRIGHTWORK, STEELY, 24, 4)
        stamp([0, 0, h + 0.0033], "LB", 0.0121, REAM, 0.612)
    _paper(r + 0.00045, h * 0.17, h * 0.625, paint, label, paper, variant)


def _package(w, d, h, paint, label, paper):
    title, amount, line1, line2 = _copy(label)
    # Die-cut carton with a real folded top, seam and raw paper edges.
    with tr(O, RX(-pi / 2)):
        die.press([0, 0, h * 0.5], [w, d, h], 0.00294, CARDSTOCK, paint, 0.00118, 4, returns=2)
        die.press(
            [0, 0, h + 0.001],
            [w + 0.0008, d + 0.00065, 0.002],
            0.0023,
            CARDSTOCK,
            paper,
            0.0007,
            4,
            returns=2,
        )
        die.press(
            [0, -d * 0.144, h + 0.00201],
            [w - 0.002, d * 0.659, 0.0004],
            0.0014,
            CARDSTOCK,
            paint,
            0.00015,
            3,
            returns=2,
        )
        stamp([0, -d * 0.145, h + 0.00234], label, 0.015, PAPER)
        stamp([0, d * 0.336, h + 0.00209], f"LOT {int(rr(104, 782))}", 0.0063, PRINT)
        for t in (0.16, 0.858):
            die.press(
                [0, 0, h * t],
                [w + 0.00043, d + 0.00039, 0.0047],
                0.0027,
                CARDSTOCK,
                paper,
                0.0003,
                3,
                returns=1,
            )
    for s in (-1, 1):
        with tr([0, 0, s * d / 2], RY((1 - s) * pi / 2)):
            die.press(
                [0, h * 0.509, 0.00015],
                [w - 0.004, h * 0.453, 0.00051],
                0.0042,
                CARDSTOCK,
                paper,
                0.00018,
                3,
                returns=1,
            )
            for k in (-1, 1):
                y = h * (0.51 + 0.193 * k)
                sheet([0, y, 0.0005], w * 0.91, 0.00147, TINPLATE, paint)
            if s == 1:
                stamp([0, h * 0.792, 0.00046], title, 0.0122, PAPER)
                stamp([0, h * 0.547, 0.00062], label, min(0.026, w * 0.196), DARK, 0.65)
                stamp([0, h * 0.411, 0.00067], line1, 0.0097, CLARET, 0.685)
                stamp([0, h * 0.229, 0.00051], amount, 0.012, REAM)
            else:
                stamp([0, h * 0.773, 0.00042], label, 0.0115, REAM)
                stamp([0, h * 0.618, 0.00061], line1, 0.0103, paint)
                stamp([0, h * 0.537, 0.00062], line2, 0.0078, PRINT)
                for k in range(3):
                    box(
                        [0, h * (0.464 - 0.042 * k), 0.00059],
                        [w * rr(0.55, 0.806), 0.00127, 0.00025],
                        FELT,
                        "715746",
                    )
                stamp([0, h * 0.214, 0.00041], "LARK BEND", 0.0094, PAPER)
            for i in range(-1, 2):
                sheet([0, h * (0.084 + i * 0.019), 0.00026], w * (0.51 - 0.113 * i), 0.0012, FELT, paper)
            die.press(
                [0, h * 0.943, 0.00012],
                [w * 0.881, h * 0.106, 0.0004],
                0.002,
                CARDSTOCK,
                paint,
                0.00017,
                3,
                returns=1,
            )
        with tr([s * w * 0.5, 0, 0], RY(s * pi / 2)):
            sheet([0, h * 0.493, 0.00016], d * 0.91, h * 0.438, CARDSTOCK, paper)
            stamp([0, h * 0.49, 0.00028], label, 0.0111, paint, 0.704, pi / 2)
            stamp([0, h * 0.744, 0.00031], "LB", 0.0124, REAM)
            if s == 1:
                box(
                    [d * 0.411, h * 0.531, 0.00022],
                    [0.008, h * 0.928, 0.00031],
                    CARDSTOCK,
                    tint(paint, 0.789),
                )


def stock(kind, paint, label):
    paper = pick(["D8C89F", "DFCEAF", "E5D8B1", "EBD6A3"])
    if kind == "box":
        _package(rr(0.104, 0.145), rr(0.071, 0.098), rr(0.117, 0.209), paint, label, paper)
    elif kind == "jar":
        _jar(rr(0.048, 0.067), rr(0.11, 0.164), paint, label, paper)
    else:
        _bottle(rr(0.038, 0.051), rr(0.168, 0.229), paint, label, paper)


def oilcan(height=0.215, c=RED, label="30"):
    """Lapped lithographed cylinder with a seamed lid and a crimped filler."""
    h = height
    # Keep the contact height of the rolled five-sided wire on older stock.
    foot = 0.006 - 0.0035 * sin(tau * 0.2)
    r = 0.0658
    with tr(O, RX(-pi / 2)):
        die.spin(
            [
                (0.058, foot + 0.003),
                (0.062, foot + 0.001),
                (0.066, foot),
                (0.0679, foot + 0.0007),
                (0.0683, foot + 0.0024),
                (0.0681, foot + 0.004),
                (0.067, foot + 0.005),
                (0.066, foot + 0.006),
                (0.0658, foot + 0.01),
                (r, h - 0.019),
                (0.0648, h - 0.014),
                (0.0651, h - 0.01),
                (0.068, h - 0.009),
                (0.0686, h - 0.007),
                (0.0686, h - 0.005),
                (0.0678, h - 0.004),
                (0.066, h - 0.003),
                (0.063, h - 0.003),
                (0.061, h - 0.005),
            ],
            TINPLATE,
            c,
            43,
        )
        drum(0.06, foot + 0.001, foot + 0.004, STEELWORK, IRON, 34)
        die.bead(0.0665, foot + 0.00291, 0.00262, BRIGHTWORK, STEELY, 44, 6)
        die.bead(0.0668, h - 0.0057, 0.0025, BRIGHTWORK, RIM, 44, 7)
        drum(0.0625, h - 0.01, h - 0.004, ZINC, "978D72", 42)
        for radius in (0.056, 0.051):
            die.bead(radius, h - 0.004, 0.0012, BRIGHTWORK, "A9A28D", 43, 6)
        with tr([-0.021, 0, h - 0.003]):
            stamp([0, 0, 0.0007], label, 0.0157, DARK, 0.711)
            stamp([0, -0.013, 0.0007], "SEALED", 0.0071, IRON, 0.711)
        with tr([0.032, 0, h]):
            drum(0.018, -0.005, 0.014, BRASS, "776348", 18)
            die.bead(0.018, -0.002, 0.0028, BRASS, "ACA580", 21, 6)
            for i in range(5):
                die.bead(0.017, 0.0005 + i * 0.0027, 0.00164, ZINC, STEELY, 22, 5)
            drum(0.021, 0.009, 0.019, ZINC, IRON, 28)
            for rot in radial(27):
                with tr(O, rot):
                    rod([0.021, 0, 0.011], [0.021, 0, 0.017], 0.00082, ZINC, "9A9277", 5)
            die.bead(0.0195, 0.018, 0.0018, BRIGHTWORK, STEELY, 26, 6)
            drum(0.018, 0.017, 0.02, PRESSED, CLARET, 24)
            stamp([0, 0, 0.02011], "LB", 0.0117, PAPER)
    for y in (0.22, 0.768):
        _wrap(r + 0.00061, h * y, h * (y + 0.057), TINPLATE, PAPER, 43)
        for z in (0.072, -0.021):
            _wrap(r + 0.00063, h * (y + z), h * (y + z + 0.008), TINPLATE, WHEAT, 43)
    _line("LARK BEND", h * 0.697, r + 0.0007, 0.014, REAM, 0.705)
    _line("SAE" if label != "ATF" else "TYPE A", h * 0.605, r + 0.00061, 0.0134, WHEAT)
    _line(label, h * 0.469, r + 0.00084, 0.044 if not label.isalpha() else 0.031, PAPER, 0.707)
    _line("MOTOR OIL" if label != "ATF" else "FLUID", h * 0.337, r + 0.00065, 0.0126, REAM)
    _line("1 US QUART", h * 0.129, r + 0.00072, 0.0103, WHEAT)
    _line(label, h * 0.66, r + 0.00064, 0.026, PAPER, 0.727, pi)
    for i, words in enumerate(("HEAVY DUTY", "ALL SEASON", "LARK BEND", "1 QT")):
        _line(words, h * (0.521 - i * 0.054), r + 0.00062, 0.01, REAM, 0.689, pi)
    # A thin raised lock seam, folded onto the side rather than a decal.
    rod([-r, 0.016, 0], [-r, h - 0.013, 0], 0.00124, STEELWORK, "795845", 6)
