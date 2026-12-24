"""Lightweight cue sheet from the resolved rig, before or after a render."""

import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

from .choreography import Choreography, Schedule
from .director import Direction, map_frame
from .io import PACKAGE, dumps, local, read, write
from .spec import Axle, PathMotion


def source_marks(p):
    doc = read(p.file)
    if not doc.get("choreography"):
        return {}
    cuts = [(s["id"], s["frames"]) for s in doc.get("shots", [])]
    marks = Schedule(Choreography.model_validate(doc["choreography"]), cuts).marks
    direct = local(p.root, "studio/direct.yaml")
    if p.file.name == "scene.yaml" and direct.is_file():
        if Direction.model_validate(read(direct)).timing == "stretch":
            source = [SimpleNamespace(frames=n) for _, n in cuts]
            marks = {name: map_frame(t, source, p.scene.shots) for name, t in marks.items()}
    return {k: v for k, v in marks.items() if v < p.scene.length}


def sheet(p):
    """Report inclusive ranges. Clip length is the selected interval, even during holds."""
    rig, scene = p.rig, p.scene
    result = dict(
        id=scene.id,
        title=scene.title,
        frames=scene.length,
        fps=scene.fps,
        marks=source_marks(p),
        shots=[],
        tracks=[],
    )

    def add(kind, target, first, last, **info):
        if first < scene.length:
            result["tracks"].append(
                dict(kind=kind, target=target, first=first, last=min(scene.length - 1, last), **info)
            )

    for shot in scene.shots:
        first, stop = rig.spans[shot.id]
        result["shots"].append(dict(id=shot.id, first=first, last=stop - 1, note=shot.note))
        for name, camera in ((shot.id, shot.camera), (shot.id + " 9×16", shot.portrait)):
            if not camera or (name != shot.id and camera.window == shot.camera.window):
                continue
            w = camera.window
            start = round(w.start * (shot.frames - 1)) if w else 0
            end = round(w.end * (shot.frames - 1)) if w else shot.frames - 1
            add("camera", name, first + start, first + end)
    for obj in rig.order:
        if obj.id in rig.crowds:
            spec = rig.crowds[obj.id].spec
            keys = sorted(
                {
                    spec.start(cue, i) + offset
                    for i in range(spec.count)
                    if i not in spec.reserved
                    for cue in (*spec.advances, *spec.walks)
                    for offset in (0, cue.duration)
                    if spec.start(cue, i) + offset < scene.length
                }
            )
            add(
                "crowd",
                obj.id,
                0,
                scene.length - 1,
                count=spec.count - len(spec.reserved),
                formation=spec.formation,
                speed_m_s=spec.speed_m_s,
                keys=keys,
            )
        if obj.id in rig.cloths:
            spec = rig.cloths[obj.id].spec
            keys = [
                k
                for g in spec.gusts
                for k in (g.frame, g.frame + g.duration // 2, g.frame + g.duration - 1)
            ]
            add(
                "cloth",
                obj.id,
                0,
                scene.length - 1,
                fabric=spec.fabric,
                pin=spec.pin,
                keys=keys,
                gusts=[g.model_dump() for g in spec.gusts],
            )
        driver = obj.motion
        if isinstance(driver, Axle):
            driver = rig.ids[obj.attach.partition(":")[0]].motion
        if isinstance(driver, PathMotion):
            keys = [k.frame for k in driver.keys if k.frame < scene.length]
            kind = "axle" if isinstance(obj.motion, Axle) else "path"
            add(
                "title" if obj.asset == "kit.type@1" else kind,
                obj.id,
                driver.keys[0].frame,
                driver.keys[-1].frame,
                keys=keys,
            )
        elif driver:
            add(driver.type, obj.id, 0, scene.length - 1)
        if obj.id in rig.actors:
            actor = rig.actors[obj.id].spec
            if actor.performance is not None:
                act = actor.performance
                keys = sorted(
                    {
                        n
                        for cue in (*act.advances, *act.walks)
                        for n in (cue.frame, cue.frame + cue.duration)
                        if n < scene.length
                    }
                )
                if grip := act.reach:
                    events = (grip.start, grip.grip, grip.release, grip.end)
                    keys = sorted(set(keys).union(n for n in events if n is not None and n < scene.length))
                    add(
                        "grip",
                        obj.id,
                        grip.grip,
                        grip.release if grip.release is not None else scene.length - 1,
                        hand=grip.hand,
                        anchor=grip.target,
                    )
                add(
                    "crowd",
                    obj.id,
                    0,
                    scene.length - 1,
                    count=1,
                    formation="actor",
                    speed_m_s=act.speed_m_s,
                    keys=keys,
                )
            for name, turn in actor.turns.items():
                keys = [k.frame for k in turn.keys]
                add(
                    "joint",
                    obj.id,
                    keys[0],
                    keys[-1],
                    joint=name,
                    keys=[k for k in keys if k < scene.length],
                )
            cues = actor.cues
            for i, cue in enumerate(cues):
                stop = cues[i + 1].frame if i + 1 < len(cues) else scene.length
                add(
                    "clip",
                    obj.id,
                    cue.frame,
                    stop - 1,
                    clip=cue.clip,
                    blend=cue.blend,
                    **({"stride_m": cue.stride_m} if cue.stride_m else {}),
                )
    for circuit in scene.environment.circuits:
        if circuit.keys:
            keys = [k.frame for k in circuit.keys]
            add(
                "light",
                circuit.id,
                0 if circuit.keys[0].curve == "linear" else keys[0],
                keys[-1],
                keys=keys,
                levels=[k.level for k in circuit.keys],
                initial=circuit.initial,
            )
    for e in scene.effects:
        add("effect", e.id, e.start, e.stop - 1, effect=e.kind)
    return result


def timing(p, out=None, film=None):
    data = sheet(p)
    if film and not out:
        raise ValueError("use --timeline CueSheet.html with --film")
    if out:
        if out.suffix.lower() != ".html":
            raise ValueError("pass an .html path for the cue sheet")
        if film:
            from .delivery import measure

            film = Path(film).resolve(strict=True)
            meta = measure(film)
            if (
                meta["frames"] != data["frames"]
                or abs(meta["fps"] - data["fps"]) > 0.01
                or abs(meta["seconds"] - data["frames"] / data["fps"]) > 0.061
            ):
                raise ValueError("clip timing differs from the scene")
            try:
                data["film"] = quote(Path(os.path.relpath(film, out.resolve().parent)).as_posix())
            except ValueError:
                data["film"] = film.as_uri()
        html = (PACKAGE / "viewer/timing.html").read_text("utf-8")
        write(out, html.replace("/*TIMING*/null", dumps(data).replace("<", "\\u003c")))
        data["page"] = out
    return data
