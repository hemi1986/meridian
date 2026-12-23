"""Resolve shot-local composition cues independently of scene placement.

No object detector here. A reference supplies an upright UV and a named
anchor, never a camera pose, focal length or a new identity for the subject.
"""

import re

from .artdirection import mentions, plain, prop_words
from .image_span import length
from .spec import ScreenPath, ScreenSpan

# Require a photographic term. Words such as 'left' or 'third' alone also
# describe world geometry, furniture, number plates or the order of the shots.
_DE = r"(?:link|recht|ober|unter)e[nmsr]?"
_EN = r"(?:left|right|upper|lower|top|bottom)"
_THIRD = r"(?:bilddrittel|drittellinie|drittel des bild(?:e)?s)"
_FRAME = r"third of (?:the )?(?:frame|picture|image|screen)"
_CUE = re.compile(
    rf"\b(?:"
    rf"(?:vom|von der|aus dem)\s+({_DE})(?:\s+{_THIRD})?\s+(?:ins|in das|auf die|zur)\s+({_DE})\s+{_THIRD}"
    rf"|from (?:the )?({_EN})(?: (?:{_FRAME}|third))? (?:to|into) (?:the )?({_EN}) {_FRAME}"
    rf"|from (?:the )?({_EN}) {_FRAME} (?:to|into) (?:the )?({_EN}) third"
    rf"|({_DE})\s+{_THIRD}|({_EN}) {_FRAME}|(bildmitte|cent(?:er|re) of (?:the )?(?:frame|screen|image))"
    rf")\b"
)
_NEGATIVE = re.compile(
    r"\b(?:nicht|nie|ohne|kein(?:e[nrms]?)?|nein|no|never|not|without|avoid|except|statt)\b"
)
_SPACE = re.compile(
    r"\b(?:frei(?:lassen|halten)?|leer|platz|raum lassen|freiraum|text|titel|empty|blank|space|clear|title|captions?)\b"
)
_QUOTE = re.compile(r'"[^"\n]*"|„[^“\n]*“|“[^”\n]*”|»[^«\n]*«|«[^»\n]*»')


def third(label):
    if label.startswith(("link", "left")):
        return (1 / 3, 0.5)
    if label.startswith(("recht", "right")):
        return (2 / 3, 0.5)
    if label.startswith(("ober", "upper", "top")):
        return (0.5, 1 / 3)
    if label.startswith(("unter", "lower", "bottom")):
        return (0.5, 2 / 3)
    return (0.5, 0.5)


def clauses(text, lookup):
    """Match only positive instructions outside quotations and supplied names."""
    text = plain(_QUOTE.sub(" ", text))
    for raw in re.split(r"[,.;:!?\n]|\b(?:aber|sondern|but)\b", text):
        part = " ".join(raw.split())
        for phrase in sorted(lookup, key=len, reverse=True):
            part = re.sub(r"\b" + re.escape(" ".join(phrase)) + r"\b", " _ ", part)
        if _SPACE.search(part) or _NEGATIVE.search(part):
            continue
        for match in _CUE.finditer(part):
            at, *end = [third(label) for label in match.groups() if label]
            yield (at, end[0] if end else None), match[0], raw


def directives(text, lookup):
    return {path: label for path, label, _ in clauses(text, lookup)}


def subject(text, lookup, available):
    """Prefer a unique explicit subject in the same clause as the cue."""
    labels = set()
    paths = set()
    for path, _, part in clauses(text, lookup):
        paths.add(path)
        found, _, _ = mentions(part, lookup)
        labels.update(k for k in found if k in available)
    if len(labels) == 1 and len(paths) == 1:
        return next(iter(labels))
    return None


def collect(guide, observations):
    """Bind the two ends of each measured movement even across separate photos."""
    index = {}
    for obs in observations:
        for mark in obs.get("screens", ()):
            shot, fmt = mark["shot"], mark["format"]
            edges = index.setdefault(shot, {}).setdefault(fmt, {})
            record = dict(id=obs["id"], sha256=obs["sha256"], upright_size=obs["upright_size"], **mark)
            for edge in ("start", "end") if mark["edge"] == "both" else (mark["edge"],):
                if edge in edges:
                    raise ValueError(f"{shot}/{fmt}: duplicate {edge} screen mark")
                edges[edge] = record
    for shot, formats in index.items():
        for fmt, edges in formats.items():
            if edges.keys() != {"start", "end"}:
                raise ValueError(f"{shot}/{fmt}: supply start and end screen marks or use both")
    return index, prop_words(guide.props) if guide.auto_composition else {}


def resolve(guide, analysis, shot, text, setup, marks, lookup):
    """Choose one path per format. A landscape measurement never leaks into portrait."""
    target = setup["target"]
    wide = setup.get("screen")
    narrow = setup.get("portrait", {}).get("screen")
    automatic = None
    if (
        guide.auto_composition
        and not wide
        and ("landscape" not in marks or (not narrow and "portrait" not in marks))
    ):
        matches = directives(text, lookup)
        named = subject(text, lookup, analysis.get("words", {}))
        group, _, index = target.partition(":")[0].rpartition("-")
        if named and named != target.partition(":")[0] and not (index.isdigit() and group == named):
            analysis["review"].append(
                dict(shot=shot, issue="composition_subject", target=target, object=named)
            )
        elif len(matches) > 1:
            analysis["review"].append(
                dict(shot=shot, issue="conflicting_composition", cues=list(matches.values()))
            )
        elif matches:
            (at, to), cue = next(iter(matches.items()))
            automatic = ScreenPath(at=at, to=to).model_dump(exclude_none=True)
    records, refs = {}, set()
    for fmt, explicit in (("landscape", wide), ("portrait", narrow)):
        view = setup if fmt == "landscape" else setup.get("portrait", {})
        span = view.get("span")
        if edges := marks.get(fmt):
            if explicit:
                raise ValueError(f"{shot}/{fmt}: use either screen or a reference screen mark")
            sources = []
            for mark in edges.values():
                if mark["target"] != target:
                    raise ValueError(f"{shot}/{fmt}: mark for {mark['target']} does not match {target}")
                refs.add(mark["id"])
                if mark not in sources:
                    sources.append(mark)
            start, stop = edges["start"]["point"], edges["end"]["point"]
            path = ScreenPath(at=start, to=stop if start != stop else None, basis="anchor")
            record = dict(source="observation", marks=sources, screen=path.model_dump(exclude_none=True))
            for mark in sources:
                if not (size := mark.get("span")):
                    continue
                if span:
                    raise ValueError(f"{shot}/{fmt}: supply only one span per format")
                w, h = mark["upright_size"]
                span = ScreenSpan(
                    anchors=size["anchors"],
                    width=length(size["points"], w / h),
                    frame="middle" if mark["edge"] == "both" else mark["edge"],
                ).model_dump()
        elif explicit or wide:
            record = dict(source="guide", screen=explicit or wide)
        elif automatic:
            record = dict(source="storyboard", cue=cue, screen=automatic)
        elif fmt == "portrait" and "landscape" in marks:
            # Intent inherits the wide lens by default. Keep the unassigned format centred.
            record = dict(source="center", screen=dict(at=(0.5, 0.5)))
        elif span:
            record = dict(source="center", screen=dict(at=(0.5, 0.5)))
        else:
            continue
        if span:
            author = guide.shots.get(shot)
            if author and fmt == "portrait":
                author = author.portrait
            if author and author.radius is not None:
                raise ValueError(f"{shot}/{fmt}: use either radius or span for the same view")
            record["span"] = span
            (setup if fmt == "landscape" else setup.setdefault("portrait", {}))["span"] = span
        records[fmt] = record
        if fmt == "landscape":
            setup["screen"] = record["screen"]
        elif record["screen"] != setup.get("screen"):
            setup.setdefault("portrait", {})["screen"] = record["screen"]
    if records:
        analysis.setdefault("composition_cues", {})[shot] = dict(target=target, **records)
    return refs


def checks(rows, field="composition"):
    """Expose the final per-format delivery checks beside the authored cues."""
    report = {}
    for row in rows:
        views = {
            name: lens[field]
            for fmt, name in (("16x9", "landscape"), ("9x16", "portrait"))
            if field in (lens := row["lenses"][fmt])
        }
        if views:
            report[row["shot"]] = views
    return report
