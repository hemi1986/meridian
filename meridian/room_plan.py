"""Measured, shared interior walls. Plan coordinates refer to wall centre lines."""

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations, pairwise
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .spec import Color, Name, Pose, Record

Side = Literal["front", "back", "left", "right"]
Span = Annotated[float, Field(ge=1.5, le=40)]
# Wall axis in XZ, inward yaw in degrees, sign of the local X direction.
SIDES = {"front": (0, 180, -1), "back": (0, 0, 1), "left": (1, 90, -1), "right": (1, -90, 1)}
HALF = 0.091


class Room(Record):
    size: tuple[Span, Span] = (8, 7)
    at: tuple[float, float] = (0, 0)
    lining: Literal["tile", "plaster", "paper", "panel"] = "plaster"
    dado: float = Field(1.62, ge=0.36, le=12)
    wall: Color = "cdc5ad"
    trim: Color = "628883"
    floor: Literal["tile", "stone", "wood"] = "stone"
    paving: Color = "726959"

    def side(self, side):
        axis, _, _ = SIDES[side]
        c = self.at[axis]
        u = self.size[axis] / 2
        k = self.at[1 - axis] + self.size[1 - axis] * (0.5 if side in ("front", "right") else -0.5)
        return (axis, round(k, 6)), round(c - u, 6), round(c + u, 6)


class WallItem(Record):
    room: Name = "main"
    side: Side


class Opening(WallItem):
    kind: Literal["door", "passage", "window"] = "door"
    offset: float = 0
    width: float = Field(1.24, ge=0.52, le=6)
    height: float = Field(2.23, ge=0.42, le=8)
    sill: float = Field(0, ge=0, le=6)
    broken: bool = Field(False, strict=True)
    closed: bool = Field(False, strict=True)
    glazing: Literal["clear", "frosted", "cracked", "shattered"] = Field(
        "clear", exclude_if=lambda v: v == "clear"
    )
    residue: float | None = Field(None, ge=0, le=1, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def check(self):
        if self.kind != "window" and (self.sill or self.height < 1.8):
            raise ValueError("use a floor-level doorway at least 1.8 m high")
        if self.kind != "door" and self.closed:
            raise ValueError("closed requires a door")
        if (self.glazing != "clear" or self.residue is not None) and (self.kind != "window" or self.broken):
            raise ValueError("glazing and residue require a window with its pane still present")
        if self.kind == "door" and self.width > 2.6:
            raise ValueError("use a passage for spans over 2.6 m")
        return self


class Service(WallItem):
    kind: Literal["pipes", "cable", "radiator"]
    width: float = Field(1.45, ge=0.45, le=14)
    offset: float | None = None
    y: float | None = None

    def level(self, h):
        return (
            self.y
            if self.y is not None
            else {"radiator": 0.45, "pipes": h - 0.31, "cable": h - 0.65}[self.kind]
        )


@dataclass
class Run:
    axis: int
    coord: float
    lo: float
    hi: float
    faces: dict
    holes: list = field(default_factory=list)

    def point(self, u, y):
        return (u, y, self.coord) if self.axis == 0 else (self.coord, y, u)


@dataclass
class Layout:
    walls: list
    anchors: dict
    fittings: dict
    links: dict
    clearance: list


def reserve(room, side, offset, width, depth):
    axis = SIDES[side][0]
    a, b = room.size[axis] / 2, room.size[1 - axis] / 2
    x, u = max(-a, offset - width / 2), min(a, offset + width / 2)
    z, v = max(-b, b - depth), b
    if side in ("back", "left"):
        z, v = -v, -z
    return (x, z, u, v) if not axis else (z, x, v, u)


class FloorPlan(Record):
    height: float = Field(3.62, ge=2.35, le=12)
    rooms: dict[Name, Room] = Field(default_factory=lambda: {"main": Room()}, min_length=1, max_length=12)
    openings: dict[Name, Opening] = Field(default_factory=dict, max_length=48)
    services: dict[Name, Service] = Field(default_factory=dict, max_length=40)
    damage: float = Field(0, ge=0, le=1)
    frame: Color = "5a5544"

    @model_validator(mode="after")
    def valid(self):
        if "main" not in self.rooms or self.rooms["main"].at != (0, 0):
            raise ValueError("the main room is centred at [0,0]")
        keys = [*self.rooms, *self.openings, *self.services, "center"]
        if len(set(keys)) != len(keys):
            raise ValueError("choose unique room, opening and service anchors. center is reserved")
        if sum(o.kind == "window" for o in self.openings.values()) > 16:
            raise ValueError("use at most 16 windows per set")
        if sum(r.size[0] * r.size[1] for r in self.rooms.values()) > 1600:
            raise ValueError("use up to 1600 square metres per plan")
        for (a, r), (b, s) in combinations(self.rooms.items(), 2):
            if all(abs(x - y) < (w + d) / 2 - 1e-6 for x, y, w, d in zip(r.at, s.at, r.size, s.size)):
                raise ValueError(f"{a} and {b}: room footprints overlap")
        self.resolve()
        return self

    def resolve(self):
        groups = defaultdict(list)
        anchors = {}
        for name, r in sorted(self.rooms.items()):
            x, z = r.at
            anchors[name] = Pose(
                pos=(x, min(1.37, self.height * 0.43), z),
                rot=(0, 90 if r.size[0] > r.size[1] * 1.6 else 0, 0),
            )
            for side in SIDES:
                line, a, b = r.side(side)
                groups[line].append((a, b, name, side))
        anchors["center"] = anchors["main"]
        walls = []
        for (axis, k), spans in sorted(groups.items()):
            for lo, hi in pairwise(sorted({v for a, b, *_ in spans for v in (a, b)})):
                faces = {name: side for a, b, name, side in spans if a <= lo and hi <= b}
                if faces:
                    if hi - lo <= 2 * HALF + 0.01:
                        raise ValueError("avoid wall stubs under 20 cm. Align adjoining corners")
                    walls.append(Run(axis, k, lo, hi, faces))
        links, clearance, fittings = {}, [], {}
        occupied = defaultdict(list)
        for key, item in sorted(self.openings.items()):
            if item.room not in self.rooms:
                raise ValueError(f"{key}: unknown room {item.room}")
            axis, yaw, _ = SIDES[item.side]
            u = self.rooms[item.room].at[axis] + item.offset
            l, r = u - item.width / 2, u + item.width / 2
            top = item.sill + item.height
            wall = next(
                (
                    w
                    for w in walls
                    if w.faces.get(item.room) == item.side and w.lo + 0.19 <= l and r <= w.hi - 0.19
                ),
                None,
            )
            if not wall or top > self.height - 0.10:
                raise ValueError(f"{key}: keep the opening clear of corners, junctions and ceiling")
            if any(l < b + 0.185 and a < r + 0.185 for a, b, _ in wall.holes):
                raise ValueError(f"{key}: overlapping openings on a shared wall")
            wall.holes.append((l, r, key))
            y = item.sill + item.height * 0.54
            anchors[key] = Pose(pos=wall.point(u, y), rot=(0, yaw, 0))
            links[key] = list(wall.faces)
            for name, side in wall.faces.items():
                occupied[name, side].append((l - 0.105, r + 0.105, item.sill - 0.1, top + 0.1))
                if name == "main" and item.kind != "window":
                    clearance.append(
                        reserve(self.rooms[name], side, u, item.width + 0.32, max(1.12, item.width + 0.14))
                    )
        reached = {"main"}
        for _ in self.rooms:
            for key, ns in links.items():
                if self.openings[key].kind != "window" and reached.intersection(ns):
                    reached.update(ns)
        if extra := self.rooms.keys() - reached:
            raise ValueError(f"add a shared door or passage to {sorted(extra)}")
        for key, s in sorted(self.services.items(), key=lambda p: (p[1].offset is None, p[0])):
            if s.room not in self.rooms:
                raise ValueError(f"{key}: unknown room {s.room}")
            room = self.rooms[s.room]
            (axis, k), a, b = room.side(s.side)
            y = s.level(self.height)
            h = {"radiator": 0.36, "cable": 0.21, "pipes": 0.16}[s.kind]
            if y - h < 0.015 or y + h > self.height - 0.015:
                raise ValueError(f"{key}: service outside wall height")
            spans = [(a + 0.28, b - 0.28)]
            for left, right, low, high in occupied[s.room, s.side]:
                if y + h < low or high < y - h:
                    continue
                spans = [
                    (x, z)
                    for lo, hi in spans
                    for x, z in ((lo, min(left, hi)), (max(right, lo), hi))
                    if z - x >= s.width
                ]
            candidates = []
            for lo, hi in spans:
                if hi - lo < s.width:
                    continue
                c = (lo + hi) / 2 if s.offset is None else room.at[axis] + s.offset
                if lo - 1e-6 <= c - s.width / 2 and c + s.width / 2 <= hi + 1e-6:
                    candidates.append((hi - lo, c))
            if not candidates:
                raise ValueError(f"{key}: no clear wall span. Reduce width or change side, y or offset")
            _, u = max(candidates)
            occupied[s.room, s.side].append((u - s.width / 2 - 0.04, u + s.width / 2 + 0.04, y - h, y + h))
            pos = (u, y, k) if axis == 0 else (k, y, u)
            anchors[key] = Pose(pos=pos, rot=(0, SIDES[s.side][1], 0))
            fittings[key] = u - room.at[axis]
            if s.room == "main" and y - h < 2.1:
                clearance.append(reserve(room, s.side, u, s.width + 0.07, 0.39))
        return Layout(walls, anchors, fittings, links, clearance)

    def report(self):
        layout = self.resolve()
        return dict(
            asset="room.plan@1",
            plan=self.model_dump(),
            connections=layout.links,
            service_offsets=layout.fittings,
            wall_segments=len(layout.walls),
            anchors={k: v.model_dump() for k, v in layout.anchors.items()},
        )
