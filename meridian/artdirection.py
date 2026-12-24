"""Data-only art direction. Vocabulary, reference observations and shot overrides.

Words below name things that can actually be built. Unrecognised prose remains
in the brief. Image semantics come from optional human or agent observations.
No input ever selects an executable, template, Python module or remote service.
"""

import re
import unicodedata
from collections import deque
from dataclasses import dataclass
from itertools import islice
from typing import Annotated, Literal, get_args

from pydantic import Field, model_validator

from .aging import Aging
from .briefing import story_lines
from .choreography import Choreography
from .decor import Dressing
from .decor import resolve as resolve_dressing
from .glb_aging import ImportAging
from .inscriptions import FOLDERS, read_marks
from .layout import Pair, Relative, Zone, depths
from .prop_library import PropEntry
from .room_plan import FloorPlan
from .spec import Anchor, Color, ImagePoint, Name, Point, Portrait, Record, ScreenPath, ScreenSpan, Weather
from .titles import Titles

Unit = Annotated[float, Field(ge=0, le=1)]
Setting = Literal["valley", "shore", "glasshouse", "workshop", "archive", "pump-room", "interior"]
Light = Literal["dawn", "day", "dusk", "night", "storm"]
Slot = Literal[
    "wood",
    "plaster",
    "paper",
    "roof",
    "moss",
    "leaf",
    "soil",
    "stone",
    "water",
    "frame",
    "paint",
    "clay",
    "metal",
    "leather",
    "sky",
]
BASE = dict(
    wood="825c42",
    plaster="c4b390",
    paper="d1c5a9",
    roof="474e57",
    moss="566631",
    leaf="4b6738",
    soil="644f40",
    stone="786f60",
    water="356462",
    frame="41645c",
    paint="49736c",
    clay="ae6442",
    metal="9a7541",
    leather="734533",
    sky="a9bacc",
)
SHORES = "bergsee* waldsee* stausee* seeufer* seespiegel* seeoberflaeche* bootsteg* bootssteg* anlegesteg* bootsanleg* seesteg* lake lakes lakeside lakeshore* lakefront pier jetty jetties"
SETTINGS = {
    "shore": SHORES,
    "valley": "bergdorf* bergdoerfer weiler holzhaus* holzhaeus* shrine* schrein schreine schreins torii* mountain-village village* minka* rural",
    "glasshouse": "gewaechshaus* glashaus* greenhouse* glasshouse* orangerie* conservatory palmarium pflanzbank",
    "pump-room": "pumpenraum* pumpenhalle* wasserwerk* pumpwerk* maschinenhalle* pumphouse waterworks pump-room",
    "archive": "archiv* bibliothek* kartei* lesesaal* regalwand* katalogfach* buecherregal* buero* archive* library office study bookshelves bookshelf bookcase* reading-room card-catalog* drawer-pull*",
    "workshop": "werkstatt* atelier* werkraum* schreinerei* garage* workshop* shop-floor werkbank* workbench*",
    "interior": "zimmer* innenraum* haus raum apartment* room* interior* studio hut cabin hausinner*",
}


@dataclass(frozen=True)
class Stock:
    words: str
    asset: str
    colors: tuple = ()
    # Leveled location, free floor or a finite surface.
    support: str = "floor"
    preset: tuple = ()


STOCK = {
    "lake": Stock(
        "bergsee* waldsee* stausee* seeufer* seespiegel* seeoberflaeche* lake lakes lakeside lakeshore* lakefront",
        "land.lake@1",
        ("color:water",),
        "site",
    ),
    "ridge": Stock(
        "berghang* berghaeng* bergkette* berggrat* hoehenzug* hoehenzuege* grat graete ridge ridges treeline mountainside*",
        "land.ridge@1",
        ("leaf", "rock:stone"),
        "site",
    ),
    "pier": Stock(
        "bootsteg* bootssteg* anlegesteg* bootsanleg* seesteg* pier jetty jetties",
        "rural.pier@1",
        ("timber:wood",),
        "site",
    ),
    "chest": Stock("tansu holztruhe* truhen* chest chests", "rural.chest@1", ("wood",)),
    "cushion": Stock(
        "kissen* sitzkissen* bodenkissen* cushion* zabuton*", "rural.cushion@1", ("color:frame",)
    ),
    "house": Stock(
        "haus haeuser* holzhaus* holzhaeus* bauernhaus* veranda* terrasse* schiebetuer* schiebewand* tatami* washitsu* komai igusa tuer* schwelle* dach daecher* ziegelda* minka house* porch doorway door* shoji* cottage* dwelling* roof*",
        "rural.house@1",
        ("wood", "plaster", "roof", "paper", "moss"),
        "site",
    ),
    "shrine": Stock(
        "schrein schreins schreine heiligtum* shrine* sanctuary*",
        "rural.shrine@1",
        ("wood", "roof", "moss"),
        "site",
    ),
    "gate": Stock(
        "torii* schreintor* shrine-gate torbogen*", "rural.gate@1", ("wood", "cap:roof", "moss"), "site"
    ),
    "lantern": Stock(
        "steinlaterne* toro* stone-lantern* laterne* lantern*",
        "rural.lantern@1",
        ("color:stone", "moss"),
        "site",
    ),
    "brook": Stock(
        "bach* gewaesser* fluesschen fluss* stromschnelle* brook* river* creek* stream streams",
        "land.brook@1",
        ("color:water", "stone", "moss"),
        "site",
    ),
    "bridge": Stock(
        "steg* holzsteg* brueck* holzbrueck* bridge* footbridge*", "rural.bridge@1", ("wood",), "site"
    ),
    "forest": Stock(
        "vegetation* wald* bewaldet* baeume* baum* unterholz* dschungel* jungle* forest* tree* grass* woodland* undergrowth*",
        "land.flora@1",
        ("leaf", "bark:wood", "grass:moss"),
        "site",
    ),
    "ground": Stock(
        "hang haenge boden waldboden weg weges pfad* trail* path* soil ground",
        "land.ground@1",
        ("soil", "moss", "trail:stone"),
        "site",
    ),
    "rock": Stock(
        "fels* stein steine steinen boulder* rock* stone stones",
        "land.stone@1",
        ("color:stone", "moss"),
        "floor",
    ),
    "fern": Stock(
        "farn* wedel* topfpflanz* pflanze pflanzen bracken fern ferns plant plants foliage monstera*",
        "land.fern@1",
        ("leaf", "color:clay"),
        "floor",
    ),
    "leaves": Stock(
        "laub* blaetter blaettern blaetterhauf* blaetterdach* blaetterdeck* blatt* ranke* leaf leaves vine*",
        "ground.leaves@1",
        ("leaf:moss",),
        "site",
    ),
    "houseglass": Stock(
        "gewaechsh* glash* treibha* orangerie* greenhouse* glasshouse* conservatory glass-roof glaskuppel* eisenbogen* eisenboegen*",
        "garden.house@1",
        ("frame", "wall:plaster", "leaf"),
        "site",
    ),
    "table": Stock(
        "tisch* holztisch* schreibtisch* pflanzbank* werkbank* bank arbeitstisch* desk* workbench* bench table* potting-bench*",
        "set.table@1",
        ("color:wood", "frame"),
    ),
    "stool": Stock("hocker* schemel* stool*", "set.stool@1", ("color:wood", "frame")),
    "drawers": Stock(
        "kartei* kommode* schublad* aktenschrank* schrank* schraenk* cabinet* drawer* chest-of-drawers",
        "set.drawers@1",
        ("color:paint",),
    ),
    "crate": Stock(
        "kiste* holzkiste* obstkiste* crate* box boxes", "set.crate@1", ("color:wood", "bands:metal")
    ),
    "dossier": Stock(FOLDERS, "set.dossier@1", ("paper", "cloth:frame"), "table"),
    "pencil": Stock(
        "bleistift bleistiftspitze bleistiftspitzen bleistifts bleistifte bleistiften bleistiftes pencil pencils",
        "set.pencil@1",
        (),
        "table",
    ),
    "ledger": Stock(
        "buch buches buecher* band baende* notizbuch* kladde* hauptbuch* kassenbuch* einband* book books ledger* journal* notebook*",
        "set.ledger@1",
        ("color:leather",),
        "table",
    ),
    "crock": Stock(
        "schale* tonschale* schuessel* keramikschale* bowl* dish*",
        "set.crock@1",
        ("color:clay",),
        "table",
        preset=(("shape", "bowl"),),
    ),
    "mug": Stock(
        "becher* tasse* kaffeetasse* mug* cup cups",
        "set.crock@1",
        ("color:paper",),
        "table",
        preset=(("shape", "mug"), ("surface", "porcelain")),
    ),
    "jar": Stock(
        "krug* dose dosen gefaess* jar* vase* jug*",
        "set.crock@1",
        ("color:clay",),
        "table",
        preset=(("shape", "jar"),),
    ),
    "pot": Stock(
        "topf toepfe blumentopf* tontopf* flowerpot* pot pots",
        "set.crock@1",
        ("color:clay",),
        "table",
        preset=(("shape", "pot"),),
    ),
    "bottle": Stock(
        "flasche flaschen glasflasche* apothekerflasche* medizinflasche* braunglasflasche* wasserflasche* bottle bottles vial vials",
        "set.glass@1",
        support="table",
    ),
    "tumbler": Stock(
        "trinkglas* wasserglas* trinkglaeser* wasserglaeser* tumbler tumblers",
        "set.glass@1",
        support="table",
        preset=(("shape", "tumbler"), ("height", 0.112), ("diameter", 0.078)),
    ),
    "glassjar": Stock(
        "einmachglas* einmachglaeser* marmeladenglas* vorratsglas*",
        "set.glass@1",
        support="table",
        preset=(("shape", "jar"), ("height", 0.152), ("diameter", 0.104)),
    ),
    "tap": Stock(
        "hahn* wasserhahn* armatur* faucet* tap taps spigot*",
        "set.tap@1",
        ("color:metal", "handle:paint"),
        "table",
    ),
    "lamp": Stock(
        "lampe* tischlampe* schreibtischlampe* lamp lamps tasklight*",
        "set.lamp@1",
        ("color:frame",),
        "table",
    ),
    "paper": Stock("zeitung* newspaper* zeitschrift*", "press.paper@1", (), "table"),
    "pump": Stock(
        "pumpe pumpen wasserpumpe* manometer* druckmesser* pump pumps gauge* motor*",
        "works.pump@2",
        ("color:paint",),
    ),
    "trolley": Stock("werkzeugwagen* rollwagen* trolley* cart", "works.trolley@1"),
    "hose": Stock("schlauch* schlaeuche* hose hoses", "works.hose@1"),
    "case": Stock("werkzeugkoffer* werkzeugkiste* metallkiste* toolbox* toolcase*", "works.case@2"),
    "tools": Stock(
        "werkzeug werkzeuge werkzeugen schraubenschluessel* wrenches wrench tools tool",
        "works.tools@1",
        (),
        "table",
    ),
    "oil": Stock("oeldose* oelkanne* oilcan* oil-can*", "layby.oil@2", ("c:paint",), "table"),
    "tyres": Stock("reifen* tyres tires", "layby.tyres@2"),
    "suitcase": Stock("koffer* reisekoffer* luggage* suitcase*", "luggage.case@1"),
    "bench": Stock("sitzbank* parkbank* park-bench*", "street.bench@1"),
    "bin": Stock("papierkorb* muelltonne* dustbin* bin bins", "street.bin@1"),
    "planter": Stock("blumenkuebel* blumen* planter* flowerbed*", "street.planter@1"),
    "switchgear": Stock("schaltschrank* schaltanlage* switchgear*", "works.cabinet@1", ("color:frame",)),
}


# A gate on the waterline has bracing, tide marks and a painted finish.
WATERGATE = Stock(STOCK["gate"].words, "rural.watergate@1", ("paint", "cap:roof"), "site")
MOORING = Stock(STOCK["pier"].words, "rural.pier@2", STOCK["pier"].colors, "site")


class Sample(Record):
    """Normalized [left, top, right, bottom] on the upright photograph."""

    slot: Slot
    rect: tuple[Unit, Unit, Unit, Unit] = (0, 0, 1, 1)
    strength: Unit = 0.76

    @model_validator(mode="after")
    def ordered(self):
        a, b, x, y = self.rect
        if a >= x or b >= y:
            raise ValueError("use a non-empty normalized rectangle")
        return self


UV = tuple[Unit, Unit]
Span = tuple[UV, UV]
Dimension = Literal["width", "depth", "height", "length", "opening", "size"]
Length = Annotated[float, Field(ge=0.005, le=500, strict=True)]


class Measure(Record):
    """Approximate length from equally foreshortened segments in an upright image."""

    object: Name
    field: Dimension
    span: Span
    baseline: Span
    baseline_m: float = Field(ge=0.005, le=500)
    assumption: str = Field(min_length=8, max_length=400)


class PlaneSpan(Record):
    """Both points must lie on the physical plane of the reference rectangle."""

    span: Span
    allow_extrapolation: bool = Field(False, strict=True)
    max_shift_m: float | None = Field(None, gt=0, le=500, strict=True)


class Control(PlaneSpan):
    """A known length held out of the four-point fit, evaluated before set construction."""

    id: Name
    expected_m: Length
    tolerance_m: float = Field(gt=0, le=500, strict=True)


class ContactMark(Record):
    """Footprint centre and optional directed line parallel to the model's positive X axis."""

    center: UV
    axis: Span | None = None
    max_shift_m: float | None = Field(None, gt=0, le=500, strict=True)
    max_turn_deg: float | None = Field(None, gt=0, le=180, strict=True)

    @model_validator(mode="after")
    def directed(self):
        if self.axis is None and self.max_turn_deg is not None:
            raise ValueError("max_turn_deg needs a directed axis")
        return self


class ContactCheck(ContactMark):
    """Held out of the fit and compared in the local coordinates of a support."""

    tolerance_m: float = Field(gt=0, le=500, strict=True)
    tolerance_deg: float | None = Field(None, gt=0, le=180, strict=True)

    @model_validator(mode="after")
    def angular_limit(self):
        if (self.axis is None) != (self.tolerance_deg is None):
            raise ValueError("supply both axis and tolerance_deg to check a direction")
        return self


class SurfaceLayout(Record):
    """Register a measured rectangle in metres relative to the centre of one support."""

    on: Name
    origin_m: Pair = (0, 0)
    yaw_deg: float = Field(0, ge=-360, le=360, strict=True)
    match_top: bool = Field(False, strict=True)
    pin: dict[Name, ContactMark] = Field(default_factory=dict, max_length=128)
    verify: dict[Name, ContactCheck] = Field(default_factory=dict, max_length=128)

    @model_validator(mode="after")
    def anchored(self):
        if not (self.pin or self.verify):
            raise ValueError("supply at least one footprint in pin or verify")
        if self.on in self.pin or self.on in self.verify:
            raise ValueError("a support cannot be placed on itself")
        if self.pin.keys() & self.verify.keys():
            raise ValueError("verify a pinned footprint in another image")
        if self.match_top and (not self.pin or self.origin_m != (0, 0) or self.yaw_deg != 0):
            raise ValueError("match_top needs a pin and the whole aligned top centred on its support")
        if any(abs(x) > 500 for x in self.origin_m):
            raise ValueError("use a local support origin within 500 metres")
        return self

    def targets(self):
        if self.on == "room":
            yield "house"
        elif self.on != "floor":
            yield self.on
        yield from self.pin
        yield from self.verify


class ReferencePlane(Record):
    """Clockwise in the upright image. The first side is the real width."""

    corners: tuple[UV, UV, UV, UV]
    width_m: Length
    height_m: Length
    basis: Literal["measured", "assumed"]
    assumption: str = Field(min_length=8, max_length=400)
    checks: list[Control] = Field(default_factory=list, max_length=12)
    layout: SurfaceLayout | None = Field(None, exclude_if=lambda x: x is None)

    @model_validator(mode="after")
    def independent(self):
        if len(set(c.id for c in self.checks)) < len(self.checks):
            raise ValueError("use distinct plane check IDs")
        for c in self.checks:
            if all(p in self.corners for p in c.span):
                raise ValueError(f"{c.id}: use an independent span outside the calibration marks")
        return self


class PlaneMeasure(PlaneSpan):
    object: Name
    field: Dimension
    plane: Name


class SpanMark(Record):
    """The two ends of a measured feature in one upright reference image."""

    anchors: tuple[Anchor, Anchor]
    points: tuple[ImagePoint, ImagePoint]

    @model_validator(mode="after")
    def distinct(self):
        if self.anchors[0] == self.anchors[1] or self.points[0] == self.points[1]:
            raise ValueError("a measured span needs two distinct anchors and points")
        return self


class ScreenMark(Record):
    """A point on the upright study image, assigned to an existing shot and anchor."""

    shot: Name
    target: Anchor
    point: ImagePoint
    format: Literal["landscape", "portrait"] = "landscape"
    edge: Literal["start", "end", "both"] = "both"
    span: SpanMark | None = Field(None, exclude_if=lambda x: x is None)


class Observation(Record):
    source: str = Field(min_length=1, max_length=400)
    subjects: list[Name] = Field(default_factory=list, max_length=32)
    screens: list[ScreenMark] = Field(default_factory=list, max_length=64, exclude_if=lambda p: not p)
    samples: list[Sample] = Field(default_factory=list, max_length=32)
    measurements: list[Measure | PlaneMeasure] = Field(default_factory=list, max_length=24)
    planes: dict[Name, ReferencePlane] = Field(
        default_factory=dict, max_length=8, exclude_if=lambda p: not p
    )
    sha256: str | None = Field(None, pattern=r"^[a-f0-9]{64}$", exclude_if=lambda h: h is None)
    note: str | None = Field(None, min_length=3, max_length=800)

    def measured_objects(self):
        for m in self.measurements:
            yield m.object
        for plane in self.planes.values():
            if plane.layout:
                yield from plane.layout.targets()

    def targets(self):
        return list(dict.fromkeys([*self.subjects, *self.measured_objects()]))

    @model_validator(mode="after")
    def plane_names(self):
        for m in self.measurements:
            if isinstance(m, PlaneMeasure) and m.plane not in self.planes:
                raise ValueError(f"{self.source}: unknown plane {m.plane}")
        return self


class Request(Relative):
    """Override a named suggestion or supply a versioned built-in recipe."""

    kind: Name | None = None
    asset: str | None = Field(None, max_length=120)
    count: int | None = Field(None, ge=1, le=64, strict=True)
    params: dict = Field(default_factory=dict)
    color: Color | None = None
    wear: Unit | None = None
    on: Name | None = None
    at: Pair | None = None
    zone: Zone | None = None
    yaw: float | None = Field(None, ge=-360, le=360)
    pos: Point | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.partner and (self.pos is not None or (self.count or 1) != 1):
            raise ValueError("lit_by or beside needs a single prop on a shared surface")
        if self.asset and self.kind:
            raise ValueError("choose a stock kind or a versioned asset")
        if sum(x is not None for x in (self.at, self.zone, self.pos)) > 1:
            raise ValueError("choose one of at, zone, pos")
        if (self.pos and self.on) or ((self.at or self.pos) and (self.count or 1) != 1):
            raise ValueError("pin a single object, pos is in world coordinates")
        return self


class Framing(Record):
    target: Anchor | None = None
    mode: Literal["hold", "orbit", "approach", "depart", "cross", "crane"] | None = None
    radius: float | None = Field(None, gt=0.001, le=280)
    fill: float | None = Field(None, ge=0.1, le=0.98)
    yaw: float | None = None
    pitch: float | None = Field(None, ge=-86, le=86)
    sweep: float | None = Field(None, ge=-270, le=270)
    travel: float | None = Field(None, ge=0, le=4)
    bias: Point | None = None
    iris_mm: float | None = Field(None, ge=0, le=170)
    arc: float | None = Field(None, ge=0, le=180)
    pitch_arc: float | None = Field(None, ge=0, le=86)
    fov: float | None = Field(None, ge=8, le=91)
    must_see: list[Anchor] | None = Field(None, max_length=16)
    screen: ScreenPath | None = Field(None, exclude_if=lambda x: x is None)
    span: ScreenSpan | None = Field(None, exclude_if=lambda x: x is None)
    portrait: Portrait | None = Field(None, exclude_if=lambda x: x is None)
    safe_margin: float | None = Field(None, ge=0, lt=0.5, exclude_if=lambda x: x is None)
    min_transmission: Unit | None = Field(None, exclude_if=lambda x: x is None)
    left_of: tuple[Anchor, Anchor] | None = Field(None, exclude_if=lambda x: x is None)
    front_deg: float | None = Field(None, gt=0, le=90, exclude_if=lambda x: x is None)

    def anchors(self):
        if self.target:
            yield self.target
        yield from self.must_see or ()
        yield from self.left_of or ()
        if self.span:
            yield from self.span.anchors
        if self.portrait:
            yield from self.portrait.must_see
            if self.portrait.span:
                yield from self.portrait.span.anchors


class Guide(Record):
    version: Literal[1] = 1
    glb_aging: ImportAging | None = Field(None, exclude_if=lambda value: value is None)
    kit_aging: Aging | None = Field(None, exclude_if=lambda value: value is None)
    setting: Setting | None = None
    seed: int | None = Field(None, ge=0, le=4294967295, strict=True)
    wear: Unit | None = None
    wet: Unit | None = None
    growth: Unit | None = None
    light: Light | None = None
    weather: Weather | None = None
    density: Literal["bare", "sparse", "normal", "rich"] = "normal"
    dressing: Dressing | Literal["auto", False] | None = Field(None, exclude_if=lambda x: x is None)
    auto_closeups: bool = Field(True, strict=True, exclude_if=lambda enabled: enabled)
    auto_relations: bool = Field(True, strict=True, exclude_if=lambda enabled: enabled)
    auto_composition: bool = Field(True, strict=True, exclude_if=lambda enabled: enabled)
    sample_emitters: bool = Field(False, strict=True, exclude_if=lambda enabled: not enabled)
    palette: dict[Slot, Color] = Field(default_factory=dict)
    observations: list[Observation] = Field(default_factory=list, max_length=128)
    exclude: list[Name] = Field(default_factory=list, max_length=100)
    objects: dict[Name, Request] = Field(default_factory=dict, max_length=128)
    titles: Titles = Field(default_factory=list, exclude_if=lambda x: not x)
    choreography: Choreography | None = Field(None, exclude_if=lambda x: x is None)
    props: dict[Name, PropEntry] = Field(default_factory=dict, max_length=128)
    shots: dict[Name, Framing] = Field(default_factory=dict, max_length=999)
    room: tuple[float, float, float] | None = None
    architecture: Literal["archive", "works", "plan"] | None = Field(None, exclude_if=lambda x: x is None)
    floorplan: FloorPlan | None = Field(None, exclude_if=lambda x: x is None)
    windows: bool | None = Field(None, strict=True, exclude_if=lambda x: x is None)
    shelf_fill: float | None = Field(None, strict=True, ge=0, le=1, exclude_if=lambda x: x is None)
    shelf_lights: bool | None = Field(None, strict=True, exclude_if=lambda x: x is None)
    courtyard: bool | None = Field(None, strict=True, exclude_if=lambda x: x is None)
    # Distinct locations may use the same setting. This string only salts the stable seed.
    location: Name | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.room and not all(lo <= n <= hi for n, lo, hi in zip(self.room, (6, 6, 3.4), (36, 40, 12))):
            raise ValueError("room expects [width 6–36, depth 6–40, height 3.4–12] metres")
        if self.floorplan or self.architecture == "plan":
            if self.architecture not in (None, "plan") or any(
                v is not None for v in (self.shelf_lights, self.shelf_fill)
            ):
                raise ValueError("floorplan requires plan architecture without archive options")
            if self.floorplan and self.windows is not None:
                raise ValueError("define windows in floorplan.openings")
            if (
                self.floorplan
                and self.room
                and self.room != (*self.floorplan.rooms["main"].size, self.floorplan.height)
            ):
                raise ValueError("room dimensions conflict with floorplan")
            if self.setting in ("valley", "shore", "glasshouse"):
                raise ValueError("floorplan requires an interior")
        if self.room and self.setting in ("valley", "shore"):
            raise ValueError("room dimensions apply to interiors")
        if reserved := (STOCK.keys() | {"floor", "room", "hall"}) & self.props.keys():
            raise ValueError(f"reserved prop names {sorted(reserved)}. Use new IDs")
        prop_words(self.props)
        if any(k not in STOCK and k not in self.props for k in self.exclude):
            raise ValueError("exclude accepts stock names or guide props. Inspect design-library")
        for observation in self.observations:
            for key in observation.measured_objects():
                if key in self.exclude:
                    raise ValueError(f"{key}: measured and excluded")
        depths({key: q.partner for key, q in self.objects.items() if q.partner})
        for key, entry in self.objects.items():
            if entry.beside and (
                entry.beside in self.exclude
                or entry.beside not in self.objects.keys() | STOCK.keys() | self.props.keys()
            ):
                raise ValueError(f"{key}: beside needs another prop in this set")
            if entry.lit_by:
                lamp = self.objects.get(entry.lit_by, Request())
                if (
                    entry.lit_by == key
                    or entry.lit_by in self.exclude
                    or (lamp.kind or entry.lit_by) != "lamp"
                    and lamp.asset != "set.lamp@1"
                ):
                    raise ValueError(f"{key}: lit_by expects a separate desk lamp in this set")
            if key in self.props and (
                entry.asset or entry.kind or entry.params or entry.color or entry.wear is not None
            ):
                raise ValueError(f"{key}: set placement in objects and mesh options in props")
            if entry.kind and entry.kind not in STOCK:
                raise ValueError(f"{key}: unknown kind {entry.kind}. Inspect design-library")
            if key in STOCK and (entry.asset or entry.kind and entry.kind != key):
                raise ValueError(
                    f"{key}: choose a new object id when substituting a different kind or asset"
                )
            if key in self.exclude or entry.kind in self.exclude:
                raise ValueError(f"{key}: requested and excluded")
        if self.glb_aging is not None:
            self.props = {
                name: prop.model_copy(update={"glb_aging": self.glb_aging})
                if prop.glb_aging is None and (not prop.mesh or prop.mesh.file.lower().endswith(".glb"))
                else prop
                for name, prop in self.props.items()
            }
        if self.kit_aging is not None:
            # Carry the default into portable, unresolved slots. A per-object
            # policy takes precedence. Finished meshes are never weathered twice.
            self.props = {
                name: prop.model_copy(update={"kit_aging": self.kit_aging})
                if prop.kit_aging is None
                and (not prop.mesh or prop.mesh.file.lower().endswith(".kit.yaml"))
                else prop
                for name, prop in self.props.items()
            }
        return self


def library(guide_path=None):
    info = dict(
        settings=SETTINGS,
        variants={
            "interior": {
                "hall": {
                    "asset": "room.plan@1",
                    "field": "floorplan",
                    "targets": ["center", "main", "<room>", "<opening>", "<service>"],
                }
            },
            "archive": {
                "hall": {
                    "asset": "room.archive@1",
                    "channels": [
                        "wall:plaster",
                        "frame:frame",
                        "stripe:paint",
                        "timber:wood",
                        "paper:paper",
                    ],
                    "views": BUILDING,
                    "targets": ["center", "shelves", "index", "left_window", "right_window", "entrance"],
                    "exterior": "city.courtyard@1",
                },
            },
            "shore": {
                "gate": {"asset": WATERGATE.asset, "channels": WATERGATE.colors, "support": "site"},
                "pier": {
                    "asset": MOORING.asset,
                    "channels": MOORING.colors,
                    "support": "site",
                    "when": "rope knot or explicit hitch parameter",
                },
            },
        },
        slots=list(get_args(Slot)),
        objects={
            k: dict(
                words=p.words, asset=p.asset, defaults=dict(p.preset), channels=p.colors, support=p.support
            )
            for k, p in STOCK.items()
        },
    )
    if guide_path is not None:
        from pathlib import Path

        from .io import read
        from .prop_library import library_props

        path = Path(guide_path).resolve()
        guide = Guide.model_validate(read(path))
        info["props"] = library_props(guide, path.parent)
    return info


def plain(s):
    s = s.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def words(text):
    return re.findall(r"[a-z0-9]+(?:-[a-z]+)?|[,.;:!?\n]", plain(text))


def matches(word, patterns):
    return any((word.startswith(p[:-1]) if p.endswith("*") else word == p) for p in patterns.split())


def seen(text, patterns):
    return any(matches(k, patterns) for k in words(text))


def clauses(text):
    """Keep local negation and context. A negative shot does not erase another shot's subject."""
    phrase, minus = [], False
    for token in words(text):
        if token in (".", ",", ";", ":", "!", "?", "\n", "aber", "sondern", "but", "with", "mit"):
            phrase, minus = [], False
            continue
        if token in (
            "ohne",
            "without",
            "kein",
            "keine",
            "keinen",
            "keiner",
            "keinem",
            "keines",
            "no",
            "neither",
            "nor",
        ):
            phrase, minus = [], True
            continue
        if minus and token in ("schnitt", "unterbrechung", "cut", "cuts", "cutting", "interruption"):
            phrase, minus = [], False
            continue
        yield phrase[-4:], token, minus
        phrase = [*phrase[-4:], token]


def prop_words(props):
    """Literal, normalized phrases. Clause breaks and negations cannot be aliases."""
    lookup = {}
    for key, prop in props.items():
        for label in prop.words:
            seq = tuple(words(label))
            if (
                not 1 <= len(seq) <= 5
                or " ".join(seq) != " ".join(plain(label).split())
                or len(list(clauses(label))) != len(seq)
            ):
                raise ValueError(f"{key}: use one to five literal words per alias, got {label!r}")
            if seq in lookup:
                raise ValueError(f"{key}: duplicate prop phrase {label!r} used by {lookup[seq]}")
            lookup[seq] = key
    return lookup


def phrases(text, lookup):
    """Prefer the longest supplied phrase without double-counting its stock nouns."""
    if not lookup:
        for context, word, minus in clauses(text):
            yield context, word, minus, None
        return
    stream = clauses(text)
    window = deque(islice(stream, 5))
    while window:
        context, word, minus = window[0]
        seq = ()
        selected, take = None, 1
        for before, token, _ in window:
            if seq and not before:  # sentence, conjunction or negation
                break
            seq += (token,)
            if seq in lookup:
                selected, word, take = lookup[seq], " ".join(seq), len(seq)
        yield context, word, minus, selected
        for _ in range(take):
            window.popleft()
        window.extend(islice(stream, take))


def stock_words(word):
    if word.startswith("tuerkis"):  # A colour, not a match for the door prefix "tuer*".
        return []
    # A desk lamp is a lamp. Its shorter desk prefix is a support, not a
    # second main subject. Equal-length matches keep catalog ordering.
    best, choices = 0, []
    for key, entry in STOCK.items():
        for term in entry.words.split():
            root = term.removesuffix("*")
            if len(root) < best or not (word.startswith(root) if term.endswith("*") else word == term):
                continue
            if len(root) > best:
                best = len(root)
                choices.clear()
            if key not in choices:
                choices.append(key)
    return choices


FILL_TINTS = {
    "wasser": "f6fdff",
    "water": "f6fdff",
    "tee": "d88b41",
    "tea": "d88b41",
    "kaffee": "642e13",
    "coffee": "642e13",
}


def vessel_for(context, word):
    """Only attach a drink immediately bound to a glass vessel in this clause."""
    if word not in FILL_TINTS or not context or set(context) & {"ohne", "kein", "without", "no", "not"}:
        return None
    for i, noun in enumerate(reversed(context)):
        if noun in (
            "samt",
            "of",
            "gefuellt",
            "filled",
            "mit",
            "with",
            "kaltem",
            "heissem",
            "cold",
            "hot",
            "frischem",
        ):
            continue
        if noun in ("glas", "glass"):
            return "tumbler"
        if i or noun == "tumbler":
            return next((k for k in stock_words(noun) if STOCK[k].asset == "set.glass@1"), None)
        break
    return None


def mentions(text, lookup=None, *, interior=False):
    hits, negative, modifiers = {}, {}, {}
    for context, word, minus, prop in phrases(text, lookup):
        if not prop and matches(word, "buecherregal* karteifach* drawer-pull*"):
            # These compound nouns belong to the casework, not to a loose ledger or cabinet.
            continue
        options = [prop] if prop else stock_words(word)
        # A standalone "Buchs" can be a box tree. The genitive article
        # distinguishes the insert "des abgewetzten Buchs".
        if not prop and word == "buchs" and set(context) & {"des", "eines", "dieses", "seines", "ihres"}:
            options = ["ledger"]
        # "We see a gate" is not a request for open water. German articles and
        # prepositions identify the noun, including an intervening adjective.
        if (
            not prop
            and word in ("see", "sees")
            and set(context[-3:])
            & {
                "am",
                "im",
                "der",
                "den",
                "dem",
                "des",
                "ein",
                "einen",
                "einem",
                "eines",
                "vom",
                "zum",
                "ueber",
                "auf",
            }
        ):
            options = ["lake"]
        for k in options:
            if interior and not prop and k == "house" and matches(word, "tuer* door*"):
                continue
            (negative if minus else hits).setdefault(k, word)
            if not minus:
                cue = context[-3:]
                if not prop and k == "bottle" and word.startswith("braunglas"):
                    cue = [*cue, "braun"]
                modifiers.setdefault(k, []).append(cue)
    if hits.keys() & {"bottle", "tumbler", "glassjar"}:
        for before, word, negated in clauses(re.sub(r"\b(?:mit|with)\b", "samt", text, flags=re.I)):
            if (
                not negated
                and (target := vessel_for(before, word))
                and target in hits
                and target not in (lookup or {}).values()
            ):
                modifiers[target].append([word])
    return hits, negative, modifiers


def prop_targets(guide):
    requested = {}
    for shot in guide.shots.values():
        for anchor in shot.anchors():
            key = anchor.partition(":")[0]
            group, _, idx = key.rpartition("-")
            if key not in guide.props and idx.isdigit():
                key = group
            if key in guide.props:
                if key in guide.exclude:
                    raise ValueError(f"{key}: targeted and excluded")
                requested[key] = "camera"
    return requested


def timed_location(token):
    """Recognize time prefixes only on words already known as locations."""
    for prefix, label in (("nacht", "night"), ("morgen", "dawn"), ("abend", "dusk")):
        if token.startswith(prefix):
            place = token[len(prefix) :].removeprefix("-")
            if any(matches(place, pattern) for pattern in SETTINGS.values()):
                return place, label
    return token, None


# An inventory can describe a street even when no automatic set builder fits.
# Do not advertise this as an executable setting in Guide or design-library.
EXTERIOR = (
    "aussenaufnahme* aussenbereich* aussenszene* strasse strassen fahrbahn* buergersteig* "
    "bordstein* kreuzung* grossstadt* innenstadt* stadtplatz* marktplatz* autobahn* landstrasse* "
    "parkplatz* fussgaengerzone* outdoor outdoors exterior street streets sidewalk* highway* downtown "
    "avenue crosswalk* boulevard* roadside"
)


def location(text, explicit, hits, *, fallback=None, interior_plan=False):
    if explicit:
        return explicit
    scores = {k: 0 for k in SETTINGS}
    exterior = False
    for before, token, minus in clauses(text):
        if not minus:
            place, _ = timed_location(token)
            if matches(place, EXTERIOR) or (place == "freien" and before[-1:] == ["im"]):
                exterior = True
            for k, pattern in SETTINGS.items():
                scores[k] += int(matches(place, pattern))
    # A pump or a desk belongs in many places. A named setting outranks a single prop.
    if hits.keys() & {"lake", "pier"} and not hits.keys() & {"brook", "house", "shrine", "houseglass"}:
        return "shore"
    names = ("glasshouse", "pump-room", "archive", "workshop", "valley", "shore")
    strongest = max(names, key=scores.get)
    if scores[strongest]:
        return strongest
    if hits.keys() & {"gate", "shrine", "brook", "bridge", "forest"} or (
        "house" in hits and seen(text, "japanisch* japanese tatami* schiebetuer* shoji*")
    ):
        return "valley"
    if interior_plan and "houseglass" not in hits:
        return "interior"
    if exterior and not scores["interior"]:
        return "exterior"
    if "pump" in hits:
        return "pump-room"
    if hits.keys() & {"case", "tools", "switchgear", "oil", "tyres"}:
        return "workshop"
    if "houseglass" in hits:
        return "glasshouse"
    if hits.keys() & {"ledger", "dossier"} and "drawers" in hits:
        return "archive"
    if scores["interior"] or hits:
        return "interior"
    if fallback:
        return fallback
    raise ValueError(
        "no supported setting or object found. Choose setting or objects via --guide and design-library"
    )


def condition(text, guide, *, default_light="day"):
    tokens = [k for _, k, negative in clauses(text) if not negative]
    denied = [k for _, k, negative in clauses(text) if negative]

    def has(pattern):
        return any(matches(k, pattern) for k in tokens)

    age = 0.32
    if has("alt alte alten altes alter altem old gebraucht* worn aged verwittert* weathered abgenutzt*"):
        age = 0.59
    if has("verlassen* zerfallen* rostig* abandoned derelict ruined decaying verwahrlost* verfall*"):
        age = 0.81
    if has("makellos* fabrikneu* nagelneu* spotless pristine brand-new unbenutzt*"):
        age = 0.025
    storm = has(
        "gewitter* sommergewitter* sturm* thunderstorm* storm stormy lightning blitz blitze gabelblitz* blitzschlag*"
    )
    rain_terms = "regen regnet regnerisch* regenwetter* rain raining rainfall downpour"
    rain = has(rain_terms)
    dry_storm = not rain and any(matches(t, rain_terms) for t in denied)
    wet = 0.94 if rain or storm else 0.72 if has("nass* feucht* beschlagen* damp wet dripping") else 0.06
    if has("trocken* dry") and not storm and not rain:
        wet = 0
    growth = (
        0.73
        if has("ueberwucher* moos* vermoost* verwilder* overgrown moss* dschungel* jungle*")
        else age * 0.36
    )
    light = "night" if has("nachtdienst* nachtschicht* nightshift") else default_light
    for token in tokens:
        _, time_of_day = timed_location(token)
        if time_of_day:
            light = time_of_day
            break
    if has("tagsueber mittag* tageslicht* daytime daylight"):
        light = "day"
    for name, cue in (
        ("dawn", "morgen* frueh* daemmer* sunrise dawn morning"),
        ("dusk", "abend* sunset dusk"),
        ("night", "nachts nacht nachtwache* midnight night nighttime"),
        ("storm", "gewitter* sommergewitter* sturm* thunderstorm* storm*"),
    ):
        if has(cue):
            light = name

    def choose(key, fallback):
        value = getattr(guide, key)
        return value if value is not None else fallback

    stopped = bool(
        re.search(
            r"\b(?:regen|rain)\b[^.!?\n]{0,55}\b(?:aufgehoert|stopped|ended)\b"
            r"|\b(?:regen (?:ist |war )?(?:gerade |eben |schon )?vorbei|rain (?:is |was )(?:just )?over"
            r"|nach dem regen|after the rain)\b",
            plain(text),
        )
    )
    return dict(
        wear=choose("wear", age),
        wet=choose("wet", wet),
        growth=round(choose("growth", growth), 4),
        light=choose("light", light),
        rain=(rain or storm) and not (stopped or dry_storm) and guide.wet != 0,
        after_rain=stopped and not dry_storm and guide.wet != 0,
        mist=has("nebel* bodennebel* dunst* fog* mist* haze*"),
        storm=storm,
        wind=storm or has("wind* breeze* luftzug* boee* gust*"),
    )


def shore_words(hits, hints):
    """Adapt shared nouns only after the setting is known. Explicit keys are never rewritten."""
    for old, new, terms in (("bridge", "pier", "steg* holzsteg*"), ("forest", "ridge", "*")):
        if old in hits and matches(hits[old], terms):
            hits.setdefault(new, hits.pop(old))
            if old in hints:
                hints.setdefault(new, []).extend(hints.pop(old))


def close_view(text):
    """Match actual detail shots in either language, including explicit negation."""
    for before, word, negated in clauses(text):
        if negated or "not" in before or "nicht" in before:
            continue
        if matches(
            word,
            "nah nahaufnahme* detail detailfahrt* detailaufnahme* macro* makro* close-up* closeup* insert*",
        ):
            return True
        if before[-1:] == ["close"] and word in ("up", "on"):
            return True
    return False


def drink_cue(text):
    """A positive filling phrase must refer directly to the cup in its own clause."""
    terms = words(text)
    cup = STOCK["mug"].words
    result = set()
    stop = {".", ",", ";", ":", "!", "?", "\n", "but", "aber", "and", "und", "sondern"}
    negative = {
        "no",
        "not",
        "without",
        "empty",
        "ohne",
        "nicht",
        "kein",
        "keine",
        "keinen",
        "keinem",
        "keiner",
        "leer",
        "leere",
        "leeren",
        "leerer",
        "leeres",
    }
    start = 0
    for i, word in enumerate(terms):
        if word in stop:
            start = i + 1
            continue
        if word not in ("kaffee", "coffee", "tee", "tea", "schwarztee", "gruentee"):
            continue
        before = terms[max(start, i - 6) : i]
        if negative.intersection(before):
            continue
        after = terms[i + 1 : i + 4]
        # A coffee mug may be empty. A cup on a tray with tea need not hold it.
        if before and matches(
            before[-1], "hot cold black fresh green heissem kaltem schwarzem frischem gruenem"
        ):
            before.pop()
        forward = (
            len(before) >= 2 and before[-1] in {"mit", "voll", "of", "with"} and matches(before[-2], cup)
        )
        backward = False
        if after and after[0] in {"in", "im"}:
            tail = after[1:]
            if tail and matches(tail[0], "der einer dem einem the a this"):
                tail.pop(0)
            backward = bool(tail and matches(tail[0], cup))
        if forward or backward:
            result.add("coffee" if word in ("kaffee", "coffee") else "tea")
    return next(iter(result)) if len(result) == 1 else None


def insert_targets(guide, shot, text, signals, omitted, suppress):
    """Follow an insert to its immediate support. Ignore unrelated props."""
    if not guide.auto_closeups:
        return {}
    if not close_view(text) and not any(
        matches(w, "nahdetail* grossaufnahme*") or w == "an" and context[-1:] == ["nahe"]
        for context, w, neg in clauses(text)
        if not neg
    ):
        return {}
    aim = guide.shots.get(shot)
    candidates = [aim.target.partition(":")[0]] if aim and aim.target else signals
    targets = {}
    for key in candidates:
        if key in suppress or key in guide.props or key in omitted and key not in signals:
            continue
        opt = guide.objects.get(key, Request())
        kind = opt.kind or key
        if opt.asset or kind not in {
            "crock",
            "pot",
            "jar",
            "bottle",
            "tumbler",
            "glassjar",
            "mug",
            "ledger",
            "dossier",
            "pencil",
            "table",
        }:
            continue
        if opt.params.get("close_detail") is False:
            continue
        targets[key] = kind
        if opt.pos is not None or kind == "table":
            continue
        host = opt.on or STOCK[kind].support
        spec = guide.objects.get(host, Request())
        if (
            (spec.kind or host) == "table"
            and not spec.asset
            and host not in guide.props
            and host not in suppress
            and spec.params.get("close_detail") is not False
        ):
            targets[host] = "table"
    return targets


def japanese_room(text):
    """Only positive, room-specific cues should change the timber interior."""
    return any(
        matches(word, "tatami* washitsu* komai igusa") for _, word, negated in clauses(text) if not negated
    )


def mooring(text):
    """Use a local rope cue. Wind speeds, wood knots and negated cues do not request a hitch."""
    rope = "tau seil seile seils hanfseil* handlauf* seilknoten* cord rope ropes handline hemp hawser"
    specific = "mastwurf* webleinstek* webeleinstek* seilknoten* clove-hitch"
    for line in text.splitlines():
        terms = [token for _, token, negative in clauses(line) if not negative]
        for j, t in enumerate(terms):
            if matches(t, specific) or (t == "hitch" and j and terms[j - 1] == "clove"):
                return True
            if not matches(t, "knoten knot knotted geknotet* verknotet*"):
                continue
            if j and (
                terms[j - 1].isnumeric()
                or matches(terms[j - 1], "zwei drei vier fuenf sechs sieben acht neun zehn")
            ):
                continue
            if any(matches(k, rope) for k in terms[max(0, j - 6) : j + 7]):
                return True
    return False


SHELVES = "regalwand* regal regals regale regalen archivregal* buecherregal* buchruecken* shelving shelves bookshelf bookshelves bookcase* spines"
WINDOWS = "fenster fensters fenstern sprossenfenster* window windows sash"
BUILDING = {
    "index": "katalogfach* karteifach* messinggriff* schubfront* index-drawer* drawer-pull* card-catalog*",
    "shelves": SHELVES,
    "entrance": "eingangstuer* fluegeltuer* eingang* ausgang* doppeltuer* entrance doorway doors door",
    "window": WINDOWS,
    "center": "totale* raum saal lesesaal* archiv archive library reading-room wide establishing",
}


def architecture(setting, story, guide):
    options = dict(shelf_fill=guide.shelf_fill, shelf_lights=guide.shelf_lights, courtyard=guide.courtyard)
    selected = [k for k, v in options.items() if v is not None]
    if setting in ("valley", "shore", "glasshouse"):
        if guide.architecture or selected or guide.windows is not None:
            raise ValueError(f"{setting}: hall options require an interior with a generated room")
        return {}
    kind = guide.architecture or ("archive" if setting == "archive" else "works")
    if kind == "works":
        if selected:
            raise ValueError(f"{selected[0]} requires architecture: archive")
        if guide.architecture or guide.windows is not None:
            return dict(asset="room.works@2", windows=guide.windows is not False)
        return {}
    fill = {"bare": 0.0, "sparse": 0.32, "normal": 0.78, "rich": 0.96}[guide.density]
    windows = True
    lamps = True
    for context, word, minus in clauses(story):
        if minus and matches(
            word,
            "regalbeleuchtung regalleuchte* beleuchtung licht lichtquellen leuchten lampe* lamp lamps lights lighting",
        ):
            lamps = False
        if minus and matches(word, WINDOWS) or not minus and matches(word, "fensterlos* windowless"):
            windows = False
        if (
            not minus
            and matches(word, SHELVES)
            and any(matches(prev, "leer leere leeren leerer leeres leerem empty") for prev in context[-2:])
            and not {"nicht", "not"}.intersection(context)
        ):
            fill = 0.0
    if guide.windows is not None:
        windows = guide.windows
    if guide.courtyard and not windows:
        raise ValueError("courtyard needs windows on the archive")
    return dict(
        asset="room.archive@1",
        windows=windows,
        courtyard=windows and (guide.density != "bare" if guide.courtyard is None else guide.courtyard),
        lamps=lamps if guide.shelf_lights is None else guide.shelf_lights,
        fill=fill if guide.shelf_fill is None else guide.shelf_fill,
    )


def building_view(text, hall, shot):
    if hall.get("asset") != "room.archive@1":
        return None
    hits = {}
    for context, word, minus in clauses(text):
        if minus or set(context) & {"nicht", "not"}:
            continue
        for anchor, pattern in BUILDING.items():
            if matches(timed_location(word)[0], pattern):
                hits.setdefault(anchor, context)
    for anchor in BUILDING:
        if anchor not in hits:
            continue
        if anchor == "window":
            if not hall["windows"]:
                raise ValueError(f"{shot}: window view in a windowless archive. Check windows and the text")
            right = any(matches(w, "recht* right") for w in hits[anchor])
            return "right_window" if right else "left_window"
        return anchor
    return None


def compounds(text, lookup):
    """Unambiguous compound names in a direction. Never split a supplied alias."""
    protected = {token for key in lookup for token in key}
    variants = {
        ("book", "shelf"): "bookshelf",
        ("book", "shelves"): "bookshelves",
        ("card", "catalog"): "card-catalog",
        ("card", "catalogue"): "card-catalog",
        ("drawer", "pull"): "drawer-pull",
        ("drawer", "pulls"): "drawer-pulls",
        ("drinking", "glass"): "tumbler",
        ("glass", "jar"): "einmachglas",
        ("glass", "bottle"): "bottle",
    }

    def group(match):
        seq = tuple(words(match[0]))
        if protected.intersection(seq):
            return match[0]
        if seq[0] in ("glas", "glass") and seq[-1] in FILL_TINTS:
            return "tumbler of " + seq[-1]
        return variants.get(seq, match[0])

    return re.sub(
        r"\b(?:book +shel(?:ves|f)|card +catalog(?:ue)?|drawer +pulls?|drinking +glass|glass +(?:jar|bottle)|"
        r"glas +(?:mit +)?(?:wasser|tee|kaffee)|glass +of +(?:water|tea|coffee))\b",
        group,
        text,
        flags=re.I,
    )


def pin_plan(guide, analysis):
    proposed = analysis.get("architecture", {}).get("plan")
    if not proposed or guide.floorplan:
        return guide
    fields = guide.model_dump(exclude_unset=True, exclude={"windows"})
    return Guide.model_validate({**fields, "floorplan": proposed})


def describe(doc, text, guide, *, default_light="day", fallback_setting=None, reading=None):
    # Exclude table header and time column. The parsed, verified beats carry the shot text.
    prose = "\n".join(line for line in story_lines(text) if not line.lstrip().startswith("|"))
    review = []
    lookup = prop_words(guide.props)
    (prose, *directions), marks = read_marks(guide, [prose, *(b.text for b in doc.shots)], lookup, review)
    prose = compounds(prose, lookup)
    directions = [compounds(s, lookup) for s in directions]
    story = "\n".join([prose, *directions])
    found, negative, hints = mentions(story, lookup)
    camera_props = prop_targets(guide)
    subjects = {}
    for obs in guide.observations:
        for subject in obs.targets():
            if subject not in STOCK and subject not in guide.objects and subject not in guide.props:
                raise ValueError(f"{subject}: unknown observed subject. Define it in objects")
            subjects.setdefault(subject, []).append(obs.source)
    cues = {**found, **subjects, **guide.objects, **camera_props}
    default = {"works": "interior", "archive": "archive"}.get(guide.architecture)
    plan = guide.floorplan
    requested = plan is not None or guide.architecture == "plan"
    proposed = False
    if not plan and (
        requested
        or (
            guide.setting in (None, "interior")
            and guide.architecture is None
            and guide.windows is None
            and all(v is None for v in (guide.courtyard, guide.shelf_fill, guide.shelf_lights))
        )
    ):
        from .scene_reading import suggests_plan, understand

        if reading is None:
            # The director also accepts in-memory shots without Markdown lines.
            rows = [(0, None, prose)]
            rows.extend(
                (getattr(shot, "line", i), f"shot-{i:03}", line)
                for i, (shot, line) in enumerate(zip(doc.shots, directions, strict=True), 1)
            )
            reading = understand(rows, dict(guide.props), guide)
        proposed = requested or suggests_plan(reading)
    setting = location(
        story,
        guide.setting or ("interior" if requested else None),
        cues,
        fallback=default or fallback_setting,
        interior_plan=proposed,
    )
    if setting == "exterior":
        if default or guide.room or guide.windows is not None:
            setting = default or "interior"
        elif fallback_setting is None:
            raise ValueError("unresolved exterior: use a custom set or choose a supported setting in guide")
        else:
            review.append(dict(issue="unresolved_exterior"))
            # The stock house is a complete rural building, not a generic city facade or door.
            found.pop("house", None)
            hints.pop("house", None)
    if setting == "interior" and ("house" in found or "house" in negative):
        found, negative, hints = mentions(story, lookup, interior=True)
    conditions = condition(story, guide, default_light=default_light)
    if proposed and (setting == "interior" or requested):
        from .scene_reading import draft

        plan = draft(guide, reading, conditions, review, story)
    if plan and re.search(
        r"\b(?:stromausfall|stromversorgung ist abgeschaltet|strom (?:ist )?abgestellt|power (?:is )?(?:off|cut off)|blackout)\b",
        plain(story),
    ):
        conditions["power_off"] = True
    building = plan.report() if plan else architecture(setting, story, guide)
    if setting == "shore":
        shore_words(found, hints)
        shore_words(negative, {})
    if guide.room and setting in ("valley", "shore"):
        raise ValueError("room dimensions apply to interiors")
    names = {f"shot-{i:03}" for i in range(1, len(doc.shots) + 1)}
    if extra := guide.shots.keys() - names:
        raise ValueError(f"unknown shots in guide {sorted(extra)}")
    for obs in guide.observations:
        for mark in obs.screens:
            if mark.shot not in names:
                raise ValueError(f"{obs.source}: unknown composition shot {mark.shot}")
    suppress = set(guide.exclude) | (
        negative.keys() - found.keys() - guide.objects.keys() - camera_props.keys()
    )
    for obs in guide.observations:
        for key in obs.measured_objects():
            if key in suppress:
                raise ValueError(f"{key}: measured but suppressed by the storyboard")
    rows = []
    yarn = []
    interior = []
    inserts = {}
    drinks = {}
    room = setting == "valley" and "house" in cues and "house" not in suppress
    for i, b in enumerate(doc.shots, 1):
        shot_text = directions[i - 1]
        key = f"shot-{i:03}"
        signals, omitted, _ = mentions(shot_text, lookup, interior=setting == "interior")
        if setting == "exterior":
            signals.pop("house", None)
        for label, kind in insert_targets(guide, key, shot_text, signals, omitted, suppress).items():
            inserts.setdefault(label, []).append(key)
            if kind == "mug" and (drink := drink_cue(shot_text)):
                drinks.setdefault(label, {})[key] = drink
        if room and japanese_room(shot_text):
            interior.append(key)
        if setting == "shore":
            shore_words(signals, {})
            shore_words(omitted, {})
            if "pier" in found and "pier" not in suppress and mooring(shot_text):
                aim = guide.shots.get(key)
                if close_view(shot_text) and (
                    not aim or not aim.target or aim.target in ("pier", "pier:tie")
                ):
                    yarn.append(key)
                if not signals:
                    signals["pier"] = "hitch"
        target = view_side = None
        aim = guide.shots.get(key)
        if plan and guide.auto_composition and not (aim and (aim.screen or aim.target)):
            from .scene_reading import doorway_view

            target, view_side = doorway_view(shot_text, plan, building["connections"])
        if not target and not signals and not (aim and aim.target):
            if plan:
                from .scene_reading import architectural_target

                target = architectural_target(shot_text, plan)
            else:
                target = building_view(shot_text, building, key)
        if not signals and not target and key not in guide.shots:
            review.append(dict(shot=key, issue="no_subject_word", text=b.text))
        if seen(shot_text, "figur* mensch* person* woman man frau mann kind character*"):
            if any(
                not n and matches(t, "figur* mensch* person* woman man frau mann kind character*")
                for _, t, n in clauses(shot_text)
            ):
                review.append(dict(shot=key, issue="performance_requires_asset", text=b.text))
        if seen(shot_text, "tropfen* droplet* trifft* loest bewegt* zerbricht* faehrt* opens* oeffnet*"):
            review.append(dict(shot=key, issue="confirm_action", text=b.text))
        row = dict(shot=key, words=signals, absent=list(omitted))
        if view_side:
            row["opening_view"] = view_side
        elif guide.auto_composition and not (aim and (aim.screen or aim.target)):
            from .composition import subject

            if named := subject(shot_text, lookup, signals):
                row["composition_target"] = named
            elif re.match(r"^(?:naeher (?:am|an der)|closer (?:at|to))\b", plain(shot_text)):
                # "Closer at the curb. A cyclist passes." Keep the curb in the
                # inventory, but focus the lens on the action after the cue.
                action = shot_text.partition(".")[2]
                subjects_in_action, _, _ = mentions(action, lookup)
                if focus := next((k for k in subjects_in_action if k in signals), None):
                    row["composition_target"] = focus
        if target:
            row["architecture"] = target
        rows.append(row)
    from .prop_cues import collect

    cues = collect(guide, doc, prose, lookup, review)
    beverages = {}
    for label, choices in drinks.items():
        if len(set(choices.values())) == 1:
            beverages[label] = next(iter(choices.values()))
        else:
            review.append(
                dict(shot=next(iter(choices)), issue="conflicting_drinks", object=label, choices=choices)
            )
    decor = resolve_dressing(guide, setting, plan, getattr(doc, "title", ""), story)
    return dict(
        setting=setting,
        **({"dressing": decor.model_dump()} if decor else {}),
        **({"architecture": building} if building else {}),
        **({"close_detail_shots": inserts} if inserts else {}),
        **({"drinks": beverages} if beverages else {}),
        **({"inscriptions": marks} if marks else {}),
        **({"placement_cues": cues} if cues else {}),
        **({"pier_hitch": True} if setting == "shore" and "pier" in found and mooring(story) else {}),
        **({"fibre_detail_shots": yarn} if yarn else {}),
        **(
            {"washitsu": dict(shots=interior, brief=japanese_room(prose))}
            if room and (interior or japanese_room(prose))
            else {}
        ),
        condition=conditions,
        words=found,
        negatives=negative,
        excluded=sorted(suppress),
        modifiers=hints,
        observations=subjects,
        beats=rows,
        review=review,
    )
