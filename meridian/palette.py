"""Transfer measured colours from local studies without importing texture pixels."""

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .artdirection import BASE
from .briefing import Credit, chart, load_brief, page, prepare, source_file
from .io import checksum, local, read, write, write_json, write_yaml
from .metrology import baseline, observe, upright_size
from .spec import Reference
from .studies import probe


def copy_brief(path, root):
    """Select the script and canonical photographs only, never copy a project tree."""
    doc = load_brief(path)
    src = path.parent
    script = local(src, "Storyboard.md")
    root.mkdir()
    shutil.copyfile(script, root / "Storyboard.md")
    if checksum(root / "Storyboard.md") != doc.source_sha256:
        raise ValueError("the script changed during import")
    registry = {}
    for rel in ("studio/studies.json", "studio/scene.yaml", "venue.yaml"):
        record = local(src, rel)
        if record.is_file():
            info = read(record)
            if not isinstance(info, dict):
                raise ValueError(f"{rel}: expected a mapping")
            entries = info if rel.endswith(".json") else info.get("references", {})
            if not isinstance(entries, dict):
                raise ValueError(f"{rel}: expected reference entries")
            for k, row in entries.items():
                if k in registry and row != registry[k]:
                    if Reference.model_validate(row) != Reference.model_validate(registry[k]):
                        raise ValueError(f"{k}: conflicting provenance")
                registry[k] = row
    index = local(src, "references.yaml")
    supplied = read(index)["references"] if index.is_file() else []
    by_id = {row["id"]: row for row in supplied}
    if len(by_id) != len(supplied):
        raise ValueError("duplicate reference entry")
    rows, roles = [], {}
    for im in doc.studies:
        dst = local(root, im.file)
        dst.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(local(src, im.file), dst)
        if checksum(dst) != im.sha256:
            raise ValueError(f"{im.id}: image changed during import")
        # A foreign chart or filename is never trusted as a description of its pixels.
        im.size = tuple(probe(dst)["size"])
        stats = chart(dst)
        im.colors, im.highlights, im.luma = stats["colors"], stats["highlights"], tuple(stats["luma"])
        row = by_id.get(im.id, {})
        if row.get("file", im.file) != im.file:
            raise ValueError(f"{im.id}: different reference file")
        if im.id in registry:
            role = Credit.model_validate(registry[im.id])
            if role.sha256 and role.sha256 != im.sha256:
                raise ValueError(f"{im.id}: reference role pins another file")
            roles[im.id] = dict(
                **role.model_dump(exclude={"url", "sha256"}, exclude_none=True), sha256=im.sha256
            )
        item = dict(id=im.id, kind="look", file=im.file, title=row.get("title", im.original))
        if row.get("url"):
            item["url"] = row["url"]
        if row.get("added"):
            item["added"] = row["added"]
        rows.append(item)
    write_json(root / "brief.json", doc)
    write_yaml(root / "references.yaml", dict(version=1, references=rows))
    write_json(root / "studio/studies.json", roles)
    write(root / "Brief.html", page(doc, source_file(root / "Storyboard.md")))


def import_studies(path, root, images, credits, name, fps):
    path = Path(path).resolve()
    if path.suffix.casefold() == ".json":
        if any(v is not None for v in (images, credits, name, fps)):
            raise ValueError("a brief already fixes its photos, credits, id and fps")
        copy_brief(path, root)
    else:
        prepare(
            path,
            root,
            images=images,
            credits=credits,
            name="production" if name is None else name,
            fps=24 if fps is None else fps,
        )
    doc = load_brief(root / "brief.json")
    roles = read(root / "studio/studies.json")
    for im in doc.studies:
        if im.id not in roles:
            roles[im.id] = Reference(
                role="mood",
                origin="supplied",
                credit=im.original,
                sha256=im.sha256,
                use="Study palette and tonal range. No texture transfer or inferred object identity.",
            ).model_dump(exclude_none=True)
    write_json(root / "studio/studies.json", roles)
    return doc, roles


def srgb(code):
    return np.frombuffer(bytes.fromhex(code), np.uint8).astype(float) / 255


def hex_color(x):
    return np.rint(np.clip(x, 0, 1) * 255).astype("u1").tobytes().hex()


def lab(c):
    """Oklab distances on bounded sRGB studies, not absolute material albedo."""
    linear = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    lms = linear @ np.array(
        [
            [0.41222147, 0.21190350, 0.08830246],
            [0.53633254, 0.68069955, 0.28171884],
            [0.05144599, 0.10739696, 0.62997870],
        ]
    )
    return np.cbrt(lms) @ np.array(
        [
            [0.21045426, 1.97799850, 0.02590404],
            [0.79361779, -2.42859221, 0.78277177],
            [-0.00407205, 0.45059371, -0.80867577],
        ]
    )


def patch(image, area):
    # Apply orientation before the box. In particular a rotated phone picture
    # must match what the observer saw in the study gallery.
    w, h = image.size
    x, y, u, v = area
    box = (int(x * w), int(y * h), min(w, int(np.ceil(u * w))), min(h, int(np.ceil(v * h))))
    r = image.crop(box)
    r.thumbnail((512, 512), Image.Resampling.BOX)
    pixels = np.asarray(r.convert("RGBA"))
    solid = pixels[pixels[..., 3] >= 192, :3]
    if not len(solid):
        raise ValueError("empty or transparent sample")
    return hex_color(np.median(solid, axis=0) / 255), list(box)


def measure(image, gauge):
    return baseline(image.size, gauge)


def palette(root, doc, roles, guide):
    records = {im.id: im for im in doc.studies}
    names = {im.original: im.id for im in doc.studies}
    if len(names) != len(records):
        raise ValueError("duplicate original study names")
    overrides, notes, subjects, measures = {}, [], {}, set()
    for obs in guide.observations:
        key = obs.source if obs.source in records else names.get(obs.source)
        if key is None:
            raise ValueError(f"unknown study {obs.source}. Supply the exact original filename or study ID")
        topics = obs.targets()
        for subject in topics:
            subjects.setdefault(subject, []).append(key)
        note = dict(id=key, subjects=topics, note=obs.note, samples=[], measurements=[])
        if obs.sha256 and records[key].sha256 != obs.sha256:
            raise ValueError(f"{key}: observation pins another image")
        if obs.screens:
            if roles[key]["role"] not in ("camera", "mood", "geometry", "continuity", "motion"):
                raise ValueError(
                    f"{key}: screen marks need a camera, mood, geometry, motion or continuity study"
                )
            with Image.open(local(root, records[key].file)) as src:
                size = upright_size(src)
            note.update(
                sha256=records[key].sha256,
                upright_size=list(size),
                screens=[
                    dict(mark.model_dump(), xy_px=[p * s for p, s in zip(mark.point, size, strict=True)])
                    for mark in obs.screens
                ],
            )
        if obs.measurements or obs.planes:
            if roles[key]["role"] not in ("geometry", "scale", "mood"):
                raise ValueError(f"{key}: length observations require geometry, scale or mood studies")
            with Image.open(local(root, records[key].file)) as src:
                size = upright_size(src)
                for gauge in obs.measurements:
                    target = gauge.object, gauge.field
                    request = guide.objects.get(gauge.object)
                    if target in measures or (request and gauge.field in request.params):
                        raise ValueError(
                            f"{gauge.object}.{gauge.field}: specify a single measurement or override"
                        )
                    measures.add(target)
                result = observe(size, obs)
                if not result["ok"]:
                    raise ValueError(f"{key}: " + " / ".join(result["errors"]))
                note["measurements"] = result["measurements"]
                if result["planes"]:
                    note["planes"] = result["planes"]
                    note["upright_size"] = list(size)
                    if any("layout" in p for p in result["planes"].values()):
                        note["sha256"] = records[key].sha256
        if obs.samples:
            if roles[key]["role"] not in ("material", "mood", "lighting"):
                raise ValueError(f"{key}: colour observations require a material, mood or lighting study")
            with Image.open(local(root, records[key].file)) as src:
                image = ImageOps.exif_transpose(src)
                for sample in obs.samples:
                    if roles[key]["role"] == "lighting" and sample.slot != "sky":
                        raise ValueError(f"{key}: use lighting samples for sky only")
                    if sample.slot in overrides or sample.slot in guide.palette:
                        raise ValueError(f"{sample.slot}: specify a single sample or palette override")
                    color, box = patch(image, sample.rect)
                    mark = dict(
                        source=key,
                        method="region",
                        sample=color,
                        strength=sample.strength,
                        rect=sample.rect,
                        pixels=box,
                    )
                    overrides[sample.slot] = mark
                    note["samples"].append(dict(slot=sample.slot, **mark))
        notes.append(note)
    # A framing reference may intentionally have very different lighting.
    # Only explicit sample rectangles from such a reference transfer colour.
    camera_studies = {note["id"] for note in notes if note.get("screens")}
    result = {}
    for slot, base in BASE.items():
        ref = srgb(base)
        choice = dict(method="default", sample=base, strength=0.0, source=None)
        if slot in guide.palette:
            choice.update(method="guide", sample=guide.palette[slot], strength=1.0)
        elif slot in overrides:
            choice = overrides[slot]
        else:
            pool = []
            for key, im in records.items():
                if key in camera_studies:
                    continue
                if roles[key]["role"] not in (
                    ("lighting", "mood") if slot == "sky" else ("material", "mood")
                ):
                    continue
                samples = [im.highlights] if slot == "sky" else im.colors
                for c in samples:
                    d = (lab(srgb(c)) - lab(ref)) * [0.68, 1.34, 1.34]
                    pool.append((float(np.linalg.norm(d)), key, c))
            if pool:
                distance, key, color = min(pool)
                if distance < 0.215:
                    weight = round(0.52 * (1 - distance / 0.225), 4)
                    choice = dict(
                        source=key,
                        strength=weight,
                        method="nearest",
                        sample=color,
                        distance=round(distance, 5),
                    )
        value = ref + (srgb(choice["sample"]) - ref) * choice["strength"]
        result[slot] = dict(**choice, color=hex_color(value), base=base)
    return result, notes, subjects
