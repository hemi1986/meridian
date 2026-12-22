"""An iron-and-tile station, usable as independent platform, arcade and roof pieces."""

from .joinery import *

BAY = 5.4
EDGE = 1.665
MOSS = "3d584f"
GRIME = "403b33"
ROOF_PANELS = (0, 1, 2, 3, 7, 12, 13, 14, 15, 20, 24, 25, 26, 27)


def arch_point(t, a, h, eave):
    return V(a * sin(t), eave + h * cos(t), 0)


def rib(a, h, eave, color, full):
    # Two chords are joined by diagonal bars. Each bearing rests on a masonry pier.
    count = 20
    angles = np.linspace(-pi / 2, pi / 2, count + 1)
    outside = np.array([arch_point(t, a, h, eave) for t in angles])
    inside = np.array([arch_point(t, a - 0.496, h - 0.491, eave) for t in angles])
    for edge in (outside, inside):
        for i in range(count):
            u, v = edge[i], edge[i + 1]
            beam(u, v, 0.045, 0.112, CAST, color, up=Y)
            for s in (-1, 1):
                beam(u + Z * (0.078 * s), v + Z * (0.078 * s), 0.024, 0.093, ENAMEL, color)
    if full:
        for i in range(count):
            v = inside[i] if i % 2 else outside[i]
            w = outside[i + 1] if i % 2 == 0 else inside[i + 1]
            beam(v, w, 0.101, 0.078, CAST, color)
            beam(inside[i], outside[i], 0.105, 0.056, CAST, color)
        for i in range(1, count):
            ctr = (outside if i % 2 == 0 else inside)[i]
            with tr(ctr, RZ(-angles[i])):
                box(O, [0.248, 0.186, 0.19], CAST, color)
                for x in (-0.078, 0.078):
                    for z in (-0.099, 0.099):
                        ball([x, 0, z], [0.021, 0.021, 0.013], STEELWORK, "5b5244", 6, 4)
        beam([-a + 0.2, eave + 0.113, 0], [a - 0.2, eave + 0.113, 0], 0.095, 0.079, CAST, color)
        for i in range(2, count, 2):
            x, y, z = inside[i]
            if y > eave + 0.19:
                rod([x, eave + 0.133, 0], inside[i], 0.019, STEELWORK, color, 6)
                box([x, eave + 0.117, 0], [0.18, 0.13, 0.114], CAST, color)
    for s in (-1, 1):
        with tr([s * (a - 0.223), 0, 0]):
            box([0, eave - 0.192, 0], [0.656, 0.17, 0.552], CAST, color)
            box([0, eave - 0.065, 0], [0.722, 0.145, 0.594], ZINC, GRIME)
            for x, width in ((-0.143, 0.041), (0, 0.055), (0.143, 0.041)):
                box([x, eave * 0.5, 0], [width, eave, 0.403], CAST, color)
            for z in (-0.194, 0.194):
                box([0, eave * 0.5, z], [0.405, eave, 0.058], ENAMEL, color)
                for k in range(5):
                    y = 0.57 + 1.161 * k
                    box([0, y, z], [0.434, 0.096, 0.117], STEELWORK, GRIME)
            for y, w, d, thick, m, c in [
                (0.452, 0.658, 0.724, 0.904, CONCRETE, "90826b"),
                (0.898, 0.708, 0.77, 0.1, CONCRETE, "af9e81"),
                (1.01, 0.587, 0.649, 0.142, CAST, color),
                (eave - 0.472, 0.512, 0.59, 0.312, CAST, color),
            ]:
                box([0, y, 0], [w, thick, d], m, c)
            for sign in (-1, 1):
                beam(
                    [-0.19 * s, eave - 1.583, 0.138 * sign],
                    [-0.19 * s - 1.26 * s, eave + 0.111, 0.138 * sign],
                    0.095,
                    0.123,
                    CAST,
                    color,
                )
                box([-0.153 * s, eave - 1.548, 0.132 * sign], [0.26, 0.322, 0.268], CAST, color)
                if full:
                    tube(
                        [
                            [x * s, eave + y, 0.068 * sign]
                            for x, y in arc2d(-0.72, -0.213, 0.467, 0.462, -pi / 2, pi * 1.41, 19)
                        ],
                        0.024,
                        ENAMEL,
                        color,
                        6,
                        up=Z,
                    )


def side_window(width, eave, wall, frame, tile, openwork):
    # Local +Z points into the room. One segmental arch within a 5.4 m bay.
    b = BAY
    br = 0.845
    y0 = 1.377
    y1 = eave - 0.991
    base = eave - 0.28
    r = width / 2
    box([0, 0.655, -0.14], [b, 1.31, 0.28], MASONRY, wall, step=0.34)
    for s in (-1, 1):
        box(
            [s * (b + width) / 4, (y0 + eave) / 2, -0.14],
            [(b - width) / 2, eave - y0, 0.28],
            MASONRY,
            wall,
            step=0.305,
        )
    for y, h, thick, m, c in [
        (0.14, 0.28, 0.126, CONCRETE, "807464"),
        (0.354, 0.096, 0.116, ZINC, GRIME),
        (0.736, 0.682, 0.068, CERAMIC, tile),
        (1.087, 0.052, 0.095, ENAMEL, "d4b674"),
        (1.146, 0.089, 0.115, CERAMIC, "4b3930"),
        (1.195, 0.044, 0.121, ENAMEL, "b5ac86"),
        (1.316, 0.17, 0.228, CONCRETE, "af9c7b"),
    ]:
        box([0, y, thick * 0.3], [b, h, thick], m, c, step=0.33)
    for j in range(13):
        x = (j - 6) * 0.387
        with tr([x, 0.722, 0.059], RZ(pi / 4)):
            box(O, [0.157, 0.157, 0.021], CERAMIC, "d4b481")
            box([0, 0, 0.013], [0.098, 0.098, 0.011], ENAMEL, "4b6058")
    top = arc2d(0, y1, r, br, 0, pi, 21)
    poly(np.vstack((top, [-r, eave], [r, eave])), 0.0, 0.264, MASONRY, wall)
    for i in range(20):
        u, v = top[i], top[i + 1]
        a, c = i * pi / 20, (i + 1) * pi / 20
        s = V(cos(a), sin(a)) * 0.182
        t = V(cos(c), sin(c)) * 0.182
        poly([u, v, v + t, u + s], 0.044, 0.086, MASONRY, colorvar("ad8251", 0.106))
    tube(np.c_[top, np.full(len(top), 0.036)], 0.035, CAST, "57473b", 6, up=Z)
    for side in (-1, 1):
        box(
            [side * (r + 0.09), (y1 + y0) / 2, 0.019], [0.153, y1 - y0, 0.076], CERAMIC, "b39362", step=0.34
        )
        box([side * (r + 0.108), y1 + 0.011, 0.056], [0.282, 0.168, 0.132], CONCRETE, "beac8a")
    box([0, base + 0.08, 0.087], [0.239, 0.338, 0.151], CONCRETE, "c3a77f")
    if not openwork:
        box([0, (y0 + y1) / 2, -0.164], [width, y1 - y0, 0.106], MASONRY, wall, step=0.27)
        poly(np.vstack((top, [-r, y1 - 0.008], [r, y1 - 0.008])), -0.109, 0.112, MASONRY, wall)
        return
    for i in range(-4, 5):
        x = i * r / 4
        stop = y1 + br * sqrt(max(0.0, 1 - (x / r) ** 2))
        t = 0.092 if i % 4 == 0 else 0.058 if i % 2 == 0 else 0.034
        box([x, (stop + y0) / 2, -0.045], [t, stop - y0, t * 1.83], CAST, frame)
        if i % 2 == 0:
            box([x, (stop + y0) / 2, t * 0.915 - 0.043], [t * 0.43, stop - y0, 0.038], ENAMEL, frame)
    for j in range(5):
        y = y0 + (y1 - y0) * j / 4
        box([0, y, -0.062], [width, 0.071 if j in (0, 4) else 0.036, 0.097], CAST, frame)
    for s in (-1, 1):
        beam([s * 0.07, y1, -0.04], [s * r * 0.78, y1 + br * 0.637, -0.04], 0.048, 0.047, CAST, frame)
    with tr([0, y1 + 0.363, -0.033]):
        torus(0.312, 0, 0.029, CAST, frame, 24, 5)
        torus(0.212, 0, 0.017, BRASS, "9d7243", 18, 5)


def roof_nodes(a, h, eave):
    return [arch_point(i, a, h, eave) for i in np.linspace(-pi * 0.5, pi * 0.5, 29)]


def soffit(a, h, eave, frame, bays):
    length = BAY * bays
    # Long barrel spanning the vault. Open ribbons let in low oblique light.
    nodes = roof_nodes(a, h, eave)
    for i, p in enumerate(nodes):
        box(p, [0.081, 0.146, length + 0.35], CAST, frame, step=0.6, axis=2)
        box(p + Y * 0.05, [0.126, 0.044, length + 0.34], ZINC, GRIME)
        if i == len(nodes) - 1:
            continue
        d = nodes[i + 1] - p
        centre = p + d * 0.5
        solid = i in ROOF_PANELS
        for j in range(bays):
            z = BAY * (j - (bays - 1) / 2)
            if solid:
                with tr(centre + Z * z, RZ(atan2(d[1], d[0]))):
                    box(
                        O,
                        [np.linalg.norm(d), 0.11, BAY],
                        ZINC,
                        colorvar("706256", 0.067),
                        step=0.46,
                        axis=2,
                    )
                    for k in (-0.32, 0, 0.32):
                        box([np.linalg.norm(d) * k, -0.062, 0], [0.021, 0.022, BAY], STEELWORK, GRIME)
            else:
                for k in (-2, -1, 0, 1, 2):
                    off = Z * (z + k * BAY / 6)
                    beam(p + off, nodes[i + 1] + off, 0.037, 0.061, CAST, frame)


def end_screen(a, h, eave, frame, wall):
    # Narrow portal to the continuing line. Do not intersect the loading gauge.
    top = arc2d(0, eave, a, h, 0, pi, 37)
    poly(top, -0.12, 0.15, ZINC, "756759")
    for s in (-1, 1):
        with tr(O, np.diag([s, 1, 1])):
            box([(a + 2.35) * 0.5, eave * 0.5, -0.168], [a - 2.35, eave, 0.36], MASONRY, wall, step=0.34)
            box([(a + 2.35) * 0.5, 0.638, 0.04], [a - 2.35, 1.276, 0.12], CERAMIC, "325b53", step=0.24)
            box([(a + 2.35) * 0.5, 1.33, 0.034], [a - 2.35, 0.163, 0.189], CONCRETE, "b49162")
            for x in (2.59, a - 0.463):
                box([x, eave / 2, 0.095], [0.41, eave, 0.261], CAST, frame)
                box([x, 0.407, 0.132], [0.663, 0.814, 0.533], CONCRETE, "857868")
            # Shuttered service access with transom and paired timber doors.
            x = a * 0.5 + 1.211
            box([x, 1.786, 0.131], [2.334, 3.572, 0.226], CAST, "352c24")
            for sign in (-1, 1):
                u = x + sign * 0.536
                box([u, 1.382, 0.26], [1.048, 2.764, 0.094], WALNUT, "623b22")
                for y in (0.644, 1.995):
                    box([u, y, 0.309], [0.844, 1.061, 0.014], WALNUT, "482d1c")
                    box([u, y, 0.322], [0.745, 0.969, 0.026], WALNUT, "67442b")
                box([x + sign * 0.105, 1.218, 0.348], [0.138, 0.444, 0.059], BRASS, "947c57")
            box([x, 3.145, 0.248], [2.118, 0.597, 0.034], GLASS, "566b69")
            for k in range(-3, 4):
                box([x + k * 0.288, 3.144, 0.268], [0.038, 0.611, 0.052], BRASS, "74634b")
            box([x, 3.584, 0.288], [2.498, 0.159, 0.404], ZINC, "6e6255")
    b = arc2d(0, 3.398, 2.35, 1.784, 0, pi, 33)
    poly(np.vstack((b, [-2.35, eave], [2.35, eave])), 0.005, 0.452, MASONRY, wall)
    tube(np.c_[b, np.full(len(b), 0.036)], 0.109, ZINC, "705e54", 9, up=Z)
    for s in (-1, 1):
        box([s * 2.35, 1.698, 0.055], [0.22, 3.396, 0.199], ZINC, "705e54")
    # Vanishing perspective behind the entrance, graded towards the end.
    for j in range(7):
        z = -1.52 - 3 * j
        color = tint("544037", 1 - 0.083 * j)
        box([0, -1.69, z], [4.82, 0.50, 3.015], CONCRETE, "443c34")
        box([0, 4.817, z], [4.42, 0.451, 3.081], CONCRETE, color)
        for s in (-1, 1):
            box([s * 2.381, 1.555, z], [0.408, 6.299, 3.038], MASONRY, color)
        tube(np.c_[b, np.full(len(b), z)], 0.172, CAST, "3f3c35", 6, up=Z)
        box([1.98, 3.255, z], [0.19, 0.137, 0.41], METER, "cc9945")
    box([0, 1.725, -22], [5, 6.42, 0.356], CONCRETE, "16191a")


def vault(bays, span, eave, rise, wall, frame, tile, ends, windows, trusses):
    a = span / 2
    length = BAY * bays
    frame_mesh = template(rib, a - 0.061, rise - 0.123, eave, frame, trusses)
    wall_mesh = template(side_window, 4.14, eave, wall, frame, tile, windows)
    for i in range(bays + 1):
        reuse(frame_mesh, Z * (BAY * (i - bays / 2)))
    for s in (-1, 1):
        for j in range(bays):
            z = BAY * (j - (bays - 1) / 2)
            reuse(wall_mesh, [s * a, 0, z], RY(-s * pi / 2))
        box([s * (a - 0.067), eave + 0.011, 0], [0.473, 0.307, length + 0.227], CAST, frame)
        for y in (0.213, 1.302):
            rod(
                [s * (a - 0.54), y, -length * 0.5],
                [s * (a - 0.54), y, length * 0.5],
                0.043,
                STEELWORK,
                "624b3c",
                9,
            )
        if ends:
            with tr([0, 0, -s * length * 0.5], RY(0 if s == 1 else pi)):
                end_screen(a, rise, eave, frame, wall)
    soffit(a, rise, eave, frame, bays)


def platform(length, width, color, line, wet):
    # Origin at the trackside edge. Continuous topping with explicit kerb joints.
    box([width / 2, -0.863, 0], [width, 1.637, length], MASONRY, "79614d", step=0.496)
    box([width / 2, -0.083, 0], [width - 0.01, 0.088, length], GUM, "302d26")
    m = QUAY if wet else PAVER
    box([(width + 0.493) / 2, -0.022, 0], [width - 0.493, 0.044, length], m, color, step=0.24)
    runs = round(length / 1.26)
    l = length / runs
    for i in range(runs):
        z = l * (i + 0.5) - length * 0.5
        with tr(Z * z):
            box([0.241, -0.056, 0], [0.496, 0.111, l - 0.006], CONCRETE, colorvar("afa58e", 0.09), step=0.2)
            beam(
                [-0.012, -0.024, -l * 0.5 + 0.003],
                [-0.012, -0.024, l * 0.5 - 0.003],
                0.037,
                0.051,
                CONCRETE,
                "9b927e",
                0.542,
            )
            box([0.154, -0.131, 0], [0.368, 0.045, l - 0.003], ZINC, "6d6251")
            # Pale strip and worn painted keep-clear line, proud of chipped nosing.
            box(
                [0.116, 0.0001, 0],
                [0.195, 0.0016, l - 0.01],
                CONCRETE,
                colorvar("e7d8b8", 0.053),
                step=0.228,
            )
            box([0.416, 0.0002, 0], [0.067, 0.0018, l - 0.007], ENAMEL, colorvar(line, 0.047), step=0.219)
            for x in (0.287, 0.311, 0.335, 0.359):
                box([x, 0.0004, 0], [0.008, 0.0037, l - 0.024], GUM, "685a49")
            for sign in (-1, 1):
                with tr([0.017, -0.244, sign * l * 0.375], RY(-pi / 2)):
                    box([0, 0, 0.032], [0.156, 0.267, 0.051], CAST, "5a5143")
                    drum(0.035, 0.058, 0.084, STEELWORK, "675746", 6)
    for y, thick, c in [(-0.586, 0.033, "473f35"), (-0.677, 0.026, "504639"), (-0.777, 0.04, "473931")]:
        rod([-0.064, y, -length / 2], [-0.064, y, length / 2], thick, GUM, c, 7)
    for z in np.arange(-length / 2 + 0.24, length / 2, 1.631):
        box([-0.09, -0.681, z], [0.049, 0.32, 0.067], CAST, GUN)
    for x, w, c in [(0.532, 0.051, "332e28"), (0.593, 0.021, "baa481"), (width - 0.82, 0.099, "51443b")]:
        box([x, 0.0006, 0], [w, 0.0016, length], CONCRETE, c, step=0.233)
    for z in np.arange(-length / 2 + 1.717, length / 2 - 0.6, 4.14):
        with tr([1.267, 0.001, z], RX(-pi / 2)):
            box(O, [0.438, 0.411, 0.0033], ZINC, "5a5449")
            box(Z * 0.002, [0.403, 0.373, 0.002], GUM, "211f1a")
            for i in range(13):
                box([-0.188 + 0.0314 * i, 0, 0.004], [0.016, 0.375, 0.004], STEELWORK, "8d8270")
            for i in (-1, 1):
                box([0, 0.087 * i, 0.004], [0.394, 0.021, 0.005], STEELWORK, "665848")


def lamp(color):
    # Local zero is the suspension eye, not the bulb.
    with tr(O, RX(pi / 2)):
        drum(0.037, -0.047, 0.62, CAST, color, 10)
        torus(0.083, 0.623, 0.014, STEELWORK, GUN, 16, 5)
        drum(0.102, 0.534, 0.754, CAST, color, 14)
        turn(
            [(0.107, 0.702), (0.185, 0.763), (0.285, 0.852), (0.366, 0.888), (0.351, 0.91)],
            ENAMEL,
            color,
            32,
        )
        turn([(0.349, 0.911), (0.298, 0.883), (0.157, 0.812), (0.105, 0.754)], DIAL, "efe2bc", 32)
        torus(0.359, 0.901, 0.016, ENAMEL, color, 32, 5)
        ball(Z * 0.86, [0.17, 0.17, 0.212], LIGHT, "ffd29c", 24, 9)
        for i in range(6):
            with tr(O, RZ(i * tau / 6)):
                tube(
                    [[0.226, 0, 0.851], [0.171, 0, 1.001], [0.117, 0, 1.088], [0.012, 0, 1.112]],
                    0.006,
                    STEELWORK,
                    "675d51",
                    5,
                    up=Y,
                )
        torus(0.181, 0.998, 0.006, STEELWORK, GUN, 24, 5)


def catenary(bays, color, eave):
    length = BAY * bays
    body = template(lamp, color)
    for sign in (-1, 1):
        for x, y in [(4.187, 4.939), (4.288, 4.986), (4.342, 4.927)]:
            rod([x * sign, y, -length / 2], [x * sign, y, length / 2], 0.018, STEELWORK, GRIME, 6)
        for i in range(bays):
            z = BAY * (i + 0.5) - length * 0.5
            with tr([4.244 * sign, 4.977, z]):
                box([0, 0, 0], [0.37, 0.071, 0.164], CAST, color)
                for k in (-1, 1):
                    rod(
                        [k * 0.107, 0, 0],
                        [k * 0.622, eave - 4.864, k * BAY / 2],
                        0.014,
                        STEELWORK,
                        "493e33",
                        6,
                    )
                reuse(body)
        for i in range(bays - 1):
            z = BAY * (i + 1) - length * 0.5
            with tr([4.244 * sign, 4.977, z]):
                box([0, 0, 0], [0.34, 0.097, 0.171], CAST, color)
                rod([0, 0, 0], [0, eave - 4.864, 0], 0.028, STEELWORK, color, 7)
                for j in range(3):
                    rope(
                        [
                            [0.069 * j, 0.033, 0],
                            [0.022 * j, -0.126, BAY * 0.26],
                            [0.041 * j, -0.245 - 0.042 * j, BAY * 0.53],
                            [0.025 * j, 0.021, BAY],
                        ],
                        0.012,
                        GUM,
                        "221f1c",
                        6,
                        4,
                    )
        for x in [0.537, 0.612]:
            rod(
                [x * sign, 4.209, -length * 0.5], [x * sign, 4.209, length * 0.5], 0.012, STEELWORK, IRON, 6
            )
        for i in range(bays + 1):
            z = BAY * i - length * 0.5
            rod([0.575 * sign, 4.216, z], [0.574 * sign, eave + 0.113, z], 0.011, STEELWORK, "474437", 6)
            for j in range(4):
                with tr([0.575 * sign, eave - 0.458 + j * 0.061, z], RX(-pi / 2)):
                    drum(0.067, 0, 0.038, CERAMIC, IVORY, 12)
