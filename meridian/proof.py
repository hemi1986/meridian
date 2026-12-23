"""Independently verify motion, light cues, projected coverage and finished pixels on the edit clock."""

import math
from bisect import bisect_right
from html import escape
from pathlib import Path
from typing import Annotated, Literal

import imageio_ffmpeg as ff
import numpy as np
from pydantic import Field, model_validator

from . import guides
from .animatic import source
from .contact import Contact, Pin, Surfaces
from .io import checksum, local, read, write, write_json
from .mirror import Reflector, footprint
from .motion import pose
from .passage import Passage, PassageSpec
from .production import Edit
from .spec import Anchor, Frame, Name, Point, Pose, Record

Fraction = Annotated[float, Field(ge=0, le=1)]


class Expectation(Record):
    """start and stop are frames in the final edit, with an exclusive stop."""

    id: Name
    start: Frame
    stop: Frame
    minimum: float | None = Field(None, ge=0)
    maximum: float | None = Field(None, ge=0)
    threshold: float | None = Field(None, gt=0)
    sequence: list[Literal[0, 1]] = Field(default_factory=list, max_length=8192)
    changes: list[Frame] | None = Field(
        None, max_length=8191, description="Exact edit frames of transitions, without the initial state."
    )
    hint: str | None = Field(None, min_length=3, max_length=300)

    @model_validator(mode="after")
    def limits(self):
        if self.stop <= self.start:
            raise ValueError(f"{self.id}: expected start < stop")
        if self.minimum is None and self.maximum is None and not self.sequence:
            raise ValueError(f"{self.id}: define a limit or a sequence")
        if self.minimum is not None and self.maximum is not None and self.maximum < self.minimum:
            raise ValueError(f"{self.id}: reversed limits")
        if bool(self.sequence) != (self.threshold is not None) or any(
            a == b for a, b in zip(self.sequence, self.sequence[1:])
        ):
            raise ValueError(f"{self.id}: give alternating states and their threshold")
        if self.changes is not None:
            timeline = [self.start, *self.changes, self.stop]
            if len(self.changes) + 1 != len(self.sequence) or any(
                b <= a for a, b in zip(timeline, timeline[1:])
            ):
                raise ValueError(
                    f"{self.id}: give the ordered frame of each transition inside the interval"
                )
        return self


class MotionTest(Expectation):
    kind: Literal["motion"]
    target: Anchor
    metric: Literal["travel_m", "turn_deg", "distance_m"]
    relative_to: Anchor | None = None
    ground: bool = False

    @model_validator(mode="after")
    def target_pair(self):
        if self.metric == "distance_m" and not self.relative_to:
            raise ValueError("distance_m needs relative_to")
        if self.metric != "distance_m" and (self.sequence or self.stop - self.start < 2):
            raise ValueError("travel and turn compare interval totals across at least two frames")
        if self.metric == "turn_deg" and self.ground:
            raise ValueError("ground projection is for distances")
        return self


class FocusTest(Expectation):
    """Geometric circle of confusion or focus-plane error at a named point."""

    kind: Literal["focus"]
    target: Anchor
    metric: Literal["coc_px", "plane_error_m"] = "coc_px"
    height: int = Field(
        1080,
        ge=1,
        le=65536,
        strict=True,
        description="Reference picture height in pixels for the blur diameter",
    )
    portrait: bool = False


class PoseTest(Expectation):
    """Measure an authored local offset independently of movement of the parent."""

    kind: Literal["pose"]
    target: Name
    expected: Pose
    metric: Literal["translation_error_m", "rotation_error_deg"]


class ContactTest(Expectation):
    """Measure two marked surfaces in the local frame of the support triangle."""

    kind: Literal["contact"]
    point: Pin
    support: Pin
    metric: Literal["distance_m", "gap_m", "penetration_m", "slip_m"]

    @model_validator(mode="after")
    def distinct(self):
        if self.metric == "slip_m" and self.stop - self.start < 2:
            raise ValueError(f"{self.id}: slip needs at least two frames")
        if (self.point.object, self.point.triangle, self.point.weights) == (
            self.support.object,
            self.support.triangle,
            self.support.weights,
        ):
            raise ValueError(f"{self.id}: use two different contact marks")
        return self


class PassageTest(PassageSpec, Expectation):
    """Check selected triangle surfaces. Sweep straight chords or sample rotating parts."""

    kind: Literal["passage"]
    target: Name
    maximum: Literal[0] = 0
    minimum: None = None
    threshold: None = None

    @model_validator(mode="after")
    def different(self):
        if self.target in self.against:
            raise ValueError(f"{self.id}: use distinct obstacles apart from the target")
        if (self.stop - self.start) * self.substeps * len(self.against) > 2_000_000:
            raise ValueError(f"{self.id}: narrow the passage to fewer objects or shorter intervals")
        return self


class LightTest(Expectation):
    kind: Literal["circuit"]
    circuit: Name


class PixelRegion(Record):
    metric: Literal["area", "luma", "contrast", "red", "green", "blue"]
    mask: Name | None = None
    children: bool = True
    reflection: Reflector | None = None
    region: tuple[Fraction, Fraction, Fraction, Fraction] = (0.0, 0.0, 1.0, 1.0)
    percentile: float | None = Field(None, ge=0, le=100)

    @model_validator(mode="after")
    def region_ok(self):
        a, b, c, d = self.region
        if not (a < c and b < d):
            raise ValueError("expected ordered region [left,top,right,bottom]")
        if self.reflection and not self.mask:
            raise ValueError("use a reflection with a source object mask")
        if self.metric == "area" and not self.mask:
            raise ValueError("area requires an object mask")
        if self.percentile is not None and self.metric in ("area", "contrast"):
            raise ValueError("percentile requires a luma or colour statistic")
        return self


class RainTest(Expectation):
    """Fraction of a horizontal patch directly reachable by wind-driven rain."""

    kind: Literal["rain"]
    center: Point
    size: tuple[Annotated[float, Field(gt=0, le=200)], Annotated[float, Field(gt=0, le=200)]]
    grid: tuple[
        Annotated[int, Field(ge=1, le=80, strict=True)], Annotated[int, Field(ge=1, le=80, strict=True)]
    ] = (12, 12)

    @model_validator(mode="after")
    def fraction(self):
        if any(n is not None and n > 1 for n in (self.minimum, self.maximum, self.threshold)):
            raise ValueError(f"{self.id}: use fractions from 0 to 1 for rain exposure")
        if math.prod(self.grid) * (self.stop - self.start) > 2_000_000:
            raise ValueError(f"{self.id}: use fewer rain cells or fewer frames")
        return self


class PictureTest(PixelRegion, Expectation):
    kind: Literal["picture"]


class ResponseTest(PixelRegion):
    """Three consecutive exposures around a hard change. Frame N must have settled at N+1's level."""

    kind: Literal["response"]
    id: Name
    start: Frame
    stop: Frame
    direction: Literal["rise", "fall"]
    metric: Literal["luma", "red", "green", "blue"] = "luma"
    percentile: float | None = Field(85, ge=0, le=100)
    minimum_change: float = Field(0.06, gt=0, le=1)
    max_residual: Fraction = 0.25
    hint: str | None = Field(None, min_length=3, max_length=300)

    @model_validator(mode="after")
    def three_frames(self):
        if self.stop != self.start + 3:
            raise ValueError(f"{self.id}: use three exposures around the middle switch frame")
        return self


Test = Annotated[
    MotionTest
    | PoseTest
    | ContactTest
    | FocusTest
    | PassageTest
    | LightTest
    | RainTest
    | PictureTest
    | ResponseTest,
    Field(discriminator="kind"),
]


class Proof(Record):
    version: Literal[1]
    draft: bool = Field(False, description="A proposed checklist is never a final verification.")
    fps: int = Field(ge=1, le=120, strict=True)
    frames: int = Field(ge=2, le=5000000, strict=True)
    cuts: list[Frame] | None = None
    checks: list[Test] = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def validate_order(self):
        if len(set(r.id for r in self.checks)) != len(self.checks):
            raise ValueError("use distinct test names")
        if any(r.stop > self.frames for r in self.checks):
            raise ValueError("test exceeds the film")
        if self.cuts is not None:
            times = [0, *self.cuts, self.frames]
            if any(b <= a for a, b in zip(times, times[1:])):
                raise ValueError("cuts are the interior boundaries, in order")
        if sum(r.stop - r.start for r in self.checks) > 2_000_000:
            raise ValueError("split a very long review into intervals")
        return self

    def timing(self, p):
        cursor = 0
        cuts = []
        for shot in p.scene.shots[:-1]:
            cursor += shot.frames
            cuts.append(cursor)
        if (
            self.fps != p.scene.fps
            or self.frames != p.scene.length
            or (self.cuts is not None and self.cuts != cuts)
        ):
            raise ValueError(
                f"edit timing disagrees with proof, actual {p.scene.fps} fps, {p.scene.length} frames, cuts {cuts}"
            )
        for rule in self.checks:
            if isinstance(rule, ResponseTest) and any(rule.start < x < rule.stop for x in cuts):
                raise ValueError(f"{rule.id}: do not measure switch response across a cut")
        return cuts

    def probes(self):
        """Minimal pairs either side of every scheduled change, plus interval coverage."""
        frames = set()
        for rule in self.checks:
            if isinstance(rule, ResponseTest):
                frames.update(range(rule.start, rule.stop))
                continue
            if not isinstance(rule, PictureTest) or rule.metric == "area":
                continue
            if rule.changes is None and len(rule.sequence) > 1:
                continue
            frames.update((rule.start, (rule.start + rule.stop - 1) // 2, rule.stop - 1))
            for change in rule.changes or ():
                frames.update((change - 1, change))
        return sorted(frames)


def response(rule, values, frames):
    ids = list(range(rule.start, rule.stop))
    if len(values) != 3 or (frames is not None and list(frames) != ids):
        raise ValueError(f"{rule.id}: incomplete response measurements")
    pairs = [(i, x) for i, x in zip(ids, values, strict=True) if x is not None and math.isfinite(x)]
    delta = ratio = None
    issue = None
    if len(pairs) != 3:
        issue = "Missing switch pixels. Check the mask, occlusion and framing at the cue."
    else:
        before, now, after = values
        delta = (after - before) * (1 if rule.direction == "rise" else -1)
        if delta < rule.minimum_change:
            issue = "The three images show too little change in the expected direction. Inspect the emitter and mask."
        else:
            ratio = abs(after - now) / delta
            if ratio > rule.max_residual:
                issue = "The middle exposure has not reached the new level. Check the shutter and the relay frame."
    ok = not issue
    return dict(
        id=rule.id,
        ok=ok,
        rule=rule.model_dump(exclude_none=True),
        empty=3 - len(pairs),
        failed=int(not ok),
        first_failure=None if ok else ids[1],
        inspect=[] if ok else ids,
        sample_frames=frames,
        transitions_ok=delta is not None and delta >= rule.minimum_change,
        timing_ok=ok,
        events=[],
        lowest=min(pairs, key=lambda q: q[1], default=None),
        highest=max(pairs, key=lambda q: q[1], default=None),
        samples=[None if x is None or not math.isfinite(x) else round(float(x), 8) for x in values],
        change=delta,
        residual=ratio,
        total=None,
        advice=None if ok else rule.hint or issue,
    )


def summarize(rule, values, frames=None):
    if isinstance(rule, ResponseTest):
        return response(rule, values, frames)
    total = isinstance(rule, MotionTest) and rule.metric != "distance_m"
    if frames is None:
        ids = range(rule.start, rule.stop)
    else:
        ids = frames
    if not values or len(values) != len(ids):
        raise ValueError(f"{rule.id}: incomplete measurements")
    series = [math.fsum(values)] if total else values
    ids = [rule.stop - 1] if total else ids
    failures = []
    empty = 0
    events = []
    low = high = None
    for i, x in zip(ids, series, strict=True):
        if x is None or not math.isfinite(x):
            failures.append(i)
            empty += 1
            continue
        if low is None or x < low[1]:
            low = (i, x)
        if high is None or x > high[1]:
            high = (i, x)
        if (rule.minimum is not None and x < rule.minimum) or (
            rule.maximum is not None and x > rule.maximum
        ):
            failures.append(i)
        if rule.threshold is not None:
            state = int(x >= rule.threshold)
            if rule.changes is not None and state != rule.sequence[bisect_right(rule.changes, i)]:
                # Count a wrong switch exactly once even when it also fails an intensity limit.
                if not failures or failures[-1] != i:
                    failures.append(i)
            if not events or events[-1][1] != state:
                events.append((i, state))
    transitions = [v for _, v in events] == rule.sequence
    timing = rule.changes is None or [i for i, _ in events[1:]] == rule.changes
    success = not failures and transitions and timing
    inspect = set()
    if not success:
        if total:
            inspect.update((rule.start, rule.stop - 1, rule.start + int(np.argmax(values))))
        if failures:
            inspect.update((failures[0], failures[-1]))
            # Keep the first frame of separate glitches, not just the two
            # outside endpoints. Bound the number of proposed review frames.
            onsets = [b for a, b in zip(failures, failures[1:]) if b > a + 1]
            inspect.update(onsets[:8])
        if low and rule.minimum is not None and low[1] < rule.minimum:
            inspect.add(low[0])
        if high and rule.maximum is not None and high[1] > rule.maximum:
            inspect.add(high[0])
        if not transitions or not timing:
            if rule.changes is None:
                # With only a sequence there is no precise timestamp for a missing event.
                first_extra = next(
                    (
                        i
                        for k, (i, s) in enumerate(events)
                        if k >= len(rule.sequence) or rule.sequence[k] != s
                    ),
                    rule.stop - 1,
                )
                inspect.add(first_extra)
            for i in list(inspect):
                inspect.update((max(rule.start, i - 1), min(rule.stop - 1, i + 1)))
    advice = rule.hint
    if not success and not advice:
        if isinstance(rule, FocusTest):
            advice = "Check iris_mm, target depth, rack focus anchors and window. Review visibility and motion blur separately."
        elif transitions and not timing:
            advice = "The states match but their frames have shifted. Check the edit and use one clock for lights and reflections."
        elif isinstance(rule, RainTest):
            advice = (
                "Inspect the sky paths in the exposure map, roof gaps, moving objects and wind direction."
            )
        elif isinstance(rule, ContactTest):
            advice = "Check the pin locations, support side and stance interval. Adjust the clip, root motion or support pose at the marked frames."
        elif isinstance(rule, PassageTest):
            advice = "Check intersecting triangle IDs and the swept path against the named obstacles."
        elif isinstance(rule, PoseTest):
            advice = "Check initial and final offsets in the object frame, including carried poses and the parent mount."
        elif isinstance(rule, MotionTest):
            advice = "Inspect the mount and path around the cut. For a held pose, add a final hold key."
        elif isinstance(rule, LightTest):
            advice = "Check switch times on the local set clock and the state carried into this episode."
        elif rule.metric == "area" or empty:
            advice = "Inspect the object mask. Check occluders, move the lens or add a must_see point."
        elif rule.metric in ("luma", "contrast"):
            advice = "Check exposure and fill on the subject in the darkest frame."
        else:
            advice = "Check the reflected source, its circuit, and the region at both ends of this shot."
    return dict(
        id=rule.id,
        ok=success,
        rule=rule.model_dump(exclude_none=True),
        empty=empty,
        failed=len(failures),
        first_failure=failures[0] if failures else None,
        inspect=sorted(inspect),
        sample_frames=frames,
        transitions_ok=transitions,
        timing_ok=timing,
        events=events,
        lowest=low,
        highest=high,
        samples=[None if x is None else round(float(x), 8) for x in values],
        total=series[0] if total else None,
        advice=None if success else advice,
    )


def where(p, i):
    if isinstance(p, Edit):
        key, t = p.locate(i)
        return p.projects[key], key + "/", t, p.shot(i)
    return p, "", i, p.rig.shot(i)


def position(rule, poses):
    if rule.target not in poses or (rule.relative_to and rule.relative_to not in poses):
        raise ValueError(f"{rule.id}: missing object or mount in this shot")
    m = poses[rule.target]
    if rule.relative_to:
        m = np.linalg.inv(poses[rule.relative_to]) @ m
    if rule.metric == "turn_deg":
        return m[:3, :3]
    return m[[0, 2], 3] if rule.ground else m[:3, 3]


def angle_deg(d):
    # atan2 remains accurate when adjacent orientations are almost stationary.
    return math.degrees(math.atan2(np.linalg.norm(d - d.T) / math.sqrt(8), 0.5 * (np.trace(d) - 1)))


def pose_error(rule, rig, poses):
    item = rig.ids.get(rule.target)
    if item is None:
        raise ValueError(f"{rule.id}: missing object {rule.target}")
    # Remove the current parent transform and the authored rest pose. Compare
    # what the rig actually produced, not the keys supplied to the interpolator.
    base = rig.base[item.id]
    if item.attach:
        base = poses[item.attach] @ base
    actual = np.linalg.solve(base, poses[item.id])
    if rule.metric == "translation_error_m":
        return np.linalg.norm(actual[:3, 3] - rule.expected.pos)
    return angle_deg(pose(rule.expected)[:3, :3].T @ actual[:3, :3])


def focus_error(rule, camera, poses):
    """Lens-plane displacement in optics() divided by the projected pixel pitch.

    The aperture in Sample is a radius. Depth is axial so targets on the same
    focus plane have the same defocus even when they are off-axis.
    """
    if rule.target not in poses:
        raise ValueError(f"{rule.id}: unknown focus anchor {rule.target}")
    depth = float((poses[rule.target][:3, 3] - camera.eye) @ camera.ahead)
    if depth <= 0.01:
        raise ValueError(f"{rule.id}: {rule.target} is behind or too close to the lens")
    if rule.metric == "plane_error_m":
        return abs(depth - camera.focus)
    slope = math.tan(math.radians(camera.fov) * 0.5)
    return rule.height * camera.aperture * abs(1 / depth - 1 / camera.focus) / slope


def simulation(p, rules, values, maps=None):
    last = {}
    worlds = {}
    runs = {}
    bodies = {}
    rain_runs = {}
    rain_trees = {}
    surfaces = {}
    contacts = {}
    if not rules:
        return {}
    for i in range(min(r.start for r in rules), max(r.stop for r in rules)):
        here = [r for r in rules if r.start <= i < r.stop]
        if not here:
            continue
        scene, key, t, _ = where(p, i)
        lenses = {}
        poses = None
        for rule in here:
            if worlds.setdefault(rule.id, key) != key:
                raise ValueError(f"{rule.id}: a state test must stay in the same world")
            if isinstance(rule, LightTest):
                levels = scene.scene.environment.levels(t)
                if rule.circuit not in levels:
                    raise ValueError(f"{rule.id}: no circuit {rule.circuit}")
                x = levels[rule.circuit]
            elif isinstance(rule, RainTest):
                from .shelter import Coverage

                if rule.id not in rain_runs:
                    rain_runs[rule.id] = Coverage(scene, rule, rain_trees)
                if poses is None:
                    poses = scene.rig.matrices(t)
                x = rain_runs[rule.id].measure(poses)
            elif isinstance(rule, ContactTest):
                if rule.id not in contacts:
                    if key not in surfaces:
                        surfaces[key] = Surfaces(scene)
                    contacts[rule.id] = Contact(surfaces[key], rule)
                if poses is None:
                    poses = scene.rig.matrices(t)
                x = contacts[rule.id].measure(i, t, poses)
            elif isinstance(rule, PassageTest):
                if rule.id not in runs:
                    runs[rule.id] = Passage(scene, rule, bodies)
                if poses is None:
                    poses = scene.rig.matrices(t)
                x = runs[rule.id].measure(i, t, poses)
            elif isinstance(rule, FocusTest):
                if poses is None:
                    poses = scene.rig.matrices(t)
                if rule.portrait not in lenses:
                    lenses[rule.portrait] = scene.rig.camera(t, rule.portrait, matrices=poses)
                x = focus_error(rule, lenses[rule.portrait], poses)
            elif isinstance(rule, PoseTest):
                if poses is None:
                    poses = scene.rig.matrices(t)
                x = pose_error(rule, scene.rig, poses)
            else:
                if poses is None:
                    poses = scene.rig.matrices(t)
                current = position(rule, poses)
                old = last.get(rule.id)
                if rule.metric == "distance_m":
                    x = np.linalg.norm(current)
                elif old is None:
                    x = 0.0
                elif rule.metric == "travel_m":
                    x = np.linalg.norm(current - old)
                else:
                    # atan2 remains accurate when the joint is almost stationary.
                    x = angle_deg(old.T @ current)
                last[rule.id] = current
            values[rule.id].append(float(x))
    if maps is not None and runs:
        from .pathmap import pathmap

        for number, (name, run) in enumerate(runs.items()):
            maps[name] = pathmap(run, number)
    return {name: run.report() for name, run in {**runs, **rain_runs, **contacts}.items()}


def measure(rule, frame, mask):
    h, w = (frame if frame is not None else mask).shape[:2]
    x, y, u, v = rule.region
    rows = slice(math.floor(y * h), math.ceil(v * h))
    cols = slice(math.floor(x * w), math.ceil(u * w))
    if mask is not None:
        if mask.shape != (h, w):
            iy = np.minimum(mask.shape[0] - 1, ((np.arange(h) + 0.5) * mask.shape[0] / h).astype(int))
            ix = np.minimum(mask.shape[1] - 1, ((np.arange(w) + 0.5) * mask.shape[1] / w).astype(int))
            region = mask[np.ix_(iy[rows], ix[cols])]
        else:
            region = mask[rows, cols]
        if rule.metric == "area":
            return float(region.mean())
        if not region.any():
            return None
    data = frame[rows, cols]
    colors = (data[region] if mask is not None else data.reshape(-1, 3)).astype(np.float32) / 255
    if rule.metric in ("luma", "contrast"):
        channel = colors[:, 0] * 0.2126 + colors[:, 1] * 0.7152 + colors[:, 2] * 0.0722
        if rule.metric == "contrast":
            low, high = np.percentile(channel, [5, 95])
            return float(high - low)
    else:
        j = ("red", "green", "blue").index(rule.metric)
        channel = np.maximum(0.0, colors[:, j] - np.maximum(colors[:, (j + 1) % 3], colors[:, (j + 2) % 3]))
    return float(channel.mean() if rule.percentile is None else np.percentile(channel, rule.percentile))


def delivered(p, manifest, portrait):
    """Resolve the actual SDR export and bind it to this edit and its compiled geometry."""
    doc = read(manifest)
    if not isinstance(p, Edit) or not isinstance(doc, dict) or doc.get("version") != 1:
        raise ValueError("use --edit with a production.json from produce")
    if doc.get("source") != p.identity or doc.get("geometry") != p.geometry:
        raise ValueError("delivery does not match this edit and geometry")
    fmt = "9x16" if portrait else "16x9"
    expected = f"{p.scene.id}-{fmt}.mp4" if doc.get("audio") else f"{fmt}/{p.scene.id}.mp4"
    files = doc.get("files")
    films = doc.get("films")
    if not isinstance(files, dict) or not isinstance(films, list) or expected not in films:
        raise ValueError(f"{fmt} SDR movie missing from delivery")
    result = local(manifest.parent, expected)
    if not result.is_file() or checksum(result) != files.get(expected):
        raise ValueError(f"missing or modified {fmt} film in delivery")
    return result


def contact_prints(p, folder, guides_doc, sha, required):
    """Verify a sparse set of camera-matched PNGs before checking the actual pixels."""
    from .anchors import selected
    from .render import Profile

    folder = Path(folder).resolve()
    path = local(folder, "anchors.json")
    keys = read(path)
    if (
        not isinstance(keys, dict)
        or keys.get("version") != 1
        or keys.get("scene") != p.identity
        or keys.get("geometry") != p.geometry
        or keys.get("reference_sha256") != sha
        or keys.get("fps") != p.scene.fps
        or not isinstance(keys.get("samples"), list)
    ):
        raise ValueError("anchors do not match this scene and guide export")
    profile = Profile(**keys["profile"])
    if tuple(keys.get("size", [])) != profile.size:
        raise ValueError("anchors size disagrees with profile")
    records = {}
    for row in keys["samples"]:
        i = row["frame"]
        if type(i) is not int or i in records or not 0 <= i < p.scene.length:
            raise ValueError("invalid or duplicate anchor frame")
        records[i] = row
    missing = sorted(set(required) - records.keys())
    if missing:
        raise ValueError(f"missing proof frames {missing[:24]}, use anchors --proof with this test plan")
    plan = selected(p, profile, guides_doc, ",".join(map(str, sorted(records))))
    if records.keys() != plan.keys():
        raise ValueError("missing anchor endpoints")
    paths = {}
    for i, base in plan.items():
        row = records[i]
        if (
            row["file"] != f"{i:07d}.png"
            or row["shot"] != base["shot"]
            or row["sample"] != base["sample"]
            or row["camera"] != base["camera"]
        ):
            raise ValueError(f"{i}: mismatched anchor camera, filename or shot")
        source = local(folder, row["file"])
        if not source.is_file() or checksum(source) != row["sha256"]:
            raise ValueError(f"{i}: missing or modified anchor")
        paths[i] = source
    return paths, profile.size, checksum(path)


def pictures(p, rules, values, guide, movie, anchors=None, required=()):
    need_masks = any(r.mask for r in rules)
    need_color = any(r.metric != "area" for r in rules)
    if need_masks and not guide:
        raise ValueError("one or more checks need proxy --guides")
    if need_color and not movie and not anchors:
        raise ValueError("photometric tests require a finished SDR MP4")
    if not rules and (guide or movie):
        raise ValueError("supply image inputs only for picture tests")
    if not rules:
        return {}
    evidence = {}
    manifest = None
    if guide:
        from .animatic import mounts

        path, manifest = guides.manifest(guide)
        if not (
            manifest["guides"]
            and manifest["scene"] == p.identity
            and manifest["geometry"] == p.geometry
            and manifest["fps"] == p.scene.fps
            and manifest["frames"] == p.scene.length
            and manifest["parents"] == mounts(p)
        ):
            raise ValueError("guides must cover this exact full scene and edit")
        evidence["guides"] = checksum(path)
    stream = None
    members = {}
    stills = {}
    if anchors:
        if manifest is None:
            raise ValueError("stills require matching --guides")
        stills, size, digest = contact_prints(p, anchors, manifest, evidence["guides"], required)
        evidence.update(anchors=digest, size=size, frames=sorted(stills))

    def sample(i, row, data):
        project, prefix, local_frame, shot = where(p, i)
        transforms = None
        if row and (row["frame"] != i or row["shot"] != shot):
            raise ValueError(f"{i}: guides do not match edit")
        frame = None
        if i in stills:
            from PIL import Image

            with Image.open(stills[i], formats=("PNG",)) as image:
                if image.mode != "RGB" or image.size != size:
                    raise ValueError(f"{i}: expected RGB anchor at profile size")
                frame = np.asarray(image)
        if stream is not None:
            raw = next(stream, None)
            if raw is None:
                raise ValueError(f"short movie, missing frame {i}")
            frame = np.frombuffer(raw, "u1").reshape(height, width, 3)
        masks = {}
        for rule in rules:
            if not rule.start <= i < rule.stop:
                continue
            if rule.metric != "area" and frame is None:
                continue
            mask = None
            if rule.mask:
                k = prefix + rule.mask, rule.children
                if k not in members:
                    names = guides.subject(manifest["objects"], manifest["parents"], *k)
                    lut = np.zeros(len(manifest["objects"]) + 1, dtype=bool)
                    lut[list(names.values())] = True
                    members[k] = lut
                if k not in masks:
                    masks[k] = members[k][data["object_id"]]
                mask = masks[k]
                if plane := rule.reflection:
                    receiver = prefix + plane.receiver
                    key = (k, plane.receiver, plane.point, plane.normal, plane.tolerance_m, plane.spread)
                    if key not in masks:
                        if receiver not in manifest["objects"]:
                            raise ValueError(f"{rule.id}: missing reflection receiver {receiver}")
                        if transforms is None:
                            transforms = project.rig.matrices(local_frame)
                        surface = data["object_id"] == manifest["objects"][receiver]
                        masks[key] = footprint(
                            plane, transforms[plane.receiver], row["camera"], data, mask, surface
                        )
                    mask = masks[key]
            values[rule.id].append(measure(rule, None if rule.metric == "area" else frame, mask))

    try:
        if movie:
            movie = Path(movie).resolve()
            if movie.name == "production.json":
                evidence["production"] = checksum(movie)
                portrait = bool(manifest and manifest["size"][1] > manifest["size"][0])
                movie = delivered(p, movie, portrait)
            if movie.suffix.lower() != ".mp4" or not movie.is_file():
                raise ValueError("use a local SDR MP4")
            evidence["movie"] = checksum(movie)
            stream = ff.read_frames(
                str(movie),
                input_params=[
                    "-threads",
                    "2",
                    "-protocol_whitelist",
                    "file,pipe",
                    "-f",
                    "mov",
                    "-noautorotate",
                ],
            )
            meta = next(stream)
            width, height = meta["size"]
            if (
                abs(meta["fps"] - p.scene.fps) > 0.01
                or meta["codec"] != "h264"
                or not meta["pix_fmt"].startswith("yuv420p")
                or "10" in meta["pix_fmt"].split("(")[0]
            ):
                raise ValueError("expected an 8-bit H.264 SDR film at the scene frame rate")
            if manifest:
                w, h = manifest["size"]
                if abs(width * h - height * w) > max(height, width) + max(w, h) or (width > height) != (
                    w > h
                ):
                    raise ValueError("guide and movie aspect ratios disagree")
            evidence["size"] = [width, height]
        if manifest:
            guides.audit(path, on_sample=sample)
        else:
            for i in range(p.scene.length):
                sample(i, None, None)
        if stream is not None and next(stream, None) is not None:
            raise ValueError("movie longer than edit")
    finally:
        if stream is not None:
            stream.close()
    return evidence


def repairs(p, checks):
    """Local source frame numbers let an agent iterate on one set in a recut."""
    frames = {}
    for test in checks:
        for i in test["inspect"]:
            _, prefix, local, shot = where(p, i)
            row = frames.setdefault(
                i,
                dict(
                    frame=i,
                    world=prefix.rstrip("/") or p.scene.id,
                    source_frame=local,
                    shot=shot,
                    checks=[],
                ),
            )
            row["checks"].append(test["id"])
    return [frames[i] for i in sorted(frames)]


def page(doc, maps=None):
    charts = []
    for test in doc["checks"]:
        b = test["rule"]
        a = b["start"]
        values = test["samples"]
        peak = max(
            0.00001,
            *[v for v in values if v is not None],
            b.get("threshold", 0),
            b.get("maximum", 0),
            b.get("minimum", 0),
        )
        color = "#84d4c6" if test["ok"] else "#ff996e"

        # Include every frame in the JSON report and retain excursions in the chart.
        def y(v):
            return 82 - 74 * v / peak

        lines = []
        for k in ("minimum", "maximum", "threshold"):
            if k in b and test["total"] is None:
                h = y(b[k])
                lines.append(f'<path d="M0 {h:.3f}H800" stroke="#dc9d68" stroke-dasharray="4 3"/>')
        for i in range(min(800, len(values))):
            start = len(values) * i // 800 if len(values) > 800 else i
            end = len(values) * (i + 1) // 800 if len(values) > 800 else i + 1
            samples = [v for v in values[start:end] if v is not None]
            x = (i + 0.5) * 800 / min(800, len(values))
            if test["sample_frames"] and len(values) <= 800:
                x = (test["sample_frames"][i] - a + 0.5) * 800 / (b["stop"] - a)
            if samples:
                lines.append(
                    f'<path d="M{x:.2f} {y(max(samples)):.2f} V{y(min(samples)) + 1.9:.2f}" stroke="{color}" stroke-width="{min(6, 800 / len(values)):.2f}"/>'
                )

        def extrema(k):
            pair = test[k]
            return f"{pair[1]:.5g} · F{pair[0]}" if pair else "leer"

        info = (
            f"{test['total']:.5g} gesamt"
            if test["total"] is not None
            else f"{extrema('lowest')} &nbsp; / &nbsp; {extrema('highest')}"
        )
        if test["events"]:
            info += " &nbsp; · &nbsp; " + " &nbsp; ".join(
                f"F{i} {'AN' if v else 'AUS'}" for i, v in test["events"][:20]
            )
        if b["kind"] == "focus":
            view = "9×16" if b["portrait"] else "16×9"
            unit = (
                f"Ø px bei {b['height']} Zeilen"
                if b["metric"] == "coc_px"
                else "Abstand zur Schärfeebene in m"
            )
            info = f"{escape(b['target'])} · {view} · {unit} · {info}"
            if not test["timing_ok"]:
                info += " · Soll " + " ".join(f"F{i}" for i in b["changes"][:20])
        elif b["kind"] == "rain":
            rain = test["rain"]
            info = f"{rain['cells']} Messpunkte · {rain['always_dry']} geschützt · {rain['always_open']} immer offen · {rain['texels']} Tiefenwerte"
            if not test["timing_ok"]:
                info += " · Soll " + " ".join(f"F{i}" for i in b["changes"][:20])
        elif b["kind"] == "contact":
            marks = test["contact"]
            point, support = b["point"], b["support"]
            info = (
                f"{escape(point['object'])} #{point['triangle']} · {escape(support['object'])} #{support['triangle']}"
                f" · {info} m · Höhe zur Auflage {1000 * marks['back']['signed_gap_m']:.3g}"
                f" bis {1000 * marks['front']['signed_gap_m']:.3g} mm"
            )
        elif b["kind"] == "passage":
            route = test["passage"]
            style = "Geraden" if b["mode"] == "sweep" else "Einzellagen"
            info = f"{escape(b['target'])} · {style} · {route['evaluations']} Prüfzeitpunkte · {route['blocked']} mit Kontakt"
            if route["witnesses"]:
                hit = route["witnesses"][0]
                info += f" &nbsp; · &nbsp; F{hit['from_frame']:g}–{hit['to_frame']:g} · {escape(hit['obstacle'])} · Flächen {hit['face']}/{hit['obstacle_face']}"
        elif b["kind"] == "response":
            if test["change"] is not None:
                info += f" &nbsp; · &nbsp; Änderung {test['change']:.3f}"
            if test["residual"] is not None:
                info += f" &nbsp; · &nbsp; Rest {test['residual']:.1%} bei F{a + 1}"
        elif not test["timing_ok"]:
            info += " &nbsp; · &nbsp; Soll " + " ".join(f"F{i}" for i in b["changes"][:20])
        msg = f"<p>{escape(test['advice'])}</p>" if test["advice"] else ""
        if test["sample_frames"]:
            msg += (
                "<p>Stichprobe &nbsp; " + " · ".join(f"F{i}" for i in test["sample_frames"][:24]) + "</p>"
            )
        if test["inspect"]:
            msg += "<p>Einzelbilder prüfen &nbsp; " + " · ".join(f"F{i}" for i in test["inspect"]) + "</p>"
        if maps and test["id"] in maps:
            msg += maps[test["id"]]
        charts.append(
            f'<article><div><b style="color:{color}">{"OK" if test["ok"] else "PRÜFEN"} &nbsp; {escape(test["id"])}</b><span>{escape(b.get("metric", b["kind"]))} · F{a}–{b["stop"] - 1}</span></div><svg viewBox="0 0 800 90" preserveAspectRatio="none">{"".join(lines)}</svg><div>{info}</div>{msg}</article>'
        )
    status = "ABNAHME" if not doc["partial"] else "VORPRÜFUNG"
    pending = ""
    if doc.get("draft"):
        status = "ENTWURF"
        pending = "<p>Automatischer Vorschlag. Prüfe Motive, Zeitbereiche und Grenzwerte am Storyboard vor einer Abnahme.</p>"
    if doc["pending"]:
        pending += "<p>Noch offen &nbsp; " + " · ".join(escape(k) for k in doc["pending"]) + "</p>"
    if doc["sampled"]:
        pending += (
            "<p>Stichprobe an Einzelbildern &nbsp; "
            + " · ".join(escape(k) for k in doc["sampled"])
            + "</p>"
        )
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>Meridian · {status}</title>
    <style>body{{margin:44px auto;background:#10181f;color:#e3e8ec;max-width:970px;padding:0 20px;font:16px/1.5 system-ui}}
    h1{{font-weight:550;letter-spacing:-.03em}}header{{color:#f5b784;letter-spacing:.1em}}article{{border-top:1px solid #38464f;padding:20px 0}}
    svg{{display:block;width:100%;height:90px;background:#0d141a;margin:12px 0}}div{{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;font:14px/1.5 monospace}}
    svg.map{{height:auto;max-height:none}}span,div{{color:#9eafbf}}p{{color:#ffb694}}b{{font-size:16px}}</style></head>
    <body><header>MERIDIAN &nbsp; / &nbsp; {status}</header><h1>{escape(doc["title"])}</h1>{pending}
    <h3>{sum(t["ok"] for t in doc["checks"])} von {len(charts)} Prüfungen bestanden · {doc["frames"]} Bilder · {doc["fps"]} fps</h3>
    <div>Kurven zeigen die Einzelwerte. Die Zahlen darunter nennen Minimum und Maximum mit Bildnummer oder die Summe über den Abschnitt.</div>
    <br>{"".join(charts)}</body></html>"""


def review(
    path, rules, *, edit=False, cache=None, guide=None, movie=None, out=None, phase="final", anchors=None
):
    config = Proof.model_validate(read(Path(rules)))
    if phase not in ("motion", "guides", "stills", "final"):
        raise ValueError("use proof phase motion, guides, stills or final")
    if (phase == "motion" and guide) or (phase != "final" and movie):
        raise ValueError(f"{phase} does not use this evidence. Select a later proof phase")
    if (phase == "stills") != bool(anchors):
        raise ValueError("supply --anchors only and always with --phase stills")

    def applicable(test):
        if not isinstance(test, PixelRegion) or phase == "final":
            return True
        if phase == "motion":
            return False
        if test.metric == "area":
            return True
        if isinstance(test, ResponseTest):
            return phase == "stills"
        # A sequence without expected edit times cannot be proved by sparse samples.
        return phase == "stills" and (test.changes is not None or len(test.sequence) < 2)

    selected = [r for r in config.checks if applicable(r)]
    if not selected:
        raise ValueError(f"no checks available for phase {phase}")
    names = {r.id for r in selected}
    pending = [r.id for r in config.checks if r.id not in names]
    sampled = [r.id for r in selected if anchors and isinstance(r, PixelRegion) and r.metric != "area"]
    if out:
        out = Path(out).resolve()
        if out.exists():
            raise ValueError("use a new folder for the review")
    with source(path, cache, edit) as p:
        cuts = config.timing(p)
        values = {r.id: [] for r in selected}
        maps = {} if out else None
        routes = simulation(p, [r for r in selected if not isinstance(r, PixelRegion)], values, maps)
        evidence = pictures(
            p,
            [r for r in selected if isinstance(r, PixelRegion)],
            values,
            guide,
            movie,
            anchors,
            config.probes(),
        )
        checks = []
        for r in selected:
            ids = [i for i in evidence["frames"] if r.start <= i < r.stop] if r.id in sampled else None
            result = summarize(r, values[r.id], ids)
            if isinstance(r, RainTest):
                from .shelter import chart

                result["rain"] = routes[r.id]
                if maps is not None:
                    maps[r.id] = chart(result)
            if isinstance(r, ContactTest):
                result["contact"] = routes[r.id]
                if maps is not None:
                    from .contact import chart as contact_chart

                    maps[r.id] = contact_chart(result)
            if isinstance(r, PassageTest):
                result["passage"] = routes[r.id]
                if r.mode == "sweep" and result["inspect"]:
                    result["inspect"] = sorted(
                        set(result["inspect"]) | {i - 1 for i in result["inspect"] if i > r.start}
                    )
            checks.append(result)
        failed = [r["id"] for r in checks if not r["ok"]]
        status = dict(
            phase=phase,
            draft=config.draft,
            partial=bool(config.draft or pending or sampled),
            sampled=sampled,
            probes=config.probes(),
            pending=pending,
            verified=not config.draft and not failed and not pending and not sampled,
            ok=not failed,
            failed=failed,
            inspect=repairs(p, checks),
        )
        doc = dict(
            version=1,
            scene=p.identity,
            title=p.scene.title,
            fps=p.scene.fps,
            frames=p.scene.length,
            cuts=cuts,
            **status,
            rules_sha256=checksum(Path(rules)),
            inputs=evidence,
            checks=checks,
        )
        if not out:
            return doc
        import tempfile

        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".proof-") as work:
            root = Path(work) / "result"
            write_json(root / "proof.json", doc)
            write(root / "Proof.html", page(doc, maps))
            root.rename(out)
        return dict(
            **status,
            checks=len(checks),
            report=out / "proof.json",
            viewer=out / "Proof.html",
        )
