"""Closed, oriented boundaries for glass, liquid, and air. All dimensions in metres."""

from math import tau
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from ..geo import coord, grid, lathe, ring, tr, unit
from ..spec import Color, Record
from .finishes import CARDSTOCK, DIAL, HARDWOOD, MENISCUS, OPTICAL_GLASS, PHENOLIC, WET_GLASS


class Vessel(Record):
    shape: Literal["bottle", "jar", "tumbler"] = "bottle"
    height: float = Field(0.264, ge=0.045, le=1.5)
    diameter: float = Field(0.082, ge=0.022, le=0.7)
    thickness_mm: float = Field(2.4, ge=0.5, le=18)
    color: Color = Field("edfdf9", description="sRGB transmission through 10 mm of glass.")
    ior: float = Field(1.52, ge=1.1, le=2.0)
    roughness: float = Field(0.014, ge=0, le=0.45)
    wear: float = Field(0.05, ge=0, le=1)
    fill: float = Field(
        0, ge=0, le=1, description="Fraction of usable inside height. The lip remains clear."
    )
    liquid_color: Color = Field("f6fdff", description="sRGB transmission through 50 mm of liquid.")
    cap: Literal["none", "cork", "screw"] = "none"
    label: bool = Field(False, strict=True)
    scale: float = Field(1.0, ge=0.4, le=2.4)
    close_detail: bool = Field(False, strict=True, exclude_if=lambda x: not x)

    @model_validator(mode="after")
    def room(self):
        if self.thickness_mm * 0.001 > min(self.diameter * 0.105, self.height * 0.06):
            raise ValueError("glass thickness leaves no usable neck or base")
        if self.cap != "none" and self.shape == "tumbler":
            raise ValueError("use an open tumbler or a lidded bottle or jar")
        return self

    def level(self):
        wall = self.thickness_mm * 0.001
        return 2.5 * wall + self.fill * (self.height - 4.5 * wall)


def cues(modifiers):
    """Use only the bottle's own descriptors. Explicit guide fields win."""
    from ..artdirection import FILL_TINTS, matches

    out = {}
    for context in modifiers:
        for word in context:
            if word in FILL_TINTS:
                out.setdefault("fill", 0.65)
                out["liquid_color"] = FILL_TINTS[word]
            if matches(word, "braun* bernstein* amber brown"):
                out["color"] = "e58431"
            if matches(word, "gruen* green"):
                out["color"] = "7ac48e"
            if matches(word, "blau* blue"):
                out["color"] = "678fdf"
            if matches(word, "klar* clear transparent*"):
                out["color"] = "f7fffd"
            if matches(word, "matt* milchig* frosted"):
                out["roughness"] = 0.31
            if matches(word, "halbvoll* halbgefuellt* half-filled half-full"):
                out["fill"] = 0.5
            if matches(word, "voll volle voller vollen volles gefuellt* filled full"):
                out.setdefault("fill", 0.88)
            if matches(word, "leer leere leerer leeren leeres empty"):
                out["fill"] = 0
            if matches(word, "verkork* corked"):
                out["cap"] = "cork"
            if matches(word, "verschloss* sealed capped"):
                out["cap"] = "screw"
    return out


def shell(rows, slot, color, ior, roughness, sides):
    # A radius/height profile with angle-bisecting normals. Shared positions
    # along the seam prevent an air gap between wet and dry wall triangles.
    profile = np.array(rows, float)
    segments = unit(np.diff(profile, axis=0))
    dr, dy = np.vstack((segments[0], unit(segments[:-1] + segments[1:]), segments[-1])).T
    angles = np.linspace(0, tau, sides + 1)[None, :]
    x, z = np.sin(angles), np.cos(angles)
    x[0, -1] = 0.0
    pos = coord(profile[:, :1] * x, profile[:, 1:2], profile[:, :1] * z)
    normal = coord(dy[:, None] * x, -dr[:, None], dy[:, None] * z)
    grid(pos, slot, color, uv=(ior, roughness), n=normal)


def vessel(**params):
    spec = Vessel.model_validate(params)
    with tr(scale=spec.scale):
        build(spec, 128 if spec.close_detail else 72)


def build(spec, sides):
    r, h, t = spec.diameter * 0.5, spec.height, spec.thickness_mm * 0.001
    narrow = spec.shape == "bottle"
    neck = r * {"bottle": 0.415, "jar": 0.88, "tumbler": 1.0}[spec.shape]
    radius = min(t * 0.61, r * 0.05)
    # Rounded heel, pressed shoulder, neck bead, rolled lip and thickened base.
    outer = [
        (0, 0),
        (0.78 * r, 0),
        (0.91 * r, 0),
        (0.969 * r, 0.46 * t),
        (0.994 * r, t),
        (r, 2 * t),
        (r, 3 * t),
    ]
    if spec.shape != "tumbler":
        y = h * (0.61 if narrow else 0.725)
        span = h * 0.21 if narrow else h * 0.075
        for u, w in ((0, 0), (0.16, 0.035), (0.34, 0.21), (0.68, 0.81), (0.86, 0.975), (1, 1)):
            outer.append((r + (neck - r) * w, y + u * span))
    else:
        outer.append((r, h * 0.8))
    # Clamp the bead for very short bottles.
    step = min(t, h * 0.032)
    if spec.shape != "tumbler":
        outer.extend(
            [
                (neck, h - 4 * step),
                (neck + 0.62 * t, h - 3.55 * step),
                (neck + 0.64 * t, h - 1.42 * step),
                (neck, h - 0.98 * step),
            ]
        )
    outer.extend(
        [
            (neck, h - 0.52 * step),
            (neck - 0.17 * t, h - 0.12 * step),
            (neck - 0.51 * t, h),
            (neck - 0.85 * t, h - 0.105 * step),
            (neck - t, h - 0.5 * step),
        ]
    )
    inner = [(0, 2.5 * t), (r - 1.72 * t, 2.5 * t), (r - 1.23 * t, 2.68 * t), (r - t, 3.35 * t)]
    if spec.shape != "tumbler":
        inner.extend((x - t, y0 - 0.4 * t) for x, y0 in outer[7:13])
    inner.append((neck - t, h - 0.5 * step))
    rough = min(0.49, spec.roughness + 0.047 * spec.wear)
    if spec.fill > 0:
        level = spec.level()
        # A genuine three-material junction. No coincident liquid side wall.
        split = next(i for i, row in enumerate(inner) if row[1] > level)
        a, b = inner[split - 1], inner[split]
        contact = a[0] + (b[0] - a[0]) * (level - a[1]) / (b[1] - a[1])
        edge = (contact, level)
        wet = inner[:split]
        if level > a[1] + 1.0e-7:
            wet.append(edge)
        shell(wet[::-1], WET_GLASS, spec.liquid_color, spec.ior, 0.009, sides)
        inner = [edge, *inner[split:]]
        capillary = min(radius, 0.0011, (level - 2.5 * t) * 0.35, contact * 0.12)
        top = [
            edge,
            (contact - 0.25 * capillary, level - 0.68 * capillary),
            (contact - 1.3 * capillary, level - capillary),
            (0, level - capillary),
        ]
        shell(top, MENISCUS, spec.liquid_color, 1.333, 0.008, sides)
    shell([*outer, *inner[-2::-1]], OPTICAL_GLASS, spec.color, spec.ior, rough, sides)
    if spec.cap == "screw":
        high = h + 0.0019
        lip = neck + t * 0.87
        lathe(
            [0, 0, 0],
            [(lip, h - 4.3 * step), (lip, high - 0.001), (lip - 0.001, high), (0, high)],
            PHENOLIC,
            "393330",
            sides,
            hard=True,
        )
        for k in range(3):
            ring([0, high - (1.4 + k * 0.62) * step, 0], lip, 0.00042, PHENOLIC, "534b42", sides, 6)
    if spec.cap == "cork":
        lip = neck - t
        lathe(
            [0, 0, 0],
            [
                (0, h - 1.56 * t),
                (lip * 0.97, h - 1.56 * t),
                (lip * 0.99, h),
                (lip * 1.07, h + 2.9 * t),
                (lip, h + 3.3 * t),
                (0, h + 3.3 * t),
            ],
            HARDWOOD,
            "a37c55",
            sides,
            hard=True,
        )
    if spec.label:
        # Rounded stock and oxide-coloured rules stand slightly proud of the shell.
        for bottom, top, ang, offset, stock, color in [
            (0.205, 0.529, 1.41, 0.00032, CARDSTOCK, "d9c9a9"),
            (0.456, 0.481, 1.38, 0.00052, DIAL, "903b2b"),
            (0.24, 0.248, 1.35, 0.00052, DIAL, "933e2e"),
            (0.369, 0.402, 0.61, 0.00054, DIAL, "433933"),
            (0.302, 0.312, 0.79, 0.00054, DIAL, "665545"),
            (0.276, 0.284, 0.48, 0.00054, DIAL, "665545"),
        ]:
            lathe(
                [0, 0, 0],
                [(r + offset, h * bottom), (r + offset, h * top)],
                stock,
                color,
                max(20, sides // 2),
                angle=(-ang, ang),
            )
