"""Editable, CPU-only set inventory. All placements remain subject to normal staging."""

import tempfile
from pathlib import Path
from types import SimpleNamespace

from .artdirection import Guide, Request, close_view, describe, pin_plan
from .briefing import source_file
from .design import motion, subject
from .discovery import ROOM, discover, evidence, lines
from .inscriptions import direction
from .inventory_view import write_inventory
from .io import checksum, local, read, write_json, write_yaml
from .palette import import_studies, palette
from .prop_library import inspect_prop
from .scene_reading import understand
from .scenery import Arrangement, choose, mentioned_modifiers


def room_size(rows, guide, review):
    dimensions = {
        tuple(float(v.replace(",", ".")) for v in m.groups())
        for _, _, line in rows
        for m in ROOM.finditer(line)
    }
    if not dimensions:
        return None
    if guide.room or guide.floorplan:
        if dimensions != {guide.room or (*guide.floorplan.rooms["main"].size, guide.floorplan.height)}:
            review.append(dict(issue="room_overridden", requested=sorted(dimensions)))
        return None
    if len(dimensions) == 1:
        size = next(iter(dimensions))
        if all(lo <= n <= hi for n, lo, hi in zip(size, (6, 6, 3.4), (36, 40, 12))):
            return size
    review.append(dict(issue="check_room_size", requested=sorted(dimensions)))
    return None


def analyze(doc, text, guide):
    rows = list(lines(doc, text))
    review = []
    entries = {**guide.props, **discover(rows, guide, review)}
    meaning = understand(rows, entries, guide)
    sources, hosts, roles = evidence(rows, entries)
    updates = {}
    if size := room_size(rows, guide, review):
        updates["room"] = size
    for key, entry in entries.items():
        opt = guide.objects.get(key, Request())
        if opt.pos or opt.on or "on" in entry.model_fields_set:
            continue
        if len(hosts[key]) == 1 and hosts[key] <= {"table", "drawers"}:
            entries[key] = entry.model_copy(update={"on": next(iter(hosts[key]))})
    if entries:
        updates["props"] = entries
    guide = Guide.model_validate({**guide.model_dump(exclude_unset=True), **updates})
    analysis = describe(doc, text, guide, fallback_setting="interior", reading=meaning)
    guide = pin_plan(guide, analysis)
    if guide.floorplan:
        size = (*guide.floorplan.rooms["main"].size, guide.floorplan.height)
        if any(r["issue"] == "check_room_size" and r["requested"] == [size] for r in review):
            analysis["room_measured"] = True
            review = [r for r in review if r["issue"] != "check_room_size"]
    analysis["reading"] = meaning
    if not guide.setting and analysis["setting"] == "interior":
        guide = guide.model_copy(update=dict(setting="interior"))
        review.append(dict(issue="confirm_interior"))
    analysis["review"].extend(review)
    return guide, analysis, sources, hosts, roles


def placement_gaps(guide, selected, hosts):
    missing = {}
    for key in selected:
        prop = guide.props.get(key)
        req = guide.objects.get(key, Request())
        if not prop or req.pos or req.on or "on" in prop.model_fields_set:
            continue
        if hosts[key] - {"table", "drawers"} or len(hosts[key]) > 1:
            missing[key] = sorted(hosts[key])
    return missing


def views(doc, a, objects):
    proxy = SimpleNamespace(
        items=objects, audit=objects, setting=a.setting, props=a.guide.props, primary=a.primary
    )
    rows = []
    for i, (beat, shot) in enumerate(zip(a.analysis["beats"], doc.shots, strict=True)):
        name = beat["shot"]
        aim = a.guide.shots.get(name)
        text = direction(shot.text)
        target = aim.target if aim else None
        if not target and beat.get("architecture"):
            target = "hall:" + beat["architecture"]
        if not target and objects and (a.setting != "exterior" or beat["words"]):
            target = subject(proxy, beat, text)
        key = (target or "").partition(":")[0]
        if key in objects:
            if objects[key]["priority"] != "hero":
                objects[key]["priority"] = "hero" if close_view(text) else "main"
            if name not in objects[key]["shots"]:
                objects[key]["shots"].append(name)
        rows.append(
            dict(
                shot=name,
                frames=shot.frames,
                line=shot.line,
                text=shot.text,
                target=target,
                detail=close_view(text),
                mode=(aim and aim.mode) or motion(text, i),
                subjects=list(beat["words"]),
                absent=beat["absent"],
            )
        )
    return rows


def inventory(root, folder, doc, roles, guide):
    room_override = bool(guide.room or guide.floorplan)
    guide, analysis, sources, hosts, priorities = analyze(doc, source_file(root / "Storyboard.md"), guide)
    colors, observations, subjects = palette(root, doc, roles, guide)
    a = Arrangement(doc, analysis, guide, colors, subjects, observations)
    portable, objects, missing = {}, {}, []
    positions = placement_gaps(a.guide, a.reason, hosts)
    for key, why in a.reason.items():
        prop = guide.props.get(key)
        opt = a.guide.objects.get(key, Request())
        if prop:
            portable[key] = prop
            support = prop.on
            if prop.mesh:
                if prop.mesh.provenance and prop.mesh.provenance.project not in (None, doc.id):
                    raise ValueError(f"{key}: model permission is for another project")
                info, _ = inspect_prop(key, prop, folder, root, a.dimensions.get(key))
                mesh = prop.mesh.model_copy(update=dict(file=info["file"], sha256=info["sha256"]))
                portable[key] = prop.model_copy(update=dict(mesh=mesh))
                model = dict(status="local", **info)
            else:
                model = dict(status="missing", aliases=prop.words)
                missing.append(key)
        else:
            _, _, stock = a.item(key)
            support = stock.support
            model = dict(status="stock", asset=stock.asset)
        refs = sources.get(key, [])
        modifiers = mentioned_modifiers(opt.kind or key, analysis["modifiers"].get(key, []))
        objects[key] = dict(
            label=analysis["words"].get(key, key),
            reason=why,
            model=model,
            priority=priorities.get(
                key, "background" if why in ("context", "setting", "support") else "main"
            ),
            shots=list(dict.fromkeys(r["shot"] for r in refs if r["shot"])),
            evidence=refs,
            **(
                {"parts": parts}
                if (parts := [p for p in analysis["reading"]["parts"] if p["parent"] == key])
                else {}
            ),
            support="fixed" if opt.pos else "unresolved" if key in positions else opt.on or support,
            requested_count=opt.count or modifiers.pop("count", None),
            modifiers=modifiers,
            placement=opt.model_dump(exclude_unset=True),
            **({"measured_m": a.dimensions[key]} if key in a.dimensions else {}),
            references=analysis["observations"].get(key, []),
        )
    for key, entry in guide.props.items():
        if key not in portable and (key in guide.exclude or key in analysis["negatives"]):
            portable[key] = entry.model_copy(update=dict(mesh=None))
    guide = guide.model_copy(update={"props": portable})
    write_yaml(
        root / "guide.yaml", dict(version=1, **guide.model_dump(exclude_unset=True, exclude={"version"}))
    )
    shots = views(doc, a, objects)
    outside = a.setting in ("shore", "valley", "exterior")
    return dict(
        version=1,
        id=doc.id,
        title=doc.title,
        source=doc.source_sha256,
        brief_sha256=checksum(root / "brief.json"),
        fps=doc.fps,
        frames=doc.shots[-1].frames[1],
        setting=a.setting,
        seed=a.seed,
        room_m=None if outside else [a.width, a.depth, a.height],
        room_source=None
        if outside
        else "guide"
        if room_override
        else "storyboard"
        if guide.room or analysis.get("room_measured")
        else "default",
        condition=a.condition,
        **({"dressing": analysis["dressing"]} if "dressing" in analysis else {}),
        references=[dict(id=p.id, original=p.original) for p in doc.studies],
        objects=objects,
        shots=shots,
        relations=analysis.get("placement_cues", {}),
        **({"architecture": analysis["architecture"]} if guide.floorplan else {}),
        reading=analysis["reading"],
        excluded=analysis["excluded"],
        review=analysis["review"],
        missing=missing,
        needs_placement=positions,
        ready=a.setting != "exterior" and not missing and not positions,
    )


def breakdown(path, out, *, guide=None, images=None, credits=None, name=None, fps=None):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("use a new folder for the breakdown")
    path_guide = Path(guide).resolve() if guide else None
    guide = Guide.model_validate(read(path_guide)) if path_guide else Guide()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".breakdown-") as tmp:
        root = Path(tmp) / "inventory"
        doc, roles = import_studies(path, root, images, credits, name, fps)
        report = inventory(root, path_guide.parent if path_guide else None, doc, roles, guide)
        from .sourcing import requests

        write_json(
            root / "requests.json", requests(report, Guide.model_validate(read(root / "guide.yaml")))
        )
        write_json(root / "breakdown.json", report)
        write_inventory(root, report)
        root.rename(out)
    return dict(
        ok=True,
        staged=False,
        report=out / "breakdown.json",
        guide=out / "guide.yaml",
        viewer=out / "Auftrag.html",
        requests=out / "requests.json",
        brief=out / "brief.json",
        objects=len(report["objects"]),
        shots=len(doc.shots),
        ready=report["ready"],
        missing=report["missing"],
        needs_placement=report["needs_placement"],
    )


def open_plan(path, guide):
    path = Path(path).resolve()
    report = read(path)
    brief = local(path.parent, "brief.json")
    if (
        not isinstance(report, dict)
        or report.get("version") != 1
        or report.get("brief_sha256") != checksum(brief)
    ):
        raise ValueError("the breakdown and brief differ. Run breakdown again")
    if not isinstance(report.get("objects"), dict) or any(
        not isinstance(row, dict) or not isinstance(row.get("reason"), str)
        for row in report["objects"].values()
    ):
        raise ValueError("invalid breakdown inventory")
    return brief, guide or local(path.parent, "guide.yaml"), report


def resolve_plan(root, doc, guide, report):
    """Repeat selection after guide edits. Never trust a stale 'ready' flag."""
    if report.get("source") != doc.source_sha256:
        raise ValueError("the storyboard changed. Run breakdown again")
    guide, analysis, _, hosts, _ = analyze(doc, source_file(root / "Storyboard.md"), guide)
    if analysis["setting"] == "exterior":
        raise ValueError("unresolved exterior: use a custom set or choose a supported setting in guide")
    selected = choose(analysis, guide)
    required = {
        k for k, row in report["objects"].items() if row["reason"] not in ("context", "setting", "support")
    }
    dropped = required - set(selected) - set(guide.exclude)
    missing = [k for k in selected if k in guide.props and not guide.props[k].mesh]
    positions = placement_gaps(guide, selected, hosts)
    errors = []
    if dropped:
        errors.append(f"required IDs changed {sorted(dropped)}. Keep the IDs or regenerate the breakdown")
    if missing:
        errors.append(f"needs a mesh in guide.props {missing}")
    if positions:
        errors.append(f"set pos or on in guide.objects {positions}")
    if errors:
        raise ValueError("open breakdown: " + ". ".join(errors))
    return guide
