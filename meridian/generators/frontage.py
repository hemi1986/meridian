"""An inhabited ground floor for the same bay widths as city.block."""

from .civic import CREAM, GILT, TAR, block
from .joinery import *


def storefronts(width, count):
    span = width / count
    for i in range(count):
        yield (i + 0.5) * span - width / 2, span


def shop(w, name, color, trim, number, shutter):
    # A recessed, panelled entrance and a shallow window with actual depth.
    door = -w / 2 + 0.887
    width = w - 1.837
    center = w / 2 - width / 2 - 0.194
    box([0, 1.51, 0.053], [w, 3.019, 0.105], ENAMEL, color)
    for x in (-w / 2 + 0.088, w / 2 - 0.088, door + 0.663):
        box([x, 1.463, 0.363], [0.15, 2.911, 0.662], ENAMEL, color)
        for y in (0.212, 2.419):
            box([x, y, 0.387], [0.169, 0.184, 0.727], ENAMEL, tint(color, 1.19))
        for s in (-1, 1):
            box([x + s * 0.031, 1.393, 0.695], [0.015, 2.028, 0.027], BRASS, "93764d")
    with tr([door, 0, 0.175]):
        box([0, 0.086, 0.18], [1.271, 0.172, 0.655], CONCRETE, "9c8b72")
        box([0, 0.149, 0.48], [1.26, 0.051, 0.056], BRASS, GILT)
        box([0, 1.354, 0], [1.11, 2.356, 0.126], WALNUT, color)
        box([0, 1.471, 0.064], [0.933, 1.548, 0.067], GLASS, "403b31")
        for y in (0.47, 1.974, 2.261):
            box([0, y, 0.098], [1.0, 0.049, 0.054], ENAMEL, color)
        box([0, 1.477, 0.1], [0.046, 1.583, 0.049], ENAMEL, color)
        rod([0.445, 0.934, 0.145], [0.445, 1.242, 0.145], 0.021, BRASS, GILT, 8, caps=True)
        for y in (0.964, 1.212):
            rod([0.445, y, 0.051], [0.445, y, 0.145], 0.021, BRASS, GILT, 8)
        plaque([0, 2.369, 0.065], 0.378, 0.154, TAR, str(number), 0.104, CREAM)
    with tr([center, 0, 0]):
        box([0, 1.258, 0.132], [width, 2.485, 0.044], WALNUT, "282322")
        box([0, 0.211, 0.39], [width, 0.407, 0.551], ENAMEL, color)
        for y in (0.422, 2.155, 2.5):
            box([0, y, 0.629], [width + 0.013, 0.083, 0.162], ENAMEL, tint(color, 1.156))
            box([0, y + 0.024, 0.71], [width + 0.013, 0.017, 0.023], BRASS, GILT)
        panes = round(width / 1.26)
        for j in range(panes + 1):
            box([width * (j / panes - 0.5), 1.473, 0.648], [0.039, 2.067, 0.061], ENAMEL, color)
        for k in range(panes * 3 + 1):
            box([width * (k / (panes * 3) - 0.5), 2.332, 0.633], [0.021, 0.312, 0.023], BRASS, GILT)
        box([0, 2.32, 0.619], [width, 0.321, 0.017], GLASS, "88806d")
        if shutter:
            for j in range(19):
                box([0, 0.482 + 0.087 * j, 0.559], [width, 0.084, 0.046], ZINC, colorvar("7d7564", 0.063))
            plaque([0, 1.398, 0.596], 1.132, 0.23, "693024", "AB 8 UHR", 0.156, CREAM)
        else:
            for j in range(3):
                y = 0.457 + 0.45 * j
                box([0, y, 0.378], [width, 0.063, 0.436], WALNUT, "614934")
                x = -width * 0.5 + 0.053
                while x < width * 0.5 - 0.27:
                    span = rr(0.129, 0.257)
                    h = rr(0.119, 0.396)
                    pigment = pick(["d3b792", "944126", "725237", "806b48", "d5c598", "4a514f"])
                    box([x + span / 2, y + 0.031 + h / 2, 0.374], [span, h, 0.209], DIAL, pigment)
                    box(
                        [x + span / 2, y + 0.031 + h * 0.693, 0.481],
                        [span * 0.76, 0.043, 0.007],
                        DIAL,
                        "cdc3a3",
                    )
                    x += span + rr(0.011, 0.057)
            with tr([width * 0.114, 1.799, 0.528], RZ(0.027)):
                plaque(O, 1.132, 0.244, color, name[:11], 0.119, CREAM)
    box([0, 2.916, 0.363], [w - 0.014, 0.776, 0.691], ENAMEL, color)
    for y, h, stock in ((2.556, 0.096, BRASS), (3.274, 0.179, CONCRETE), (3.331, 0.044, ZINC)):
        box([0, y, 0.453], [w - 0.006, h, 0.764], stock, trim if stock == CONCRETE else "806644")
    plaque(
        [0, 2.882, 0.71],
        w - 0.269,
        0.52,
        color,
        name,
        min(0.355, (w - 0.56) / (len(name) * 0.73)),
        CREAM,
        pitch=0.727,
    )
    for x in (-w * 0.345, w * 0.345):
        rod([x, 3.239, 0.733], [x, 3.368, 1.018], 0.022, CAST, TAR, 7)
        with tr([x, 3.35, 1.041], RX(-0.621)):
            lathe(O, [(0.15, -0.068), (0.112, 0.04), (0.037, 0.068)], ENAMEL, color, 12)
            ball(-Y * 0.045, [0.108, 0.063, 0.108], METER, "edb876", 10, 5)


def shops(bays, floors, wall, trim, roof, canopies, names, paint, closed, number):
    width = 2.86 * bays
    with tr(Y * 3.352):
        block(bays, floors - 1, wall, trim, roof, canopies)
    box([0, 1.676, -3.3], [width, 3.352, 6.6], MASONRY, wall, step=1.28)
    for i, (center, span) in enumerate(storefronts(width, len(names))):
        with tr(X * center):
            shop(span, names[i], paint[i % len(paint)], trim, number + i, i in closed)
