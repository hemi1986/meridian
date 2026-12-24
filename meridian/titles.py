"""Resolve kinetic typography to ordinary meshes and seekable, local path segments."""

from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator

from .generators.lettering import Type, layout
from .io import local, read
from .motion import apply, pose
from .spec import Anchor, Frame, Key, Name, Object, PathMotion, Point, Pose, Record, Reference


class Flight(Record):
    """The offset and rotation describe the far pose, relative to the parked sign."""

    start: Frame | list[Frame] = Field(
        description="First frame or an explicit start per group in reading order."
    )
    duration: int = Field(12, ge=1, le=5000000, strict=True, description="Travel frames per group.")
    stagger: Frame = 0
    offset: Point = (0, -2, 1)
    turn: Point = (-78, 0, 0)
    arc: Point = (0, 0, 0)
    alternate: bool = Field(False, strict=True, description="Mirror every other approach across local X.")
    curve: Literal["ease", "linear", "brake", "launch"] | None = None

    def times(self, count):
        if isinstance(self.start, list):
            if self.stagger or len(self.start) != count:
                raise ValueError(f"provide {count} start frames without stagger")
            return self.start
        return [self.start + i * self.stagger for i in range(count)]

    def keys(self, start, i, outbound):
        mirror = -1 if i % 2 and self.alternate else 1
        direction = np.array([mirror, 1, 1])
        away = Pose(pos=direction * self.offset, rot=np.array([1, mirror, mirror]) * self.turn)
        a, b = (Pose(), away) if outbound else (away, Pose())
        return [
            Key(frame=start, **a.model_dump()),
            Key(
                frame=start + self.duration,
                **b.model_dump(),
                arc=direction * self.arc if any(self.arc) else None,
                curve=self.curve or ("launch" if outbound else "brake"),
            ),
        ]


class Title(Type, Pose):
    """Layout at rest in the parent's XY plane. Split only after measuring the whole line."""

    id: Name
    text: str = Field(min_length=1, max_length=128)
    attach: Anchor | None = None
    by: Literal["block", "line", "word", "letter"] = "word"
    max_width: float | None = Field(None, gt=0, le=500, description="Shrink to fit this many metres.")
    enter: Flight | None = None
    exit: Flight | None = None

    def groups(self):
        if self.by == "block":
            return [self.text]
        if self.by == "line":
            return self.text.split("\n")
        if self.by == "word":
            return self.text.split()
        return [c for c in self.text if not c.isspace()]

    def names(self):
        return [self.id if i == 0 else f"{self.id}-{i + 1:02d}" for i in range(len(self.groups()))]

    @model_validator(mode="after")
    def timing(self):
        n = len(self.groups())
        if len(self.names()[-1]) > 48:
            raise ValueError("use a shorter title ID to leave room for the group number")
        arrive = self.enter.times(n) if self.enter else []
        depart = self.exit.times(n) if self.exit else []
        if arrive and depart and any(a + self.enter.duration > b for a, b in zip(arrive, depart)):
            raise ValueError(f"{self.id}: departure before the group lands")
        return self

    def expand(self, font=None, length=None):
        data = self.model_dump(include=set(Type.model_fields))
        chars, width = layout(self, font)
        h = min(self.height, self.max_width / width) if self.max_width else self.height
        if h < 0.005 or width * h > 500:
            raise ValueError(f"{self.id}: text exceeds 500 m or fit reduces the capitals below 5 mm")
        base = pose(self)
        parts = self.groups()
        starts = self.enter.times(len(parts)) if self.enter else []
        stops = self.exit.times(len(parts)) if self.exit else []
        cursor = 0
        for i, (name, part) in enumerate(zip(self.names(), parts)):
            count = sum(not c.isspace() for c in part)
            first, last = chars[cursor], chars[cursor + count - 1]
            cursor += count
            at = (0, 0, 0) if self.by == "block" else ((first[4] + last[5]) * h / 2, first[3] * h, 0)
            keys = self.enter.keys(starts[i], i, False) if self.enter else []
            if self.exit:
                depart = self.exit.keys(stops[i], i, True)
                if keys and keys[-1].frame == depart[0].frame:
                    depart.pop(0)
                keys.extend(depart)
            if keys and length and keys[-1].frame >= length:
                raise ValueError(f"{name}: flight ends at {keys[-1].frame}, outside {length} frames")
            yield Object(
                id=name,
                asset="kit.type@1",
                attach=self.attach,
                pos=apply(base, at),
                rot=self.rot,
                params=dict(data, text=part, height=h),
                refs=[self.font] if self.font else [],
                motion=PathMotion(type="path", keys=keys) if keys else None,
            )


Titles = Annotated[list[Title], Field(max_length=64)]


def expand_titles(titles, root, roles, length=None):
    """Use only the requested, checksum-verified font files for placement."""
    fonts = {}
    needed = {t.font for t in titles if t.font}
    if needed:
        from .project import read_references

        index = local(root, "studio/studies.json")
        bound = read(index) if index.is_file() else {}
        requested = {}
        for ref in sorted(needed):
            role = roles.get(ref) or (Reference.model_validate(bound[ref]) if ref in bound else None)
            if not role or role.role != "font":
                raise ValueError(f"{ref}: use ref-add with --role font --bind")
            requested[ref] = role
        read_references(root, requested, fonts)
    for title in titles:
        yield from title.expand(fonts.get(title.font), length)


def wire_titles(environment, titles):
    """A circuit naming a title switches every piece of its luminous face."""
    if not titles or not environment.circuits:
        return environment
    groups = {t.id: t.names() for t in titles}
    data = environment.model_dump()
    for c in data["circuits"]:
        c["objects"] = [part for key in c["objects"] for part in groups.get(key, [key])]
    return type(environment).model_validate(data)
