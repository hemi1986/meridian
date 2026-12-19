"""Resolve a reusable location, fit measured groups on its floor, and track their identities."""

import math
from dataclasses import dataclass
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator

from .assembly import Assembly, _angles, load_prefabs
from .catalog import EngineHall, HallFinish, recipe
from .geo import RY
from .io import local, read
from .layout import EPS, Floor, Footprint, Pair, Zone, arrange, from_pixel, overlap
from .motion import Rig, pose
from .spec import Environment, Name, Object, Record, Reference, RefId

Pixel = Annotated[int, Field(ge=0, strict=True)]


class Swatch(Record):
    """One bounded, explicitly selected study patch supplies a single sRGB colour."""

    source: RefId
    object: Name
    field: Literal["color", "wall", "frame", "stripe", "paint", "wood", "finish", "felt", "ink"] = "color"
    box: tuple[Pixel, Pixel, Pixel, Pixel]

    @model_validator(mode="after")
    def area(self):
        x, y, u, v = self.box
        if not (x < u and y < v and (u - x) * (v - y) <= 1048576):
            raise ValueError("use a non-empty image patch of at most 1,048,576 pixels")
        return self


class Place(Record):
    """Object or prefabricated group. Only the base is aligned, preserving all internal mounts."""

    id: Name
    asset: str | None = None
    params: dict = Field(default_factory=dict)
    prefab: Name | None = None
    count: int = Field(1, ge=1, le=512, strict=True)
    zone: Zone = "any"
    at: Pair | None = None
    pixel: Pair | None = None
    yaw: float = Field(0, ge=-360, le=360)
    refs: list[RefId] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistent(self):
        if (self.asset is None) == (self.prefab is None) or (self.prefab and self.params):
            raise ValueError(f"{self.id}: choose an asset with params or one prefab")
        if self.at is not None or self.pixel is not None:
            if self.count != 1 or self.zone != "any" or (self.at is not None and self.pixel is not None):
                raise ValueError(f"{self.id}: pin one item by either at or pixel, without a zone")
        return self


class Venue(Record):
    """Reusable set data. Distinct from the shot list, which can change from episode to episode."""

    version: Literal[1]
    seed: Annotated[int, Field(ge=0, le=4294967295, strict=True)]
    environment: Environment
    references: dict[RefId, Reference] = Field(default_factory=dict)
    swatches: list[Swatch] = Field(default_factory=list, max_length=128)
    floor: Floor | None = None
    hall: HallFinish | None = None
    camera_inside: bool = True
    objects: list[Object] = Field(default_factory=list, max_length=512)
    assembly: Assembly | None = None
    libraries: list[Name] = Field(default_factory=list, max_length=32)
    place: list[Place] = Field(default_factory=list, max_length=512)

    @model_validator(mode="after")
    def valid(self):
        if (self.place or self.hall) and not self.floor:
            raise ValueError("automatic placements and the hall need a floor")
        if not (self.place or self.objects or self.assembly or self.hall):
            raise ValueError("empty set")
        if len({p.id for p in self.place}) != len(self.place):
            raise ValueError("duplicate placement name")
        if len({(s.object, s.field) for s in self.swatches}) != len(self.swatches):
            raise ValueError("use a single swatch per object and colour field")
        return self

    def camera_bounds(self):
        if self.floor is None or not self.camera_inside:
            return None
        w, d = self.floor.size
        return np.array([[-w / 2, 0, -d / 2], [w / 2, self.floor.height, d / 2]])


@dataclass
class Group:
    name: str
    instruction: Place
    ids: list[str]


def expand(venue, root):
    objects = list(venue.objects)
    if venue.hall:
        width, depth = venue.floor.size
        hall = EngineHall(width=width, depth=depth, height=venue.floor.height, **venue.hall.model_dump())
        objects.append(Object(id="hall", asset="room.works@1", params=hall.model_dump()))
    if venue.assembly:
        objects.extend(venue.assembly.instantiate(venue.seed, root, 512 - len(objects)))
    library = load_prefabs(root, venue.libraries)
    groups = []
    for item in sorted(venue.place, key=lambda p: p.id):
        if item.prefab:
            if item.prefab not in library:
                raise ValueError(f"{item.id}: missing prefab {item.prefab}")
            parts = library[item.prefab]
        else:
            parts = [Object(id=item.id, asset=item.asset, params=item.params)]
        if len(parts) * item.count + len(objects) > 512:
            raise ValueError(f"{item.id}: maximum 512 objects after expansion")
        for index in range(item.count):
            key = item.id if item.count == 1 else f"{item.id}-{index + 1:03}"
            names = {p.id: (key if i == 0 else f"{key}-{p.id}") for i, p in enumerate(parts)}
            for part in parts:
                if recipe(part.asset).family in ("plate", "actor", "dock"):
                    raise ValueError(f"{key}: place only rigid furniture. Use objects for {part.asset}")
                data = part.model_dump()
                data["id"] = names[part.id]
                if part.attach:
                    parent, colon, hook = part.attach.partition(":")
                    data["attach"] = names[parent] + colon + hook
                else:
                    if part.motion:
                        raise ValueError(f"{key}: anchor the placed base and move a child")
                    rotation = RY(math.radians(item.yaw))
                    data["rot"] = _angles(rotation @ pose(part)[:3, :3])
                    data["refs"] = list(dict.fromkeys([*part.refs, *item.refs]))
                objects.append(Object.model_validate(data))
            groups.append(Group(key, item, list(names.values())))
    used = {name for group in groups for name in group.ids}
    for obj in objects:
        if obj.id not in used and obj.attach and obj.attach.partition(":")[0] in used:
            raise ValueError(f"{obj.id}: put all mounted parts of a placed object into its prefab")
    return objects, groups


def bindings(root, venue, objects, shots):
    """Select only explicitly requested roles from a possibly larger workspace."""
    refs = dict(venue.references)
    needed = {r for item in [*objects, *shots] for r in item.refs}
    needed.update(s.source for s in venue.swatches)
    for obj in objects:
        if recipe(obj.asset).family in ("glb", "plate", "actor"):
            needed.add(recipe(obj.asset).schema.model_validate(obj.params).source)
    if p := venue.environment.planet:
        needed.update((p.ground, p.clouds))
    if venue.floor and venue.floor.survey:
        needed.add(venue.floor.survey.source)
    index = local(root, "studio/studies.json")
    registry = read(index) if index.is_file() else {}
    for k in sorted(needed):
        if k in registry:
            role = Reference.model_validate(registry[k])
            if k in refs and refs[k] != role:
                raise ValueError(f"{k}: conflicting set and registered role")
            refs[k] = role
        if k not in refs:
            raise ValueError(f"{k}: missing reference role. Declare it or use ref-add --bind")
    return refs


def colors(venue, project):
    """Only sample the already-verified local copy. No image becomes a shader texture."""
    from PIL import Image

    objects = {o.id: o for o in project.scene.objects}
    samples = []
    for key in sorted({s.source for s in venue.swatches}):
        record, role = project.refs[key], project.scene.references[key]
        if role.role != "material" or not role.sha256 or record.get("kind") != "image":
            raise ValueError(f"{key}: swatches require a pinned local material image")
        with Image.open(local(project.root, record["file"])) as image:
            if image.mode not in ("RGB", "RGBA"):
                raise ValueError(f"{key}: use sRGB RGB or RGBA for colour studies")
            for s in venue.swatches:
                if s.source != key:
                    continue
                obj = objects.get(s.object)
                if obj is None or s.field not in recipe(obj.asset).schema.model_fields:
                    raise ValueError(f"unknown colour field {s.object}.{s.field}")
                if s.box[2] > image.width or s.box[3] > image.height:
                    raise ValueError(f"{key}: sample box outside image")
                pixels = np.asarray(image.crop(s.box))
                if pixels.shape[2] == 4 and np.min(pixels[:, :, 3]) != 255:
                    raise ValueError(f"{key}: choose an opaque swatch")
                rgb = np.rint(np.median(pixels[:, :, :3], axis=(0, 1))).astype(np.uint8).tobytes().hex()
                params = {**obj.params, s.field: rgb}
                recipe(obj.asset).schema.model_validate(params)
                refs = list(dict.fromkeys([*obj.refs, key]))
                objects[obj.id] = obj.model_copy(update={"params": params, "refs": refs})
                samples.append(dict(**s.model_dump(), srgb=rgb))
    return list(objects.values()), samples


def calibration(floor, project):
    if not floor or not floor.survey:
        return None
    key = floor.survey.source
    meta = project.refs[key]
    role = project.scene.references[key]
    if role.role not in ("scale", "geometry") or not role.sha256 or meta.get("kind") != "image":
        raise ValueError(f"{key}: survey needs a pinned local scale or geometry image")
    return floor.survey.transform(floor.size, meta["size"])


def extents(project, groups, carried):
    """Keep initial footprints independent of the motion in later shots."""
    limits = {g.name: np.array([[np.inf] * 3, [-np.inf] * 3]) for g in groups}
    moving = []
    initial = project.rig.matrices(0)
    if carried:
        # Layout is measured at the authored rest pose even when the previous
        # episode left an asymmetric or sliding assembly open.
        neutral = [
            o.model_copy(update={"motion": None}) if o.id in carried else o for o in project.scene.objects
        ]
        rest = Rig(project.scene.model_copy(update={"objects": neutral}), project.models).matrices(0)
    else:
        rest = initial

    def visit(name, part, transforms):
        m = transforms[part]
        points = project.nodes[part].v[:, :3] @ m[:3, :3].T + m[:3, 3]
        limits[name][0] = np.minimum(limits[name][0], points.min(0))
        limits[name][1] = np.maximum(limits[name][1], points.max(0))

    for g in groups:
        for part in g.ids:
            visit(g.name, part, rest)
            if not project.rig.static[part]:
                moving.append((g.name, part))
    initial_bounds = {name: box.copy() for name, box in limits.items()}
    if carried:
        for name, part in moving:
            visit(name, part, initial)
    if moving:
        for frame in range(1, project.scene.length):
            matrices = project.rig.matrices(frame)
            for name, part in moving:
                visit(name, part, matrices)
    return initial_bounds, limits


def settle(venue, project, groups, carried=()):
    """Keep the original base position stable when an attached part moves between cuts."""
    floor = venue.floor
    matrix = calibration(floor, project)
    placements = {}
    if not groups:
        return project.scene.objects, placements, matrix
    project.compile()
    bounds, swept = extents(project, groups, carried)
    # Clear the undersides of trusses, not just the roof slab.
    ceiling = floor.height - (0.44 if venue.hall else 0)
    footprints = []
    for g in groups:
        low, high = bounds[g.name]
        size = high - low
        if size[1] > ceiling + EPS:
            raise ValueError(f"{g.name}: {size[1]:.3f} m exceeds the ceiling")
        item = g.instruction
        at = item.at if item.pixel is None else from_pixel(matrix, item.pixel, floor.size)
        footprints.append(Footprint(g.name, (float(size[0]), float(size[2])), item.zone, at))
    centers = arrange(floor, footprints, venue.seed)
    result = {obj.id: obj for obj in project.scene.objects}
    obstructions = {f"aisle #{i + 1}": r for i, r in enumerate(floor.keep_clear)}
    for g in groups:
        x, z = centers[g.name]
        low, high = bounds[g.name]
        center = (low + high) / 2
        offset = np.array([x - center[0], -low[1], z - center[2]])
        a, b = swept[g.name] + offset
        w, d = np.array(floor.size) / 2 - floor.gap
        if (a < [-w - EPS, -EPS, -d - EPS]).any() or (b > [w + EPS, ceiling + EPS, d + EPS]).any():
            raise ValueError(f"{g.name}: movement exceeds the room bounds")
        box = (a[0], a[2], b[0], b[2])
        for obstacle, rect in obstructions.items():
            if overlap(box, rect, floor.gap):
                raise ValueError(f"{g.name}: motion envelope conflicts with {obstacle}")
        obstructions[g.name] = box
        base = result[g.name]
        result[g.name] = base.model_copy(update={"pos": tuple(map(float, offset + base.pos))})
        placements[g.name] = dict(
            members=g.ids,
            center_m=[x, z],
            lower_m=(low + offset).tolist(),
            upper_m=(high + offset).tolist(),
            sweep_m=[a.tolist(), b.tolist()],
            yaw=g.instruction.yaw,
            source="pixel" if g.instruction.pixel else "pin" if g.instruction.at else g.instruction.zone,
        )
    return list(result.values()), placements, matrix
