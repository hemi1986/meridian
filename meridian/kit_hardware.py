"""Parametric hardware for stock kits. +Y up, +Z front. All dimensions in metres."""

from math import pi, radians, sin, tau
from typing import Annotated, ClassVar, Literal

import mapbox_earcut
import numpy as np
from pydantic import Field, model_validator

from . import geo
from .generators import forming, hardware
from .motion import rigid
from .spec import Record

Dimension = Annotated[float, Field(ge=0.005, le=20, strict=True)]
Fine = Annotated[float, Field(ge=0.0006, le=0.25, strict=True)]


class Component(Record):
    """Geometry shares its mounting frames with the compiler and kit-library."""

    accents: ClassVar[dict[str, tuple[str, str]]] = {}

    def sockets(self):
        return {}


def corners(w, d, inset, y, prefix):
    return {
        f"{prefix}-{side}-{end}": rigid((i * (w / 2 - inset), y, j * (d / 2 - inset)))
        for i, side in [(-1, "left"), (1, "right")]
        for j, end in [(1, "front"), (-1, "back")]
    }


class Tray(Component):
    """Hollow pressed tray. Underside at Y=0, usable floor at 'well'. Matching foot and post mounts."""

    kind: Literal["tray"] = "tray"
    size: tuple[Dimension, Dimension, Dimension] = (0.66, 0.045, 0.44)
    corner: Dimension = 0.035
    gauge: Fine = 0.0024
    inset: Dimension = Field(0.055, description="Corner mount offset from each outside edge")

    @model_validator(mode="after")
    def valid(self):
        w, h, d = self.size
        if not (3 * self.gauge < self.corner <= self.inset < min(w, d) / 2 and h > 4 * self.gauge):
            raise ValueError(
                "tray needs room for its fold and mounts: 3*gauge < corner <= inset < half span, height > 4*gauge"
            )
        return self

    def sockets(self):
        w, h, d = self.size
        return dict(
            base=rigid(),
            well=rigid(geo.Y * self.gauge),
            lip=rigid(geo.Y * h),
            right=rigid([w / 2, h / 2, 0], geo.RY(pi / 2)),
            left=rigid([-w / 2, h / 2, 0], geo.RY(-pi / 2)),
            front=rigid([0, h / 2, d / 2]),
            back=rigid([0, h / 2, -d / 2], geo.RY(pi)),
            **corners(w, d, self.inset, 0, "foot"),
            **corners(w, d, self.inset, self.gauge, "post"),
        )

    def draw(self, m, c, accents, *, dense=False):
        w, h, d = self.size
        t = self.gauge
        b = min(self.corner * 0.78, h * 0.49, 5 * t)
        a = np.linspace(0, pi / 2, 6)
        arc = np.c_[np.sin(a), np.cos(a)]
        # Follow the outer bottom fillet, over the rolled rim, back down to the inside floor.
        u = np.linspace(0, pi, 9)
        profile = np.vstack(
            [
                [b, b] - b * arc,
                np.c_[t * 0.5 * (1 - np.cos(u)), h - t * 0.5 * (1 - np.sin(u))],
                [b, b] - (b - t) * arc[::-1],
            ]
        )
        if dense:
            # Subdivide only the two long returns. Preserve the two fillets and the roll.
            side = np.linspace(b, h - 0.5 * t, 8)[1:-1]
            profile = np.vstack(
                (
                    profile[:6],
                    np.c_[side * 0, side],
                    profile[6:-6],
                    np.c_[side * 0 + t, side[::-1]],
                    profile[-6:],
                )
            )
        with geo.tr(geo.O, geo.RX(-pi / 2)):
            forming.draw(
                geo.O,
                (w, d),
                self.corner,
                profile,
                m,
                c,
                segments=7,
                flats=54 if dense else 5,
                divisions=61 if dense else 1,
            )


class Cushion(Component):
    """Rounded upholstered pad with two continuous piping seams. Y=0 is the support plane."""

    kind: Literal["cushion"] = "cushion"
    size: tuple[Dimension, Dimension, Dimension] = (0.55, 0.072, 0.45)
    corner: Dimension = 0.045
    piping: Fine = 0.0022
    accents = dict(seam=("leather", "564638"))

    @model_validator(mode="after")
    def valid(self):
        w, h, d = self.size
        if not 4 * self.piping < self.corner < min(w, d) / 2 or h <= 10 * self.piping:
            raise ValueError("piping requires corner > 4*piping and height > 10*piping")
        return self

    def sockets(self):
        w, h, d = self.size
        return dict(
            base=rigid(),
            top=rigid(geo.Y * h),
            left=rigid(-geo.X * w / 2),
            right=rigid(geo.X * w / 2),
            front=rigid(geo.Z * d / 2),
            back=rigid(-geo.Z * d / 2),
        )

    def draw(self, m, c, accents, *, dense=False):
        w, h, d = self.size
        t = self.piping
        with geo.tr(geo.O, geo.RX(-pi / 2)):
            # Allow for the welt so even a tilted row of pads keeps its nominal width.
            radius = self.corner - t
            size = (w - 2 * t, d - 2 * t)
            forming.press(
                geo.Z * h / 2,
                (*size, h),
                radius,
                m,
                c,
                lip=min(radius * 0.73, h * 0.22),
                segments=9,
                flats=42 if dense else 6,
                returns=6,
                divisions=48 if dense else 1,
            )
            a = np.linspace(0, tau, 13)
            for z in [h * 0.22, h * 0.78]:
                section = np.c_[-t * np.cos(a), z + t * np.sin(a)]
                section[-1] = section[0]
                forming.draw(
                    geo.O, size, radius, section, *accents["seam"], segments=9, flats=42 if dense else 6
                )


class Caster(Component):
    """Trailing swivel caster. Place 'mount' against a chassis. The rubber runs on Y=0."""

    kind: Literal["caster"] = "caster"
    height: float = Field(0.113, ge=0.035, le=0.7, strict=True)
    swivel: float = Field(0, ge=-360, le=360, strict=True)
    accents = dict(tyre=("vulcanized", "282624"), hub=("brightwork", "b8b1a1"))

    def sockets(self):
        h = self.height
        r = geo.RY(radians(self.swivel))
        return dict(
            mount=rigid(geo.Y * h),
            axle=rigid(r @ [0, 0.345 * h, -0.20 * h], r @ geo.RY(pi / 2)),
            contact=rigid(r @ [0, 0, -0.20 * h], r),
        )

    def draw(self, m, c, accents):
        h = self.height
        hub = accents["hub"]
        with geo.tr(geo.Y * (0.97 * h), geo.RX(-pi / 2)):
            forming.press(geo.O, np.array([0.56, 0.56, 0.06]) * h, 0.08 * h, m, c, 0.014 * h, 5)
            for a in [-1, 1]:
                for b in [-1, 1]:
                    with geo.tr(h * (0.19 * a * geo.X + 0.19 * b * geo.Y)):
                        hardware.drum(0.042 * h, -0.064 * h, -0.028 * h, *hub, 6)
            hardware.drum(0.191 * h, -0.101 * h, -0.029 * h, *hub, 32)
            hardware.drum(0.166 * h, -0.173 * h, -0.093 * h, m, c, 32)
        with geo.tr(geo.O, geo.RY(radians(self.swivel)) @ geo.RY(pi / 2)):
            # Trailing fork and crown. Local X runs towards world -Z.
            geo.box(geo.Y * 0.799 * h, np.array([0.293, 0.056, 0.365]) * h, m, c)
            cheek = (
                np.array(
                    [
                        [-0.146, 0.82],
                        [0.145, 0.82],
                        [0.30, 0.411],
                        [0.30, 0.338],
                        [0.268, 0.27],
                        [0.19, 0.249],
                        [0.122, 0.278],
                        [0.08, 0.373],
                        [-0.146, 0.69],
                    ]
                )
                * h
            )
            for z in [0.183, -0.14]:
                geo.poly(cheek, z * h, 0.043 * h, m, c)
            with geo.tr([0.20 * h, 0.345 * h, 0]):
                section = (
                    np.array(
                        [
                            [0.221, -0.096],
                            [0.309, -0.096],
                            [0.337, -0.079],
                            [0.345, -0.05],
                            [0.345, 0.05],
                            [0.337, 0.079],
                            [0.309, 0.096],
                            [0.221, 0.096],
                            [0.221, -0.096],
                        ]
                    )
                    * h
                )
                forming.spin(section, *accents["tyre"], 48)
                hardware.drum(0.229 * h, -0.083 * h, 0.083 * h, m, c, 48)
                hardware.drum(0.103 * h, -0.147 * h, 0.147 * h, *hub, 28)
                hardware.drum(0.059 * h, -0.213 * h, 0.213 * h, *hub, 6)
                for side in (-1, 1):
                    forming.bead(0.19 * h, side * 0.084 * h, 0.014 * h, *hub, 40, 6)
                    hardware.collar(0.081 * h, 0.187 * h * side, 0.026 * h, 0.014 * h, *hub, 18)


class Handwheel(Component):
    """Spoked control wheel. The hub and bore run along local Z."""

    kind: Literal["handwheel"] = "handwheel"
    radius: float = Field(0.132, ge=0.024, le=1.5, strict=True, description="Outside radius including rim")
    spokes: int = Field(5, ge=3, le=10, strict=True)
    accents = dict(hub=("cast", "64645b"))

    def sockets(self):
        r = self.radius
        return dict(
            hub=rigid(),
            front=rigid(0.174 * r * geo.Z),
            back=rigid(-0.174 * r * geo.Z),
            grip=rigid([0, 0.915 * r, 0.085 * r]),
        )

    def draw(self, m, c, accents):
        r = self.radius
        forming.bead(0.915 * r, 0, 0.085 * r, m, c, 88, 14)
        for orient in hardware.radial(self.spokes):
            with geo.tr(geo.O, orient):
                geo.rod(0.17 * r * geo.Y, 0.918 * r * geo.Y, [0.054 * r, 0.037 * r], m, c, 12)
        forming.turn(
            [[-0.174 * r, 0.205 * r], [0.174 * r, 0.205 * r]], 0.09 * r, 0.022 * r, *accents["hub"], 48
        )
        for side in (-1, 1):
            forming.bead(0.155 * r, 0.17 * r * side, 0.013 * r, m, c, 32, 8)


class Pull(Component):
    """Bent handle with two collars. Base plane XY, grip runs along X in front of the panel."""

    kind: Literal["pull"] = "pull"
    span: Dimension = 0.19
    reach: Dimension = 0.048
    radius: Fine = 0.008
    accents = dict(collar=("brass", "ab905f"))

    @model_validator(mode="after")
    def valid(self):
        if self.span <= 6 * self.radius or self.reach <= 4 * self.radius:
            raise ValueError("handle requires span > 6 radii and reach > 4 radii")
        return self

    def sockets(self):
        return dict(
            left=rigid(-0.5 * self.span * geo.X),
            right=rigid(0.5 * self.span * geo.X),
            grip=rigid(self.reach * geo.Z),
            base=rigid(),
        )

    def draw(self, m, c, accents, *, dense=False):
        x, z, r = self.span / 2, self.reach, self.radius
        b = min(0.61 * z, 2.7 * r)
        a = np.linspace(0, pi / 2, 10)
        left = np.vstack(
            [[-x, 0, 0], np.c_[-x + b - b * np.cos(a), np.zeros_like(a), z - b + b * np.sin(a)]]
        )
        path = np.vstack([left, left[::-1] * [-1, 1, 1]])
        if dense:
            path = np.vstack((left, np.linspace(left[-1], path[len(left)], 25)[1:-1], path[len(left) :]))
        geo.tube(path, r, m, c, 16, caps=True, up=geo.Y)
        for side in (-1, 1):
            with geo.tr(geo.X * side * x):
                hardware.drum(1.76 * r, 0, 0.52 * r, *accents["collar"], 32)
                hardware.drum(1.24 * r, 0.48 * r, 1.05 * r, *accents["collar"], 32)


class Hinge(Component):
    """Two hinge leaves joined by alternating knuckles and a pin. Axis Y, right leaf turns to +Z."""

    kind: Literal["hinge"] = "hinge"
    length: float = Field(0.12, ge=0.035, le=1.5, strict=True)
    opening: float = Field(0, ge=0, le=170, strict=True)
    accents = dict(pin=("brightwork", "9d9b8e"), screw=("brass", "ad946d"))

    def sockets(self):
        l = self.length
        r = geo.RY(-radians(self.opening))
        return dict(
            pin=rigid(),
            left=rigid([-0.31 * l, 0, -0.073 * l]),
            right=rigid(r @ [0.31 * l, 0, -0.073 * l], r),
        )

    def draw(self, m, c, accents):
        l = self.length
        # The pin runs through each of the five bored sleeves.
        geo.rod(-geo.Y * l * 0.5, geo.Y * l * 0.5, 0.029 * l, *accents["pin"], 24, caps=True)
        for sign in (-1, 1):
            with geo.tr(geo.O, geo.RY(-radians(self.opening) if sign > 0 else 0)):
                with geo.tr([0.31 * l * sign, 0, -0.054 * l]):
                    forming.press(geo.O, np.array([0.428, 0.97, 0.038]) * l, 0.041 * l, m, c, 0.01 * l, 6)
                    for y in [-0.338, 0, 0.338]:
                        with geo.tr(geo.Y * y * l):
                            hardware.drum(0.049 * l, 0.018 * l, 0.034 * l, *accents["screw"], 24)
                            # Dark slot flush on the screw face.
                            geo.box(
                                0.034 * l * geo.Z,
                                np.array([0.067, 0.011, 0.002]) * l,
                                accents["screw"][0],
                                "312c2b",
                            )
                for i in range(-2, 3):
                    if (i % 2 == 0) != (sign < 0):
                        continue
                    center = 0.194 * i * l * geo.Y
                    geo.box(
                        center + [0.063 * l * sign, 0, -0.05 * l], np.array([0.11, 0.182, 0.033]) * l, m, c
                    )
                    with geo.tr(center, geo.RX(-pi / 2)):
                        forming.turn(
                            [[-0.094 * l, 0.074 * l], [0.094 * l, 0.074 * l]],
                            0.031 * l,
                            0.006 * l,
                            m,
                            c,
                            24,
                        )
        for sign in (-1, 1):
            geo.rod(
                0.484 * l * sign * geo.Y, 0.50 * l * sign * geo.Y, 0.05 * l, *accents["pin"], 22, caps=True
            )


class Flange(Component):
    """Round faceplate with rolled edges, optional centre bore and evenly spaced real through holes."""

    kind: Literal["flange"] = "flange"
    radius: Dimension = 0.24
    depth: Dimension = 0.037
    edge: Fine = 0.002
    bore: float = Field(0.04, ge=0, le=20, strict=True)
    holes: int = Field(6, ge=1, le=48, strict=True)
    pitch_radius: Dimension = 0.155
    hole_radius: Fine = 0.046

    @model_validator(mode="after")
    def valid(self):
        r, b, e = self.pitch_radius, self.hole_radius, self.edge
        if self.depth <= 2 * e or r + b + 2 * e >= self.radius or (0 < self.bore < 0.0006):
            raise ValueError("flange edge, thickness or bore does not fit the blank")
        if r - b <= self.bore + 2 * e or (self.holes > 1 and r * sin(pi / self.holes) <= b + e):
            raise ValueError("flange openings need a flat strip between their rolled edges")
        return self

    def centers(self):
        return [r @ geo.Y * self.pitch_radius for r in hardware.radial(self.holes)]

    def sockets(self):
        points = {f"hole-{i + 1}": rigid(p) for i, p in enumerate(self.centers())}
        return dict(front=rigid(geo.Z * self.depth / 2), back=rigid(-geo.Z * self.depth / 2), **points)

    def draw(self, m, c, accents, *, dense=False):
        # Front and back use exactly the same boundary vertices as the fillets.
        loops = []

        def wall(pos, r, inside, n):
            sign = -1 if inside else 1
            a = np.linspace(0, pi / 2, 5)
            bottom = np.c_[
                r - sign * self.edge * (1 - np.sin(a)), -self.depth / 2 + self.edge * (1 - np.cos(a))
            ]
            with geo.tr(pos):
                forming.spin(np.vstack((bottom, bottom[::-1] * [1, -1])), m, c, n, flip=inside)
            alpha = np.linspace(0, tau, n + 1)[:-1]
            loops.append(np.c_[np.cos(alpha), np.sin(alpha)] * bottom[0, 0] + pos[:2])

        wall(geo.O, self.radius, False, 112)
        if self.bore:
            wall(geo.O, self.bore, True, 48)
        for p in self.centers():
            wall(p, self.hole_radius, True, 48)
        if dense:
            cap, f = forming.sampled_face(loops, 54)
        else:
            cap = np.vstack(loops)
            ends = np.cumsum([len(x) for x in loops], dtype=np.uint32)
            f = mapbox_earcut.triangulate_float64(cap, ends).reshape(-1, 3)
        for side in (-1, 1):
            geo.emit(geo.coord(*cap.T, side * self.depth / 2), f, geo.Z, m, c, cap, flip=side < 0)


COMPONENTS = (Tray, Caster, Pull, Handwheel, Hinge, Cushion, Flange)
HardwareShape = Tray | Caster | Pull | Handwheel | Hinge | Cushion | Flange
