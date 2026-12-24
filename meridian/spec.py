"""Wire format. All authoring is declarative. No project-time Python, URLs or templates run."""

import re
from math import pi
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .io import safe_name

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,47}$")]
RefId = Annotated[str, Field(pattern=r"^r[0-9a-f]{6,32}$")]
Anchor = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,47}(:[a-z][a-z0-9_-]{0,47})?$")]
Point = tuple[float, float, float]
Frame = Annotated[int, Field(ge=0, le=5000000, strict=True)]
GlassCount = Annotated[int, Field(ge=1, le=256, strict=True)]
PaneCoordinate = Annotated[float, Field(ge=0, le=1)]
Color = Annotated[str, Field(pattern=r"^[0-9a-fA-F]{6}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_default=True)


RENDER_ROLES = ("texture", "mesh", "plate", "font", "print")


Axis = Literal["+x", "-x", "+y", "-y", "+z", "-z"]


class ModelAxes(Record):
    up: Axis = Field("+y", exclude_if=lambda v: v == "+y")
    front: Axis = Field("+z", exclude_if=lambda v: v == "+z")

    @model_validator(mode="after")
    def perpendicular(self):
        if self.up[1] == self.front[1]:
            raise ValueError("model up and front axes must be perpendicular")
        return self


class Provenance(Record):
    """Data supplied by a model provider. A source is descriptive, never executed or fetched."""

    candidate: Name
    source: str = Field(min_length=1, max_length=1200)
    terms: str = Field(min_length=1, max_length=1000)
    detail: Literal["background", "main", "hero"]
    project: Name | None = None

    @model_validator(mode="after")
    def documented(self):
        for label in ("source", "terms"):
            if getattr(self, label).strip().casefold() in (
                "",
                "?",
                "-",
                "unknown",
                "none",
                "pending",
                "tbd",
                "unbekannt",
                "offen",
            ):
                raise ValueError(f"unresolved model {label}")
        return self


class Reference(Record):
    """What to take from each corresponding references.yaml entry."""

    role: Literal[
        "geometry",
        "material",
        "motion",
        "camera",
        "lighting",
        "scale",
        "mood",
        "texture",
        "print",
        "continuity",
        "mesh",
        "plate",
        "font",
    ]
    origin: Literal["real", "local-model", "cloud-model", "authored", "supplied"]
    use: str = Field(min_length=8, max_length=1500)
    credit: str = Field(min_length=1, max_length=1200)
    rights: Literal["study", "licensed", "own", "project"] = "study"
    provenance: Provenance | None = Field(None, exclude_if=lambda v: v is None)
    window: tuple[float, float] | None = None
    model: str | None = None
    prompt: str | None = None
    seed: int | None = None
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None = None

    @model_validator(mode="after")
    def requirements(self):
        if self.role in RENDER_ROLES and (self.rights == "study" or self.sha256 is None):
            raise ValueError(f"{self.role} needs cleared rights and a pinned sha256")
        if self.rights == "project" and self.origin != "supplied":
            raise ValueError("project-specific permission is for supplied material only")
        if self.origin in ("local-model", "cloud-model") and (not self.model or not self.prompt):
            raise ValueError("generated studies require model and prompt")
        if self.window and not (0 <= self.window[0] < self.window[1]):
            raise ValueError("window must increase, in seconds")
        return self


class Planet(Record):
    ground: RefId
    clouds: RefId
    direction: Point
    radius_km: float = Field(6371, ge=100, le=150000)
    altitude_km: float = Field(1800, ge=120, le=1000000)
    longitude: float = 0
    axial_tilt: float = 0
    drift_deg_sec: float = Field(0.04, ge=-1, le=1)
    cloud_bias: float = 0


Gain = Annotated[float, Field(ge=0, le=8)]


class Switch(Record):
    """Frame in the local set. A step takes effect at this frame, including at a cut."""

    frame: Frame
    level: Gain
    curve: Literal["step", "linear"] = "step"


class Circuit(Record):
    """One independently timed group of luminous meshes and rectangular lights."""

    id: Name
    objects: list[Name] = Field(default_factory=list, max_length=512)
    initial: Gain = 1.0
    keys: list[Switch] = Field(default_factory=list, max_length=8192)

    @model_validator(mode="after")
    def ordered(self):
        if len(set(self.objects)) != len(self.objects):
            raise ValueError(f"{self.id}: duplicate light source")
        if any(b.frame <= a.frame for a, b in zip(self.keys, self.keys[1:])):
            raise ValueError(f"{self.id}: circuit keys must be strictly increasing")
        return self

    def level(self, frame, *, exposure=None):
        from bisect import bisect_right

        i = bisect_right(self.keys, frame, key=lambda x: x.frame)
        if exposure is not None and i < len(self.keys):
            # A relay event belongs to the entire numbered exposure. Shutter
            # samples before the centre must not mix in light from the previous frame.
            k = self.keys[i]
            if k.frame == exposure and k.curve == "step":
                return k.level
        value = self.keys[i - 1].level if i else self.initial
        if i < len(self.keys) and self.keys[i].curve == "linear":
            k = self.keys[i]
            start = self.keys[i - 1].frame if i else 0
            if start < frame:
                value += (k.level - value) * ((frame - start) / (k.frame - start))
        return value


class Panel(Record):
    """Rectangular emitter, in metres relative to the optional mount. Radiance is linear."""

    attach: Anchor | None = Field(None, exclude_if=lambda x: x is None)
    circuit: Name | None = Field(None, exclude_if=lambda x: x is None)

    pos: Point
    aim: Point
    size: tuple[float, float]
    radiance: Point
    specular: float = Field(
        1,
        ge=0,
        le=1,
        exclude_if=lambda x: x == 1,
        description="Reflection strength. Reduce on cards representing already modelled luminous geometry.",
    )
    cone_deg: tuple[float, float] | None = Field(
        None,
        exclude_if=lambda x: x is None,
        description="Full horizontal and vertical angles of the beam in the panel frame.",
    )
    roll: float = 0.0

    @model_validator(mode="after")
    def usable(self):
        if not 0.001 <= min(self.size) <= max(self.size) <= 500:
            raise ValueError("panel sides must be .001–500 m")
        if self.cone_deg is not None and not 2 <= min(self.cone_deg) <= max(self.cone_deg) <= 175:
            raise ValueError("use full cone angles of 2–175 degrees")
        if min(self.radiance) < 0 or not 0 < max(self.radiance) <= 50000:
            raise ValueError("expected positive panel radiance")
        if sum((a - b) ** 2 for a, b in zip(self.pos, self.aim)) < 1e-8:
            raise ValueError("a panel must face a target")
        return self


class Pose(Record):
    pos: Point = (0, 0, 0)
    rot: Point = (0, 0, 0)


class Pane(Pose):
    """Glass in camera paths. The local XY plane faces +Z. Positive thickness enables a slab."""

    attach: Anchor | None = None
    size: tuple[float, float]
    corner: float = Field(0.0, ge=0.0)
    reflectance: float = Field(0.038, ge=0.0, le=1.0)
    thickness_mm: float = Field(
        0,
        ge=0,
        le=500,
        exclude_if=lambda x: x == 0,
        description="Distance between parallel glass faces, measured along the normal. Zero keeps the thin approximation.",
    )
    absorption_m: Point = Field(
        (0, 0, 0),
        exclude_if=lambda x: not any(x),
        description="Linear RGB Beer absorption coefficients per metre inside the glass.",
    )
    beads: float = Field(0, ge=0, le=1, exclude_if=lambda x: not x)
    roughness: float = Field(0.025, ge=0.0, le=0.5)
    residue: float = Field(0.0, ge=0.0, le=1.0)
    frost: float = Field(0.0, ge=0.0, le=1.0, exclude_if=lambda v: not v)
    fracture: Literal["cracked", "shattered"] | None = Field(None, exclude_if=lambda v: v is None)
    impact: tuple[PaneCoordinate, PaneCoordinate] | None = Field(
        None,
        exclude_if=lambda v: v is None,
        description="Normalized impact point on the pane, measured from the lower left.",
    )
    wired: tuple[GlassCount, GlassCount] | None = Field(
        None, description="Columns and rows of wired factory glass between modelled glazing bars."
    )

    @model_validator(mode="after")
    def dimensions(self):
        if self.impact is not None and not self.fracture:
            raise ValueError("impact requires a cracked or shattered pane")
        if self.frost and not self.thickness_mm:
            self.thickness_mm = 4.0
        if not 0.001 <= min(self.size) <= max(self.size) <= 500 or self.corner * 2 > min(self.size):
            raise ValueError("use a pane of .001–500 m with corner radius up to half its short side")
        if min(self.absorption_m) < 0 or (any(self.absorption_m) and not self.thickness_mm):
            raise ValueError("absorption_m needs nonnegative coefficients and positive thickness_mm")
        return self


class Runoff(Record):
    """A fixed vertical leak above a gently graded floor. Distances are in metres."""

    source: Anchor
    drain: Point
    drain_normal: tuple[float, float] | None = None
    fall_m: float = Field(0, ge=0, le=0.25)
    width: float = Field(1.6, ge=0.45, le=4.0)
    slope: float = Field(0.008, ge=0, le=0.04)
    flow_l_s: float = Field(0.13, gt=0, le=0.6)
    bore_mm: float = Field(14, ge=4, le=40)
    start_s: float = Field(-5, ge=-60, le=1000000)
    duration_s: float = Field(15, ge=0.05, le=120)

    @model_validator(mode="after")
    def exit_velocity(self):
        if self.drain_normal is not None and not 1e-8 <= sum(c * c for c in self.drain_normal) <= 1.0e8:
            raise ValueError("use a non-zero horizontal drain normal")
        area = pi * (self.bore_mm * 0.0005) ** 2
        if self.flow_l_s * 0.001 > 4 * area:
            raise ValueError("use a larger bore or a smaller flow for a downward leak (up to 4 m/s)")
        return self


Weight = Annotated[float, Field(ge=0, le=1, strict=True)]


class Pin(Record):
    """The side facing the picking camera defines positive height."""

    object: Name
    triangle: int = Field(ge=0, strict=True)
    weights: tuple[Weight, Weight, Weight]
    side: Literal[-1, 1]
    mesh_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("weights", mode="before")
    @classmethod
    def json_numbers(cls, value):
        # The YAML reader retains 1e-06 as text. Accept JSON's exponent form
        # when the exact inspection result is sent back as a rule.
        if isinstance(value, (list, tuple)):
            return tuple(
                float(x) if isinstance(x, str) and re.fullmatch(r"[0-9]+[eE][+-]?[0-9]+", x) else x
                for x in value
            )
        return value

    @field_validator("side", mode="before")
    @classmethod
    def integer_side(cls, value):
        if type(value) is not int:
            raise ValueError("use +1 or -1 to choose the support side")
        return value

    @model_validator(mode="after")
    def barycentric(self):
        if abs(sum(self.weights) - 1) > 1e-6:
            raise ValueError("use barycentric weights summing to one")
        return self


class Impression(Record):
    """Transfer a real contact pattern to a planar region of a rigid receiving mesh."""

    id: Name
    source: Name
    support: Pin
    start: Frame
    stop: Frame
    substeps: int = Field(1, ge=1, le=8, strict=True)
    size_m: float = Field(0.55, ge=0.01, le=8)
    resolution: Literal[128, 256, 512] = 256
    reach_mm: float = Field(0.7, gt=0, le=10)
    strength: float = Field(0.92, gt=0, le=1)
    half_life_s: float = Field(32.0, ge=0.05, le=3600)

    @model_validator(mode="after")
    def limits(self):
        if self.source == self.support.object:
            raise ValueError(f"{self.id}: choose a different surface for the impression")
        if not 1 <= (self.stop - self.start) * self.substeps <= 128:
            raise ValueError(f"{self.id}: use 1 to 128 contact samples in [start, stop)")
        return self


class BootTrail(Record):
    """Broken wet tread marks on horizontal screed."""

    start: tuple[float, float]
    end: tuple[float, float]
    level: float = 0
    step_m: float = Field(0.612, ge=0.38, le=0.92)
    strength: float = Field(0.8, ge=0, le=1)

    @model_validator(mode="after")
    def length(self):
        x, z = (b - a for a, b in zip(self.start, self.end))
        if not 0.25 <= x * x + z * z <= 2500:
            raise ValueError("use a boot trail 0.5–50 m long")
        return self


class Haze(Record):
    """Homogeneous, single-scattering air inside a world-space box."""

    center: Point
    size: Point
    extinction: float = Field(0.007, ge=0.00001, le=0.5)
    anisotropy: float = Field(0.26, ge=-0.8, le=0.85)
    albedo: Color = "f1ebe2"
    local_lights: bool = Field(False, exclude_if=lambda x: not x)
    reflections: bool = Field(False, exclude_if=lambda x: not x)

    @model_validator(mode="after")
    def positive_size(self):
        if min(self.size) <= 0.0 or max(self.size) > 2000.0:
            raise ValueError("use a positive haze volume up to 2000 m per side")
        return self


class WheelWake(Record):
    """Hub in metres in an unspun axle frame. Radius reaches a wet level road."""

    attach: Anchor
    pos: Point = (0, 0, 0)
    radius: float = Field(ge=0.03, le=3.0)
    width: float = Field(0.20, ge=0.01, le=2.0)
    gain: float = Field(1.0, ge=0.0, le=8.0)


WeatherSeconds = Annotated[float, Field(strict=True, ge=0, le=5000000, allow_inf_nan=False)]


class RainEnd(Record):
    """Absolute second of the last drops on the weather clock."""

    at_s: WeatherSeconds
    fade_s: float = Field(1, ge=0, le=3600, allow_inf_nan=False)
    dry_half_life_s: float = Field(300, ge=0.05, le=86400, allow_inf_nan=False)


class Rain(Record):
    """Finite world-space rain volume. Wind in X/Z, downward speed in metres per second."""

    center: Point
    size: Point
    offset_s: WeatherSeconds = Field(
        0, exclude_if=lambda s: not s, description="Weather clock at the start of this set, in seconds."
    )
    wind: tuple[float, float] = (0.72, -0.19)
    speed: float = Field(7.7, ge=2, le=14)
    mm_per_hour: float = Field(24, gt=0, le=150)
    end: RainEnd | None = Field(None, exclude_if=lambda x: x is None)
    scattering: float = Field(1.0, ge=0, le=10)
    wetness: float = Field(1.0, ge=0, le=1)
    resolution: Literal[512, 1024, 2048, 4096] = 2048
    wakes: list[WheelWake] = Field(default_factory=list, max_length=32, exclude_if=lambda x: not x)

    def state(self, seconds):
        """Fraction of visible drops and remaining film. Evaluate without history."""
        if self.end is None:
            return 1.0, self.wetness
        left = self.end.at_s - (self.offset_s + seconds)
        if left <= 0.0:
            return 0.0, self.wetness * 2.0 ** (left / self.end.dry_half_life_s)
        if self.end.fade_s == 0 or left >= self.end.fade_s:
            return 1.0, self.wetness
        t = left / self.end.fade_s
        return t * t * (3.0 - 2.0 * t), self.wetness

    @model_validator(mode="after")
    def valid(self):
        if not 1 <= min(self.size) <= max(self.size) <= 200 or max(map(abs, self.center)) > 1e4:
            raise ValueError("use a 1–200 m rain volume inside the scene")
        if sum(x * x for x in self.wind) > (self.speed * 1.5) ** 2:
            raise ValueError("rain angle too shallow")
        return self


class Bolt(Record):
    """Distant channel in set metres. Its shape stays fixed through the secondary pulse."""

    cloud_m: Point
    ground_m: Point
    seed: int = Field(0, ge=0, le=2**32 - 1, strict=True)
    branches: int = Field(11, ge=0, le=24, strict=True)
    radius_m: float = Field(0.52, ge=0.01, le=8.0)
    radiance: float = Field(82.0, gt=0.0, le=800.0)
    wander: float = Field(0.115, ge=0.0, le=0.38)

    @model_validator(mode="after")
    def span(self):
        if self.cloud_m[1] - self.ground_m[1] < 5.0:
            raise ValueError("use a lightning cloud at least 5 m above the lower end")
        if any(abs(x) > 100000 for x in (*self.cloud_m, *self.ground_m)):
            raise ValueError("use a distant bolt within 100 km of the set origin per axis")
        return self


class Flash(Record):
    """Time of the main return stroke on the local weather clock."""

    at_s: WeatherSeconds
    strength: float = Field(1, gt=0, le=8)
    decay_s: float = Field(0.074, ge=0.018, le=0.42)
    echo_s: float = Field(0.128, ge=0.05, le=0.52)
    bolt: Bolt | None = Field(None, exclude_if=lambda x: x is None)


class Weather(Record):
    """World-space horizontal wind in m/s, low fog modulation and lightning."""

    wind: tuple[float, float] = (1.3, -0.31)
    gust: float = Field(0.56, ge=0, le=1)
    mist: float = Field(0, ge=0, le=1)
    base_m: float = Field(0.0, ge=-200, le=500)
    falloff_m: float = Field(2.4, ge=0.21, le=60)
    clouds: float = Field(0, ge=0, le=1)
    flashes: list[Flash] = Field(default_factory=list, max_length=128)

    @model_validator(mode="after")
    def plausible(self):
        if sum(v * v for v in self.wind) > 24**2:
            raise ValueError("use a wind speed at or below 24 m/s")
        if any(a.at_s >= b.at_s for a, b in zip(self.flashes, self.flashes[1:])):
            raise ValueError("lightning strikes must be in strictly increasing order")
        return self


class Environment(Record):
    sun: Point
    sun_rgb: Point = (2.12, 2.025, 1.91)
    ambient: Point = (0.004, 0.005, 0.008)
    fill: Point = (0.126, 0.176, 0.24)
    sky: Color = "000000"
    exposure: float = Field(0, ge=-8, le=8)
    bloom: float = Field(0.07, ge=0, le=1)
    grain: float = Field(0.003, ge=0, le=0.06)
    denoise: float = Field(
        0,
        ge=0,
        le=1,
        exclude_if=lambda x: x == 0,
        description="Variance-guided reconstruction before SDR and PQ display transforms.",
    )
    planet: Planet | None = None
    panels: list[Panel] = Field(default_factory=list, max_length=16)
    circuits: list[Circuit] = Field(default_factory=list, max_length=4, exclude_if=lambda x: not x)
    panes: list[Pane] = Field(default_factory=list, max_length=16)
    runoff: Runoff | None = Field(None, exclude_if=lambda x: x is None)
    haze: Haze | None = Field(None, exclude_if=lambda x: x is None)
    rain: Rain | None = Field(None, exclude_if=lambda x: x is None)
    weather: Weather | None = Field(None, exclude_if=lambda x: x is None)
    reflected_lights: bool = Field(
        False,
        exclude_if=lambda x: not x,
        description="Shadowed local illumination on the reflected hit, including moving panels.",
    )
    sample_emitters: bool = Field(
        False,
        strict=True,
        exclude_if=lambda x: not x,
        description="Sample visible emissive mesh triangles alongside each diffuse ray during the bake.",
    )
    medium_shadows: bool = Field(False, exclude_if=lambda x: not x)
    boot_trails: list[BootTrail] = Field(default_factory=list, max_length=4, exclude_if=lambda x: not x)
    impressions: list[Impression] = Field(default_factory=list, max_length=8, exclude_if=lambda x: not x)

    @model_validator(mode="after")
    def meaningful(self):
        if sum(n * n for n in self.sun) < 1.0e-6 or (
            self.planet and sum(n * n for n in self.planet.direction) < 1.0e-6
        ):
            raise ValueError("light and planet directions require a nonzero vector")
        if min(*self.sun_rgb, *self.fill, *self.ambient) < 0:
            raise ValueError("light cannot be negative")
        if self.weather and self.weather.mist and not self.haze:
            raise ValueError("moving mist needs a bounded haze volume")
        names = {c.id for c in self.circuits}
        if len(names) != len(self.circuits):
            raise ValueError("use distinct light circuit IDs")
        if len(self.light_slots) != sum(len(c.objects) for c in self.circuits):
            raise ValueError("an emissive object can only use one circuit")
        controls = {p.circuit for p in self.panels if p.circuit}
        if controls - names:
            raise ValueError(f"unknown panel circuit {sorted(controls - names)}")
        for c in self.circuits:
            if not c.objects and c.id not in controls:
                raise ValueError(f"empty circuit {c.id}")
        return self

    @property
    def light_slots(self):
        return {name: i for i, c in enumerate(self.circuits, 1) for name in c.objects}

    def levels(self, frame, *, exposure=None):
        return {c.id: c.level(frame, exposure=exposure) for c in self.circuits}


PathCurve = Literal["pchip", "ease", "linear", "brake", "launch"]


class Key(Pose):
    frame: Frame
    arc: Point | None = Field(
        None, exclude_if=lambda x: x is None, description="Local displacement at half spatial progress."
    )
    curve: PathCurve = Field(
        "pchip", exclude_if=lambda x: x == "pchip", description="Interpolation into this key."
    )


class PathMotion(Record):
    type: Literal["path"]
    keys: list[Key] = Field(min_length=2, max_length=256)

    @model_validator(mode="after")
    def ordered(self):
        if any(a.frame >= b.frame for a, b in zip(self.keys, self.keys[1:])):
            raise ValueError("keyframes must increase strictly")
        if self.keys[0].curve != "pchip":
            raise ValueError("the first key has no incoming segment")
        if any(k.arc is not None and k.curve == "pchip" for k in self.keys):
            raise ValueError("arc needs an incoming linear, brake, launch or ease segment")
        return self


class Axle(Record):
    """Local X rotation from displacement along a moving parent's local +Z."""

    type: Literal["axle"]
    radius: float = Field(ge=0.005, le=10)


class Spin(Record):
    type: Literal["spin"]
    axis: Literal["x", "y", "z"]
    degrees_sec: float = Field(ge=-720, le=720)


class Oscillate(Record):
    type: Literal["oscillate"]
    axis: Literal["x", "y", "z"]
    amplitude: float = Field(gt=0, le=180)
    hz: float = Field(gt=0.001, le=60)
    phase: float = 0
    harmonic: float = Field(0, ge=0, le=1)


class Roll(Record):
    type: Literal["roll"]
    speed_m_s: float = Field(ge=-1, le=1)


class Dock(Record):
    type: Literal["dock"]
    start: Frame
    align: Frame
    final: Frame
    contact: Frame
    locked: Frame
    from_m: float = Field(ge=2, le=5000)
    align_m: float = Field(ge=1, le=500)
    final_m: float = Field(ge=0.05, le=15)
    lateral: tuple[float, float] = (0, 0)
    attitude: Point = (0, 0, 0)

    @model_validator(mode="after")
    def progression(self):
        if not self.start < self.align < self.final < self.contact < self.locked:
            raise ValueError("expected start < align < final < contact < locked")
        if not self.from_m > self.align_m > self.final_m:
            raise ValueError("range to port must decrease")
        if max(map(abs, self.attitude[:2])) > 26:
            raise ValueError("approach angle exceeds corridor")
        return self


DryFinish = Literal[
    "cast",
    "enamel",
    "steelwork",
    "brass",
    "copper",
    "phenolic",
    "concrete",
    "masonry",
    "ceramic",
    "fascia",
    "gum",
    "zinc",
    "plinth",
    "textile",
    "paver",
    "quay",
    "leather",
    "livery",
    "asphalt",
    "carpaint",
    "lacquer",
    "porcelain",
    "brightwork",
    "vulcanized",
    "cardstock",
    "tinplate",
    "hardwood",
    "pressed",
    "cedar",
    "slate",
    "loam",
    "moss",
    "reed",
    "washi",
    "roof_tile",
    "stoneware",
    "lime",
]
Industrial = DryFinish | Literal["puddle"]
# Only opaque, non-emitting materials are interchangeable. A paint swap must
# leave masks, cut-outs, glass, light emitters and the water pass intact.
SourceFinish = (
    DryFinish
    | Literal["paint", "steel", "alloy", "chrome", "brush", "walnut", "felt", "coat", "fibre", "oxide"]
)
EdgeRadius = Annotated[float, Field(ge=0, le=50, strict=True)]
FinishMap = Annotated[dict[SourceFinish, DryFinish], Field(max_length=32)]


class Object(Pose):
    id: Name
    soil: float | None = Field(None, ge=0, le=1, strict=True, exclude_if=lambda value: value is None)
    asset: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*@[1-9][0-9]*$")]
    params: dict = Field(default_factory=dict)
    finish_map: FinishMap = Field(default_factory=dict, exclude_if=lambda m: not m)
    edge_mm: EdgeRadius = Field(0.0, exclude_if=lambda x: x == 0)
    attach: Anchor | None = None
    seed: Annotated[int, Field(ge=0, le=4294967295)] | None = None
    motion: (
        Annotated[Dock | PathMotion | Spin | Oscillate | Roll | Axle, Field(discriminator="type")] | None
    ) = None
    refs: list[RefId] = Field(default_factory=list)


ImageAxis = Annotated[float, Field(ge=0, le=1, strict=True)]
ImagePoint = tuple[ImageAxis, ImageAxis]


class ScreenPath(Record):
    """Where to place the look-at point in the full frame. Origin is upper left."""

    at: ImagePoint
    basis: Literal["aim", "anchor"] = Field("aim", exclude_if=lambda x: x == "aim")
    to: ImagePoint | None = Field(None, exclude_if=lambda x: x is None)

    def position(self, blend):
        if self.to is None or blend <= 0:
            return self.at
        if blend >= 1:
            return self.to
        return tuple(start + blend * (end - start) for start, end in zip(self.at, self.to, strict=True))


class ScreenSpan(Record):
    """Distance between two visible sockets, as a fraction of image width."""

    anchors: tuple[Anchor, Anchor]
    width: float = Field(ge=0.005, le=2.04, strict=True)
    adapt_lens: bool = Field(False, strict=True, exclude_if=lambda enabled: not enabled)
    frame: Annotated[int, Field(ge=0, le=999999, strict=True)] | Literal["start", "middle", "end"] = (
        "middle"
    )

    @model_validator(mode="after")
    def distinct(self):
        if self.anchors[0] == self.anchors[1]:
            raise ValueError("use two distinct span anchors")
        return self

    def index(self, frames):
        if isinstance(self.frame, int):
            if self.frame >= frames:
                raise ValueError(f"span frame {self.frame} outside shot of {frames} frames")
            return self.frame
        return {"start": 0, "middle": (frames - 1) // 2, "end": frames - 1}[self.frame]


class Portrait(Record):
    """Optional narrow-format framing. The subject, action and cue clock stay shared."""

    screen: ScreenPath | None = Field(None, exclude_if=lambda x: x is None)
    span: ScreenSpan | None = Field(None, exclude_if=lambda x: x is None)
    radius: float | None = Field(None, gt=0.001, le=280)
    bias: Point | None = None
    fill: float | None = Field(None, ge=0.1, le=0.98)
    fov: float | None = Field(None, ge=8, le=91)
    yaw: float | None = None
    pitch: float | None = Field(None, ge=-86, le=86)
    iris_mm: float | None = Field(None, ge=0, le=170)
    must_see: list[Anchor] = Field(default_factory=list, max_length=16)
    safe_margin: float | None = Field(None, ge=0, lt=0.5)


class CameraKey(Record):
    t: float = Field(ge=0, le=1)
    eye: Point
    aim: Point
    fov: float = Field(ge=4, le=113)
    roll: float = Field(0, ge=-720, le=720)
    ev: float = Field(0, ge=-6, le=6)
    focus_m: float | None = Field(None, gt=0.01, le=10000)


class Travel(Record):
    """Fraction of the shot occupied by a smooth camera movement."""

    start: float = Field(ge=0, lt=1)
    end: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def increasing(self):
        if self.end <= self.start:
            raise ValueError("camera travel must have a positive duration")
        return self


class Focus(Record):
    """Follow a focus target or pull from one subject to another, in dioptres."""

    target: Anchor
    source: Anchor | None = Field(None, exclude_if=lambda x: x is None)
    window: Travel | None = Field(None, exclude_if=lambda x: x is None)


MountRow = tuple[float, float, float, float]


class RigidMount(Record):
    """The original rigid local-to-world frame. Keep the unrounded basis and translation."""

    rows: tuple[MountRow, MountRow, MountRow]
    focus_points: dict[Anchor, Point] = Field(
        default_factory=dict, max_length=2, exclude_if=lambda x: not x
    )

    @model_validator(mode="after")
    def proper(self):
        def dot(u, v):
            return sum(u[i] * v[i] for i in range(3))

        for i, u in enumerate(self.rows):
            if any(abs(x) > 1.0e8 for x in u):
                raise ValueError("camera mount outside the supported range")
            for j, v in enumerate(self.rows):
                if abs(dot(u, v) - float(i == j)) > 1.0e-9:
                    raise ValueError("camera mount must be orthonormal")
        (a, b, c, _), (d, e, f, _), z = self.rows
        if dot((b * f - c * e, c * d - a * f, a * e - b * d), z) < 0:
            raise ValueError("camera mount must preserve handedness")
        if any(abs(x) > 1.0e8 for point in self.focus_points.values() for x in point):
            raise ValueError("focus point outside the supported range")
        return self

    def check(self, focus, lock_eye_at):
        if lock_eye_at is not None:
            raise ValueError("use either fixed_mount or lock_eye_at")
        allowed = {focus.target, focus.source} if focus else set()
        if self.focus_points.keys() - allowed:
            raise ValueError("fixed focus point without matching focus anchor")


class Camera(Record):
    screen: ScreenPath | None = Field(None, exclude_if=lambda x: x is None)
    fixed_mount: RigidMount | None = Field(None, exclude_if=lambda x: x is None)
    focus: Focus | None = Field(None, exclude_if=lambda x: x is None)
    eye_on: Anchor | None = None
    lock_eye_at: float | None = Field(None, ge=0, le=1, exclude_if=lambda x: x is None)
    aim_on: Anchor | None = None
    keys: list[CameraKey] = Field(min_length=2, max_length=64)
    iris_mm: float = Field(0, ge=0, le=240)
    window: Travel | None = Field(None, exclude_if=lambda x: x is None)

    @model_validator(mode="after")
    def curve(self):
        if (
            self.screen
            and self.screen.basis == "anchor"
            and (not self.aim_on or any(any(key.aim) for key in self.keys))
        ):
            raise ValueError("anchor framing requires aim_on and zero local aim")
        if self.fixed_mount is not None:
            if not self.eye_on or self.aim_on != self.eye_on:
                raise ValueError("a fixed mount requires the same eye and aim anchor")
            self.fixed_mount.check(self.focus, self.lock_eye_at)
        if self.focus and any(k.focus_m is not None for k in self.keys):
            raise ValueError("use focus anchors or keyed focus_m, exclusively")
        if self.lock_eye_at is not None and not self.eye_on:
            raise ValueError("lock_eye_at needs an eye_on anchor")
        if (
            self.keys[0].t != 0
            or self.keys[-1].t != 1
            or any(a.t >= b.t for a, b in zip(self.keys, self.keys[1:]))
        ):
            raise ValueError("set increasing key times from 0 to 1")
        if len({k.focus_m is None for k in self.keys}) > 1:
            raise ValueError("set focus_m at every key or let the lens track its aim")
        return self


class Shot(Record):
    id: Name
    frames: Annotated[int, Field(ge=2, le=1000000, strict=True)]
    note: str = Field(min_length=3)
    camera: Camera
    portrait: Camera | None = None
    subject: Anchor | None = None
    refs: list[RefId] = Field(default_factory=list)
    layer: int | None = Field(None, ge=0)


class Emitter(Pose):
    """Event on the world clock. In a stage take, start and stop are shot-relative."""

    id: Name
    kind: Literal["steam", "smoke", "dust", "sparks"]
    start: Frame = 0
    stop: Frame
    attach: Anchor | None = None
    seed: int | None = Field(None, ge=0, le=4294967295, strict=True)
    rate: float | None = Field(None, gt=0, le=2000)
    life: float | None = Field(None, ge=0.04, le=30)
    radius: float | None = Field(None, ge=0.0001, le=2)
    density: float = Field(1.0, gt=0, le=12)
    extent: Point = (0, 0, 0)
    velocity: Point | None = None
    wind: Point = (0, 0, 0)
    tint: Color | None = None
    warmup: float = Field(0, ge=0, le=30)
    light_gain: float = Field(0, ge=0, le=64, exclude_if=lambda x: x == 0)

    @model_validator(mode="after")
    def valid(self):
        if self.light_gain and self.kind != "sparks":
            raise ValueError(f"{self.id}: only sparks can illuminate the scene")
        if self.stop <= self.start:
            raise ValueError(f"{self.id}: use start < stop, stop is exclusive")
        if min(self.extent) < 0 or max(self.extent) > 100:
            raise ValueError(f"{self.id}: extent is the full source size in metres (0 to 100)")
        if max(map(abs, (*self.wind, *(self.velocity or ())))) > 100:
            raise ValueError(f"{self.id}: wind or speed above 100 m/s")
        if max(map(abs, self.pos)) > 1e5:
            raise ValueError(f"{self.id}: source position beyond the supported range")
        return self


class Scene(Record):
    version: Literal[1]
    id: Name
    title: str = Field(min_length=1, max_length=120)
    fps: Annotated[int, Field(ge=1, le=120, strict=True)]
    seed: Annotated[int, Field(ge=0, le=4294967295, strict=True)]
    references: dict[RefId, Reference] = Field(default_factory=dict)
    environment: Environment
    effects: list[Emitter] = Field(default_factory=list, max_length=128, exclude_if=lambda x: not x)
    objects: list[Object] = Field(min_length=1, max_length=512)
    shots: list[Shot] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique(self):
        safe_name(self.id)
        if len({e.id for e in self.effects}) != len(self.effects):
            raise ValueError("use distinct effect IDs within each world")
        for e in self.effects:
            if self.shots and e.stop > self.length:
                raise ValueError(f"{e.id}: emission extends beyond the timeline")
        for s in self.shots:
            safe_name(s.id)
        for kind, nodes in [("object", self.objects), ("shot", self.shots)]:
            if len(set(node.id for node in nodes)) != len(nodes):
                raise ValueError(f"duplicate {kind} id")
            for n in nodes:
                for ref in n.refs:
                    if ref not in self.references:
                        raise ValueError(f"{n.id} has unknown reference {ref}")
        prints = self.environment.impressions
        if len({mark.id for mark in prints}) != len(prints):
            raise ValueError("use distinct impression IDs within each world")
        subjects = {o.id: o.asset for o in self.objects}
        for mark in prints:
            if mark.stop > self.length:
                raise ValueError(f"{mark.id}: impression extends beyond the shot sequence")
            if mark.source not in subjects or mark.support.object not in subjects:
                raise ValueError(f"{mark.id}: unknown object for impression")
            if subjects[mark.source] == "library.plate@1" or subjects[mark.support.object] in (
                "library.actor@1",
                "library.plate@1",
                "set.cloth@1",
                "set.crowd@1",
            ):
                raise ValueError(f"{mark.id}: impressions require a mesh source and rigid support")
        self.check_circuit_targets()
        for circuit in self.environment.circuits:
            if circuit.keys and circuit.keys[-1].frame >= self.length:
                raise ValueError(f"{circuit.id}: switch after the end of the scene")
        planet = self.environment.planet
        if planet:
            for ref in (planet.ground, planet.clouds):
                if ref not in self.references or self.references[ref].role != "texture":
                    raise ValueError(f"planet input {ref} requires a texture reference")
        return self

    def check_circuit_targets(self):
        missing = self.environment.light_slots.keys() - {o.id for o in self.objects}
        if missing:
            raise ValueError(f"unknown circuit objects {sorted(missing)}")

    @property
    def length(self):
        return sum(s.frames for s in self.shots)
