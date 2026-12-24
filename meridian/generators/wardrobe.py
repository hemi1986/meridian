"""Rest meshes and two-bone garment weights for background performers. +Z faces forward."""

import json
import math
import random
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import geo as g
from ..geo import RX, RY, RZ, ball, box, grid, poly, rgb, tr, tube, unit
from .finishes import BRASS, CARDSTOCK, GUM, HAIR, LEATHER, SKIN, SUITING

PELVIS, CHEST, HEAD = range(3)
JOINTS = 17


def side(k):
    # Thigh, shin, shoe, coat tail, upper arm, forearm, hand.
    return 3 + 7 * k


CLASSIC = "51464b 314256 805337 314748 6e2838 394352 957055 544253 385454 715e5c 3c3230 b19469".split()
DAILY = "365775 562839 424443 847964 293343 9d5638 3b6870 818f96 495c39 753352 c3b7a2".split()
HAIRS = "331d17 302322 231b1c 372528 65402e 48302a 312622 855c3a a68357 b1a79a".split()
COMPLEXIONS = "e6b38d cd9170 975937 bf8059 79463a d49e7b f1c49d b37551 8e5842 c48664".split()


@dataclass(frozen=True)
class Person:
    seed: int
    scale: float
    outfit: str
    hat: str
    carry: str
    color: str
    skin: str
    hair: str
    long_hair: bool
    accent: str
    build: float
    shoulder: float
    gaze: float
    tilt: float
    phase: float
    tempo: float
    stride: float
    stance: float
    track: float
    toe: float
    lead: int
    hand: int
    elbow: float
    spread: float


def cast(seed, spec, note):
    r = random.Random(seed)
    # Resolve all optional defaults independently of overrides. Recolouring the
    # second coat must not change its wearer's gait, height or haircut.
    style = random.Random(f"costume:{seed}")
    choose = style.choice
    uniform = r.uniform
    classic = spec.wardrobe == "classic"
    default_outfit = choose(
        ("suit", "dress", "coat", "coat", "suit")
        if classic
        else ("jacket", "sweater", "coat", "jacket", "sweater")
    )
    outfit = note.outfit or default_outfit
    waves = style.random() < 0.42
    long = outfit == "dress" or (outfit != "suit" and waves)
    hats = (
        (("none", "pillbox") if long else ("none", "fedora", "fedora", "cap"))
        if classic
        else ("none", "none", "none", "cap")
    )
    width = uniform(0.87, 1.10) * (0.93 if long else 1.0)
    height = uniform(1.56, 1.76) if long else uniform(1.65, 1.93)
    hat = choose(hats)
    item = choose(("none", "none", "bag" if long else "case", "none"))
    complexion, hair = choose(COMPLEXIONS), choose(HAIRS)
    trim = choose(("973e36", "c6904a", "3a706a", "52394c", "bda681", "744344"))
    return Person(
        seed,
        (note.height_m or height) / 1.75,
        outfit,
        note.hat or hat,
        note.carry or item,
        note.color or choose(spec.palette or (CLASSIC if classic else DAILY)),
        note.skin or complexion,
        note.hair or hair,
        long,
        trim,
        width,
        0.222 * width,
        math.radians(note.gaze_deg),
        uniform(-0.116, 0.069),
        r.random(),
        uniform(0.84, 1.64),
        uniform(1.22, 1.40),
        uniform(-0.104, 0.104),
        uniform(0.089, 0.136),
        uniform(0.065, 0.236),
        r.randrange(2),
        r.choice((-1, 1)),
        uniform(0.27, 0.53),
        uniform(0.105, 0.175),
    )


def loft(rows, mat, color, n=12, fold=0.0, power=1.0):
    """Circular sections from bottom to top. Last coordinate is the fore/aft offset."""
    y, x, z, offset = np.array(rows).T[:, :, None]
    c, s = g.trig(n)
    ripple = 1 + fold * (np.sin(5.1 * s + 3.8 * c + 2.6 * y) + 0.55 * np.cos(12.1 * c - 3.0 * y))
    points = g.coord(
        x * np.sign(s) * abs(s) ** power * ripple, y, offset + z * np.sign(c) * abs(c) ** power * ripple
    )
    normals = g.gridsurface(points)
    normals[:, 0] = normals[:, -1] = unit(normals[:, 0] + normals[:, -1])
    uv = g.coord(np.linspace(0, math.tau * x.max(), n + 1), y, 0.0)[:, :, :2]
    grid(points, mat, color, uv, normals)
    for row, flip in [(0, True), (-1, False)]:
        edge = points[row, :-1]
        ids = np.arange(1, n - 1)
        faces = np.column_stack((ids * 0, ids, ids + 1))
        g.emit(edge, faces, g.Y, mat, color, edge[:, [0, 2]], flip)


@lru_cache(maxsize=1)
def head_template():
    data = json.loads(Path(__file__).with_name("head.json").read_text(encoding="utf-8"))
    return np.array(data["vertices_mm"], float) * 0.001, np.array(data["faces"], np.int32)


def face(b):
    # Reduced MakeHuman head. Cheek width, chin, nose and brow change independently.
    vertices, f = head_template()
    p = vertices.copy()
    rng = random.Random(b.seed + 17)
    x, y, z = p.T
    x *= rng.uniform(0.945, 1.055) * (0.94 if b.long_hair else 1.01)
    x *= 1 + np.clip((0.117 - y) * 11, 0, 1) * rng.uniform(-0.12, 0.12)
    z += rng.uniform(-0.006, 0.008) * np.exp(-(((y - 0.095) / 0.031) ** 2) - (x / 0.019) ** 2) * (z > 0.085)
    normals = np.zeros_like(p)
    a, c, d = p[f].transpose(1, 0, 2)
    nf = np.cross(c - a, d - a)
    for ids in f.T:
        np.add.at(normals, ids, nf)
    # A little baked occlusion in the sockets, under the nose and under the jaw.
    socket = np.exp(-(((abs(x) - 0.033) / 0.026) ** 2) - ((y - 0.127) / 0.017) ** 2) * (z > 0.07)
    cheek = np.exp(-(((abs(x) - 0.044) / 0.025) ** 2) - ((y - 0.096) / 0.02) ** 2) * (z > 0.08)
    tint = rgb(b.skin) * (1 - 0.24 * socket - 0.18 * np.clip((0.056 - y) / 0.034, 0, 1))[:, None]
    tint += cheek[:, None] * [0.028, -0.016, -0.024]
    lips = (abs(x) < 0.025) & (abs(y - 0.065) < 0.008) & (z > 0.114)
    tint[lips] *= [0.93, 0.62, 0.65]
    g.emit(p, f, unit(normals), SKIN, tint, p[:, :2])
    for s in (-1, 1):
        with tr((s * 0.032, 0.126, 0.100), RY(s * 0.22)):
            ball((0, 0, 0.001), (0.016, 0.009, 0.009), SKIN, "bd9880", 8, 4)
            ball((0, 0, 0.009), (0.005, 0.005, 0.0025), SKIN, "332529", 6, 3)
            tube(
                [(-s * 0.013, 0, 0.008), (0, 0.004, 0.01), (s * 0.014, 0.001, 0.005)],
                0.0019,
                HAIR,
                "442928",
                4,
            )
            tube(
                [(-s * 0.018, 0.017, 0.013), (s * 0.004, 0.021, 0.01), (s * 0.022, 0.015, 0.003)],
                [0.003, 0.004, 0.001],
                HAIR,
                b.hair,
                5,
            )
    tube([(-0.023, 0.066, 0.117), (0, 0.064, 0.125), (0.023, 0.066, 0.117)], 0.0019, SKIN, "774540", 4)


def coiffure(b):
    # Swept hairline exposing the forehead and wrapping down behind the ears.
    a = np.linspace(0, math.tau, 21)
    cutoff = 1.08 + 0.62 * (1 - np.cos(a)) + 0.17 * np.sin(a) ** 2 + 0.09 * np.sin(3 * a + 0.4)
    t = np.linspace(0.03, 1, 7)[:, None] * cutoff
    ripple = 1 + 0.034 * np.cos(a * 7 + t * 2) + 0.051 * np.sin(a * 3 - t)
    grid(
        g.coord(
            0.093 * np.sin(t) * np.sin(a) * ripple,
            0.125 + 0.141 * np.cos(t),
            0.020 + 0.123 * np.sin(t) * np.cos(a) * ripple,
        ),
        HAIR,
        b.hair,
        flip=True,
    )
    if b.long_hair:
        for i in range(-3, 4):
            q = i * 0.41
            with tr(
                (0.064 * math.sin(q), 0.103, -0.057 + 0.057 * (1 - math.cos(q))),
                RY(-q) @ RZ(0.17 * math.sin(4 * q)),
            ):
                ball(
                    (0, -0.021, 0),
                    (0.035, 0.079, 0.048),
                    HAIR,
                    rgb(b.hair) * (0.97 + 0.073 * math.cos(7 * q)),
                    8,
                    5,
                )
                ball((0, -0.066, -0.009), (0.034, 0.033, 0.036), HAIR, b.hair, 8, 4)
        for s in (-1, 1):
            ball((0.078 * s, 0.098, 0.017), (0.006, 0.009, 0.006), BRASS, "e6bf77", 6, 3)
    else:
        ball((-0.019, 0.204, 0.077), (0.071, 0.044, 0.055), HAIR, b.hair, 10, 5, rotation=RZ(-0.35))
    if b.hat == "none":
        return
    hat = "3c3131" if b.outfit == "coat" else b.color
    if b.hat == "fedora":
        with tr((0, 0.188, 0.021), RZ(0.046) @ RX(0.07)):
            loft(
                [
                    (-0.005, 0.147, 0.175, 0),
                    (0.004, 0.148, 0.175, 0),
                    (0.012, 0.098, 0.133, 0),
                    (0.084, 0.093, 0.119, 0),
                    (0.103, 0.082, 0.108, -0.004),
                    (0.106, 0.066, 0.093, -0.004),
                    (0.08, 0.048, 0.077, -0.004),
                ],
                SUITING,
                hat,
                18,
            )
            loft([(0.012, 0.100, 0.135, 0), (0.042, 0.098, 0.129, 0)], SUITING, rgb(hat) * 0.54, 16)
    elif b.hat == "pillbox":
        with tr((-0.008, 0.193, 0.003), RZ(0.24) @ RX(-0.18)):
            loft(
                [
                    (0, 0.108, 0.107, 0),
                    (0.011, 0.108, 0.111, 0),
                    (0.076, 0.097, 0.099, 0),
                    (0.081, 0.081, 0.088, 0),
                ],
                SUITING,
                b.accent,
                16,
            )
            ball((0.096, 0.026, 0.057), (0.011, 0.018, 0.02), BRASS, "d5af70", 6)
    else:
        ball((0, 0.19, 0.021), (0.101, 0.089, 0.133), SUITING, hat, 12, 6)
        ball((0, 0.19, 0.130), (0.094, 0.009, 0.08), SUITING, hat, 12, 4, rotation=RX(0.12))


def tailoring(b):
    w = b.build
    c = b.color
    fabric = rgb(c)
    dress = b.outfit == "dress"
    formal = b.outfit in ("suit", "coat", "dress")
    waist = 0.148 if dress else (0.169 if formal else 0.187)
    shoulder = 0.223 if dress else 0.237
    with tr(scale=[w, 1, 1]):
        loft(
            [
                (0.898, 0.189, 0.139, -0.018),
                (0.958, 0.184, 0.131, -0.011),
                (1.041, waist, 0.119, -0.008),
                (1.091, waist + 0.004, 0.124, -0.006),
                (1.246, 0.192, 0.14, 0.012),
                (1.325, 0.207, 0.142, 0.009),
                (1.385, shoulder, 0.118, 0),
                (1.421, shoulder - 0.019, 0.112, 0),
                (1.468, 0.111, 0.089, 0.005),
                (1.475, 0.081, 0.076, 0.008),
            ],
            SUITING,
            c,
            20,
            0.017,
            0.88,
        )
        if formal:
            # Front panels follow the chest instead of floating above the waist.
            with tr((0, 1.29, 0.156), RX(0.021)):
                poly([(-0.076, 0.164), (0.076, 0.164), (0, -0.105)], 0.001, 0.005, SUITING, "e1d4b8")
                if not dress:
                    poly(
                        [
                            (-0.023, 0.128),
                            (0.023, 0.128),
                            (0.012, 0.074),
                            (0.02, -0.008),
                            (0, -0.094),
                            (-0.019, -0.008),
                            (-0.014, 0.074),
                        ],
                        0.008,
                        0.005,
                        SUITING,
                        b.accent,
                    )
            for s in (-1, 1):
                ribbon = [
                    [(0.022, 1.177, 0.149), (0.042, 1.223, 0.169)],
                    [(0.045, 1.257, 0.174), (0.137, 1.317, 0.138)],
                    [(0.061, 1.338, 0.171), (0.096, 1.355, 0.149)],
                    [(0.063, 1.36, 0.162), (0.156, 1.357, 0.114)],
                    [(0.063, 1.426, 0.152), (0.102, 1.457, 0.093)],
                ]
                grid(np.array(ribbon) * [s, 1, 1], SUITING, fabric * 1.14, flip=s < 0)
            for j in range(3):
                ball(
                    (0.016, 1.156 - j * 0.084, [0.144, 0.122, 0.125][j]),
                    (0.011, 0.011, 0.006),
                    BRASS,
                    "ac8357",
                    7,
                    3,
                )
            if dress or b.outfit == "coat":
                loft(
                    [(1.008, waist + 0.023, 0.136, -0.004), (1.055, waist + 0.02, 0.134, -0.005)],
                    SUITING,
                    fabric * 0.84,
                    18,
                )
                box((0.012, 1.03, 0.133), (0.058, 0.034, 0.007), BRASS, "c0924e")
        else:
            loft([(1.429, 0.113, 0.099, 0.009), (1.49, 0.088, 0.087, 0.013)], SUITING, fabric * 0.82, 14)
            if b.outfit == "jacket":
                tube(
                    [
                        (0, 0.904, 0.129),
                        (0, 1.09, 0.127),
                        (0, 1.267, 0.166),
                        (0, 1.36, 0.15),
                        (0, 1.441, 0.104),
                    ],
                    0.005,
                    LEATHER,
                    "312828",
                    5,
                )
                ball((0, 1.38, 0.141), (0.007, 0.024, 0.004), BRASS, "d2b988", 5)
            else:
                loft([(0.888, 0.191, 0.137, -0.017), (0.964, 0.189, 0.14, -0.011)], SUITING, fabric * 0.82)
    loft(
        [(1.394, 0.074, 0.068, 0.015), (1.508, 0.055, 0.06, 0.021), (1.572, 0.052, 0.055, 0.022)],
        SKIN,
        b.skin,
        12,
    )
    if b.outfit in ("coat", "dress"):
        with tr((0, 1.469, 0.006), RX(0.10)):
            loft(
                [
                    (-0.043, 0.105, 0.113, 0.005),
                    (-0.011, 0.115, 0.118, 0.004),
                    (0.035, 0.086, 0.093, 0.001),
                ],
                SUITING,
                b.accent,
                14,
                0.06,
            )
            ball((-0.049, -0.047, 0.113), (0.043, 0.043, 0.039), SUITING, b.accent, 8)


def hem(b):
    # Overlap the body at the waist. The two sides are driven by separate thighs.
    dress = b.outfit == "dress"
    if b.outfit in ("jacket", "sweater"):
        return
    y = {"dress": 0.466, "suit": 0.768, "coat": 0.626}[b.outfit]
    edge = 0.299 if dress else 0.244 if b.outfit == "coat" else 0.207
    z = 0.24 if dress else 0.208 if b.outfit == "coat" else 0.166
    with tr(scale=[b.build, 1, 1]):
        loft(
            [
                (y, edge, z, -0.022),
                (y + 0.029, edge - 0.002, z - 0.002, -0.021),
                (0.811, 0.213, 0.173, -0.011),
                (0.899, 0.201, 0.15, -0.015),
                (0.974, 0.184, 0.129, -0.009),
            ],
            SUITING,
            b.color,
            24,
            0.04 if dress else 0.019,
            0.9,
        )


def leg(b, k):
    dress = b.outfit == "dress"
    dark = rgb(b.color) * 0.81 if b.outfit == "suit" else "33323b" if b.outfit != "sweater" else "334453"
    with tr(((2 * k - 1) * 0.096, 0, 0)):
        if dress:
            loft(
                [
                    (0.058, 0.032, 0.04, 0),
                    (0.158, 0.033, 0.039, 0),
                    (0.33, 0.057, 0.068, -0.014),
                    (0.448, 0.05, 0.058, 0.001),
                    (0.512, 0.064, 0.068, 0.007),
                    (0.592, 0.052, 0.057, -0.003),
                ],
                SKIN,
                rgb(b.skin) * [0.75, 0.71, 0.72],
                10,
            )
        else:
            # Cut away the hidden trouser geometry. The top must stay inside
            # the overlapping garment even when the forward thigh is raised.
            upper = {
                "coat": [(0.622, 0.083, 0.086, 0), (0.705, 0.057, 0.063, 0)],
                "suit": [(0.626, 0.09, 0.102, 0), (0.754, 0.089, 0.092, 0), (0.836, 0.057, 0.065, 0)],
            }
            loft(
                [
                    (0.075, 0.078, 0.092, 0.012),
                    (0.112, 0.073, 0.088, 0),
                    (0.151, 0.081, 0.087, 0.014),
                    (0.204, 0.069, 0.076, -0.001),
                    (0.379, 0.081, 0.091, -0.011),
                    (0.46, 0.078, 0.085, 0.002),
                    (0.504, 0.081, 0.091, 0.012),
                    (0.537, 0.079, 0.091, 0.006),
                    *upper.get(
                        b.outfit,
                        [
                            (0.626, 0.092, 0.102, 0.001),
                            (0.797, 0.101, 0.121, 0),
                            (0.906, 0.096, 0.135, -0.004),
                            (0.957, 0.07, 0.094, 0),
                        ],
                    ),
                ],
                SUITING,
                dark,
                12,
                0.028,
                0.9,
            )


def shoe(b):
    c = "381e1f" if b.long_hair else "221b1d"
    loft([(0, 0.057, 0.137, 0.063), (0.02, 0.061, 0.14, 0.063)], GUM, "211b19", 12, power=0.72)
    loft(
        [
            (0.017, 0.062, 0.141, 0.064),
            (0.044, 0.064, 0.14, 0.064),
            (0.065, 0.058, 0.127, 0.057),
            (0.086, 0.053, 0.094, 0.023),
            (0.123, 0.047, 0.061, 0),
        ],
        LEATHER,
        c,
        12,
        power=0.78,
    )


def sleeve(b):
    c = b.color
    loft(
        [
            (0.823, 0.057, 0.065, 0),
            (0.841, 0.061, 0.067, 0),
            (0.884, 0.056, 0.064, -0.003),
            (0.98, 0.063, 0.071, -0.004),
            (1.052, 0.059, 0.069, -0.01),
            (1.087, 0.067, 0.074, -0.008),
            (1.126, 0.065, 0.069, -0.001),
            (1.263, 0.078, 0.08, 0.003),
            (1.365, 0.086, 0.096, 0.002),
            (1.412, 0.071, 0.085, 0),
            (1.436, 0.034, 0.05, 0),
        ],
        SUITING,
        c,
        11,
        0.026,
    )
    loft(
        [(0.803, 0.048, 0.054, 0), (0.837, 0.053, 0.061, 0)],
        SUITING,
        "e8d8ba" if b.outfit == "suit" else rgb(c) * 0.81,
        10,
    )


def hand(b, s):
    held = s == 1 and b.carry != "none"
    ball((0, 0.77, 0), (0.032, 0.068, 0.043), SKIN, b.skin, 8)
    ball((-0.018 * s, 0.754, 0.034), (0.019, 0.046, 0.017), SKIN, b.skin, 6, rotation=RX(0.51))
    if not held:
        ball((-0.005 * s, 0.713, -0.006), (0.025, 0.056, 0.036), SKIN, b.skin, 7, rotation=RZ(-s * 0.28))
        return
    if b.carry == "ticket":
        with tr((-0.025, 0.691, 0.029), RY(-0.38) @ RZ(-0.19)):
            box((0, 0, 0), (0.12, 0.066, 0.003), CARDSTOCK, "ffde99")
            box((0, -0.009, -0.002), (0.09, 0.009, 0.001), CARDSTOCK, "aa4632")
    elif b.carry == "umbrella":
        tube([(0, 0.69, 0), (0, 1.76, 0)], 0.008, BRASS, "b48d61", 6)
        tube(
            [(0, 0.663, 0.059), (0, 0.65, 0.022), (0, 0.666, 0), (0, 0.82, 0)], 0.014, LEATHER, "382520", 7
        )
        for i in range(10):
            a = np.linspace(i, i + 1, 5)[None, :] * math.tau / 10
            d = np.linspace(0.009, 0.588, 6)[:, None]
            y = 1.737 - 0.24 * (d / 0.588) ** 1.85 - 0.027 * np.cos(10 * a) * d
            grid(
                g.coord(np.sin(a) * d, y, np.cos(a) * d),
                SUITING,
                rgb(b.accent) * (0.82 + 0.07 * (i % 2)),
                flip=False,
            )
            tube(
                [
                    (0, 1.724, 0),
                    (0.336 * math.sin(a[0, 0]), 1.63, 0.336 * math.cos(a[0, 0])),
                    (0.588 * math.sin(a[0, 0]), 1.474, 0.588 * math.cos(a[0, 0])),
                ],
                0.004,
                LEATHER,
                "332c2c",
                4,
            )
    else:
        bag = b.carry == "bag"
        d = 0.156 if bag else 0.214
        h = 0.445 if bag else 0.401
        tube(
            [(0, 0.616, -0.077), (0, 0.737, -0.054), (0, 0.748, 0.041), (0, 0.616, 0.081)],
            0.012,
            LEATHER,
            "382520",
            6,
        )
        loft(
            [
                (h, 0.048, d - 0.01, 0),
                (h + 0.022, 0.063, d, 0),
                (0.606, 0.061, d, 0),
                (0.634, 0.045, d - 0.016, 0),
            ],
            LEATHER,
            "6f3026" if bag else "41291e",
            12,
            power=0.48 if bag else 0.26,
        )
        box((0, 0.626, 0), (0.102, 0.021, 0.119), BRASS, "b89357")


def draw(b, binding=None, base=0):
    @contextmanager
    def region(first, second=None, blend=None):
        start = len(g.world.groups.get("base", ()))
        yield
        if binding is None:
            return
        vertices = np.vstack([v for v, _ in g.world.groups["base"][start:]])
        idx = np.empty((len(vertices), 2), np.int32)
        idx[:, 0] = base + first
        idx[:, 1] = base + (first if second is None else second)
        weights = np.zeros((len(idx), 2), np.float32)
        if blend:
            weights[:, 1] = np.clip(blend(vertices), 0, 1)
        weights[:, 0] = 1.0 - weights[:, 1]
        binding.append((idx, weights))

    with region(PELVIS, CHEST, lambda v: (v[:, 1] - 0.94) / 0.29):
        tailoring(b)
    with region(HEAD), tr((0, 1.50, 0.017)):
        face(b)
        coiffure(b)
    if b.outfit in ("coat", "suit", "dress"):
        with region(side(0) + 3, side(1) + 3, lambda v: 0.5 + v[:, 0] * 3.5):
            hem(b)
    for k, s in enumerate((-1, 1)):
        a = side(k)
        with region(a + 1, a, lambda v: (v[:, 1] - 0.41) / 0.147):
            leg(b, k)
        with region(a + 2), tr((s * 0.096, 0, 0)):
            shoe(b)
        with region(a + 5, a + 4, lambda v: (v[:, 1] - 1.018) / 0.135), tr((s * b.shoulder, 0, 0.006)):
            sleeve(b)
        with region(a + 6), tr((s * b.shoulder, 0, 0.006)):
            hand(b, s)
