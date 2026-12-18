"""Modular orbital construction. Large annular habitation, fixed hub and power spine."""

from .hardware import *


def ribbon_windows(p, width, height, num, glow=0.52):
    with tr(p):
        box(O, [width, height, 0.134], ALLOY, LEAD)
        box(Z * 0.058, [width * 0.993, height * 0.82, 0.061], GLASS, CARBON)
        for i in range(num):
            a = width * (i + 0.5) / num - width / 2
            box([a - width / num * 0.488, 0, 0.101], [0.038, height * 0.934, 0.046], STEEL, DURAL)
            if rr(0, 1) < glow:
                sheet(
                    [a, 0, 0.102],
                    width / num * 0.828,
                    height * rr(0.48, 0.74),
                    CABIN,
                    colorvar(pick([GLINT, WARM, "ffefd7", "fdf5db"]), 0.32),
                    uv=(0, 0, 1, 1),
                )


def neighbourhood(w, variant):
    """One pressure-shell segment. Front balconies, insulation and external plant."""
    # Orient outward along +Y. Bay lower lip sits on the main annular tube.
    casing([0, 0.12, 0], [w - 0.1, 7.15, 7.1], ALLOY, LEAD, 0.73, 0.11)
    for sign in (-1, 1):
        with tr(O, RY(pi if sign < 0 else 0)):
            casing([0, 1.98, 3.8], [w - 0.21, 2.4, 1.0], TILE, pick(SKIN), 0.34, 0.08)
            casing([0, -2.14, 3.55], [w - 0.66, 1.73, 0.85], TILE, pick(GREY + SKIN), 0.21, 0.062)
            ribbon_windows([-0.03, 0.15, 3.686], w - 0.39, 0.69, 9, 0.65)
            ribbon_windows([0, -0.58, 3.612], w - 0.57, 0.392, 13, 0.4)
            box([0, 0.74, 3.94], [w - 0.08, 0.123, 0.57], ALLOY, SILVER)
            box([0, -1.07, 3.75], [w - 0.26, 0.11, 0.56], STEEL, DURAL)
            for i in range(3):
                x = (i - 1) * w * 0.282
                box([x, -2.12, 4.027], [w * 0.249, 1.36, 0.129], PAINT, pick(SKIN + GREY))
                box([x, 2.04, 4.335], [w * 0.262, 1.961, 0.135], TILE, pick(SKIN))
                if i == variant % 3:
                    box([x, 2.04, 4.424], [w * 0.197, 0.93, 0.062], GRILLE, LEAD)
                    for j in (-1, 1):
                        box([x + j * w * 0.074, 2.04, 4.47], [0.1, 1.061, 0.12], ALLOY, SILVER)
                else:
                    box([x, 1.39, 4.41], [w * 0.19, 0.043, 0.045], STEEL, DURAL)
                    for j in (-1, 1):
                        box([x + j * w * 0.092, 2.58, 4.43], [0.176, 0.25, 0.082], STEEL, pick(GREY))
                if variant == 2 and i == 1:
                    box([x, -2.124, 4.101], [w * 0.18, 0.89, 0.06], PAINT, VERMILION)
                    stamp([x, -2.124, 4.146], "EVA", 0.48, CHALK)
            for q in (-1, 1):
                x = q * w * 0.454
                box([x, 0, 3.56], [0.28, 6.42, 0.51], ALLOY, DURAL)
                box([x, 2, 4.07], [0.236, 2.81, 0.59], STEEL, pick(GREY))
                lamp([x, 2.93, 4.43], 0.128, WARM if variant else GLINT)
                if variant % 2:
                    lamp([x, -1.92, 4.074], 0.085, GLINT)
    # A transport loop on the inside, with equipment saddle and conduit runs.
    for z in (-2.47, 2.47):
        box([0, -3.762, z], [w - 0.41, 0.73, 1.15], ALLOY, GRAPHITE)
        box([0, -4.18, z], [w - 0.6, 0.15, 1.28], PAINT, pick(SKIN))
        box([0, 3.73, z], [w + 0.08, 0.82, 1.65], FOIL, pick([DURAL, SILVER, GOLD, DURAL]))
        for side in (-1, 1):
            box([side * w * 0.36, 4.21, z], [0.12, 0.34, 1.82], STEEL, LEAD)
    for i in range(4):
        x = (i - 1.5) * w * 0.24
        h = rr(0.59, 1.32)
        box([x, 3.44 + h * 0.5, 0], [w * 0.211, h, 2.79], ALLOY, pick(GREY))
        box([x, 3.51 + h, 0], [w * 0.163, 0.21, 2.41], GRILLE, GRAPHITE)
        for z in (-1.0, 1.0):
            box([x, 3.658 + h, z], [w * 0.185, 0.15, 0.08], PAINT, SHELL)
    if variant in (0, 3):
        for x in (-0.32, 0.32):
            box([x * w, 4.41, 0], [0.12, 1.0, 0.112], STEEL, SILVER)
            lamp([x * w, 5.0, 0], 0.118, "ff3522", True)


def spoke(end):
    length = end - 9.7
    lattice(length, 3.3, 4.7, 11, 0.145, SILVER, DURAL, 9.7)
    for x in (-1.36, 1.36):
        rod([x, 9.7, 2.438], [x, end, 2.438], 0.156, ALLOY, SILVER, 10)
        cable([x, 9.7, 2.67], [x, end, 2.67], 0.044, GRAPHITE)
        cable([x + 0.224, 9.7, 2.48], [x + 0.224, end, 2.48], 0.068, BRONZE)
    for i in range(11):
        y = 9.7 + (i + 0.5) * length / 11
        with tr([0, y, 0], RX(-pi / 2)):
            drum(1.42, -length / 22, length / 22, TILE, pick(SKIN), 16, False)
            collar(1.55, -length / 22, 0.18, 0.43, ALLOY, LEAD, 18)
            collar(1.51, -length / 22 + 0.37, 0.11, 0.16, STEEL, SILVER, 18)
        if i % 3 == 0:
            with tr([0, y, 2.66]):
                casing(O, [3.57, 2.84, 0.92], ALLOY, pick(GREY), 0.31, 0.044)
                access(Z * 0.46, 1.94, 1.95, pick(SKIN), 0)
                for x in (-1.41, 1.41):
                    box([x, 0, 0.55], [0.34, 2.22, 0.19], GRILLE, LEAD)
                    lamp([x, 1.226, 0.518], 0.101, GLINT)
        else:
            for x in (-1.53, 1.53):
                box([x, y, 2.714], [0.509, 1.98, 0.268], PAINT, pick(SKIN))
                box([x, y + 0.423, 2.85], [0.52, 0.127, 0.064], ALLOY, GRAPHITE)
        for s in (-1, 1):
            x = 1.886 * s
            box([x, y, -0.55], [0.396, length / 11 * 0.966, 1.79], TILE, pick(GREY + SKIN))
            for z in [-2.156, 2.063]:
                box([x, y, z], [0.359, 0.277, 0.319], ALLOY, DURAL)
    for y in (10.91, end - 1.05):
        with tr(Y * y):
            casing(O, [5.17, 4.22, 5.75], TILE, COLD, 0.51, 0.096)
            vent(Z * 2.9, 3.3, 2.0)
            for x in (-2.44, 2.44):
                box([x, 0, 0.12], [0.19, 2.87, 5.94], STEEL, LEAD)
                box([x, 0, 3.11], [0.16, 1.82, 0.128], LIGHT, GLINT)


def habitat(radius=72.0, sectors=48, spokes=5, phase=11.0):
    w = 2 * (radius - 2.8) * tan(pi / sectors)
    n = sectors * 4
    # Continuous pressure structure and exposed bypass pipes across the seams.
    torus(radius, 0, 3.396, ALLOY, GRAPHITE, n, 12)
    for y in (-1, 1):
        for z in (-1.3, -0.88, -0.35, 0.35, 0.88, 1.3):
            torus(radius + y * 3.86, z, 0.192, STEEL, pick([DURAL, DURAL, SILVER, BRONZE]), n, 6)
    for y in (-2.95, 2.88):
        for s in (-1, 1):
            torus(radius + y, 3.91 * s, 0.11, ALLOY, LEAD, n, 6)
    bays = [template(neighbourhood, w, i) for i in range(4)]
    decks = [template(relay_deck, w, i) for i in range(6)]
    for i, r in enumerate(radial(sectors)):
        with tr(O, r):
            with tr(Y * radius):
                world.reuse(bays[(i * 3 + i // 3) % 4])
                world.reuse(decks[(i * 5 + i // 7) % 6])
                if i % 6 == 0:
                    with tr([0, -2.13, 4.159]):
                        box(O, [w * 0.238, 1.48, 0.21], PAINT, NAVY)
                        stamp(Z * 0.118, "%02d" % (i + 1), 1.01, CHALK, 0.82)
                    with tr([0, 5.64, 0], RX(-1.17) @ RY(0.41)):
                        rod(-Z * 1.86, O, 0.165, STEEL, LEAD)
                        high_gain(1.1)
            with tr(O, RZ(pi / sectors)):
                y = radius / cos(pi / sectors)
                box([0, y, 0], [0.77, 7.79, 7.02], ALLOY, GRAPHITE)
                for z in (-3.53, 3.53):
                    box([0, y, z], [0.456, 7.47, 0.412], STEEL, DURAL)
                    for k in (-2.6, -0.86, 0.86, 2.6):
                        box([0, y + k, z], [0.69, 0.176, 0.52], ALLOY, COLD)
    arm = template(spoke, radius - 3.85)
    utilities = template(gantry_details, radius)
    for r in radial(spokes, radians(phase)):
        with tr(O, r):
            world.reuse(arm)
            world.reuse(utilities)


def pier(name):
    """Fixed transfer gallery. The docking face sits six metres beyond the rail."""
    pier_detail()
    drum(2.61, -12.1, -0.38, ALLOY, LEAD, 48)
    for k in range(3):
        z = -10.31 + 3.414 * k
        for i, r in enumerate(radial(14)):
            with tr(Z * z, r @ RX(-pi / 2)):
                with tr(Z * 2.628):
                    casing(O, [1.149, 3.287, 0.218], TILE, pick(SKIN), 0.106, 0.02)
                    if i % 4 == 0:
                        access(Z * 0.123, 0.911, 1.793, pick(SKIN), 1)
                        for s in (-0.43, 0.43):
                            box([s, 1.09, 0.176], [0.11, 0.76, 0.14], STEEL, LEAD)
                    if i % 4 == 2:
                        vent([0, 0.66, 0.136], 0.819, 1.21)
                    if i % 3 == 0:
                        with tr([0, -1.0, 0.112]):
                            box(O, [0.69, 0.363, 0.042], PAINT, GRAPHITE)
                            stamp(Z * 0.024, "H2-%02d" % (k + 1), 0.124, COLD)
        collar(2.804, z - 1.68, 0.22, 0.141, STEEL, DURAL, 48)
    for r in radial(4, pi / 14):
        with tr(O, r):
            for x in (-0.3, 0, 0.3):
                rod([x, 2.857, -11.8], [x, 2.857, -0.784], 0.114, STEEL, DURAL if x else BRONZE, 10)
            for i in range(8):
                box([0, 2.865, -1.47 - i * 1.41], [0.987, 0.403, 0.108], ALLOY, LEAD)
    collar(2.9, -1.48, 0.291, 0.421, PAINT, VERMILION)
    collar(2.89, -1.18, 0.25, 0.082, PAINT, CHALK)
    zlathe([(2.83, -0.94), (2.83, -0.37), (2.68, -0.286), (2.31, 0.04), (1.72, 0.04)], ALLOY, DURAL, 56)
    drum(2.27, -0.192, 0.18, PAINT, SHELL, 56)
    for side in (-1, 1):
        with tr([side * 2.92, -0.18, -0.21]):
            casing(O, [1.27, 3.98, 0.872], ALLOY, DURAL, 0.239, 0.046)
            access([0, -1.02, 0.428], 0.979, 0.99, CHALK, 1)
            box([0, 0.271, 0.451], [0.993, 1.3, 0.089], PAINT, NAVY)
            stamp([0, 0.268, 0.503], name, 0.664, CHALK)
            for k in (-0.33, 0.33):
                lamp([k, 1.554, 0.442], 0.152, GLINT)
            box([0, 1.228, 0.45], [0.965, 0.11, 0.092], PAINT, SAFFRON)


def core_bay(i):
    casing([0, 9.33, -0.37], [3.32, 3.64, 9.15], TILE, pick(GREY + SKIN), 0.46, 0.085)
    with tr([0, 11.27, -0.37], RX(-pi / 2)):
        for y in (-3.82, 3.82):
            box([0, y, 0], [3.05, 0.831, 0.39], FOIL, pick([SILVER, GOLD]))
        for y in (-1.88, 1.88):
            access([0, y, 0], 2.96, 2.73, pick(SKIN), 1)
        for x in (-1.66, 1.66):
            rod([x, -4.39, 0.18], [x, 4.39, 0.18], 0.157, STEEL, LEAD, 8)
    casing([0, 9.4, 4.31], [3.46, 3.11, 0.67], PAINT, pick(SKIN), 0.34, 0.04)
    ribbon_windows([0, 9.84, 4.69], 3.24, 0.67, 4, 0.65)
    for x in (-1.22, 1.22):
        box([x, 8.96, 4.734], [0.5, 0.876, 0.329], ALLOY, pick(GREY))
        lamp([x, 9.22, 4.93], 0.113)
    if i % 2 == 0:
        vent([0, 8.63, 4.67], 1.68, 0.733)
    else:
        access([0, 8.65, 4.683], 1.31, 0.719, COLD, 1)


def terminal(spacing=8.2):
    tower_detail()
    drum(9.768, -6.91, 4.821, ALLOY, LEAD, 72)
    drum(7.544, -12.0, -5.0, ALLOY, DURAL, 64)
    drum(6.182, -26.0, -11.0, TILE, COLD, 52)
    for z in (-6.5, -5.7, -4.8, 4.66, 5.08):
        collar(10.27, z, 1.22, 0.313, STEEL, SILVER, 80)
    for z in [-12.13, -13.1, -18.41, -24.29]:
        collar(6.829, z, 0.747, 0.684, ALLOY, LEAD)
        torus(6.749, z + 0.36, 0.149, STEEL, SILVER)
    for i, r in enumerate(radial(18)):
        with tr(O, r):
            core_bay(i)
            with tr([0, 6.292, -17.845], RX(-pi / 2)):
                box(O, [1.991, 8.96, 0.355], TILE, pick(SKIN))
                box([0, 1.89, 0.38], [1.73, 3.61, 0.511], FOIL, pick([SILVER, GOLD, BRONZE]))
                box([0, -3.39, 0.247], [1.61, 1.66, 0.196], GRILLE, LEAD)
    drum(7.746, 4.13, 8.73, ALLOY, GRAPHITE, 64)
    drum(6.741, 8.08, 13.3, TILE, SHELL, 64)
    for i, r in enumerate(radial(24)):
        with tr(O, r):
            box([0, 7.844, 6.9], [1.941, 0.616, 3.18], TILE, pick(GREY + SKIN))
            for z in (5.59, 8.29):
                box([0, 8.246, z], [1.644, 0.224, 0.34], STEEL, LEAD)
            with tr([0, 6.797, 10.96], RX(-pi / 2)):
                ribbon_windows([0, -0.856, 0.026], 1.71, 0.56, 2, 0.61)
                box([0, 0.55, 0.038], [1.69, 1.96, 0.208], ALLOY, pick(SKIN))
            if i % 2 == 0:
                rod([0, 8.13, 8.39], [0, 6.91, 12.77], 0.156, ALLOY, DURAL)
                lamp([0, 8.04, 8.546], 0.106, WARM)
    collar(7.18, 12.91, 0.612, 0.629, STEEL, LEAD)
    torus(7.15, 13.239, 0.104, STEEL, SILVER)
    # Pressure crossway between the two transfer arms.
    with tr([0, 0, 13.88], RY(pi / 2)):
        drum(2.79, -spacing, spacing, PAINT, CHALK, 44)
        for s in (-1, 1):
            for dist in (3.321, 5.017, 5.421):
                collar(3.0, dist * s, 0.28, 0.18, ALLOY, DURAL, 36)
    for side, label in [(-1, "A1"), (1, "B2")]:
        with tr([spacing * side, 0, 24.0]):
            pier(label)
            with tr([0, 0, -10.65]):
                collar(3.21, 0, 0.68, 2.11, ALLOY, LEAD)
                for k in range(6):
                    box([side * 3.108, 0, -0.763 + 0.31 * k], [0.288, 2.5, 0.182], PAINT, COLD)
                for y in (-1, 1):
                    beam([0, 2.1 * y, 1.188], [-side * 3.1, y * 6.79, -7.42], 0.42, 0.379, STEEL, DURAL)
                    beam([0, 2.1 * y, -0.177], [-side * 3.1, y * 6.79, -7.42], 0.26, 0.24, STEEL, LEAD)
    # Traffic control tower with a faceted observation dome.
    drum(3.271, 12.58, 18.98, TILE, COLD, 32)
    for z in [15.0, 16.8, 18.734]:
        collar(3.53, z, 0.35, 0.291, STEEL, DURAL, 40)
    for r in radial(10):
        with tr(O, r):
            box([0, 3.275, 17.886], [1.817, 0.365, 1.329], PAINT, pick(SKIN))
            for x in (-0.85, 0.85):
                box([x, 3.422, 17.81], [0.137, 0.32, 1.497], STEEL, LEAD)
            lamp([0, 3.385, 18.69], 0.094)
    zlathe([(3.561, 18.91), (2.283, 20.411), (0.0, 20.429)], GLASS, COBALT, 10)
    collar(2.512, 20.43, 0.254, 0.292, ALLOY, DURAL, 40)
    for r in radial(10):
        with tr(O, r):
            beam([0, 3.57, 18.905], [0, 2.334, 20.427], 0.137, 0.179, ALLOY, SILVER)
    with tr(Z * 20.526):
        casing(O, [4.31, 1.011, 0.209], PAINT, CHALK, 0.083)
        stamp(Z * 0.115, "MERIDIAN", 0.523, GRAPHITE, 0.818)
        for x in [-1.77, 1.77]:
            lamp([x, -0.69, 0], 0.133, WARM)
    for side in (-1, 1):
        with tr([side * 3.483, 5.93, 11.96], RY(0.47 * side) @ RX(-0.671)):
            rod(O, Z * 3.44, 0.307, ALLOY, LEAD)
            with tr(Z * 3.21):
                high_gain(1.78)
    with tr([0, -5.94, 11.88], RX(1.22)):
        drum(0.556, -1.0, 6.153, ALLOY, DURAL, 16)
        with tr(Z * 6.19):
            high_gain(2.27)


def power_spine(span=115.0, panels=4, tilt=-26.0):
    for side in (-1, 1):
        with tr(O, RZ(-pi / 2 * side)):
            length = span - 5.8
            lattice(length, 2.54, 2.816, 23, 0.119, SILVER, DURAL, 5.8)
            for x in (-0.65, 0.65):
                rod([x, 5.8, 0], [x, span, 0], 0.52, ALLOY, LEAD, 10)
                rod([x, 5.8, 1.273], [x, span, 1.273], 0.113, STEEL, BRONZE, 8)
            for k in range(23):
                y = 5.8 + (k + 0.5) * length / 23
                box([0.111, y, 1.519], [1.811, length / 23 * 0.871, 0.249], TILE, pick(GREY + SKIN))
                for x in (-1.252, 1.252):
                    box([x, y, 0.989], [0.501, 0.336, 1.57], STEEL, DURAL)
                if k % 3 == 0:
                    lamp([0, y, 1.77], 0.122, GLINT)
            for i in range(panels):
                y = span - 6.1 - i * 11.3
                with tr([0, y, 0], RY(side * tilt * pi / 180)):
                    with tr(O, RY(pi / 2)):
                        drum(1.28, -2.8, 2.8, FOIL, GOLD, 16)
                        for t in (-1, 1):
                            collar(1.472, t * 2.36, 0.349, 0.42, ALLOY, DURAL, 20)
                    for s in (-1, 1):
                        with tr([s * 2.63, 0, 0], RZ(-s * pi / 2)):
                            length2 = 24.63 if i not in (0, panels - 1) else 18.21
                            rod(O, [0, length2 + 0.61, 0], 0.174, STEEL, LEAD, 10)
                            cells(
                                [0, length2 / 2 + 0.92, 0.233],
                                9.783,
                                length2,
                                4,
                                8 if length2 > 20 else 6,
                                SILVER,
                                COBALT,
                            )
            for i in range(3):
                y = 18.32 + i * 8.985
                with tr([0, y, 0], RY(-0.731)):
                    for s in (-1, 1):
                        with tr(O, RZ(-s * pi / 2)):
                            for j in range(4):
                                box([0, 4.03 + j * 3.06, 0], [7.38, 2.884, 0.384], TILE, pick(SKIN))
                                for q in (-1, 1):
                                    box(
                                        [3.384 * q, 4.03 + j * 3.06, 0], [0.113, 3.138, 0.513], ALLOY, DURAL
                                    )
                            rod(O, Y * 14, 0.171, STEEL, LEAD, 6)
            lamp([0, span, 1.07], 0.344, "ff3b18" if side < 0 else "33ffbb", True)


def pier_detail():
    """Umbilicals, insulated channels, safety handles and part markings."""
    for i, rot in enumerate(radial(14)):
        with tr(O, rot):
            with tr([0, 2.77, -2.636], RX(-pi / 2)):
                for x in (-0.442, 0.442):
                    for y in (-0.963, 0.607):
                        box([x, y, 0.011], [0.094, 0.161, 0.047], ALLOY, DURAL)
                        bolt([x, y, 0.037], 0.024, quality=0)
                if i % 4 in (1, 3):
                    for z in (-0.695, 0.345):
                        with tr([0, z, 0.011]):
                            casing(O, [0.716, 0.853, 0.051], PADDED, pick(SKIN), 0.071, 0.012)
                            label([0, 0.222, 0.027], 7, 0.393)
                            for x in (-0.319, 0.319):
                                box([x, 0, 0.024], [0.063, 0.493, 0.043], ALLOY, COLD)
                            box([0, -0.224, 0.035], [0.373, 0.088, 0.027], TITANIUM, DURAL)
                    with tr([0, -1.301, 0.011]):
                        label(O, 2, 0.341)
            # EVA handles on two longitudinal tracks. Amber paint over titanium.
            if i % 4 in (1, 2):
                for z in (-3.453, -5.51, -7.95, -10.11):
                    with tr([0.43, 2.744, z]):
                        for a in (-0.613, 0.613):
                            box([0, 0, a], [0.182, 0.096, 0.264], ALLOY, LEAD)
                            box([0, 0.085, a], [0.093, 0.138, 0.119], STEEL, SILVER)
                        tube(
                            [
                                [0, 0.089, -0.626],
                                [0, 0.169, -0.578],
                                [0, 0.202, -0.448],
                                [0, 0.202, 0.448],
                                [0, 0.169, 0.578],
                                [0, 0.089, 0.626],
                            ],
                            0.036,
                            STEEL,
                            GOLD,
                            8,
                        )
    for i, rot in enumerate(radial(8, pi / 8)):
        with tr(O, rot):
            with tr([0, 2.361, -0.082], RX(-0.636)):
                casing(O, [1.382, 0.336, 0.204], PADDED, pick([SHELL, DURAL, SILVER]), 0.054)
                for x in (-0.49, 0.49):
                    witness([x, 0, 0.105], 0.121)
                label([0, 0, 0.107], 7, 0.34)
                for x in (-0.272, 0.272):
                    bolt([x, 0, 0.117], 0.031, quality=0)
            for x in (-0.427, 0.427):
                with tr([x, 2.672, -1.655], RX(-pi / 2)):
                    casing(O, [0.421, 0.32, 0.182], ALLOY, LEAD, 0.046)
                    bank(0.343, 0.251, 0.095, 0.017, 0)
                    box([0, 0, 0.103], [0.181, 0.269, 0.121], TITANIUM, DURAL)
            if i % 2 == 0:
                with tr(O, RZ(0.25)):
                    for j in range(3):
                        x = (j - 1) * 0.142
                        rod(
                            [x, 2.86, -8.261],
                            [x, 2.86, -0.955],
                            0.064,
                            FIBRE,
                            [GRAPHITE, SILVER, "907553"][j],
                            8,
                        )
                    for z in (-7.94, -5.31, -3.15, -1.86):
                        box([0, 2.831, z], [0.533, 0.29, 0.128], TITANIUM, LEAD)
                        for x in (-0.213, 0.213):
                            box([x, 2.968, z], [0.056, 0.057, 0.136], STEEL, SILVER)
                    trunk(
                        [
                            [0, 2.877, -0.988],
                            [0, 2.8, -0.611],
                            [-0.093, 2.614, -0.313],
                            [-0.372, 2.463, -0.246],
                            [-0.632, 2.185, -0.11],
                        ],
                        0.046,
                        3,
                    )


def tower_detail():
    """Nonuniform equipment ring around the traffic tower."""
    for i, r in enumerate(radial(12)):
        with tr(O, r):
            # Service pallets in annular armour bays.
            with tr([0, 5.156, 13.358]):
                casing(O, [2.311, 2.763, 0.573], ALLOY, pick(GREY), 0.176, 0.031)
                for x in (-0.99, 0.99):
                    box([x, 0, 0.288], [0.141, 2.317, 0.169], STEEL, LEAD)
                    for y in (-0.847, 0.847):
                        bolt([x, y, 0.376], 0.061, quality=0)
                for j in range(3):
                    with tr([0, (j - 1) * 0.831, 0.341]):
                        if not (i + j) % 3:
                            casing(O, [1.637, 0.724, 0.311], PADDED, pick([SHELL, COLD]), 0.11)
                            label([0.191, 0.046, 0.16], 8, 0.636)
                            bank(1.38, 0.483, 0.162, 0.024, 0)
                        elif not (i + j) % 2:
                            box(O, [1.61, 0.657, 0.481], FOIL, pick([GOLD, SILVER]))
                            for x in (-0.527, 0.527):
                                box([x, 0, 0.161], [0.079, 0.703, 0.313], TITANIUM, DURAL)
                        else:
                            box(O, [1.51, 0.685, 0.236], GRILLE, LEAD)
                            for x in (-0.584, 0.584):
                                lamp([x, 0, 0.176], 0.106, GLINT)
            for x in (-0.524, 0.524):
                rod([x, 3.257, 13.483], [x, 3.307, 18.96], 0.089, TITANIUM, SILVER, 10)
            with tr([0, 3.339, 15.846], RX(-pi / 2)):
                casing(O, [1.57, 1.464, 0.713], ALLOY, pick([COLD, LEAD, DURAL]), 0.143)
                access(Z * 0.361, 1.08, 0.942, pick(SKIN), 0)
                label(Z * 0.452, 5, 0.594)
                bank(1.29, 1.216, 0.364, 0.033, 0)
            if i % 3 == 0:
                for s in (-1, 1):
                    trunk(
                        [
                            [s * 0.821, 4.432, 13.547],
                            [s * 0.843, 4.262, 14.105],
                            [s * 0.881, 3.723, 15.856],
                            [s * 0.712, 3.59, 16.9],
                            [s * 0.533, 3.393, 17.266],
                        ],
                        0.055,
                        3,
                    )
    # Bespoke radial trusses, rails and warm interior lighting below the cupola.
    for i, rot in enumerate(radial(10, pi / 10)):
        with tr(O, rot):
            with tr([0, 2.891, 19.577], RX(-0.636)):
                box([0, 0, 0.039], [1.624, 0.06, 0.044], STEEL, LEAD)
                for x in (-0.722, 0.718):
                    box([x, 0, -0.009], [0.046, 1.631, 0.107], STEEL, DURAL)
                if i in (0, 1, 3, 7, 9):
                    box([0, 0.564, 0.061], [0.937, 0.077, 0.113], CABIN, WARM)
            with tr([0, 3.52, 17.91], RX(-pi / 2)):
                ribbon_windows([0, 0.06, 0], 1.687, 0.641, 3, 0.44)
                for y in (-0.391, 0.453):
                    box([0, y, 0.041], [1.918, 0.051, 0.157], STEEL, SILVER)
            with tr([0, 2.22, 20.344]):
                box(O, [0.626, 0.381, 0.36], ALLOY, LEAD)
                for x in (-0.207, 0.207):
                    lamp([x, 0, 0.204], 0.072, GLINT)
    with tr([0, 0, 20.426]):
        drum(1.994, -0.022, 0.032, GLASS, "162a37", 36)
        for y in (-1.132, 1.132):
            ribbon_windows([0, y, 0.053], 2.922, 0.655, 4, 0.46)
        for x in (-1.566, 1.566):
            box([x, 0, 0.078], [0.096, 2.537, 0.126], STEEL, SILVER)
    for z in (4.791, 5.101, 8.662, 13.09):
        rad_ = 10.31 if z < 6 else 7.72 if z < 9 else 7.199
        for i, rot in enumerate(radial(42)):
            with tr(O, rot):
                box([0, rad_, z], [0.244, 0.254, 0.531], TITANIUM, pick(GREY))
                if i % 2 == 0:
                    lamp([0, rad_, z + 0.294], 0.092, WARM if i % 6 else GLINT)
    # EVA servicing crane, elbow and telescoping sleeves.
    for sign in (-1, 1):
        a, b, c, d = (
            V(7.7 * sign, 4.8 * sign, 6.51),
            V(11.9 * sign, 7.23 * sign, 7.51),
            V(13.87 * sign, 5.97 * sign, 13.68),
            V(11.65 * sign, 2.12 * sign, 17.69),
        )
        for p, q in ((a, b), (b, c), (c, d)):
            rod(p, q, 0.293, PAINT, SHELL, 14)
            for f in (0.21, 0.248, 0.775):
                rod(p + (q - p) * f, p + (q - p) * (f + 0.025), 0.315, PAINT, LEAD, 14)
            with tr(p):
                ball(O, 0.536, ALLOY, DURAL, 14)
                drum(0.491, -0.521, 0.518, PAINT, COLD, 14)
                drum(0.33, 0.51, 0.585, TITANIUM, GRAPHITE, 14)
            rod(p + X * 0.327, q + X * 0.327, 0.048, FIBRE, RUBBER, 7)
        with tr(d):
            casing(O, [0.875, 0.877, 0.972], PADDED, SHELL, 0.123)
            bank(0.684, 0.679, 0.498, 0.046, 0)
            witness([0, 0, 0.493], 0.219)


def relay_deck(w, style):
    # Utility risers break up the skyline in grazing views. Reserve room for
    # arm joints on both sides. Segment width comes from the annulus chord.
    for sign in (-1, 1):
        with tr(O, RY(pi if sign < 0 else 0)):
            for layer in (-1, 1):
                y = layer * 3.263
                box([0, y, 4.27], [w * 0.881, 0.359, 0.271], STEEL, LEAD)
                for i in range(7):
                    x = (i - 3) * w * 0.121
                    h = rr(0.226, 0.853)
                    with tr([x, y + 0.24 * layer, 4.196]):
                        box(O, [w * 0.103, h, 0.461], ALLOY, pick(GREY + SKIN))
                        box([0, 0, 0.252], [w * 0.074, h * 0.613, 0.083], GRILLE, GRAPHITE)
                        if (i + style) % 3 == 0:
                            box(
                                [0, 0.011, 0.317],
                                [w * 0.044, 0.09, 0.062],
                                LIGHT,
                                GLINT if style % 3 else WARM,
                            )
                        if i % 2 == 0:
                            box([0, h * layer * 0.45, 0.072], [w * 0.093, 0.089, 0.42], TITANIUM, SILVER)
                if layer > 0:
                    for side in (-1, 1):
                        box(
                            [side * w * 0.287, 3.892, 3.29],
                            [w * 0.256, 0.929, 1.643],
                            ACCESS,
                            pick(SKIN + GREY),
                        )
            if style % 3 == 1:
                with tr([w * 0.278, 2.184, 4.569]):
                    box(O, [1.794, 1.278, 0.568], ALLOY, LEAD)
                    for x in (-0.547, 0, 0.547):
                        box([x, 0, 0.32], [0.381, 1.13, 0.207], FOIL, SILVER)
            if style % 2 == 1:
                for x in (-1, 1):
                    box([x * w * 0.385, 0.034, 4.425], [0.231, 5.651, 0.208], ALLOY, DURAL)
                    for y in (-1, 1):
                        box([x * w * 0.385, y * 2.557, 4.382], [0.401, 0.437, 0.561], TITANIUM, LEAD)
                    lamp([x * w * 0.389, 1.164, 4.517], 0.103, GLINT if style % 3 else WARM)
        with tr([0, sign * 4.391, 0.0], RX(-pi / 2 * sign)):
            # Inner and outer traffic levels, clearly visible on the dark rim.
            for y in (-1, 1):
                ribbon_windows([0, y * 2.305, 0.03], w * 0.865, 0.567, 9, 0.571)
                for x in (-1, 1):
                    box([x * w * 0.377, y * 2.277, 0.124], [0.244, 0.812, 0.356], STEEL, LEAD)
            box([0, 0, -0.211], [w * 0.891, 1.081, 0.395], ALLOY, pick(GREY))
    if style in (0, 3):
        length = rr(2.237, 4.891)
        lattice(length, 1.57, 1.34, 2, 0.079, SILVER, DURAL, 4.506)
        with tr(Y * (length + 4.466)):
            box(O, [1.991, 0.532, 1.661], ALLOY, LEAD)
            rod(O, Y * 1.713, 0.117, TITANIUM, SILVER, 8)
            lamp(Y * 1.835, 0.204, "f12319", True)
            for s in (-1, 1):
                box([s * 0.758, 0.522, 0], [0.456, 0.63, 1.481], FOIL, pick([GOLD, SILVER]))
                rod([s * 0.738, 0.735, 0], [s * 0.738, 1.411, 0], 0.039, STEEL, SILVER, 6)
    if style in (1, 4, 5):
        h = rr(0.863, 1.461)
        with tr([0, 3.371 + h, 0]):
            casing(O, [w * 0.64, h, 3.518], ACCESS, pick(GREY), 0.141, 0.053)
            for j in (-1, 1):
                box([w * 0.186 * j, 0.554, -0.047], [w * 0.23, 0.614, 3.147], TILE, pick(SKIN))
                for k in (-1, 1):
                    lamp([w * 0.18 * j, 0.555, k * 1.63], 0.122, WARM)
            if style == 5:
                for x in (-1.36, 0, 1.36):
                    box([x, 0.736, 0.06], [0.692, 0.651, 3.59], GRILLE, GRAPHITE)


def gantry_details(radius):
    length = radius - 13.55
    # External transfer tubes, work platforms and service beacons.
    for leg in range(2):
        x = -1.98 if leg == 0 else 1.98
        rod([x, 10, 1.991], [x, 10 + length, 1.991], 0.179, TITANIUM, LEAD, 7)
        for i in range(11):
            y = 9.7 + (i + 0.5) * length / 11
            with tr([x, y, 1.953]):
                box([0, 0, 0.22], [0.529, 0.468, 0.769], TITANIUM, SILVER)
                if not i % 3:
                    lamp([0, 0, 0.613], 0.115, GLINT)
    for i in [1, 5, 8, 10]:
        y = 9.7 + (i + 0.5) * length / 11
        with tr([0, y, 0]):
            for side in (-1, 1):
                with tr([2.046 * side, 0, 0], RY(side * pi / 2)):
                    casing(O, [3.247, 1.735, 0.928], PAINT, pick(SKIN), 0.23, 0.037)
                    ribbon_windows([0, 0, 0.489], 2.828, 0.621, 5, 0.611)
                    for x in (-1.28, 1.28):
                        box([x, 0, 0.474], [0.167, 1.838, 0.273], ALLOY, LEAD)
    for i in (0, 2, 4, 7, 9):
        y = 9.7 + (i + 0.5) * length / 11
        with tr([0, y, 2.761]):
            for q in (-0.7, 0.7):
                box([q, 0, 0.147], [1.273, 2.115, 0.302], ALLOY, pick(GREY))
                box([q, 0, 0.311], [0.968, 1.866, 0.163], FOIL, pick([SILVER, GOLD, DURAL]))
                box([q, 0, 0.402], [0.114, 1.962, 0.121], ALLOY, LEAD)
