"""Only files from this package can register geometry. Params always cross a typed boundary."""

from dataclasses import dataclass
from math import dist, hypot
from typing import Annotated, Literal

from pydantic import Field, model_validator

from . import glb, plate
from .generators import hardware as hw
from .generators import observatory, props, recorder, station, vehicles, works
from .skin import ActorSpec
from .spec import Color, Point, Pose, Record, RefId


class Empty(Record):
    pass


class HallFinish(Record):
    wall: Color = "b9ac92"
    stripe: Color = "376366"
    frame: Color = "45494a"
    windows: bool = True


class EngineHall(HallFinish):
    width: float = Field(10, ge=6, le=36)
    depth: float = Field(12, ge=6, le=60)
    height: float = Field(5.2, ge=3.4, le=12)


class WaterPump(Record):
    color: Color = "366462"
    tag: str = Field("P-14", pattern=r"^[A-Z0-9-]{1,9}$")


class Handwheel(Record):
    radius: float = Field(0.201, ge=0.075, le=0.34)
    spokes: int = Field(5, ge=3, le=10, strict=True)
    color: Color = "b93823"


class SwitchGrip(Record):
    color: Color = "ae3b24"


class SignalLight(Record):
    color: Color = "ffb642"


class ToolCase(Record):
    color: Color = "586049"
    tag: str = Field("SPARES", pattern=r"^[A-Z0-9-]{1,12}$")


class Prop(Record):
    source: RefId
    origin: Literal["authored", "center", "base"] = "authored"
    scale: float = Field(1.0, gt=0.00001, le=500)


Pack = Annotated[float, Field(ge=0.052, le=0.115)]


class TapeDeck(Record):
    left: Pack = 0.093
    right: Pack = 0.071
    wood: Color = "784226"
    paint: Color = "424e4c"
    stripe: Color = "c8432a"


class TapeReel(Record):
    pack: Pack = 0.093
    finish: Color = "c7c9c7"
    tape: Color = "43281f"
    stripes: Color = "b63a24"


class MixingRoom(Record):
    finish: Color = "61341f"
    felt: Color = "303331"


class Console(Record):
    width: float = Field(2.27, ge=2.0, le=3.6)
    accent: Color = "2c9294"
    monitor: bool = True


class Observation(Record):
    width: float = Field(1.44, ge=1.05, le=2.75)
    height: float = Field(1.21, ge=0.92, le=1.90)
    corner: float = Field(0.325, ge=0.16, le=0.52)
    accent: Color = "338c8a"
    bay: str = Field("07", pattern=r"^[0-9A-Z]{2}$")

    @model_validator(mode="after")
    def fits(self):
        if self.corner * 2 + 0.12 >= min(self.width, self.height):
            raise ValueError("leave room for shutter retention")
        return self


class Ring(Record):
    radius: float = Field(72.0, ge=48, le=168)
    sectors: int = Field(48, ge=24, le=144)
    spokes: int = Field(5, ge=3, le=12)
    phase: float = Field(11.0, ge=-360, le=360)

    @model_validator(mode="after")
    def chord(self):
        if not 6 <= hw.tau * (self.radius - 2.8) / self.sectors <= 14:
            raise ValueError("select sectors so each habitat segment is 6–14 metres wide")
        return self


class Terminal(Record):
    spacing: float = Field(8.2, ge=7.6, le=16)


class Power(Record):
    span: float = Field(115.0, ge=75, le=210)
    panels: int = Field(4, ge=1, le=10)
    tilt: float = Field(-26.0, ge=-90, le=90)

    @model_validator(mode="after")
    def fit(self):
        if self.span - 6.1 - (self.panels - 1) * 11.3 < 45:
            raise ValueError("solar panels overlap radiators")
        return self


class Port(Record):
    code: str = Field("A1", pattern=r"^[A-Z][0-9]$")


class Tug(Record):
    code: str = Field("HT-04", pattern=r"^[A-Z0-9-]{1,5}$")


class Ferry(Record):
    code: str = Field("AURORA", pattern=r"^[A-Z0-9-]{1,7}$")


class Truss(Record):
    length: float = Field(12.0, ge=1, le=240)
    width: float = Field(2.0, ge=0.12, le=25)
    height: float = Field(2.0, ge=0.12, le=25)
    bays: int = Field(6, ge=1, le=64)
    gauge: float = Field(0.078, gt=0.01, le=0.68)
    cap: Color = hw.SILVER
    cross: Color = hw.DURAL


class Dish(Record):
    r: float = Field(1.0, ge=0.1, le=30)


class Array(Record):
    w: float = Field(4.0, ge=0.5, le=100)
    h: float = Field(8.0, ge=0.5, le=100)
    nx: int = Field(2, ge=1, le=16)
    ny: int = Field(4, ge=1, le=32)
    color: Color = hw.COBALT

    @model_validator(mode="after")
    def cells(self):
        if min(self.w / self.nx, self.h / self.ny) < 0.28:
            raise ValueError("solar laminate too narrow")
        return self


Dimension = Annotated[float, Field(gt=0.001, le=500)]


class Mark(Record):
    at: tuple[float, float] = (0, 0)
    text: str = Field(min_length=1, max_length=96, pattern=r"^[ -~]+$")
    height: float = Field(ge=0.0005, le=50)
    color: Color | None = None
    aspect: float = Field(0.67, ge=0.36, le=1.35)


class Faceplate(Record):
    shape: Literal["rect", "disc"] = "rect"
    size: tuple[Dimension, Dimension, Dimension] = (0.32, 0.21, 0.007)
    surface: Literal["paint", "steel", "alloy", "coat"] = "paint"
    color: Color = hw.GRAPHITE
    ink: Color = hw.CHALK
    screws: bool = True
    labels: list[Mark] = Field(default_factory=list, max_length=128)

    @model_validator(mode="after")
    def fits(self):
        w, h, depth = self.size
        short = min(w, h)
        lip = min(depth * 0.21, short * 0.011)
        if self.shape == "disc" and w != h:
            raise ValueError("disc plates require matching X and Y diameters")
        for line in self.labels:
            x, y = line.at
            dx = line.height * line.aspect * (len(line.text) + 0.1)
            dy = line.height * 1.18
            ux, uy = abs(x) + dx / 2, abs(y) + dy / 2
            outside = (
                hypot(ux, uy) > w / 2
                if self.shape == "disc"
                else ux + lip > w / 2
                or uy + lip > h / 2
                or ux + uy + short * 0.045 + lip * 1.42 > (w + h) / 2
            )
            if not line.text.strip() or outside:
                raise ValueError(f"empty or out of plate bounds: {line.text!r}")
        return self


class Cable(Record):
    points: list[Point] = Field(min_length=2, max_length=128)
    radius: float = Field(gt=0.0001, le=2)
    surface: Literal["paint", "steel", "alloy", "coat", "fibre"] = "fibre"
    color: Color = hw.RUBBER
    sides: int = Field(16, ge=6, le=48, strict=True)

    @model_validator(mode="after")
    def continuous(self):
        if any(dist(a, b) < self.radius for a, b in zip(self.points, self.points[1:])):
            raise ValueError("route points must be at least one cable radius apart")
        if any(dist(a, b) < self.radius for a, b in zip(self.points, self.points[2:])):
            raise ValueError("insert a wider turn in the cable")
        return self


class Solid(Record):
    shape: Literal["box", "cylinder", "ellipsoid", "casing", "torus"] = "box"
    size: tuple[Dimension, Dimension, Dimension] = (1.0, 1.0, 1.0)
    surface: Literal[
        "paint", "steel", "foil", "glass", "light", "alloy", "tile", "grille", "coat", "fibre"
    ] = "paint"
    color: Color = hw.SHELL


def solid(shape, size, surface, color):
    m = getattr(hw, surface.upper())
    w, h, d = size
    if shape == "box":
        hw.box(hw.O, size, m, color)
    if shape == "cylinder":
        hw.drum(w / 2, -d / 2, d / 2, m, color)
    if shape == "ellipsoid":
        hw.ball(hw.O, hw.V(*size) * 0.5, m, color, 40)
    if shape == "casing":
        hw.casing(hw.O, size, m, color, min(w, h) * 0.081, min(w, h, d) * 0.05)
    if shape == "torus":
        hw.torus(w / 2, 0, d / 2, m, color, 80, 16)


def fixed(**kwargs):
    return lambda config: {k: Pose(pos=p) for k, p in kwargs.items()}


@dataclass(frozen=True)
class Recipe:
    doc: str
    schema: type
    build: object
    anchors: object = fixed()
    family: str = "static"

    def describe(self, args=None):
        if args is None and any(f.is_required() for f in self.schema.model_fields.values()):
            return dict(
                summary=self.doc,
                parameters=self.schema.model_json_schema(),
                defaults={
                    k: f.get_default(call_default_factory=True)
                    for k, f in self.schema.model_fields.items()
                    if not f.is_required()
                },
                family=self.family,
                anchors={},
            )
        config = self.schema.model_validate(args or {})
        return dict(
            summary=self.doc,
            parameters=self.schema.model_json_schema(),
            defaults=config.model_dump(),
            family=self.family,
            anchors={k: v.model_dump() for k, v in self.anchors(config).items()},
        )


ASSETS = {
    "room.works@1": Recipe(
        "Waterworks hall with a clear floor centred at the origin and high side openings.",
        EngineHall,
        works.hall,
        lambda p: dict(center=Pose(pos=(0, p.height / 2, 0)), entrance=Pose(pos=(0, 1.3, p.depth / 2))),
    ),
    "works.pump@1": Recipe(
        "Pump skid and pressure gauge. Floor at y=0. Mount a handwheel at shaft and a pointer at dial.",
        WaterPump,
        works.pump,
        fixed(shaft=works.SHAFT, dial=works.GAUGE, vent=works.VENT, motor=(0, 0.656, -0.041)),
    ),
    "works.wheel@1": Recipe(
        "Cast handwheel with a handle and witness mark. Turn about the local Z axis.",
        Handwheel,
        works.valve,
        lambda p: dict(handle=Pose(pos=(0, p.radius, p.radius * 0.612))),
    ),
    "works.pointer@1": Recipe(
        "Pressure needle at dial centre. Turn about Z.", Empty, works.pointer, fixed(tip=(0, 0.09, 0.004))
    ),
    "works.selector@1": Recipe(
        "Two-position switch bezel on an XY panel. Seat the lever on spindle.",
        Empty,
        works.selector,
        fixed(spindle=(0, 0, 0.03), contact=(0.086, -0.086, 0.01848)),
    ),
    "works.lever@1": Recipe(
        "Rotary lever. At zero degrees points to I, at -55 degrees to O.",
        SwitchGrip,
        works.lever,
        fixed(handle=(0, 0.061, 0.058)),
    ),
    "works.pilot@1": Recipe(
        "Signal lamp with an amber lens. The base sits on a panel facing +Z.",
        SignalLight,
        works.pilot,
        fixed(lens=(0, 0, 0.039)),
    ),
    "works.case@1": Recipe(
        "Stackable tools case with feet at y=0 and handle at +Z.",
        ToolCase,
        works.trunk,
        fixed(top=(0, 0.4355, 0), grip=(0, 0.187, 0.265)),
    ),
    "station.console@1": Recipe(
        "Crew console. Origin at worktop, monitor mounts on left.",
        Console,
        observatory.console,
        lambda p: {"top": Pose(), **({"display": Pose(pos=(-0.54, 0.212, 0.202))} if p.monitor else {})},
    ),
    "station.observation@1": Recipe(
        "Pressure window and crew-side services. Origin at clear opening, +Z into the room.",
        Observation,
        observatory.observation,
        lambda p: dict(
            center=Pose(),
            sill=Pose(pos=(0, -p.height * 0.5, 0.035)),
            left=Pose(pos=(-p.width * 0.5 - 0.477, 0.38, 0.20)),
            right=Pose(pos=(p.width * 0.5 + 0.477, 0.38, 0.20)),
        ),
    ),
    "library.plate@1": Recipe(
        "Pinned, pre-lit RGBA footage with optional depth. +Z faces the viewer, +Y is up. Authored in metres.",
        plate.PlateSpec,
        plate.build,
        plate.anchors,
        family="plate",
    ),
    "library.actor@1": Recipe(
        "Self-contained GLB with joints or morphs. Cues and expression keys use absolute film frames. Sockets follow named nodes.",
        ActorSpec,
        glb.actor,
        lambda p: {k: Pose() for k in p.sockets},
        family="actor",
    ),
    "library.glb@1": Recipe(
        "Pinned self-contained GLB (OPAQUE or MASK). Mesh reference, metres, +Y up, transform as one rigid object.",
        Prop,
        glb.build,
        family="glb",
    ),
    "audio.recorder@1": Recipe(
        "Broadcast recorder on y=0. Mount a reel at left and right, needles at vu-l and vu-r.",
        TapeDeck,
        recorder.deck,
        fixed(
            center=(0, 0.257, 0),
            left=(-recorder.HUB, recorder.HEIGHT, recorder.AXIS),
            right=(recorder.HUB, recorder.HEIGHT, recorder.AXIS),
            head=(0, 0.193, 0.046),
            **{"vu-l": (-recorder.PITCH, 0.083, 0.0184), "vu-r": (recorder.PITCH, 0.083, 0.0184)},
        ),
        "transport",
    ),
    "audio.reel@1": Recipe(
        "Open reel. +Z axle, pack must match the transport. Use roll for constant tape speed.",
        TapeReel,
        recorder.reel,
        family="reel",
    ),
    "audio.needle@1": Recipe(
        "Pivot at zero. Use oscillate or keyframed Z rotation.", Empty, recorder.needle
    ),
    "room.booth@1": Recipe(
        "Studio desk at y=0, acoustic wall, cables, cases and signal processors.",
        MixingRoom,
        recorder.booth,
    ),
    "station.habitat@1": Recipe(
        "Habitation annulus and radial trusses in XY. Align with the terminal origin.",
        Ring,
        station.habitat,
        lambda p: dict(crown=Pose(pos=(0, p.radius, 0)), rim=Pose(pos=(p.radius, 0, 0))),
    ),
    "station.terminal@1": Recipe(
        "Central transfer terminal, two hardpoints and traffic control.",
        Terminal,
        station.terminal,
        lambda p: dict(
            left=Pose(pos=(-p.spacing, 0, 28)),
            right=Pose(pos=(p.spacing, 0, 28)),
            power=Pose(pos=(0, 0, -20)),
            bridge=Pose(pos=(0, 0, 20.56)),
        ),
    ),
    "station.power@1": Recipe(
        "Power spine with solar blankets and radiator banks. Attach at terminal:power.",
        Power,
        station.power_spine,
        lambda p: dict(left=Pose(pos=(-p.span, 0, 0)), right=Pose(pos=(p.span, 0, 0))),
    ),
    "port.active@1": Recipe(
        "Mating surface at z=0. Approach from +Z. Eight capture shoes deploy automatically.",
        Port,
        vehicles.berth,
        fixed(face=(0, 0, 0), edge=(0, 1.743, 0), jaw=(-1.257, 1.257, 0.13)),
        "dock",
    ),
    "ship.cargo@1": Recipe(
        "Uncrewed container tug. Origin at passive mating plane, stern in +Z.",
        Tug,
        vehicles.tug,
        fixed(nose=(0, 0, 0), center=(0, 0, 6.6), stern=(0, 0, 13.14)),
        "ship",
    ),
    "ship.ferry@1": Recipe(
        "Passenger transport with two nacelles. Nose at mating plane.",
        Ferry,
        vehicles.ferry,
        fixed(nose=(0, 0, 0), center=(0, 0, 6.4), stern=(0, 0, 13.64), cabin=(0, 2.52, 3.456)),
        "ship",
    ),
    "kit.girder@1": Recipe(
        "Warren girder along +Y from its foot.",
        Truss,
        hw.lattice,
        lambda p: dict(top=Pose(pos=(0, p.length, 0))),
    ),
    "kit.antenna@1": Recipe("Parabolic antenna points along +Z.", Dish, hw.high_gain),
    "kit.array@1": Recipe("Solar array in XY, front faces +Z.", Array, lambda **p: hw.cells(hw.O, **p)),
    "kit.panel@1": Recipe(
        "Rectangular or round panel. Centred uppercase ASCII marks in XY. Front at +Z, back at -Z.",
        Faceplate,
        props.panel,
        lambda p: dict(face=Pose(pos=(0, 0, p.size[2] * 0.5)), back=Pose(pos=(0, 0, -p.size[2] * 0.5))),
    ),
    "kit.cable@1": Recipe(
        "Capped smooth cable along a path in metres. Start and end preserve the local axes.",
        Cable,
        props.cable,
        lambda p: dict(start=Pose(pos=p.points[0]), end=Pose(pos=p.points[-1])),
    ),
    "kit.solid@1": Recipe(
        "Metric block. Cylinder uses X diameter and Z length. Torus uses X pitch diameter and Z tube diameter.",
        Solid,
        solid,
    ),
}


def recipe(name):
    if name not in ASSETS:
        raise ValueError(f"unknown asset {name}, inspect catalog or file a generator request")
    return ASSETS[name]
