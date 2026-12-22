"""Plant interior. All raised services live in the wall reveal.

The channel and jambs stop at floor height. This keeps placement, camera
clearances, and contact with the pads independent of the dressing.
"""

from . import works
from .fittings import *


def grating(x, length):
    """Flush frames and actual gaps between the bars, backed by a dark drain."""
    with tr([x, 0, 0]):
        half = length / 2 - 0.003
        for sign in (-1, 1):
            box([0, -0.013, sign * 0.134], [2 * half, 0.025, 0.02], STEELWORK, "706557")
            box([0, -0.025, sign * 0.058], [2 * half, 0.014, 0.013], CAST, IRON)
            box([sign * (half - 0.012), -0.014, 0], [0.024, 0.027, 0.245], STEELWORK, GUN)
            with tr([sign * (half - 0.012), -0.0007, 0.089 * sign], RX(-pi / 2)):
                drum(0.007, -0.002, 0.0005, STEELWORK, IRON, 8)
        n = max(6, round((length - 0.074) / 0.032))
        for i in range(n):
            xp = (i - (n - 1) * 0.5) * ((length - 0.076) / n)
            box([xp, -0.0134, 0], [0.012, 0.024, 0.249], STEELWORK, colorvar("726556", 0.17))


def channel_floor(w, d, nx, nz, dx, dz):
    box([0, -0.153, 0], [w * 2 + 1.6, 0.176, d * 2 + 1.6], PLINTH, "282620")
    # Split the slab grid at the drain, following the original expansion joints.
    for sign in (-1, 1):
        box([0, -0.0328, sign * (d + 0.122)], [2 * w + 0.956, 0.065, 0.247], PLINTH, "787164")
        box([sign * (w + 0.238), -0.0328, 0], [0.476, 0.065, 2 * d], PLINTH, "615e56")
        rows = ceil(nz / 2)
        step = (d - 0.147) / rows
        for i in range(nx):
            x = (i + 0.5) * dx - w
            for j in range(rows):
                z = sign * (0.147 + (j + 0.5) * step)
                box(
                    [x, -0.032, z],
                    [dx - 0.007, 0.064, step - 0.006],
                    SCREED,
                    colorvar("7e796d", 0.048),
                    step=0.32,
                )
        box([0, -0.034, sign * 0.145], [2 * w, 0.065, 0.006], STEELWORK, IRON)
        box([0, -0.031, sign * 0.133], [2 * w, 0.014, 0.027], STEELWORK, GUN)
    for i in range(nx * 2):
        grating((i + 0.5) * dx / 2 - w, dx / 2)


def spool(r, color):
    """Compact bolted joint on a pipe along Z, sized to fit in the reveal."""
    with tr(O, scale=r):
        drum(1.38, -0.068, 0.068, GUM, OAKUM, 20)
        for side in (-1, 1):
            with tr(O, RY(pi if side < 0 else 0)):
                drum(1.53, 0.064, 0.276, CAST, color, 24)
                drum(1.148, 0.274, 0.427, CAST, color, 20)
                for rot in radial(6, pi / 6):
                    p = rot @ V(0, 1.281, 0.274)
                    rod(p, p + Z * 0.19, 0.156, STEELWORK, IRON, 6, caps=True)


def bracket(x, y, reach, drop, color):
    with tr([x, y, 0.021]):
        box([0, 0, 0], [0.091, drop, 0.044], CAST, color)
        box([0, 0.076, reach * 0.48], [0.057, 0.042, reach], CAST, color)
        rod([0, -drop * 0.34, 0], [0, 0.068, reach * 0.87], 0.012, STEELWORK, GUN, 8)
        for side in (-1, 1):
            drum_at = V(0, drop * 0.41 * side, 0.019)
            rod(drum_at, drum_at + 0.013 * Z, 0.013, STEELWORK, NICKEL, 6, caps=True)


def drop_elbow(x, y, z, s, r, bend, finish, tone):
    # A true quadrant between the vertical riser and a horizontal headed in s*X.
    angle = np.linspace(pi, pi / 2, 12)
    path = coord(x + s * bend * (1 + np.cos(angle)), y - bend + bend * np.sin(angle), z)
    arc = np.vstack(([x, y - bend * 1.12, z], path, [x + s * 1.12 * bend, y, z]))
    tube(arc, r, finish, tone, 18, up=Z)
    rod([x, 0, z], [x, y - bend * 1.11, z], r, finish, tone, 18, up=Z, step=0.5)
    for h in (0.014, min(1.718, y - 0.36), y - bend - 0.079):
        rod([x, h, z], [x, h + 0.044, z], r * 1.22, STEELWORK, IRON, 15, caps=True)


def mains(w, h, frame):
    """Supply, drain and narrow electrical runs against each end wall."""
    cap_height = max(2.954, min(h - 0.685, 3.55))
    for x in np.linspace(-w * 0.668 + 0.27, w * 0.668 - 0.27, max(3, round(w * 0.94))):
        bracket(x, cap_height - 0.127, 0.197, 0.409, frame)
    for i, (r, tone) in enumerate(((0.068, "8b5a40"), (0.037, "bbc2bc"))):
        y = cap_height + i * 0.166
        material_id = COPPER if i == 0 else CAST
        # The wide pipe changes direction just inside the risers. The upper feed returns at the far end.
        end = w * (0.668 if not i else 0.852)
        for s in (-1, 1):
            drop_elbow(s * end, y, 0.134, -s, r, 0.174, material_id, tone)
        rod([-end + 0.194, y, 0.134], [end - 0.194, y, 0.134], r, material_id, tone, 22, step=0.42)
        for sign in (-1, 1):
            with tr([sign * (end - 0.385), y, 0.134], RY(pi / 2)):
                spool(r, tone)
            if i == 0:
                with tr([sign * end, 0.52, 0.134], RX(-pi / 2)):
                    spool(r, "506257")
                # The ring at the floor is a sleeve, not an open pipe end.
                with tr([sign * end, 0, 0.134], RX(-pi / 2)):
                    drum(0.111, 0, 0.064, CAST, frame, 28)
                    drum(0.096, 0.056, 0.105, STEELWORK, IRON, 26)
    for s in (-1, 1):
        for i in range(3):
            y = 1.419 + i * 0.066
            tone = "816446" if i == 1 else "aaa38b"
            rod([s * 1.198, y, 0.044], [s * (w + 0.412), y, 0.044], 0.018, STEELWORK, tone, 12, step=0.5)
        for x in np.arange(1.343, w + 0.35, 1.12):
            box([s * x, 1.489, 0.067], [0.038, 0.248, 0.01], STEELWORK, IRON)
        for i in range(2):
            x = s * (1.304 + i * 0.068)
            rod([x, 0, 0.05], [x, cap_height - 0.16, 0.05], 0.019, STEELWORK, "a99779", 12, step=0.4)
        with tr([s * 1.34, 1.482, 0.077]):
            shell(O, [0.239, 0.243, 0.094], 0.013, 0.005, CAST, "666757", 3)
            box([0, 0, 0.054], [0.196, 0.195, 0.015], CAST, "45493f")
            fixes(0.166, 0.16, 0.062, 0.007)
        for x in (0.77 * w, 0.852 * w):
            for y in (0.31, 1.29, 2.38, h - 0.48):
                box([x * s, y, 0.059], [0.102, 0.078, 0.099], CAST, frame)


def gate(side, frame, stripe):
    """Folded steel door skins, kick plates, hinges, overhead junction and push plate."""
    for s in (-1, 1):
        with tr([s * 0.531, 1.292, 0.115]):
            for x in (-0.475, 0.475):
                box([x, 0, 0.004], [0.037, 2.516, 0.014], CAST, stripe, step=0.38)
            for y in (-1.229, -0.593, 0.354, 0.685, 1.237):
                box([0, y, 0.003], [0.937, 0.031, 0.011], CAST, stripe)
            box([0, -1.167, 0.013], [0.909, 0.167, 0.008], STEELWORK, "796d5b")
            for x in (-0.41, 0.41):
                for y in (-1.219, -1.114):
                    screw([x, y, 0.017], 0.008)
            for y in (-0.881, 0, 0.914):
                with tr([s * 0.534, y, 0.023]):
                    box([0, 0, 0], [0.153, 0.101, 0.028], CAST, frame)
                    rod([0, -0.08, 0.016], [0, 0.08, 0.016], 0.018, STEELWORK, GUN, 12, caps=True)
                    fixes(0.107, 0.058, 0.017, 0.007)
            box([-s * 0.38, -0.153, 0.008], [0.084, 0.491, 0.01], STEELWORK, "807b6e")
            for x in (-0.273, 0, 0.273):
                box([x, 0.953, 0.003], [0.026, 0.522, 0.012], CAST, stripe)
            if s < 0:
                nameplate(
                    [0, 0.534, 0.004], 0.61, 0.156, "d1c5a6", "INTAKE" if side < 0 else "SERVICE", 0.085
                )
        box([s * 1.136, 1.33, 0.16], [0.029, 2.657, 0.011], CAST, frame)
        for y in (0.227, 1.848, 2.588):
            stud([s * 1.135, y, 0.166], 0.013, IRON)
    box([0, 0.008, 0.127], [2.24, 0.016, 0.232], STEELWORK, IRON)
    box([0, 2.639, 0.181], [2.357, 0.034, 0.039], CAST, frame)
    for k in (-1, 1):
        rod([k * 0.089, 2.721, 0.187], [k * 1.192, 2.721, 0.187], 0.011, STEELWORK, IRON, 10)
        rod([k * 1.192, 2.721, 0.187], [k * 1.192, 2.721, 0.043], 0.011, STEELWORK, IRON, 10)
        box([k * 1.243, 2.721, 0.058], [0.15, 0.135, 0.091], CAST, frame)


def isolator(x, y, z, r, color):
    """Small hand valve on a service riser."""
    with tr([x, y, z], scale=r):
        drum(0.374, -0.473, 0.36, CAST, "51574d", 16)
        drum(0.49, 0.16, 0.28, CAST, "715444", 24)
        drum(0.138, 0.18, 0.603, STEELWORK, NICKEL, 12)
        torus(0.847, 0.615, 0.108, CAST, color, 34, 6)
        for rot in radial(4):
            rod([0, 0, 0.57], rot @ V(0, 0.821, 0.609), 0.068, CAST, color, 6)
        drum(0.183, 0.524, 0.696, STEELWORK, NICKEL, 6)


def services(w, h, frame, stripe, side):
    mains(w, h, frame)
    gate(side, frame, stripe)
    for s in (-1, 1):
        isolator(s * w * 0.668, 0.951, 0.149, 0.111, "963723")
        # Inspection boxes in different positions at either end of the hall.
        free = 0.668 * w - 1.567
        if free < 0.71:
            continue
        x = s * (1.526 + free * (0.374 if s * side > 0 else 0.591))
        with tr([x, 1.08, 0.063]):
            if s * side > 0:
                shell(O, [0.538, 0.493, 0.122], 0.023, 0.008, CAST, "6c7369", 3)
                shell([0, 0, 0.066], [0.506, 0.46, 0.019], 0.01, 0.003, ENAMEL, "7f8474", 3)
                fixes(0.456, 0.412, 0.079, 0.011)
                nameplate([0, 0.128, 0.077], 0.337, 0.078, IVORY, "LINE   /   01", 0.029)
                for i in (-1, 0, 1):
                    box([i * 0.121, -0.015, 0.082], [0.092, 0.119, 0.022], GUM, "22211b")
                    box([i * 0.121, -0.029, 0.099], [0.061, 0.086, 0.029], CAST, "ad9c76")
                    rod([i * 0.121, -1.08, 0], [i * 0.121, -0.216, 0], 0.024, STEELWORK, "7e755e", 12)
                    for y in (-0.88, -0.363):
                        rod(
                            [i * 0.121, y - 0.016, 0],
                            [i * 0.121, y + 0.016, 0],
                            0.031,
                            STEELWORK,
                            IRON,
                            12,
                            caps=True,
                        )
                rope(
                    [
                        [-0.245, -0.13, 0],
                        [-0.322, -0.28, 0.071],
                        [-0.308, -0.619, 0.024],
                        [-0.209, -0.731, 0.041],
                        [-0.126, -0.326, 0.048],
                        [-0.075, -0.24, 0.037],
                    ],
                    0.009,
                    GUM,
                    OAKUM,
                    9,
                    4,
                    up=Z,
                )
            else:
                for i in (-1, 1):
                    px = i * 0.17
                    rod([px, 0, 0], [px, -1.08, 0], 0.028, COPPER, "9b633b", 14)
                    isolator(px, -0.292, 0.028, 0.097, "9d6f27")
                    with tr([px, 0, 0.047]):
                        drum(0.112, -0.083, 0.022, CAST, frame, 28)
                        drum(0.092, 0.021, 0.031, DIAL, "c1bba7", 28)
                        torus(0.096, 0.03, 0.009, ZINC, "978d7b", 30, 6)
                        for rot in radial(12):
                            rod(rot @ V(0, 0.071, 0.032), rot @ V(0, 0.083, 0.032), 0.0025, ENAMEL, IRON, 5)
                        rod([0, 0, 0.034], [0.049 * i, 0.048, 0.034], 0.004, ENAMEL, OAKUM, 6)
        if free > 1.13 and s * side > 0:
            with tr([x, 2.117, 0.009]):
                shell(O, [0.746, 0.428, 0.035], 0.016, 0.005, ENAMEL, "453e32", 3)
                box([0, 0.112, 0.02], [0.719, 0.178, 0.009], ENAMEL, "95472c")
                box([0, -0.086, 0.02], [0.719, 0.218, 0.009], DIAL, "d3c7ac")
                stamp([0, 0.116, 0.0253], "NOTICE", 0.103, "f3ddac")
                stamp([0, -0.052, 0.0253], "HIGH PRESSURE", 0.053, "30261c", 0.687)
                stamp([0, -0.137, 0.0253], "KEEP CLEAR", 0.043, IRON, 0.724)
                fixes(0.677, 0.354, 0.026, 0.008)


def sills(d, h, frame, windows, bays):
    pitch = 2 * d / bays
    # Lower skirting and ceramic coping.
    box([0, 0.066, 0.03], [d * 2 + 0.44, 0.132, 0.061], CAST, "54493a", step=0.61)
    box([0, 1.435, 0.076], [d * 2 + 0.41, 0.086, 0.161], PLINTH, "a09580", step=0.61)
    for i in range(bays):
        x = (i + 0.5) * pitch - d
        with tr([x, 0, 0]):
            for y, r, tone, direction in ((0.75, 0.075, "774d34", 1), (1.014, 0.055, "536567", -1)):
                with tr([direction * pitch * 0.292, y, 0.338], RY(pi / 2)):
                    spool(r, tone)
                for k in (-1, 1):
                    link = direction * (0.292 * pitch + 0.129) + k * 0.018
                    rod(
                        [link - 0.008, y, 0.338],
                        [link + 0.007, y, 0.338],
                        r + 0.0021,
                        ENAMEL,
                        "cab276",
                        18,
                        caps=True,
                    )
            if i % 2 == 0:
                isolator(0, 1.014, 0.355, 0.138, "963723")
                rod([0, 1.014, 0.338], [0, 0.75, 0.338], 0.027, CAST, "7d6754", 12)
            if not windows:
                continue
            # A row of smaller hinged steel hoppers within the fixed window grid.
            bh = (h - 0.6 - 1.49) / 4
            y = 1.49 + bh
            for sign in (-1, 1):
                box([sign * pitch / 6, y + bh * 0.5, 0.029], [0.039, bh, 0.059], CAST, frame)
                box([0, y + (1 + sign) * bh * 0.5, 0.029], [pitch / 3, 0.04, 0.06], CAST, frame)
                box([sign * pitch * 0.135, y + bh, 0.069], [0.081, 0.04, 0.026], STEELWORK, "756953")
            box([0, y, 0.077], [0.066, 0.062, 0.047], CAST, frame)
            rod([0, y, 0.092], [0.107, y - 0.045, 0.129], 0.011, STEELWORK, IRON, 9, caps=True)
    for i in range(bays + 1):
        x = i * pitch - d
        with tr([x, 0, 0.182]):
            for y in (0.672, 0.936):
                box([0, y, 0.121], [0.085, 0.024, 0.247], STEELWORK, IRON)
                rod([0, y - 0.178, 0], [0, y, 0.188], 0.013, STEELWORK, GUN, 8)
            box([0, 0.029, -0.042], [0.346, 0.058, 0.332], CAST, frame)
            for s in (-1, 1):
                with tr([s * 0.143, 0.058, 0.083], RX(-pi / 2)):
                    stud(O, 0.016, IRON)


def hall(width, depth, height, wall, frame, stripe, windows):
    lining = works.Linings(MASONRY, CERAMIC, CAST, ENAMEL, CAST)
    works.hall(width, depth, height, wall, frame, stripe, windows, floor=channel_floor, lining=lining)
    w, d, h = width / 2, depth / 2, height
    bays = max(3, round(depth / 2.8))
    for side in (-1, 1):
        with tr([0, 0, side * (d + 0.25)], RY(pi if side == 1 else 0)):
            services(w, h, frame, stripe, side)
            for s in (-1, 1):
                box(
                    [s * (w * 0.5 + 0.839), 0.06, 0.044],
                    [w - 0.746, 0.12, 0.064],
                    CAST,
                    "55493b",
                    step=0.55,
                )
                box([s * (w * 0.5 + 0.839), 1.304, 0.027], [w - 0.746, 0.03, 0.04], ENAMEL, "837565")
        with tr([side * (w + 0.48), 0, 0], RY(-side * pi / 2)):
            sills(d, h, frame, windows, bays)
    # Continuous cable tray suspended from the trusses, above the clear volume.
    for sign in (-1, 1):
        box([sign * w * 0.809, h - 0.236, 0], [0.212, 0.028, depth + 0.19], CAST, frame, step=0.56)
        for j in range(3):
            x = sign * w * 0.809 + (j - 1) * 0.059
            rod([x, h - 0.201, -d - 0.1], [x, h - 0.201, d + 0.1], 0.022, GUM, IRON, 10)
        for i in range(bays + 1):
            box([sign * w * 0.809, h - 0.151, i * depth / bays - d], [0.064, 0.174, 0.071], CAST, frame)


def trunk(color, tag):
    """Steel field chest with skids, folded corners, draw latches and a hinged carry grip."""
    for side in (-1, 1):
        shell([side * 0.271, 0.018, 0], [0.093, 0.036, 0.395], 0.011, 0.005, GUM, RUBBER, 3)
    with tr([0, 0.177, 0], RX(-pi / 2)):
        shell(O, [0.707, 0.427, 0.286], 0.029, 0.011, CAST, color, 4)
        shell([0, 0, 0.142], [0.722, 0.438, 0.019], 0.032, 0.006, STEELWORK, "5a5245", 3)
        shell([0, 0, 0.151], [0.713, 0.44, 0.009], 0.031, 0.003, GUM, "242220", 3)
        shell([0, 0, 0.197], [0.717, 0.431, 0.085], 0.027, 0.007, ENAMEL, color, 4)
        shell([0, 0, 0.241], [0.674, 0.384, 0.017], 0.022, 0.006, CAST, color, 4)
        for i in (-1, 0, 1):
            shell([0, i * 0.104, 0.252], [0.417, 0.043, 0.013], 0.017, 0.005, CAST, color, 3)
        for i in (-1, 1):
            shell([i * 0.267, 0, 0.25], [0.049, 0.346, 0.016], 0.018, 0.006, CAST, tint(color, 0.73), 3)
    for s in (-1, 1):
        for x in (-0.295, 0.295):
            box([x, 0.178, s * 0.213], [0.04, 0.253, 0.012], CAST, tint(color, 0.8))
            for y in (0.075, 0.251, 0.387):
                with tr([x, y, s * 0.217], RY(pi if s < 0 else 0)):
                    drum(0.006, -0.003, 0.004, STEELWORK, IRON, 9)
            # Moulded boots protect all eight corners.
            for y in (0.069, 0.387):
                c = OAKUM if y < 0.1 else "504735"
                casing([np.sign(x) * 0.32, y, s * 0.182], [0.081, 0.067, 0.078], GUM, c, 0.012, 0.007)
        with tr([0.212 * s, 0.319, 0.22]):
            box([0, -0.041, 0.001], [0.069, 0.098, 0.014], STEELWORK, "776856")
            box([0, 0.039, 0.001], [0.069, 0.052, 0.013], STEELWORK, NICKEL)
            for x in (-0.023, 0.023):
                for y in (-0.075, 0.055):
                    drum_pos = V(x, y, 0.007)
                    rod(drum_pos, drum_pos + 0.004 * Z, 0.005, ZINC, TIN, 8, caps=True)
                rod([x, -0.029, 0.024], [x, 0.037, 0.016], 0.0035, ZINC, NICKEL, 7)
            rod([-0.038, 0.036, 0.014], [0.038, 0.036, 0.014], 0.007, STEELWORK, TIN, 10, caps=True)
            rod([-0.038, -0.023, 0.019], [0.038, -0.023, 0.019], 0.007, STEELWORK, IRON, 10, caps=True)
            with tr([0, -0.024, 0.018], RX(-0.167)):
                shell(O, [0.039, 0.078, 0.016], 0.006, 0.003, ZINC, "938775", 2)
                box([0, -0.012, 0.01], [0.018, 0.022, 0.005], GUM, IRON)
        box([0.205 * s, 0.322, -0.215], [0.128, 0.104, 0.012], CAST, IRON)
        rod([s * 0.143, 0.323, -0.217], [s * 0.269, 0.323, -0.217], 0.009, STEELWORK, IRON, 10, caps=True)
        with tr([s * 0.354, 0.184, 0], RY(s * pi / 2)):
            for y in (-0.061, 0, 0.061):
                shell([0, y, 0], [0.237, 0.023, 0.013], 0.011, 0.003, CAST, color, 2)
    with tr([0, 0.187, 0.219]):
        for x in (-0.108, 0.108):
            box([x, 0, 0.002], [0.066, 0.084, 0.013], STEELWORK, IRON)
            for y in (-0.032, 0.032):
                screw([x, y, 0.009], 0.0048)
            rod([x, 0, 0.004], [x, 0, 0.046], 0.013, STEELWORK, GUN, 10, caps=True)
        rod([-0.118, 0, 0.046], [0.118, 0, 0.046], 0.009, ZINC, NICKEL, 14, caps=True)
        with tr([0, 0, 0.046], RY(pi / 2)):
            cap(0.019, -0.088, 0.088, TEXTILE, "372d21", 0.004, 14)
            for s in (-1, 1):
                torus(0.019, 0.079 * s, 0.0019, GUM, OAKUM, 14, 5)
    stamp([0, 0.373, 0.216], tag, 0.033, IVORY)
