"""Small, reusable background props. Local +Y is up, wall fixtures face +Z."""

from math import cos, pi, radians, sin, tau

import numpy as np

from ..decor import Piece
from ..geo import (
    RX,
    RY,
    RZ,
    ball,
    box,
    colorvar,
    coord,
    finish_edges,
    grid,
    lathe,
    pick,
    poly,
    ring,
    rod,
    rr,
    seed,
    sheet,
    tr,
    tube,
)
from .finishes import (
    BRASS,
    CARDSTOCK,
    CONCRETE,
    DIAL,
    ENAMEL,
    GUM,
    HARDWOOD,
    LACQUER,
    LIME,
    PHENOLIC,
    PORCELAIN,
    SPUN,
    STEELWORK,
    STONEWARE,
    TEXTILE,
    ZINC,
)

INK = "3b3933"
PAINT = "506864"
DARK = "272a28"
BRONZE = "b1884e"
FOLDERS = ("976145", "bd984f", "64736a", "994638", "416064", "a79979")
STOCK = ("e5debd", "bdb599", "d2c8a9", "d5c6a9", "aebcb1")


def form(w, h, stock, level=0):
    """Letterhead, column rules and short broken lines, without fake legible text."""
    sheet([0, 0, level], w, h, CARDSTOCK, stock)
    accent = pick(("923d2d", "444e52", "5d706b"))
    sheet([-w * 0.14, h * 0.393, level + 0.0005], w * 0.55, h * 0.048, DIAL, accent)
    sheet([0, h * 0.32, level + 0.0006], w * 0.86, 0.002, DIAL, accent)
    for i in range(10):
        y = h * (0.248 - i * 0.064)
        width = w * rr(0.35, 0.8)
        sheet([-0.405 * w + width / 2, y, level + 0.00065], width, rr(0.0012, 0.003), DIAL, "716b5b")
    if rr(0, 1) < 0.6:
        for i in range(4):
            sheet([w * (i * 0.255 - 0.39), -h * 0.058, level + 0.0008], 0.0013, h * 0.69, DIAL, "686659")


def documents(disorder):
    for j in range(3):
        with tr([0, 0.002 + j * 0.006, 0], RY(rr(-0.155, 0.155) * disorder)):
            box([0, 0, 0], [0.297, 0.004, 0.211], CARDSTOCK, pick(FOLDERS))
            box([0, 0.0026, 0], [0.284, 0.0016, 0.199], CARDSTOCK, pick(STOCK))
    with tr([-0.007, 0.0182, 0], RX(-pi / 2)):
        form(0.278, 0.195, pick(STOCK))
    box([-0.134, 0.0198, 0.037], [0.011, 0.003, 0.047], ZINC, "b6ad92")


def organizer(disorder):
    for i in range(2):
        with tr([0, i * 0.083, 0]):
            box([0, 0.004, 0], [0.364, 0.008, 0.258], ENAMEL, PAINT)
            for s in (-1, 1):
                box([s * 0.178, 0.027, 0], [0.009, 0.047, 0.259], ENAMEL, PAINT)
                rod([s * 0.178, 0.052, -0.129], [s * 0.178, 0.052, 0.129], 0.004, BRASS, BRONZE)
                if i == 0:
                    for z in (-0.11, 0.11):
                        rod([s * 0.175, 0.04, z], [s * 0.175, 0.084, z], 0.005, STEELWORK, "a49474")
            box([0, 0.027, -0.125], [0.36, 0.047, 0.008], ENAMEL, PAINT)
            for j in range(4 - i):
                with tr(
                    [rr(-0.009, 0.009), 0.008 + j * 0.009, rr(-0.008, 0.013)],
                    RY(rr(-0.075, 0.075) * disorder),
                ):
                    box([0, 0.004, 0], [0.297, 0.008, 0.202], CARDSTOCK, colorvar("d6cfb2"))
                    box([0, 0.008, 0], [0.312, 0.001, 0.218], CARDSTOCK, pick(FOLDERS))
                    box([0.092 - j * 0.045, 0.008, 0.115], [0.054, 0.001, 0.018], CARDSTOCK, pick(STOCK))
            with tr([0, 0.009 + (4 - i) * 0.009, 0], RX(-pi / 2)):
                form(0.275, 0.18, pick(STOCK))


def phone():
    # Bakelite handset, ivory dial and a coiled return cord on the left.
    colour = pick(("27302d", "712d25", "2e3935"))
    with finish_edges(9, {PHENOLIC}):
        box([0, 0.01, 0], [0.211, 0.02, 0.198], PHENOLIC, DARK)
        box([0, 0.036, 0], [0.221, 0.049, 0.204], PHENOLIC, colour)
        box([0, 0.069, -0.066], [0.193, 0.059, 0.069], PHENOLIC, colour)
        for s in (-1, 1):
            box([s * 0.072, 0.104, -0.055], [0.024, 0.042, 0.053], PHENOLIC, colour)
        box([0, 0.138, -0.061], [0.192, 0.031, 0.038], PHENOLIC, colour)
    for s in (-1, 1):
        x = s * 0.103
        ball([x, 0.129, -0.061], [0.043, 0.03, 0.046], PHENOLIC, colour, 20)
        rod([x, 0.111, -0.061], [x, 0.08, -0.061], [0.036, 0.044], PHENOLIC, colour, 20, caps=True)
        ring([x, 0.093, -0.061], 0.041, 0.003, PHENOLIC, INK, 20)
    with tr([0, 0.07, 0.032], RX(0.18)):
        for y, r, c in (
            (0, 0.074, INK),
            (0.009, 0.067, "c6bda1"),
            (0.014, 0.057, BRONZE),
            (0.017, 0.029, "ece4ca"),
        ):
            rod([0, y - 0.012, 0], [0, y, 0], r, PHENOLIC, c, 32, caps=True)
        for i in range(10):
            a = 0.57 * i
            x, z = 0.045 * cos(a), 0.045 * sin(a)
            rod([x, 0.014, z], [x, 0.015, z], 0.0096, PHENOLIC, DARK, 10, caps=True)
        box([0, 0.018, 0], [0.031, 0.001, 0.003], DIAL, INK)
    coil = [[-0.109, 0.121, -0.061], [-0.148, 0.104, -0.064]]
    coil.extend(
        [
            [
                -0.145 + 0.007 * sin(i * 0.88),
                0.096 - 0.00081 * i,
                -0.058 + 0.00116 * i + 0.007 * cos(0.88 * i),
            ]
            for i in range(96)
        ]
    )
    tube([*coil, [-0.136, 0.012, 0.07], [-0.106, 0.02, 0.071]], 0.0022, GUM, "181b19", 5, caps=True)


def pencil_cup(disorder):
    lathe(
        [0, 0, 0],
        [(0.001, 0), (0.044, 0), (0.044, 0.109), (0.04, 0.11), (0.039, 0.012)],
        ENAMEL,
        "67716a",
        24,
        hard=True,
    )
    for y in (0.006, 0.106):
        ring([0, y, 0], 0.044, 0.002, ZINC, "918878")
    for j in range(8):
        a = tau * j / 8
        length = rr(0.156, 0.216)
        with tr([0.028 * cos(a), 0.01, 0.028 * sin(a)], RY(-a) @ RZ(-0.038 - disorder * rr(0.01, 0.17))):
            rod([0, 0, 0], [0, length, 0], 0.0047, LACQUER, pick(FOLDERS), 6)
            rod([0, length, 0], [0, length + 0.013, 0], [0.0047, 0.001], HARDWOOD, "ebc38a", 6)


def plant():
    lathe(
        [0, 0, 0],
        [(0, 0), (0.061, 0), (0.081, 0.126), (0.085, 0.15), (0.073, 0.151), (0.07, 0.121)],
        STONEWARE,
        "a76e46",
        24,
        hard=True,
    )
    rod([0, 0.126, 0], [0, 0.135, 0], 0.071, CONCRETE, "383126", 20, caps=True)
    for i in range(19):
        with tr([0, 0.132, 0], RY(i * 2.39)):
            t = np.linspace(0, 1, 7)[:, None]
            x = t * rr(0.058, 0.136)
            y = t * rr(0.155, 0.401) - t * t * rr(0.052, 0.185)
            w = 0.026 * np.sin(t * pi) + 0.001
            vertices = coord(x, y + np.array([-0.007, 0, -0.006]), w * [-1, 0, 1])
            grid(vertices, LIME, colorvar("546a36", 0.33))
            grid(vertices[:, ::-1], LIME, "687748")


def shelf_stock(kind):
    if kind == "books":
        h = 0
        for i in range(4):
            w, d, t = rr(0.235, 0.284), rr(0.158, 0.191), rr(0.021, 0.048)
            c = pick(FOLDERS)
            with tr([0, h, 0], RY(rr(-0.083, 0.083))):
                box([0, t / 2, 0], [w, t, d], TEXTILE, c)
                box([0, t / 2, -0.005], [w + 0.001, t - 0.005, d - 0.008], CARDSTOCK, pick(STOCK))
                box([-0.044, t / 2, d / 2 + 0.001], [w * 0.32, 0.005, 0.002], BRASS, BRONZE)
            h += t
    elif kind == "bottles":
        for i, x in enumerate((-0.091, 0, 0.088)):
            h = rr(0.102, 0.18)
            lathe(
                [x, 0, 0],
                [(0, 0), (0.032, 0), (0.034, 0.009), (0.034, h * 0.69), (0.017, h * 0.84), (0.017, h)],
                PORCELAIN,
                pick(("bcb49a", "6e4629", "4b6759")),
                16,
                hard=True,
            )
            rod([x, h - 0.017, 0], [x, h + 0.005, 0], 0.019, PHENOLIC, INK, 14, caps=True)
            rod([x, 0.025, 0], [x, 0.068, 0], 0.0345, CARDSTOCK, pick(STOCK), 16)
            box([x, 0.057, 0.034], [0.031, 0.005, 0.001], DIAL, "755143")
    else:
        for i in range(3):
            with tr([0, 0.017, (i - 1) * 0.067], RY(0.12 * i - 0.16)):
                rod([-0.155, 0, 0], [0.135, 0, 0], 0.007, STEELWORK, "9c9b8d", 8, caps=True)
                rod([0.032, 0, 0], [0.15, 0, 0], 0.017, PHENOLIC, pick(FOLDERS), 12, caps=True)
                box([-0.128, 0, 0], [0.031, 0.018, 0.046], STEELWORK, "888574")


def framed(w, h, base):
    box([0, 0, 0.017], [w, h, 0.034], HARDWOOD, base)
    for s in (-1, 1):
        box([s * (w / 2 - 0.014), 0, 0.027], [0.026, h, 0.054], HARDWOOD, "64442b")
        box([0, s * (h / 2 - 0.014), 0.027], [w - 0.053, 0.026, 0.054], HARDWOOD, "774f33")
        for t in (-1, 1):
            rod(
                [s * (w / 2 - 0.014), t * (h / 2 - 0.015), 0.052],
                [s * (w / 2 - 0.014), t * (h / 2 - 0.015), 0.056],
                0.004,
                BRASS,
                BRONZE,
                caps=True,
            )


def pinboard(disorder):
    framed(1.43, 0.88, "8d6a42")
    for i in range(10):
        x = (i % 5 - 2) * 0.253
        y = (0.5 - i // 5) * 0.371
        if disorder > 0.5 and i == 8:
            continue
        w = rr(0.156, 0.213)
        h = rr(0.216, 0.318)
        with tr(
            [x + rr(-0.024, 0.024) * disorder, y + rr(-0.03, 0.03) * disorder, 0.037 + i * 0.00042],
            RZ(rr(-0.23, 0.23) * disorder),
        ):
            form(w, h, pick(STOCK))
            for s in (-1, 1):
                if s < 0 and i % 2:
                    continue
                ball([s * w * 0.358, h * 0.43, 0.003], 0.0075, ENAMEL, pick(FOLDERS), 8)
            if i in (0, 7):
                with tr([0.022, -0.021, 0.0012], RZ(0.085)):
                    sheet([0, 0, 0], 0.142, 0.096, CARDSTOCK, "dcce90")
                    sheet([0, 0.018, 0.0007], 0.096, 0.011, DIAL, "9c4938")


def dial():
    for z, r, c in ((0.04, 0.218, DARK), (0.055, 0.211, "866b46"), (0.058, 0.202, "ece4cd")):
        rod([0, 0, 0], [0, 0, z], r, ENAMEL, c, 48, caps=True)
    for i in range(60):
        with tr([0, 0, 0.059], RZ(i * tau / 60)):
            box(
                [0, 0.182, 0.001],
                [0.009 if not i % 5 else 0.003, 0.028 if not i % 5 else 0.011, 0.002],
                DIAL,
                INK,
            )
    for angle, length in ((-0.36, 0.161), (1.06, 0.105)):
        with tr([0, 0, 0.062], RZ(angle)):
            box([0, length * 0.4, 0], [0.012, length, 0.005], PHENOLIC, DARK)
    rod([0, 0, 0.06], [0, 0, 0.072], 0.015, BRASS, BRONZE, caps=True)


def fixture(kind, disorder):
    if kind == "board":
        pinboard(disorder)
    elif kind == "clock":
        dial()
    elif kind == "print":
        framed(0.69, 0.86, "c9bfac")
        sheet([0, 0, 0.036], 0.53, 0.71, CARDSTOCK, "889b9f")
        for i, c in enumerate(("9c7951", "616e5f", "3b594d")):
            y = -0.074 * i
            poly(
                [
                    (-0.264, -0.354),
                    (-0.264, y),
                    (-0.153, y + 0.097),
                    (-0.04, y - 0.045),
                    (0.172, y + 0.117),
                    (0.264, y),
                    (0.264, -0.354),
                ],
                0.037 + i * 0.001,
                0.0008,
                CARDSTOCK,
                c,
            )
    elif kind == "shelf":
        for y in (-0.257, 0.017):
            box([0, y, 0.124], [1.22, 0.031, 0.248], HARDWOOD, "81613e")
            for x in (-0.442, -0.11, 0.223):
                with tr([x, y + 0.016, 0.13], scale=0.81):
                    shelf_stock("books" if x < 0 else "bottles")
            for x in (-0.568, 0.568):
                box([x, 0, 0.044], [0.025, 0.572, 0.043], STEELWORK, PAINT)
    else:
        keys = kind == "hooks"
        framed(0.75 if keys else 1.12, 0.446 if keys else 0.604, PAINT)
        n = 8 if keys else 10
        for j in range(n):
            x = (j - (n - 1) / 2) * (0.081 if keys else 0.098)
            for y in (0.122, -0.048) if keys else (0.18,):
                sheet([x, y + 0.038, 0.036], 0.059, 0.024, CARDSTOCK, pick(STOCK))
                box([x, y + 0.038, 0.037], [0.023, 0.004, 0.001], DIAL, INK)
                rod([x, y, 0.03], [x, y, 0.081], 0.005, BRASS, BRONZE, caps=True)
                if rr(0, 1) < 0.12 + disorder * 0.26:
                    continue
                with tr([x, y - 0.009, 0.067], RZ(rr(-0.21, 0.21) * disorder)):
                    if keys:
                        with tr([0, 0, 0], RX(pi / 2)):
                            ring([0, 0, 0], 0.017, 0.002, BRASS, BRONZE, 12)
                        box([-0.014, -0.056, 0], [0.026, 0.076, 0.006], ENAMEL, pick(FOLDERS))
                        box([0.012, -0.056, 0], [0.009, 0.083, 0.005], BRASS, BRONZE)
                        box([0.017, -0.089, 0], [0.018, 0.012, 0.005], BRASS, BRONZE)
                    else:
                        rod([0, 0, 0], [0, -0.35, 0], 0.012, STEELWORK, "969383", 8, caps=True)
                        rod([0, -0.045, 0], [0, -0.17, 0], 0.025, LACQUER, pick(FOLDERS), 10, caps=True)
                        box([0, -0.34, 0], [0.061, 0.052, 0.036], STEELWORK, "8f8c7e")


def scraps(kind):
    if kind == "sheet":
        width, height = rr(0.14, 0.211), rr(0.191, 0.289)
        curl = rr(0.004, 0.045)

        def page(x, z):
            a = np.maximum(0, (x / width + z / height) - 0.38)
            return coord(x, 0.0006 + curl * a * a * 2 + 0.002 * np.square(x / width), z)

        x, z = np.meshgrid(np.linspace(-width / 2, width / 2, 8), np.linspace(height / 2, -height / 2, 9))
        grid(page(x, z), CARDSTOCK, pick(STOCK))
        for i in range(8):
            x, z = np.meshgrid(
                np.linspace(-width * 0.416, width * rr(0.15, 0.43), 5),
                [(-0.31 + i * 0.08) * height, (-0.31 + i * 0.08) * height - 0.002],
            )
            grid(page(x, z) + [0, 0.00048, 0], DIAL, "756f61")
    elif kind == "litter":
        for i in range(7):
            with tr([rr(-0.027, 0.027), 0.027, rr(-0.022, 0.022)], RY(rr(0, pi)) @ RX(rr(-1.3, 1.3))):
                box([0, 0, 0], [0.054, 0.003, 0.043], CARDSTOCK, colorvar("c6bfaa"))
    elif kind == "leaf":
        for i in range(4):
            with tr([rr(-0.043, 0.043), 0.001 + 0.0018 * i, rr(-0.044, 0.044)], RY(rr(0, tau))):
                t = np.linspace(0, 1, 7)[:, None]
                y = t * t * 0.013
                w = np.sin(pi * t) * 0.018 + 0.0005
                grid(
                    coord((t - 0.5) * 0.084, y + [0.008, 0, 0.005], w * [-1, 0, 1]),
                    SPUN,
                    pick(("5b3e22", "826233", "9a5720", "744927")),
                )
                rod([-0.046, 0.001, 0], [0.015, 0.007, 0], 0.0008, HARDWOOD, "896636", 4)
    else:
        fine = kind == "grit"
        for _ in range(18 if fine else 11):
            a = rr(0, tau)
            r = rr(0.004, 0.095)
            size = rr(0.002, 0.011) if fine else rr(0.008, 0.04)
            h = size * rr(0.13, 0.5)
            with tr([r * cos(a), 0, r * sin(a)], RX(-pi / 2)):
                pts = [
                    (rr(0.45, 1) * size * cos(j * tau / 6), rr(0.29, 1) * size * sin(j * tau / 6))
                    for j in range(6)
                ]
                poly(
                    pts,
                    h,
                    h,
                    CONCRETE if fine else LIME,
                    pick(("494239", "635843", "88765c"))
                    if fine
                    else pick(("887a63", "b4ac96", "6a8275", "bea883")),
                )


def build(pieces, disorder, soil):
    for data in pieces:
        piece = Piece.model_validate(data)
        seed(piece.seed)
        k = piece.kind
        with tr(piece.pos, RY(radians(piece.yaw)), scale=piece.scale):
            if k in ("hooks", "clock", "board", "shelf", "print", "rack"):
                fixture(k, disorder)
            elif k == "plant":
                plant()
            elif k in ("books", "tools", "bottles"):
                shelf_stock(k)
            elif k == "phone":
                phone()
            elif k == "organizer":
                organizer(disorder)
            elif k == "pencils":
                pencil_cup(disorder)
            elif k == "papers":
                documents(disorder)
            elif k == "boxes":
                for j in range(2):
                    with tr([0, 0.303 * j, 0], RY(rr(-0.18, 0.18) * disorder)):
                        box([0, 0.15, 0], [0.51, 0.3, 0.394], CARDSTOCK, colorvar("967246"))
                        box([0, 0.15, 0], [0.064, 0.303, 0.399], CARDSTOCK, "baa374")
                        sheet([-0.12, 0.164, 0.198], 0.134, 0.082, CARDSTOCK, pick(STOCK))
                        for y in (0.159, 0.174, 0.19):
                            sheet([-0.124, y, 0.199], rr(0.057, 0.104), 0.004, DIAL, INK)
            elif k in ("bin", "basket"):
                m, c = (TEXTILE, "91673f") if k == "basket" else (ZINC, "6d766c")
                lathe(
                    [0, 0, 0],
                    [(0, 0), (0.138, 0), (0.179, 0.391), (0.172, 0.396), (0.13, 0.017), (0, 0.017)],
                    m,
                    c,
                    24,
                    hard=True,
                )
                for y in (0.028, 0.303, 0.389):
                    ring([0, y, 0], 0.141 + y * 0.098, 0.006, m, c)
                if disorder > 0.5:
                    for _ in range(6):
                        with tr([rr(-0.081, 0.081), rr(0.326, 0.373), rr(-0.084, 0.084)], scale=1.38):
                            scraps("litter")
            else:
                scraps(k)
