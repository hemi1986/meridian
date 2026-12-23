"""Replay actual camera rigs on the film shutter grid, without compiling a world or opening GL."""

import hashlib
import math
import struct
from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from .camera_match import FORMATS, original_project
from .io import local, read
from .production import Edit, Production
from .project import Project
from .quality import camera_bytes
from .render import Profile, exposure_times, samples
from .spec import Name


@dataclass(frozen=True)
class Take:
    world: str
    shot: str
    start: int
    stop: int
    film: int


@dataclass
class Source:
    fps: int
    takes: list[Take]
    sets: dict[str, Project]
    expected: dict


def _stage(path, report):
    sets, rows = report.get("sets"), report.get("shots")
    if (
        type(report.get("version")) is not int
        or report["version"] != 1
        or not isinstance(sets, dict)
        or not isinstance(rows, list)
        or not rows
    ):
        raise ValueError("expected stage.json with its original sets")
    name = TypeAdapter(Name)
    projects, expected = {}, {}
    cursor = 0
    takes = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid stage shot")
        world = name.validate_python(row.get("world"))
        key = name.validate_python(row.get("shot"))
        for k in ("local", "film"):
            span = row.get(k)
            if not isinstance(span, list) or len(span) != 2 or any(type(x) is not int for x in span):
                raise ValueError(f"{world}/{key}: invalid {k} frame range")
        a, b = row["local"]
        if a < 0 or b - a < 2 or row["film"] != [cursor, cursor + b - a]:
            raise ValueError(f"{world}/{key}: invalid stage timing")
        takes.append(Take(world, key, a, b, cursor))
        cursor += b - a
    if (
        type(report.get("fps")) is not int
        or type(report.get("frames")) is not int
        or report["frames"] != cursor
        or set(sets) != {t.world for t in takes}
    ):
        raise ValueError("stage timing or set list does not match the shots")
    for world, info in sets.items():
        if not isinstance(info, dict):
            raise ValueError(f"{world}: invalid set record")
        cuts = [r for r in rows if r["world"] == world]
        project = original_project(path.parent, world, info, cuts)
        if project.scene.fps != report["fps"]:
            raise ValueError(f"{world}: stage fps differs from source")
        projects[world] = project
        # Older stages have no frame hashes. Replay their actual sets too.
        for fmt in FORMATS:
            try:
                checks = info["checks"][fmt]
                items = checks["shots"]
                if checks["source"] != project.identity or len(items) != len(cuts):
                    raise ValueError(f"{world}/{fmt}: inconsistent stage camera checks")
                for cut, item in zip(cuts, items, strict=True):
                    shot = cut["shot"]
                    if item["shot"] != shot or item["frames"] != cut["local"][1] - cut["local"][0]:
                        raise ValueError(f"{world}/{shot}: inconsistent stage camera timing")
                    if "camera_sha256" in item:
                        expected[world, shot, fmt] = item["camera_sha256"]
            except (TypeError, KeyError) as err:
                raise ValueError(f"{world}/{fmt}: invalid stage camera checks") from err
    if expected and len(expected) != 2 * len(rows):
        raise ValueError("incomplete stage camera digests")
    return Source(report["fps"], takes, projects, expected)


def _source(path):
    path = Path(path).expanduser().resolve()
    if path.is_dir() and not (path / "studio/scene.yaml").is_file() and (path / "stage.json").is_file():
        path = local(path, "stage.json")
    if path.is_file():
        data = read(path)
        if isinstance(data, dict) and "sets" in data:
            if "shots" in data or path.name == "stage.json":
                return _stage(path, data)
            plan = Production.model_validate(data)
            if any(s.coverage for s in plan.sets.values()):
                raise ValueError("compare the assembled camera sets after coverage planning")
            projects = {k: Project(local(path.parent, v.project)) for k, v in plan.sets.items()}
            edit = Edit(plan, projects, None)
            takes = [
                Take(s.world, s.original, s.offset, s.offset + s.frames, edit.spans[s.id][0])
                for s in edit.scene.shots
            ]
            return Source(edit.scene.fps, takes, projects, {})
    p = Project(path)
    return Source(
        p.scene.fps, [Take("set", k, a, b, a) for k, (a, b) in p.rig.spans.items()], {"set": p}, {}
    )


# Offsets in quality.camera_bytes. Zero numerical distance may still mean distinct signed zeros.
_FIELDS = (
    ("eye_m", 0, 3),
    ("aim_m", 3, 6),
    ("ahead", 6, 9),
    ("up", 9, 12),
    ("fov_deg", 12, 13),
    ("focus_m", 13, 14),
    ("aperture_radius_m", 14, 15),
    ("ev", 15, 16),
)


def _deltas(left, right):
    a, b = struct.unpack("<16d", left), struct.unpack("<16d", right)
    return {
        label: math.dist(a[i:j], b[i:j])
        for label, i, j in _FIELDS
        if left[8 * i : 8 * j] != right[8 * i : 8 * j]
    }


def _poses(rig, t, shot, formats):
    matrices = rig.matrices(t)
    return {f: camera_bytes(rig.camera(t, f == "9x16", shot, matrices)) for f in formats}


def _track(take, sources, formats, profile, grid):
    rigs = [s.sets[take.world].rig for s in sources]
    hashes = {
        (fmt, k): [hashlib.sha256(), hashlib.sha256()] for fmt in formats for k in ("frame", "sample")
    }
    tracks = {
        fmt: dict(
            world=take.world,
            shot=take.shot,
            format=fmt,
            local=[take.start, take.stop],
            film=[take.film, take.film + take.stop - take.start],
            frames_different=0,
            samples_different=0,
            first_difference=None,
            max_delta={},
        )
        for fmt in formats
    }
    for i in range(take.start, take.stop):
        _, times = exposure_times(take.start, take.stop, i, profile, grid)
        base = [_poses(r, i, take.shot, formats) for r in rigs]
        for j, t in enumerate((i, *times)):
            kind = "sample" if j else "frame"
            poses = base if t == i else [_poses(r, t, take.shot, formats) for r in rigs]
            for fmt, row in tracks.items():
                a, b = poses[0][fmt], poses[1][fmt]
                pair = hashes[fmt, kind]
                pair[0].update(a)
                pair[1].update(b)
                if a == b:
                    continue
                row[kind + "s_different"] += 1
                delta = _deltas(a, b)
                for k, v in delta.items():
                    row["max_delta"][k] = max(v, row["max_delta"].get(k, 0.0))
                if row["first_difference"] is None:
                    row["first_difference"] = dict(
                        world=take.world,
                        shot=take.shot,
                        format=fmt,
                        frame=i,
                        film_frame=take.film + i - take.start,
                        local_time=t,
                        sample=j or None,
                        delta=delta,
                    )
    for fmt, row in tracks.items():
        key = (take.world, take.shot, fmt)
        for side, source in enumerate(sources):
            frame_hash = hashes[fmt, "frame"][side].hexdigest()
            if key in source.expected and source.expected[key] != frame_hash:
                raise ValueError(
                    f"{take.world}/{take.shot}/{fmt}: stage camera digest does not match playback"
                )
            row["revised" if side else "original"] = dict(
                camera_sha256=frame_hash, samples_sha256=hashes[fmt, "sample"][side].hexdigest()
            )
        row["same"] = row["first_difference"] is None
        yield row


def compare_cameras(original, revised, format="both", count=1, shutter=144.0):
    """Check every integral pose as well as every pose actually sampled within its exposure."""
    profile = Profile(samples=count, shutter=shutter)
    grid = samples(profile.samples)
    formats = FORMATS if format == "both" else (format,)
    if any(f not in FORMATS for f in formats):
        raise ValueError("use both, 16x9 or 9x16")
    a, b = _source(original), _source(revised)
    if a.fps != b.fps or a.takes != b.takes:
        raise ValueError("camera-check requires the same fps, sets, shots, order and timing")
    for take in a.takes:
        for s in (a, b):
            for f in formats:
                if (take.shot, f == "9x16") not in s.sets[take.world].rig.lenses:
                    raise ValueError(f"{take.world}/{take.shot}: missing {f} camera")
    tracks = [r for t in a.takes for r in _track(t, (a, b), formats, profile, grid)]
    frames = sum(t.stop - t.start for t in a.takes)
    failures = [r["first_difference"] for r in tracks if not r["same"]]
    first = min(failures, key=lambda v: (v["film_frame"], v["sample"] or 0), default=None)
    return dict(
        ok=not failures,
        same=not failures,
        fps=a.fps,
        frames=frames,
        samples=count,
        shutter=shutter,
        formats=list(formats),
        frame_checks=len(formats) * frames,
        sample_checks=len(formats) * frames * count,
        first_difference=first,
        frames_different=sum(r["frames_different"] for r in tracks),
        samples_different=sum(r["samples_different"] for r in tracks),
        sources={k: dict(original=v.identity, revised=b.sets[k].identity) for k, v in a.sets.items()},
        tracks=tracks,
    )
