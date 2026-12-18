"""Translation at the footage boundary. Nothing here owns or invokes an AI provider."""

import json
import math
import re
from pathlib import Path

from .delivery import atomic_copy, verify_video
from .io import HOME, checksum, local, read, write, write_json
from .spec import RENDER_ROLES

REVISION = "44634917f79dfed2470bbd58bc21d6020d0670d0"


def conform(data, name):
    from jsonschema import Draft202012Validator

    schema = json.loads(
        (HOME / "schemas" / "coreslopper" / f"{name}.schema.json").read_text(encoding="utf-8")
    )
    err = next(Draft202012Validator(schema).iter_errors(data), None)
    if err:
        raise ValueError(f"CoreSlopper {name} {err.json_path}: {err.message}")
    return data


def anchor(a, timing, cues=None):
    """Match resolveAnchor and its 50 ms tolerance. Never guess a library cue."""
    mode = a["type"]
    edge = a.get("edge", "start")

    def find(group, id):
        matches = [s for s in timing.get(group, []) if s["id"] == id]
        if len(matches) != 1:
            raise ValueError(f"missing or ambiguous {group} anchor {id}")
        return matches[0]

    if mode == "time":
        return_time = a["seconds"]
    else:
        if not timing:
            raise ValueError(f"{mode} requires timing.effective.json")
        if mode == "section":
            base = find("sections", a["id"])[edge]
        elif mode == "line":
            line = find("lines", a["id"])
            if edge == "cue":
                cue = (cues or {}).get(a["id"])
                if not cue or not cue.get("held") or cue.get("cue") is None:
                    raise ValueError(f"{a['id']} needs a resolved, held library cue in studio/cues.json")
                base = line["start"] + cue["cue"]
            else:
                base = line[edge]
        elif mode in ("word", "beat", "downbeat"):
            array = (
                find("lines", a["line"]).get("words", []) if mode == "word" else timing.get(mode + "s", [])
            )
            if not 0 <= a["index"] < len(array):
                raise ValueError(f"missing {mode} #{a['index']}")
            base = array[a["index"]][edge] if mode == "word" else array[a["index"]]
        else:
            raise ValueError(f"unsupported anchor type {mode}")
        return_time = base + a.get("offset", 0)
    if not math.isfinite(return_time):
        raise ValueError("anchor is not finite")
    if timing:
        end = timing["audio"]["duration"]
        if not -0.05 <= return_time <= end + 0.05:
            raise ValueError(f"time {return_time} outside audio")
        return min(end, max(0, return_time))
    return return_time


def frames_for(s, timing, fps, cues=None):
    a, b = (math.floor(anchor(s[edge], timing, cues) * fps + 0.5) for edge in ("start", "end"))
    if b <= a:
        raise ValueError(f"{s['id']} has no positive frame span")
    return a, b


def is_plate(shot):
    return shot.get("source") == "motion" and (shot.get("motion") or {}).get("component") == "MeridianPlate"


class Board:
    def __init__(self, root, fps=None):
        self.root = Path(root).resolve()
        src = local(self.root, "storyboard.yaml")
        self.data = conform(read(src), "storyboard")
        cfg = local(self.root, "project.yaml")
        self.master = None
        if cfg.exists():
            self.master = read(cfg)["formats"]["master"]
            master_rate = self.master.get("fps", 30)
            if fps and master_rate != fps:
                raise ValueError(f"fps mismatch, storyboard project needs {master_rate}")
            fps = master_rate
        if not fps:
            raise ValueError("provide fps or project.yaml formats.master.fps")
        self.fps = fps
        timing_path = local(self.root, self.data.get("timing", "timing.effective.json"))
        if (
            not timing_path.exists()
            and "timing" not in self.data
            and not local(self.root, "timing.overrides.json").exists()
        ):
            timing_path = local(self.root, "timing.json")
        self.timing = read(timing_path) if timing_path.exists() else None
        cues_path = local(self.root, "studio/cues.json")
        self.cues = read(cues_path) if cues_path.exists() else None
        self.shots = {}
        for s in self.data["shots"]:
            key = s["id"]
            if key in self.shots:
                raise ValueError(f"duplicate storyboard id {key}")
            if self.timing and not any(x["id"] == s["section"] for x in self.timing["sections"]):
                raise ValueError(f"{key} unknown section {s['section']}")
            self.shots[key] = s

    def span(self, name):
        if name not in self.shots:
            raise ValueError(f"missing storyboard shot {name}")
        return frames_for(self.shots[name], self.timing, self.fps, self.cues)

    def plan(self, scene, size=None, portrait=False):
        if self.fps != scene.fps:
            raise ValueError(f"need {self.fps} fps")
        if self.master and size:
            formats = [self.master]
            if portrait:
                formats = read(local(self.root, "project.yaml"))["formats"].get("derivatives", [])
            if not any(
                list(size) == [entry["width"], entry["height"]] and self.fps == entry.get("fps", self.fps)
                for entry in formats
            ):
                raise ValueError(
                    "size mismatch, render the specified CoreSlopper master or portrait format"
                )
        plan = []
        targets = set()
        for shot in scene.shots:
            key = shot.id
            a, b = self.span(key)
            s = self.shots[key]
            if b - a != shot.frames:
                raise ValueError(f"{key} needs {b - a} frames, recipe specifies {shot.frames}")
            if s.get("clipIn", 0) != 0:
                raise ValueError(f"{key} clipIn must be zero for frame-matched footage")
            if shot.layer is None and is_plate(s):
                field = "portrait" if portrait else "clip"
                values = s["motion"].get("local", {})
                target = values.get(field)
                if values.get("portrait") and values.get("portrait") == values.get("clip"):
                    raise ValueError(f"{key} requires separate camera plate paths")
            elif portrait:
                raise ValueError(f"{key} portrait delivery requires a MeridianPlate target")
            elif shot.layer is None:
                if s["source"] != "footage":
                    raise ValueError(f"{key} expected source footage or an explicit mixed layer")
                target = s.get("asset")
            else:
                layers = s.get("layers", [])
                if (
                    s["source"] != "mixed"
                    or shot.layer >= len(layers)
                    or layers[shot.layer]["type"] != "footage"
                ):
                    raise ValueError(f"{key} layer {shot.layer} must be a footage layer")
                target = layers[shot.layer].get("asset")
            if not re.fullmatch(r"assets/footage/[a-zA-Z0-9][a-zA-Z0-9._-]*\.mp4", target or ""):
                raise ValueError(f"{key} must target a flat assets/footage/*.mp4 file")
            local(self.root, target)
            if target.lower() in targets:
                raise ValueError(f"duplicate target {target}")
            targets.add(target.lower())
            plan.append(dict(shot=key, frames=b - a, board_range=[a, b], asset=target, layer=shot.layer))
        return plan


def board_for(project, section=None, plates=False, vertical=False):
    p = project
    shots = []
    for shot in p.scene.shots:
        a, b = p.rig.spans[shot.id]
        shots.append(
            dict(
                id=shot.id,
                section=section or p.scene.id,
                start=dict(type="time", seconds=a / p.scene.fps),
                end=dict(type="time", seconds=b / p.scene.fps),
                source="footage",
                description=shot.note,
                asset=f"assets/footage/{p.scene.id}-{shot.id}.mp4",
            )
        )
    if plates:
        for shot in shots:
            clip = shot.pop("asset")
            values = {"clip": clip}
            if vertical:
                values["portrait"] = clip[:-4] + "-9x16.mp4"
            shot.update(source="motion", motion=dict(component="MeridianPlate", local=values))
    return conform(dict(version=1, shots=shots), "storyboard")


def source_note(p, shot, manifest):
    lines = [
        f"# {p.scene.title} · {shot['shot']}",
        "",
        "Original 3D footage rendered locally with Meridian Studio. No recorded video is included.",
        "",
        f"- Recipe {manifest['source']}",
        f"- Render {manifest['key']}",
        f"- Source clip SHA-256 {manifest['clips'][shot['shot']]['sha256']}",
        f"- {shot['frames']} frames at {p.scene.fps} fps, H.264, no audio.",
        "",
        "## Asset credits",
        "",
    ]
    assets = [s for s in p.refs.values() if s["role"] in RENDER_ROLES]
    for r in assets:
        lines.append(f"- {r['credit']} {r['url'] or r['file']}")
    if not assets:
        lines.append("Procedurally authored materials.")
    return "\n".join(lines) + "\n"


def stage(p, folder, target=None):
    """Publish to a local footage directory. Never modify a board or clobber foreign clips."""
    from .delivery import RenderJob
    from .render import Profile

    target = Path(target or p.root).resolve()
    src = Path(folder).resolve()
    doc = read(local(src, "manifest.json"))
    profile = Profile(**doc["settings"])
    job = p.render_job(profile) if hasattr(p, "render_job") else RenderJob(p, profile)
    if doc["source"] != p.identity or doc["key"] != job.key or list(job.profile.size) != doc["size"]:
        raise ValueError("delivery is stale, render again before handing off")
    board = Board(target, p.scene.fps)
    if (doc["frames"], doc["fps"], doc["id"]) != (p.scene.length, p.scene.fps, p.scene.id):
        raise ValueError("manifest timeline does not match recipe")
    vertical = job.profile.portrait
    plan = board.plan(p.scene, doc["size"], portrait=vertical)
    suffix = "-9x16" if vertical else ""
    previous = local(target, f"studio/receipts/{p.scene.id}{suffix}.json")
    owned = read(previous)["files"] if previous.exists() else {}
    files = {}
    for s in plan:
        item = doc["clips"][s["shot"]]
        if item["range"] != list(p.rig.spans[s["shot"]]):
            raise ValueError("source shot range mismatch")
        clip = local(src, item["file"])
        if checksum(clip) != item["sha256"]:
            raise ValueError(f"checksum mismatch {clip.name}")
        verify_video(clip, doc["size"], board.fps, s["frames"])
        dest = local(target, s["asset"])
        for out in (dest, dest.with_suffix(".source.md")):
            rel = out.relative_to(target).as_posix()
            if out.exists() and checksum(out) != owned.get(rel):
                if out == dest and checksum(out) == item["sha256"]:
                    continue
                if out != dest and out.read_text(encoding="utf-8") == source_note(p, s, doc):
                    continue
                raise ValueError(f"preserving unrelated or user-modified file {rel}")
    for s in plan:
        item = doc["clips"][s["shot"]]
        dest = local(target, s["asset"])
        atomic_copy(local(src, item["file"]), dest)
        note = dest.with_suffix(".source.md")
        write(note, source_note(p, s, doc))
        for out in (dest, note):
            files[out.relative_to(target).as_posix()] = checksum(out)
    write_json(previous, dict(key=doc["key"], files=files, plan=plan))
    return dict(local=True, project=target, shots=plan, receipt=previous)
