"""Inspect a design once. Optional single correction batch. No internal retry loop."""

from pathlib import Path
from tempfile import TemporaryDirectory

from . import check_changes
from .briefing import load_brief
from .check_layout import layout
from .check_plan import MAX_ROUNDS, RUBRIC, CheckPlan, Feedback, Rating
from .check_views import inspect_views
from .continuation import SourceSet
from .io import checksum, local, read, write_json, write_yaml
from .model_record import inspect
from .project import Project
from .studyview import View


def examine(source, folder, cache, plan):
    root, report = source.folder, source.report
    doc = load_brief(local(root, "brief.json"))
    if report["source"] != doc.source_sha256:
        raise ValueError("the design and brief use different storyboards")
    project = Project(local(root, "shoot/sets/set"), cache)
    proof = local(root, "set-proof.json")
    if checksum(proof) != report["set_proof"]["sha256"]:
        raise ValueError("set-proof changed after design")
    record = read(proof)
    inspect(root, cache, project=project, evidence=record)
    ledger = read(source.match)["sets"]["set"]
    objects, groups, issues = layout(root, source, doc, project, ledger, plan)
    for name, row in objects.items():
        row["pose"] = record["anchors"][name]
    views, errors = inspect_views(root, folder, source, View(project), plan, groups)
    for aspect in plan.formats:
        if not ledger["checks"][aspect]["ok"]:
            errors.append(dict(code="camera_clearance", format=aspect))
    return dict(
        design_sha256=source.record["design_sha256"],
        source=doc.source_sha256,
        setting=report["setting"],
        seed=report["seed"],
        plan=plan.model_dump(mode="json"),
        models={k: v["sha256"] for k, v in report.get("props", {}).items()},
        views_order=list(views),
        objects=objects,
        views=views,
        issues=issues + errors,
        director=report["analysis"]["review"],
    )


def revision(source, work, stage, cache, plan, before, changes):
    entry = dict(kind="guide", requested=changes, status="rejected")
    candidate = work / "revised"
    if any(source.report.get(k) for k in ("reused_set", "locked_mounts", "cameras_from_sha256")):
        entry["reason"] = "protected set or camera"
        return entry, None
    try:
        entry["edits"] = check_changes.stage_revision(source.folder, candidate, work, changes, cache)
        other = SourceSet.load(candidate, work)
        if checksum(candidate / "shoot/sets/set/studio/scene.yaml") == checksum(
            source.folder / "shoot/sets/set/studio/scene.yaml"
        ):
            raise ValueError("the proposed fields have no effect on the staged scene")
        result = examine(other, work / "candidate-views", cache, plan)
        check_changes.compare(before, result, changes)
    except ValueError as exc:
        entry["reason"] = str(exc)[:800]
        return entry, None
    entry.update(
        status="accepted",
        before=before["design_sha256"],
        after=result["design_sha256"],
        prior_issues=before["issues"],
    )
    candidate.rename(stage / "revised")
    (stage / "views").rename(stage / "before")
    (work / "candidate-views").rename(stage / "views")
    write_json(stage / "before.json", before)
    return entry, result


def assess(report, ratings, history):
    pending = []
    visual = []
    for key, rating in ratings.items():
        for field in RUBRIC:
            status = getattr(rating, field)
            if status == "pending":
                pending.append(f"{key}.{field}")
            if status == "issue":
                visual.append(dict(view=key, aspect=field, note=rating.note))
    technical = not report["issues"]
    ok = technical and not visual
    report.update(
        version=1,
        history=history,
        rounds_remaining=max(0, MAX_ROUNDS - len(history)),
        technical_ok=technical,
        ok=ok,
        ready=ok and not pending,
        pending=pending,
        visual_issues=visual,
        ratings=ratings,
    )


def self_check(design, out, *, plan=None, cache=None, repair=False, previous=None, feedback=None):
    """Continue only against the exact pictures and source reviewed by the agent."""
    from .check_page import page

    out = Path(out).resolve()
    if out.exists() or (cache and Path(cache).resolve().is_relative_to(out)):
        raise ValueError("choose a new check folder separate from the cache")
    prior, notes = check_changes.previous_review(previous, feedback)
    if notes and notes.changes and not repair:
        raise ValueError("use --repair to try the proposed changes")
    spec = CheckPlan.model_validate(read(Path(plan)) if plan else prior["plan"] if prior else {})
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix=".check-") as temp:
        work = Path(temp)
        stage = work / "result"
        stage.mkdir()
        source = SourceSet.load(design, work)
        history, remaining = check_changes.budget(source.folder, source, prior)
        cache = cache or work / "cache"
        report = examine(source, stage / "views", cache, spec)
        if prior:
            check_changes.validate_previous(prior, report)
        manual = check_changes.requested_changes(notes, report)
        changes = check_changes.proposals(report["issues"], manual)
        candidate = None
        action = "review"
        if repair and changes:
            if not remaining:
                action = "limit"
            else:
                entry, candidate = revision(source, work, stage, cache, spec, report, changes)
                if notes:
                    entry["previous_ratings"] = notes.views
                history.append(entry)
                action = entry["status"]
        if candidate:
            report = candidate
            write_json(
                stage / "revised/review-history.json",
                dict(design_sha256=report["design_sha256"], history=history),
            )
        ratings = notes.views if notes and not candidate else {k: Rating() for k in report["views"]}
        report.update(action=action, proposals={} if candidate else changes)
        assess(report, ratings, history)
        write_json(stage / "check.json", report)
        form = Feedback(version=1, check_sha256=checksum(stage / "check.json"), views=ratings)
        write_yaml(stage / "feedback.yaml", form.model_dump(mode="json"))
        page(stage, report)
        stage.rename(out)
    return dict(
        ok=report["ok"],
        technical_ok=report["technical_ok"],
        ready=report["ready"],
        pending=len(report["pending"]),
        action=action,
        rounds_remaining=report["rounds_remaining"],
        issues=report["issues"],
        visual_issues=report["visual_issues"],
        views=len(report["views"]),
        design=out / "revised" if candidate else source.folder,
        report=out / "check.json",
        feedback=out / "feedback.yaml",
        review=out / "Check.html",
    )
