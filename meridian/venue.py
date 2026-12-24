"""Resolve a reusable location, fit measured groups on its floor, and track their identities."""

import math
import random
from dataclasses import dataclass
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator

from .assembly import Assembly, _angles, load_prefabs
from .catalog import ArchiveFinish, HallFinish, recipe
from .choreography import Choreography
from .decor import Resolved
from .detail import Detail
from .geo import RY
from .io import digest, local, read
from .layout import (
    EPS,
    Floor,
    Footprint,
    Pair,
    Relative,
    Zone,
    arrange,
    compare_neighbour,
    depths,
    from_pixel,
    neighbours,
    overlap,
)
from .motion import Rig, pose
from .spec import (
    Anchor,
    EdgeRadius,
    Environment,
    FinishMap,
    Name,
    Object,
    Point,
    Record,
    Reference,
    RefId,
    WeatherSeconds,
)
from .titles import Titles, expand_titles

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


class Place(Relative):
    """Object or prefabricated group. Only the base is aligned, preserving all internal mounts."""

    id: Name
    asset: str | None = None
    params: dict = Field(default_factory=dict)
    finish_map: FinishMap = Field(default_factory=dict, exclude_if=lambda m: not m)
    edge_mm: EdgeRadius = Field(0.0, exclude_if=lambda x: x == 0)
    prefab: Name | None = None
    count: int = Field(1, ge=1, le=512, strict=True)
    zone: Zone = "any"
    at: Pair | None = None
    pixel: Pair | None = None
    yaw: float = Field(0, ge=-360, le=360)
    refs: list[RefId] = Field(default_factory=list)
    yaw_jitter: float = Field(0, ge=0, le=180)
    prefer_zone: Zone | None = Field(None, exclude_if=lambda q: q is None)

    @model_validator(mode="after")
    def consistent(self):
        if (self.asset is None) == (self.prefab is None) or (
            self.prefab and (self.params or self.finish_map or self.edge_mm)
        ):
            raise ValueError(f"{self.id}: choose an asset with params or one prefab")
        if self.prefer_zone and (self.at is not None or self.pixel is not None or self.zone != "any"):
            raise ValueError(f"{self.id}: prefer_zone is only for a freely movable lamp")
        if self.at is not None or self.pixel is not None:
            if self.count != 1 or self.zone != "any" or (self.at is not None and self.pixel is not None):
                raise ValueError(f"{self.id}: pin one item by either at or pixel, without a zone")
        return self


class Surface(Floor):
    """A usable rectangle in the local frame of a worktop, shelf or socket."""

    on: Anchor
    origin: Point | None = None
    gap: float = Field(0.012, ge=0, le=20)
    joint_width_m: float = Field(0.0, ge=0, le=0.008, strict=True, exclude_if=lambda v: v == 0)
    items: list[Place] = Field(min_length=1, max_length=512)


class Hall(HallFinish):
    """Choose a hall without changing the construction of existing sets."""

    asset: Literal["room.works@1", "room.works@2"] = "room.works@1"


class ReadingHall(ArchiveFinish):
    asset: Literal["room.archive@1"]


class Venue(Record):
    """Reusable set data. Distinct from the shot list, which can change from episode to episode."""

    version: Literal[1]
    seed: Annotated[int, Field(ge=0, le=4294967295, strict=True)]
    environment: Environment
    visible_flashes: list[WeatherSeconds] = Field(
        default_factory=list,
        max_length=128,
        exclude_if=lambda x: not x,
        description="Times of distant bolts to place after camera selection, on the weather clock.",
    )
    references: dict[RefId, Reference] = Field(default_factory=dict)
    swatches: list[Swatch] = Field(default_factory=list, max_length=128)
    floor: Floor | None = None
    hall: Hall | ReadingHall | None = None
    camera_inside: bool = True
    detail: Detail | None = Field(None, exclude_if=lambda x: x is None)
    dressing: Resolved | None = Field(None, exclude_if=lambda x: x is None)
    objects: list[Object] = Field(default_factory=list, max_length=512)
    titles: Titles = Field(default_factory=list, exclude_if=lambda x: not x)
    choreography: Choreography | None = Field(None, exclude_if=lambda x: x is None)
    assembly: Assembly | None = None
    libraries: list[Name] = Field(default_factory=list, max_length=32)
    place: list[Place] = Field(default_factory=list, max_length=512)
    surfaces: dict[Name, Surface] = Field(default_factory=dict, max_length=128)

    @model_validator(mode="after")
    def valid(self):
        if self.visible_flashes:
            weather = self.environment.weather
            requested = set(self.visible_flashes)
            available = {f.at_s for f in weather.flashes if not f.bolt} if weather else set()
            if len(requested) != len(self.visible_flashes) or requested - available:
                raise ValueError(
                    "use distinct visible_flashes times from weather flashes without a fixed bolt"
                )
        if any(c.keys for c in self.environment.circuits):
            raise ValueError("put switches in the storyboard. Only set initial circuit levels in a venue")
        if (self.place or self.hall or self.dressing) and not self.floor:
            raise ValueError("automatic placements and the hall need a floor")
        if not (self.place or self.objects or self.assembly or self.hall or self.titles):
            raise ValueError("empty set")
        placements = self.place + [p for deck in self.surfaces.values() for p in deck.items]
        if len({p.id for p in placements}) != len(placements):
            raise ValueError("duplicate placement name")
        if any(p.lit_by or p.prefer_zone for p in self.place):
            raise ValueError("lit_by requires a shared packing surface")
        for group in (self.place, *(surface.items for surface in self.surfaces.values())):
            by_id = {p.id: p for p in group}
            depths({p.id: p.partner for p in group if p.partner})
            if any(p.prefer_zone and not any(q.lit_by == p.id for q in group) for p in group):
                raise ValueError("prefer_zone requires a lamp used by lit_by")
            for p in group:
                if not p.partner:
                    continue
                other = by_id.get(p.partner)
                if not other or p.count != 1 or other.count != 1:
                    raise ValueError(f"{p.id}: use two individual props on the same surface")
                if not p.lit_by:
                    continue
                lamps = [
                    lamp
                    for lamp in self.environment.panels
                    if lamp.attach and lamp.attach.partition(":")[0] == other.id
                ]
                if len(lamps) != 1:
                    raise ValueError(f"{p.id}: lit_by needs exactly one panel attached to {p.lit_by}")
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
    surface: str | None = None


def expand(venue, root, *, length=None, plan=None):
    objects = list(venue.objects)
    if venue.hall:
        width, depth = venue.floor.size
        hall = recipe(venue.hall.asset).schema(
            width=width, depth=depth, height=venue.floor.height, **venue.hall.model_dump(exclude={"asset"})
        )
        objects.append(Object(id="hall", asset=venue.hall.asset, params=hall.model_dump()))
    if venue.assembly:
        objects.extend(
            venue.assembly.instantiate(
                venue.seed, root, 512 - len(objects), cast=plan.placements if plan else None
            )
        )
    library = load_prefabs(root, venue.libraries)
    groups = []
    batch = [(None, item) for item in venue.place]
    batch.extend((name, item) for name, surface in venue.surfaces.items() for item in surface.items)
    for surface, item in sorted(batch, key=lambda pair: pair[1].id):
        if item.prefab:
            if item.prefab not in library:
                raise ValueError(f"{item.id}: missing prefab {item.prefab}")
            parts = library[item.prefab]
        else:
            parts = [
                Object(
                    id=item.id,
                    asset=item.asset,
                    params=item.params,
                    finish_map=item.finish_map,
                    edge_mm=item.edge_mm,
                )
            ]
        if len(parts) * item.count + len(objects) > 512:
            raise ValueError(f"{item.id}: maximum 512 objects after expansion")
        for index in range(item.count):
            key = item.id if item.count == 1 else f"{item.id}-{index + 1:03}"
            rng = random.Random(digest("yaw", venue.seed, key))
            angle = item.yaw + rng.uniform(-item.yaw_jitter, item.yaw_jitter)
            names = {p.id: (key if i == 0 else f"{key}-{p.id}") for i, p in enumerate(parts)}
            for part in parts:
                if recipe(part.asset).family in ("plate", "actor", "cloth", "dock"):
                    raise ValueError(f"{key}: place only rigid furniture. Use objects for {part.asset}")
                data = part.model_dump()
                data["id"] = names[part.id]
                if part.attach:
                    parent, colon, hook = part.attach.partition(":")
                    data["attach"] = names[parent] + colon + hook
                else:
                    if part.motion:
                        raise ValueError(f"{key}: anchor the placed base and move a child")
                    rotation = RY(math.radians(angle))
                    data["rot"] = _angles(rotation @ pose(part)[:3, :3])
                    data["refs"] = list(dict.fromkeys([*part.refs, *item.refs]))
                objects.append(Object.model_validate(data))
            groups.append(
                Group(
                    key,
                    item.model_copy(update={"yaw": (angle + 180) % 360 - 180}) if item.yaw_jitter else item,
                    list(names.values()),
                    surface,
                )
            )
    used = {name for group in groups for name in group.ids}
    for obj in objects:
        if obj.id not in used and obj.attach and obj.attach.partition(":")[0] in used:
            raise ValueError(f"{obj.id}: put all mounted parts of a placed object into its prefab")
    # A title is mounted after packing. Its flight must not enlarge the parent's footprint.
    titles = plan.titles(venue.titles) if plan else venue.titles
    objects.extend(expand_titles(titles, root, venue.references, length))
    if plan:
        objects = plan.objects(objects, fixed={g.name for g in groups})
    return objects, groups


def bindings(root, venue, objects, shots):
    """Select only explicitly requested roles from a possibly larger workspace."""
    refs = dict(venue.references)
    needed = {r for item in [*objects, *shots] for r in item.refs}
    needed.update(s.source for s in venue.swatches)
    for obj in objects:
        if obj.asset == "kit.type@1" and obj.params.get("font"):
            needed.add(obj.params["font"])
        if obj.asset == "set.cloth@1" and obj.params.get("print"):
            needed.add(obj.params["print"])
        if recipe(obj.asset).family in ("glb", "plate", "actor", "prop"):
            needed.add(recipe(obj.asset).schema.model_validate(obj.params).source)
    if p := venue.environment.planet:
        needed.update((p.ground, p.clouds))
    needed.update(s.survey.source for s in venue.surfaces.values() if s.survey)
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
            o.model_copy(update={"motion": None})
            if o.id in carried
            or (o.motion and o.motion.type == "axle" and o.attach.partition(":")[0] in carried)
            else o
            for o in project.scene.objects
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


def settle(venue, project, groups, carried=(), *, locked=None):
    """Keep the original base position stable when an attached part moves between cuts."""
    groups = [g for g in groups if not g.surface]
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
        if locked is not None:
            # Re-measure the upgraded mesh around the original authored
            # pivot, including any off-centre handles or attachments.
            delta = np.subtract(locked[g.name].pos, project.rig.ids[g.name].pos)
            at = tuple((delta + (low + high) * 0.5)[[0, 2]])
        footprints.append(Footprint(g.name, (float(size[0]), float(size[2])), item.zone, at))
    near = neighbours(groups, footprints, floor.gap)
    centers = arrange(floor, footprints, venue.seed, goals=near)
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
        if locked is not None:
            pos = locked[g.name].pos
            result[g.name] = result[g.name].model_copy(
                update={"pos": (pos[0], result[g.name].pos[1], pos[2])}
            )
        placements[g.name] = dict(
            members=g.ids,
            center_m=[x, z],
            lower_m=(low + offset).tolist(),
            upper_m=(high + offset).tolist(),
            sweep_m=[a.tolist(), b.tolist()],
            yaw=g.instruction.yaw,
            source="pixel" if g.instruction.pixel else "pin" if g.instruction.at else g.instruction.zone,
        )
    for key, goal in near.items():
        placements[key]["neighbour"] = compare_neighbour(goal, placements[key], placements[goal.partner])
    return list(result.values()), placements, matrix
