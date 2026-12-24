"""Compile a timed story and study photographs to an editable, traceable shoot."""

import math
import tempfile
from pathlib import Path

from . import composition
from .artdirection import Guide, close_view, describe, mooring, pin_plan, seen
from .briefing import source_file
from .catalog import recipe
from .generators.landscape import channel
from .inscriptions import direction
from .io import PACKAGE, checksum, dumps, read, write, write_json, write_yaml
from .palette import import_studies, palette
from .prop_library import bind_props
from .scenery import Arrangement
from .staging import Storyboard, stage


def motion(text, index):
    for mode, pattern in (
        ("hold", "still statisch* unbewegt* locked fixed static"),
        ("depart", "rueckwaerts zurueckweichen* zurueck entfernen* retreat pullback away"),
        ("cross", "seitwaerts vorbei seitlich* lateral* track* sideways"),
        (
            "approach",
            "annaeher* naeher hinein durch vorwaerts approach* push* through toward* enter*",
        ),
        ("crane", "hoeher aufwaerts kranfahrt* crane rise rises"),
        ("orbit", "umrundet umkreis* bogen kreist orbit* arc"),
        ("approach", "langsam*"),
    ):
        if seen(text, pattern):
            return mode
    return ("approach", "cross", "hold", "orbit")[index % 4]


def passage(depth, inverse=False):
    """Match wide and tall trajectories exactly by fitting the same physical distances."""
    end = depth * 0.61
    start = depth + 5.19
    pitch = 4.79
    fov, fill = 48.5, 0.72
    distance = end / math.cos(math.radians(pitch))

    def radius(tall):
        degrees = min(82, fov * 1.35) if tall else fov
        tangent = math.tan(math.radians(degrees) / 2) * fill * (9 / 16 if tall else 1)
        return distance * math.sin(math.atan(tangent))

    return dict(
        mode="depart" if inverse else "approach",
        yaw=0,
        pitch=pitch,
        travel=start / end - 1,
        fov=fov,
        fill=fill,
        radius=radius(False),
        bias=(0, 0, 0),
        arc=0,
        pitch_arc=0,
        portrait=dict(radius=radius(True)),
        window=dict(start=0, end=0.93),
    )


def river_lens(course, target):
    """Aim from the actual upstream centreline, never from a fixed compass bearing.

    The surface of an open terrain mesh only has thickness at its top. A
    collision test alone cannot tell a buried camera from an open view.
    """
    c = course.model_dump()
    x, y, radius = channel(c, course.z)
    reach = min(1.71, radius * 2.39, course.length * 0.29)
    eye, level, _ = channel(c, course.z - reach)
    delta = eye - x
    elevation = level - y + min(0.493, 0.247 + radius * 0.31)
    length = math.hypot(reach, delta, elevation)
    yaw = math.degrees(math.atan2(delta, -reach))
    pitch = math.degrees(math.asin(elevation / length))
    fov, fill = 47, 0.61

    def size(ratio, angle):
        return length * math.sin(math.atan(math.tan(math.radians(angle) / 2) * ratio * fill))

    wide = size(1, fov)
    tall = size(9 / 16, fov * 1.35)
    return dict(
        target=target,
        radius=wide,
        yaw=yaw,
        pitch=pitch,
        arc=3.1,
        pitch_arc=3,
        travel=min(0.81, radius * 0.57 / wide),
        fov=fov,
        fill=fill,
        iris_mm=8.4,
        must_see=[target],
        portrait=dict(radius=tall),
    )


def crossing(text):
    """Distinguish a camera movement from light coming through an opening."""
    if seen(text, "zurueck gegenblick* reverse nah close* macro*"):
        return False
    if seen(text, "hinein enter enters entering exit exits exiting hindurch ins hereinkommen"):
        return True
    if not seen(text, "durch through"):
        return False
    if seen(text, "licht lichtstrahl* light sunlight morninglight schatten* shadow* regen rain"):
        return seen(text, "gang fahrt kamerafahrt* gehen geht folgt move* push* walk* pass* dolly*")
    return True


def subject(a, beat, text):
    if beat.get("composition_target") in a.items:
        return beat["composition_target"]
    order = [k for k in beat["words"] if k in a.items]
    for prop in (k for k in order if k in a.props):
        if all(o in (prop, a.audit[prop]["support"]) for o in order):
            return prop
    if (
        "dossier" in order
        and close_view(text)
        and seen(text, "aufdruck* aufschrift* schriftzug* etikett* beschriftung* label* inscription*")
    ):
        return "dossier"
    if a.setting == "shore" and order:
        if close_view(text):
            framing = [k for k in order if k not in ("lake", "ridge")]
            if framing:
                return framing[0]
        if "gate" in order:
            return "gate"
        if "pier" in order:
            return "pier"
        return order[0]
    if "shrine" in order and "gate" in order:
        return "shrine"
    if "house" in order and seen(text, "schiebetuer* tuer* doorway* inside* shoji* veranda*"):
        if crossing(text):
            return "house"
    # Ground, scattered leaves and the forest are ordinarily context.
    ordered = [k for k in order if k not in ("ground", "leaves", "forest", "rock")]
    if ordered or order:
        return (ordered or order)[0]
    if a.primary in a.items:
        return a.primary
    if not a.items:
        raise ValueError("no subject after exclusions. Choose objects via --guide")
    return next(iter(a.items))


def shore_lens(a, key, text, close):
    if key == "gate":
        p = a.specs[key]
        if close and seen(text, "wasserlinie* wasserstand* wasserfleck* waterline tide*"):
            return dict(
                target="gate:waterline",
                radius=0.286,
                pitch=11,
                yaw=54,
                arc=16,
                pitch_arc=4,
                fov=38,
                fill=0.67,
                iris_mm=5.1,
                travel=0.16,
                must_see=["gate:waterline"],
            )
        if close:
            return dict(
                target="gate:right",
                radius=0.524,
                pitch=1,
                yaw=32,
                arc=28,
                pitch_arc=7,
                fov=42,
                fill=0.61,
                iris_mm=8.2,
                must_see=["gate:right"],
            )
        # Derive a common framing from real post spacing and roof height.
        # Leave breathing room beyond the arch for the reflected sky.
        h = p.height
        half = p.opening * 0.5 + 0.356 * h
        scale = max(h / 4.52, half / 3.08)
        return dict(
            target="gate:opening",
            bias=(2.18 * scale, -0.126 * h, -0.36 * scale),
            yaw=13,
            pitch=1.16,
            radius=2.69 * scale,
            fov=40,
            fill=0.6,
            arc=7,
            pitch_arc=1.92,
            iris_mm=5.4,
            travel=0.149,
            sweep=9,
            must_see=["gate:left", "gate:right", "gate:cap"],
            safe_margin=0.073,
            portrait=dict(
                radius=2.44 * scale, bias=(0.56 * scale, 0.036 * h, -0.033 * scale), pitch=-1.85, yaw=11
            ),
        )
    if key == "pier":
        if (
            close
            and a.specs[key].line
            and (mooring(text) or seen(text, "tau* seil* hanf* schlinge* knoten* cord* rope* knot* hemp*"))
        ):
            return dict(
                target="pier:tie",
                pitch=11,
                yaw=151,
                radius=0.206,
                arc=14,
                pitch_arc=5,
                travel=0.169,
                iris_mm=4.36,
                fov=36,
                must_see=["pier:tie"],
            )
        if close:
            return dict(
                target="pier:edge",
                bias=(0.16, 0, 0.26),
                radius=0.239,
                pitch=24,
                yaw=15,
                arc=31,
                pitch_arc=8,
                iris_mm=6.9,
                fov=42,
            )
        return dict(
            target="pier:edge",
            bias=(0, 0.26, 0.61),
            yaw=16,
            pitch=12,
            arc=20,
            pitch_arc=5,
            radius=min(1.43, a.specs[key].length * 0.31),
            fill=0.65,
            fov=51,
            iris_mm=7,
        )
    if key == "ridge":
        # Face the distant bank from lake level. Target an actual point of
        # relief instead of the centre of the full 360 degree footprint.
        return dict(
            target="ridge:shore",
            radius=0.192 * a.specs[key].radius,
            yaw=0,
            pitch=-4.0,
            arc=9,
            pitch_arc=1.4,
            travel=0.066,
            fov=34,
            fill=0.63,
            portrait=dict(radius=0.148 * a.specs[key].radius),
        )
    if close:
        return dict(
            target="lake:ripple",
            bias=(1.61, 0, 1.08),
            radius=0.316,
            yaw=7,
            pitch=13,
            arc=26,
            pitch_arc=4,
            iris_mm=3.0,
            fov=40,
            travel=0.21,
        )
    return dict(
        target="lake:ripple",
        radius=2.18,
        bias=(0.347, 0.696, 0),
        yaw=2,
        pitch=5,
        fov=48,
        arc=12,
        pitch_arc=4,
        iris_mm=6.2,
    )


def room_lens(a, beat, text, i, override, target):
    """Frame a local feature on the hall, with the camera on its room side."""
    from .generators.reading import Plan

    shell = a.analysis.get("architecture", {})
    anchor = target.partition(":")[2] or "center"
    plan = Plan(a.width, a.depth, a.height)
    custom = shell.get("asset") == "room.plan@1"
    if not (
        anchor in shell["anchors"]
        if custom
        else shell.get("asset") == "room.archive@1" and anchor in plan.landmarks(shell.get("windows"))
    ):
        raise ValueError(f"{beat['shot']}: no anchor hall:{anchor} on this room")
    close = close_view(text)
    mode = motion(text, i)
    lens = dict(
        target=f"hall:{anchor}",
        mode=mode,
        radius=0.76,
        fill=0.74,
        yaw=13 if i % 2 == 0 else -16,
        pitch=6,
        sweep=12,
        travel=0.16 if mode in ("approach", "depart") else 0.69,
        fov=48,
        arc=21,
        pitch_arc=5,
        iris_mm=5.1,
    )
    if custom:
        rooms = shell["plan"]["rooms"]
        item = shell["plan"]["openings"].get(anchor) or shell["plan"]["services"].get(anchor)
        name = item["room"] if item else ("main" if anchor == "center" else anchor)
        w, d = rooms[name]["size"]
        if item:
            depth = d if item["side"] in ("front", "back") else w
            r = 0.36 if close else min(1.13, 0.44 + 0.29 * item["width"])
            lens.update(
                radius=min(r, depth * 0.215),
                pitch=-4 if item["kind"] in ("window", "cable", "pipes") else 6,
                fov=49 if close else 57,
                yaw=0,
                arc=15,
                travel=0.12,
            )
            if beat.get("opening_view") == "through":
                other = next(k for k in shell["connections"][anchor] if k != name)
                space = rooms[other]["size"][int(item["side"] in ("front", "back"))]
                lens.update(yaw=180, radius=min(item["width"] * 0.282, space * 0.205), pitch=9, arc=5)
            elif beat.get("opening_view") == "towards":
                lens.update(radius=min(depth * 0.22, 1.96), pitch=4, arc=10)
        else:
            lens.update(
                radius=min(1.42, max(w, d) * 0.114, min(w, d) * 0.29),
                fov=62,
                yaw=0,
                pitch=3,
                arc=14,
                travel=0.12,
            )
    elif anchor == "center":
        # Portrait has a narrower horizontal field. Limit the entire dolly by
        # the distance to the walls, even in a 6 m square room.
        radius = min(1.81, min(a.width, a.depth) * 0.136)
        lens.update(fov=61, fill=0.76, radius=radius, yaw=16, pitch=5, arc=24, pitch_arc=4)
    elif anchor == "index":
        lens.update(radius=0.122 if close else 0.316, pitch=16, fov=34 if close else 42, iris_mm=2.7)
    elif anchor == "shelves":
        lens.update(radius=0.234 if close else 0.876, yaw=21, pitch=3, fov=36 if close else 50)
    elif anchor == "entrance":
        lens.update(radius=0.382 if close else 1.099, fov=54, yaw=-9, pitch=4)
    elif anchor.endswith("_window"):
        lens.update(radius=0.32 if close else 0.957, pitch=-5, yaw=22, fov=54)
    if override:
        edits = override.model_dump(exclude_none=True, exclude={"target"})
        if "portrait" in edits and "portrait" in lens:
            edits["portrait"] = {**lens["portrait"], **edits["portrait"]}
        lens.update(edits)
    return lens


def frame(a, beat, text, i):
    override = a.guide.shots.get(beat["shot"])
    target = override.target if override else None
    if not target and (anchor := beat.get("architecture")):
        target = f"hall:{anchor}"
    if target and target.partition(":")[0] == "hall":
        return room_lens(a, beat, text, i, override, target)
    if target and any(target.partition(":")[0] in title.names() for title in a.guide.titles):
        # A requested close-up tracks the actual word. Coverage measures its final mesh in each format.
        if target.partition(":")[2] not in ("", "front", "back"):
            raise ValueError(f"{beat['shot']}: unknown lettering anchor {target}")
        lens = dict(mode="hold", yaw=0, pitch=11, fill=0.81, fov=26, arc=14, pitch_arc=11, front_deg=32)
        lens.update(override.model_dump(exclude_none=True))
        return lens
    key = subject(a, beat, text)
    if override and override.target:
        key = override.target.partition(":")[0]
    who = key
    if key not in a.items:
        # Repeated placements receive suffixed IDs in venue.expand.
        group, _, index = key.rpartition("-")
        if not (index.isdigit() and group in a.items and 1 <= int(index) <= a.audit[group].get("count", 1)):
            raise ValueError(f"{beat['shot']}: no object {key}")
        key = group
    elif a.audit[key].get("count", 1) > 1:
        who = f"{key}-001"
    close = close_view(text)
    mode = motion(text, i)
    lens = dict(
        target=who,
        mode=mode,
        yaw=16 if i % 2 == 0 else -22,
        pitch=19,
        sweep=11.0,
        travel=0.19 if mode in ("approach", "depart") else 0.48,
        fov=38 if close else 46,
        fill=0.72 if close else 0.6,
        arc=48,
        pitch_arc=12,
        iris_mm=5.8 if close else 7.3,
    )
    if key in a.props:
        anchor = a.guide.props[key].anchor
        if anchor:
            lens.update(target=f"{who}:{anchor}")
        if a.audit[key]["support"] in a.shelves:
            lens.update(pitch=27, yaw=166 if "house" in a.rooms else 17, arc=38, pitch_arc=11)
    elif a.setting == "shore" and key in ("gate", "pier", "lake", "ridge"):
        lens.update(**shore_lens(a, key, text, close))
    elif key == "house":
        door = seen(text, "schiebetuer* tuer* schwelle* shoji* doorway* door* veranda*")
        if door and crossing(text):
            if a.specs[key].opening < 0.57:
                raise ValueError(f"{beat['shot']}: crossing needs a clear opening of at least 0.57 m")
            lens.update(
                target=f"{who}:inside", **passage(a.rooms["house"][-1], seen(text, "rueckwaerts exit*"))
            )
        elif door:
            reverse = seen(text, "zurueck gegenblick* reverse innen inside")
            lens.update(
                target=f"{who}:door",
                yaw=183 if reverse else 3,
                pitch=5,
                radius=0.67 if reverse else 1.09,
                arc=21,
                pitch_arc=5,
            )
        else:
            lens.update(
                target=f"{who}:door",
                bias=(0, 1.17, -0.75),
                yaw=-22,
                pitch=17,
                fov=50,
                radius=3.63,
                arc=29,
                pitch_arc=6,
                travel=0.188,
                must_see=[f"{who}:ridge", f"{who}:gutter"],
            )
    elif key == "shrine":
        lens.update(
            target=f"{who}:bell",
            radius=2.06,
            pitch=-3.6,
            yaw=0,
            bias=(0, -0.39, 0),
            arc=6,
            pitch_arc=5,
            fill=0.64,
            fov=41,
            travel=0.244,
            iris_mm=12.8,
        )
        if "gate" in a.items:
            lanterns = [
                k for k in ("lantern", "lantern-2") if k in a.items and a.audit[k]["support"] == "world"
            ]
            lens.update(
                include=["gate", *lanterns],
                must_see=[f"{who}:bell", *(f"{k}:front" for k in lanterns)],
                safe_margin=0.046,
            )
    elif key == "gate":
        lens.update(target=f"{who}:passage", radius=1.86, pitch=3, yaw=1, arc=19, pitch_arc=5)
    elif key == "brook":
        lens.update(**river_lens(a.specs[key].course, f"{who}:rapid"))
    elif key == "bridge":
        lens.update(radius=1.97, pitch=13, arc=36, pitch_arc=9)
    elif key == "forest":
        lens.update(radius=2.61, bias=(0, 3.74, -1.32), pitch=4, fov=58)
    elif key == "ground":
        lens.update(radius=0.98, pitch=41, bias=(0, -0.34, 3.52))
    elif key == "houseglass":
        if seen(text, "zurueck reverse gegenblick*"):
            lens.update(
                target=f"{who}:door", mode="hold", radius=1.78, yaw=183, pitch=6, arc=19, pitch_arc=6
            )
        elif crossing(text):
            lens.update(target=f"{who}:inside", **passage(a.depth * 0.48))
        else:
            lens.update(target=f"{who}:door", radius=3.07, pitch=11, arc=24)
    elif key == "table":
        lens.update(target=f"{who}:top", pitch=21, radius=0.58 if close else 0.952, arc=56)
    elif key == "pump" and seen(text, "druck* manometer* gauge* dial*"):
        lens.update(target=f"{who}:dial", radius=0.124, pitch=6, yaw=8, arc=29, pitch_arc=5)
    elif a.items[key]["asset"] == "set.dossier@1":
        lens.update(pitch=38, yaw=12, arc=26, pitch_arc=5)
        if close:
            lens.update(
                target=f"{who}:label",
                radius=0.076,
                fill=0.73,
                yaw=-4,
                pitch=47,
                arc=14,
                sweep=9,
                travel=0.22,
                fov=31,
                iris_mm=1.9,
            )
            if a.specs[key].inscription and (
                not override or not override.target or override.target == f"{who}:label"
            ):
                lens["must_see"] = [f"{who}:{edge}" for edge in ("label", "label_left", "label_right")]
    elif a.items[key]["asset"] == "set.pencil@1":
        lens.update(pitch=36, yaw=32, arc=30, pitch_arc=7, iris_mm=2.2, fov=28 if close else 36)
        if close and seen(text, "spitze* bleistiftspitze* point tip"):
            lens.update(target=f"{who}:tip", radius=0.032, pitch=29, yaw=62, sweep=7, travel=0.25, fov=13)
    elif key in (
        "ledger",
        "crock",
        "mug",
        "jar",
        "pot",
        "tools",
        "tap",
        "lamp",
        "oil",
        "bottle",
        "tumbler",
        "glassjar",
        "paper",
    ):
        lens.update(pitch=27, yaw=166 if "house" in a.rooms else 17, arc=38, pitch_arc=11)
        if key == "crock" and "house" in a.rooms:
            lens.update(radius=0.142, pitch=22.5, arc=19, pitch_arc=6, iris_mm=7.6, yaw=152)
    if override:
        edits = override.model_dump(exclude_none=True)
        if "target" in edits:
            _, sep, socket = edits["target"].partition(":")
            edits["target"] = who + sep + socket
        if edits and "portrait" in lens and set(edits) & {"radius", "fill", "fov"}:
            del lens["portrait"]
        lens.update(edits)
    asset = recipe(a.items[key]["asset"])
    _, _, socket = lens["target"].partition(":")
    # A custom framing radius turns off coverage's automatic centre estimate.
    # On a newly sourced prop its mounting point may be far below the subject.
    model = a.props.get(key, {})
    if (
        not socket
        and "radius" in lens
        and "bias" not in lens
        and ("provenance" in model or model.get("params", {}).get("origin") == "foot")
        and "center_m" in model
    ):
        lens["bias"] = model["center_m"]
    available = a.props[key]["anchors"] if key in a.props else asset.anchors(a.specs[key])
    if socket and socket not in available:
        raise ValueError(f"{beat['shot']}: missing anchor {lens['target']} on {a.items[key]['asset']}")
    return lens


def storyboard(a, observations=()):
    marked, lookup = composition.collect(a.guide, observations)
    rows = []
    seen_refs = {s for entry in a.items.values() for s in entry["refs"]}
    seen_refs.update(note["id"] for note in observations if note.get("screens"))
    unused = [im.id for im in a.doc.studies if im.id not in seen_refs]
    for i, (beat, shot) in enumerate(zip(a.analysis["beats"], a.doc.shots, strict=True)):
        setup = frame(a, beat, direction(shot.text), i)
        refs = composition.resolve(
            a.guide,
            a.analysis,
            beat["shot"],
            direction(shot.text),
            setup,
            marked.get(beat["shot"], {}),
            lookup,
        )
        ids = {setup["target"].partition(":")[0], *beat["words"]}
        names = [
            *setup.get("must_see", []),
            *setup.get("left_of", ()),
            *setup.get("portrait", {}).get("must_see", []),
            *setup.get("span", {}).get("anchors", []),
            *setup.get("portrait", {}).get("span", {}).get("anchors", []),
        ]
        for name in [*ids, *(v.partition(":")[0] for v in names)]:
            group, _, index = name.rpartition("-")
            if name in a.props:
                ids.add(name)
            elif group in a.props and index.isdigit():
                ids.add(group)
        refs.update(r for k in ids if k in a.items for r in a.items[k]["refs"])
        if not i:
            refs.update(unused)
        rows.append(
            dict(
                shot=beat["shot"],
                world="set",
                frames=shot.frames[1] - shot.frames[0],
                note=shot.text,
                refs=sorted(refs),
                **setup,
            )
        )
    return Storyboard(
        version=1,
        id=a.doc.id,
        title=a.doc.title,
        fps=a.doc.fps,
        brief="brief.json",
        sets={"set": "venue.yaml"},
        shots=rows,
    )


def compile_set(root, doc, roles, guide, folder=None, *, source=None):
    if source is not None:
        arrangement = source.plan(root, doc, roles, guide)
        analysis, colors, observations = arrangement.analysis, arrangement.palette, arrangement.observations
        venue = source.venue
        portable = guide
        if arrangement.props:
            portable = guide.model_copy(update={"props": arrangement.guide.props})
        source.copy_venue(root)
    else:
        analysis = describe(doc, source_file(root / "Storyboard.md"), guide)
        guide = pin_plan(guide, analysis)
        colors, observations, subjects = palette(root, doc, roles, guide)
        arrangement = Arrangement(doc, analysis, guide, colors, subjects, observations)
        arrangement.props, portable = bind_props(
            guide, arrangement.reason, analysis, folder, root, roles, arrangement.dimensions, project=doc.id
        )
        venue = arrangement.build()
        write_yaml(root / "venue.yaml", venue.model_dump(exclude_none=True, exclude_unset=True))
    board = storyboard(arrangement, observations)
    write_yaml(root / "board.yaml", board.model_dump(exclude_none=True, exclude_unset=True))
    write_yaml(
        root / "guide.yaml", dict(version=1, **portable.model_dump(exclude_unset=True, exclude={"version"}))
    )
    return dict(
        version=1,
        source=doc.source_sha256,
        setting=arrangement.setting,
        seed=arrangement.seed,
        **({"reused_set": source.record} if source is not None else {}),
        analysis=analysis,
        palette=colors,
        observations=observations,
        objects=arrangement.audit,
        **(
            {
                "architecture": {
                    "hall": venue.hall.model_dump(),
                    "size_m": [arrangement.width, arrangement.depth, arrangement.height],
                    "exterior": {
                        obj.id: obj.model_dump(exclude_defaults=True)
                        for obj in venue.objects
                        if obj.asset == "city.courtyard@1" and obj.id in ("court-west", "court-east")
                    },
                }
            }
            if venue.hall and venue.hall.asset == "room.archive@1"
            else {"architecture": analysis["architecture"]}
            if analysis.get("architecture", {}).get("asset") == "room.plan@1"
            else {}
        ),
        **({"props": arrangement.props} if arrangement.props else {}),
        files={k: checksum(root / k) for k in ("venue.yaml", "board.yaml", "guide.yaml")},
        frames=doc.shots[-1].frames[1],
        fps=doc.fps,
        shots=len(board.shots),
        targets={s.shot: s.target for s in board.shots},
        lenses={s.shot: s.model_dump(exclude_none=True, exclude_defaults=True) for s in board.shots},
        weather=venue.environment.weather,
    )


def gallery(root, doc, roles, report):
    credits = read(root / "references.yaml")["references"]
    data = dumps(dict(plan=report, doc=doc, roles=roles, credits=credits)).replace("<", r"\u003c")

    def resource(ext):
        return (PACKAGE / "viewer" / ("design." + ext)).read_text(encoding="utf-8")

    page = resource("html").replace("/*STYLES*/", resource("css")).replace("/*APP*/", resource("js"))
    write(root / "Design.html", page.replace("/*DATA*/", data))


def design(
    path,
    out,
    *,
    images=None,
    credits=None,
    name=None,
    fps=None,
    guide=None,
    draft_only=False,
    cache=None,
    preview_height=216,
    cameras_from=None,
    lock_mounts=False,
    set_from=None,
    set_proof=None,
    protect_views=False,
):
    out = Path(out).resolve()
    if set_proof is not None and set_from is None:
        raise ValueError("--set-proof requires --set-from")
    if set_from is not None and (draft_only or protect_views):
        raise ValueError(
            "--set-from requires staging and fixed placements. Remove --draft-only or --protect-views"
        )
    if lock_mounts and cameras_from is None:
        raise ValueError("--lock-mounts requires --cameras-from")
    if draft_only and protect_views:
        raise ValueError("--protect-views needs a full design with camera checks")
    if draft_only and cameras_from is not None:
        raise ValueError("--cameras-from needs geometry and camera checks. Remove --draft-only")
    if preview_height != 0 and not 96 <= preview_height <= 720:
        raise ValueError("use a preview height of 96–720 px or 0 to skip")
    if out.exists() or (cache and Path(cache).resolve().is_relative_to(out)):
        raise ValueError("use a new design folder separate from the cache")
    plan = None
    if Path(path).name.casefold() == "breakdown.json":
        from .breakdown import open_plan

        if set_from is not None:
            raise ValueError("use brief.json for a pickup from an existing set")
        path, guide, plan = open_plan(path, guide)
    guide_path = Path(guide).resolve() if guide else None
    guide = Guide.model_validate(read(guide_path)) if guide_path else Guide()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".design-") as tmp:
        root = Path(tmp) / "design"
        source = None
        stage_fn = stage
        if set_from is not None:
            from functools import partial

            from .continuation import SourceSet

            source = SourceSet.load(set_from, Path(tmp))
            baseline = source.baseline(set_proof, cache or Path(tmp) / "cache")
            stage_fn = partial(stage, match=baseline)
            if images is None and Path(path).suffix.casefold() != ".json":
                # A pickup often lives beside old renders. Do not silently import them.
                images = Path(tmp) / "no-extra-pictures"
                images.mkdir()
        doc, roles = import_studies(path, root, images, credits, name, fps)
        if plan is not None:
            from .breakdown import resolve_plan

            guide = resolve_plan(root, doc, guide, plan)
        if source is not None:
            doc = source.studies(root, doc, roles)
        report = compile_set(
            root, doc, roles, guide, guide_path.parent if guide_path else None, source=source
        )
        if plan is not None and plan.get("selections"):
            from .sourcing import verify_selection

            verify_selection(plan, report.get("props", {}), doc.id)
        result = dict(
            ok=True,
            rendered=False,
            staged=False,
            report=out / "design.json",
            board=out / "board.yaml",
            venue=out / "venue.yaml",
            brief=out / "brief.json",
            guide=out / "guide.yaml",
            shots=len(doc.shots),
            frames=report["frames"],
            setting=report["setting"],
            review=report["analysis"]["review"],
        )
        if source is not None:
            result["reused_set"] = source.record
        report.update(views=[], preview_height=preview_height)
        if not draft_only:
            work = cache or Path(tmp) / "cache"
            from .sightlines import recover

            def variant(attempt, updated):
                other = Path(tmp) / f"option-{attempt}"
                source, labels = import_studies(path, other, images, credits, name, fps)
                built = compile_set(
                    other, source, labels, updated, guide_path.parent if guide_path else None
                )
                built.update(views=[], preview_height=preview_height)
                return other, built

            root, report, trial = recover(
                root,
                report,
                guide,
                variant,
                work,
                cameras_from,
                protect_views,
                stage_fn,
                lock_mounts=lock_mounts,
            )
            if protect_views:
                result["sightlines"] = report["sightlines"]
                result["review"] = report["analysis"]["review"]
            if trial["ok"]:
                staged = read(root / "shoot" / "stage.json")
                ledger = staged["sets"]["set"]
                if source is not None:
                    source.verify(ledger)
                if checks := composition.checks(staged["shots"]):
                    result["composition_checks"] = report["composition_checks"] = checks
                if spans := composition.checks(staged["shots"], "span"):
                    result["span_checks"] = report["span_checks"] = spans
                report["stage"] = {k: ledger[k] for k in ("objects", "triangles", "signature")}
                if "dressing" in ledger:
                    report["dressing"] = ledger["dressing"]
                    result["dressing"] = ledger["dressing"]["counts"]
                from .dressing import check_neighbours
                from .lamp_placement import summarize
                from .photo_layout import check_staged

                if plans := {k: v for k, v in ledger["surfaces"].items() if "size_m" in v}:
                    report["tabletops"] = plans
                if neighbours := check_neighbours(ledger, report["analysis"]["review"]):
                    result["prop_neighbours"] = report["prop_neighbours"] = neighbours
                    result["review"] = report["analysis"]["review"]
                    if any("neighbour" in row for row in ledger["placements"].values()):
                        floor = ledger["floor"]
                        report["floor_plan"] = dict(
                            size_m=floor["size"],
                            gap_m=floor["gap"],
                            keep_clear_m=floor["keep_clear"],
                            items=ledger["placements"],
                        )
                if lights := summarize(ledger, report["analysis"]["review"]):
                    result["prop_lighting"] = report["prop_lighting"] = lights
                    result["review"] = report["analysis"]["review"]

                if marks := check_staged(report["objects"], ledger):
                    result["placements"] = report["placements"] = marks
                if "lightning" in ledger:
                    result["lightning"] = report["lightning"] = ledger["lightning"]
                    for change in ledger["lightning"]:
                        if not change["applied"]:
                            report["analysis"]["review"].append(
                                dict(
                                    issue="lightning",
                                    shot=change.get("shot", "set"),
                                    text="Kein gemeinsamer freier Himmelsausschnitt. Der Lichtimpuls bleibt erhalten."
                                    if change["status"] == "no_common_sky"
                                    else "Der Blitz liegt außerhalb der Aufnahme.",
                                )
                            )
                    result["review"] = report["analysis"]["review"]
                result.update(
                    staged=True,
                    production=out / "shoot" / "production.yaml",
                    plan=out / "shoot" / "Plan.html",
                    **report["stage"],
                )
                from .print_check import inspect
                from .room_check import inspect as inspect_room

                checks, view = inspect(root, work, report)
                if checks:
                    result["print_checks"] = report["print_checks"] = checks
                    result["review"] = report["analysis"]["review"]
                features, view = inspect_room(root, work, report, view)
                if features:
                    result["room_checks"] = report["room_checks"] = features
                    result["review"] = report["analysis"]["review"]
                from .model_record import inspect as inspect_models

                receipt = inspect_models(root, work, project=view.p if view is not None else None)
                write_json(root / "set-proof.json", receipt)
                report["set_proof"] = dict(
                    sha256=checksum(root / "set-proof.json"),
                    models=len(receipt["models"]),
                    anchors=len(receipt["anchors"]),
                )
                result["set_proof"] = out / "set-proof.json"
                for key in ("cameras_from_sha256", "locked_mounts"):
                    if key in trial:
                        result[key] = report[key] = trial[key]
                if preview_height:
                    from .studyview import previews

                    report["views"] = previews(
                        root,
                        work,
                        preview_height,
                        view=view,
                        composed=set(report.get("composition_checks", ()))
                        | set(report.get("span_checks", ())),
                    )
                    report["skipped_views"] = len(doc.shots) - len(report["views"])
            else:
                report["failure"] = trial
                result.update(ok=False, message=trial["message"], blocked=trial.get("blocked", []))
        report.update(staged=result["staged"], rendered=False)
        result.update(gallery=out / "Design.html", views=len(report["views"]))
        write_json(root / "design.json", report)
        gallery(root, doc, roles, report)
        root.rename(out)
    return result
