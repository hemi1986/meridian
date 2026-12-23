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
from .aging import REST_ANGLES, Aging, Rest, Stamp, bowed_link, contact_stains, dressed, rest_matrix
from .catalog import Turned
from .generators import finishes, forming, hardware
from .io import HOME, checksum, digest, read, write
from .kit_hardware import COMPONENTS, Component, HardwareShape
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
DIMS = ("width", "height", "depth")


def frame_pose(mat):
    # At a vertical mount two Euler axes coincide. A canonical zero-roll choice
    # preserves the actual rigid transform.
    angles = Rotation.from_matrix(mat[:3, :3]).as_euler("xyz", degrees=True, suppress_warnings=True)
    return Pose(pos=mat[:3, 3], rot=angles)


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


Shape = Annotated[
    Box | Drum | Ring | Tube | Extrude | Turn | Panel | HardwareShape, Field(discriminator="kind")
]
Repeat = Annotated[Radial | Grid, Field(discriminator="kind")]


class Mount(Pose):
    parent: Name | None = None
    socket: str | None = Field(
        None,
        pattern=r"^[a-z][a-z0-9_-]{0,47}\*?$",
        description="Parent socket. A trailing * selects a family in declaration order.",
    )
    instance: int | None = Field(
        None,
        ge=0,
        lt=MAX_COPIES,
        strict=True,
        description="Zero-based selection after expanding parent sockets",
    )

    @model_validator(mode="after")
    def binding(self):
        if self.parent is None and (self.socket or self.instance is not None):
            raise ValueError("socket and instance require a parent")
        return self


class Part(Mount):
    shape: Shape | None = None
    finish: Name | None = None
    accents: dict[Name, Name] = Field(default_factory=dict, max_length=16)
    pivot: Name | None = Field(None, description="Mate this local socket to the selected parent frame")
    repeat: Repeat | None = None

    @model_validator(mode="after")
    def body(self):
        if (self.shape is None) != (self.finish is None):
            raise ValueError("give a solid both shape and finish, or omit both for a group")
        roles = self.shape.accents if isinstance(self.shape, Component) else {}
        if extra := self.accents.keys() - roles.keys():
            raise ValueError(f"unknown accent slots {sorted(extra)}. Available: {sorted(roles)}")
        return self

    def sockets(self):
        shape = self.shape
        if isinstance(shape, Component):
            return shape.sockets()
        if isinstance(shape, (Box, Panel)):
            w, h, d = shape.size
        elif isinstance(shape, Drum):
            w = h = 2 * shape.radius
            d = shape.depth
        elif isinstance(shape, Tube):
            return dict(start=rigid(shape.points[0]), end=rigid(shape.points[-1]))
        else:
            return {}
        return dict(
            top=rigid(geo.Y * h / 2),
            bottom=rigid(-geo.Y * h / 2),
            left=rigid(-geo.X * w / 2),
            right=rigid(geo.X * w / 2),
            front=rigid(geo.Z * d / 2),
            back=rigid(-geo.Z * d / 2),
        )

    def inverse_pivot(self):
        if not self.pivot:
            return np.eye(4)
        sockets = self.sockets()
        if self.pivot not in sockets:
            raise ValueError(f"unknown pivot {self.pivot}. Available: {list(sockets)}")
        matrix = sockets[self.pivot]
        r = matrix[:3, :3].T
        return rigid(-r @ matrix[:3, 3], r)


class Link(Record):
    """A round stay cut between two mounts, or between two matching arrays of mounts."""

    start: Mount
    end: Mount
    radius: Length
    finish: Name
    collar: Name | None = Field(None, description="Optional finish for both end ferrules")
    segments: Segments = 16

    @model_validator(mode="after")
    def endpoints(self):
        if any(self.start.rot) or any(self.end.rot):
            raise ValueError("a link follows its endpoints. Omit endpoint rot")
        return self

    def draw(self, a, b, main, trim, path=None):
        r = self.radius
        if path is None:
            geo.rod(a, b, r, *main, self.segments, caps=True)
        else:
            geo.tube(path, r, *main, self.segments, caps=True)
        if trim:
            stem = b - a
            depth = stem * min(0.21, 1.8 * r / np.linalg.norm(stem))
            for tip, inset in [(a, depth), (b, -depth)]:
                # Sleeve with a true bore. The rod itself provides the end cap.
                with geo.tr(tip, geo.basis(inset) @ geo.RY(math.pi / 2)):
                    hardware.collar(
                        1.34 * r,
                        np.linalg.norm(depth) / 2,
                        0.36 * r,
                        np.linalg.norm(depth),
                        *trim,
                        self.segments,
                    )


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
    parts, links, anchors or finishes may use $name or {param: name, factor: 1, offset: 0}."""

    version: Literal[1]
    title: str = Field(min_length=1, max_length=120)
    seed: int = Field(1, ge=0, le=4294967295, strict=True)
    aging: Aging = Field(default_factory=Aging)
    rest_on: Rest | None = Field(
        None, description="Optional face down. Center XZ bounds and put the lowest vertex at Y=0."
    )
    parameters: dict[Name, Number] = Field(default_factory=dict, max_length=128)
    sizing: dict[Literal["width", "height", "depth"], Name] = Field(
        default_factory=dict,
        description="Outer dimension to independent parameter with unit slope, in metres",
    )
    finishes: dict[Name, Finish] = Field(min_length=1, max_length=64)
    parts: dict[Name, Part] = Field(min_length=1, max_length=512)
    links: dict[Name, Link] = Field(default_factory=dict, max_length=512)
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
        for key in ("parts", "anchors", "finishes", "links"):
            if key in raw:
                result[key] = substitute(raw[key], params, used)
        if extra := set(params) - used:
            raise ValueError(f"unused parameters {sorted(extra)}")
        return result

    @model_validator(mode="after")
    def size_controls(self):
        if unknown := set(self.aging.protect) - self.parts.keys() - self.links.keys():
            raise ValueError(f"unknown protected parts or links: {sorted(unknown)}")
        controls = set(self.sizing.values())
        if len(controls) != len(self.sizing) or not controls <= self.parameters.keys():
            raise ValueError("sizing requires distinct declared parameters")
        return self

    def parents(self, mount, frames, name):
        parent = mount.parent
        if not parent:
            return [np.eye(4)]
        if parent not in frames:
            raise ValueError(f"{name}: unknown parent {parent}")
        values = frames[parent]
        if mount.socket:
            sockets = self.parts[parent].sockets()
            key = mount.socket
            if key.endswith("*"):
                selected = [m for k, m in sockets.items() if k.startswith(key[:-1])]
            else:
                selected = [sockets[key]] if key in sockets else []
            if not selected:
                raise ValueError(f"{name}: unknown socket {parent}.{key}. Available: {list(sockets)}")
            if len(values) * len(selected) > MAX_COPIES:
                raise ValueError(f"{name}: socket expansion exceeds {MAX_COPIES} mounts")
            values = [p @ m for p in values for m in selected]
        if mount.instance is not None:
            if mount.instance >= len(values):
                raise ValueError(f"{name}: instance {mount.instance} outside {len(values)} mounts")
            return [values[mount.instance]]
        return values

    def spans(self, frames):
        remaining = MAX_COPIES - sum(len(v) for v in frames.values())
        result = {}
        for key, link in self.links.items():
            if key in self.parts:
                raise ValueError(f"{key}: link duplicates part name")
            if link.finish not in self.finishes or (link.collar and link.collar not in self.finishes):
                raise ValueError(f"{key}: unknown link finish")
            a, b = (
                [(frame @ pose(mount))[:3, 3] for frame in self.parents(mount, frames, key)]
                for mount in [link.start, link.end]
            )
            if len(a) != len(b):
                raise ValueError(
                    f"{key}: link needs equally many start and end mounts ({len(a)} vs {len(b)})"
                )
            remaining -= len(a)
            if remaining < 0:
                raise ValueError(f"{key}: expanded kit exceeds {MAX_COPIES} parts")
            result[key] = list(zip(a, b))
            for start, end in result[key]:
                if not 0.00005 < np.linalg.norm(end - start) <= 500:
                    raise ValueError(f"{key}: link endpoints must be distinct and at most 500 m apart")
        return result

    def layout(self):
        graph = {}
        for name, part in self.parts.items():
            if part.parent and part.parent not in self.parts:
                raise ValueError(f"{name}: unknown parent {part.parent}")
            if part.finish and part.finish not in self.finishes:
                raise ValueError(f"{name}: unknown finish {part.finish}")
            if unknown := set(part.accents.values()) - self.finishes.keys():
                raise ValueError(f"{name}: unknown finishes {sorted(unknown)}")
            graph[name] = [part.parent] if part.parent else []
        if not any(p.shape for p in self.parts.values()):
            raise ValueError("the kit has no solids")
        try:
            order = tuple(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            raise ValueError(f"cyclic kit hierarchy {exc.args[1]}") from exc
        frames = {}
        remaining = MAX_COPIES
        for key in order:
            part = self.parts[key]
            parents = self.parents(part, frames, key)
            repeat = part.repeat
            remaining -= len(parents) * (repeat.count if repeat else 1)
            if remaining < 0:
                raise ValueError(f"{key}: expanded kit exceeds {MAX_COPIES} parts")
            local = pose(part)
            if part.pivot:
                local = local @ part.inverse_pivot()
            offsets = list(repeat.matrices()) if repeat else [np.eye(4)]
            frames[key] = [parent @ offset @ local for parent in parents for offset in offsets]
        anchors = {}
        for name, mount in self.anchors.items():
            parents = self.parents(mount, frames, name)
            if len(parents) != 1:
                raise ValueError(
                    f"{name}: anchor needs one unique parent, set instance or move it above repeats"
                )
            anchors[name] = frame_pose(parents[0] @ pose(mount))
        return frames, anchors

    def orientation(self):
        # Exact signed permutations keep axis-aligned measurements and floor contact stable.
        return rest_matrix(self.rest_on)

    def stamp(self):
        if not (self.aging.damage or self.aging.wear):
            return None
        values = self.aging.model_dump()
        if self.aging.protect:
            # A protected parent covers all of its children, including repeats.
            protected = set(self.aging.protect)
            for name in TopologicalSorter(
                {k: [v.parent] if v.parent else [] for k, v in self.parts.items()}
            ).static_order():
                if name in self.parts and self.parts[name].parent in protected:
                    protected.add(name)
            values["protect"] = sorted(protected)
        if self.aging.seed is None:
            values["seed"] = self.seed
        return Stamp(**values, rest_on=self.rest_on)

    def adjustable(self):
        """Map requested final dimensions back to the recipe's upright controls."""
        mapping = dict(zip(DIMS, np.abs(self.orientation()).argmax(axis=0)))
        return {DIMS[mapping[k]]: v for k, v in self.sizing.items()}

    def assemble(self):
        frames, anchors = self.layout()
        v, f = geo.build(self.draw, self.seed, frames=frames)
        if self.aging.wear:
            contact_stains(v, self.parts, frames, self.spans(frames))
        if self.rest_on:
            r = self.orientation()
            xyz = v[:, :3] @ r.T
            lower = xyz.min(axis=0)
            offset = -(lower + xyz.max(axis=0)) / 2
            offset[1] = -lower[1]
            v[:, :3] = xyz + offset
            v[:, 3:6] = v[:, 3:6] @ r.T
            transform = rigid(offset, r)
            anchors = {key: frame_pose(transform @ pose(anchor)) for key, anchor in anchors.items()}
        return v, f, anchors, frames

    def draw(self, frames):
        vertices = faces = 0
        stamp = self.stamp()

        def surface(key):
            finish = self.finishes[key]
            return finishes.material(finish.surface), finish.color

        def place(key, template, placements, shape=None, loose=None):
            nonlocal vertices, faces
            for i, mat in enumerate(placements):
                mesh = dressed(template, stamp, key, i, shape, loose=i == loose) if stamp else template
                vertices += len(mesh[0])
                faces += len(mesh[1])
                if vertices > 800_000 or faces > 1_500_000:
                    raise ValueError(f"{key}: kit exceeds the geometry budget, reduce segments or repeats")
                with geo.tr(mat[:3, 3], mat[:3, :3]):
                    geo.world.reuse(mesh)

        spans = self.spans(frames)
        for key, placements in frames.items():
            part = self.parts[key]
            if not part.shape:
                continue
            finish = self.finishes[part.finish]
            geo.seed(int(digest("kit-1", self.seed, key)[:8], 16))
            try:
                with geo.finish_edges(finish.edge(), finishes.edge_surfaces()):
                    args = {}
                    if isinstance(part.shape, Component):
                        accents = {k: (finishes.material(m), c) for k, (m, c) in part.shape.accents.items()}
                        accents.update({k: surface(v) for k, v in part.accents.items()})
                        args["accents"] = accents
                        if (
                            stamp
                            and stamp.hits(key)
                            and part.shape.kind in ("tray", "cushion", "pull", "flange")
                        ):
                            args["dense"] = True
                    template = geo.template(part.shape.draw, *surface(part.finish), **args)
            except ValueError as exc:
                raise ValueError(f"{key}: {exc}") from exc
            loose = None
            if (
                stamp
                and stamp.hits(key) > 0.4
                and part.shape.kind == "ring"
                and (part.socket or "").startswith("hole-")
            ):
                loose = int(stamp.stream(key, "bezel").integers(len(placements)))
            place(key, template, placements, part.shape, loose)
        for key, pairs in spans.items():
            link = self.links[key]
            geo.seed(int(digest("kit-link-1", self.seed, key)[:8], 16))
            bend = int(stamp.stream(key, "stay").integers(len(pairs))) if stamp and stamp.hits(key) else -1
            for index, (a, b) in enumerate(pairs):
                path = None
                if index == bend and np.linalg.norm(b - a) > 24 * link.radius:
                    path = bowed_link(a, b, link.radius, stamp.damage, stamp.stream(key, index))
                template = geo.template(
                    link.draw,
                    a,
                    b,
                    surface(link.finish),
                    surface(link.collar) if link.collar else None,
                    path,
                )
                place(key, template, [np.eye(4)])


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
    definitions["Aging"] = schema["$defs"]["Aging"]
    definitions["Derived"] = Derived.model_json_schema()
    definitions["ParameterRef"] = {
        "type": "string",
        "pattern": r"^\$[a-z][a-z0-9_-]{0,47}$",
        "description": "A numeric parameter declared at the top level. Validated again after substitution.",
    }
    schema["$defs"] = definitions
    return schema


STARTERS = {"cart": "Wagen", "bench": "Liege", "lamp": "Leuchte"}


def kit_library(starter=None, out=None):
    """Expose the actual default shapes and their local mounting points, not a second schema."""
    catalog = {}
    for cls in COMPONENTS:
        shape = cls()
        catalog[shape.kind] = dict(
            description=cls.__doc__,
            shape=shape.model_dump(),
            accents={k: dict(surface=m, color=c) for k, (m, c) in shape.accents.items()},
            sockets={k: frame_pose(v).model_dump() for k, v in shape.sockets().items()},
        )
    base = HOME / "fixtures/hardware"
    result = dict(
        ok=True,
        components=catalog,
        starters=list(STARTERS),
        catalog="fixtures/hardware/Katalog.yaml",
        rest_on=list(REST_ANGLES),
        aging=Aging.model_json_schema(),
    )
    if not starter:
        if out is not None:
            raise ValueError("choose a starter before writing its recipe")
        result["recipes"] = {}
        for key, name in STARTERS.items():
            path = base / (name + ".kit.yaml")
            model = Kit.model_validate(read(path))
            result["recipes"][key] = dict(
                file=path.relative_to(HOME).as_posix(),
                title=model.title,
                parameters=model.parameters,
                sizing=model.adjustable(),
                anchors=list(model.anchors),
            )
        return result
    if starter not in STARTERS:
        raise ValueError(f"unknown starter {starter}, choose one of {list(STARTERS)}")
    path = base / (STARTERS[starter] + ".kit.yaml")
    recipe = read(path)
    if out is not None:
        out = Path(out).resolve()
        if out.exists() or not out.name.lower().endswith(".kit.yaml"):
            raise ValueError("choose a new .kit.yaml path")
        write(out, path.read_text(encoding="utf-8"))
    return dict(ok=True, starter=starter, file=out, recipe=recipe)


def size_args(items):
    sizes = {}
    for item in items:
        dim, sep, value = item.partition("=")
        if not sep or dim not in DIMS or dim in sizes:
            raise ValueError(f"expected a distinct width, height or depth in metres, got {item!r}")
        sizes[dim] = float(value)
    return sizes


def build_prop(source, out, overrides=(), *, sizes=None, need=None, rest_on=None, aging=None):
    source, out = Path(source), Path(out).resolve()
    if out.exists() or out.suffix.lower() != ".mprop":
        raise ValueError("choose a new .mprop path")
    data = read(source)
    if not isinstance(data, dict) or not isinstance(data.get("parameters", {}), dict):
        raise ValueError("expected a kit with a parameter mapping")
    if rest_on is not None:
        data["rest_on"] = rest_on
    if aging is not None:
        override = Aging.model_validate(aging).model_dump(exclude_unset=True)
        data["aging"] = {**Aging.model_validate(data.get("aging", {})).model_dump(), **override}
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
    # Catalog needs on other axes are still enforced by the ordinary physical checks.
    # An explicit --size must never be silently ignored.
    controls = kit.adjustable()
    targets = {k: v for k, v in (need or {}).items() if k in controls}
    targets.update(sizes or {})
    for dim, value in targets.items():
        if dim not in controls or not 0 < value <= 500:
            raise ValueError(
                f"{dim}: expected an adjustable dimension in (0,500] m. Available: {list(controls)}"
            )
        if controls[dim] in seen:
            raise ValueError(f"{dim}: cannot set the control parameter and its outer dimension together")
    v, f, anchors, frames = kit.assemble()
    sizing = {}
    if targets:
        # Measure the complete assembly including handles, wheels and trim. Adjust once.
        original = np.ptp(v[:, :3].astype(float), axis=0)
        parameters = kit.parameters.copy()
        for dim, value in targets.items():
            axis = DIMS.index(dim)
            param = controls[dim]
            correction = value - float(original[axis])
            if abs(correction) > 1e-6:
                parameters[param] = round(parameters[param] + correction, 7)
            sizing[dim] = dict(
                param=param,
                requested_m=value,
                original_m=float(original[axis]),
                parameter=parameters[param],
            )
        if parameters != kit.parameters:
            kit = Kit.model_validate({**data, "parameters": parameters})
            v, f, anchors, frames = kit.assemble()
        actual = np.ptp(v[:, :3].astype(float), axis=0)
        for dim, value in targets.items():
            got = float(actual[DIMS.index(dim)])
            if not math.isclose(value, got, rel_tol=1e-6, abs_tol=1e-5):
                raise ValueError(
                    f"{dim}: expected {value:g} m, got {got:g} m. Check independent sizing controls"
                )
            sizing[dim]["actual_m"] = got
    forge.save(out, v, f, title=kit.title, anchors=anchors, aging=kit.stamp())
    info = forge.Prop(out).describe()
    lengths = {
        k: [float(np.linalg.norm(b - a)) for a, b in pairs] for k, pairs in kit.spans(frames).items()
    }
    return dict(
        ok=True,
        file=out,
        sha256=checksum(out),
        parts=len(kit.parts) + len(kit.links),
        links_m=lengths,
        rest_on=kit.rest_on,
        sizing=sizing,
        parameters=kit.parameters,
        instances=sum(len(v) for key, v in frames.items() if kit.parts[key].shape)
        + sum(map(len, lengths.values())),
        size_m=(info["upper"] - info["lower"]).tolist(),
        **info,
    )
