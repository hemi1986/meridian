"""Turn an agent's shot list and reusable location briefs into ordinary studio projects.

This compiler is CPU-only. No application, network, GPU context or text execution is required.
"""

import re
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import Field, TypeAdapter, model_validator

from . import coverage, floorplan
from .director import compose
from .io import checksum, digest, local, read, safe_name, write, write_json, write_yaml
from .production import Cut, Production, Set
from .project import Project
from .quality import spatial
from .spec import Emitter, Frame, Key, Name, PathMotion, Pose, Record, RefId, Scene, Shot
from .venue import Venue, bindings, colors, expand, settle
from .workspace import freeze


class Action(Pose):
    """Reach a local offset from the authored pose. Hold it until the next cue."""

    object: Name
    start: Frame = 0
    end: Frame


class Take(coverage.Intent):
    world: Name
    label: str | None = Field(default=None, min_length=1, max_length=80)
    frames: int = Field(ge=2, le=100000, strict=True)
    note: str = Field(min_length=3, max_length=600)
    refs: list[RefId] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list, max_length=128)
    effects: list[Emitter] = Field(default_factory=list, max_length=128)
    layer: None = None

    @model_validator(mode="after")
    def in_shot(self):
        for e in self.effects:
            if e.stop > self.frames:
                raise ValueError(f"{self.shot}/{e.id}: emission must stop within the shot")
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
    requires: dict[Name, dict[Name, Pose]] = Field(default_factory=dict)
    shots: list[Take] = Field(min_length=1, max_length=999)

    @model_validator(mode="after")
    def valid(self):
        safe_name(self.id)
        for k in self.sets:
            safe_name(k)
        if set(self.sets) != {t.world for t in self.shots}:
            raise ValueError("use all and only declared sets")
        if self.requires.keys() - self.sets.keys():
            raise ValueError("opening pose required for an undeclared set")
        if len({t.shot for t in self.shots}) != len(self.shots):
            raise ValueError("duplicate shot id")
        return self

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
                    local=[i, i + t.frames],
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
                        )
                        for a in t.actions
                    ],
                )
            )
            offsets[t.world] += t.frames
            cursor += t.frames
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
            track = prepare(name, entry["shot"])
            last = track[-1]
            if start < last.frame:
                raise ValueError(f"{name}: overlapping or out-of-order actions on {entry['shot']}")
            if start > last.frame:
                track.append(last.model_copy(update={"frame": start}))
            track.append(Key(frame=end, pos=cue["pos"], rot=cue["rot"]))
    for name, keys in tracks.items():
        if len(keys) == 1:
            keys.append(keys[0].model_copy(update={"frame": schedule[-1]["local"][1] - 1}))
        by_name[name] = by_name[name].model_copy(update={"motion": PathMotion(type="path", keys=keys)})
    closing = {k: Pose(pos=keys[-1].pos, rot=keys[-1].rot) for k, keys in tracks.items()}
    return list(by_name.values()), closing


def preflight(name, folder, board, venue, takes, schedule, tmp, cache, opening):
    objects, groups = expand(venue, folder)
    if len({o.id for o in objects}) != len(objects):
        raise ValueError(f"{name}: duplicate object id after placement")
    roles = bindings(folder, venue, objects, takes)
    animated, closing = animate(objects, schedule, groups, opening)
    shots, intents = [], []
    for t in takes:
        intent = coverage.Intent.model_validate(t.model_dump(include=set(coverage.Intent.model_fields)))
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
    scene = Scene(
        version=1,
        id=name,
        title=board.title,
        fps=board.fps,
        seed=venue.seed,
        environment=venue.environment,
        effects=[
            e.model_copy(update={"start": row["local"][0] + e.start, "stop": row["local"][0] + e.stop})
            for t, row in zip(takes, schedule, strict=True)
            for e in t.effects
        ],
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
    settled, placements, survey = settle(venue, p, groups, opening)
    if groups:
        scene = scene.model_copy(update={"objects": settled})
        write_yaml(p.file, scene)
        del p
        p = Project(tmp / "survey", cache)
    p.compile()
    # Do not let a change to the cut, camera, or action count as a new physical set.
    neutral = {o.id: o.motion for o in objects}
    fixes = {
        o.id: dict(mesh=p.nodes[o.id].key, mount=o.attach, pos=o.pos, rot=o.rot, motion=neutral[o.id])
        for o in settled
    }
    signature = digest("set-1", venue.seed, fixes, venue.floor, venue.environment, p.textures)
    plan = dict(
        signature=signature,
        seed=venue.seed,
        placements=placements,
        state_in=opening,
        state_out=closing,
        floor=venue.floor,
        pixel_to_floor=survey,
        swatches=samples,
        objects=len(settled),
        triangles=sum(len(m.f) for m in p.draws.values()),
        references={
            k: dict(role=r["role"], sha256=r.get("sha256"), use=r["use"]) for k, r in p.refs.items()
        },
    )
    return p, plan, coverage.Brief(version=1, source="brief", takes=intents)


def build_world(name, board, schedule, root, tmp, dest, cache, match, opening):
    path = local(root, board.sets[name])
    venue = Venue.model_validate(read(path))
    takes = [t for t in board.shots if t.world == name]
    rows = [r for r in schedule if r["world"] == name]
    p, plan, brief = preflight(name, path.parent, board, venue, takes, rows, tmp, cache, opening)
    if match is not None and match != plan["signature"]:
        raise ValueError(
            f"{name}: physical set differs from --match. Check placement, assets, light and seed"
        )
    selection = coverage.solve(p, brief, bounds=venue.camera_bounds())
    if not selection["ok"]:
        return dict(ok=False, world=name, **{k: v for k, v in selection.items() if k != "ok"})
    checks = {key: spatial(p, tall) for key, tall in (("16x9", False), ("9x16", True))}
    for key, check in checks.items():
        if not check["ok"] or check["warnings"]:
            return dict(ok=False, world=name, format=key, check=check, message="Spatial check failed")
    diagram = dict(objects=floorplan.outlines(p), paths={}, geometry={}) if dest else {}
    for row, take, decision in zip(rows, selection["takes"], selection["report"], strict=True):
        row["lenses"] = {}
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
                move=take[field], visible_min=quality["visible_min"], screen_mean=quality["screen_mean"]
            )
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


def stage(path, out=None, *, plan_only=False, cache=None, match=None, carry=False):
    if (out is None) != plan_only:
        raise ValueError("choose either --plan-only or --out with a new directory")
    path = Path(path).resolve()
    board = Storyboard.model_validate(read(path))
    timeline = board.timeline()
    previous, openings = {}, {}
    if carry and not match:
        raise ValueError("--carry requires --match stage.json")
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
            previous[key] = value
            if carry:
                if "state_out" not in record:
                    raise ValueError(f"{key}: no state_out for --carry")
                openings[key] = TypeAdapter(dict[Name, Pose]).validate_python(record["state_out"])
        if not previous:
            raise ValueError("no matching set names in --match")
    for name, conditions in board.requires.items():
        for target, expected in conditions.items():
            if openings.get(name, {}).get(target) != expected:
                raise ValueError(
                    f"{name}/{target}: missing or different opening pose. Check --match and --carry"
                )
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
        portrait=True,
        coreslopper=False,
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
            )
            if not result["ok"]:
                return result
            report["sets"][name] = result["plan"]
            diagrams[name] = result["diagram"]
        if plan_only:
            return dict(ok=True, rendered=False, plan=report)
        write_yaml(dest / "production.yaml", production.model_dump(exclude_none=True))
        write_json(dest / "stage.json", report)
        write(dest / "Plan.html", floorplan.page(report, diagrams))
        dest.rename(out)
    return dict(
        ok=True,
        rendered=False,
        folder=out,
        report=out / "stage.json",
        production=out / "production.yaml",
        viewer=out / "Plan.html",
        frames=report["frames"],
        shots=len(timeline),
        sets=list(board.sets),
        matched=report["matched"],
    )
