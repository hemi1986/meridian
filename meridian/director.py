"""Translate selected storyboard beats into deterministic, frame-addressed scene data."""

import math
from typing import Literal

from pydantic import Field, model_validator

from .assembly import Assembly
from .choreography import Choreography, Schedule
from .io import local, read
from .spec import (
    Anchor,
    Camera,
    CameraKey,
    Focus,
    Name,
    Object,
    Record,
    RefId,
    RigidMount,
    Scene,
    ScreenPath,
    Shot,
    Travel,
)
from .titles import Titles, expand_titles, wire_titles


class Move(Record):
    """Spatial intent in the target frame. Radius is the enclosing subject sphere."""

    mode: Literal["hold", "orbit", "approach", "depart", "cross", "crane"] = "orbit"
    target: Anchor
    radius: float = Field(gt=0.001, le=280)
    fill: float = Field(0.65, ge=0.1, le=0.98)
    yaw: float = 24.0
    pitch: float = Field(16, ge=-86, le=86)
    sweep: float = Field(27, ge=-270, le=270)
    roll: float = Field(0, ge=-180, le=180)
    fov: float = Field(39.0, ge=8, le=91)
    travel: float = Field(0.42, ge=0, le=4)
    bias: tuple[float, float, float] = (0.0, 0.0, 0.0)
    iris_mm: float = Field(0.0, ge=0, le=170)
    focus: Focus | None = Field(None, exclude_if=lambda x: x is None)
    screen: ScreenPath | None = Field(None, exclude_if=lambda x: x is None)
    lock_eye_at: float | None = Field(
        None,
        ge=0,
        le=1,
        exclude_if=lambda x: x is None,
        description="Freeze the camera base at this fraction of the shot, keeping its aim on the moving target.",
    )
    window: Travel | None = Field(None, exclude_if=lambda x: x is None)
    fixed_mount: RigidMount | None = Field(None, exclude_if=lambda x: x is None)

    @model_validator(mode="after")
    def check_mount(self):
        if self.fixed_mount is not None:
            self.fixed_mount.check(self.focus, self.lock_eye_at)
        return self


def compose(move, portrait=False):
    """Fit a bounding sphere to the narrow axis. Preserve world scale when changing aspect."""
    fov = move.fov if not portrait else min(82.0, move.fov * 1.35)
    aspect = 9 / 16 if portrait else 16 / 9
    half = math.atan(min(1.0, aspect) * move.fill * math.tan(math.radians(fov) / 2))
    distance = move.radius / math.sin(half)
    keys = []
    steps = max(3, math.ceil(abs(move.sweep) / 18)) if move.mode == "orbit" else 1
    for i in range(steps + 1):
        t = i / steps
        yaw = math.radians(move.yaw + (t - 0.5) * move.sweep * (move.mode == "orbit"))
        pitch = math.radians(move.pitch)
        normal = (math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch))
        right = (math.cos(yaw), 0.0, -math.sin(yaw))
        up = (-math.sin(yaw) * math.sin(pitch), math.cos(pitch), -math.cos(yaw) * math.sin(pitch))
        dolly = {"approach": 1.0 - t, "depart": t}.get(move.mode, 0) * move.travel
        shift = (t - 0.5) * move.travel * move.radius
        eye = tuple(
            move.bias[j]
            + distance * (1 + dolly) * normal[j]
            + (right[j] * (move.mode == "cross") + up[j] * (move.mode == "crane")) * shift
            for j in range(3)
        )
        aim = (0, 0, 0) if move.screen and move.screen.basis == "anchor" else move.bias
        keys.append(CameraKey(t=t, eye=eye, aim=aim, fov=fov, roll=move.roll))
    return Camera(
        eye_on=move.target,
        aim_on=move.target,
        screen=move.screen,
        keys=keys,
        iris_mm=move.iris_mm,
        window=move.window,
        lock_eye_at=move.lock_eye_at,
        fixed_mount=move.fixed_mount,
        focus=move.focus,
    )


class Beat(Record):
    """Minimal new shot. All camera keys are compiled in code."""

    id: Name
    frames: int = Field(ge=2, le=1000000, strict=True)
    note: str = Field(min_length=3)
    auto: Move
    portrait: Move | None = None
    refs: list[RefId] = Field(default_factory=list)
    layer: int | None = Field(None, ge=0)

    def expand(self):
        return Shot(
            id=self.id,
            frames=self.frames,
            note=self.note,
            subject=self.auto.target,
            layer=self.layer,
            camera=compose(self.auto),
            portrait=compose(self.portrait or self.auto, True),
            refs=self.refs,
        )


class Story(Scene):
    """Scene with optional directorial moves instead of explicit camera paths."""

    objects: list[Object] = Field(default_factory=list, max_length=512)
    titles: Titles = Field(default_factory=list, exclude_if=lambda x: not x)
    choreography: Choreography | None = Field(None, exclude_if=lambda x: x is None)
    assembly: Assembly | None = None
    shots: list[Beat | Shot] = Field(default_factory=list, max_length=1000)

    def check_circuit_targets(self):
        # Layout validates the final names of prefabs and split words after expansion.
        if not (self.assembly or self.titles or self.choreography):
            super().check_circuit_targets()

    def expand(self, root=None):
        result = self.model_dump(exclude={"assembly", "titles", "choreography", "objects", "shots"})
        shots = [s.expand() if isinstance(s, Beat) else s for s in self.shots]
        plan = Schedule(self.choreography, [(s.id, s.frames) for s in shots]) if self.choreography else None
        titles = plan.titles(self.titles) if plan else self.titles
        objects = [*self.objects, *expand_titles(titles, root, self.references, self.length)]
        env = wire_titles(self.environment, titles)
        if self.assembly:
            objects.extend(
                self.assembly.instantiate(
                    self.seed, root, 512 - len(objects), cast=plan.placements if plan else None
                )
            )
        if plan:
            objects = plan.objects(objects)
            env = plan.lights(env)
            result["effects"] = [*self.effects, *plan.effects()]
            shots = [
                s.model_copy(
                    update={
                        "camera": plan.camera(s.id, s.camera),
                        "portrait": plan.camera(s.id, s.portrait),
                    }
                )
                for s in shots
            ]
        result.update(environment=env, objects=objects, shots=shots)
        return Layout.model_validate(result)


class Layout(Scene):
    """A CoreSlopper board may supply all shots from its own timing."""

    shots: list[Shot] = Field(default_factory=list, max_length=1000)


class Take(Record):
    shot: Name
    lens: Name | None = None
    auto: Move | None = None
    portrait: Move | None = None
    layer: int | None = Field(None, ge=0)

    @model_validator(mode="after")
    def one_lens(self):
        if (self.lens is None) == (self.auto is None):
            raise ValueError("supply exactly one of lens or auto")
        return self


class Direction(Record):
    version: Literal[1]
    timing: Literal["stretch", "absolute"] = "stretch"
    takes: list[Take] = Field(min_length=1, max_length=1000)


def map_frame(value, source, target):
    """Piecewise fit all keyframes to cut boundaries, preserving a continuous clock."""
    left = right = 0
    for a, b in zip(source, target, strict=True):
        if value < left + a.frames:
            return right + min(b.frames - 1, math.floor(((value - left) * b.frames / a.frames) + 0.5))
        left += a.frames
        right += b.frames
    return right + value - left


def direct(root, layout, direction):
    from .coreslopper import Board

    board = Board(root, layout.fps)
    d = Direction.model_validate(direction)
    out = layout.model_dump()
    authored = {s.id: s for s in layout.shots}
    shots = []
    previous = -1
    for take in d.takes:
        a, b = board.span(take.shot)
        if a < previous:
            raise ValueError(f"{take.shot} takes must follow storyboard order")
        previous = b
        row = dict(id=take.shot, frames=b - a, note=board.shots[take.shot]["description"], layer=take.layer)
        if take.auto:
            spec = Shot(
                **row,
                camera=compose(take.auto),
                portrait=compose(take.portrait or take.auto, True),
                subject=take.auto.target,
            )
        else:
            if take.lens not in authored:
                raise ValueError(f"unknown lens {take.lens}")
            spec = authored[take.lens].model_copy(update=row)
            if take.portrait:
                spec.portrait = compose(take.portrait, True)
        shots.append(spec)
    out["shots"] = [s.model_dump() for s in shots]
    if d.timing == "stretch":
        if len(layout.shots) != len(shots):
            raise ValueError("stretch needs one take per source cut, use absolute for a new timeline")

        def retime(i):
            return map_frame(i, layout.shots, shots)

        for emitter in out.get("effects", []):
            emitter["start"] = retime(emitter["start"])
            emitter["stop"] = max(emitter["start"] + 1, retime(emitter["stop"]))
        for circuit in out["environment"].get("circuits", []):
            for key in circuit["keys"]:
                key["frame"] = retime(key["frame"])
        for obj in out["objects"]:
            m = obj["motion"]
            if m and m["type"] == "dock":
                for event in ("start", "align", "final", "contact", "locked"):
                    m[event] = retime(m[event])
            if m and m["type"] == "path":
                for key in m["keys"]:
                    key["frame"] = retime(key["frame"])
            if obj["asset"] == "library.plate@1":
                obj["params"]["start"] = retime(obj["params"].get("start", 0))
            if obj["asset"] in ("set.crowd@1", "library.actor@1"):
                acting = (
                    obj["params"]
                    if obj["asset"] == "set.crowd@1"
                    else obj["params"].get("performance") or {}
                )
                for cue in acting.get("advances", []):
                    start = retime(cue["frame"])
                    cue["duration"] = max(4, retime(cue["frame"] + cue.get("duration", 22)) - start)
                    cue["stagger"] = max(0, retime(cue["frame"] + cue.get("stagger", 5)) - start)
                    cue["frame"] = start
                for walk in acting.get("walks", []):
                    start = retime(walk["frame"])
                    walk["duration"] = max(4, retime(walk["frame"] + walk["duration"]) - start)
                    walk["frame"] = start
                if grip := acting.get("reach"):
                    for event in ("start", "grip", "release", "end"):
                        if grip.get(event) is not None:
                            grip[event] = retime(grip[event])
            if obj["asset"] == "set.cloth@1":
                for gust in obj["params"].get("gusts", []):
                    start = retime(gust["frame"])
                    gust["duration"] = max(2, retime(gust["frame"] + gust["duration"]) - start)
                    gust["frame"] = start
            if obj["asset"] == "library.actor@1":
                for turn in obj["params"].get("turns", {}).values():
                    for key in turn["keys"]:
                        key["frame"] = retime(key["frame"])
                for expression in obj["params"].get("expressions", []):
                    for key in expression["keys"]:
                        key["frame"] = retime(key["frame"])
                for cue in obj["params"].get("cues", []):
                    start = cue["frame"]
                    cue["frame"] = retime(start)
                    if cue.get("blend"):
                        cue["blend"] = retime(start + cue["blend"]) - cue["frame"]
    scene = Scene.model_validate(out)
    board.plan(scene)
    return scene


def read_layout(root, file):
    doc = read(file)
    if not isinstance(doc, dict):
        raise ValueError("expected a scene mapping")
    studies = local(root, "studio/studies.json")
    if file.name == "scene.yaml" and studies.exists():
        roles = read(studies)
        if not isinstance(roles, dict):
            raise ValueError("expected study roles keyed by ID")
        explicit = doc.setdefault("references", {})
        for k, r in roles.items():
            if k in explicit and explicit[k] != r:
                raise ValueError(f"{k} has conflicting role definitions")
            explicit.setdefault(k, r)
    return Story.model_validate(doc).expand(root)


def load(root, file):
    layout = read_layout(root, file)
    path = local(root, "studio/direct.yaml")
    if file.name == "scene.yaml" and path.exists():
        return direct(root, layout, read(path))
    return Scene.model_validate(layout.model_dump())


def suggest(project, board):
    """Only align slots. Picking semantic geometry or a new lens belongs to the director."""
    from .coreslopper import is_plate

    slots = []
    for name, row in board.shots.items():
        footage = (
            [None]
            if row["source"] == "footage" or is_plate(row)
            else (
                [i for i, x in enumerate(row.get("layers", [])) if x.get("type") == "footage"]
                if row["source"] == "mixed"
                else []
            )
        )
        for layer in footage:
            a, b = board.span(name)
            plate = row["motion"].get("local", {}) if is_plate(row) else {}
            link = (
                plate.get("clip")
                if is_plate(row)
                else (row if layer is None else row["layers"][layer]).get("asset")
            )
            slots.append(
                dict(
                    shot=name,
                    layer=layer,
                    board_range=[a, b],
                    frames=b - a,
                    description=row["description"],
                    source="MeridianPlate" if is_plate(row) else row["source"],
                    asset=link,
                    portrait=plate.get("portrait"),
                )
            )
    lenses = [s.id for s in project.scene.shots] if project is not None else []
    proposal = None
    if lenses and len(slots) == len(lenses):
        proposal = Direction(
            version=1, takes=[Take(shot=r["shot"], layer=r["layer"], lens=k) for r, k in zip(slots, lenses)]
        ).model_dump(exclude_none=True)
    return dict(
        fps=board.fps,
        format=board.master,
        slots=slots,
        available_lenses=lenses,
        proposal=proposal,
        action="Review shot semantics, then write studio/direct.yaml. Use auto for a new lens.",
    )
