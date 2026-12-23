"""Plan a whole cut with paired lenses. Score paths on real geometry, then optimize continuity."""

import math
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from . import image_span
from .director import Move, compose, direct, read_layout
from .effects import transmittance
from .io import checksum, digest, local, log, read, write_json, write_yaml
from .motion import BehindLens, Lens, Rig
from .project import Project
from .scout import Scout, trace
from .spec import Anchor, Name, Point, Portrait, Record, Scene, ScreenPath, ScreenSpan


class Intent(Move):
    shot: Name
    include: list[Name] = Field(default_factory=list, max_length=32)
    left_of: tuple[Anchor, Anchor] | None = None
    front_deg: float | None = Field(None, gt=0, le=90)
    must_see: list[Anchor] = Field(default_factory=list, max_length=16)
    safe_margin: float = Field(0.025, ge=0, lt=0.5)
    min_transmission: float = Field(0.55, ge=0, le=1)
    arc: float = Field(80, ge=0, le=180)
    pitch_arc: float = Field(17, ge=0, le=86)
    radius: float | None = Field(None, gt=0.001, le=280)
    bias: Point | None = None
    layer: int | None = Field(None, ge=0)
    frames: int | None = Field(None, ge=2, le=1000000, strict=True)
    note: str | None = Field(None, min_length=3)
    portrait: Portrait | None = Field(None, exclude_if=lambda x: x is None)
    span: ScreenSpan | None = Field(None, exclude_if=lambda x: x is None)

    def framing(self, tall):
        if not tall:
            return self
        # A length as a fraction of image width belongs to a single aspect.
        if self.portrait is None:
            return self if self.span is None else self.model_copy(update={"span": None})
        overrides = self.portrait.model_dump(exclude_none=True)
        overrides["span"] = self.portrait.span
        if self.portrait.screen:
            overrides["screen"] = self.portrait.screen
        overrides["must_see"] = list(dict.fromkeys([*self.must_see, *self.portrait.must_see]))
        overrides["safe_margin"] = max(self.safe_margin, self.portrait.safe_margin or 0)
        return self.model_copy(update={**overrides, "portrait": None})

    def motion(self, search=None):
        radius, center = self.radius, self.bias
        if radius is None:
            estimate, offset = (1, (0, 0, 0)) if search is None else search.estimate()
            if center is not None:
                # A noncentral look-at must still contain the entire estimated sphere.
                estimate += float(np.linalg.norm(np.subtract(offset, center)))
            else:
                center = offset
            radius = estimate
        kwargs = self.model_dump(include=set(Move.model_fields))
        kwargs.update(radius=radius, bias=center or (0, 0, 0))
        if self.span and self.screen is None:
            kwargs["screen"] = ScreenPath(at=(0.5, 0.5))
        return Move.model_validate(kwargs)


class Brief(Record):
    version: Literal[1]
    source: Literal["scene", "board", "brief"]
    takes: list[Intent] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique(self):
        if len(set(t.shot for t in self.takes)) != len(self.takes):
            raise ValueError("one intention per shot")
        for t in self.takes:
            if self.source == "brief":
                if t.frames is None or t.note is None:
                    raise ValueError(f"{t.shot} needs frames and note in a standalone brief")
            elif t.frames is not None or t.note is not None:
                raise ValueError("frames and note come from the selected timeline")
            if t.layer is not None and self.source != "board":
                raise ValueError("layers are taken from the project, except for a new board binding")
            if t.left_of and t.left_of[0] == t.left_of[1]:
                raise ValueError("left_of requires two distinct anchors")
        return self


def source_scene(root, file, brief):
    """Make provisional lenses for staging, without modifying an authored shot."""
    if brief.source == "scene":
        from .director import load

        scene = load(root, file)
        if [t.shot for t in brief.takes] != [s.id for s in scene.shots]:
            raise ValueError("cover each scene shot exactly once in timeline order")
        return scene
    layout = read_layout(root, file)
    if brief.source == "board":
        return direct(
            root,
            layout,
            dict(
                version=1,
                timing="absolute",
                takes=[dict(shot=t.shot, auto=t.motion(), layer=t.layer) for t in brief.takes],
            ),
        )
    doc = layout.model_dump()
    doc["shots"] = [
        dict(id=t.shot, frames=t.frames, note=t.note, camera=compose(t.motion()), subject=t.target)
        for t in brief.takes
    ]
    return Scene.model_validate(doc)


def stage(root, scene, dest, cache):
    """Use a private working copy. A bare set does not need a pre-existing scene timeline."""
    from .delivery import atomic_copy

    write_yaml(dest / "studio/scene.yaml", scene.model_dump(mode="json", exclude_none=True))
    if scene.references:
        doc = read(local(root, "references.yaml"))
        doc["references"] = [r for r in doc["references"] if r["id"] in scene.references]
        write_yaml(dest / "references.yaml", doc)
        for ref in doc["references"]:
            if ref.get("file"):
                rel = ref["file"]
                if (
                    not isinstance(rel, str)
                    or not rel.startswith("assets/references/")
                    or len(Path(rel).parts) != 3
                ):
                    raise ValueError("invalid study path")
                atomic_copy(local(root, rel), local(dest, rel))
    return Project(dest, cache)


@dataclass
class Choice:
    quality: dict
    start: np.ndarray
    stop: np.ndarray


def survey(search, intent, portrait, bounds=None, *, fixed=None, adviser=None):
    intent = intent.framing(portrait)
    aspect = 9 / 16 if portrait else 16 / 9
    haze = search.p.scene.environment.haze

    @lru_cache(maxsize=64)
    def cloud(frame):
        return search.p.rig.fx.all(frame) if search.p.rig.fx else None

    measure = fit = None
    if intent.span:
        measure = search.start + intent.span.index(search.stop - search.start)
        for key in intent.span.anchors:
            if key not in search.pose[search.start]:
                raise ValueError(f"{intent.shot}: unknown span anchor {key}")
        if fixed is None:
            fit = image_span.fitter(search, portrait, intent.span, measure)
    for key in intent.must_see:
        if key not in search.pose[search.start]:
            raise ValueError(f"{intent.shot}: unknown landmark {key}")
    limit = math.cos(math.radians(intent.front_deg)) if intent.front_deg is not None else None
    if intent.left_of:
        for key in intent.left_of:
            if key not in search.pose[search.start]:
                raise ValueError(f"{intent.shot}: unknown screen-order anchor {key}")

    failure = {}
    obstruction = None

    def reject(frame, reason, **details):
        if fixed is not None:
            failure.update(frame=frame, reason=reason, **details)
        return False

    def obeys(lens):
        nonlocal obstruction
        for frame in range(search.start, search.stop):
            c = search.camera(lens, frame)
            if bounds is not None and (np.any(c.eye < bounds[0]) or np.any(c.eye > bounds[1])):
                return reject(frame, "bounds")
            poses = search.pose[frame]
            if fixed is not None and intent.screen:
                # A locked lens must not silently contradict a newly requested framing.
                expected = lens.screen_position(
                    (frame - search.start) / (search.stop - search.start - 1), intent.screen
                )
                point = poses[intent.target][:3, 3] if intent.screen.basis == "anchor" else c.aim
                actual = c.project(point, aspect)[:2]
                if max(abs(x - y) for x, y in zip(actual, expected, strict=True)) > 1e-8:
                    return reject(frame, "screen_position", expected=expected, actual=actual)
            if limit is not None:
                target = poses[intent.target]
                offset = c.eye - target[:3, 3]
                if offset @ target[:3, 2] < limit * np.linalg.norm(offset):
                    return reject(frame, "front_deg", target=intent.target)
            landmarks = intent.must_see
            if frame == measure:
                span = intent.span
                try:
                    actual, _ = image_span.project(c, poses, span, aspect)
                except BehindLens:
                    return reject(frame, "span_depth", anchors=span.anchors)
                if abs(actual - span.width) > image_span.EPS:
                    return reject(frame, "span_width", expected=span.width, actual=actual)
                landmarks = list(dict.fromkeys([*landmarks, *span.anchors]))
            if landmarks:
                points = [poses[k][:3, 3] for k in landmarks]
                for key, point in zip(landmarks, points, strict=True):
                    u, v, depth = c.project(point, aspect)
                    if depth <= 0.079 or min(u, v, 1 - u, 1 - v) < intent.safe_margin:
                        return reject(frame, "safe_margin", target=key)
                # The body can remain visible even as the one moving detail disappears.
                # Test landmarks against the full geometry, including the subject itself.
                rays = np.array(points) - c.eye
                distances = np.linalg.norm(rays, axis=1)
                rays /= distances[:, None]
                search.pose_trees(frame)
                for name, tree in search.blockers.items():
                    hit = trace(tree, poses.get(name), c.eye, rays)
                    mask = hit + 0.0003 < distances
                    if np.any(mask):
                        if fixed is None and (adviser is None or obstruction is not None):
                            return False
                        i = int(np.argmax(mask))
                        note = dict(
                            target=landmarks[i],
                            blocker=search.occluder(name, frame, c.eye, rays[i], hit[i]),
                            point_m=(c.eye + rays[i] * hit[i]).round(6).tolist(),
                        )
                        obstruction = lens, dict(frame=frame, reason="occluded", **note)
                        return reject(frame, "occluded", **note)
                if (search.p.rig.fx or haze) and intent.min_transmission:
                    transmission = transmittance(cloud(frame), c.eye, points, haze)
                    if min(transmission) < intent.min_transmission:
                        return reject(
                            frame, "min_transmission", target=landmarks[int(np.argmin(transmission))]
                        )
            x, y, z = c.project(poses[intent.target][:3, 3], aspect)
            if z <= 0.079 or min(x, 1 - x, y, 1 - y) < 0.01:
                return reject(frame, "outside", target=intent.target)
            if intent.left_of:
                u, v = (c.project(poses[k][:3, 3], aspect) for k in intent.left_of)
                if min(u[2], v[2]) <= 0.079 or u[0] + 0.01 > v[0]:
                    return reject(frame, "left_of")
        return True

    if fixed is not None:
        # Keep the old lens, including subject-relative bias and focus.
        # All new framing constraints and clearance tests still apply.
        result = search.search(fixed.move, 0, portrait, limit=1, accepts=obeys, pitch_arc=0)
        result["expected_camera_sha256"] = fixed.track
        if not result["ranked"]:
            result["failure"] = failure or dict(reason=next(iter(result["rejected"]), "unavailable"))
    else:
        base = intent.motion(search)
        adaptive = intent.span and intent.span.adapt_lens
        angles = image_span.angles(base.fov, portrait) if adaptive else [base.fov]
        trials = []
        for fov in angles:
            move = base if fov == base.fov else base.model_copy(update={"fov": fov})
            result = search.search(
                move,
                intent.arc,
                portrait,
                limit=5,
                accepts=obeys,
                pitch_arc=intent.pitch_arc,
                fit=fit,
            )
            if adaptive:
                trials.append(
                    dict(
                        fov_deg=compose(move, portrait).keys[0].fov,
                        probed=result["probed"],
                        rejected=result["rejected"],
                        accepted=len(result["ranked"]),
                    )
                )
            if result["ranked"]:
                break
        if adaptive:
            result["lens_trials"] = trials
    if adviser is not None and not result["ranked"] and obstruction is not None:
        lens, note = obstruction
        result["failure"] = note
        adviser.record(search, lens, intent, portrait, note)
    items = []
    for quality in result["ranked"]:
        lens = Lens(
            compose(Move.model_validate(quality["auto"]), portrait),
            search.p.rig,
            search.shot,
            portrait=portrait,
        )
        items.append(
            Choice(
                quality, search.camera(lens, search.start).ahead, search.camera(lens, search.stop - 1).ahead
            )
        )
    return result, items


def turn(a, b):
    return math.degrees(math.acos(max(-1, min(1, float(a @ b)))))


def transition_cost(a, b, shared):
    """Discourage apparent jump cuts and reversals of viewing direction on the same subject."""
    if not shared:
        return 0.0
    angle = turn(a.stop, b.start)
    area_change = abs(math.log(max(0.001, b.quality["screen_mean"]) / max(0.001, a.quality["screen_mean"])))
    jump = max(0, 1 - angle / 30) * max(0, 1 - area_change / math.log(2.0))
    reverse = max(0, (angle - 112) / 68)
    return 0.125 * jump + 0.17 * reverse


def best_path(groups, subjects):
    """Dynamic programming over paired 16:9 / 9:16 options. Stable ties use probe order."""
    scores = []
    parents = []
    for idx, group in enumerate(groups):
        costs = []
        source = []
        for a, b in group:
            agreement = (turn(a.start, b.start) + turn(a.stop, b.stop)) / 360.0
            score = (a.quality["score"] + b.quality["score"]) * 0.5 - 0.215 * agreement
            if not idx:
                costs.append(score)
                source.append(None)
                continue
            shared = bool(subjects[idx - 1] & subjects[idx])
            prior = [
                scores[j] - 0.5 * (transition_cost(c, a, shared) + transition_cost(d, b, shared))
                for j, (c, d) in enumerate(groups[idx - 1])
            ]
            best = max(range(len(prior)), key=prior.__getitem__)
            costs.append(score + prior[best])
            source.append(best)
        scores = costs
        parents.append(source)
    chosen = [max(range(len(scores)), key=scores.__getitem__)]
    for row in parents[:0:-1]:
        chosen.append(row[chosen[-1]])
    return list(reversed(chosen))


def solve(p, brief, *, bounds=None, fixed=None, adviser=None):
    groups, subjects, reports = [], [], []
    trees = {}
    for t in brief.takes:
        log(f"{t.shot} · {t.target} · {t.mode}")
        search = Scout(p, t.shot, t.target, t.include, trees=trees)
        locks = fixed[t.shot] if fixed is not None else (None, None)
        wide, a = survey(search, t, False, bounds, fixed=locks[0], adviser=adviser)
        tall, b = survey(search, t, True, bounds, fixed=locks[1], adviser=adviser)
        if adviser is not None and bool(a) != bool(b):
            portrait = bool(b)
            best = (b or a)[0].quality["auto"]
            lens = Lens(compose(Move.model_validate(best), portrait), p.rig, search.shot, portrait=portrait)
            adviser.reserve(search, lens, t.framing(portrait))
        groups.append(list(product(a, b)))
        subjects.append(set(search.targets))
        reports.append(
            dict(shot=t.shot, targets=search.targets, frames=search.frames, landscape=wide, portrait=tall)
        )
    blocked = [t.shot for t, group in zip(brief.takes, groups, strict=True) if not group]
    if blocked:
        return dict(
            ok=False,
            blocked=blocked,
            report=reports,
            message=(
                "A camera from --cameras-from is blocked. Inspect the rejected checks or allow a new search."
                if fixed is not None
                else "No feasible camera pair. Inspect obstruction, bounds, front_deg, must_see, left_of, span, radius and arc."
            ),
        )
    ranks = best_path(groups, subjects)
    shots = p.scene.model_dump()
    takes = []
    for t, group, rank, report, shot in zip(
        brief.takes, groups, ranks, reports, shots["shots"], strict=True
    ):
        a, b = group[rank]
        report["selected"] = [
            report["landscape"]["ranked"].index(a.quality),
            report["portrait"]["ranked"].index(b.quality),
        ]
        move = Move.model_validate(a.quality["auto"])
        tall = Move.model_validate(b.quality["auto"])
        shot.update(
            camera=compose(move).model_dump(), portrait=compose(tall, True).model_dump(), subject=t.target
        )
        take = dict(shot=t.shot, auto=a.quality["auto"], portrait=b.quality["auto"])
        if shot["layer"] is not None:
            take["layer"] = shot["layer"]
        takes.append(take)
    p.scene = Scene.model_validate(shots)
    p.rig = Rig(p.scene, p.models)
    p.identity = digest(p.scene, p.refs)
    return dict(ok=True, report=reports, takes=takes)


def coverage(project, brief_path, out, cache=None):
    """Publish a complete variant atomically. Failed proposals leave no partial project."""
    from .workspace import freeze

    project = Path(project).resolve()
    root = project
    file = local(root, "studio/scene.yaml")
    if project.is_file():
        file = project
        root = project.parent.parent if project.parent.name == "studio" else project.parent
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("coverage requires a new output directory")
    brief = Brief.model_validate(read(Path(brief_path)))
    scene = source_scene(root, file, brief)
    cache = Path(cache).resolve() if cache else local(root, ".meridian")
    if cache.is_relative_to(out):
        raise ValueError("keep the geometry cache outside the new variant")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".lens-", dir=out.parent) as temp:
        dest = Path(temp) / "candidate"
        p = stage(root, scene, Path(temp) / "set", cache)
        result = solve(p, brief)
        if not result["ok"]:
            return result
        data = freeze(p, dest)
        write_yaml(dest / "takes.yaml", dict(version=1, timing="absolute", takes=result["takes"]))
        write_yaml(
            dest / "coverage.yaml",
            brief.model_dump(mode="json", exclude_none=True, exclude_defaults=True) | dict(version=1),
        )
        write_json(dest / "coverage.json", dict(version=1, scene=p.identity, decisions=result["report"]))
        snap = read(dest / "snapshot.json")
        for name in ("takes.yaml", "coverage.yaml", "coverage.json"):
            snap["files"][name] = checksum(dest / name)
        write_json(dest / "snapshot.json", snap)
        dest.rename(out)
    return dict(
        ok=True,
        folder=out,
        source=data["source"],
        frames=data["frames"],
        shots=len(result["takes"]),
        report=out / "coverage.json",
        selection=[d["selected"] for d in result["report"]],
        bindings=out / "takes.yaml",
    )
