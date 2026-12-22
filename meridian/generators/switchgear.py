"""Rotary industrial controls. Geometry at the origin faces local +Z.

The fixed selector, handle and lens retain the placement and travel of the
first-generation switch. The contact is the crown of the lower right screw.
"""

from .fittings import *


def selector():
    # Separate fibre seal, spun metal rim, painted dial, and locking ferrule.
    cap(0.148, -0.002, 0.003, GUM, "181b19", 0.0011, 88)
    turn(
        [
            (0.132, 0.002),
            (0.145, 0.002),
            (0.146, 0.004),
            (0.146, 0.009),
            (0.145, 0.011),
            (0.142, 0.013),
            (0.139, 0.013),
            (0.138, 0.012),
            (0.136, 0.008),
            (0.132, 0.008),
        ],
        ZINC,
        TIN,
        96,
    )
    torus(0.144, 0.0114, 0.00068, STEELWORK, GUN, 88, 6)
    cap(0.139, 0.004, 0.01165, FASCIA, "242829", 0.0014, 96)
    torus(0.1368, 0.01169, 0.00061, BRASS, "9a8562", 88)
    torus(0.132, 0.01161, 0.00045, ENAMEL, "716f60", 88)
    for angle, mark in ((0, "I"), (-55, "O")):
        with tr(O, RZ(radians(angle))):
            # Inset ivory position tablets, with stamped symbols.
            shell([0, 0.117, 0.0121], [0.031, 0.028, 0.0014], 0.0058, 0.00043, DIAL, IVORY, 3)
            stamp([0, 0.117, 0.01306], mark, 0.0212, "1e2221", 0.81)
            poly([[-0.006, 0.101], [0.006, 0.101], [0, 0.093]], 0.01247, 0.00062, DIAL, IVORY)
    for i in range(1, 11):
        with tr(O, RZ(radians(-5 * i))):
            if 1 < i < 10:
                box([0, 0.106, 0.01189], [0.0014, 0.0042, 0.00039], DIAL, "d4c6a9")
    for x in (-1, 1):
        for y in (-1, 1):
            # The I/O quadrants stay legible. The two lower screws are wired terminals.
            if y > 0:
                screw([x * 0.112, 0.039, 0.01167], 0.0053)
                continue
            with tr([x * 0.086, -0.086, 0]):
                cap(0.016, 0.0113, 0.01272, GUM, RUBBER, 0.00045, 22)
                washer(0.0143, 0.006, 0.0126, 0.0145, BRASS, "9c7240", 22)
                torus(0.0134, 0.0143, 0.00056, STEELWORK, IRON, 22)
                screw([0, 0, 0.01445], 0.00948, "c2aa81", material=BRASS)
    # Detent ring behind a floating moving part, with visible axial clearance.
    turn(
        [
            (0.026, 0.011),
            (0.076, 0.011),
            (0.079, 0.012),
            (0.079, 0.014),
            (0.074, 0.016),
            (0.068, 0.016),
            (0.065, 0.017),
            (0.063, 0.021),
            (0.061, 0.022),
            (0.028, 0.022),
        ],
        GUM,
        "222423",
        72,
    )
    torus(0.073, 0.0159, 0.00146, ZINC, TIN, 76, 8)
    washer(0.056, 0.026, 0.018, 0.02225, BRASS, "997d54", 56, 0.0012)
    drum(0.029, 0.01, 0.037, STEELWORK, NICKEL, 40)
    stamp([0, -0.099, 0.01194], "AC  3", 0.0102, "c0b59b")
    stamp([0, -0.114, 0.01194], "6 3 A", 0.0094, "b1a78e")
    for t in (108, 121, 134, 147, 160, 173, 186, 199, 212, 225, 238, 251):
        with tr(O, RZ(radians(t))):
            box([0, 0.128, 0.01195], [0.0011, 0.005, 0.00048], DIAL, "7c7769")


def grip(color):
    # A two-part mould, rounded across X and Z and waisted along Y.
    # Sections give Y, half width, and depth of the crown.
    sections = [
        (-0.088, 0.011, 0.036),
        (-0.0876, 0.017, 0.041),
        (-0.086, 0.021, 0.046),
        (-0.083, 0.024, 0.051),
        (-0.078, 0.026, 0.053),
        (-0.07, 0.026, 0.054),
        (-0.041, 0.023, 0.056),
        (-0.019, 0.023, 0.058),
        (-0.008, 0.026, 0.059),
        (0.003, 0.027, 0.059),
        (0.016, 0.026, 0.058),
        (0.033, 0.023, 0.056),
        (0.057, 0.021, 0.055),
        (0.077, 0.021, 0.054),
        (0.086, 0.021, 0.0526),
        (0.091, 0.019, 0.049),
        (0.094, 0.016, 0.045),
        (0.0955, 0.011, 0.04),
    ]
    loops = []
    for y, r, h in sections:
        foot = 0.007 - 0.009 * smoothstep01((0.081 - abs(y)) / 0.024)
        half = (h - foot) * 0.5
        a, _ = rounded_loop(r * 2, h - foot, min(0.0098, r * 0.81), 6)
        loops.append(coord(a[:, 0], y, foot + half - a[:, 1]))
    rows = np.asarray(loops)
    # Periodic central differences at the mould's seam.
    normals = unit(np.cross(np.roll(rows, -1, 1) - np.roll(rows, 1, 1), np.gradient(rows, axis=0)))
    grid(
        np.concatenate([rows, rows[:, :1]], axis=1),
        PHENOLIC,
        color,
        n=np.concatenate([normals, normals[:, :1]], axis=1),
    )
    for idx, side in ((0, -1), (-1, 1)):
        with tr(Y * sections[idx][0], RX(-side * pi / 2)):
            poly(rows[idx][:, [0, 2]] * [1, -side], 0, 0, PHENOLIC, color)
    # Short rounded flutes, moulded into the thumb grip.
    for i in range(6):
        y = -0.069 + i * 0.0087
        r = np.interp(y, *np.asarray(sections)[:, :2].T)
        for side in (-1, 1):
            with tr([side * (r - 0.00073), y, 0.0294], RY(side * pi * 0.5)):
                shell(
                    O,
                    [0.035 - 0.00035 * i, 0.0039, 0.0038],
                    0.0018,
                    0.00164,
                    PHENOLIC,
                    tint(color, 0.828),
                    3,
                )


def smoothstep01(t):
    x = min(1.0, max(0.0, t))
    return x * x * (3 - 2 * x)


def lever(color):
    # Back of the rotating switch clears the flat index plate by 4 mm.
    turn(
        [
            (0.022, -0.007),
            (0.057, -0.007),
            (0.061, -0.005),
            (0.063, -0.002),
            (0.063, 0.003),
            (0.061, 0.006),
            (0.057, 0.009),
            (0.054, 0.01),
            (0.043, 0.014),
            (0.034, 0.016),
            (0.021, 0.017),
            (0, 0.017),
        ],
        PHENOLIC,
        tint(color, 0.78),
        72,
    )
    torus(0.0623, 0.0008, 0.00103, PHENOLIC, tint(color, 0.68), 72)
    grip(color)
    # Cast-in pointer, sloped with the top surface.
    with tr([0, 0.0521, 0.05562], RX(-0.066)):
        shell(O, [0.0106, 0.057, 0.0035], 0.0042, 0.0014, PHENOLIC, tint(color, 0.49), 4)
        shell([0, 0.0001, 0.00164], [0.0074, 0.054, 0.00154], 0.0023, 0.00042, DIAL, "ebdbb5", 4)
    drum(0.013, 0.0571, 0.05985, PHENOLIC, tint(color, 0.52), 40)
    washer(0.0117, 0.0086, 0.0596, 0.06077, STEELWORK, GUN, 40)
    screw([0, 0, 0.05965], 0.00843, "c7bfad", radians(22))
    with tr([0, -0.053, 0.05541], RX(0.071)):
        # Recessed inspection mark at the bottom of the handle.
        torus(0.0088, 0, 0.00057, PHENOLIC, tint(color, 0.7), 30)
        stamp([0, 0, 0.00073], "M", 0.0083, tint(color, 0.53), 0.91)


def pilot(color):
    # A locking nut behind a knurled chrome rim and a fluted amber lens.
    cap(0.057, -0.004, 0.0035, GUM, "17191a", 0.00076, 52)
    hexhead(0.055, 0.002, 0.009, ZINC, "887f71", pi / 6)
    cap(0.048, 0.008, 0.018, STEELWORK, GUN, 0.001, 54)
    washer(0.047, 0.036, 0.016, 0.029, ZINC, "c4bb9b", 64, 0.0015)
    for t in radial(76):
        with tr(O, t):
            rod([0, 0.04694, 0.0182], [0, 0.04694, 0.0266], 0.000898, STEELWORK, TIN, 5)
    torus(0.041, 0.029, 0.00133, ZINC, "b5ac99", 64, 8)
    torus(0.0375, 0.029, 0.00144, GUM, RUBBER, 64, 7)
    profile = [(0.0368, 0.026), (0.0367, 0.031), (0.035, 0.034)]
    for i in range(9):
        r = 0.034 - i * 0.0037
        z = 0.039 - 0.0048 * (r / 0.034) ** 2
        profile.extend([(r, z - 0.00092), (r - 0.0008, z), (r - 0.00255, z + 0.00013)])
    profile.extend([(0.001, 0.039), (0, 0.039)])
    turn(profile, PRISM, color, 80)


def fascia(size, surface, color, screws, ink, labels, shape):
    """Thin metal front with raised legend strips. The attachment plane stays at +d/2."""
    w, h, d = size
    lip = min(w, h) * 0.019
    front = d * 0.5
    stock = material(surface)
    shell(O, size, lip, min(0.002, lip * 0.55, d * 0.25), stock, color)
    if screws:
        for x in (-1, 1):
            for y in (-1, 0, 1):
                screw([x * (w / 2 - 0.022), y * (h / 2 - 0.023), front], 0.0078)
    for mark in labels:
        x, y = mark["at"]
        height = mark["height"]
        plate_width = height * mark["aspect"] * (len(mark["text"]) + 0.1)
        if (
            height < 0.024
            or plate_width < 0.089
            or abs(x) + plate_width / 2 + 0.033 > w / 2
            or abs(y) + height * 0.85 > h / 2
        ):
            stamp([x, y, front + 0.00025], mark["text"], height, mark["color"] or ink, mark["aspect"])
            continue
        with tr([x, y, front]):
            # Dark upper ID bar, pale removable phenolic equipment strips.
            field = "cdbf9e" if len(mark["text"]) < 10 else "252520"
            legends = "2b251e" if len(mark["text"]) < 10 else ink
            nameplate(
                O,
                plate_width + 0.05,
                height * 1.23,
                field,
                mark["text"],
                height * 0.82,
                mark["color"] or legends,
                pitch=mark["aspect"],
            )
    for x in (-w / 2 + 0.008, w / 2 - 0.008):
        rod(
            [x, -h / 2 + 0.041, front - 0.0008],
            [x, h / 2 - 0.041, front - 0.0008],
            0.0021,
            stock,
            tint(color, 1.31),
            10,
            caps=True,
        )


def cabinet(size, surface, color):
    """Folded steel cabinet with a gasketed front and a plinth within the nominal dimensions."""
    w, h, d = size
    face = d * 0.5
    stock = material(surface)
    plinth = min(0.116, h * 0.101)
    # Back pan, toe kick, lid and dust seal around the full perimeter.
    shell([0, plinth / 2, -0.024], [w - 0.009, h - plinth - 0.036, d - 0.048], 0.024, 0.007, stock, color)
    shell([0, (h - 0.022) * 0.5, -0.009], [w, 0.022, d - 0.018], 0.009, 0.003, stock, color)
    box([0, -(h - plinth) * 0.5, 0], [w - 0.074, plinth, d - 0.074], CAST, "303331", step=0.39)
    box([0, -0.5 * h + plinth, 0.001], [w - 0.006, 0.041, d - 0.017], CAST, "4a4b41", step=0.35)
    shell(
        [0, plinth / 2, face - 0.043], [w - 0.022, h - plinth - 0.042, 0.014], 0.014, 0.003, GUM, "181614"
    )
    shell(
        [0, plinth / 2, face - 0.018],
        [w - 0.031, h - plinth - 0.052, 0.036],
        0.015,
        0.007,
        stock,
        tint(color, 1.04),
    )
    for sign in (-1, 1):
        for y in (-0.43 * h, 0.475 * h):
            screw([sign * (w * 0.5 - 0.056), y + plinth * 0.27 if y < 0 else y - 0.025, face], 0.008)
        for t in (0.16, 0.5, 0.84):
            y = (t - 0.5) * (h - plinth) + 0.5 * plinth
            with tr([sign * (w / 2 - 0.039), y, face]):
                if sign < 0:
                    shell([0, 0, 0.002], [0.045, 0.159, 0.007], 0.004, 0.002, stock, tint(color, 0.73), 3)
                    for k in (-1, 1):
                        screw([0.008, k * 0.051, 0.006], 0.0066, NICKEL)
                        rod(
                            [-0.02, k * 0.036, 0.005],
                            [-0.02, k * 0.077, 0.005],
                            0.011,
                            STEELWORK,
                            "8a816d",
                            15,
                            caps=True,
                        )
                    rod([-0.02, -0.037, 0.005], [-0.02, 0.037, 0.005], 0.0114, CAST, color, 15, caps=True)
                else:
                    cap(0.022, -0.002, 0.005, GUM, OAKUM, 0.0015, 28)
                    cap(0.019, 0.004, 0.012, ZINC, NICKEL, 0.002, 28)
                    drum(0.011, 0.011, 0.013, BRASS, YELLOW, 24)
                    box([0, 0, 0.0134], [0.012, 0.002, 0.001], GUM, OAKUM)
        # Pressed strengthening ribs on the side panels.
        with tr([sign * (w * 0.5 - 0.0045), 0.5 * plinth, -0.029], RY(sign * pi / 2)):
            for x in (-0.21 * d, 0.21 * d):
                shell([x, 0, 0], [0.052, h * 0.731, 0.008], 0.022, 0.003, stock, color, 3)
            for x in (-0.343 * d, 0.343 * d):
                for y in (-0.364 * h, 0.364 * h):
                    screw([x, y, 0.0001], 0.007, NICKEL)
    # Inspection seal on the service strip under the switchboard.
    with tr([-0.209 * w, -0.127 * h, face]):
        nameplate(
            O,
            min(w * 0.343, 0.398),
            0.067,
            "211f1a",
            "ISOLATE BEFORE SERVICE",
            min(0.018, w * 0.016),
            IVORY,
        )
    with tr([0.293 * w, -0.126 * h, face]):
        shell([0, 0, 0.0007], [0.137, 0.116, 0.002], 0.004, 0.00085, DIAL, "d0b160", 3)
        poly([[-0.056, -0.045], [0.056, -0.045], [0, 0.049]], 0.0021, 0, ENAMEL, "1e1e17")
        poly([[-0.047, -0.04], [0.047, -0.04], [0, 0.039]], 0.0023, 0, DIAL, "e3b342")
        poly(
            [
                [-0.004, 0.021],
                [0.007, 0.021],
                [-0.004, -0.002],
                [0.01, -0.002],
                [-0.008, -0.034],
                [-0.002, -0.009],
                [-0.016, -0.009],
            ],
            0.0025,
            0,
            ENAMEL,
            "171812",
        )


def louver(size, color):
    """Backed louvered grille with pressed folds and a dark insect screen."""
    w, h, d = size
    shell(O, [w, h, d], 0.011, min(0.003, d * 0.227), CAST, "535b53", 3)
    with tr(Z * (d * 0.5)):
        box([0, 0, 0.0005], [w - 0.029, h - 0.029, 0.002], GRILLE, color)
        for x in (-w * 0.249, 0, w * 0.249):
            box([x, 0, 0.005], [0.016, h - 0.025, 0.01], CAST, IRON)
        n = max(3, round((h - 0.043) / 0.035))
        pitch = (h - 0.043) / n
        for i in range(n):
            y = (i - 0.5 * (n - 1)) * pitch
            with tr([0, y, 0.014], RX(-0.61)):
                shell(O, [w - 0.032, pitch * 0.9, 0.005], 0.004, 0.0018, CAST, tint(color, 1.37), 2)
                box([0, -pitch * 0.46, -0.002], [w - 0.033, 0.003, 0.008], STEELWORK, "686252")
        for x in (-1, 1):
            for y in (-1, 1):
                screw([x * (w / 2 - 0.009), y * (h / 2 - 0.011), 0], 0.0046)
