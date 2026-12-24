"""Only files from this package can register geometry. Params always cross a typed boundary."""

from dataclasses import dataclass, replace
from math import atan2, degrees, dist, hypot
from typing import Annotated, Literal

from pydantic import Field, model_validator

from . import cloth, crowd, forge, glb, plate
from .decor import Accents
from .generators import (
    architecture,
    archive,
    atelier,
    civic,
    coachwork,
    concourse,
    courtyard,
    decor,
    finishes,
    forecourt,
    forming,
    frontage,
    garden,
    glassware,
    grove,
    landscape,
    layby,
    lettering,
    letterpress,
    merchandise,
    mill,
    observatory,
    props,
    pump,
    rail,
    reading,
    recorder,
    rural,
    servicestation,
    servicing,
    station,
    stockroom,
    switchgear,
    tubing,
    vehicles,
    waterside,
    works,
)
from .generators import hardware as hw
from .glb_aging import ImportAging
from .room_plan import FloorPlan
from .skin import ActorSpec
from .spec import Color, Industrial, ModelAxes, Pane, Point, Pose, Record, RefId


class Empty(Record):
    pass


class LBStock(Record):
    kind: Literal["box", "jar", "quart"] = "box"
    paint: Color = "AE3423"
    label: str = Field("NORTH", pattern=r"^[A-Z0-9 ]{1,7}$")


class LBLamp(Record):
    height: float = Field(5.9, ge=3.0, le=9)
    reach: float = Field(1.9, ge=1.1, le=3.8)
    color: Color = "E6AD69"


class LBOil(Record):
    height: float = Field(0.215, ge=0.16, le=0.35)
    c: Color = "B53824"
    label: Literal["30", "40", "ATF"] = "30"


class LBTruck(Record):
    paint: Color = "419DA2"
    trim: Color = "F0E7CA"


class LBAxle(Record):
    rim: Color = "E1DDC7"
    caps: bool = True


class LBTyres(Record):
    count: int = Field(3, ge=1, le=7, strict=True)
    upright: bool = False

    @model_validator(mode="after")
    def stacking(self):
        if self.upright and self.count != 1:
            raise ValueError("Only a single tyre can stand upright")
        return self


class LBPump(Record):
    paint: Color = "B53323"
    trim: Color = "EFE7C9"
    grade: Literal["REGULAR", "SUPER"] = "REGULAR"


class LBNeon(Record):
    color: Color = "FF3914"


class LBStation(Record):
    paint: Color = "196362"
    trim: Color = "E0DABF"


class Tree(Record):
    height: float = Field(7.5, ge=4.2, le=13.0)
    radius: float = Field(2.77, ge=1.35, le=5.0, description="Nominal crown radius in metres.")
    clearance: float = Field(2.47, ge=1.72, le=4, description="Height of the first fork.")
    leaves: int = Field(7900, ge=0, le=22000, strict=True)
    leaf: Color = "75873d"
    bark: Color = "614735"
    grate: bool = True

    @model_validator(mode="after")
    def room_for_crown(self):
        if self.height - self.clearance < 2:
            raise ValueError("allow at least two metres above the first fork")
        return self


class Planter(Record):
    paint: Color = "696750"
    leaf: Color = "617533"
    flower: Color = "b54a34"


class Windfall(Record):
    count: int = Field(137, ge=1, le=5000, strict=True)
    width: float = Field(2.7, ge=0.1, le=60)
    depth: float = Field(1.47, ge=0.1, le=60)
    leaf: Color = "b8792a"


class Elevation(Record):
    bays: int = Field(6, ge=2, le=14, strict=True)
    floors: int = Field(4, ge=1, le=8, strict=True)
    wall: Color = "b98d6a"
    trim: Color = "d2bd9a"
    roof: Color = "695e54"
    canopies: bool = True


class Courtyard(Record):
    length: float = Field(10, ge=6, le=60)
    distance: float = Field(18, ge=16, le=30)
    floors: int = Field(4, ge=3, le=6, strict=True)
    wall: Color = "b68e6a"
    trim: Color = "d1c9af"
    roof: Color = "5c5452"
    leaf: Color = "798d53"
    trees: bool = True
    night: bool = False


class Shops(Elevation):
    floors: int = Field(4, ge=2, le=8, strict=True)
    names: list[Annotated[str, Field(pattern=r"^[A-Z0-9][A-Z0-9 .-]{0,20}$")]] = Field(
        default_factory=lambda: ["BUCHHANDEL", "FOTO", "KAFFEE"], min_length=1, max_length=7
    )
    paint: list[Color] = Field(
        default_factory=lambda: ["41372b", "713923", "2f4539"], min_length=1, max_length=7
    )
    closed: list[Annotated[int, Field(ge=0, le=6, strict=True)]] = Field(default_factory=list, max_length=7)
    number: int = Field(12, ge=1, le=990, strict=True)

    @model_validator(mode="after")
    def room_for_doors(self):
        if self.bays < len(self.names) * 2:
            raise ValueError("use at least two bays per shop")
        if len(set(self.closed)) != len(self.closed) or any(x >= len(self.names) for x in self.closed):
            raise ValueError("closed must contain distinct zero-based shop numbers")
        return self


def shop_anchors(p):
    result = {}
    for i, (center, width) in enumerate(frontage.storefronts(2.86 * p.bays, len(p.names))):
        result[f"door-{i}"] = Pose(pos=(center - width / 2 + 0.887, 0.172, 0.576))
        result[f"sign-{i}"] = Pose(pos=(center, 2.882, 0.725))
        result[f"display-{i}"] = Pose(pos=(center + 0.7245, 1.3, 0.617))
    return result


def shop_glass(p, name):
    for i, (center, width) in enumerate(frontage.storefronts(2.86 * p.bays, len(p.names))):
        if i not in p.closed:
            yield Pane(
                attach=name,
                pos=(center + 0.7245, 1.286, 0.617),
                size=(width - 1.837, 1.64),
                reflectance=0.048,
                residue=0.62,
                roughness=0.067,
            )


class StationClock(Record):
    hour: int = Field(4, ge=0, le=23, strict=True)
    minute: int = Field(47, ge=0, le=59, strict=True)
    frame: Color = "324840"
    dial: Color = "eee2c3"
    mount: Literal["bare", "pole", "pendant"] = "pole"
    drop: float = Field(2.5, ge=0.79, le=9.0)


class SecondHand(Record):
    ink: Color = "a52b23"


class Sign(Record):
    label: str = Field("NORDKAI", pattern=r"^[A-Z0-9][A-Z0-9 .-]{0,20}$")
    width: float = Field(2.281, ge=0.45, le=7.5)
    height: float = Field(0.517, ge=0.21, le=1.2)
    color: Color = "19323d"
    ink: Color = "f0e2bd"
    mount: Literal["bare", "pole", "pendant"] = "pole"
    reach: float = Field(2.123, ge=0.5, le=9)
    arrow: Literal["left", "right", "none"] = "none"

    @model_validator(mode="after")
    def fit(self):
        if self.mount != "bare" and self.reach <= self.height / 2 + (
            0.71 if self.mount == "pole" else 0.18
        ):
            raise ValueError("the support must extend beyond the sign")
        if self.width < 0.151 + (0.761 * self.height if self.arrow != "none" else 0) + 0.036 * len(
            self.label
        ):
            raise ValueError("allow enough width for lettering and arrow")
        return self


def clock_glass(p, name):
    for s in (-1, 1):
        yield Pane(
            attach=name,
            pos=(0, 0, 0.172 * s),
            size=(0.998, 0.998),
            corner=0.499,
            reflectance=0.044,
            residue=0.71,
            roughness=0.058,
            rot=(0, 0 if s == 1 else 180, 0),
        )


def clock_marks(p):
    marks = fixed(face=(0, 0, 0.171), hand=(0, 0, 0.158), twelve=(0, 0.354, 0.123), dial=(0, 0, 0.12))(p)
    marks["reverse"] = Pose(pos=(0, 0, -0.158), rot=(0, 180, 0))
    return marks


class Slats(Record):
    length: float = Field(2.162, ge=0.93, le=3.0)
    frame: Color = "344940"
    wood: Color = "95552f"
    arms: bool = True


class Suitcase(Record):
    color: Color = "915630"
    strap: Color = "552d1b"
    tag: bool = True


class Barrow(Record):
    color: Color = "76502e"
    wood: Color = "945c33"


class Litter(Record):
    color: Color = "335349"
    metal: bool = True


class Edition(Record):
    title: str = Field("KURIER", pattern=r"^[A-Z][A-Z0-9 .-]{0,10}$")
    issue: str = Field("IM HAFEN", pattern=r"^[A-Z][A-Z0-9 .-]{0,11}$")
    paper: Color = "d6c6a9"
    accent: Color = "773e2c"


class Kiosk(Record):
    frame: Color = "2e544a"
    wood: Color = "744426"
    trim: Color = "e5ca86"
    awning: bool = True
    title: str = Field("PRESSE", pattern=r"^[A-Z][A-Z0-9 .-]{0,12}$")
    closed: bool = False


def kiosk_glass(p, name):
    for sign in (-1, 1):
        yield Pane(
            attach=name,
            pos=(sign * 1.034, 1.456, 0.95),
            size=(0.613, 0.991),
            reflectance=0.049,
            residue=0.753,
            roughness=0.064,
        )


class TransitHall(Record):
    bays: int = Field(10, ge=3, le=14, strict=True)
    span: float = Field(17.2, ge=12, le=28)
    eave: float = Field(6.4, ge=5.8, le=10)
    rise: float = Field(4.5, ge=2.4, le=8)
    wall: Color = "9c694a"
    tile: Color = "3b645a"
    frame: Color = "46594e"
    ends: bool = True
    windows: bool = True
    trusses: bool = True


class Walk(Record):
    length: float = Field(54, ge=4, le=84)
    width: float = Field(6.99, ge=2, le=14)
    color: Color = "988d7f"
    line: Color = "d4a243"
    wet: bool = True


class Suspension(Record):
    bays: int = Field(10, ge=3, le=14, strict=True)
    color: Color = "394c46"
    eave: float = Field(6.4, ge=5.8, le=10)


def arch_glass(p, name):
    nodes = concourse.roof_nodes(p.span / 2, p.rise, p.eave)
    for i, (u, v) in enumerate(zip(nodes, nodes[1:])):
        if i not in concourse.ROOF_PANELS:
            yield Pane(
                attach=name,
                pos=tuple((u + v) * 0.5),
                size=(dist(u, v), p.bays * concourse.BAY),
                rot=(90, 0, degrees(atan2(v[1] - u[1], v[0] - u[0]))),
                reflectance=0.049,
                residue=0.89,
                roughness=0.091,
            )
    if not p.windows:
        return
    for side in (-1, 1):
        for j in range(p.bays):
            z = concourse.BAY * (j - (p.bays - 1) / 2)
            yield Pane(
                attach=name,
                pos=(side * (p.span / 2 + 0.088), (p.eave + 1.008) / 2, z),
                rot=(0, -side * 90, 0),
                size=(4.191, p.eave - 1.602),
                reflectance=0.047,
                residue=0.88,
                roughness=0.158,
            )


def hall_marks(p):
    z = p.bays * concourse.BAY / 2
    return fixed(
        near=(0, 0, z),
        far=(0, 0, -z),
        apex=(0, p.eave + p.rise, 0),
        tie=(0, p.eave + 0.113, 0),
        right=(concourse.EDGE, 0, 0),
        left=(-concourse.EDGE, 0, 0),
    )(p)


class RailPaint(Record):
    paint: Color = "922b27"
    cream: Color = "deac53"


class Motor(RailPaint):
    seat: Color = "38625a"
    route: str = Field("NORDKAI", pattern=r"^[A-Z0-9][A-Z0-9 .-]{0,9}$")
    number: str = Field("425-07", pattern=r"^[A-Z0-9-]{1,8}$")
    opening: bool = Field(
        False, description="Leave three openings at +X. Attach left and right rail.leaves at doors."
    )
    lit: bool = True


class Doors(RailPaint):
    hand: Literal["left", "right"] = "left"


class Track(Record):
    length: float = Field(48, ge=4, le=124)


def coach_glass(p, name):
    def pane(pos, size, angle, r=0.063):
        return Pane(
            attach=name,
            pos=pos,
            size=size,
            corner=r,
            rot=(0, angle, 0),
            roughness=0.057,
            reflectance=0.062,
            residue=0.84,
        )

    for side in (-1, 1):
        for x, w in [(-0.871, 0.735), (0, 0.738), (0.871, 0.735)]:
            yield pane((x, 2.49, side * 8.524), (w - 0.077, 0.97), 0 if side > 0 else 180)
        for x, w in rail.WINDOWS:
            yield pane((side * 1.47, 2.48075, -side * x), (w - 0.046, 0.965), 90 * side)
        if side < 0 or not p.opening:
            for x in rail.BAYS:
                for s in (-1, 1):
                    yield pane((side * 1.573, 2.489, x + s * 0.332), (0.453, 0.988), 90 * side)


def leaf_glass(p, name):
    x = 0.332 if p.hand == "right" else -0.332
    for bay in rail.BAYS:
        yield Pane(
            attach=name,
            pos=(bay + x, 1.389, 0.016),
            size=(0.453, 0.988),
            corner=0.06,
            roughness=0.048,
            reflectance=0.065,
            residue=0.92,
        )


def coach_marks(p):
    anchors = dict(
        nose=(0, 2.04, 8.59),
        badge=(0, 1.596, 8.574),
        coupler=(0, 0.79, 9.066),
        route=(0, 3.237, 8.654),
        lamp=(0.93, 1.404, 8.692),
        port=(-0.93, 1.404, 8.692),
        cab=(0.871, 2.49, 8.536),
        aisle=(0, 2.21, 0),
        rear=(0, 2.04, -8.59),
        sill=(1.563, 1.10, 0),
        bench=(1.03, 1.61, 2.72),
    )
    anchors.update({f"axle-{i}": (0, 0.45, z) for i, z in enumerate(rail.AXLES)})
    result = fixed(**anchors)(p)
    result["view"] = Pose(pos=(1.563, 2.31, 0), rot=(0, -90, 0))
    result["doors"] = Pose(pos=(1.557, 1.1, 0), rot=(0, 90, 0))
    result["entry"] = Pose(pos=(1.573, 2.14, 0), rot=(0, 90, 0))
    result["first"] = Pose(pos=(1.573, 2.14, 5.45), rot=(0, 90, 0))
    return result


class HallFinish(Record):
    wall: Color = "b9ac92"
    stripe: Color = "376366"
    frame: Color = "45494a"
    windows: bool = True


class EngineHall(HallFinish):
    width: float = Field(10, ge=6, le=36)
    depth: float = Field(12, ge=6, le=60)
    height: float = Field(5.2, ge=3.4, le=12)


class ArchiveFinish(HallFinish):
    timber: Color = "835938"
    paper: Color = "d5c6a9"
    wear: float = Field(0.4, ge=0, le=1, strict=True)
    fill: float = Field(0.78, ge=0, le=1, strict=True)
    lamps: bool = True


class ReadingRoom(ArchiveFinish, EngineHall):
    """Use the same clear floor rectangle as the other halls."""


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


class ServicePart(Record):
    color: Color = "485b56"


class ServiceCart(ServicePart):
    color: Color = "923c29"


class Hose(ServicePart):
    color: Color = "33322c"


class Sweep(Record):
    width: float = Field(2.4, ge=0.16, le=30)
    depth: float = Field(0.45, ge=0.16, le=30)
    count: int = Field(128, ge=1, le=1500, strict=True)


class ToolCase(Record):
    color: Color = "586049"
    tag: str = Field("SPARES", pattern=r"^[A-Z0-9-]{1,12}$")


class Prop(ModelAxes):
    source: RefId
    aging: ImportAging | None = Field(None, exclude_if=lambda x: x is None or not x.enabled)
    origin: Literal["authored", "center", "base", "foot"] = "authored"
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


class PressedPart(Record):
    size: tuple[Dimension, Dimension, Dimension] = (0.44, 0.63, 0.093)
    corner: Dimension = 0.052
    edge: float = Field(0.016, gt=0.0001, le=50)
    segments: int = Field(8, ge=3, le=28, strict=True)
    surface: Industrial = "porcelain"
    color: Color = "AA3427"

    @model_validator(mode="after")
    def fits(self):
        w, h, d = self.size
        if not (self.edge < self.corner < min(w, h) / 2 and 2 * self.edge < d):
            raise ValueError("the return radius must fit the depth and the rounded corners")
        return self


ProfileOffset = Annotated[float, Field(ge=-500, le=500)]
Section = tuple[ProfileOffset, Dimension, Dimension, Dimension, ProfileOffset, ProfileOffset]


Aperture = tuple[ProfileOffset, ProfileOffset, Dimension, Dimension, Dimension]


class Perforated(PressedPart):
    holes: list[Aperture] = Field(
        default_factory=lambda: [(0.0, 0.079, 0.238, 0.166, 0.024)],
        min_length=1,
        max_length=32,
        description="Rows [x, y, width, height, corner radius] at the tightest part of each through cut, in metres.",
    )

    @model_validator(mode="after")
    def clearance(self):
        forming.validate_punch(self.size, self.corner, self.edge, self.holes)
        return self


def aperture_anchors(p):
    z = p.size[2] / 2
    poses = fixed(front=(0, 0, z), back=(0, 0, -z), base=(0, -p.size[1] / 2, 0))(p)
    for i, (x, y, *_) in enumerate(p.holes, 1):
        poses[f"opening{i}"] = Pose(pos=(x, y, z))
    return poses


class GlassTube(Record):
    points: list[tuple[ProfileOffset, ProfileOffset]] = Field(
        default_factory=lambda: [(-0.27, 0.14), (-0.27, -0.11), (0.16, -0.11), (0.18, 0.09)],
        min_length=2,
        max_length=128,
        description="Corners [x,y] in metres. Repeat the first point to close a loop.",
    )
    radius: float = Field(0.012, ge=0.001, le=0.15)
    bend: Dimension = 0.058
    stand: Dimension = 0.043
    spacing: Dimension = 0.45
    color: Color = "FF411D"
    mounts: bool = True

    @model_validator(mode="after")
    def fits(self):
        path = tubing.bends(self.points, self.radius, self.bend)
        if self.stand < 0.017 + 1.12 * self.radius or self.spacing < 4 * self.radius:
            raise ValueError("leave room for the stems and their insulators")
        if self.mounts and sum(dist(a, b) for a, b in zip(path, path[1:])) > 256 * self.spacing:
            raise ValueError("a single neon route is limited to 256 spans")
        return self


class Slab(Record):
    size: tuple[Dimension, Dimension, Dimension] = (3.6, 0.105, 4.2)
    surface: Literal["sealer", "hardwood"] = "sealer"
    color: Color = "8F8377"
    stains: int = Field(21, ge=0, le=512, strict=True)
    tracks: list[tuple[ProfileOffset, ProfileOffset, Dimension]] = Field(
        default_factory=list,
        max_length=12,
        description="Wheel paths in metres [centre X, side excursion, tread width] across Z.",
    )

    @model_validator(mode="after")
    def fits(self):
        w, h, d = self.size
        if min(w, d) < 0.12 or max(w, d) > 40:
            raise ValueError("use a slab between 0.12 and 40 metres across")
        if self.tracks and self.surface != "sealer":
            raise ValueError("only a sealed floor takes tracks")
        for offset, bow, width in self.tracks:
            if width < max(0.076, max(w, d) / 157) or abs(offset) + abs(bow) + width / 2 > w / 2:
                raise ValueError("the tread must be at least two cells wide and stay on the slab")
        return self


class Legend(Record):
    text: str = Field("SERVICE", min_length=1, max_length=64, pattern=r"^[ -~]+$")
    height: Dimension = 0.245
    depth: Dimension = 0.037
    aspect: float = Field(0.875, ge=0.43, le=1.5)
    surface: Industrial = "porcelain"
    color: Color = "E8E1C5"

    @model_validator(mode="after")
    def legible(self):
        if not self.text.strip():
            raise ValueError("use at least one visible letter")
        if self.height * self.aspect * len(self.text) > 500:
            raise ValueError("lettering spans more than 500 metres")
        return self


class Drive(Record):
    wheels: list[tuple[ProfileOffset, ProfileOffset, Dimension]] = Field(
        default_factory=lambda: [(-0.15, 0, 0.102), (0.13, 0.09, 0.058)],
        min_length=2,
        max_length=32,
        description="Rows [x, y, contact radius] in metres, CCW seen from +Z. One external wrap.",
    )
    width: Dimension = 0.023
    thickness: Dimension = 0.008
    surface: Industrial = "vulcanized"
    color: Color = "292726"

    @model_validator(mode="after")
    def contact(self):
        forming.belt_path(self.wheels)
        return self


class Turned(Record):
    stations: list[tuple[ProfileOffset, Dimension]] = Field(
        default_factory=lambda: [
            (-0.034, 0.123),
            (-0.025, 0.123),
            (-0.018, 0.107),
            (0.018, 0.107),
            (0.025, 0.123),
            (0.034, 0.123),
        ],
        min_length=2,
        max_length=64,
        description="Increasing [z, outer radius] in metres. Leave an axial land for the rounded ends.",
    )
    bore: Dimension = 0.026
    edge: float = Field(0.0025, gt=0.0001, le=50)
    segments: int = Field(72, ge=8, le=256, strict=True)
    surface: Industrial = "steelwork"
    color: Color = "908A79"

    @model_validator(mode="after")
    def fits(self):
        z, radius = zip(*self.stations)
        if min(radius) <= self.bore + 2 * self.edge:
            raise ValueError("the wall between bore and outer profile must fit both returns")
        for i, (a, b) in enumerate(zip(z, z[1:])):
            lands = int(i == 0) + int(i == len(z) - 2)
            if b - a < 0.0001 + lands * self.edge:
                raise ValueError("depths must increase with room for both end returns")
        return self


def tube_anchors(p):
    path = tubing.bends(p.points, p.radius, p.bend)
    return fixed(start=(*path[0], p.stand), end=(*path[-1], p.stand))(p)


class Loft(Record):
    sections: list[Section] = Field(
        default_factory=lambda: [
            (-0.45, 0.64, 0.39, 0.09, 0, 0),
            (0.0, 0.73, 0.445, 0.087, 0, 0.017),
            (0.37, 0.691, 0.387, 0.1, 0, 0.012),
            (0.435, 0.58, 0.333, 0.104, 0, 0.0),
        ],
        min_length=2,
        max_length=64,
        description="Rows [z, width, height, corner radius, center x, center y], in metres.",
    )
    segments: int = Field(8, ge=3, le=28, strict=True)
    ends: bool = True
    surface: Industrial = "lacquer"
    color: Color = "468F91"

    @model_validator(mode="after")
    def order(self):
        last = None
        for z, w, h, r, _, _ in self.sections:
            if last is not None and z - last < 0.0001:
                raise ValueError("loft sections must have increasing depth, spaced at least 0.1 mm apart")
            if min(w, h) - 2 * r < 0.0001:
                raise ValueError("the corner radius must leave a straight edge")
            last = z
        return self


def section_ends(config):
    a, b = config.sections[0], config.sections[-1]
    return {"start": Pose(pos=(a[4], a[5], a[0])), "end": Pose(pos=(b[4], b[5], b[0]))}


class Mark(Record):
    at: tuple[float, float] = (0, 0)
    text: str = Field(min_length=1, max_length=96, pattern=r"^[ -~]+$")
    height: float = Field(ge=0.0005, le=50)
    color: Color | None = None
    aspect: float = Field(0.67, ge=0.36, le=1.35)


class Faceplate(Record):
    shape: Literal["rect", "disc"] = "rect"
    size: tuple[Dimension, Dimension, Dimension] = (0.32, 0.21, 0.007)
    surface: Literal["paint", "steel", "alloy", "coat"] | Industrial = "paint"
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


class Switchboard(Faceplate):
    shape: Literal["rect"] = "rect"
    size: tuple[
        Annotated[float, Field(ge=0.24, le=3)],
        Annotated[float, Field(ge=0.15, le=3)],
        Annotated[float, Field(ge=0.003, le=0.06)],
    ] = (1.13, 0.86, 0.012)
    surface: Literal["fascia", "enamel", "steelwork"] = "fascia"
    color: Color = "242d2e"


class Cabinet(Record):
    size: tuple[
        Annotated[float, Field(ge=0.75, le=3)],
        Annotated[float, Field(ge=1.2, le=3)],
        Annotated[float, Field(ge=0.21, le=1.5)],
    ] = (1.32, 1.86, 0.65)
    surface: Literal["cast", "enamel", "steelwork"] = "enamel"
    color: Color = "485b5b"


class Louver(Record):
    size: tuple[
        Annotated[float, Field(ge=0.15, le=3)],
        Annotated[float, Field(ge=0.15, le=2)],
        Annotated[float, Field(ge=0.006, le=0.09)],
    ] = (0.94, 0.39, 0.022)
    color: Color = "1c272b"


class Cable(Record):
    points: list[Point] = Field(min_length=2, max_length=128)
    radius: float = Field(gt=0.0001, le=2)
    surface: Literal["paint", "steel", "alloy", "coat", "fibre"] | Industrial = "fibre"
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
    surface: (
        Literal["paint", "steel", "foil", "glass", "light", "alloy", "tile", "grille", "coat", "fibre"]
        | Industrial
    ) = "paint"
    color: Color = hw.SHELL


def solid(shape, size, surface, color):
    m = finishes.material(surface)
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


def dossier_anchors(p):
    """Separate the type measures from the printed rules on the physical slip."""
    marks = archive.label_anchors(p.inscription)
    center, _, cap = archive.title_box(p.inscription)
    # The paper border is a thin sheet above the nominal slip at its midpoints.
    y = archive.COVER + (0.00043 if p.close_detail else 0.00032) + 0.000071
    x, z = center[0], -center[1]
    marks.update(
        border_left=(x - 0.077, y, z),
        border_right=(x + 0.077, y, z),
        border_top=(x, y, z - 0.026),
        border_bottom=(x, y, z + 0.026),
    )
    if p.inscription:
        marks.update(
            cap_top=(x, center[2], z - cap * 0.5),
            cap_bottom=(x, center[2], z + cap * 0.5),
        )
    return fixed(**marks)(p)


def fixed(**kwargs):
    return lambda config: {k: Pose(pos=p) for k, p in kwargs.items()}


def builder_sources(draw):
    """Track dependencies of both geometry and finished frames, including shared fittings."""
    source = draw.__module__.partition(".")[2].replace(".", "/") + ".py"
    files = [source]
    if source == "glb.py" and draw.__name__ == "actor":
        files.extend(("acting.py", "crowd.py", "generators/wardrobe.py", "skin.py"))
    if source == "crowd.py":
        files.extend(
            ("generators/wardrobe.py", "generators/head.json", "generators/finishes.py", "skin.py")
        )
    if source == "generators/decor.py":
        files.extend(("decor.py", "generators/glassware.py", "generators/finishes.py"))
    if source == "generators/glassware.py":
        files.append("generators/finishes.py")
    if source == "generators/lettering.py":
        files.extend(("generators/finishes.py", "generators/letterpress.py", "generators/archive.py"))
    if source == "generators/architecture.py":
        files.extend(("room_plan.py", "generators/finishes.py"))
    if source in ("generators/grove.py", "generators/layby.py", "generators/forming.py"):
        files.append("generators/finishes.py")
    if source in (
        "generators/coachwork.py",
        "generators/servicestation.py",
        "generators/merchandise.py",
        "generators/tubing.py",
        "generators/forecourt.py",
    ):
        files.extend(("generators/finishes.py", "generators/forming.py", "generators/layby.py"))
    if source in (
        "generators/atelier.py",
        "generators/letterpress.py",
        "generators/stockroom.py",
        "generators/reading.py",
    ):
        files.append("generators/finishes.py")
    if source == "generators/reading.py":
        files.extend(("generators/letterpress.py", "generators/archive.py"))
    if source == "generators/courtyard.py":
        files.extend(
            (
                "generators/civic.py",
                "generators/grove.py",
                "generators/finishes.py",
                "generators/fittings.py",
                "generators/joinery.py",
            )
        )
    if source == "generators/archive.py":
        files.extend(("generators/finishes.py", "generators/letterpress.py"))
    if source in ("generators/rural.py", "generators/landscape.py"):
        files.extend(("generators/finishes.py", "generators/grove.py"))
    if draw in (atelier.table, atelier.ledger, atelier.crock):
        files.append("generators/closeups.py")
    if source == "generators/rural.py":
        if draw is rural.house:
            files.append("generators/washitsu.py")
        files.extend(("generators/landscape.py", "generators/atelier.py"))
    if source == "generators/waterside.py":
        files.append("generators/cordage.py")
    if source in ("generators/garden.py", "generators/waterside.py"):
        files.extend(
            (
                "generators/landscape.py",
                "generators/atelier.py",
                "generators/rural.py",
                "generators/finishes.py",
                "generators/grove.py",
            )
        )
    if source == "generators/servicestation.py":
        files.extend(("generators/letterpress.py", "generators/stockroom.py"))
    if source == "generators/frontage.py":
        files.extend(
            (
                "generators/civic.py",
                "generators/finishes.py",
                "generators/fittings.py",
                "generators/joinery.py",
            )
        )
    if source in ("generators/rail.py", "generators/concourse.py", "generators/civic.py"):
        files.extend(("generators/finishes.py", "generators/fittings.py", "generators/joinery.py"))
    if source in ("catalog.py", "generators/props.py", "forge.py"):
        files.append("generators/finishes.py")
    if source in (
        "generators/pump.py",
        "generators/switchgear.py",
        "generators/mill.py",
        "generators/servicing.py",
    ):
        files.extend(("generators/finishes.py", "generators/fittings.py", "generators/works.py"))
    return tuple(files)


@dataclass(frozen=True)
class Recipe:
    doc: str
    schema: type
    build: object
    anchors: object = fixed()
    family: str = "static"
    glazing: object = None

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
    "set.crowd@1": Recipe(
        "One extra or a seeded crowd. +Y up, +Z travel. The first row stands at the origin. "
        "Form a queue, ranks or a conversation circle. Use separate groups for different lanes.",
        crowd.Company,
        crowd.build,
        family="crowd",
    ),
    "set.cloth@1": Recipe(
        "Simulated flag, curtain or suspended banner. Upper-left origin. +X across, -Y down. "
        "Uses weather.wind in world X/Z. Optional graphic uses a local reference with role print.",
        cloth.Fabric,
        cloth.build,
        family="cloth",
    ),
    "set.dressing@1": Recipe(
        "Resolved practical props, wall fixtures and loose pieces with stable local seeds.",
        Accents,
        decor.build,
    ),
    "room.plan@1": Recipe(
        "Connected rooms with shared openings, clipped wall finishes, radiators, pipes and wiring.",
        FloorPlan,
        architecture.build,
        lambda p: p.resolve().anchors,
    ),
    "garden.house@1": Recipe(
        "Arched conservatory with open doorway, missing glazing, rain residue, vines and iron rafters.",
        garden.Conservatory,
        garden.house,
        garden.marks,
        glazing=garden.panels,
    ),
    "land.ground@1": Recipe(
        "Continuous hillside over a shared stream, level building pads and tracks. Z downhill.",
        landscape.Ground,
        landscape.ground,
    ),
    "land.flora@1": Recipe(
        "Mixed forest with exposed roots, banks, undergrowth and rooted blades. Use the same site as land.ground.",
        landscape.Flora,
        landscape.flora,
    ),
    "land.ridge@1": Recipe(
        "Three encircling forested ridges. Radius sets nominal shore distance. Saddle in degrees from -Z.",
        waterside.Ridge,
        waterside.ridge,
        waterside.ridge_marks,
    ),
    "land.lake@1": Recipe(
        "Level square of open water. Span in metres. Wind from weather, chop controls wave height and slope.",
        waterside.Lake,
        waterside.lake,
        waterside.lake_marks,
    ),
    "land.brook@1": Recipe(
        "Stream and stones in world coordinates. UV carries metres across and seconds downstream.",
        landscape.Brook,
        landscape.brook,
        landscape.river_marks,
    ),
    "land.stone@1": Recipe(
        "Layered angular fieldstone with a variable moss cap.",
        landscape.Stone,
        landscape.stone,
    ),
    "land.fern@1": Recipe(
        "Radial fern. Root at ground or bottom of optional pot. Seed controls curvature and drying.",
        landscape.Fern,
        landscape.fern,
    ),
    "rural.pier@1": Recipe(
        "Fixed pier, outboard edge at z=0. Painted pile caps, hemp handline and individually secured boards.",
        waterside.Pier,
        waterside.pier,
        waterside.pier_marks,
    ),
    "rural.pier@2": Recipe(
        "Close pier with split piles, salt marks, rolled iron caps, rivets and an optional clove hitch.",
        waterside.Quayside,
        waterside.quayside,
        waterside.pier_marks,
    ),
    "rural.watergate@1": Recipe(
        "Shore torii with paired braces, painted timber, tide line and a swept cap. Origin at still water.",
        waterside.Watergate,
        waterside.watergate,
        waterside.torii_marks,
    ),
    "rural.gate@1": Recipe(
        "Paired slightly inclined torii posts and swept cap with optional suspended straw rope.",
        rural.Gate,
        rural.gate,
        lambda p: fixed(crossbar=(0, p.height - 0.524, 0), passage=(0, 1.15, 0))(p),
    ),
    "rural.shrine@1": Recipe(
        "Small raised sanctuary with hewn steps, layered brackets, bell, twisted cord and weathered tile.",
        rural.Shrine,
        rural.sanctuary,
        fixed(bell=(0, 2.177, 0.678), step=(0, 0.151, 1.2), doors=(0, 1.55, -0.21)),
    ),
    "rural.lantern@1": Recipe(
        "Carved stone lantern with moss cap. At ground level.",
        rural.Lantern,
        rural.lantern,
        lambda p: fixed(window=(0, p.height * 0.7, 0), front=(0, p.height * 0.7, p.height * 0.142))(p),
    ),
    "rural.bridge@1": Recipe(
        "Plank footbridge running along X. Origin on deck. Optional rails.",
        rural.Bridge,
        rural.bridge,
        lambda p: fixed(left=(-p.length / 2, 0, 0), right=(p.length / 2, 0, 0))(p),
    ),
    "rural.chest@1": Recipe(
        "Low timber cabinet, iron corner plates and curved drop handles. Top support at 0.87 m.",
        rural.Chest,
        rural.chest,
        fixed(top=(0, 0.87, 0)),
    ),
    "rural.cushion@1": Recipe(
        "Compressed woven seat cushion with piped seams.",
        rural.Seat,
        rural.cushion,
    ),
    "rural.house@1": Recipe(
        "Raised timber dwelling, sill at the origin. Front +Z. Room extends to -Z with bay width 1.82 m.",
        rural.House,
        rural.house,
        rural.house_marks,
    ),
    "set.table@1": Recipe(
        "Free-standing worktop with bolted frame, rubbed edges, water rings and variable finish.",
        atelier.Table,
        atelier.table,
        lambda p: fixed(top=(0, p.height, 0), base=(0, 0, 0))(p),
    ),
    "set.stool@1": Recipe(
        "Splayed steel stool with a worn wooden seat.",
        atelier.Stool,
        atelier.stool,
        lambda p: fixed(seat=(0, p.height - 0.005, 0))(p),
    ),
    "set.drawers@1": Recipe(
        "Card-index storage, individual labelled drawers, worn pulls and continuous top.",
        atelier.Drawers,
        atelier.drawers,
        lambda p: fixed(top=(0, p.height, 0), face=(0, p.height / 2, p.depth / 2))(p),
    ),
    "set.crate@1": Recipe(
        "Open slatted transport crate with corner posts, nail heads and straps.",
        atelier.Crate,
        atelier.crate,
    ),
    "set.dossier@1": Recipe(
        "Case file with a curled cover, cloth spine and a printable label. Coordinates in metres.",
        archive.Dossier,
        archive.dossier,
        dossier_anchors,
    ),
    "set.pencil@1": Recipe(
        "Sharpened hexagonal pencil with a ridged ferrule. The graphite tip points towards +Z.",
        archive.Pencil,
        archive.pencil,
        fixed(tip=(0, 0.0036, 0.0856), eraser=(0, 0.0036, -0.084)),
    ),
    "set.ledger@1": Recipe(
        "Stack of bound volumes with loose signatures, gilt spine bands and abraded covers.",
        atelier.Ledger,
        atelier.ledger,
    ),
    "set.glass@1": Recipe(
        "Hollow bottle, jar or drinking glass with a rolled lip, refractive wall, optional cap, label and liquid.",
        glassware.Vessel,
        glassware.vessel,
        lambda p: fixed(
            rim=(0, p.height * p.scale, 0),
            water=(0, p.level() * p.scale, 0),
            label=(0, p.height * 0.365 * p.scale, p.diameter * 0.5 * p.scale),
        )(p),
    ),
    "set.crock@1": Recipe(
        "Pottery and enamelware with shaped inner walls and chipped lip. Fills include water, coffee and tea.",
        atelier.Crock,
        atelier.crock,
        lambda p: fixed(
            rim=(0, atelier.CROCKS[p.shape][1] * p.scale, 0),
            water=(0, (atelier.CROCKS[p.shape][1] - 0.013) * p.scale, 0),
        )(p),
    ),
    "set.tap@1": Recipe(
        "Worktop tap with grip wheel, tarnish, deposits at the mouth and downward outlet.",
        atelier.Tap,
        atelier.tap,
        fixed(outlet=(0, 0.148, 0.14), wheel=(0, 0.281, 0)),
    ),
    "set.lamp@1": Recipe(
        "Desk lamp with enameled shade. Attach a down-facing panel to light when lit.",
        atelier.Lamp,
        atelier.lamp,
        fixed(light=(0, 0.266, 0.197)),
    ),
    "kit.press@1": Recipe(
        "Shaped panel centred at the origin. Corner in XY, return radius edge into +/-Z, all in metres.",
        PressedPart,
        forming.stamping,
        lambda p: fixed(
            front=(0, 0, p.size[2] / 2), back=(0, 0, -p.size[2] / 2), base=(0, -p.size[1] / 2, 0)
        )(p),
    ),
    "kit.punch@1": Recipe(
        "Panel with rolled through cuts. Front +Z. Anchor opening1, opening2, ... at each front aperture.",
        Perforated,
        forming.pierced,
        aperture_anchors,
    ),
    "kit.neon@1": Recipe(
        "Continuous luminous glass tube in XY with circular bends. Backplate at Z=0, tube at +stand. Supports circuits.",
        GlassTube,
        tubing.tubing,
        tube_anchors,
    ),
    "kit.slab@1": Recipe(
        "Continuous surface centred in XZ, contact at Y=0. Seeded spills on sealed concrete or a timber worktop.",
        Slab,
        stockroom.slab,
        lambda p: fixed(top=(0, 0, 0), base=(0, -p.size[1], 0))(p),
    ),
    "kit.type@1": Recipe(
        "Proportional solid type, independent face and returns. Front +Z. Use titles for timed groups.",
        lettering.Type,
        lettering.build,
        lambda p: fixed(front=(0, 0, p.depth), back=(0, 0, 0))(p),
    ),
    "kit.letters@1": Recipe(
        "Raised block lettering in XY. Text in printable ASCII, rendered in capitals. Base at Z=0, face at +depth.",
        Legend,
        letterpress.relief,
        lambda p: fixed(front=(0, 0, p.depth), back=(0, 0, 0))(p),
    ),
    "kit.belt@1": Recipe(
        "Continuous belt around unequal pulleys in XY. Supply contact radii. Wheel sockets are on Z=0.",
        Drive,
        forming.drive,
        lambda p: {f"wheel{i}": Pose(pos=(x, y, 0)) for i, (x, y, _) in enumerate(p.wheels, 1)},
    ),
    "kit.turn@1": Recipe(
        "Turned hollow part around Z with an axial bore and rounded end faces. Use for hubs, pulleys and collars.",
        Turned,
        forming.turning,
        lambda p: fixed(start=(0, 0, p.stations[0][0]), end=(0, 0, p.stations[-1][0]))(p),
    ),
    "kit.loft@1": Recipe(
        "Body through rounded sections. Depth, width, height, corner radius and XY offsets at each station.",
        Loft,
        forming.body,
        section_ends,
    ),
    "layby.stock@1": Recipe(
        "Single period retail article. Seeded size. Align or pack on shelves with surfaces.",
        LBStock,
        layby.stock,
    ),
    "layby.lamp@1": Recipe(
        "Timber street light. Outreach along +X. Attach a down-facing panel at light.",
        LBLamp,
        layby.lamppost,
        lambda p: fixed(light=(p.reach, p.height, 0), box=(0, 1.39, 0.22))(p),
    ),
    "layby.oil@1": Recipe(
        "Loose workshop tin with rolled metal rims and crimped filler cap.",
        LBOil,
        layby.oilcan,
        lambda p: fixed(cap=(0.032, p.height + 0.02, 0))(p),
    ),
    "layby.pickup@1": Recipe(
        "Long-bed two-tone pickup, +Z forward. Deck at y=.69. Mount two layby.axle wheels at each axle socket.",
        LBTruck,
        layby.pickup,
        fixed(
            front=(0, 0.37, 1.55),
            rear=(0, 0.37, -1.47),
            hood=(0, 1.176, 1.78),
            hub=(-0.946, 0.37, 1.55),
            cab=(0, 1.43, 0),
            headlamp=(-0.694, 0.768, 2.52),
            lamp=(0.694, 0.768, 2.52),
            deck=(0, 0.69, -1.4),
        ),
    ),
    "layby.axle@1": Recipe(
        "Steel X axle with two 370 mm radius tyres. Centre at the hub. Use motion type axle, radius .37.",
        LBAxle,
        layby.axle,
        fixed(outer=(-0.946, 0, 0), inner=(0.946, 0, 0)),
    ),
    "layby.tyres@1": Recipe(
        "Detached rubber casings, piled flat or one upright. Ground at y=0.",
        LBTyres,
        layby.tyres,
        lambda p: fixed(top=(0, 0.74 if p.upright else 0.222 * p.count, 0))(p),
    ),
    "layby.pump@1": Recipe(
        "Double-faced 1950s dispenser. Main rolling dials face +Z, nozzle stowed on +X. Add glass at window.",
        LBPump,
        layby.pump,
        fixed(
            dial=(0, 1.178, 0.269),
            window=(0, 1.176, 0.282),
            grip=(0.43, 1.095, 0.083),
            crown=(0, 1.734, 0),
            plate=(0, 1.480, 0.265),
        ),
    ),
    "layby.marquee@1": Recipe(
        "Lark Bend two-post roadside enamel housing. +Z front. Neon goes at tubes. Placard on reverse.",
        LBStation,
        layby.marquee,
        fixed(tubes=(0, 2.435, 0.148), reverse=(0, 2.435, -0.148), face=(0, 2.435, 0.152)),
    ),
    "layby.neon@1": Recipe(
        "Lark Bend glass lettering and double arrow. Switch the tubes with an environment circuit.",
        LBNeon,
        layby.neon,
        fixed(glow=(0, 0, 0.052)),
    ),
    "layby.canopy@1": Recipe(
        "12 m by 8 m roadside canopy, pump island along X, regional enamel details.",
        LBStation,
        layby.canopy,
        fixed(
            west=(-2.12, 0.132, -0.89),
            east=(2.12, 0.132, -0.89),
            light=(0, 3.713, 1.87),
            threshold=(0, 1.23, 0.25),
            lip=(-4.86, 3.778, 4.04),
        ),
    ),
    "layby.pavement@1": Recipe(
        "Static court with irregular reflective water pockets, drains and patched road.",
        Empty,
        layby.pavement,
        fixed(puddle=(6.55, 0.006, 12.7), roadside=(6.9, 0.005, 8.48)),
    ),
    "layby.garage@1": Recipe(
        "Roadside repair works, origin at the open bay threshold, +Z out to the road. Rear wall at -8 m.",
        LBStation,
        layby.garage,
        fixed(door=(0.48, 1.49, 0), desk=(0.59, 0.908, -4.41), hook=(-1.94, 1.44, -1.46)),
    ),
    "layby.verge@1": Recipe(
        "Fence, timber utility poles, sagging conductors and distant banks. Open road on the X axis.",
        Empty,
        layby.verge,
    ),
    "city.shops@1": Recipe(
        "Street elevation with signs, shuttered or glazed displays and apartments above. "
        "Each bay is 2.86 m. Names and zero-based shop indices run from left to right as seen from +Z.",
        Shops,
        frontage.shops,
        shop_anchors,
        glazing=shop_glass,
    ),
    "street.tree@1": Recipe(
        "Broadleaf street tree with independent tapered forks, folded leaves and an optional iron grate. "
        "Set leaves to zero for bare branches. Check the actual bounds after changing seed or size.",
        Tree,
        grove.tree,
        lambda p: fixed(fork=(0, p.clearance, 0), crown=(0, (p.clearance + p.height) / 2, 0))(p),
    ),
    "street.planter@1": Recipe(
        "Timber tub on the ground, with iron hoops and individual blooms. Outer width about 1 m.",
        Planter,
        grove.planter,
        fixed(soil=(0, 0.388, 0), bloom=(0, 0.72, 0)),
    ),
    "ground.leaves@1": Recipe(
        "Scattered dry leaves in the local XZ plane. Width and depth describe the field of stems.",
        Windfall,
        grove.litter,
    ),
    "city.courtyard@1": Recipe(
        "Opposite street elevation with two trees. Near edge at the origin, paving on -Z, daylight or occupied at night.",
        Courtyard,
        courtyard.court,
        lambda p: fixed(street=(0, 0, -p.distance / 2), windows=(0, 5.075, -p.distance))(p),
    ),
    "city.block@1": Recipe(
        "An exterior elevation with recessed windows, awnings, dormers and roof stacks. Each bay is 2.86 m. Front at +Z.",
        Elevation,
        civic.block,
        lambda p: fixed(centre=(0, p.floors * 1.676, 0), cornice=(0, p.floors * 3.352 + 0.42, 0.29))(p),
    ),
    "street.clock@1": Recipe(
        "Double-sided 1.18 m clock. Pole foot is 3.014 m below the origin. Pendant drop measures up to the ceiling. Add two hands at hand and reverse.",
        StationClock,
        civic.clock,
        clock_marks,
        glazing=clock_glass,
    ),
    "street.second@1": Recipe(
        "Second hand. Attach to a clock at hand or reverse. Spin at -6 degrees/s on local Z.",
        SecondHand,
        civic.second,
        fixed(tip=(0, 0.429, 0)),
    ),
    "street.sign@1": Recipe(
        "Two-sided enamel sign, support extends reach metres down (pole) or up (pendant) from the centre. Arrows retain their physical direction.",
        Sign,
        civic.sign,
        fixed(face=(0, 0, 0.046)),
    ),
    "street.bench@1": Recipe(
        "Slatted waiting-room bench, y=0 at the feet. Wooden seat at y=.465. Front is +Z.",
        Slats,
        civic.bench,
        fixed(seat=(0, 0.465, 0), back=(0, 0.722, -0.249)),
    ),
    "luggage.case@1": Recipe(
        "Upright travel case with dark piping, leather straps, handle and optional paper baggage tag.",
        Suitcase,
        civic.suitcase,
        fixed(
            tag=(-0.032, 0.2815, 0.129),
            handle=(0, 0.502, 0.031),
            lift=(0, 0.519, 0.031),
            face=(0, 0.223, 0.118),
        ),
    ),
    "luggage.cart@1": Recipe(
        "Four-wheel baggage trolley. Load the .83 m wide platform at deck. Handle faces +Z.",
        Barrow,
        civic.barrow,
        fixed(deck=(0, 0.522, 0), handle=(0, 0.961, 1.134)),
    ),
    "street.bin@1": Recipe(
        "Litter basket with a lid and timber or painted staves.",
        Litter,
        civic.litter_bin,
        fixed(lid=(0, 0.917, 0)),
    ),
    "press.paper@1": Recipe(
        "Folded newspaper. The headline reads upright when viewed from above with -Z up.",
        Edition,
        civic.paper,
        lambda p: dict(
            headline=Pose(pos=(0, 0.014, -0.127), rot=(-90, 0, 0)),
            page=Pose(pos=(0, 0.014, 0), rot=(-90, 0, 0)),
        ),
    ),
    "street.kiosk@1": Recipe(
        "Newsstand with two glazed displays, printed covers and a register or shutter. The overhanging canopy extends to +1.8 m.",
        Kiosk,
        civic.kiosk,
        fixed(
            counter=(0, 0.968, 1.038),
            till=(0.471, 1.15, 0.88),
            sign=(0, 2.937, 0.963),
            display=(-1.033, 1.585, 0.95),
        ),
        glazing=kiosk_glass,
    ),
    "hall.vault@1": Recipe(
        "Iron station roof and tiled arcades. Each bay is 5.4 m along Z. Add a floor and separate platforms.",
        TransitHall,
        concourse.vault,
        hall_marks,
        glazing=arch_glass,
    ),
    "rail.platform@1": Recipe(
        "Stone platform at y=0 parallel to Z. The edge is at local x=0, paving extends towards +X.",
        Walk,
        concourse.platform,
        lambda p: fixed(kerb=(0.14, 0.001, 0), line=(0.416, 0.002, 0), centre=(p.width / 2, 0, 0))(p),
    ),
    "hall.suspension@1": Recipe(
        "Pendant lights and overhead wiring for the vault. Match bays and eave. Origin on the platform plane.",
        Suspension,
        concourse.catenary,
        lambda p: fixed(lamp=(4.244, 4.117, (p.bays % 2 == 0) * 2.7))(p),
    ),
    "rail.motor@1": Recipe(
        "17.07 m suburban car. Origin is rail level, +Z at the cab. Add four rail.axle units. Seat height 1.54 m. Automatic glass.",
        Motor,
        rail.motor,
        coach_marks,
        glazing=coach_glass,
    ),
    "rail.leaves@1": Recipe(
        "Three aligned sliding leaves for one hand. Mount two at motor:doors. Slide ±0.665 m on local X.",
        Doors,
        rail.leaves,
        lambda p: fixed(
            seam=(0, 1.04, 0.046),
            handle=((1 if p.hand == "right" else -1) * 0.127, 1.13, 0.115),
            window=((1 if p.hand == "right" else -1) * 0.332, 1.389, 0.018),
        )(p),
        glazing=leaf_glass,
    ),
    "rail.axle@1": Recipe(
        "Wheelset on X, tyre radius 0.45 m. Fits axle-0..3. Drive via type axle on a Z path.",
        Empty,
        rail.axle,
        fixed(hub=(0.858, 0, 0), tread=(0.75, -0.45, 0)),
    ),
    "rail.track@1": Recipe(
        "Two rails, sleepers and ballast along Z, with 1.435 m between running edges. Y=0 at rail head.",
        Track,
        rail.way,
        fixed(right=(0.751, 0, 0), left=(-0.751, 0, 0)),
    ),
    "works.cabinet@1": Recipe(
        "Sealed switch cabinet with door, locks, plinth and hinges. Attach a fascia to face.",
        Cabinet,
        switchgear.cabinet,
        lambda p: dict(face=Pose(pos=(0, 0, p.size[2] * 0.5))),
    ),
    "works.louver@1": Recipe(
        "Steel ventilation grille with inclined louvers in front of a perforated screen.",
        Louver,
        switchgear.louver,
    ),
    "works.fascia@1": Recipe(
        "Formed rectangular panel with removable equipment nameplates. Place controls at face.",
        Switchboard,
        switchgear.fascia,
        lambda p: dict(face=Pose(pos=(0, 0, p.size[2] * 0.5)), back=Pose(pos=(0, 0, -p.size[2] * 0.5))),
    ),
    "works.selector@2": Recipe(
        "Turned switch bezel, detents and exposed terminal. Mount works.lever@2 at spindle.",
        Empty,
        switchgear.selector,
        fixed(spindle=(0, 0, 0.03), contact=(0.086, -0.086, 0.01848)),
    ),
    "works.lever@2": Recipe(
        "Moulded phenolic lever and pointer, 0 to -55 degrees about local Z.",
        SwitchGrip,
        switchgear.lever,
        fixed(handle=(0, 0.061, 0.058)),
    ),
    "works.pilot@2": Recipe(
        "Indicator lamp with a prism lens, gasket and knurled locking ring.",
        SignalLight,
        switchgear.pilot,
        fixed(lens=(0, 0, 0.039)),
    ),
    "room.archive@1": Recipe(
        "Reading room with a book press, card index, panelled entrance and optional divided side windows.",
        ReadingRoom,
        reading.hall,
        lambda p: {
            name: Pose(pos=point, rot=(0, yaw, 0))
            for name, (point, yaw) in reading.Plan(p.width, p.depth, p.height).landmarks(p.windows).items()
        },
    ),
    "room.works@2": Recipe(
        "Machine hall with a flush drain, lined walls, pipework and switch boxes in the reveals.",
        EngineHall,
        mill.hall,
        lambda p: dict(center=Pose(pos=(0, p.height / 2, 0)), entrance=Pose(pos=(0, 1.3, p.depth / 2))),
    ),
    "room.works@1": Recipe(
        "Waterworks hall with a clear floor centred at the origin and high side openings.",
        EngineHall,
        works.hall,
        lambda p: dict(center=Pose(pos=(0, p.height / 2, 0)), entrance=Pose(pos=(0, 1.3, p.depth / 2))),
    ),
    "works.pump@2": Recipe(
        "Cast pump, threaded relief port and dual-scale pressure gauge. Optional round glass at dial +12.8 mm.",
        WaterPump,
        pump.pump,
        fixed(shaft=works.SHAFT, dial=works.GAUGE, vent=works.VENT, motor=(0, 0.656, -0.041)),
    ),
    "works.wheel@2": Recipe(
        "Dished handwheel with curved ribs, spinner and shaft nut. Turn about local Z.",
        Handwheel,
        pump.valve,
        lambda p: dict(handle=Pose(pos=(0, p.radius, p.radius * 0.612))),
    ),
    "works.pointer@2": Recipe(
        "Counterweighted manometer needle. Turn about Z.",
        Empty,
        pump.pointer,
        fixed(tip=(0, 0.09, 0.00645)),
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
    "works.wash@1": Recipe(
        "Standpipe with a downward open spout. Use spout as the source for runoff.",
        ServicePart,
        servicing.wash,
        fixed(spout=servicing.SPOUT, wheel=(0, 0.508, 0.217), impact=(servicing.SPOUT[0], 0, 0)),
    ),
    "works.header@1": Recipe(
        "Two bolted floor sockets with a large isolator and pressure line.",
        ToolCase,
        servicing.header,
        fixed(wheel=(0, 1.676, 0.53)),
    ),
    "works.bench@1": Recipe(
        "Two-metre fitter's bench with vice, tins, drawers and a spanner rack.",
        ServicePart,
        servicing.bench,
        fixed(vice=(-0.753, 1.038, 0.165), top=(0, 0.872, 0)),
    ),
    "works.trolley@1": Recipe(
        "Three-tray rolling parts cart with an oily rag.",
        ServiceCart,
        servicing.trolley,
        fixed(grip=(-0.512, 0.898, 0)),
    ),
    "works.hose@1": Recipe(
        "Coiled rubber hose and brass couplings on the floor.", Hose, servicing.coil, fixed()
    ),
    "works.sweep@1": Recipe(
        "Seeded clusters of loose plaster and rust flakes, on the XZ floor plane.", Sweep, servicing.sweep
    ),
    "works.tools@1": Recipe(
        "Wrenches, washers and an oil can resting on a level surface.",
        ServiceCart,
        servicing.kit,
        fixed(oiler=(0.218, 0.08, 0.067)),
    ),
    "works.case@2": Recipe(
        "Pressed steel field chest with rubber skids, hinges, draw latches and a separate handle.",
        ToolCase,
        mill.trunk,
        fixed(top=(0, 0.4355, 0), grip=(0, 0.187, 0.265)),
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
        "GLB actor with joints or morphs. Use cues for authored clips or performance for procedural Mixamo motion. Sockets follow named nodes.",
        ActorSpec,
        glb.actor,
        lambda p: {k: Pose() for k in p.sockets},
        family="actor",
    ),
    "library.prop@1": Recipe(
        "Pinned local .mprop mesh in metres. Uses the supplied anchors and native Meridian materials. Bind it as a mesh.",
        forge.Instance,
        forge.build,
        family="prop",
    ),
    "library.glb@1": Recipe(
        "Pinned self-contained rigid GLB (OPAQUE or MASK), metres, +Y up. Optional aging in object space. Use study for material slots.",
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


ASSETS["layby.pickup@2"] = replace(
    ASSETS["layby.pickup@1"],
    build=coachwork.pickup,
    doc="Two-tone pickup with rolled arches, open wheel housings and pressed cab. Mount layby.axle@2 at front and rear. +Z forward.",
)


ASSETS["layby.axle@2"] = replace(
    ASSETS["layby.axle@1"],
    build=coachwork.axle,
    doc="Pair of rolling 370 mm tyres, vented metal rims and raised whitewalls. X axle. Use motion type axle, radius .37.",
)
ASSETS["layby.tyres@2"] = replace(
    ASSETS["layby.tyres@1"],
    build=coachwork.tyres,
    doc="Loose ribbed rubber tyres with staggered block tread. Upright or a horizontal stack. Ground at y=0.",
)


ASSETS["layby.pump@2"] = replace(
    ASSETS["layby.pump@1"],
    build=forecourt.pump,
    doc="Pressed porcelain dispenser with two open counters, mechanical rolls, sealed dial and a ribbed trigger gun on +X. Glaze at window.",
)


ASSETS["layby.neon@2"] = replace(
    ASSETS["layby.neon@1"],
    build=tubing.neon,
    doc="Cold cathode glass. Attach to layby.marquee@2 at tubes. Apply circuit to this part.",
)
ASSETS["layby.marquee@2"] = replace(
    ASSETS["layby.marquee@1"],
    build=tubing.marquee,
    doc="Formed curb, fluted posts, transformer, channel reflectors and insulators for layby.neon@2.",
)


# Only these paired versions are interchangeable in the finishing pass.
# Sharing a name prefix alone does not grant permission to replace a part.
REFINEMENTS = {
    f"layby.{name}@1": f"layby.{name}@2"
    for name in ("pickup", "axle", "tyres", "pump", "neon", "marquee", "stock", "oil", "garage", "canopy")
}


ASSETS["layby.stock@2"] = replace(
    ASSETS["layby.stock@1"],
    build=merchandise.stock,
    doc="Period die-cut carton, rolled tin or moulded quart bottle. Two printed faces per item. Arrange on a shelf.",
)
ASSETS["layby.oil@2"] = replace(
    ASSETS["layby.oil@1"],
    build=merchandise.oilcan,
    doc="Lapped lithographic oil tin with a seamed lid, crimped filler and wraparound type.",
)


ASSETS["layby.garage@2"] = replace(
    ASSETS["layby.garage@1"],
    build=servicestation.garage,
    doc="Full service bay and store. Rigged hoist, V8, belt drive, adjustable shelving and price rails. Retains the surveyed sockets.",
)


ASSETS["layby.canopy@2"] = replace(
    ASSETS["layby.canopy@1"],
    build=servicestation.canopy,
    doc="Rolled eaves and reflectors, raised metal lettering, curb, turned columns, safety gear and service fittings.",
)


def recipe(name):
    if name not in ASSETS:
        raise ValueError(f"unknown asset {name}, inspect catalog or file a generator request")
    return ASSETS[name]
