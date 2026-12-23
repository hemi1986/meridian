"""Narrowly scoped guide edits. Never edit the original guide or supply executable fixes."""

import shutil
from copy import deepcopy
from pathlib import Path

from .artdirection import Guide
from .check_plan import MAX_ROUNDS, RUBRIC, Feedback
from .io import checksum, local, read, write_yaml


def previous_review(directory, feedback):
    if (directory is None) != (feedback is None):
        raise ValueError("use --previous and --feedback together")
    if directory is None:
        return None, None
    root = Path(directory).resolve()
    path = local(root, "check.json")
    notes = Feedback.model_validate(read(Path(feedback)))
    if notes.check_sha256 != checksum(path):
        raise ValueError("feedback belongs to a different check.json")
    prior = read(path)
    if prior["version"] != 1 or prior["views"].keys() != notes.views.keys():
        raise ValueError("review every requested view once")
    for row in prior["views"].values():
        for key, pin in (("preview", "sha256"), ("mask", "mask_sha256")):
            if checksum(local(root, "views/" + row[key])) != row[pin]:
                raise ValueError("reviewed picture changed")
    return prior, notes


def validate_previous(prior, current):
    if prior["design_sha256"] != current["design_sha256"] or prior["plan"] != current["plan"]:
        raise ValueError("continue with the same design and check plan")
    if prior["views"].keys() != current["views"].keys():
        raise ValueError("reviewed shot list changed")
    for key, row in current["views"].items():
        if any(row[k] != prior["views"][key][k] for k in ("sha256", "mask_sha256", "frame")):
            raise ValueError("new pictures require fresh feedback")


def requested_changes(notes, report):
    """Only parameters associated with a reported defect in that particular shot."""
    result = {}
    if not notes:
        return result
    for change in notes.changes:
        key = change.view
        if key not in notes.views:
            raise ValueError(f"{key}: unknown review view")
        rating = notes.views[key]
        fail = {k for k in RUBRIC if getattr(rating, k) == "issue"}
        row = report["views"][key]
        path = change.path
        allowed = set()
        if "light" in fail:
            allowed.add("light")
        if "wear" in fail:
            allowed.add("wear")
        if "scale" in fail:
            for field in ("radius", "fill", "yaw", "pitch", "bias", "fov", "sweep", "travel"):
                allowed.add(f"shots.{row['shot']}.{field}")
        for subject in row["subjects"]:
            item = report["objects"].get(subject, {})
            label = item.get("group", subject)
            if "material" in fail:
                allowed.add(f"objects.{label}.color")
            if "wear" in fail:
                allowed.add(f"objects.{label}.wear")
            if "scale" in fail:
                for field in ("at", "on", "pos", "yaw"):
                    allowed.add(f"objects.{label}.{field}")
        if path not in allowed or path in result:
            raise ValueError(f"{path}: use a distinct, relevant field for a visible issue in {key}")
        result[path] = change.value
    return result


def proposals(issues, manual):
    changes = dict(manual)
    for issue in issues:
        suggestion = issue.get("suggestion")
        if not suggestion:
            continue
        path = suggestion["path"]
        scope = path.rsplit(".", 1)[0] + "." if path.startswith("shots.") else f"objects.{issue['object']}."
        if not any(p.startswith(scope) for p in manual):
            changes.setdefault(path, suggestion["value"])
    return changes


def patch(guide, changes):
    updated = deepcopy(guide)
    diff = []
    for path, new in sorted(changes.items()):
        row = updated
        *keys, field = path.split(".")
        for key in keys:
            row = row.setdefault(key, {})
        old = row.get(field)
        if old != new:
            diff.append(dict(path=path, before=old, after=new))
            row[field] = new
    Guide.model_validate(updated)
    if not diff:
        raise ValueError("the proposed fields already have these values")
    return updated, diff


def stage_revision(root, stage, work, changes, cache):
    from .design import design

    raw = read(local(root, "guide.yaml"))
    updated, diff = patch(raw, changes)
    folder = work / "edit"
    folder.mkdir()
    for entry in updated.get("props", {}).values():
        if entry.get("mesh"):
            mesh = entry["mesh"]
            relative = mesh["file"]
            source = local(root, relative)
            if source.suffix.lower() not in (".mprop", ".glb") or checksum(source) != mesh["sha256"]:
                raise ValueError("need a frozen, hash-matched prop for a revision")
            dest = local(folder, relative)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copyfile(source, dest)
    guide = folder / "guide.yaml"
    write_yaml(guide, updated)
    result = design(local(root, "brief.json"), stage, guide=guide, cache=cache, preview_height=180)
    if not result["staged"]:
        raise ValueError(result.get("message", "unable to stage revision"))
    return diff


def compare(before, after, changes):
    if any(before[k] != after[k] for k in ("source", "setting", "seed", "models", "views_order")):
        raise ValueError("revision changed the story, setting, seed, model sources or shots")
    edited = {k.split(".")[1] for k in changes if k.startswith(("objects.", "props."))}
    if before["objects"].keys() != after["objects"].keys():
        raise ValueError("revision changed the object inventory")
    for key in before["objects"]:
        if before["objects"][key]["group"] in edited:
            continue
        if before["objects"][key]["pose"] != after["objects"][key]["pose"]:
            raise ValueError(f"revision would also move {key}")

    def codes(data):
        return {(v["code"], v.get("view"), v.get("object"), v.get("other")) for v in data["issues"]}

    if codes(after) - codes(before):
        raise ValueError("revision would introduce a new technical issue")
    for issue in before["issues"]:
        path = issue.get("suggestion", {}).get("path")
        if path in changes and codes({"issues": [issue]}) & codes(after):
            raise ValueError(f"{path}: proposed correction did not resolve the measured issue")


def budget(root, source, prior):
    marker = local(root, "review-history.json")
    state = read(marker) if marker.exists() else None
    original = source.report.get("sightlines", {}).get("attempts", [])
    used = len(original)
    history = [dict(kind="protect-views", status=a.get("status", "attempted")) for a in original]
    if state:
        if state["design_sha256"] != source.record["design_sha256"]:
            raise ValueError("revision history does not belong to this set")
        history = state["history"]
        used = len(history)
    if prior:
        if prior["history"][:used] != history:
            raise ValueError("cannot reset the correction budget")
        history = prior["history"]
    return history, max(0, MAX_ROUNDS - len(history))
