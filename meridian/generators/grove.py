"""Planting for streets and courtyards. All blades are folded triangles.

The root is on the supporting plane. Leaf origins grow on tapered shoots.
Use the seed to vary a row without changing its spacing or canopy envelope.
"""

from .finishes import CONCRETE, ENAMEL, STEELWORK, ZINC
from .hardware import *

# 28 is reserved for video plates. Imported material slots start at 32.
LEAF, BARK = 29, 30


def blades(start, forward, size, width, roll, colors, *, resting=False):
    """Emit a batch of pointed leaves with a midrib and two curled margins."""
    start = np.asarray(start)
    count = len(start)
    if not count:
        return
    f = unit(forward)
    x = unit(np.cross(f, Y))
    up = np.cross(x, f)
    across = x * np.cos(roll)[:, None] + up * np.sin(roll)[:, None]
    top = np.cross(across, f)
    # First coordinate is signed distance from midrib in half-widths.
    shape = np.array(
        [
            (0, 0),
            (-0.74, 0.23),
            (0.74, 0.23),
            (-1, 0.52),
            (0, 0.48),
            (1, 0.52),
            (-0.62, 0.76),
            (0.62, 0.76),
            (0, 1.0),
        ]
    )
    a, b = shape.T[:, :, None]
    right, axis, normal = across[:, None], f[:, None], top[:, None]
    fold = 0.39 if resting else 0.245
    camber = fold * np.abs(a) + 0.154 * (np.sin(b * pi) if resting else -b * b)
    pts = (
        start[:, None]
        + axis * (b * size[:, None, None])
        + (a * right + normal * camber) * width[:, None, None] * 0.5
    )
    norms = unit(normal - fold * a * right + (0.18 * b - 0.061) * axis)
    uv = np.broadcast_to((shape + [1, 0]) * [0.5, 1.0], (count, len(shape), 2))
    one = [[0, 2, 4], [0, 4, 1], [1, 4, 3], [2, 5, 4], [3, 4, 6], [4, 5, 7], [6, 4, 8], [4, 7, 8]]
    indices = np.asarray(one) + len(shape) * np.arange(count)[:, None, None]
    shade = (0.83 + 0.29 * b + 0.039 * a) * np.asarray(colors)[:, None, :]
    emit(pts, indices, norms, LEAF, shade.reshape(-1, 3), uv)


def litter(count, width, depth, leaf):
    """A low layer of crumpled blades, with drift against seams."""
    patches = max(1, count // 16)
    seeds = np.random.uniform(-0.42, 0.42, (patches, 2))
    xy = np.random.normal(0, 0.068, (count, 2)) + seeds[np.random.randint(patches, size=count)]
    lone = count // 4
    xy[:lone] = np.random.uniform(-0.49, 0.49, (lone, 2))
    xs, zs = (np.clip(xy, -0.5, 0.5) * [width, depth]).T
    yaw = np.random.uniform(0, tau, count)
    lengths = np.random.uniform(0.045, 0.147, count)
    pigment = (
        rgb(leaf)
        * np.random.uniform(0.49, 1.27, (count, 1))
        * np.random.uniform([0.81, 0.66, 0.54], [1.16, 1.27, 1.21], (count, 3))
    )
    blades(
        coord(xs, np.random.uniform(0.0015, 0.005, count), zs),
        coord(np.sin(yaw), 0, np.cos(yaw)),
        lengths,
        lengths * np.random.uniform(0.41, 0.78, count),
        np.random.uniform(-0.284, 0.284, count),
        pigment,
        resting=True,
    )


def tree_grate(radius):
    earth = max(0.32, radius * 1.72)
    r = earth + 0.325
    lathe(O, [(r, 0.008), (0.001, 0.008)], CONCRETE, "36291e", 42)
    for x in (earth, earth + 0.141, r):
        lathe(
            O,
            [(x - 0.015, 0.002), (x - 0.015, 0.025), (x + 0.014, 0.025), (x + 0.014, 0.001)],
            STEELWORK,
            "413a30",
            52,
            hard=True,
        )
    for i in range(56):
        a = i * tau / 56
        with tr(O, RY(a)):
            box([0, 0.015, earth + 0.16], [0.015, 0.019, 0.329], STEELWORK, "39372d")
            if i % 7 == 0:
                rod([0, 0.024, r], [0, 0.032, r], 0.011, ZINC, "938775", 6, caps=True)


def tree(height, radius, clearance, leaves, leaf, bark, grate):
    """A central leader and successively smaller, irregular lateral forks."""
    trunk = 0.026 * height
    crown = height - clearance
    drift = rad(rr(0, tau)) * 0.079 * radius
    if grate:
        tree_grate(trunk)
    # Root flare, taper and knee at the start of the first fork.
    spine = [
        O,
        0.114 * Y,
        0.52 * Y + 0.04 * drift,
        clearance * 0.68 * Y + 0.18 * drift,
        clearance * Y,
        (clearance + 0.22 * crown) * Y + 0.303 * drift,
        (clearance + 0.51 * crown) * Y + 1.63 * drift,
        (clearance + 0.76 * crown) * Y + 2.55 * drift,
        (height - 0.131) * Y + 1.41 * drift,
    ]
    tube(
        spine,
        np.array([1.54, 1.2, 0.98, 0.84, 0.764, 0.64, 0.388, 0.196, 0.035]) * trunk,
        BARK,
        bark,
        18,
        up=X,
        caps=True,
    )
    for i in range(9):
        x = rad(tau * i / 9 + rr(-0.13, 0.13))
        tube(
            [
                Y * rr(0.35, 0.68) + x * (trunk * 0.64),
                Y * 0.143 + x * trunk,
                Y * 0.029 + x * (trunk * 1.48),
            ],
            [trunk * 0.28, trunk * 0.36, 0.012],
            BARK,
            colorvar(bark),
            6,
        )
    shoots = []
    phase = rr(0, tau)
    for i in range(14):
        progress = i / 14.0
        yaw = phase + i * 2.39996323 + rr(-0.26, 0.26)
        step = rad(yaw)
        side = tanx(yaw)
        start = spine[4 + i // 5]
        reach = radius * rr(0.61, 0.86) * (1 - 0.466 * progress**2)
        lift = crown * rr(0.23, 0.365) * (1 - 0.26 * progress)
        knee = start + step * (0.39 * reach) + lift * Y * 0.588 + side * rr(-0.114, 0.114)
        tip = start + step * reach + lift * Y + side * rr(-0.182, 0.182)
        stock = trunk * (0.378 - 0.185 * progress)
        tube([start, knee, tip], [stock, stock * 0.677, stock * 0.095], BARK, colorvar(bark), 8)
        for j in range(6):
            root = knee + (tip - knee) * (0.166 * j + rr(-0.134, 0.144)) if j else (start + knee) * 0.5
            out = rad(yaw + (-1 if j % 2 else 1) * rr(0.406, 1.51))
            branch = out * radius * rr(0.192, 0.399) + Y * crown * rr(-0.088, 0.26)
            branch[1] = min(branch[1], height - root[1] - 0.12)
            elbow = root + branch * 0.547 + step * rr(-0.061, 0.12) + Y * rr(-0.106, 0.084)
            end = root + branch
            tube([root, elbow, end], [stock * 0.42, stock * 0.235, 0.006], BARK, colorvar(bark), 6)
            for k in range(7):
                base = (
                    (root + (elbow - root) * (0.46 + 0.21 * k))
                    if k < 3
                    else elbow + (end - elbow) * (0.274 * (k - 3))
                )
                ray = rad(yaw + k * 2.39996 + rr(-0.4, 0.4))
                tw = ray * rr(0.16, 0.477) + Y * rr(-0.235, 0.513)
                tw[1] = min(tw[1], height - base[1] - 0.069)
                rod(base, base + tw, (0.012, 0.003), BARK, colorvar(bark, 0.17), 4)
                shoots.append((base, tw))
    # Let the top break up the silhouette instead of leaving a bare central spike.
    for i in range(16):
        base = spine[-2] + (spine[-1] - spine[-2]) * (i + 0.22) / 16
        tw = rad(phase + i * 2.39996323) * rr(0.13, 0.44) + Y * rr(-0.067, 0.175)
        rod(base, base + tw, (0.012, 0.003), BARK, colorvar(bark, 0.17), 4)
        shoots.append((base, tw))
    if not leaves:
        return
    # Keep blade positions anchored to woody shoots at all densities.
    shoots = np.asarray(shoots)
    index = np.arange(leaves) % len(shoots)
    roots, step = shoots[index].transpose(1, 0, 2)
    span = np.random.uniform(0.055, 1, (leaves, 1))
    start = roots + step * span
    yaw = span[:, 0] * 22.1 + index * 2.39996 + np.random.uniform(-0.31, 0.31, leaves)
    roll = np.random.uniform(-1.28, 1.28, leaves)
    direction = coord(np.sin(yaw), np.random.normal(0.052, 0.37, leaves), np.cos(yaw)) + step * 0.72
    lengths = np.random.uniform(0.101, 0.218, leaves)
    tint = np.random.uniform(0.736, 1.227, (len(shoots), 1))[index] * rgb(leaf)
    tint *= np.random.uniform([0.755, 0.894, 0.63], [1.321, 1.143, 1.34], (leaves, 3))
    blades(start, direction, lengths, lengths * np.random.uniform(0.52, 0.814, leaves), roll, tint)


def planter(paint, leaf, flower):
    """Bound oak staves with flared leaves and individual flower heads."""
    lathe(
        O,
        [
            (0.001, 0),
            (0.232, 0),
            (0.235, 0.018),
            (0.299, 0.437),
            (0.265, 0.455),
            (0.251, 0.388),
            (0.001, 0.388),
        ],
        CONCRETE,
        "3e2f21",
        28,
        hard=True,
    )
    for i in range(24):
        a = tau * i / 24
        with tr(O, RY(a)):
            with tr(Z * 0.265 + Y * 0.242, RX(0.125)):
                box(O, [0.064, 0.461, 0.024], WALNUT, colorvar(paint, 0.194))
                for d in (-0.16, 0.16):
                    ball([0, d, 0.02], [0.006, 0.006, 0.003], ZINC, "a29078", 6, 4)
    for y, r in [(0.082, 0.263), (0.401, 0.305)]:
        lathe(
            O,
            [(r - 0.012, y - 0.022), (r, y - 0.022), (r, y + 0.022), (r - 0.012, y + 0.022)],
            STEELWORK,
            "393a32",
            40,
            hard=True,
        )
    lip = [(0.297 + 0.014 * cos(a), 0.468 + 0.014 * sin(a)) for a in np.linspace(0, tau, 9)]
    lathe(O, lip, ENAMEL, paint, 40)
    n = 218
    angles = np.random.uniform(0, tau, n)
    start = coord(np.sin(angles), 0, np.cos(angles)) * np.random.uniform(0.01, 0.247, (n, 1)) + Y * 0.387
    direction = coord(np.sin(angles), np.random.uniform(0.18, 1.813, n), np.cos(angles))
    blades(
        start,
        direction,
        np.random.uniform(0.151, 0.344, n),
        np.random.uniform(0.049, 0.112, n),
        np.random.uniform(-0.75, 0.75, n),
        np.random.uniform(0.56, 1.25, (n, 1)) * rgb(leaf),
    )
    for k in range(30):
        a = k * 2.39996323
        reach = rad(a) * rr(0.037, 0.331)
        bud = reach + Y * rr(0.592, 0.829)
        root = reach * 0.39 + Y * 0.387
        rod(root, bud, 0.003, LEAF, leaf, 5)
        rotation = RY(a) @ RX(rr(-1.38, 0.29))
        with tr(bud, rotation):
            pigment = colorvar(flower, 0.24)
            for j in range(8):
                r = RY(tau * j / 8)
                ball(r @ Z * 0.024, [0.014, 0.006, 0.027], LEAF, pigment, 6, 3, rotation=r @ RX(-0.233))
            ball(Y * 0.004, [0.016, 0.009, 0.016], LEAF, "eeb238", 8, 5)
