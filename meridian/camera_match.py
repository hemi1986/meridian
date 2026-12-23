"""Verify the world-space camera path of an earlier stage on a revised set."""

import hashlib
import re
from dataclasses import dataclass
from functools import cache, partial
from pathlib import Path

from .director import Move
from .io import checksum, local, read
from .project import Project
from .quality import camera_bytes
from .spec import RigidMount

FORMATS = ("16x9", "9x16")


@dataclass(frozen=True)
class FixedCamera:
    move: Move
    track: str


def original_project(root, name, info, rows):
    """Use only the original sibling set named by the validated new board."""
    folder = local(root, f"sets/{name}")
    if not (folder / "studio/scene.yaml").is_file():
        raise ValueError(f"{name}: this older stage.json needs its original sets folder")
    p = Project(folder)
    if p.identity != info.get("source"):
        raise ValueError(f"{name}: the original camera source has changed since staging")
    if list(p.rig.spans) != [row["shot"] for row in rows]:
        raise ValueError(f"{name}: original shot order differs from the camera report")
    for row in rows:
        key = row["shot"]
        if list(p.rig.spans[key]) != list(row["local"]):
            raise ValueError(f"{name}/{key}: original timing differs from the camera report")
    return p


def original_tracks(p, rows):
    """Read an original 0.6.0 set if the report predates frame digests."""
    hashes = {}
    for row in rows:
        key = row["shot"]
        start, stop = p.rig.spans[key]
        pair = [hashlib.sha256(), hashlib.sha256()]
        for frame in range(start, stop):
            matrices = p.rig.matrices(frame)
            for tall, digest in enumerate(pair):
                digest.update(camera_bytes(p.rig.camera(frame, bool(tall), matrices=matrices)))
        hashes[key] = [d.hexdigest() for d in pair]
    return hashes


def mount_record(rig, matrices, move):
    """Preserve the actual unrounded basis. A null record denotes a live rig."""
    if move.fixed_mount is not None:
        return move.fixed_mount.model_dump()
    if not rig.static[move.target.partition(":")[0]]:
        return None
    points = {}
    if move.focus:
        for key in (move.focus.target, move.focus.source):
            if key and rig.static[key.partition(":")[0]]:
                points[key] = matrices[key][:3, 3].tolist()
    return RigidMount(rows=matrices[move.target][:3].tolist(), focus_points=points).model_dump()


def pin(move, mount):
    if mount is None:
        if move.fixed_mount:
            raise ValueError("inconsistent camera mount for a previously locked move")
        return move
    fixed = RigidMount.model_validate(mount)
    if move.fixed_mount and move.fixed_mount != fixed:
        raise ValueError("the mount of a previously locked move changed")
    # A static base is identical throughout the shot, including at lock_eye_at.
    return Move.model_validate(dict(move.model_dump(), fixed_mount=fixed, lock_eye_at=None))


def expected_tracks(name, info, rows, original):
    if not isinstance(info, dict):
        raise ValueError(f"{name}: expected the previous stage set")
    result = {row["shot"]: [] for row in rows}
    missing = 0
    for fmt in FORMATS:
        try:
            checks = info["checks"][fmt]
            items = checks["shots"]
            if not checks["ok"] or checks["warnings"] or checks["source"] != info["source"]:
                raise ValueError(f"{name}/{fmt}: the source must have passed the spatial check")
            if not isinstance(items, list) or len(items) != len(rows):
                raise ValueError(f"{name}/{fmt}: incomplete camera checks")
            for item, row in zip(items, rows, strict=True):
                key = row["shot"]
                if item["shot"] != key or item["frames"] != row["local"][1] - row["local"][0]:
                    raise ValueError(f"{name}/{fmt}/{key}: camera check timing differs")
                if "camera_sha256" not in item:
                    missing += 1
                    continue
                track = item["camera_sha256"]
                if not isinstance(track, str) or not re.fullmatch(r"[a-f0-9]{64}", track):
                    raise ValueError(f"{name}/{fmt}/{key}: invalid camera digest")
                result[key].append(track)
        except (KeyError, TypeError) as err:
            raise ValueError(f"{name}/{fmt}: missing source camera checks") from err
    if missing == 2 * len(rows):
        return original_tracks(original(), rows)
    if missing:
        raise ValueError(f"{name}: missing some camera digests")
    return result


def load_cameras(path, board, timeline, *, lock_mounts=False):
    """Return verified constraints keyed by world and shot, plus report identity."""
    path = Path(path).resolve()
    reference = checksum(path)
    report = read(path)
    if (
        not isinstance(report, dict)
        or report.get("version") != 1
        or not isinstance(report.get("sets"), dict)
    ):
        raise ValueError("--cameras-from expects a stage.json from a previous build")
    shots = report.get("shots")
    if (
        report.get("fps") != board.fps
        or set(report["sets"]) != set(board.sets)
        or not isinstance(shots, list)
        or len(shots) != len(timeline)
        or report.get("frames") != timeline[-1]["film"][1]
    ):
        raise ValueError("--cameras-from requires the same sets, shots, frame count and fps")
    keys = ("world", "shot", "local", "film", "target")
    for take, source in zip(timeline, shots, strict=True):
        if not isinstance(source, dict) or any(take[k] != source.get(k) for k in keys):
            raise ValueError(
                f"{take['shot']}: the set, shot order, timing or target differs from --cameras-from"
            )
    locks = {}
    for name in board.sets:
        rows = [s for s in shots if s["world"] == name]
        info = report["sets"][name]
        original = cache(partial(original_project, path.parent, name, info, rows))

        tracks = expected_tracks(name, info, rows, original)
        locks[name] = {}
        for take in rows:
            key = take["shot"]
            try:
                pair = [Move.model_validate(take["lenses"][fmt]["move"]) for fmt in FORMATS]
            except (TypeError, KeyError, ValueError) as err:
                raise ValueError(f"{name}/{key}: invalid or missing paired camera moves") from err
            if any(move.target != take["target"] for move in pair):
                raise ValueError(f"{name}/{key}: different camera target in --cameras-from")
            if lock_mounts:
                lenses = take["lenses"]
                recorded = ["mount" in lenses[fmt] for fmt in FORMATS]
                if all(recorded):
                    mounts = [lenses[fmt]["mount"] for fmt in FORMATS]
                elif any(recorded):
                    raise ValueError(f"{name}/{key}: incomplete camera mount pair")
                else:
                    rig = original().rig
                    matrices = rig.matrices(take["local"][0])
                    mounts = [mount_record(rig, matrices, m) for m in pair]
                pair = [pin(m, r) for m, r in zip(pair, mounts, strict=True)]
            locks[name][key] = tuple(FixedCamera(m, h) for m, h in zip(pair, tracks[key], strict=True))
    if checksum(path) != reference:
        raise ValueError("the --cameras-from report changed during loading")
    return locks, reference


def compare_tracks(name, checks, locks):
    for index, fmt in enumerate(FORMATS):
        for shot in checks[fmt]["shots"]:
            key = shot["shot"]
            if shot["camera_sha256"] != locks[key][index].track:
                move = locks[key][index].move
                hint = (
                    "For moved static anchors try --lock-mounts"
                    if move.fixed_mount is None
                    else "Check the original focus, motion and camera mount"
                )
                raise ValueError(f"{name}/{key}/{fmt}: camera differs from --cameras-from. {hint}")
