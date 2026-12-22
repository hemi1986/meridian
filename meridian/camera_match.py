"""Verify the world-space camera path of an earlier stage on a revised set."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .director import Move
from .io import checksum, local, read
from .project import Project
from .quality import camera_bytes

FORMATS = ("16x9", "9x16")


@dataclass(frozen=True)
class FixedCamera:
    move: Move
    track: str


def original_tracks(root, name, info, rows):
    """Read an original 0.6.0 set if the report predates frame digests.

    The world and shot IDs come from the validated new board. Never follow
    a project path supplied by a report. Rig evaluation needs no GPU or mesh
    compilation. The original bundle remains read-only.
    """
    folder = local(root, f"sets/{name}")
    if not (folder / "studio/scene.yaml").is_file():
        raise ValueError(f"{name}: this older stage.json needs its original sets folder")
    p = Project(folder)
    if p.identity != info.get("source"):
        raise ValueError(f"{name}: the original camera source has changed since staging")
    if list(p.rig.spans) != [row["shot"] for row in rows]:
        raise ValueError(f"{name}: original shot order differs from the camera report")
    hashes = {}
    for row in rows:
        key = row["shot"]
        start, stop = p.rig.spans[key]
        if [start, stop] != list(row["local"]):
            raise ValueError(f"{name}/{key}: original timing differs from the camera report")
        pair = [hashlib.sha256(), hashlib.sha256()]
        for frame in range(start, stop):
            matrices = p.rig.matrices(frame)
            for tall, digest in enumerate(pair):
                digest.update(camera_bytes(p.rig.camera(frame, bool(tall), matrices=matrices)))
        hashes[key] = [d.hexdigest() for d in pair]
    return hashes


def expected_tracks(root, name, info, rows):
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
        return original_tracks(root, name, info, rows)
    if missing:
        raise ValueError(f"{name}: missing some camera digests")
    return result


def load_cameras(path, board, timeline):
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
        tracks = expected_tracks(path.parent, name, report["sets"][name], rows)
        locks[name] = {}
        for take in rows:
            key = take["shot"]
            try:
                pair = [Move.model_validate(take["lenses"][fmt]["move"]) for fmt in FORMATS]
            except (TypeError, KeyError, ValueError) as err:
                raise ValueError(f"{name}/{key}: invalid or missing paired camera moves") from err
            if any(move.target != take["target"] for move in pair):
                raise ValueError(f"{name}/{key}: different camera target in --cameras-from")
            locks[name][key] = tuple(FixedCamera(m, h) for m, h in zip(pair, tracks[key], strict=True))
    if checksum(path) != reference:
        raise ValueError("the --cameras-from report changed during loading")
    return locks, reference


def compare_tracks(name, checks, locks):
    for index, fmt in enumerate(FORMATS):
        for shot in checks[fmt]["shots"]:
            key = shot["shot"]
            if shot["camera_sha256"] != locks[key][index].track:
                raise ValueError(
                    f"{name}/{key}/{fmt}: camera differs from --cameras-from. "
                    "Check target pose, motion and focus. Omit the option for a new camera search"
                )
