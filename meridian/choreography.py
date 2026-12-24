"""Compile shared stage directions to existing local paths, GLB cues, lights and camera windows."""

from collections import defaultdict
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .cloth import Fabric, Gust, GustShape
from .skin import ActorSpec, Clip, Cue, Label
from .spec import Circuit, Emitter, Frame, Gain, Key, Name, PathMotion, Record, Switch, Travel


class ShotMark(Record):
    shot: Name
    frame: Frame = 0


class Relative(Record):
    mark: Name
    offset: int = Field(0, ge=-5000000, le=5000000, strict=True)


When = Frame | Name | Relative


class Parts(Record):
    placement: Name
    part: Name
    reverse: bool = False


class Call(Record):
    target: Name = Field(description="An object or an ordered group.")
    at: When = 0
    stagger: Frame = 0


class GustCue(Call, GustShape):
    """A local wind surge or lull for one panel or a row of flags."""


class Action(Call):
    move: Name
    joint: Label | None = Field(None, description="Optional local rotation on top of a GLB pose.")
    repeat: int = Field(1, ge=1, le=255, strict=True)


class Performance(Call, Clip):
    blend: int = Field(0, ge=0, le=480, strict=True)
    phase_step_s: float = Field(0, ge=-3600, le=3600)


class Light(Record):
    circuit: Name
    at: When
    level: Gain
    curve: Literal["step", "linear"] = "step"


class Burst(Emitter):
    """Start and exclusive stop relative to a shared cue."""

    at: When


class Choreography(Record):
    """One clock per set. A mark can be absolute or relative to a named cut."""

    marks: dict[Name, Frame | ShotMark] = Field(default_factory=dict, max_length=512)
    groups: dict[Name, Annotated[list[Name], Field(min_length=1, max_length=512)] | Parts] = Field(
        default_factory=dict, max_length=128
    )
    moves: dict[Name, Annotated[list[Key], Field(min_length=2, max_length=256)]] = Field(
        default_factory=dict, max_length=128
    )
    actions: list[Action] = Field(default_factory=list, max_length=1024)
    gusts: list[GustCue] = Field(default_factory=list, max_length=512, exclude_if=lambda x: not x)
    clips: list[Performance] = Field(default_factory=list, max_length=1024)
    lights: list[Light] = Field(default_factory=list, max_length=2048)
    effects: list[Burst] = Field(default_factory=list, max_length=128)
    title_starts: dict[Name, When] = Field(default_factory=dict, max_length=64)
    cameras: dict[Name, tuple[When, When]] = Field(default_factory=dict, max_length=1000)

    @model_validator(mode="after")
    def paths(self):
        for name, keys in self.moves.items():
            PathMotion(type="path", keys=keys)
            if keys[0].frame != 0:
                raise ValueError(f"{name}: start the reusable move at local frame 0")
        return self


class Schedule:
    """Resolve once at authoring time. Rendering needs no group state or playhead."""

    def __init__(self, directions, shots):
        self.spec = directions
        self.placements = {}
        self.groups = {}
        self.length = 0
        spans = {}
        for name, size in shots:
            spans[name] = self.length, self.length + size
            self.length += size
        self.marks = {}
        for name, mark in directions.marks.items():
            if isinstance(mark, ShotMark):
                if mark.shot not in spans:
                    raise ValueError(f"{name}: unknown shot {mark.shot}")
                start, stop = spans[mark.shot]
                if start + mark.frame >= stop:
                    raise ValueError(f"{name}: frame outside shot {mark.shot}")
                mark = start + mark.frame
            self.marks[name] = self.checked(mark, name)
        self.windows = {}
        for name, (begin, end) in directions.cameras.items():
            if name not in spans:
                raise ValueError(f"unknown camera shot {name}")
            first, stop = spans[name]
            a, b = self.frame(begin), self.frame(end)
            if not first <= a < b < stop:
                raise ValueError(f"{name}: camera travel must fit inside the shot")
            self.windows[name] = Travel(
                start=(a - first) / (stop - first - 1), end=(b - first) / (stop - first - 1)
            )

    def checked(self, frame, name):
        if not 0 <= frame < self.length:
            raise ValueError(f"{name}: frame {frame} outside set of {self.length} frames")
        return frame

    def frame(self, at):
        if isinstance(at, int):
            return self.checked(at, "cue")
        name, offset = (at, 0) if isinstance(at, str) else (at.mark, at.offset)
        if name not in self.marks:
            raise ValueError(f"unknown mark {name}")
        return self.checked(self.marks[name] + offset, name)

    def camera(self, shot, lens):
        if lens is None or shot not in self.windows:
            return lens
        if lens.window:
            raise ValueError(f"{shot}: choose one camera travel window")
        return lens.model_copy(update={"window": self.windows[shot]})

    def titles(self, titles):
        missing = self.spec.title_starts.keys() - {t.id for t in titles}
        if missing:
            raise ValueError(f"unknown title starts {sorted(missing)}")
        result = []
        for t in titles:
            if t.id in self.spec.title_starts:
                if not (t.enter or t.exit):
                    raise ValueError(f"{t.id}: title has no flight to time")
                base = self.frame(self.spec.title_starts[t.id])
                updates = {}
                for side in ("enter", "exit"):
                    if f := getattr(t, side):
                        start = [base + i for i in f.start] if isinstance(f.start, list) else base + f.start
                        updates[side] = f.model_copy(update={"start": start})
                t = t.model_copy(update=updates)
            result.append(t)
        return result

    def effects(self):
        for cue in self.spec.effects:
            data = cue.model_dump(exclude={"at"})
            start = self.frame(cue.at)
            data.update(start=start + cue.start, stop=start + cue.stop)
            yield Emitter.model_validate(data)

    def lights(self, env):
        extra = defaultdict(list)
        for cue in self.spec.lights:
            extra[cue.circuit].append(Switch(frame=self.frame(cue.at), level=cue.level, curve=cue.curve))
        missing = extra.keys() - {c.id for c in env.circuits}
        if missing:
            raise ValueError(f"unknown light circuits {sorted(missing)}")
        circuits = []
        for c in env.circuits:
            keys = sorted([*c.keys, *extra[c.id]], key=lambda k: k.frame)
            members = [name for key in c.objects for name in self.groups.get(key, [key])]
            circuits.append(Circuit(id=c.id, initial=c.initial, objects=members, keys=keys))
        # Two group names could expand to the same emitter on different circuits.
        return type(env).model_validate({**env.model_dump(), "circuits": circuits})

    def cast(self, ids):
        groups = {}
        for name, members in self.spec.groups.items():
            if name in ids:
                raise ValueError(f"{name}: group masks an object")
            if isinstance(members, Parts):
                if members.placement not in self.placements:
                    raise ValueError(f"{name}: unknown placement {members.placement}")
                slots = self.placements[members.placement]
                if members.reverse:
                    slots = reversed(slots)
                members = [prefix + members.part for prefix in slots]
            missing = set(members) - ids.keys()
            if missing or not members or len(members) != len(set(members)):
                raise ValueError(f"{name}: expected distinct existing members, missing {sorted(missing)}")
            groups[name] = members
        return groups

    def objects(self, objects, fixed=()):
        ids = {o.id: o for o in objects}
        if len(ids) != len(objects):
            raise ValueError("duplicate object id after placement")
        self.groups = self.cast(ids)
        paths, clips = defaultdict(list), defaultdict(list)

        def calls(cues):
            for cue in cues:
                start = self.frame(cue.at)
                for i, name in enumerate(self.groups.get(cue.target, [cue.target])):
                    if name not in ids:
                        raise ValueError(f"unknown choreography target {name}")
                    yield cue, ids[name], i, self.checked(start + i * cue.stagger, name)

        gusts = defaultdict(list)
        for cue, obj, _, start in calls(self.spec.gusts):
            if obj.asset != "set.cloth@1":
                raise ValueError(f"{obj.id}: gust needs set.cloth@1")
            self.checked(start + cue.duration - 1, obj.id)
            gusts[obj.id].append(Gust(frame=start, duration=cue.duration, factor=cue.factor))
        for name, events in gusts.items():
            obj = ids[name]
            spec = Fabric.model_validate(obj.params)
            ordered = sorted([*spec.gusts, *events], key=lambda c: c.frame)
            params = dict(obj.params, gusts=[c.model_dump() for c in ordered])
            Fabric.model_validate(params)
            ids[name] = obj.model_copy(update={"params": params})

        for cue, obj, _, start in calls(self.spec.actions):
            if cue.joint is not None and obj.asset != "library.actor@1":
                raise ValueError(f"{obj.id}: joint motion needs library.actor@1")
            if cue.joint is None and (obj.motion or obj.id in fixed):
                raise ValueError(f"{obj.id}: cannot drive an anchored base or replace an existing motion")
            if cue.move not in self.spec.moves:
                raise ValueError(f"{obj.id}: unknown move {cue.move}")
            move = self.spec.moves[cue.move]
            self.checked(start + cue.repeat * move[-1].frame, obj.id)
            pending = paths[obj.id, cue.joint]
            if len(pending) + cue.repeat > 255:
                raise ValueError(f"{obj.id}: too many motion segments")
            for r in range(cue.repeat):
                pending.append((start + r * move[-1].frame, move))

        for cue, obj, i, start in calls(self.spec.clips):
            if obj.asset != "library.actor@1":
                raise ValueError(f"{obj.id}: clip needs library.actor@1")
            if start + cue.blend > self.length:
                raise ValueError(f"{obj.id}: clip transition extends beyond set")
            if len(clips[obj.id]) >= 1024:
                raise ValueError(f"{obj.id}: too many clip cues")
            params = cue.model_dump(include=set(Clip.model_fields))
            params["offset_s"] = cue.offset_s + i * cue.phase_step_s
            clips[obj.id].append(Cue(frame=start, blend=cue.blend, **params))

        turns = defaultdict(dict)
        for (name, joint), pending in paths.items():
            if joint is None:
                ids[name] = ids[name].model_copy(update={"motion": concatenate(name, pending)})
            else:
                turns[name][joint] = concatenate(f"{name}/{joint}", pending).model_dump()
        for name in sorted(clips.keys() | turns.keys()):
            obj = ids[name]
            spec = ActorSpec.model_validate(obj.params)
            cues = sorted([*spec.cues, *clips[name]], key=lambda c: c.frame)
            params = dict(obj.params, cues=[c.model_dump() for c in cues])
            if turns[name]:
                if spec.turns.keys() & turns[name].keys():
                    raise ValueError(f"{name}: cannot replace existing joint motion")
                params["turns"] = {**obj.params.get("turns", {}), **turns[name]}
            ActorSpec.model_validate(params)
            ids[name] = obj.model_copy(update={"params": params})
        return list(ids.values())


def concatenate(name, pending):
    """Hold between cues without drifting. Never hide a reset or teleport at a seam."""
    keys = []
    for start, move in sorted(pending, key=lambda p: p[0]):
        if keys:
            last = keys[-1]
            if start < last.frame:
                raise ValueError(f"{name}: overlapping movements at frame {start}")
            if last.pos != move[0].pos or last.rot != move[0].rot:
                raise ValueError(f"{name}: motion poses do not join at frame {start}")
            if start > last.frame:
                keys.append(Key(frame=start, pos=last.pos, rot=last.rot, curve="linear"))
        else:
            keys.append(move[0].model_copy(update={"frame": start}))
        if len(keys) + len(move) - 1 > 256:
            raise ValueError(f"{name}: path exceeds 256 keys after expansion")
        keys.extend(k.model_copy(update={"frame": start + k.frame}) for k in move[1:])
    return PathMotion(type="path", keys=keys)
