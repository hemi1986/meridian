"""Data-only parts, in metres. Compile once to the normal static prop format."""

import math
from graphlib import CycleError, TopologicalSorter
from itertools import product
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, StrictFloat, StrictInt, model_validator
from scipy.spatial.transform import Rotation

from . import forge, geo
from .catalog import Turned
from .generators import finishes, forming, hardware
from .io import checksum, digest, read
from .motion import pose, rigid
from .spec import Color, DryFinish, Name, Pose, Record

Length = Annotated[float, Field(gt=0.00005, le=500, strict=True)]
Coord = Annotated[float, Field(ge=-500, le=500, strict=True)]
XYZ = tuple[Coord, Coord, Coord]
Size = tuple[Length, Length, Length]
Count = Annotated[int, Field(ge=1, le=512, strict=True)]
Segments = Annotated[int, Field(ge=6, le=256, strict=True)]
Number = StrictInt | StrictFloat
MAX_COPIES = 4096


class Finish(Record):
    surface: DryFinish
    color: Color
    edge_mm: float | None = Field(None, ge=0, le=30, strict=True)

    def edge(self):
        if self.edge_mm is not None:
            return self.edge_mm
        if self.surface in ("hardwood", "cast", "ceramic", "porcelain"):
            return 2.4
        if self.surface in ("steelwork", "brass", "zinc", "tinplate"):
            return 0.55
        return 1.2


class Box(Record):
    kind: Literal["box"]
    size: Size

    def draw(self, material, color):
        geo.box(geo.O, self.size, material, color)


class Drum(Record):
    kind: Literal["cylinder"]
    radius: Length
    depth: Length
    segments: Segments = 48

    def draw(self, material, color):
        hardware.drum(self.radius, -self.depth / 2, self.depth / 2, material, color, self.segments)


class Ring(Record):
    kind: Literal["ring"]
    radius: Length
    wire: Length = Field(description="Cross-section radius, in metres")
    segments: Segments = 80
    sides: Segments = 8

    def draw(self, material, color):
        if self.wire >= self.radius:
            raise ValueError("the wire radius must be smaller than the ring radius")
        hardware.torus(self.radius, 0, self.wire, material, color, self.segments, self.sides)


class Tube(Record):
    kind: Literal["tube"]
    points: list[XYZ] = Field(min_length=2, max_length=128)
    radius: Length
    sides: Segments = 10
    smooth: int = Field(
        0, ge=0, le=16, strict=True, description="Cubic samples per span, 0 for straight spans"
    )

    def draw(self, material, color):
        path = np.asarray(self.points)
        if np.min(np.linalg.norm(np.diff(path, axis=0), axis=1)) < 1e-6:
            raise ValueError("adjacent tube controls must be distinct")
        if self.smooth:
            path = geo.path_curve(path, 1 + self.smooth * (len(path) - 1))
        if np.min(np.linalg.norm(np.gradient(path, axis=0), axis=1)) < 1e-8:
            raise ValueError("tube reverses at a control point")
        geo.tube(path, self.radius, material, color, sides=self.sides, caps=True)


def simple_outline(points):
    """Reject collapsed edges, bow ties, touched corners and retraced edges before triangulation."""

    def side(a, b, p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

    if points[0] == points[-1]:
        points = points[:-1]
    if len(set(points)) != len(points) or len(points) < 3:
        raise ValueError("use at least three distinct corners without repeats")
    edges = list(zip(points, points[1:] + points[:1]))
    for i, (a, b) in enumerate(edges):
        if abs(side(a, b, points[i - 1])) < 1e-10:
            raise ValueError("remove redundant or reversed corners")
        for j in range(i + 2, len(edges)):
            if not i and j == len(edges) - 1:
                continue
            c, d = edges[j]
            if any(max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k]) for k in (0, 1)):
                continue
            if side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0:
                raise ValueError("extrusion outline must not cross itself")
    return points


class Extrude(Record):
    kind: Literal["extrude"]
    outline: list[tuple[Coord, Coord]] = Field(
        min_length=3, max_length=256, description="Simple XY polygon"
    )
    depth: Length

    def draw(self, material, color):
        geo.poly(simple_outline(self.outline), self.depth / 2, self.depth, material, color)


class Turn(Record):
    kind: Literal["turn"]
    stations: list[tuple[Coord, Length]] = Field(
        min_length=2, max_length=64, description="Increasing [z, outer radius]"
    )
    bore: Length
    edge: Length
    segments: Segments = 64

    def draw(self, material, color):
        # Apply the same stock allowances and shoulder checks as a machined catalog part.
        spec = Turned.model_validate(self.model_dump(exclude={"kind"}))
        forming.turn(spec.stations, spec.bore, spec.edge, material, color, spec.segments)


class Holes(Record):
    counts: tuple[Count, Count]
    pitch: tuple[Length, Length]
    size: tuple[Length, Length]
    corner: Length

    def positions(self):
        if math.prod(self.counts) > 1024:
            raise ValueError("at most 1024 openings per panel")
        nx, ny = self.counts
        return [
            (
                (i - (nx - 1) / 2) * self.pitch[0],
                (j - (ny - 1) / 2) * self.pitch[1],
                *self.size,
                self.corner,
            )
            for i, j in product(range(nx), range(ny))
        ]


class Panel(Record):
    kind: Literal["panel"]
    size: Size
    corner: Length
    edge: Length
    holes: Holes | None = None

    def draw(self, material, color):
        forming.punch(
            geo.O,
            self.size,
            self.corner,
            self.holes.positions() if self.holes else [],
            material,
            color,
            edge=self.edge,
            segments=3 if self.holes else 8,
            returns=3,
        )


class Radial(Record):
    kind: Literal["radial"]
    count: Count
    axis: Literal["x", "y", "z"] = "z"
    sweep: float = Field(360, gt=0, le=360, strict=True)

    def matrices(self):
        rotate = {"x": geo.RX, "y": geo.RY, "z": geo.RZ}[self.axis]
        for i in range(self.count):
            yield rigid(rotation=rotate(math.radians(i * self.sweep / self.count)))


class Grid(Record):
    kind: Literal["grid"]
    counts: tuple[Count, Count, Count]
    step: XYZ

    @property
    def count(self):
        return math.prod(self.counts)

    def matrices(self):
        if any(n > 1 and not d for n, d in zip(self.counts, self.step)):
            raise ValueError("a repeated grid axis needs a nonzero step")
        for ijk in product(*(range(n) for n in self.counts)):
            yield rigid((np.asarray(ijk) - (np.asarray(self.counts) - 1) * 0.5) * self.step)


Shape = Annotated[Box | Drum | Ring | Tube | Extrude | Turn | Panel, Field(discriminator="kind")]
Repeat = Annotated[Radial | Grid, Field(discriminator="kind")]


class Mount(Pose):
    parent: Name | None = None


class Part(Mount):
    shape: Shape | None = None
    finish: Name | None = None
    repeat: Repeat | None = None

    @model_validator(mode="after")
    def body(self):
        if (self.shape is None) != (self.finish is None):
            raise ValueError("give a solid both shape and finish, or omit both for a group")
        return self


class Derived(Record):
    """Tie dimensions and pivots to one continuous parameter, without expressions."""

    param: Name
    factor: StrictFloat = 1.0
    offset: StrictFloat = 0.0


def substitute(value, params, used):
    if isinstance(value, dict):
        if isinstance(value.get("param"), str):
            ref = Derived.model_validate(value)
            number = substitute("$" + ref.param, params, used)
            return number * ref.factor + ref.offset
        return {k: substitute(v, params, used) for k, v in value.items()}
    if isinstance(value, list):
        return [substitute(v, params, used) for v in value]
    if isinstance(value, str) and value.startswith("$"):
        name = value[1:]
        if name not in params:
            raise ValueError(f"unknown parameter {value!r}. Use a single $name, no expressions")
        used.add(name)
        return params[name]
    return value


class Kit(Record):
    """Static prop. Local XYZ angles in degrees, lengths in metres. A numeric value inside
    parts, anchors or finishes may use $name or {param: name, factor: 1, offset: 0}."""

    version: Literal[1]
    title: str = Field(min_length=1, max_length=120)
    seed: int = Field(1, ge=0, le=4294967295, strict=True)
    parameters: dict[Name, Number] = Field(default_factory=dict, max_length=128)
    finishes: dict[Name, Finish] = Field(min_length=1, max_length=64)
    parts: dict[Name, Part] = Field(min_length=1, max_length=512)
    anchors: dict[Name, Mount] = Field(default_factory=dict, max_length=192)

    @model_validator(mode="before")
    @classmethod
    def expand(cls, raw):
        if not isinstance(raw, dict) or not isinstance(raw.get("parameters", {}), dict):
            return raw
        params = raw.get("parameters", {})
        if any(type(number) not in (int, float) or not -1e9 <= number <= 1e9 for number in params.values()):
            raise ValueError("parameters must be finite numbers in [-1e9, 1e9]")
        used = set()
        result = dict(raw)
        for key in ("parts", "anchors", "finishes"):
            if key in raw:
                result[key] = substitute(raw[key], params, used)
        if extra := set(params) - used:
            raise ValueError(f"unused parameters {sorted(extra)}")
        return result

    def layout(self):
        graph = {}
        for name, part in self.parts.items():
            if part.parent and part.parent not in self.parts:
                raise ValueError(f"{name}: unknown parent {part.parent}")
            if part.finish and part.finish not in self.finishes:
                raise ValueError(f"{name}: unknown finish {part.finish}")
            graph[name] = [part.parent] if part.parent else []
        if not any(p.shape for p in self.parts.values()):
            raise ValueError("the kit has no solids")
        try:
            order = tuple(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            raise ValueError(f"cyclic kit hierarchy {exc.args[1]}") from exc
        frames = {None: [np.eye(4)]}
        remaining = MAX_COPIES
        for key in order:
            part = self.parts[key]
            parents = frames[part.parent]
            repeat = part.repeat
            remaining -= len(parents) * (repeat.count if repeat else 1)
            if remaining < 0:
                raise ValueError(f"{key}: expanded kit exceeds {MAX_COPIES} parts")
            local = pose(part)
            offsets = list(repeat.matrices()) if repeat else [np.eye(4)]
            frames[key] = [parent @ offset @ local for parent in parents for offset in offsets]
        anchors = {}
        for name, mount in self.anchors.items():
            if mount.parent not in frames or len(frames[mount.parent]) != 1:
                raise ValueError(f"{name}: anchor needs one unique parent, move it above repeats")
            mat = frames[mount.parent][0] @ pose(mount)
            angles = Rotation.from_matrix(mat[:3, :3]).as_euler("xyz", degrees=True)
            anchors[name] = Pose(pos=mat[:3, 3], rot=angles)
        del frames[None]
        return frames, anchors

    def draw(self, frames):
        vertices = faces = 0
        for key, placements in frames.items():
            part = self.parts[key]
            if not part.shape:
                continue
            finish = self.finishes[part.finish]
            geo.seed(int(digest("kit-1", self.seed, key)[:8], 16))
            try:
                with geo.finish_edges(finish.edge(), finishes.edge_surfaces()):
                    template = geo.template(
                        part.shape.draw, finishes.material(finish.surface), finish.color
                    )
            except ValueError as exc:
                raise ValueError(f"{key}: {exc}") from exc
            vertices += len(template[0]) * len(placements)
            faces += len(template[1]) * len(placements)
            if vertices > 800_000 or faces > 1_500_000:
                raise ValueError(f"{key}: kit exceeds the geometry budget, reduce segments or repeats")
            for mat in placements:
                with geo.tr(mat[:3, 3], mat[:3, :3]):
                    geo.world.reuse(template)


def kit_schema():
    """Publish the pre-substitution syntax too, so editors accept valid parametrized recipes."""
    schema = Kit.model_json_schema()

    def allow_parameter(node):
        if isinstance(node, dict):
            if node.get("type") in ("number", "integer"):
                return {"anyOf": [node, {"$ref": "#/$defs/ParameterRef"}, {"$ref": "#/$defs/Derived"}]}
            return {k: allow_parameter(v) for k, v in node.items()}
        if isinstance(node, list):
            return [allow_parameter(item) for item in node]
        return node

    definitions = allow_parameter(schema["$defs"])
    definitions["Derived"] = Derived.model_json_schema()
    definitions["ParameterRef"] = {
        "type": "string",
        "pattern": r"^\$[a-z][a-z0-9_-]{0,47}$",
        "description": "A numeric parameter declared at the top level. Validated again after substitution.",
    }
    schema["$defs"] = definitions
    return schema


def build_prop(source, out, overrides=()):
    source, out = Path(source), Path(out).resolve()
    if out.exists() or out.suffix.lower() != ".mprop":
        raise ValueError("choose a new .mprop path")
    data = read(source)
    if not isinstance(data, dict) or not isinstance(data.get("parameters", {}), dict):
        raise ValueError("expected a kit with a parameter mapping")
    seen = set()
    for assignment in overrides:
        key, sep, value = assignment.partition("=")
        if not sep or key not in data.get("parameters", {}) or key in seen:
            raise ValueError(f"expected a distinct declared parameter=value, got {assignment!r}")
        seen.add(key)
        try:
            data["parameters"][key] = int(value)
        except ValueError:
            data["parameters"][key] = float(value)
    kit = Kit.model_validate(data)
    frames, anchors = kit.layout()
    forge.make(out, kit.draw, title=kit.title, seed=kit.seed, anchors=anchors, params=dict(frames=frames))
    info = forge.Prop(out).describe()
    return dict(
        ok=True,
        file=out,
        sha256=checksum(out),
        parts=len(kit.parts),
        parameters=kit.parameters,
        instances=sum(len(v) for key, v in frames.items() if kit.parts[key].shape),
        size_m=(info["upper"] - info["lower"]).tolist(),
        **info,
    )
