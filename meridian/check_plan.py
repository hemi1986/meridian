"""Input contracts for a bounded, agent-independent design review."""

from typing import Annotated, Literal

from pydantic import Field, StrictBool, model_validator

from .artdirection import Unit
from .spec import Name, Record

Measure = Annotated[float, Field(gt=0, le=500)]
Aspect = Literal["16x9", "9x16"]
Decision = Literal["pending", "pass", "issue"]
RUBRIC = ("material", "wear", "scale", "light")
MAX_ROUNDS = 2


class ObjectGoal(Record):
    on: Name | None = None
    size_m: dict[Literal["width", "height", "depth"], Measure] = Field(default_factory=dict)
    tolerance: float = Field(0.1, ge=0, le=0.75)


class ShotGoal(Record):
    """Additional required objects. The staged target and must_see are always included."""

    subjects: list[Name] = Field(default_factory=list, max_length=16)
    min_visible: Unit = 0.6
    min_area: Unit = 0.0005
    whole: StrictBool | None = None
    margin: float = Field(0, ge=0, lt=0.5)


class CheckPlan(Record):
    version: Literal[1] = 1
    formats: list[Aspect] = Field(default_factory=lambda: ["16x9"], min_length=1, max_length=2)
    contact_m: float = Field(0.003, ge=0.00001, le=0.05)
    objects: dict[Name, ObjectGoal] = Field(default_factory=dict, max_length=256)
    shots: dict[Name, ShotGoal] = Field(default_factory=dict, max_length=999)

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.formats)) != len(self.formats):
            raise ValueError("use each aspect once")
        return self


class Rating(Record):
    material: Decision = "pending"
    wear: Decision = "pending"
    scale: Decision = "pending"
    light: Decision = "pending"
    note: str = Field("", max_length=1200)

    @model_validator(mode="after")
    def evidence(self):
        if any(getattr(self, k) != "pending" for k in RUBRIC) and not self.note.strip():
            raise ValueError("describe visible evidence for the judgement in note")
        return self


class Change(Record):
    view: str = Field(min_length=1, max_length=60)
    path: str = Field(min_length=1, max_length=110)
    value: str | float | list[float]


class Feedback(Record):
    version: Literal[1]
    check_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    views: dict[str, Rating] = Field(min_length=1, max_length=1998)
    changes: list[Change] = Field(default_factory=list, max_length=48)
