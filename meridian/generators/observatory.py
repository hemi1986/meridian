"""Crew-side observation bay. Dimensions in metres, the pressure wall faces +Z."""

from .hardware import *

MINT = "8bc8bf"
IVORY = "d9dbd5"
LINER = "37434f"
DARK = "141d24"


def outline(w, h, r, n=12):
    paths = []
    for i, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        arc = arc2d(a * (w * 0.5 - r), b * (h * 0.5 - r), r, r, i * pi / 2, (i + 1) * pi / 2, n + 1)
        paths.extend(arc)
        end = arc[-1]
        other = end * ([-1, 1] if not i % 2 else [1, -1])
        paths.extend(np.linspace(end, other, 13)[1:-1])
    return np.asarray(paths + [paths[0]])


def surround(w, h, r, profile, m, color):
    rings = []
    for grow, z in profile:
        pts = outline(w + 2 * grow, h + 2 * grow, r + grow)
        rings.append(np.c_[pts, np.full(len(pts), z)])
    for lo, hi in zip(rings, rings[1:]):
        p = np.array([lo, hi])
        uv = np.zeros((2, len(lo), 2))
        uv[:, :, 0] = np.r_[0, np.cumsum(np.linalg.norm(np.diff(lo, axis=0), axis=1))]
        uv[1, :, 1] = np.linalg.norm(lo[0] - hi[0])
        grid(p, m, color, uv=uv, flip=True)


def grab(x, y, z, h, c):
    for q in (-1, 1):
        j = y + q * h * 0.5
        with tr([x, j, z]):
            casing(O, [0.058, 0.069, 0.023], BRUSH, DURAL, 0.009, 0.004)
            for s in (-1, 1):
                bolt([s * 0.019, 0, 0.011], 0.0042, SILVER)
            drum(0.017, 0.013, 0.065, CHROME, COLD, 18)
            drum(0.022, 0.035, 0.055, ALLOY, LEAD, 18)
            ball([0, 0, 0.084], 0.019, ALLOY, SILVER, 16)
    for length, r, m, col in [
        (h, 0.0168, STEEL, COLD),
        (h - 0.068, 0.0191, PAINT, c),
        (h - 0.081, 0.01935, PAINT, c),
    ]:
        rod([x, y - length * 0.5, z + 0.084], [x, y + length * 0.5, z + 0.084], r, m, col, 16, caps=True)
    for q in (-1, 1):
        y1 = y + q * (h * 0.5 - 0.043)
        for off in [0, 0.006, 0.012]:
            rod(
                [x, y1 - q * off, z + 0.084],
                [x, y1 - q * (off + 0.0026), z + 0.084],
                0.0198,
                ALLOY,
                LEAD,
                16,
            )


def illuminated_strip(x, y, z, length, cold=False):
    with tr([x, y, z]):
        casing(O, [0.08, length, 0.048], BRUSH, LEAD, 0.016, 0.004)
        casing(Z * 0.027, [0.066, length - 0.027, 0.019], PAINT, RUBBER, 0.011, 0.003)
        for j in (-1, 1):
            casing(
                [0, j * (length * 0.5 - 0.037), 0.049], [0.074, 0.036, 0.031], ALLOY, SILVER, 0.005, 0.003
            )
            bolt([0, j * (length * 0.5 - 0.037), 0.065], 0.0046)
        col = "bbcddd" if cold else "e1cba8"
        casing(Z * 0.047, [0.045, length - 0.109, 0.018], LIGHT, col, 0.005, 0.006)
        for s in (-1, 1):
            rod(
                [s * 0.027, -length * 0.5 + 0.035, 0.057],
                [s * 0.027, length * 0.5 - 0.035, 0.057],
                0.0034,
                CHROME,
                COLD,
                10,
            )


def services(sign, dx, h, code, accent):
    # Asymmetric workstation, emergency isolation and service connectors.
    with tr([dx * sign, 0, 0]):
        paint = IVORY if sign > 0 else "bbc6c5"
        casing([0, 0, -0.104], [0.55, h + 0.65, 0.23], PAINT, LINER, 0.06, 0.009)
        casing([0, 0, 0.01], [0.525, h + 0.53, 0.045], PAINT, paint, 0.047, 0.008)
        for xx in (-0.221, 0.221):
            for y in np.linspace(-0.68, 0.68, 8):
                bolt([xx, y, 0.034], 0.0054, DURAL)
        lampx = -sign * 0.183
        illuminated_strip(lampx, 0.201, 0.034, 0.756, sign > 0)
        casing([sign * 0.031, 0.069, 0.045], [0.302, 1.165, 0.035], PAINT, GRAPHITE, 0.026, 0.006)
        x = 0.027 * sign
        for j in (1, -1):
            shelf = 0.072 + j * 0.284
            casing(
                [x, shelf, 0.065],
                [0.284, 0.55, 0.044],
                PAINT,
                "d6d8d2" if sign == 1 else "abb9bc",
                0.024,
                0.008,
            )
            with tr([x, shelf, 0.088]):
                bank(0.241, 0.492, 0, 0.0048)
        if sign == 1:
            stamp([x, 0.494, 0.0884], code, 0.104, "2b424c", 0.68)
            box([x, 0.418, 0.0883], [0.209, 0.013, 0.001], PAINT, accent)
            stamp([x, 0.386, 0.089], "OBSERVATION", 0.019, LEAD)
            vent([x, 0.248, 0.086], 0.197, 0.111)
            casing([x, 0.136, 0.098], [0.109, 0.023, 0.021], ALLOY, GRAPHITE, 0.005, 0.002)
            for i in range(4):
                box(
                    [x - 0.037 + i * 0.024, 0.136, 0.11],
                    [0.012, 0.008, 0.003],
                    LIGHT,
                    "67d6cf" if i < 3 else "ec8a39",
                )
            grab(x, -0.23, 0.09, 0.346, accent)
        else:
            grab(x, 0.387, 0.09, 0.31, "f4aa3b")
            stamp([x, 0.154, 0.089], "SHUTTER", 0.022, GRAPHITE)
            grab(x + 0.201, 0.136, 0.077, 0.485, accent)
            casing([x, -0.158, 0.093], [0.188, 0.293, 0.038], BRUSH, GRAPHITE, 0.015, 0.004)
            for i in range(4):
                y = 0.019 - 0.055 * (i + 1)
                stamp([x - 0.04, y, 0.114], ["PWR", "FAN", "BUS", "INT"][i], 0.016, CHALK)
                for k in range(2):
                    u = x + 0.015 + k * 0.043
                    with tr([u, y, 0.113]):
                        drum(0.015, 0.0, 0.005, ALLOY, SILVER, 12)
                        drum(0.011, 0.005, 0.011, PAINT, RUBBER, 18)
                        drum(
                            0.0078,
                            0.011,
                            0.014,
                            LIGHT if i != 1 else PAINT,
                            "e08d47" if i == 3 else "658b7f",
                            14,
                        )
            stamp([x, -0.26, 0.114], "CHANNEL  B", 0.013, CHALK)
        for k in range(3):
            u = x + (k - 1) * 0.072
            with tr([u, -0.415, 0.086]):
                drum(0.031, 0, 0.012, STEEL, DURAL, 6)
                drum(0.024, 0.012, 0.038, BRUSH, SILVER, 16)
                drum(0.018, 0.038, 0.051, FIBRE, RUBBER, 12)
                for j in range(4):
                    drum(0.022, 0.014 + j * 0.006, 0.017 + j * 0.006, CHROME, LEAD, 16)
                rope(
                    [
                        Z * 0.052,
                        Z * 0.095,
                        [-sign * 0.034, -0.072, 0.155],
                        [-sign * 0.109, -0.14, 0.168],
                        [-sign * 0.185, -0.33, 0.128],
                        [-sign * 0.168, -0.56, 0.114],
                    ],
                    0.0102,
                    FIBRE,
                    [RUBBER, DURAL, "af6224"][k],
                    10,
                    5,
                    up=X,
                )
        for j in (-1, 1):
            for i in range(3):
                r = 0.0057 + i * 0.00058
                x0 = sign * (0.253 + i * 0.015)
                rope(
                    [
                        [x0 - 0.1 * sign, 0.94 * j, 0.075],
                        [x0, 0.80 * j, 0.087],
                        [x0, 0.56 * j, 0.107],
                        [x0, 0.16 * j, 0.128],
                        [x0, 0, 0.115],
                    ],
                    r,
                    FIBRE,
                    [DURAL, LEAD, "946e38"][i],
                    9,
                    5,
                    up=Z,
                )


def observation(width=1.44, height=1.21, corner=0.325, accent="338c8a", bay="07"):
    w, h, r = width, height, corner
    # Outer wall around the pressure opening. Rounded quadrants fill the
    # rectangular panel corners without placing any polygon across the glass.
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        arc = arc2d(
            sx * (w / 2 - r), sy * (h / 2 - r), r + 0.112, r + 0.112, i * pi / 2, (i + 1) * pi / 2, 18
        )
        poly(np.vstack([arc, [sx * (w / 2 + 0.112), sy * (h / 2 + 0.112)]]), -0.075, 0.151, ALLOY, DURAL)
    for s in (-1, 1):
        box([s * (w * 0.5 + 0.786), 0, -0.154], [1.348, h + 0.232, 0.16], PAINT, COLD, step=0.11)
        box([0, s * (h * 0.5 + 0.61), -0.154], [w + 2.91, 0.998, 0.16], PAINT, IVORY, step=0.112)
    surround(
        w,
        h,
        r,
        [
            (0.145, -0.25),
            (0.066, -0.254),
            (0.023, -0.221),
            (0.0, -0.184),
            (0.0, -0.128),
            (0.009, -0.119),
            (0.009, -0.052),
            (0.028, -0.02),
            (0.109, -0.02),
            (0.145, -0.082),
        ],
        ALLOY,
        LINER,
    )
    surround(
        w, h, r, [(0.002, -0.166), (-0.004, -0.163), (-0.005, -0.148), (0.002, -0.144)], FIBRE, "11181e"
    )
    surround(
        w, h, r, [(0.012, -0.121), (0.003, -0.113), (0.003, -0.098), (0.016, -0.087)], CHROME, "8b979f"
    )
    surround(
        w,
        h,
        r,
        [
            (0.018, -0.044),
            (0.021, -0.025),
            (0.044, -0.010),
            (0.057, 0.003),
            (0.06, 0.021),
            (0.076, 0.033),
            (0.142, 0.033),
            (0.155, 0.018),
            (0.155, -0.097),
        ],
        PAINT,
        IVORY,
    )
    surround(
        w,
        h,
        r,
        [(0.154, -0.058), (0.154, 0.017), (0.162, 0.022), (0.18, 0.022), (0.184, 0.015), (0.184, -0.081)],
        BRUSH,
        DURAL,
    )
    surround(
        w,
        h,
        r,
        [
            (0.182, -0.038),
            (0.201, -0.016),
            (0.207, 0.003),
            (0.245, 0.004),
            (0.252, -0.025),
            (0.252, -0.110),
        ],
        ALLOY,
        GRAPHITE,
    )
    # Pressure seals and the retainer stripe.
    for grow, z, d, m, col in [
        (0.024, -0.027, 0.0075, FIBRE, RUBBER),
        (0.046, -0.005, 0.0036, CHROME, SILVER),
        (0.077, 0.032, 0.0037, PAINT, accent),
        (0.149, 0.027, 0.004, ALLOY, LEAD),
        (0.190, 0.018, 0.0067, FIBRE, CARBON),
    ]:
        path = outline(w + 2 * grow, h + 2 * grow, r + grow)
        tube(np.c_[path, np.full(len(path), z)], d, m, col, 8, up=Z)
    for i, (x, y) in enumerate(outline(w + 0.225, h + 0.225, r + 0.1125, 6)[:-1]):
        if i % 2 == 0:
            bolt([x, y, 0.033], 0.0084, SILVER)
        else:
            with tr([x, y, 0.033]):
                drum(0.009, -0.001, 0.0014, BRUSH, LEAD, 12)
                drum(0.006, 0.0014, 0.0026, STEEL, CHALK, 12)
                with tr(O, RZ(rr(0, pi))):
                    box([0, 0, 0.0028], [0.008, 0.0012, 0.0007], PAINT, LEAD)
    for s in (-1, 1):
        services(s, w * 0.5 + 0.477, h, bay, accent)
        y = s * (h * 0.5 + 0.275)
        casing([0, y, -0.011], [w + 0.39, 0.129, 0.135], PAINT, CHALK, 0.04, 0.008)
        box([0, y, 0.058], [w + 0.116, 0.074, 0.013], GRILLE, DARK)
        for k in np.linspace(-w * 0.5, w * 0.5, 26):
            with tr([k, y, 0.07], RZ(0.18)):
                box(O, [0.006, 0.078, 0.009], BRUSH, DURAL)
        # Electrical and gas feeds hugging the upper pressure frame.
        path = [
            [s * (w * 0.5 + 0.28), h / 2 - 0.40, 0.17],
            [s * (w * 0.5 + 0.255), h / 2 - 0.2, 0.16],
            [s * (w * 0.5 + 0.213), h / 2 + 0.014, 0.14],
            [s * (w * 0.5 + 0.08), h / 2 + 0.164, 0.124],
            [s * (w * 0.5 - 0.155), h / 2 + 0.223, 0.105],
            [s * 0.08, h / 2 + 0.224, 0.108],
        ]
        trunk(path, 0.008, 3, True)
        with tr([s * (w * 0.5 + 0.103), -0.044, 0.04]):
            casing([0, 0, 0], [0.081, 0.193, 0.046], ALLOY, LEAD, 0.02, 0.005)
            bank(0.056, 0.145, 0.025, 0.0047)
            rod([0, -0.072, 0.041], [0, 0.072, 0.041], 0.024, STEEL, SILVER, 12, caps=True)
            for y1 in (-0.059, 0, 0.059):
                rod([0, y1 - 0.011, 0.041], [0, y1 + 0.011, 0.041], 0.028, PAINT, COLD, 16, caps=True)
    for k in (-1, 1):
        grab(k * (w * 0.5 - 0.2), -h * 0.5 - 0.135, 0.046, 0.135, "e8a441")
    # Backside mounting rails, visible from a neighbouring observation bay.
    for s in (-1, 1):
        for y in (-0.36, 0.0, 0.36):
            box([s * (w * 0.5 + 0.313), y, -0.283], [0.35, 0.063, 0.084], ALLOY, DURAL)
        box([s * (w * 0.5 + 0.417), 0, -0.348], [0.111, h + 0.48, 0.088], TILE, COLD)


def display(pos, ang, accent):
    # Ball-jointed flight repeater with a metal sunshade, bezel and a recessed
    # attitude ladder. The instrument face is physical luminous geometry.
    with tr(pos, RY(ang)):
        drum(0.043, -0.10, -0.024, STEEL, DURAL, 18)
        with tr(O, RX(-0.196)):
            casing(O, [0.34, 0.227, 0.063], ALLOY, LINER, 0.019, 0.0065)
            casing(Z * 0.028, [0.332, 0.22, 0.027], PAINT, DARK, 0.017, 0.005)
            casing([0.0, 0.01, 0.041], [0.289, 0.16, 0.009], BRUSH, GRAPHITE, 0.011, 0.002)
            casing([0.0, 0.01, 0.046], [0.277, 0.149, 0.0035], GLASS, "1a3043", 0.006, 0.001)
            with tr([-0.048, 0.011, 0.049]):
                for j in range(3):
                    torus(0.022 + j * 0.012, 0, 0.00055, METER, "62899a", 48, 4)
                for j in range(36):
                    with tr(O, RZ(tau * j / 36)):
                        box([0, 0.051, 0], [0.00075, 0.008 if j % 3 == 0 else 0.003, 0.0005], METER, GLINT)
                with tr(O, RZ(0.367)):
                    box(O, [0.078, 0.0011, 0.001], LIGHT, "6cbaca")
                    for i in [-3, -2, -1, 1, 2, 3]:
                        box(
                            [0, i * 0.009, 0],
                            [0.032 if abs(i) == 2 else 0.014, 0.00084, 0.001],
                            METER,
                            MINT,
                        )
                box([0.012, 0.017, 0.0014], [0.004, 0.004, 0.001], LIGHT, "da8b38")
            for j in range(8):
                y = 0.066 - 0.0156 * j
                lampcolor = "99cddb" if j < 6 else "ee922c"
                box([0.066, y, 0.049], [0.092, 0.001, 0.0008], METER, "46777e")
                for i in range(5):
                    box(
                        [0.023 + i * 0.017, y - 0.005, 0.049],
                        [0.011, 0.003, 0.001],
                        METER,
                        lampcolor if (i + j * 3) % 7 > 2 else "23373d",
                    )
            for i in range(6):
                x = -0.104 + i * 0.0413
                casing(
                    [x, -0.086, 0.045],
                    [0.029, 0.016, 0.009],
                    PAINT,
                    LEAD if i != 5 else accent,
                    0.003,
                    0.001,
                )
                box([x, -0.086, 0.05], [0.014, 0.0019, 0.001], METER, COLD)
            for y in [-0.091, 0.092]:
                for s in (-1, 1):
                    bolt([0.15 * s, y, 0.043], 0.0039)
            for j in range(5):
                box([-0.154, 0.06 - 0.024 * j, 0.05], [0.008, 0.011, 0.014], PAINT, LINER)
            box([0, 0.108, 0.055], [0.31, 0.004, 0.044], ALLOY, GRAPHITE)
            for s in (-1, 1):
                box([s * 0.155, 0.041, 0.052], [0.003, 0.133, 0.037], ALLOY, GRAPHITE)
            for s in [-1, 1]:
                with tr([s * 0.136, -0.086, 0.041]):
                    drum(0.011, 0, 0.012, BRUSH, COLD, 14)
                    drum(0.0087, 0.012, 0.019, FIBRE, GRAPHITE, 14)
                    box([0, 0.004, 0.0194], [0.001, 0.006, 0.001], PAINT, SHELL)


def buttons(w, accent):
    casing(O, [w, 0.125, 0.014], BRUSH, LEAD, 0.014, 0.003)
    bank(w - 0.021, 0.103, 0.007, 0.0031)
    for col in range(6):
        x = (col - 2.5) * w * 0.143
        for row in range(2):
            y = 0.023 - row * 0.048
            with tr([x, y, 0.008]):
                casing(O, [0.038, 0.043, 0.008], PAINT, RUBBER, 0.006, 0.001)
                color = [DURAL, DARK, CARBON, DARK, COLD, accent][col]
                casing([0, 0, 0.007], [0.0314, 0.036, 0.009], PAINT, color, 0.004, 0.0014)
                stamp([0, -0.003, 0.0124], str(1 + 6 * row + col).zfill(2), 0.011, CHALK)
                box(
                    [0, 0.010, 0.0124],
                    [0.020, 0.003, 0.00055],
                    LIGHT if col in (1, 5) and row == 0 else FIBRE,
                    "56b7c3" if col == 1 else "e37a22" if col == 5 else LEAD,
                )


def console(width=2.27, accent="2c9294", monitor=True):
    # The object origin lies on the polished work surface. Its leading edge is +Z.
    w = width
    casing([0, -0.327, 0], [w, 0.564, 0.51], PAINT, LINER, 0.071, 0.019)
    for x in np.linspace(-w * 0.366, w * 0.366, 4):
        access([x, -0.296, 0.25], w * 0.225, 0.36, IVORY)
    casing([0, -0.033, 0], [w + 0.006, 0.071, 0.53], BRUSH, DURAL, 0.018, 0.005)
    box([0, -0.007, 0.004], [w - 0.039, 0.019, 0.451], CHROME, "46535d")
    for sign in (-1, 1):
        z = sign * 0.242
        rod([-w * 0.5, 0, z], [w * 0.5, 0, z], 0.016, TITANIUM, DURAL, 18, caps=True)
        box([0, -0.023, sign * 0.263], [w - 0.068, 0.012, 0.005], PAINT, accent)
        for x in np.linspace(-w * 0.45, w * 0.45, 7):
            rod([x - 0.012, 0, z], [x + 0.012, 0, z], 0.0184, BRUSH, LEAD, 16, caps=True)
        with tr([sign * 0.303, 0.004, 0.125], RX(-pi / 2)):
            buttons(0.34, accent)
        with tr([sign * 0.687, 0.007, 0.029], RX(-pi / 2)):
            casing(O, [0.350, 0.322, 0.022], PAINT, GRAPHITE, 0.032, 0.004)
            for j in range(4):
                with tr([-0.108 + j * 0.072, 0.052, 0.014]):
                    drum(0.027, 0, 0.005, BRUSH, DURAL, 24)
                    drum(0.019, 0.004, 0.035, ALLOY, DARK, 24)
                    drum(0.016, 0.035, 0.036, BRUSH, SILVER, 24)
                    for r in radial(24):
                        with tr(O, r):
                            box([0, 0.0185, 0.022], [0.0017, 0.002, 0.021], FIBRE, RUBBER)
                    with tr(O, RZ(0.77 * j - 1)):
                        box([0, 0.009, 0.0367], [0.0022, 0.012, 0.0012], PAINT, SHELL)
            with tr([0, -0.069, 0.015]):
                buttons(0.322, accent)
        rod([sign * 0.73, 0.012, -0.165], [sign * 0.73, 0.111, -0.165], 0.026, BRUSH, LEAD, 16)
        ball([sign * 0.73, 0.114, -0.165], 0.032, STEEL, SILVER, 12)
        rod(
            [sign * 0.94, 0.099, -0.165],
            [sign * 0.732, 0.099, -0.165],
            0.014,
            PAINT,
            "eaaa43",
            16,
            caps=True,
        )
    # Flexible screen stalk and coiled patch lead.
    if monitor:
        a = V(-0.757, 0.01, 0.034)
        b = V(-0.691, 0.153, 0.087)
        d = V(-0.588, 0.215, 0.08)
        for start, stop, r in [(a, b, 0.023), (b, d, 0.0165)]:
            rod(start, stop, r, BRUSH, DURAL, 18)
            ball(start, r * 1.39, ALLOY, LINER, 18)
        line = path_curve(
            [a + Z * 0.009, a + [-0.059, 0.067, 0.053], b + [-0.069, 0.05, 0.044], d + Y * 0.031, d], 96
        )
        t = np.linspace(0, tau * 22, len(line))
        line += 0.006 * (np.sin(t)[:, None] * Y + np.cos(t)[:, None] * Z)
        tube(line, 0.0042, FIBRE, RUBBER, 7)
        display([-0.558, 0.204, 0.156], 0.33, accent)
