"""Translate short placement phrases into a packing preference.

Resolve only local positive phrases, after named assets and photograph
measurements have been bound. Never infer a different support or turn a
light on to satisfy a sentence.
"""

import re

from .artdirection import STOCK, Request, matches, phrases, stock_words
from .inscriptions import direction

_RELATOR = {"unter", "under", "underneath", "beneath"}
_VERBS = set("liegt liegen steht stehen ruht ruhten lag stand rests stands sits lies is".split())
_DETERMINERS = set("der die das den dem des ein eine eines einer einem einen the a an".split())
_ABOVE = set("desk table task".split())
_PLACEMENT = set("direkt unmittelbar genau right directly just".split())
_NEGATIVE = set("nicht niemals nie nirgends not never nowhere away ausserhalb outside".split())


def adjective(word):
    return matches(
        word,
        "alt* hoelzern* metallisch* gruen* rot* klein* gross* schwer* offen* geschlossen* staubig* verstaub* abgenutzt* abgewetzt* nass* leer* gefuellt* zerkratzt* rostig* warm* hell* gelb* blau* weiss* dunkel* lit worn open closed old empty small large green red blue warm bright dusty heavy wooden metallic",
    )


def subject(token, *, allow_lamp=False, support="table"):
    word, prop = token
    if prop:
        return prop
    choices = [k for k in stock_words(word) if (allow_lamp or k != "lamp") and STOCK[k].support == support]
    return choices[0] if len(choices) == 1 else None


def local(sequence):
    if any(w in _NEGATIVE for w, _ in sequence):
        return
    for i, (word, prop) in enumerate(sequence):
        if prop or word not in _RELATOR:
            continue
        j = i + 1
        if j < len(sequence) and sequence[j][0] in _DETERMINERS:
            j += 1
        while (
            j < len(sequence)
            and j - i <= 5
            and not sequence[j][1]
            and (adjective(sequence[j][0]) or sequence[j][0] in _ABOVE)
        ):
            j += 1
        if j >= len(sequence) or sequence[j][1] or "lamp" not in stock_words(sequence[j][0]):
            continue
        # A ledger lies under the lamp.
        left = i - 1
        if left >= 0 and sequence[left][0] in _PLACEMENT:
            left -= 1
        if left >= 0 and sequence[left][0] in _VERBS:
            left -= 1
        if left >= 0 and (key := subject(sequence[left])):
            yield key
            continue
        # Unter der Schreibtischlampe liegt ein abgewetztes Buch.
        right = j + 1
        if right >= len(sequence) or sequence[right][0] not in _VERBS:
            continue
        right += 1
        if right < len(sequence) and sequence[right][0] in _DETERMINERS:
            right += 1
        while (
            right < len(sequence)
            and right - j <= 5
            and not sequence[right][1]
            and adjective(sequence[right][0])
        ):
            right += 1
        if right < len(sequence) and (key := subject(sequence[right])):
            yield key


def neighbour(sequence, support="table"):
    """Word order determines the subject. 'Rechts' is in support coordinates."""
    if any(w in _NEGATIVE for w, _ in sequence):
        return
    for i, (word, prop) in enumerate(sequence):
        if prop or word not in {
            "vor",
            "vorm",
            "hinter",
            "hinterm",
            "in",
            "behind",
            "neben",
            "beside",
            "next",
            "right",
            "left",
            "rechts",
            "links",
        }:
            continue
        j = i + 1
        left = i - 1
        side = None
        if word in ("vor", "vorm"):
            side = "front"
        elif word in ("hinter", "hinterm", "behind"):
            side = "back"
        elif word == "in":
            if [w for w, _ in sequence[j : j + 2]] != ["front", "of"]:
                continue
            j += 2
            side = "front"
        elif word in ("next", "left", "right", "links", "rechts"):
            if j >= len(sequence):
                continue
            connector = sequence[j][0]
            if word == "next":
                if connector != "to":
                    continue
            elif connector in ("von", "vom", "of"):
                side = "left" if word in ("left", "links") else "right"
                if left >= 1 and sequence[left][0] == "the" and sequence[left - 1][0] == "to":
                    left -= 2
            else:
                continue
            j += 1
        elif left >= 0 and sequence[left][0] in ("links", "rechts"):
            side = "left" if sequence[left][0] == "links" else "right"
            left -= 1
        if j < len(sequence) and sequence[j][0] in _DETERMINERS:
            j += 1
        while j < len(sequence) and j - i <= 6 and not sequence[j][1] and adjective(sequence[j][0]):
            j += 1
        if (
            j + 1 < len(sequence)
            and not sequence[j][1]
            and sequence[j][0] in _ABOVE
            and "lamp" in stock_words(sequence[j + 1][0])
        ):
            j += 1
        if j >= len(sequence) or not (other := subject(sequence[j], allow_lamp=True, support=support)):
            continue
        if left >= 0 and sequence[left][0] in _PLACEMENT:
            left -= 1
        if left >= 0 and sequence[left][0] in _VERBS:
            left -= 1
        key = subject(sequence[left], allow_lamp=True, support=support) if left >= 0 else None
        if not key:
            right = j + 1
            if right >= len(sequence) or sequence[right][0] not in _VERBS:
                continue
            right += 1
            if right < len(sequence) and sequence[right][0] in _DETERMINERS:
                right += 1
            while (
                right < len(sequence)
                and right - j <= 5
                and not sequence[right][1]
                and adjective(sequence[right][0])
            ):
                right += 1
            key = (
                subject(sequence[right], allow_lamp=True, support=support)
                if right < len(sequence)
                else None
            )
        if key and other != key:
            yield key, other, side


def fragments(text, lookup):
    # A drink name does not turn the contents into a separate prop.
    text = re.sub(r"\b(?:mit|of|with) (?:tea|tee|water|wasser|coffee|kaffee)\b", " ", text, flags=re.I)
    clause = []
    for context, word, minus, prop in phrases(text, lookup):
        if not context or minus or word in ("and", "und", "or", "oder"):
            if clause:
                yield clause
            clause = []
        if not minus:
            clause.append((word, prop))
    if clause:
        yield clause


def collect(guide, doc, prose, lookup, review):
    cues = {}
    skipped = set()
    if guide.auto_relations:
        rows = [
            ("brief", direction(prose)),
            *((f"shot-{i:03}", direction(b.text)) for i, b in enumerate(doc.shots, 1)),
        ]
        for shot, text in rows:
            for clause in fragments(text, lookup):
                found = [(name, "lit_by", "lamp", None) for name in local(clause)]
                for support in ("table", "floor"):
                    found.extend(
                        (name, "beside", other, side) for name, other, side in neighbour(clause, support)
                    )
                for name, kind, other, side in found:
                    if name in skipped or guide.objects.get(name, Request()).partner:
                        continue
                    cue = cues.setdefault(name, dict(kind=kind, source=other, basis="storyboard", shots=[]))
                    if (
                        cue["kind"] != kind
                        or cue["source"] != other
                        or side
                        and cue.get("side", side) != side
                    ):
                        skipped.add(name)
                        del cues[name]
                        review.append(dict(issue="conflicting_placement", object=name, shot=shot))
                        continue
                    if side:
                        cue["side"] = side
                    if shot not in cue["shots"]:
                        cue["shots"].append(shot)
    for name, q in guide.objects.items():
        if q.partner:
            cues[name] = dict(
                kind="lit_by" if q.lit_by else "beside", source=q.partner, basis="guide", shots=[]
            )
            if q.side:
                cues[name]["side"] = q.side
    # A relationship inferred from a sentence may close a loop with a
    # stronger direction. Never discard an explicit placement.
    for name in sorted(cues):
        path = []
        while name in cues:
            if name in path:
                loop = path[path.index(name) :]
                soft = [k for k in loop if cues[k]["basis"] == "storyboard"]
                if not soft:
                    raise ValueError(f"{name}: cyclic placement relationship")
                review.append(dict(issue="cyclic_placement", objects=sorted(loop)))
                for k in soft:
                    del cues[k]
                break
            path.append(name)
            name = cues[name]["source"]
    return cues


def bind(arrangement):
    guide, analysis = arrangement.guide, arrangement.analysis
    cues = analysis.get("placement_cues", {})
    if not cues:
        return
    by_id = {q["id"]: (key, q) for key, shelf in arrangement.shelves.items() for q in shelf["items"]}
    by_id.update((q["id"], ("floor", q)) for q in arrangement.placements)
    lamps = {key for key, entry in arrangement.items.items() if entry["asset"] == "set.lamp@1"}
    for key, cue in sorted(cues.items()):
        source = cue["source"]
        explicit = cue["basis"] == "guide"
        kind = cue["kind"]
        lighting = kind == "lit_by"
        request = guide.objects.get(key, Request())
        fixture = guide.objects.get(source, Request())
        reason = None
        if key not in by_id or source not in by_id:
            reason = "unavailable"
        elif by_id[key][0] != by_id[source][0] or (lighting and by_id[key][0] == "floor"):
            reason = "different_supports"
        elif by_id[key][1]["count"] != 1 or by_id[source][1]["count"] != 1:
            reason = "multiple_items"
        elif lighting and not explicit and len(lamps) != 1:
            reason = "ambiguous_lamp"
        elif lighting and (source not in lamps or not arrangement.specs[source].lit):
            reason = "unlit"
        elif not explicit and request.at is not None and fixture.at is not None:
            reason = "fixed_positions"
        if reason:
            if explicit:
                raise ValueError(f"{key}: {kind} {source} unavailable ({reason})")
            cue["skipped"] = reason
            if reason != "fixed_positions":
                analysis["review"].append(
                    dict(
                        issue="prop_lighting" if lighting else "prop_neighbour",
                        object=key,
                        source=source,
                        reason=reason,
                    )
                )
            continue
        support, item = by_id[key]
        item[kind] = source
        if lighting and fixture.zone is None and fixture.at is None:
            source_item = by_id[source][1]
            if "at" not in source_item and source_item["zone"] != "any":
                source_item["prefer_zone"] = source_item["zone"]
                source_item["zone"] = "any"
                arrangement.audit[source].update(prefer_zone=source_item["prefer_zone"], zone="any")
        if cue.get("side"):
            item["side"] = cue["side"]
        if request.at is None and request.zone is None:
            item.pop("at", None)
            item["zone"] = "any"
        cue["on"] = support
        arrangement.audit[key].update(
            {k: item[k] for k in (kind, "side") if k in item}, at=item.get("at"), zone=item["zone"]
        )
