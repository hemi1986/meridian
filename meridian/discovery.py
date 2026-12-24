"""Find candidate props in timed directions. No generator or remote model is involved."""

import re
from collections import defaultdict

from .artdirection import (
    SETTINGS,
    STOCK,
    clauses,
    compounds,
    matches,
    mentions,
    plain,
    prop_words,
    stock_words,
    words,
)
from .briefing import story_lines
from .inscriptions import direction
from .io import digest
from .prop_library import PropEntry

ROOM = re.compile(
    r"\b(?:raum|raummaße|raummasse|room|room size)\s*:?\s*"
    r"(\d+(?:[.,]\d+)?)\s*m?\s*[x×]\s*(\d+(?:[.,]\d+)?)\s*m?\s*[x×]\s*"
    r"(\d+(?:[.,]\d+)?)\s*m\b",
    re.I,
)
LIST = re.compile(
    r"^\s*(?:[-*]\s*)?(objekte|requisiten|hauptmotive?|hintergrund|props|subjects?|background)\s*:\s*(.+)",
    re.I,
)
# Only suggest a noun when we have a local cue. Supplied phrases always win.
GERMAN = re.compile(
    r"\b(?i:ein(?:e|em|en|er|es)?|der|die|das|dem|den|des|am|vom|zum|zur|"
    r"zwei|drei|vier|fünf|sechs|nahaufnahme|detail|mit|ohne|kein(?:e|em|en|er|es)?|\d{1,2})"
    r"(?:\s+[a-zäöüß][\w-]*[emnrst],?){0,3}\s+([A-ZÄÖÜ][\w-]+)\b"
)
BARE_NOUN = re.compile(
    r"(?:^|[.,;:]\s*|\bund\s+|\b(?:steht|liegt|hängt|stehen|liegen|hängen)\s+)"
    r"([A-ZÄÖÜ][\w-]+)(?=\s+(?:auf|neben|im|an|in|am|steht|liegt|hängt|und)\b|[,;.!?]|$)"
)
ENGLISH = re.compile(
    r"\b(?:a|an|the|two|three|four|five|six|without|no|close[- ]up of)\s+"
    r"([a-z][a-z-]*(?:\s+[a-z][a-z-]*){0,6})",
    re.I,
)
STOP = set(
    "is are as sits sit stands stand hangs hang mounted lies lie on above below next in at from "
    "to near of beside by behind against under with without or and over around through into moves "
    "tracks pans shows reveals faces rests across slowly towards toward along out between inside".split()
)
ADJECTIVE = set(
    "a an the old small large big dusty broken rusted rusty worn chipped weathered aged abandoned "
    "adjustable metal wooden iron steel brass copper ceramic cracked dark light blue green red white "
    "black grey yellow brown heavy vintage battered dirty silver silent round open empty single "
    "clean spotless pristine sterile organized tidy messy cluttered neat unfurnished".split()
)
SCENE_WORDS = (
    "kamera* langsam* nah weit schnittbild* dann jetzt daneben davor danach hinten vorne dort links rechts oben unten blick* fahrt* nahaufnahme* szene* aufnahme* schnitt* einstellung* bild* vordergrund* "
    "hintergrund* halbtotal* totale* detail* fokus* schwenk* bogen winkel* richtung* hoehe* "
    "seite* mitte* ecke* abstand* achse* licht* sonne* schatten* regen* staub* nebel* luft* "
    "abend* morgen* tag nacht* zeit* person* mensch* mann frau kind figur* "
    "darueber darunter dahinter ruhe tageslicht oberflaechen film "
    "boden* wand waende wandes rueckwand* seitenwand* decke tuer* fenster* durchgang* eingang* "
    "raum* tischplatte* holz metall stahl messing glas "
    "camera* view* scene* shot* lens* frame* close-up* closeup* detail* focus foreground background "
    "corner middle side angle left right centre center wall* ceiling* floor* door* window* entrance "
    "sun* light* dust smoke shadow* night daylight person* man woman child"
)
LOCATION_WORDS = " ".join(SETTINGS.values())
WALL = re.compile(r"\b(?:an (?:der|die)|on (?:a|the)) (?:[a-z-]+ ){0,2}(?:\w*wand|wall)\b")
ABOVE = re.compile(r"\b(?:darueber|(?:an|von) der decke)\s+haeng(?:t|en)\s+")
HANGS = r"\s+(?:haeng(?:t|en) (?:an|von) der decke|hangs? from the ceiling)\b"


def lines(doc, text):
    shots = {b.line: (f"shot-{i:03}", b.text) for i, b in enumerate(doc.shots, 1)}
    for number, line in enumerate(story_lines(text), 1):
        if number in shots:
            shot, line = shots[number]
        elif not line.strip() or line.lstrip().startswith(("|", "#")):
            continue
        else:
            shot = None
        yield number, shot, direction(line)


def labels(line):
    if listing := LIST.match(line):
        role = "background" if plain(listing[1]) in ("hintergrund", "background") else "main"
        for label in re.split(r"[,;]|\s+(?:und|and)\s+", listing[2], flags=re.I):
            yield label.strip(" .*"), role
        return
    for hit in BARE_NOUN.finditer(line):
        yield hit[1], None
    for hit in GERMAN.finditer(line):
        yield hit[1], None
    # Look again after a preposition rather than consuming the next noun's determiner.
    for hit in re.finditer(
        r"\b(?=a |an |the |two |three |four |five |six |without |no |close[- ]up of )", line, re.I
    ):
        match = ENGLISH.match(line, hit.start())
        if match:
            # German "an einem Wagen vorbei" must not become an English noun phrase.
            if re.match(r"an\s+(?:ein(?:em|er|en|e|es)?|der|dem|den|die|das)\b", match[0], re.I):
                continue
            tokens = []
            for token in plain(match[1]).split():
                if token in STOP:
                    break
                if tokens or token not in ADJECTIVE:
                    tokens.append(token)
            if tokens:
                yield " ".join(tokens), None


def recognized(label, lookup):
    seq = tuple(words(label))
    if not seq or len(seq) > 5 or " ".join(seq) != label or len(label) > 96:
        return True
    if len(list(clauses(label))) != len(seq):
        return True
    if any(seq[i:j] in lookup for i in range(len(seq)) for j in range(i + 1, len(seq) + 1)):
        return True
    noun = seq[-1]
    if matches(noun, SCENE_WORDS) or matches(noun, LOCATION_WORDS):
        return True
    # A stock prefix is insufficient for a new compound noun. Preserve common inflections.
    for key in stock_words(noun):
        for pattern in STOCK[key].words.split():
            if matches(noun, pattern) and noun.removeprefix(pattern.rstrip("*")) in (
                "",
                "s",
                "es",
                "en",
                "e",
                "n",
                "er",
                "ern",
                "chen",
            ):
                return True
    return False


def identifier(label, reserved):
    slug = re.sub("[^a-z0-9_-]+", "-", label).strip("-")
    if not slug or not slug[0].isalpha() or slug in reserved:
        slug = "prop-" + slug
    if len(slug) > 48 or slug in reserved:
        slug = slug[:35] + "-" + digest(label)[:12]
    if slug in reserved:
        raise ValueError(f"{label}: ambiguous ID, give the prop a distinct alias in the guide")
    return slug


def discover(rows, guide, review):
    lookup = prop_words(guide.props)
    reserved = set(STOCK) | set(guide.props) | set(guide.objects) | {"room", "hall", "floor"}
    names, inflected = set(), defaultdict(list)
    for number, _, line in rows:
        for label, role in labels(compounds(line, lookup)):
            term = " ".join(plain(label).split())
            if not role and term.endswith("s") and (term[:-1],) in lookup:
                key = lookup[(term[:-1],)]
                if (term,) not in lookup and re.search(
                    r"\b(?:des|eines)\s+(?:[\w-]+\s+){0,3}" + re.escape(term) + r"\b", plain(line)
                ):
                    inflected[key].append(term)
                    continue
            if not recognized(term, lookup):
                names.add(term)
            elif role and not any(mentions(term, lookup)[:2]):
                review.append(dict(issue="check_list_item", line=number, text=label))
        if len(names) > 256:
            raise ValueError("too many candidate props. Split the set or supply a smaller guide")
    grouped = defaultdict(list)
    for term in sorted(names):
        root = next(
            (term[: -len(s)] for s in ("s", "es") if term.endswith(s) and term[: -len(s)] in names), term
        )
        grouped[root].append(term)
    if len(grouped) + len(guide.props) > 128:
        raise ValueError("split this storyboard into sets with up to 128 local prop types")
    entries = {
        key: PropEntry.model_validate(
            {
                **guide.props[key].model_dump(exclude_unset=True),
                "words": [*guide.props[key].words, *sorted(set(extra))],
            }
        )
        for key, extra in inflected.items()
    }
    for term, aliases in grouped.items():
        key = identifier(term, reserved)
        reserved.add(key)
        entries[key] = PropEntry(words=aliases)
    # A genitive reference such as "Bein des Tischs" can point back to a
    # unique compound. Never hide an independently requested generic table.
    known = {**guide.props, **entries}
    aliases = prop_words(known)
    story = " ".join(plain(line) for _, _, line in rows)
    for stem in ("tisch", "wagen", "schrank", "leuchte", "geraet", "maschine"):
        if re.search(rf"(?<![\w-]){stem}\b", story):
            continue
        owners = [
            k
            for k, p in known.items()
            if any(plain(w).endswith(stem) and plain(w) != stem for w in p.words)
        ]
        if len(owners) != 1:
            continue
        owner = owners[0]
        extra = [
            s
            for s in (stem + "s", stem + "es")
            if (s,) not in aliases and re.search(rf"\b(?:des|seines|eines) (?:[\w-]+ ){{0,2}}{s}\b", story)
        ]
        if extra and len(known[owner].words) + len(extra) <= 32:
            entries[owner] = known[owner].model_copy(update={"words": [*known[owner].words, *extra]})
    return entries


def evidence(rows, props):
    """Match the same phrases as the layout planner, including local exclusions."""
    lookup = prop_words(props)
    sources, hosts, roles = defaultdict(list), defaultdict(set), {}
    for number, shot, line in rows:
        listing = LIST.match(line)
        for part in re.split(r"[.;!?]", compounds(line, lookup)):
            hits, _, _ = mentions(part, lookup)
            for key, word in hits.items():
                sources[key].append(dict(line=number, shot=shot, word=word))
                if re.search(r"\b(?:im hintergrund|in the background)\b", plain(part)):
                    roles.setdefault(key, "background")
                if listing:
                    roles[key] = (
                        "background" if plain(listing[1]) in ("hintergrund", "background") else "main"
                    )
            tokens = plain(part)
            # A suspended prop needs an explicit mount height. Keep the clue local to
            # its subject, so "above hangs a light with sockets" does not hang the sockets.
            if above := ABOVE.search(tokens):
                tail = tokens[above.end() :]
                first = min(
                    (
                        (m.start(), k)
                        for k, word in hits.items()
                        if (m := re.search(r"\b" + re.escape(word) + r"\b", tail))
                    ),
                    default=None,
                )
                if first and first[1] in props:
                    hosts[first[1]].add("suspended")
            for key in hits.keys() & props.keys():
                if re.search(r"\b" + re.escape(hits[key]) + HANGS, tokens):
                    hosts[key].add("suspended")
                if WALL.search(tokens):
                    hosts[key].add("wall")
                for host in ("table", "drawers"):
                    if host in hits and re.search(
                        r"\b(?:auf|on|atop)\s+(?:[\w-]+\s+){0,3}" + re.escape(hits[host]) + r"\b", tokens
                    ):
                        hosts[key].add(host)
    return sources, hosts, roles
