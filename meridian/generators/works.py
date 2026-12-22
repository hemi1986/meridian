"""Municipal waterworks. Nominal room dimensions are clear spans, floor level is y=0."""

from typing import NamedTuple

from .hardware import *

SHAFT = (0, 0.966, 0.487)
GAUGE = (0.32, 1.318, 0.351)
VENT = (-0.32, 1.161, 0.322)


class Linings(NamedTuple):
    upper: int = PAINT
    lower: int = PAINT
    framing: int = ALLOY
    doors: int = PAINT
    pipes: int = PAINT


def slabs(w, d, nx, nz, dx, dz):
    width, depth = 2 * w, 2 * d
    box([0, -0.15, 0], [width + 1.6, 0.184, depth + 1.6], PAINT, "393b3b")
    for x in range(nx):
        for z in range(nz):
            box(
                [(x + 0.5) * dx - w, -0.03, (z + 0.5) * dz - d],
                [dx - 0.006, 0.06, dz - 0.006],
                PAINT,
                colorvar("7c7b74", 0.062),
                step=0.46,
            )


def hall(width, depth, height, wall, frame, stripe, windows, *, floor=slabs, lining=Linings()):
    w, d, h = width / 2, depth / 2, height
    # The reveal and service racks are outboard of the clear rectangle.
    nx, nz = ceil(width / 1.8), ceil(depth / 1.8)
    dx, dz = width / nx, depth / nz
    floor(w, d, nx, nz, dx, dz)
    for side in (-1, 1):
        with tr([0, 0, side * (d + 0.25)], RY(pi if side == 1 else 0)):
            box([0, h / 2, -0.1], [width + 1.1, h, 0.2], lining.upper, wall, step=0.5)
            box([0, 0.65, 0.011], [width + 0.94, 1.30, 0.022], lining.lower, stripe, step=0.35)
            box([0, 1.34, 0.005], [width + 0.94, 0.026, 0.01], lining.pipes, frame)
            for x in [-1.125, 1.125]:
                box([x, 1.33, 0.086], [0.13, 2.66, 0.14], lining.framing, frame)
            box([0, 2.69, 0.086], [2.38, 0.16, 0.18], lining.framing, frame)
            box([0, 1.318, 0.045], [2.16, 2.636, 0.04], ALLOY, GRAPHITE)
            for s in (-1, 1):
                with tr([s * 0.531, 1.292, 0.09]):
                    casing(O, [1.052, 2.581, 0.049], lining.doors, colorvar(stripe), 0.02, 0.008)
                    vent([0, -0.868, 0.034], 0.68, 0.30)
                    rod(
                        [-s * 0.38, -0.32, 0.078],
                        [-s * 0.38, 0.014, 0.078],
                        0.015,
                        STEEL,
                        SILVER,
                        caps=True,
                    )
                    for y in [-0.31, 0.004]:
                        rod([-s * 0.38, y, 0.023], [-s * 0.38, y, 0.08], 0.013, STEEL, LEAD)
            stamp([0.531, 1.813, 0.115], "P - 04" if side < 0 else "EXIT", 0.148, CHALK)
            lamp([0, 2.72, 0.183], 0.095, WARM)
            for x in [-w * 0.77, w * 0.77]:
                rod([x, 0, 0.128], [x, h, 0.128], 0.067, lining.pipes, frame, 20)
                for y in [0.34, 1.30, 2.38, h - 0.45]:
                    rod([x, y, 0.128], [x, y + 0.048, 0.128], 0.088, ALLOY, LEAD, 16, caps=True)
    bays = max(3, round(depth / 2.8))
    pitch = depth / bays
    sill, lintel = 1.49, h - 0.60
    for side in (-1, 1):
        with tr([side * (w + 0.48), 0, 0], RY(-side * pi / 2)):
            box([0, 0.745, -0.094], [depth + 0.5, 1.49, 0.188], lining.lower, stripe, step=0.36)
            box([0, h - 0.30, -0.094], [depth + 0.5, 0.60, 0.188], lining.upper, wall, step=0.36)
            box([0, sill, 0.015], [depth + 0.5, 0.065, 0.31], lining.framing, frame)
            for i in range(bays):
                x = (i + 0.5) * pitch - d
                height = lintel - sill
                if not windows:
                    box(
                        [x, (sill + lintel) / 2, -0.08], [pitch, height, 0.16], lining.upper, wall, step=0.5
                    )
                else:
                    # High openings have actual bars and offset shadow-casting drip caps.
                    for t in range(1, 6):
                        box(
                            [x + pitch * (t / 6 - 0.5), (sill + lintel) / 2, -0.031],
                            [0.038, height, 0.086],
                            STEEL,
                            frame,
                        )
                    for t in range(1, 4):
                        box([x, sill + t * height / 4, 0.003], [pitch, 0.044, 0.044], STEEL, frame)
                    box([x, lintel, -0.17], [pitch - 0.02, 0.055, 0.46], lining.framing, frame)
                box([x, 0.72, 0.002], [pitch - 0.17, 0.048, 0.004], PAINT, wall)
            for i in range(bays + 1):
                x = i * pitch - d
                for z in (0.006, 0.172):
                    box([x, h / 2, z], [0.186, h, 0.016], lining.framing, frame)
                box([x, h / 2, 0.089], [0.026, h, 0.15], lining.framing, frame)
                box([x, 0.11, 0.094], [0.266, 0.22, 0.225], ALLOY, LEAD)
                for y in (0.31, 1.34, sill + 0.16, lintel - 0.08):
                    with tr([x, y, 0.18]):
                        fixes(0.113, 0.066, 0, 0.014)
                box([x, 0.886, 0.248], [0.077, 0.50, 0.152], STEEL, LEAD)
            for y, r, tone in [(0.75, 0.075, "915b40"), (1.014, 0.055, "536567")]:
                rod([-d - 0.12, y, 0.338], [d + 0.12, y, 0.338], r, lining.pipes, tone, 20, caps=True)
                for x in np.linspace(-d, d, bays + 1):
                    rod([x - 0.028, y, 0.338], [x + 0.028, y, 0.338], r + 0.014, ALLOY, LEAD, 18, caps=True)
    box([0, h + 0.16, 0], [width + 1.4, 0.31, depth + 1.2], lining.upper, wall, step=0.56)
    for j in range(bays + 1):
        z = j * pitch - d
        for y in [h - 0.04, h - 0.41]:
            box([0, y, z], [width + 0.86, 0.052, 0.154], lining.framing, frame)
        for i in range(nx * 2):
            x = i * dx / 2 - w
            y, u = (h - 0.41, h - 0.04) if i % 2 else (h - 0.04, h - 0.41)
            beam([x, y, z], [x + dx / 2, u, z], 0.05, 0.05, lining.framing, frame)
        if j == bays:
            continue
        for x in (-w * 0.5, w * 0.5):
            box([x, h - 0.184, z + pitch * 0.5], [0.23, 0.118, pitch * 0.68], STEEL, frame)
            box([x, h - 0.251, z + pitch * 0.5], [0.167, 0.04, pitch * 0.647], LIGHT, "fff1d2")
            for t in (0.26, 0.74):
                rod([x, h - 0.125, z + t * pitch], [x, h, z + t * pitch], 0.014, STEEL, LEAD)


def valve(radius, spokes, color):
    """Enamel handwheel. The witness stripe and knob make its angle observable."""
    r = radius
    torus(r, 0, 0.079 * r, PAINT, color, 80, 12)
    drum(0.224 * r, -0.197 * r, 0.124 * r, PAINT, color, 36)
    drum(0.115 * r, 0.12 * r, 0.187 * r, BRUSH, SILVER, 6)
    for rot in radial(spokes):
        with tr(O, rot):
            rod([0, 0.148 * r, 0], [0, r, 0], (0.075 * r, 0.052 * r), PAINT, color, 10)
    with tr([0, r, 0]):
        drum(0.097 * r, -0.043 * r, 0.234 * r, BRUSH, LEAD, 20)
        drum(0.105 * r, 0.217 * r, 0.56 * r, FIBRE, "1c201f", 22)
        bolt([0, 0, 0.565 * r], r * 0.064)
    with tr(O, RZ(-pi / 2)):
        rod([0, r * 0.58, 0], [0, r * 0.81, 0], 0.073 * r, PAINT, CHALK, 16, caps=True)


def instrument():
    drum(0.138, -0.105, -0.022, PAINT, GRAPHITE, 64)
    drum(0.118, -0.022, 0.001, PAINT, "e6d9bb", 72)
    collar(0.139, -0.004, 0.022, 0.041, BRUSH, SILVER, 80)
    torus(0.127, 0.017, 0.007, CHROME, SILVER, 72)
    for i, angle in enumerate(np.linspace(-2.31, 2.31, 51)):
        with tr(O, RZ(-angle)):
            big = i % 5 == 0
            ink = VERMILION if i > 40 else GRAPHITE
            box(
                [0, 0.099 if big else 0.105, 0.002],
                [0.0024 if big else 0.0012, 0.019 if big else 0.008, 0.0009],
                PAINT,
                ink,
            )
        if i % 10 == 0:
            stamp([0.079 * sin(angle), 0.079 * cos(angle), 0.0025], str(i // 5), 0.016, GRAPHITE)
    stamp([0, -0.044, 0.002], "BAR", 0.013, LEAD)
    stamp([0, -0.064, 0.002], "EN 837", 0.007, LEAD)
    drum(0.013, 0.001, 0.012, ALLOY, GRAPHITE, 18)


def pointer():
    poly(
        [[-0.006, -0.022], [0.006, -0.022], [0.0007, 0.096], [-0.0007, 0.096]],
        0.004,
        0.002,
        PAINT,
        "94271e",
    )
    drum(0.009, 0.002, 0.009, BRUSH, SILVER, 16)


def pump(color, tag):
    """Horizontal motor and gearbox, bypass and manometer. Local +Z faces the operator."""
    casing([0, 0.086, 0], [1.68, 0.172, 1.033], PAINT, "706d61", 0.04, 0.008)
    for s in (-1, 1):
        box([0, 0.218, s * 0.349], [1.54, 0.092, 0.122], ALLOY, LEAD)
        for x in (-0.69, -0.39, 0.31, 0.69):
            with tr([x, 0.266, s * 0.349], RX(-pi / 2)):
                bolt(O, 0.026)
        for x in (-0.47, 0.38):
            with tr([x, 0.366, s * 0.222]):
                casing(O, [0.276, 0.216, 0.265], PAINT, color, 0.023, 0.009)
    with tr([0, 0.656, -0.041], RY(pi / 2)):
        drum(0.314, -0.665, 0.612, PAINT, color, 52)
        for rot in radial(32):
            with tr(O, rot):
                box([0, 0.325, -0.282], [0.013, 0.064, 0.651], PAINT, colorvar(color, 0.055))
        for z in (-0.645, 0.088, 0.578):
            collar(0.379, z, 0.072, 0.054, PAINT, color, 52)
            for rot in radial(12):
                bolt(rot @ V(0, 0.35, z + 0.027), 0.015, LEAD, 0)
        drum(0.226, -0.766, -0.639, GRILLE, LEAD, 40)
        drum(0.193, 0.61, 0.702, BRUSH, DURAL, 32)
    # Copper lines terminate in the pump body, both flange joints have gaskets.
    for sign in (-1, 1):
        path = [
            [sign * 0.486, 0.665, 0.19],
            [sign * 0.486, 0.822, 0.29],
            [sign * 0.465, 0.966, 0.322],
            [sign * 0.32, 0.966, 0.322],
            [0, 0.966, 0.322],
        ]
        tube(path, 0.062, PAINT, "89593c", 22, up=Z)
        with tr([sign * 0.261, 0.966, 0.322], RY(pi / 2)):
            for x in (-0.034, 0.006):
                drum(0.104, x, x + 0.028, ALLOY, LEAD, 34)
            drum(0.093, -0.006, 0.006, FIBRE, RUBBER, 32)
            for rot in radial(6):
                bolt(rot @ V(0, 0.086, 0.038), 0.012, BRONZE)
    with tr([0, 0.966, 0.321]):
        drum(0.125, -0.152, 0.055, PAINT, color, 36)
        drum(0.063, 0.045, 0.112, BRUSH, BRONZE, 24)
        drum(0.026, 0.11, 0.166, STEEL, SILVER, 16)
    rod([0.32, 0.972, 0.306], [0.32, 1.30, 0.306], 0.021, BRUSH, BRONZE, 16)
    # Spring-loaded pressure relief with a recessed outlet at the vent anchor.
    with tr(VENT, RX(-pi / 2)):
        drum(0.023, -0.176, -0.068, BRUSH, BRONZE, 18)
        drum(0.046, -0.139, -0.097, ALLOY, LEAD, 6)
        drum(0.036, -0.10, -0.034, BRUSH, BRONZE, 18)
        drum(0.019, -0.034, -0.025, PAINT, GRAPHITE, 16)
        collar(0.031, -0.018, 0.013, 0.036, STEEL, SILVER, 24)
    with tr(GAUGE):
        instrument()
    with tr([-0.454, 0.556, 0.304]):
        for x in (-0.148, 0.148):
            with tr([x, 0, 0]):
                drum(0.034, -0.12, -0.012, STEEL, LEAD, 16)
        casing(O, [0.395, 0.14, 0.026], BRUSH, "b7af92", 0.011, 0.003)
        bank(0.361, 0.105, 0.013, 0.008, 0)
        stamp([0, 0.019, 0.0134], tag, 0.044, GRAPHITE)
        stamp([0, -0.033, 0.0134], "FLOW  110 / 2", 0.013, GRAPHITE)


def selector():
    """Fixed detents on the panel with a spindle seated at the rotation centre."""
    drum(0.147, -0.002, 0.007, BRUSH, LEAD, 64)
    drum(0.139, 0.007, 0.012, PAINT, "242427", 64)
    collar(0.146, 0.009, 0.006, 0.008, BRUSH, SILVER, 64)
    for angle, mark in [(0, "I"), (-55, "O")]:
        with tr(O, RZ(radians(angle))):
            box([0, 0.099, 0.0126], [0.006, 0.022, 0.0012], PAINT, CHALK)
            stamp([0, 0.123, 0.0128], mark, 0.016, CHALK)
    for sign in (-1, 1):
        bolt([sign * 0.086, -0.086, 0.012], 0.009, LEAD)
    drum(0.072, 0.011, 0.021, FIBRE, RUBBER, 42)
    drum(0.045, 0.018, 0.037, BRUSH, BRONZE, 32)


def lever(color):
    """Ribbed moulded grip, with ivory inlay and a round locking button."""
    drum(0.064, -0.008, 0.012, PAINT, color, 48)
    casing([0, 0.004, 0.029], [0.048, 0.182, 0.056], FIBRE, color, 0.015, 0.008)
    casing([0, 0.051, 0.056], [0.012, 0.059, 0.004], PAINT, CHALK, 0.002, 0.001)
    for sign in (-1, 1):
        for i in range(6):
            box([sign * 0.024, -0.062 + i * 0.01, 0.029], [0.003, 0.005, 0.033], FIBRE, LEAD)
    drum(0.013, 0.057, 0.061, BRUSH, SILVER, 20)
    box([0, 0, 0.0613], [0.016, 0.002, 0.0008], PAINT, GRAPHITE)


def pilot(color):
    """Panel lamp with a locking nut, milled bezel and concentric lens ridges."""
    drum(0.056, -0.004, 0.012, ALLOY, LEAD, 10)
    drum(0.049, 0.012, 0.026, BRUSH, SILVER, 44)
    collar(0.047, 0.024, 0.009, 0.014, STEEL, GRAPHITE, 40)
    drum(0.038, 0.024, 0.039, LIGHT, color, 48)
    for r in (0.012, 0.023, 0.032):
        torus(r, 0.039, 0.0016, LIGHT, color, 40, 6)


def trunk(color, tag):
    """Ribbed field case, two over-centre latches, recessed handle and stacking feet."""
    for x in (-0.271, 0.271):
        box([x, 0.018, 0], [0.093, 0.036, 0.395], FIBRE, RUBBER)
    for y, h in ((0.179, 0.288), (0.382, 0.107)):
        casing([0, y, 0], [0.718, h, 0.437], PAINT, color, 0.022, 0.009)
        for x in (-0.242, 0.242):
            for z in (-0.22, 0.22):
                casing([x, y, z], [0.045, h * 0.91, 0.014], PAINT, color, 0.009, 0.003)
    box([0, 0.326, 0], [0.722, 0.013, 0.445], FIBRE, RUBBER)
    for x in (-0.236, 0.236):
        with tr([x, 0.321, 0.232]):
            casing(O, [0.072, 0.106, 0.019], BRUSH, SILVER, 0.008, 0.003)
            box([0, 0.004, 0.014], [0.048, 0.057, 0.015], STEEL, LEAD)
            fixes(0.046, 0.082, 0.011, 0.005)
    with tr([0, 0.187, 0.224]):
        for x in (-0.108, 0.108):
            casing([x, 0, 0], [0.066, 0.084, 0.013], BRUSH, LEAD, 0.007, 0.003)
            rod([x, 0, 0], [x, 0, 0.041], 0.011, STEEL, SILVER, 12)
        rod([-0.108, 0, 0.041], [0.108, 0, 0.041], 0.019, FIBRE, RUBBER, 16, caps=True)
    stamp([0, 0.373, 0.22], tag, 0.033, CHALK)
