"""Joinery and small props. All dimensions in metres, all contacts on y=0.

Wear is concentrated where hands, shoes, water and moving parts touch. We cut
the rim itself on chipped pottery. Marks on the work surface stay below the
packing tolerance and never change the silhouette used to place another item.
"""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..geo import *
from ..spec import Color, Record
from .finishes import (
    BRASS,
    CARDSTOCK,
    CERAMIC,
    ENAMEL,
    HARDWOOD,
    MASONRY,
    PORCELAIN,
    PUDDLE,
    STEELWORK,
    STONEWARE,
    ZINC,
    material,
)

Level = Annotated[float, Field(ge=0, le=1)]


class Stock(Record):
    wear: Level = 0.4


class Table(Stock):
    close_detail: bool = Field(False, strict=True, exclude_if=lambda v: not v)
    width: float = Field(2.16, ge=1.1, le=4.2)
    depth: float = Field(0.84, ge=0.56, le=1.5)
    height: float = Field(0.89, ge=0.25, le=1.35)
    joinery: Literal["metal", "timber"] = "metal"
    surface: Literal["hardwood", "enamel", "steelwork", "zinc", "porcelain"] = "hardwood"
    color: Color = "946841"
    frame: Color = "415c54"
    wet: Level = 0


class Stool(Stock):
    color: Color = "935d36"
    frame: Color = "41514b"
    height: float = Field(0.55, ge=0.32, le=0.87)


class Drawers(Stock):
    width: float = Field(1.14, ge=0.62, le=2.8)
    height: float = Field(1.47, ge=0.79, le=2.35)
    depth: float = Field(0.52, ge=0.36, le=0.87)
    surface: Literal["hardwood", "enamel", "steelwork", "zinc"] = "enamel"
    color: Color = "576862"
    rows: int = Field(5, ge=2, le=8, strict=True)
    columns: int = Field(2, ge=1, le=4, strict=True)


class Crate(Stock):
    color: Color = "a58058"
    bands: Color = "5a554a"
    width: float = Field(0.56, ge=0.32, le=1.2)


class Ledger(Stock):
    close_detail: bool = Field(False, strict=True, exclude_if=lambda v: not v)
    color: Color = "763e2e"
    count: int = Field(2, ge=1, le=7, strict=True)
    surface: Literal["leather", "textile", "cardstock"] = "leather"


class Crock(Stock):
    close_detail: bool = Field(False, strict=True, exclude_if=lambda v: not v)
    drink: Literal["water", "coffee", "tea"] = Field("water", exclude_if=lambda v: v == "water")
    shape: Literal["bowl", "mug", "jar", "pot", "bottle"] = "bowl"
    surface: Literal["porcelain", "ceramic", "enamel", "tinplate", "copper", "brass"] = "ceramic"
    color: Color = "b4734b"
    scale: float = Field(1.0, ge=0.4, le=2.4)
    liquid: bool = False

    @model_validator(mode="after")
    def beverage(self):
        if self.drink != "water":
            if "liquid" in self.model_fields_set and not self.liquid:
                raise ValueError("drink requires liquid")
            if "close_detail" in self.model_fields_set and not self.close_detail:
                raise ValueError("drink requires close_detail")
            self.liquid = self.close_detail = True
        return self


class Tap(Stock):
    color: Color = "a78656"
    surface: Literal["brass", "steelwork", "copper", "zinc"] = "brass"
    handle: Color = "963529"


class Lamp(Stock):
    color: Color = "355c53"
    lit: bool = True


def scar(center, a, b, m, c):
    """Irregular thin fan in the plane spanned by the two semi-axes."""
    f = np.linspace(0, tau, 11)[:-1, None]
    rim = center + (np.cos(f) * a + np.sin(f) * b) * np.random.uniform(0.54, 1, (10, 1))
    i = np.arange(10)
    triangles = np.column_stack((i * 0, i + 1, (i + 1) % 10 + 1))
    emit(np.vstack((center, rim)), triangles, unit(np.cross(a, b)), m, c, np.zeros((11, 2)))


def patina(center, half, wear, surface):
    """Work-worn front edges and varnish stripped along the grain."""
    wood = surface == HARDWOOD
    for _ in range(round(half * wear * 55)):
        p = center + X * rr(-half, half) + Y * rr(-0.004, 0.004) + Z * rr(0.00009, 0.00036)
        reach = rr(0.006, 0.037)
        scar(
            p,
            X * reach,
            Y * rr(0.001, 0.004),
            HARDWOOD if wood else STEELWORK,
            pick(("68462c", "be945d", "452c1c") if wood else ("934724", "4b3329", "b59069")),
        )


def timber_frame(w, d, h, frame, wear):
    """Knee-height trestle with proud tenons and two cross rails."""
    for side in (-1, 1):
        x = (w - 0.123) * side
        box((x, h - 0.097, 0), (0.084, 0.083, 2 * d - 0.094), HARDWOOD, frame, axis=2)
        box((0, h - 0.095, (d - 0.114) * side), (2 * w - 0.19, 0.059, 0.039), HARDWOOD, frame, axis=0)
        box((x, 0.024, 0), (0.081, 0.048, 2 * d - 0.117), HARDWOOD, tint(frame, 0.78), axis=2)
        for end in (-1, 1):
            z = end * (d - 0.114)
            box((x, h / 2 - 0.035, z), (0.075, h - 0.078, 0.09), HARDWOOD, colorvar(frame, 0.074))
            box((x + 0.039 * side, h - 0.096, z), (0.012, 0.039, 0.025), HARDWOOD, tint(frame, 1.26))
            for y in (0.028, h - 0.109):
                a = V(x + 0.036 * side, y, z + 0.023)
                rod(a, a + X * side * 0.006, 0.0071, HARDWOOD, tint(frame, 0.62), 11, caps=True)
        for _ in range(round(27 * wear)):
            scar(
                V(x + 0.0407 * side, rr(0.007, 0.043), rr(-d + 0.09, d - 0.09)),
                Y * rr(0.001, 0.006),
                Z * side * rr(0.008, 0.017),
                HARDWOOD,
                tint(frame, rr(0.54, 1.28)),
            )


def table(width, depth, height, surface, color, frame, wear, wet, joinery, close_detail=False):
    w, d, h = width / 2, depth / 2, height
    m = material(surface)
    # Continuous top. The ends and apron are separate stock. Recessed lines
    # run over the top, just inside the two long edge lippings.
    detailed = close_detail and m == HARDWOOD
    if detailed:
        from .closeups import worktop

        worktop(width, depth, h, color, wear, wet, joinery)
        if joinery == "timber":
            timber_frame(w, d, h, frame, wear)
            return
    elif joinery == "timber":
        for i in (-1, 0, 1):
            center = i * depth / 3
            c = colorvar(color, 0.047)
            box((0, h - 0.033, center), (width, 0.066, depth / 3 - 0.00094), m, c, axis=0, step=0.097)
        for side in (-1, 1):
            box((0, h - 0.012, side * depth / 6), (width - 0.03, 0.019, 0.006), m, tint(color, 0.43))
            with tr(V(0, h - 0.012, side * d), RY(0 if side > 0 else pi)):
                patina(O, w - 0.02, wear, m)
        timber_frame(w, d, h, frame, wear)
    else:
        box((0, h - 0.033, 0), (width, 0.066, depth), m, color, step=0.137)
    for s in (-1, 1) if joinery == "metal" else ():
        for j in (-1, 1):
            x, z = (w - 0.104) * s, (d - 0.102) * j
            box((x, (h - 0.066) / 2, z), (0.079, h - 0.066, 0.079), ENAMEL, frame)
            box((x, 0.03, z), (0.085, 0.06, 0.085), STEELWORK, "4c4032")
            for y in (h - 0.098, h - 0.155, 0.189):
                rod(V(x, y, z + j * 0.04), V(x, y, z + j * 0.049), 0.009, ZINC, "766852", 6)
            for _ in range(round(16 * wear)):
                p = V(x + rr(-0.032, 0.032), rr(0.069, 0.19), z + j * 0.0398)
                scar(
                    p, X * j * rr(0.003, 0.009), Y * rr(0.003, 0.011), STEELWORK, pick(("924728", "5a3924"))
                )
        box((0, h - 0.123, s * (d - 0.105)), (width - 0.24, 0.11, 0.052), ENAMEL, frame)
        box((s * (w - 0.104), h - 0.115, 0), (0.063, 0.092, depth - 0.21), ENAMEL, frame)
        box((s * (w - 0.104), 0.187, 0), (0.068, 0.06, depth - 0.21), ENAMEL, frame)
        if not detailed:
            box((0, h + 0.00009, s * (d - 0.04)), (width - 0.02, 0.00014, 0.001), m, tint(color, 0.42))
            with tr(V(0, h - 0.011, s * d), RY(0 if s > 0 else pi)):
                patina(O, w - 0.04, wear, m)
    if joinery == "metal":
        box((0, 0.186, 0), (width - 0.215, 0.051, 0.07), ENAMEL, frame)
    if detailed:
        return
    for _ in range(round(74 * wear)):
        origin = V(rr(-w + 0.11, w - 0.11), h + rr(0.00012, 0.00027), rr(-d * 0.96, d * 0.96))
        scar(
            origin,
            RY(rr(-0.42, 0.42)) @ X * rr(0.007, 0.095),
            -Z * rr(0.0005, 0.002),
            m,
            tint(color, pick((0.52, 1.24))),
        )
    for _ in range(round((wear + wet) * 5)):
        p = V(rr(-w + 0.13, w - 0.13), h + rr(0.00019, 0.00033), rr(-d + 0.11, d - 0.11))
        with tr(p, scale=1):
            r = rr(0.034, 0.082)
            f = rr(0, tau)
            ring(O, r, 0.0009, m, tint(color, 0.58), 34, 4, (f, f + rr(2, tau)))
            if rr(0, 1) < wet:
                scar(O + 0.00025 * Y, X * r * 1.35, -Z * r, PUDDLE, tint(color, 0.69))


def stool(color, frame, height, wear):
    h = height - 0.042
    lathe(
        O,
        [
            (0, h),
            (0.181, h),
            (0.19, h + 0.009),
            (0.19, height - 0.007),
            (0.182, height),
            (0.144, height),
            (0.102, height - 0.005),
            (0, height - 0.005),
        ],
        HARDWOOD,
        color,
        48,
        hard=True,
    )
    for i in range(4):
        axis = rad((i + 0.5) * pi / 2)
        a, b = axis * 0.213, axis * 0.124 + Y * h
        rod(a + Y * 0.012, b, 0.017, ENAMEL, frame, 12, caps=True)
        rod(a, a + 0.034 * Y, 0.022, STEELWORK, "38322c", 10, caps=True)
        p = axis * 0.158 + Y * height
        rod(p, p + Y * 0.0014, 0.0058, ZINC, "766655", caps=True)
    ring(Y * h * 0.37, 0.18, 0.01, ENAMEL, frame, 44, 8)
    for _ in range(round(52 * wear)):
        a = rr(0, tau)
        scar(
            rad(a) * rr(0.151, 0.174) + Y * (height + rr(0.00006, 0.00022)),
            tanx(a) * rr(0.007, 0.021),
            -rad(a) * 0.004,
            HARDWOOD,
            pick(("ab8756", "452812")),
        )


def drawers(width, height, depth, surface, color, rows, columns, wear):
    m = material(surface)
    box((0, height * 0.5, -0.024), (width - 0.05, height, depth - 0.048), m, tint(color, 0.4))
    for side in (-1, 1):
        box((side * (width - 0.025) / 2, height * 0.5, 0), (0.025, height, depth), m, color)
    box((0, height - 0.019, 0), (width + 0.014, 0.038, depth + 0.014), m, tint(color, 1.07))
    box((0, 0.038, 0), (width - 0.043, 0.076, depth + 0.003), m, tint(color, 0.78))
    dx, dy = (width - 0.055) / columns, (height - 0.122) / rows
    for i in range(columns):
        for j in range(rows):
            p = V((i + 0.5 - columns / 2) * dx, 0.079 + (j + 0.5) * dy, depth / 2 + rr(0.0, 0.024) * wear)
            with tr(p):
                box((0, 0, -0.022), (dx - 0.006, dy - 0.006, 0.044), m, colorvar(color, 0.074))
                # Card window, metal rim, cut paper label and scrawled ruled lines.
                t = dy * 0.196
                box((0, t, 0.002), (0.109, 0.035, 0.005), BRASS, "957046")
                box((0, t, 0.0047), (0.096, 0.024, 0.001), CARDSTOCK, colorvar("d9c699", 0.089))
                for line in range(2):
                    box(
                        (-0.011, t + (line - 0.5) * 0.009, 0.0054),
                        (rr(0.024, 0.063), 0.0015, 0.00045),
                        CARDSTOCK,
                        "6e5638",
                    )
                for side in (-1, 1):
                    a = V(0.043 * side, -t, 0)
                    rod(a, a + Z * 0.009, 0.012, BRASS, "99774c", 12, caps=True)
                    rod(a, a + Z * 0.033, 0.0065, BRASS, "846344", 8)
                    for _ in range(round(10 * wear)):
                        scar(
                            a + V(rr(-0.02, 0.02), rr(-0.012, 0.012), rr(0.00009, 0.00033)),
                            X * rr(0.003, 0.008),
                            Y * rr(0.001, 0.007),
                            m,
                            tint(color, rr(0.42, 0.83)),
                        )
                rod(V(-0.05, -t, 0.032), V(0.05, -t, 0.032), 0.008, BRASS, "b78d56", 12, caps=True)
                patina(Y * (dy / 2 - 0.012), dx * 0.42, wear, m)


def crate(width, color, bands, wear):
    with tr(scale=width / 0.56):
        box((0, 0.011, 0), (0.56, 0.022, 0.39), HARDWOOD, color)
        for side in (-1, 1):
            for end in (-1, 1):
                box((side * 0.238, 0.161, end * 0.152), (0.043, 0.29, 0.043), HARDWOOD, colorvar(color))
            for i in range(4):
                y = 0.056 + i * 0.073
                box((side * 0.27, y, 0), (0.02, 0.066, 0.35), HARDWOOD, colorvar(color, 0.15))
                box((0, y, side * 0.185), (0.56, 0.066, 0.02), HARDWOOD, colorvar(color, 0.15))
                for end in (-1, 1):
                    p = V(end * 0.24, y, side * 0.195)
                    rod(p, p + Z * side * 0.004, 0.0037, STEELWORK, "64472e", caps=True)
            for x in (-0.204, 0.204):
                box((x, 0.152, side * 0.196), (0.016, 0.304, 0.003), ZINC, bands)
            with tr(V(0, 0.294, side * 0.195), RY(0 if side > 0 else pi)):
                patina(O, 0.27, wear, HARDWOOD)


def ledger(color, count, wear, surface, close_detail=False):
    if close_detail:
        from .closeups import folios

        return folios(color, count, wear, surface)
    h = 0
    m = material(surface)
    for i in range(count):
        w, d, t = rr(0.17, 0.21), rr(0.25, 0.29), rr(0.017, 0.043)
        c = rgb(color) if i == count - 1 else colorvar(pick(("51352a", "334540", "483c33", color)))
        with tr(V(rr(-0.019, 0.019) if i else 0, h, rr(-0.013, 0.013) if i else 0), RY(rr(-0.136, 0.136))):
            for y in (0.002, t + 0.006):
                box((0, y, 0), (w, 0.004, d), m, c)
            for j in range(9):
                box(
                    (rr(-0.0012, 0.0012), 0.004 + (j + 0.5) * t / 9, 0),
                    (w - 0.006, t / 9, d - rr(0.007, 0.01)),
                    CARDSTOCK,
                    colorvar("cbbb96", 0.07),
                )
            a = V(-w / 2, t / 2 + 0.004, -d / 2)
            rod(a, a + Z * d, (t + 0.008) / 2, m, c, 18, caps=True)
            for z in (-0.112, -0.098, 0.098, 0.112):
                p = V(-w / 2, t / 2 + 0.004, z)
                rod(p, p + 0.002 * Z, (t + 0.009) / 2, BRASS, "b39057", 18)
            for _ in range(round(37 * wear)):
                scar(
                    V(rr(-w * 0.47, w * 0.47), t + 0.0081, rr(0.42, 0.49) * d * pick((-1, 1))),
                    X * rr(0.002, 0.009),
                    -Z * rr(0.0009, 0.002),
                    m,
                    colorvar("ae8357"),
                )
        h += t + 0.008


# radius, height, base radius, lip radius relative to belly
CROCKS = {
    "bowl": (0.157, 0.105, 0.069, 1),
    "mug": (0.046, 0.094, 0.036, 1),
    "pot": (0.115, 0.171, 0.071, 1),
    "jar": (0.078, 0.191, 0.05, 0.61),
    "bottle": (0.041, 0.264, 0.035, 0.37),
}


def crock(shape, surface, color, scale, liquid, wear, close_detail=False, drink="water"):
    if close_detail or drink != "water":
        from .closeups import pottery

        return pottery(CROCKS[shape], shape, surface, color, scale, liquid, wear, drink)
    r, h, foot, neck = CROCKS[shape]
    m, lip = STONEWARE if surface == "ceramic" else material(surface), r * neck
    with tr(scale=scale):
        lower = [(0, 0.006), (foot * 0.88, 0.006), (foot * 0.9, 0), (foot, 0), (foot, 0.006)]
        if neck < 1:
            lower += [
                (r * 0.96, h * 0.09),
                (r, h * 0.19),
                (r, h * 0.62),
                (r * 0.94, h * 0.71),
                (lip * 1.16, h * 0.813),
                (lip, h * 0.85),
            ]
        elif shape == "bowl":
            lower += [(r * 0.65, 0.021), (r * 0.798, 0.041), (r * 0.915, 0.066)]
        else:
            lower += [(foot + 0.004, 0.012), (r * 0.96, h * 0.78)]
        base = (lip * 0.98, h - 0.012)
        inner = lip - 0.005
        lathe(O, [*lower, base], m, color, 96)
        # One broken lip, not a decal. Both inner and outer walls follow the fracture.
        angles = np.linspace(0, tau, 97)[None, :]
        phi = rr(-0.49, 0.51)
        fracture = np.maximum(0, 1 - np.abs(np.sin((angles - phi) / 2)) / 0.107) ** 1.7
        chip = fracture * max(wear - 0.27, 0) * 0.0158
        chip *= 1 + 0.182 * np.cos(angles * 93) + 0.086 * np.sin(angles * 63)
        wall = np.array(
            [
                base,
                (lip + 0.001, h - 0.008),
                (lip + 0.002, h - 0.002),
                (lip, h),
                (inner, h - 0.0007),
                (inner - 0.001, h - 0.004),
                (inner - 0.001, h - 0.011),
            ]
        )
        radii, ys = wall[:, 0:1], wall[:, 1:2]
        ys = ys - chip * np.array([0, 0.47, 0.91, 1, 0.95, 0.72, 0])[:, None]
        shade = np.where((chip > 0.0006)[..., None], rgb("e8c495"), rgb(color))
        if m == STONEWARE:
            shade = np.broadcast_to(shade, (len(wall), angles.size, 3)).copy()
            shade[2:5, :, :] *= np.array([0.78, 0.73, 0.59])
        grid(
            coord(radii * np.sin(angles), ys, radii * np.cos(angles)),
            m,
            np.broadcast_to(shade, (len(wall), angles.size, 3)).reshape(-1, 3),
        )
        lathe(
            O,
            [
                wall[-1],
                *[(x - 0.006, y + 0.002) for x, y in lower[5:][::-1]],
                (foot * 0.86, 0.013),
                (0, 0.013),
            ],
            m,
            tint(color, 0.94),
            96,
        )
        if shape == "bowl" and m == STONEWARE:
            # Fine slip lines on the outside, just below the rim.
            for j in range(2):
                y = h - 0.0173 - j * 0.0039
                a, b = lower[-1], base
                radius = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])
                ring(Y * y, radius, 0.00093, m, tint(color, 0.479), 96, 5)
        if liquid:
            lathe(
                O,
                [
                    (inner - 0.001, h - 0.0114),
                    (inner - 0.002, h - 0.0131),
                    (inner - 0.004, h - 0.0134),
                    (0, h - 0.0134),
                ],
                PUDDLE,
                "819485",
                96,
            )
        if shape == "mug":
            rope(
                [
                    V(r - 0.003, h - 0.018, 0),
                    V(0.074, 0.076, 0),
                    V(0.077, 0.05, 0),
                    V(0.065, 0.029, 0),
                    V(0.039, 0.022, 0),
                ],
                0.007,
                m,
                color,
                12,
                6,
            )
        if shape in ("jar", "bottle"):
            ring(Y * (h * 0.354), r, 0.0015, m, tint(color, 0.65), 56)
        if shape == "pot":
            ring(Y * (h - 0.022), r * 0.975, 0.005, m, tint(color, 0.87), 56)
        for _ in range(round(22 * wear)):
            angle = rr(-pi, pi)
            ring(
                Y * rr(0.001, 0.005),
                foot,
                0.00077,
                MASONRY,
                pick(("3e442f", "a49a70")),
                n=6,
                span=(angle, angle + rr(0.03, 0.29)),
            )


def tap(color, surface, handle, wear):
    m = material(surface)
    lathe(
        O,
        [
            (0, 0),
            (0.059, 0),
            (0.059, 0.009),
            (0.054, 0.014),
            (0.028, 0.019),
            (0.023, 0.03),
            (0.021, 0.034),
            (0.021, 0.184),
            (0.029, 0.185),
            (0.029, 0.199),
            (0.031, 0.205),
            (0.029, 0.227),
            (0.023, 0.234),
            (0.018, 0.251),
            (0.008, 0.251),
            (0.008, 0.289),
        ],
        m,
        color,
        32,
        hard=True,
    )
    for i in range(3):
        a = rad(tau * i / 3) * 0.044 + Y * 0.012
        rod(a, a + 0.005 * Y, 0.005, ZINC, "766650", 8, caps=True)
    rod(Y * 0.23, Y * 0.246, 0.025, m, color, 6, caps=True)
    rope(
        [V(0, 0.213, 0), V(0, 0.215, 0.047), V(0, 0.207, 0.115), V(0, 0.19, 0.138), V(0, 0.164, 0.14)],
        0.015,
        m,
        color,
        18,
        5,
    )
    lathe(
        Z * 0.14,
        [
            (0.011, 0.172),
            (0.011, 0.148),
            (0.017, 0.148),
            (0.017, 0.166),
            (0.019, 0.17),
            (0.019, 0.177),
            (0.014, 0.178),
        ],
        m,
        color,
        32,
        hard=True,
    )
    for i in range(4):
        rod(Y * 0.283, Y * 0.281 + rad(pi / 2 * i) * 0.06, 0.006, ENAMEL, handle)
    ring(Y * 0.281, 0.061, 0.009, ENAMEL, handle, 40, 8)
    rod(Y * 0.282, Y * 0.296, 0.011, STEELWORK, "857049", 6, caps=True)
    for _ in range(round(wear * 87)):
        angle = rr(0, tau)
        y = rr(0.047, 0.181)
        oxide = pick(("547363", "4b705b", "492f24")) if m != STEELWORK else pick(("874428", "532d19"))
        scar(rad(angle) * 0.0213 + Y * y, tanx(angle) * rr(0.001, 0.004), Y * rr(0.001, 0.009), m, oxide)
    for _ in range(round(29 * wear)):
        a = rr(0, tau)
        ring(Z * 0.14 + Y * rr(0.148, 0.159), 0.0169, 0.00086, CERAMIC, "bfb293", 5, 4, (a, a + 0.41))


def lamp(color, lit, wear):
    lathe(
        O,
        [
            (0, 0),
            (0.117, 0),
            (0.117, 0.012),
            (0.104, 0.021),
            (0.081, 0.029),
            (0.028, 0.034),
            (0.022, 0.048),
            (0.009, 0.05),
        ],
        ENAMEL,
        color,
        40,
    )
    start, head = V(0, 0.035, 0), V(0, 0.415, 0.132)
    rope(
        [start, V(0, 0.22, -0.02), V(0, 0.41, 0.027), V(0, 0.436, 0.101), head],
        0.01,
        BRASS,
        "96754e",
        10,
        7,
    )
    for i in range(8):
        ring(Y * (0.052 + 0.006 * i) - Z * (i * 0.00094), 0.01, 0.002, BRASS, "67533a", 16)
    with tr(head, RX(-0.41)):
        lathe(
            O,
            [
                (0.117, -0.132),
                (0.114, -0.104),
                (0.078, -0.062),
                (0.042, -0.043),
                (0.03, -0.035),
                (0.03, 0),
                (0, 0),
            ],
            ENAMEL,
            color,
            48,
        )
        lathe(
            O, [(0.028, -0.041), (0.074, -0.066), (0.11, -0.105), (0.114, -0.132)], PORCELAIN, "dbcdae", 48
        )
        ring(-Y * 0.132, 0.116, 0.003, ENAMEL, color, 48)
        ball(-Y * 0.094, V(0.034, 0.051, 0.034), 5 if lit else PORCELAIN, "ffdb9c" if lit else "bbb5a0", 18)
    for _ in range(round(25 * wear)):
        a = rr(0, tau)
        ring(Y * rr(0.001, 0.012), 0.1171, 0.0007, STEELWORK, "b78d59", 6, 4, (a, a + 0.17))
