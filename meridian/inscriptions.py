"""Literal printing on a single prop, with a separate cut for scene direction."""

import re
import unicodedata

from pydantic import ValidationError

from .generators.archive import Dossier

FOLDERS = (
    "akte akten aktenmappe aktenmappen aktendeckel aktendeckels dokumentenmappe dokumentenmappen "
    "mappe mappen dossier dossiers folder folders file-folder file-folders"
)
_OBJECT = r"\b(?:" + "|".join(FOLDERS.split()) + r")\b"
_TITLE = r"(?:aufdruck|aufschrift|schriftzug|etikett|beschriftung|label|inscription|title)"
_QUOTED = re.compile(r'"([^"\n]*)"|„([^“\n]*)“|“([^”\n]*)”|»([^«\n]*)«|«([^»\n]*)»')
_BEFORE = re.compile(
    _OBJECT
    + r"(?:[ \t]+(?:(?:(?:mit|trägt|traegt|with|bears)[ \t]+)?"
    + r"(?:(?:der|die|dem|den|das|ein|eine|einen|einem|einer|the|a|an|without|ohne|keine[nmr]?|no)[ \t]+)?"
    + _TITLE
    + r"|(?:(?:not|nicht)[ \t]+)?(?:marked|labelled|labeled|titled|beschriftet)(?:[ \t]+mit)?))?[ \t]*:?[ \t]*$",
    re.I,
)
_PRINT = re.compile(r"\b" + _TITLE + r"[ \t]*:?[ \t]*$", re.I)
_AFTER = re.compile(r"^[ \t]+(?:auf|on|of)\s+(?:(?:der|einer|a|the)\s+)?" + _OBJECT, re.I)


def separate(text):
    """Cut only delimited label literals. Leave dialogue and object words intact."""
    spans = []
    cues = []
    for match in _QUOTED.finditer(text):
        left = text[max(0, match.start() - 120) : match.start()]
        end = None
        if before := _BEFORE.search(left):
            if re.search(r"\b(without|ohne|keine[nmr]?|no|not|nicht)\b", before.group(), re.I):
                spans.append(match.span())
                continue
            end = match.start() - len(left) + before.start()
            end += re.match(_OBJECT, left[before.start() :], re.I).end()
        elif _PRINT.search(left) and (after := _AFTER.match(text[match.end() : match.end() + 100])):
            end = match.end() + after.end()
        if end is not None:
            spans.append(match.span())
            cues.append((end, next(v for v in match.groups() if v is not None)))
    if not spans:
        return text, ()
    # Preserve offsets for checking negation and custom noun phrases.
    chars = list(text)
    for start, stop in spans:
        chars[start:stop] = " " * (stop - start)
    return "".join(chars), cues


def direction(text):
    return separate(text)[0]


def read_marks(guide, lines, lookup, review):
    """One persistent dossier. A conflict stays unprinted until explicitly resolved."""
    from .artdirection import phrases

    cleaned = []
    readings = []
    bad = False
    for i, line in enumerate(lines):
        shot = f"shot-{i:03}" if i else "brief"
        text, cues = separate(line)
        cleaned.append(text)
        for end, label in cues:
            # Recover the end of the noun, including any external prop that
            # overrides the stock vocabulary and scope of a local negation.
            recent = list(phrases(text[max(0, end - 256) : end], lookup))
            if not recent:
                continue
            context, word, minus, prop = recent[-1]
            if minus or prop or word not in FOLDERS.split() or set(context) & {"nicht", "not", "never"}:
                continue
            value = unicodedata.normalize("NFC", label)
            try:
                Dossier(inscription=value)
            except ValidationError:
                review.append(
                    dict(shot=shot, object="dossier", issue="unsupported_inscription", value=value[:80])
                )
                bad = True
            else:
                readings.append(dict(shot=shot, value=value))
    marks = {}
    if readings and "dossier" not in guide.exclude:
        request = guide.objects.get("dossier")
        if request and (
            (request.kind or "dossier") != "dossier" or request.asset not in (None, "set.dossier@1")
        ):
            review.append(dict(shot=readings[0]["shot"], object="dossier", issue="no_print_surface"))
        elif request and "inscription" in request.params:
            if any(row["value"] != request.params["inscription"] for row in readings):
                review.append(
                    dict(
                        shot=readings[0]["shot"],
                        object="dossier",
                        issue="inscription_overridden",
                        readings=readings,
                    )
                )
        elif len({row["value"] for row in readings}) > 1:
            review.append(
                dict(
                    shot=readings[0]["shot"],
                    object="dossier",
                    issue="conflicting_inscriptions",
                    readings=readings,
                )
            )
        elif not bad:
            marks["dossier"] = readings[0]["value"]
    return cleaned, marks
