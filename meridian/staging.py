"""Turn an agent's shot list and reusable location briefs into ordinary studio projects.

This compiler is CPU-only. No application, network, GPU context or text execution is required.
"""

import re
import shutil
import tempfile
from bisect import bisect_right
from pathlib import Path
from typing import Literal

from pydantic import Field, TypeAdapter, model_validator

from . import coverage, floorplan, image_span
from .camera_match import compare_tracks, load_cameras, mount_record
from .detail import detail_objects, detail_report
from .director import Move, compose
from .dressing import dress
from .io import checksum, digest, local, read, safe_name, write, write_json, write_yaml
from .mirror import Reflector
from .passage import PassageSpec
from .production import Cut, Production, Set, _audio
from .project import Project
from .quality import spatial
from .spec import (
    Circuit,
    Emitter,
    Frame,
    Gain,
    Key,
    Name,
    PathCurve,
    PathMotion,
    Pose,
    Record,
    RefId,
    Scene,
    Shot,
    Switch,
    WeatherSeconds,
)
from .venue import Venue, bindings, colors, expand, settle
from .workspace import freeze


class Action(Pose):
    """Reach a local offset from the authored pose. Hold it until the next cue."""

    object: Name
    start: Frame = 0
    end: Frame
    curve: PathCurve = "pchip"
    passage: PassageSpec | None = None


class FilmAction(Action):
    """Absolute edit frames, allowed to span consecutive takes in the same world."""

    world: Name


def schedule_actions(edit, actions):
    """Map both scored and frame-authored moves onto the same continuous local set clock."""
    boundaries = [row["film"][0] for row in edit]
    prior = {}
    events = []
    for move in sorted(actions, key=lambda a: a.start):
        a, b = move.start, move.end
        key = (move.world, move.object)
        if not prior.get(key, 0) <= a < b < edit[-1]["film"][1]:
            raise ValueError(f"{move.object}: overlapping, empty or out-of-range motion")
        i, j = bisect_right(boundaries, a) - 1, bisect_right(boundaries, b) - 1
        if any(row["world"] != move.world for row in edit[i : j + 1]):
            raise ValueError(f"{move.object}: action crosses an inactive set")
        shift = edit[i]["local"][0] - boundaries[i]
        event = dict(
            object=move.object,
            film=[a, b],
            local=[a + shift, b + shift],
            pos=move.pos,
            rot=move.rot,
            curve=move.curve,
        )
        if move.passage:
            event["passage"] = move.passage.model_dump(exclude_none=True)
        edit[i]["actions"].append(event)
        events.append(dict(world=move.world, **event))
        prior[key] = b
    for row in edit:
        row["actions"].sort(key=lambda q: q["local"][0])
    return events


class Cue(Switch):
    """An event timed relative to the beginning of a shot."""

    circuit: Name


class Take(coverage.Intent):
    world: Name
    label: str | None = Field(default=None, min_length=1, max_length=80)
    frames: int = Field(ge=2, le=100000, strict=True)
    note: str = Field(min_length=3, max_length=600)
    refs: list[RefId] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list, max_length=128)
    effects: list[Emitter] = Field(default_factory=list, max_length=128)
    reflector: Reflector | None = None
    switches: list[Cue] = Field(default_factory=list, max_length=1024)
    layer: None = None

    @model_validator(mode="after")
    def in_shot(self):
        for framing in (self, self.portrait):
            if framing and framing.span:
                framing.span.index(self.frames)
        for e in self.effects:
            if e.stop > self.frames:
                raise ValueError(f"{self.shot}/{e.id}: emission must stop within the shot")
        for s in self.switches:
            if s.frame >= self.frames:
                raise ValueError(f"{self.shot}/{s.circuit}: switch outside shot")
        for action in self.actions:
            if not action.start < action.end < self.frames:
                raise ValueError(f"{self.shot}/{action.object}: need 0 <= start < end < frames")
        return self


class Storyboard(Record):
    version: Literal[1]
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,47}$")
    title: str = Field(min_length=1, max_length=120)
    fps: int = Field(24, ge=1, le=120, strict=True)
    sets: dict[Name, str] = Field(min_length=1, max_length=128)
    deliver_portrait: bool = True
    audio: str | None = None
    brief: str | None = None
    omit_studies: dict[RefId, str] = Field(default_factory=dict)
    initial: dict[Name, dict[Name, Pose]] = Field(default_factory=dict)
    actions: list[FilmAction] = Field(default_factory=list, max_length=1024)
    requires: dict[Name, dict[Name, Pose]] = Field(default_factory=dict)
    requires_lights: dict[Name, dict[Name, Gain]] = Field(default_factory=dict)
    rain_after: dict[Name, WeatherSeconds] = Field(
        default_factory=dict,
        exclude_if=lambda x: not x,
        description="Continue prior local rain clock per set, plus gap in seconds. Requires --match and --carry.",
    )
    shots: list[Take] = Field(min_length=1, max_length=999)

    @model_validator(mode="after")
    def valid(self):
        safe_name(self.id)
        for k in self.sets:
            safe_name(k)
        if self.omit_studies and (
            not self.brief or any(len(x.strip()) < 4 for x in self.omit_studies.values())
        ):
            raise ValueError("omit_studies needs a brief and a reason per image")
        if set(self.sets) != {t.world for t in self.shots}:
            raise ValueError("use all and only declared sets")
        if (self.initial.keys() | self.requires.keys() | self.requires_lights.keys()) - self.sets.keys():
            raise ValueError("opening pose required for an undeclared set")
        if self.rain_after.keys() - self.sets.keys():
            raise ValueError("rain_after requires a declared set")
        if len({t.shot for t in self.shots}) != len(self.shots):
            raise ValueError("duplicate shot id")
        return self

    @property
    def length(self):
        return sum(t.frames for t in self.shots)

    def timeline(self):
        offsets = dict.fromkeys(self.sets, 0)
        edit = []
        cursor = 0
        for index, t in enumerate(self.shots, 1):
            i = offsets[t.world]
            edit.append(
                dict(
                    cut_id=f"shot-{index:03}",
                    world=t.world,
                    shot=t.shot,
                    label=t.label or t.shot,
                    target=t.target,
                    note=t.note,
                    must_see=t.must_see,
                    include=t.include,
                    safe_margin=t.safe_margin,
                    min_transmission=t.min_transmission,
                    front_deg=t.front_deg,
                    film=[cursor, cursor + t.frames],
                    **({"focus": t.focus.model_dump(exclude_none=True)} if t.focus else {}),
                    **({"reflector": t.reflector.model_dump(exclude_unset=True)} if t.reflector else {}),
                    local=[i, i + t.frames],
                    switches=[
                        dict(
                            circuit=s.circuit,
                            level=s.level,
                            curve=s.curve,
                            local=i + s.frame,
                            film=cursor + s.frame,
                        )
                        for s in t.switches
                    ],
                    effects=[
                        dict(
                            id=e.id,
                            kind=e.kind,
                            attach=e.attach,
                            film=[cursor + e.start, cursor + e.stop],
                            local=[i + e.start, i + e.stop],
                        )
                        for e in t.effects
                    ],
                    actions=[
                        dict(
                            object=a.object,
                            film=[cursor + a.start, cursor + a.end],
                            local=[i + a.start, i + a.end],
                            pos=a.pos,
                            rot=a.rot,
                            curve=a.curve,
                            **({"passage": a.passage.model_dump(exclude_none=True)} if a.passage else {}),
                        )
                        for a in t.actions
                    ],
                )
            )
            offsets[t.world] += t.frames
            cursor += t.frames
        if self.actions:
            schedule_actions(edit, self.actions)
        return edit


def animate(objects, schedule, groups, opening):
    by_name = {o.id: o for o in objects}
    bases = {group.name for group in groups}
    tracks = {}

    def prepare(name, origin):
        if name not in by_name:
            raise ValueError(f"{origin}: unknown action target {name}")
        if name in bases:
            raise ValueError(f"{name}: automatic bases stay anchored. Drive a mounted part instead")
        if by_name[name].motion:
            raise ValueError(f"{name}: choose either set motion or storyboard actions")
        if name not in tracks:
            tracks[name] = [Key(frame=0, **opening.get(name, Pose()).model_dump())]
        return tracks[name]

    for name in opening:
        prepare(name, "--carry")
    for entry in schedule:
        for cue in entry["actions"]:
            name = cue["object"]
            start, end = cue["local"]
            if cue.get("passage"):
                for obstacle in cue["passage"]["against"]:
                    if obstacle == name or obstacle not in by_name:
                        raise ValueError(f"{name}: unknown obstacle or self in passage: {obstacle}")
            track = prepare(name, entry["shot"])
            last = track[-1]
            if start < last.frame:
                raise ValueError(f"{name}: overlapping or out-of-order actions on {entry['shot']}")
            if start > last.frame:
                track.append(Key(frame=start, pos=last.pos, rot=last.rot))
            track.append(Key(frame=end, pos=cue["pos"], rot=cue["rot"], curve=cue.get("curve", "pchip")))
    for name, keys in tracks.items():
        if len(keys) == 1:
            keys.append(keys[0].model_copy(update={"frame": schedule[-1]["local"][1] - 1}))
        by_name[name] = by_name[name].model_copy(update={"motion": PathMotion(type="path", keys=keys)})
    # A reusable vehicle can be photographed without a drive cue. Its axles
    # then stay at their rest pose. Keep the recipe in the physical signature
    # so a later board can move the same vehicle and recover the drive.
    for obj in objects:
        if obj.motion and obj.motion.type == "axle" and obj.attach:
            parent = by_name.get(obj.attach.partition(":")[0])
            if parent and parent.motion is None:
                by_name[obj.id] = obj.model_copy(update={"motion": None})
    closing = {k: Pose(pos=keys[-1].pos, rot=keys[-1].rot) for k, keys in tracks.items()}
    return list(by_name.values()), closing


def electrify(env, schedule, inherited):
    """Convert shot cues into continuous set-local tracks. Preserve state while off camera."""
    tracks = {c.id: [] for c in env.circuits}
    if inherited is not None and inherited.keys() != tracks.keys():
        raise ValueError("circuit IDs in --carry do not match this set")
    levels = {c.id: c.initial for c in env.circuits} if inherited is None else inherited.copy()
    for row in schedule:
        start = row["local"][0]
        for cue in sorted(row["switches"], key=lambda item: item["local"]):
            key = cue["circuit"]
            if key not in tracks:
                raise ValueError(f"{row['shot']}: unknown circuit {key}")
            keys = tracks[key]
            if cue["curve"] == "linear" and cue["local"] > start and (not keys or keys[-1].frame < start):
                # A fade in a later take must not begin in an earlier take.
                keys.append(Switch(frame=start, level=levels[key]))
            keys.append(
                Switch(
                    frame=cue["local"],
                    level=cue["level"],
                    curve=cue["curve"] if cue["local"] > start else "step",
                )
            )
            levels[key] = cue["level"]
    circuits = [
        Circuit(
            id=c.id,
            objects=c.objects,
            initial=inherited[c.id] if inherited is not None else c.initial,
            keys=tracks[c.id],
        )
        for c in env.circuits
    ]
    return env.model_copy(update={"circuits": circuits})


def preflight(name, folder, board, venue, takes, schedule, tmp, cache, opening, inherited, rain_start=None):
    from .choreography import Schedule

    cues = Schedule(venue.choreography, [(t.shot, t.frames) for t in takes]) if venue.choreography else None
    objects, groups = expand(venue, folder, length=schedule[-1]["local"][1], plan=cues)
    if len({o.id for o in objects}) != len(objects):
        raise ValueError(f"{name}: duplicate object id after placement")
    roles = bindings(folder, venue, objects, takes)
    animated, closing = animate(objects, schedule, groups, opening)
    shots, intents = [], []
    for t in takes:
        if t.reflector and not any(o.id == t.reflector.receiver for o in objects):
            raise ValueError(f"{t.shot}: unknown reflection receiver {t.reflector.receiver}")
        intent = coverage.Intent.model_validate(t.model_dump(include=set(coverage.Intent.model_fields)))
        if cues:
            intent = cues.camera(t.shot, intent)
        intents.append(intent)
        shots.append(
            Shot(
                id=t.shot,
                frames=t.frames,
                note=t.note,
                refs=t.refs,
                subject=t.target,
                camera=compose(intent.motion()),
            )
        )
    from .titles import wire_titles

    env = electrify(wire_titles(venue.environment, venue.titles), schedule, inherited)
    if cues:
        env = cues.lights(env)
    if rain_start is not None:
        if not env.rain:
            raise ValueError(f"{name}: rain_after requires a rain volume")
        # The clock is an opening state. Keep the original venue in the set signature.
        env = env.model_copy(update={"rain": env.rain.model_copy(update={"offset_s": rain_start})})
    scene = Scene(
        version=1,
        id=name,
        title=board.title,
        fps=board.fps,
        seed=venue.seed,
        environment=env,
        effects=[
            e.model_copy(update={"start": row["local"][0] + e.start, "stop": row["local"][0] + e.stop})
            for t, row in zip(takes, schedule, strict=True)
            for e in t.effects
        ]
        + (list(cues.effects()) if cues else []),
        objects=animated,
        references=roles,
        shots=shots,
    )
    p = coverage.stage(folder, scene, tmp / "survey", cache)
    colored, samples = colors(venue, p)
    if samples:
        scene = scene.model_copy(update={"objects": colored})
        write_yaml(p.file, scene)
        del p
        p = Project(tmp / "survey", cache)

    def fit(project, locked=None):
        aligned, placements, survey = settle(venue, project, groups, opening, locked=locked)
        final, dressing = dress(venue, project, aligned, groups, opening, locked=locked)
        return final, placements, survey, dressing

    changes = {}
    source_error = None
    if venue.detail:
        parts, changes = detail_objects(p, venue.detail)
    if changes:
        try:
            prior = fit(p)[0] if groups else p.scene.objects
            nominal = {o.id: o for o in prior}
        except ValueError as exc:
            if venue.detail.lock_layout:
                raise
            # A tighter replacement may fit even if the rough stock doesn't.
            # There is no valid first layout to measure displacement against.
            source_error = str(exc)
            nominal = None
        scene = scene.model_copy(update={"objects": parts})
        write_yaml(p.file, scene)
        del p
        p = Project(tmp / "survey", cache)
        lock = nominal if venue.detail.lock_layout else None
        try:
            settled, placements, survey, dressing = fit(p, lock)
        except ValueError as exc:
            if lock is None:
                raise
            raise ValueError(
                f"{name}: locked detail pass failed. Check placement or allow a refit with detail.lock_layout=false. {exc}"
            ) from exc
    else:
        settled, placements, survey, dressing = fit(p)
        if venue.detail:
            nominal = {o.id: o for o in settled}
    if venue.dressing:
        from .decor_layout import layout

        accents, decor = layout(venue, p, settled, placements, dressing)
        settled = list(settled)
        if accents:
            if len(settled) >= 512:
                raise ValueError("leave one object slot for automatic dressing")
            settled.append(accents)
        # Only treat the procedural shell and the stock furnishings. Keep
        # sourced models and distant scenery on their authored materials.
        settled = [
            o.model_copy(update={"soil": venue.dressing.soil})
            if o.asset.startswith(("room.", "set.")) and o.soil is None
            else o
            for o in settled
        ]
    if groups or venue.dressing:
        scene = scene.model_copy(update={"objects": settled})
        write_yaml(p.file, scene)
        del p
        p = Project(tmp / "survey", cache)
    p.compile()
    from .lamp_placement import verify

    verify(p, dressing)
    # Do not let a change to the cut, camera, or action count as a new physical set.
    neutral = {o.id: o.motion for o in objects}
    fixes = {
        o.id: dict(mesh=p.nodes[o.id].key, mount=o.attach, pos=o.pos, rot=o.rot, motion=neutral.get(o.id))
        for o in settled
    }
    signature = digest("set-1", venue.seed, fixes, venue.floor, venue.environment, p.textures)
    if venue.visible_flashes:
        signature = digest(signature, venue.visible_flashes)
    plan = dict(
        signature=signature,
        seed=venue.seed,
        placements=placements,
        surfaces=dressing,
        **({"dressing": decor} if venue.dressing else {}),
        state_in=opening,
        state_out=closing,
        lights_in={c.id: c.initial for c in scene.environment.circuits},
        emitters={c.id: c.objects for c in scene.environment.circuits},
        lights_out=scene.environment.levels(scene.length - 1),
        floor=venue.floor,
        pixel_to_floor=survey,
        swatches=samples,
        objects=len(settled),
        triangles=sum(len(m.f) for m in p.draws.values()),
        references={
            k: dict(
                role=r["role"],
                sha256=r.get("sha256"),
                use=r["use"],
                objects=[o.id for o in settled if k in o.refs],
                shots=[s.id for s in p.scene.shots if k in s.refs],
                survey=bool(venue.floor and venue.floor.survey and venue.floor.survey.source == k)
                or any(t.survey and t.survey.source == k for t in venue.surfaces.values()),
            )
            for k, r in p.refs.items()
        },
    )
    if venue.detail:
        plan["detail"] = detail_report(p, venue.detail, changes, nominal)
        if source_error:
            plan["detail"]["source_layout_error"] = source_error
    if cues:
        plan["marks"] = cues.marks
    if env.rain:
        plan["rain_in_s"] = env.rain.offset_s
        plan["rain_out_s"] = env.rain.offset_s + scene.length / scene.fps
    return p, plan, coverage.Brief(version=1, source="brief", takes=intents)


def build_world(
    name,
    board,
    schedule,
    root,
    tmp,
    dest,
    cache,
    match,
    opening,
    inherited,
    rain_start=None,
    *,
    fixed=None,
    adviser=None,
):
    path = local(root, board.sets[name])
    venue = Venue.model_validate(read(path))
    takes = [t for t in board.shots if t.world == name]
    rows = [r for r in schedule if r["world"] == name]
    p, plan, brief = preflight(
        name, path.parent, board, venue, takes, rows, tmp, cache, opening, inherited, rain_start
    )
    frozen = None
    if venue.visible_flashes and match is not None:
        from .skyline import locked

        frozen = locked(venue.visible_flashes, match)
    if not venue.visible_flashes and match is not None and match["signature"] != plan["signature"]:
        raise ValueError(
            f"{name}: physical set differs from --match. Check placement, assets, light and seed"
        )
    if adviser is not None:
        adviser.bind(venue, plan, brief)
    selection = coverage.solve(p, brief, bounds=venue.camera_bounds(), fixed=fixed, adviser=adviser)
    if not selection["ok"]:
        return dict(ok=False, world=name, **{k: v for k, v in selection.items() if k != "ok"})
    if venue.visible_flashes:
        from .skyline import directions, place

        plan["lightning"] = place(p, venue.visible_flashes, frozen=frozen)
        plan["signature"] = digest(plan["signature"], directions(plan["lightning"]))
        if match is not None and match["signature"] != plan["signature"]:
            raise ValueError(f"{name}: physical set differs from --match. Check placement, light and sky")
    checks = {key: spatial(p, tall) for key, tall in (("16x9", False), ("9x16", True))}
    for key, check in checks.items():
        if not check["ok"] or check["warnings"]:
            return dict(ok=False, world=name, format=key, check=check, message="Spatial check failed")
    if fixed is not None:
        compare_tracks(name, checks, fixed)
    diagram = dict(objects=floorplan.outlines(p), paths={}, geometry={}) if dest else {}
    for row, take, decision, requested in zip(
        rows, selection["takes"], selection["report"], brief.takes, strict=True
    ):
        row["lenses"] = {}
        matrices = p.rig.matrices(row["local"][0])
        paths = {}
        if dest:
            diagram["paths"][row["shot"]] = paths
        for aspect, field, view, index in (
            ("16x9", "auto", "landscape", 0),
            ("9x16", "portrait", "portrait", 1),
        ):
            rank = decision["selected"][index]
            quality = decision[view]["ranked"][rank]
            row["lenses"][aspect] = dict(
                move=take[field],
                visible_min=quality["visible_min"],
                screen_mean=quality["screen_mean"],
                mount=mount_record(p.rig, matrices, Move.model_validate(take[field])),
            )
            tall = aspect == "9x16"
            # With --cameras-from the selected lens may be older than the request.
            framing = requested.framing(tall)
            if tall and framing.must_see != row["must_see"]:
                row["portrait_must_see"] = framing.must_see
            if tall and framing.safe_margin != row["safe_margin"]:
                row["portrait_safe_margin"] = framing.safe_margin
            screen = framing.screen or p.rig.lenses[row["shot"], tall].data.screen
            if screen:
                row["lenses"][aspect]["composition"] = floorplan.composition(p, row, tall, screen)
            if framing.span:
                row["lenses"][aspect]["span"] = image_span.verify(p.rig, row, tall, framing.span)
                if trials := decision[view].get("lens_trials"):
                    row["lenses"][aspect]["span"]["lens_trials"] = trials
            if dest:
                paths[aspect] = floorplan.view(p, row, aspect == "9x16")
        floorplan.landmarks(p, row)
        if dest:
            floorplan.diagram(p, row, paths, diagram["geometry"])
    plan["source"] = p.identity
    plan["checks"] = checks
    if dest is not None:
        freeze(p, dest)
        write_json(dest / "coverage.json", dict(version=1, scene=p.identity, decisions=selection["report"]))
        write_yaml(dest / "takes.yaml", dict(version=1, timing="absolute", takes=selection["takes"]))
        snap = read(dest / "snapshot.json")
        for extra in ("coverage.json", "takes.yaml"):
            snap["files"][extra] = checksum(dest / extra)
        write_json(dest / "snapshot.json", snap)
    return dict(ok=True, plan=plan, diagram=diagram)


def stage(
    path,
    out=None,
    *,
    plan_only=False,
    cache=None,
    match=None,
    carry=False,
    cameras_from=None,
    lock_mounts=False,
    adviser=None,
):
    if (out is None) != plan_only:
        raise ValueError("choose either --plan-only or --out with a new directory")
    path = Path(path).resolve()
    document = read(path)
    music = track = None
    if isinstance(document, dict) and "music" in document:
        from .score import Score

        board, timeline, music, track = Score.model_validate(document).resolve(path.parent)
    else:
        board = Storyboard.model_validate(document)
        timeline = board.timeline()
    fixed, camera_source = {}, None
    if lock_mounts and cameras_from is None:
        raise ValueError("--lock-mounts requires --cameras-from")
    if cameras_from is not None:
        fixed, camera_source = load_cameras(cameras_from, board, timeline, lock_mounts=lock_mounts)
    audio_hash = music.get("audio_sha256") if music else None
    if board.audio:
        track = local(path.parent, board.audio)
        if track.suffix.lower() != ".wav":
            raise ValueError("audio must be a local PCM WAV")
        audio_hash = _audio(track, board)
    briefing = None
    if board.brief:
        from .briefing import load_brief

        briefing = load_brief(local(path.parent, board.brief))
        briefing.sync(board.fps, [s["film"] for s in timeline])
    previous, openings, lights, weather = {}, {}, {}, {}
    if carry and not match:
        raise ValueError("--carry requires --match stage.json")
    if board.rain_after and not carry:
        raise ValueError("rain_after requires --match and --carry")
    if match:
        ledger = read(Path(match))
        if (
            not isinstance(ledger, dict)
            or ledger.get("version") != 1
            or not isinstance(ledger.get("sets"), dict)
        ):
            raise ValueError("--match needs a stage.json from a previous build")
        for key in board.sets.keys() & ledger["sets"].keys():
            record = ledger["sets"][key]
            value = record.get("signature") if isinstance(record, dict) else None
            if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
                raise ValueError(f"{key}: invalid set signature in --match")
            previous[key] = record
            if carry:
                if "state_out" not in record:
                    raise ValueError(f"{key}: no state_out for --carry")
                openings[key] = TypeAdapter(dict[Name, Pose]).validate_python(record["state_out"])
                lights[key] = TypeAdapter(dict[Name, Gain]).validate_python(record.get("lights_out", {}))
                if key in board.rain_after:
                    if "rain_out_s" not in record:
                        raise ValueError(
                            f"{key}: rain_after requires rain_out_s in the previous stage.json"
                        )
                    seconds = TypeAdapter(WeatherSeconds)
                    end = seconds.validate_python(record["rain_out_s"])
                    weather[key] = seconds.validate_python(end + board.rain_after[key])
        if not previous:
            raise ValueError("no matching set names in --match")
    if board.rain_after.keys() - weather.keys():
        raise ValueError("rain_after requires a matching set with rain_out_s")
    for name, conditions in board.requires_lights.items():
        for key, level in conditions.items():
            if lights.get(name, {}).get(key) != level:
                raise ValueError(
                    f"{name}/{key}: missing or different initial brightness. Check --match and --carry"
                )
    for name, conditions in board.requires.items():
        for target, expected in conditions.items():
            if openings.get(name, {}).get(target) != expected:
                raise ValueError(
                    f"{name}/{target}: missing or different opening pose. Check --match and --carry"
                )
    # Check requires before initial so authored poses cannot forge a carry from a previous film.
    for name, conditions in board.initial.items():
        prior = openings.setdefault(name, {})
        for target, pose in conditions.items():
            if target in prior and pose != prior[target]:
                raise ValueError(f"{name}/{target}: initial pose conflicts with --carry")
            prior[target] = pose
    cache = Path(cache).resolve() if cache else None
    if out is not None:
        out = Path(out).resolve()
        if out.exists() or (cache and cache.is_relative_to(out)):
            raise ValueError("use a new output directory separate from the cache")
        out.parent.mkdir(parents=True, exist_ok=True)
    production = Production(
        version=1,
        id=board.id,
        title=board.title,
        portrait=board.deliver_portrait,
        coreslopper=False,
        audio=("music.wav" if music else "audio.wav") if track else None,
        sets={k: Set(project=f"sets/{k}") for k in board.sets},
        edit=[Cut(world=t.world, shot=t.shot, label=t.label) for t in board.shots],
    )
    report = dict(
        version=1,
        id=board.id,
        title=board.title,
        fps=board.fps,
        frames=timeline[-1]["film"][1],
        sets={},
        shots=timeline,
        matched=sorted(previous),
    )
    if camera_source:
        report["cameras_from_sha256"] = camera_source
        if lock_mounts:
            report["locked_mounts"] = sum(
                camera.move.fixed_mount is not None
                for pairs in fixed.values()
                for pair in pairs.values()
                for camera in pair
            )
    if music:
        report["music"] = music
    if track:
        report["audio_sha256"] = audio_hash
    with tempfile.TemporaryDirectory(prefix=".stage-", dir=out.parent if out else None) as temp:
        tmp = Path(temp).resolve()
        dest = tmp / "bundle"
        diagrams = {}
        for name in board.sets:
            result = build_world(
                name,
                board,
                timeline,
                path.parent,
                tmp / "build" / name,
                None if plan_only else dest / "sets" / name,
                cache or tmp / "cache",
                previous.get(name),
                openings.get(name, {}),
                lights.get(name),
                weather.get(name),
                fixed=fixed.get(name),
                adviser=adviser,
            )
            if not result["ok"]:
                return result
            report["sets"][name] = result["plan"]
            diagrams[name] = result["diagram"]
        if briefing:
            used = {}
            for info in report["sets"].values():
                for key, study in info["references"].items():
                    if study["shots"] or study["objects"] or study["survey"]:
                        if used.setdefault(key, study["sha256"]) != study["sha256"]:
                            raise ValueError(f"{key}: inconsistent studies across sets")
            report["brief"] = briefing.assignments(used, board.omit_studies)
        from .checklist import propose

        proposal, report["checklist"] = propose(report)
        if plan_only:
            return dict(ok=True, rendered=False, plan=report)
        if proposal:
            write_yaml(dest / "checklist.yaml", proposal)
        if track:
            shutil.copyfile(track, dest / production.audio)
            if checksum(dest / production.audio) != audio_hash:
                raise ValueError("audio changed while staging")
        write_yaml(dest / "production.yaml", production.model_dump(exclude_none=True))
        write_json(dest / "stage.json", report)
        write(dest / "Plan.html", floorplan.page(report, diagrams))
        dest.rename(out)
    return dict(
        ok=True,
        rendered=False,
        folder=out,
        report=out / "stage.json",
        checklist=out / "checklist.yaml" if proposal else None,
        production=out / "production.yaml",
        viewer=out / "Plan.html",
        frames=report["frames"],
        shots=len(timeline),
        sets=list(board.sets),
        matched=report["matched"],
        **({"cameras_from_sha256": camera_source} if camera_source else {}),
        **({"locked_mounts": report["locked_mounts"]} if lock_mounts else {}),
    )
