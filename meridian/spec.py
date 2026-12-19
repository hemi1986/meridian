"""Wire format. All authoring is declarative. No project-time Python, URLs or templates run."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .io import safe_name

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,47}$")]
RefId = Annotated[str, Field(pattern=r"^r[0-9a-f]{6,32}$")]
Anchor = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,47}(:[a-z][a-z0-9_-]{0,47})?$")]
Point = tuple[float, float, float]
Frame = Annotated[int, Field(ge=0, le=5000000, strict=True)]
Color = Annotated[str, Field(pattern=r"^[0-9a-fA-F]{6}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_default=True)


RENDER_ROLES = ("texture", "mesh", "plate")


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
        "continuity",
        "mesh",
        "plate",
    ]
    origin: Literal["real", "local-model", "cloud-model", "authored", "supplied"]
    use: str = Field(min_length=8, max_length=1500)
    credit: str = Field(min_length=1, max_length=1200)
    rights: Literal["study", "licensed", "own", "project"] = "study"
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


class Panel(Record):
    """Single-sided rectangular emitter measured in metres and linear radiance."""

    pos: Point
    aim: Point
    size: tuple[float, float]
    radiance: Point
    roll: float = 0.0

    @model_validator(mode="after")
    def usable(self):
        if not 0.001 <= min(self.size) <= max(self.size) <= 500:
            raise ValueError("panel sides must be .001–500 m")
        if min(self.radiance) < 0 or not 0 < max(self.radiance) <= 50000:
            raise ValueError("expected positive panel radiance")
        if sum((a - b) ** 2 for a, b in zip(self.pos, self.aim)) < 1e-8:
            raise ValueError("a panel must face a target")
        return self


class Pose(Record):
    pos: Point = (0, 0, 0)
    rot: Point = (0, 0, 0)


class Pane(Pose):
    """Thin glass in camera paths. Its centre and +Z normal follow the given pose."""

    attach: Anchor | None = None
    size: tuple[float, float]
    corner: float = Field(0.0, ge=0.0)
    reflectance: float = Field(0.038, ge=0.0, le=1.0)
    roughness: float = Field(0.025, ge=0.0, le=0.5)
    residue: float = Field(0.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def dimensions(self):
        if not 0.001 <= min(self.size) <= max(self.size) <= 500 or self.corner * 2 > min(self.size):
            raise ValueError("use a pane of .001–500 m with corner radius up to half its short side")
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
    planet: Planet | None = None
    panels: list[Panel] = Field(default_factory=list, max_length=8)
    panes: list[Pane] = Field(default_factory=list, max_length=16)

    @model_validator(mode="after")
    def meaningful(self):
        if sum(n * n for n in self.sun) < 1.0e-6 or (
            self.planet and sum(n * n for n in self.planet.direction) < 1.0e-6
        ):
            raise ValueError("light and planet directions require a nonzero vector")
        if min(*self.sun_rgb, *self.fill, *self.ambient) < 0:
            raise ValueError("light cannot be negative")
        return self


class Key(Pose):
    frame: Frame


class PathMotion(Record):
    type: Literal["path"]
    keys: list[Key] = Field(min_length=2, max_length=256)

    @model_validator(mode="after")
    def ordered(self):
        if any(a.frame >= b.frame for a, b in zip(self.keys, self.keys[1:])):
            raise ValueError("keyframes must increase strictly")
        return self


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


class Object(Pose):
    id: Name
    asset: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*@[1-9][0-9]*$")]
    params: dict = Field(default_factory=dict)
    attach: Anchor | None = None
    seed: Annotated[int, Field(ge=0, le=4294967295)] | None = None
    motion: Annotated[Dock | PathMotion | Spin | Oscillate | Roll, Field(discriminator="type")] | None = (
        None
    )
    refs: list[RefId] = Field(default_factory=list)


class CameraKey(Record):
    t: float = Field(ge=0, le=1)
    eye: Point
    aim: Point
    fov: float = Field(ge=4, le=113)
    roll: float = Field(0, ge=-720, le=720)
    ev: float = Field(0, ge=-6, le=6)
    focus_m: float | None = Field(None, gt=0.01, le=10000)


class Camera(Record):
    eye_on: Anchor | None = None
    aim_on: Anchor | None = None
    keys: list[CameraKey] = Field(min_length=2, max_length=64)
    iris_mm: float = Field(0, ge=0, le=240)

    @model_validator(mode="after")
    def curve(self):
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

    @model_validator(mode="after")
    def valid(self):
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
        planet = self.environment.planet
        if planet:
            for ref in (planet.ground, planet.clouds):
                if ref not in self.references or self.references[ref].role != "texture":
                    raise ValueError(f"planet input {ref} requires a texture reference")
        return self

    @property
    def length(self):
        return sum(s.frames for s in self.shots)
