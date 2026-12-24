"""Traceable scene cues. Explicit prop declarations always take precedence.

A cue describes a location, state or part. It is not a request for a separate
mesh. Uncertain or independently placed parts remain in the object inventory.
"""

import re

from .artdirection import clauses, matches, phrases, plain, prop_words, stock_words, vessel_for
from .decor import UPKEEP

# Normalised tokens, kept separate from the object catalogue. Only an explicit
# location or building element is eligible to become architecture.
PLACES = {
    "corridor": "flur flurs flure fluren korridor* gang gaenge hallway* corridor*",
    "room": "saal saals saales saele raum raums raumes zimmer* halle hall halls room rooms",
    "door": "tuer tueren eingangstuer* fluegeltuer* doppeltuer* tuerrahmen* tueroeffnung* durchgang durchgaenge door doors doorway* doorframe* passage archway*",
    "window": "fenster fenstern fensters sprossenfenster* oberlicht* window windows skylight*",
    "wall": "wand waende wandes rueckwand* seitenwand* stirnwand* trennwand* wall walls partition*",
    "floor": "fussboden* boden bodens floor flooring",
    "ceiling": "decke decken deckenputz ceiling ceilings",
    "tile": "geflies* gekachel* fliese fliesen kacheln kachel wandfliesen* bodenfliesen* tiles tile tiled tiling",
    "paper": "tapete* tapeziert* wallpaper*",
    "panel": "vertaefel* holzverkleidung* wandpaneel* panelling paneling wainscot*",
    "plaster": "putz verputz* wandputz* plaster stucco",
    "pipes": "rohre rohren rohrleitung* wasserrohre* heizungsrohre* pipework piping pipes",
    "cable": "kabel kabeln kabelstrang* kabelbuendel* cables wires wiring",
    "radiator": "heizkoerper* heizkoerpern radiator radiators",
}
CONTEXT = {
    "upkeep": "schmutz staub dreck muell schutt abfall abfaelle truemmer* unordnung sauberkeit dirt dust grime rubble debris litter",
    "power": "strom stromversorgung stromausfall* elektrizitaet electricity blackout",
    "space": "enge weite raumtiefe raumhoehe perspektive bildtiefe distance depth lighting daylight atmosphaere stimmung",
    "direction": "ausstattung gewalt dokumente hinweis* text bildrand bildausschnitt orientierung eingangsseite seitenlicht "
    "naeher weiter anfang schluss ende beginn bewegung name namen farbfilm querformat hochformat sekunden "
    "closer further beginning end movement landscape-format portrait-format seconds",
    "weather": "wind boee boeen windstoss windstoesse regen schauer wetter sonnenschein gust gusts breeze windstorm rain weather",
    "lighting": "lichtstreifen* lichtkegel* lichtstrahl* spiegelung* reflexe neonrot tuerkis reflections reflection",
    "location": "grossstadt* innenstadt* stadt staedte viertel aussenaufnahme* aussenbereich* aussenszene* "
    "downtown city cities neighborhood neighbourhood outdoor outdoors exterior",
    "time": "fruehling sommer herbst winter mittag mitternacht mittags morgens abends afternoon midnight noon dusk dawn "
    "zwanziger dreissiger vierziger fuenfziger sechziger siebziger achtziger neunziger",
    "material": "chrom lack mattlack aluminium porzellan chrome porcelain",
}
WEEKDAY = re.compile(
    r"(?:montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|sonnabend)(?:morgen|mittag|nachmittag|abend|nacht)?s?"
    r"|(?:mon|tues|wednes|thurs|fri|satur|sun)days?"
)
# Weak ownership (e.g. the next sentence) needs a compatible parent. A
# possessive or an explicit 'with' can also link an unfamiliar compound.
PARTS = {
    "raeder raedern rad rollen raedchen radachsen wheel wheels caster casters": r"(wagen|karren|karre|fahrzeug|radstuhl|cart|trolley|chair|bicycle|bike|car|truck)s?$",
    "griff griffe tuergriff* henkel knauf kurbel handle handles latch knob": r"(schrank|lade|truhe|kasten|tuer|koffer|geraet|kanne|tasse|wagen|cabinet|case|drawer|door|jug|mug|cart)s?$",
    "auflage polster polsterung kopfstuetze lehne rueckenlehne sitzflaeche kissen cushion cushions padding backrest": r"(stuhl|liege|tisch|bank|sofa|sessel|hocker|seat|chair|bench|table|couch)s?$",
    "fassung fassungen schirm lampenschirm sockel sockets socket reflector reflectors": r"(lampe|leuchte|scheinwerfer|lamp|light|lantern|spotlight)s?$",
    "metallfuss standfuss fuss fuesse bein beine leg legs pedestal foot feet": r"(tisch|stuhl|liege|bank|geraet|leuchte|lampe|fan|table|chair|bench|lamp)s?$",
    "kante kanten rand rahmen ecke seite wandung deckel oberseite unterseite rim rims edge edges lid frame": r".+",
    "streben ablage ablagen holme spokes rails braces trays": r"(wagen|regal|stuhl|cart|chair|trolley|shelf)s?$",
    "scharnier scharniere schubladen hinges hinge drawers": r"(schrank|kommode|tuer|truhe|kasten|cabinet|desk|door|box|chest)s?$",
    "zeiger zifferblatt skala knoepfe dials dial buttons": r"(uhr|wecker|radio|geraet|clock|dial|gauge)s?$",
}
STATES = {
    **UPKEEP,
    "cracked": "gesprungen* rissig* geriss* cracked",
    "shattered": "eingeschlagen* zersplittert* zerbroch* shattered smashed",
    "frosted": "mattiert* milchig* frosted",
    "open": "offen* geoeffnet* open opened",
    "closed": "geschloss* verschloss* closed shut",
    "bent": "verbogen* verbeult* eingedrueckt* twisted dented bent",
    "broken": "kaputt* zerbroch* zerstoert* gebroch* beschaedigt* abgeplatz* abgesplittert* bruechig* geriss* broken smashed chipped cracked damaged",
    "rust": "rostig* verrost* korrodiert* rusty rusted corroded",
    "fallen": "umgekippt* umgestuerzt* umgefallen* fallen overturned toppled",
    "wet": "feucht* nass* damp wet",
    "empty": "leer* empty missing fehlend*",
    "dark": "dunkl* dunkel* dark dim",
    "old": "alt alte alten alter altes altem verwittert* abgenutzt* verlass* stillgelegt* old worn weathered abandoned",
}
NUMBERS = {
    **{str(i): i for i in range(1, 7)},
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fuenf": 5,
    "sechs": 6,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
}


def category(word, groups):
    return next((key for key, pattern in groups.items() if matches(word, pattern)), None)


def place(word, sentence, building):
    kind = category(word, PLACES)
    if kind:
        if kind == "ceiling" and re.search(
            r"\b(?:bett|umhuellt|liegt auf|zugedeckt|wolldecke)\b", sentence
        ):
            return None
        return kind
    if re.fullmatch(r"[a-z-]+(?:saal|raum|zimmer|halle|hall|room)s?", word):
        return "room"
    if re.fullmatch(
        r"[a-z-]*(?:krankenhaus|klinik|fabrik|gebaeude|bahnhof|sanatorium|hospital|factory|building)(?:es|s)?",
        word,
    ):
        return "building"
    if (
        word in ("fluegel", "wing")
        and building
        and not re.search(r"\b(musik|klavier|piano|spielt|flugzeug)\b", sentence)
    ):
        return "building"
    return None


def descriptors(context):
    # Keep a condition with its noun. A broken reflection on the road does not damage the road.
    local = []
    for word in reversed(context):
        if word in {
            "auf",
            "in",
            "am",
            "vor",
            "ueber",
            "unter",
            "neben",
            "hinter",
            "on",
            "at",
            "over",
            "under",
            "beside",
            "behind",
        }:
            break
        local.append(word)
    return [k for k, pattern in STATES.items() if any(matches(w, pattern) for w in local)]


def owner(tokens, index, family, candidates, previous):
    context, word, _, _ = tokens[index]
    tail = tokens[index + 1 : index + 5]
    # "edge of the desk", "der Fuß des Tisches"
    if tail and tail[0][1] in ("des", "der", "einer", "eines", "vom", "von", "of"):
        for j in range(index + 1, index + 1 + len(tail)):
            if j in candidates:
                return candidates[j][0]
    if set(context) & {
        "lose",
        "losen",
        "loses",
        "loose",
        "separate",
        "separat",
        "abgebauten",
        "detach",
        "detached",
        "ersatz",
    }:
        return None
    if tail and matches(tail[0][1], "lieg* steht stehen* sit sits rests lies stand stands"):
        return None
    left = [(j, k, w) for j, (k, w) in candidates.items() if j < index]
    if left:
        j, key, label = left[-1]
        between = [t[1] for t in tokens[j + 1 : index]]
        if word in ("kante", "rand", "edge", "rim") and set(between) & {"an", "am", "at", "on"}:
            return key
        if set(between) & {
            "mit",
            "with",
            "samt",
            "including",
            "dessen",
            "seinen",
            "seiner",
            "ihren",
            "its",
        }:
            return key
        if not between and re.search(family, label):
            return key
    if (
        previous
        and re.search(family, previous[1])
        and (family != ".+" or set(context) & {"seine", "ihre", "dessen", "its", "their"})
    ):
        return previous[0]
    return None


def understand(rows, entries, guide):
    from .discovery import LIST

    lookup = prop_words(entries)
    building = any(
        re.search(
            r"\b\w*(krankenhaus|klinik|fabrik|gebaeude|sanatorium|hospital|building|factory)\w*\b", plain(s)
        )
        for _, _, s in rows
    )
    declared = set(guide.props) | set(guide.objects)
    places, states, parts, relations = [], [], [], []
    classified, independent = set(), set()
    for number, shot, line in rows:
        previous = None
        explicit = bool(LIST.match(line))
        for sentence in re.split(r"[.;!?]", line):
            # The stock matcher treats with/mit as a new clause. Here it
            # explicitly links a component to its owner.
            tokens = list(phrases(re.sub(r"\b(?:mit|with)\b", "samt", sentence, flags=re.I), lookup))
            clean = plain(sentence)
            kinds = {}
            candidates = {}
            for i, (before, word, neg, key) in enumerate(tokens):
                if neg:
                    continue
                named = explicit or key in declared
                loc = None if named else place(word, clean, building)
                state = None if named else category(word, CONTEXT)
                if not named and WEEKDAY.fullmatch(word):
                    state = "time"
                if not named and vessel_for(before, word):
                    state = "filling"
                if key and not named and not state and category(word, STATES):
                    state = "condition"
                family = (
                    None if named else next((p for group, p in PARTS.items() if matches(word, group)), None)
                )
                kinds[i] = loc, state, family
                if not (loc or state or family):
                    stock = stock_words(word) if not key else []
                    if key or len(stock) == 1:
                        candidates[i] = (key or stock[0], word)
            for i, (context, word, neg, key) in enumerate(tokens):
                if neg:
                    continue
                loc, state, family = kinds[i]
                record = dict(line=number, shot=shot, word=word)
                flags = descriptors(context)
                if flags:
                    record["states"] = flags
                if loc:
                    if loc in ("door", "window", "radiator", "pipes", "cable"):
                        count = next((NUMBERS[w] for w in reversed(context[-4:]) if w in NUMBERS), None)
                        if count:
                            record["count"] = count
                        if any(matches(w, "links link* left") for w in context):
                            record["side"] = "left"
                        elif any(matches(w, "rechts recht* right") for w in context):
                            record["side"] = "right"
                    places.append(dict(type=loc, **record))
                elif state:
                    if state == "power" and re.search(
                        r"abgeschaltet|ausgefallen|unterbrochen|stromausfall|blackout|cut off|switched off",
                        clean,
                    ):
                        record["value"] = "off"
                    states.append(dict(type=state, **record))
                elif family and (parent := owner(tokens, i, family, candidates, previous)):
                    parts.append(dict(parent=parent, **record))
                else:
                    if key:
                        independent.add(key)
                    if i in candidates and flags:
                        states.append(dict(type="object", object=candidates[i][0], **record))
                    continue
                if key:
                    classified.add(key)
            if candidates:
                first = next(iter(candidates.values()))
                if (
                    previous
                    and previous[0] != first[0]
                    and re.match(r"\s*(darueber|above it|above this)\b", clean)
                ):
                    relations.append(
                        dict(type="above", object=first[0], target=previous[0], line=number, shot=shot)
                    )
                previous = list(candidates.values())[-1]
    for key in classified - independent - declared:
        entries.pop(key, None)
    return dict(architecture=places, states=states, parts=parts, relations=relations)


def suggests_plan(reading):
    features = {c["type"] for c in reading["architecture"]} - {
        "room",
        "building",
        "floor",
        "wall",
        "ceiling",
    }
    return {"corridor", "door"} <= features or (len(features) >= 3 and bool(features & {"window", "door"}))


def draft(guide, reading, condition, review, story):
    """Suggest a small editable plan. Repeated mentions across shots refer to the same set."""
    from .discovery import ROOM
    from .room_plan import FloorPlan, Opening, Room, Service

    cues = reading["architecture"]
    groups = {key: [c for c in cues if c["type"] == key] for key in PLACES}

    def hint(kind, field, default=None):
        return next((row[field] for row in groups[kind] if field in row), default)

    def marked(kind, flag):
        return any(flag in row.get("states", []) for row in groups[kind])

    dimensions = {tuple(float(v.replace(",", ".")) for v in m.groups()) for m in ROOM.finditer(story)}
    size = next(iter(dimensions)) if len(dimensions) == 1 else None
    if size and not all(lo <= n <= hi for n, lo, hi in zip(size, (2.6, 2.6, 2.35), (36, 40, 12))):
        size = None
    width, depth, height = guide.room or size or (8.0, 7.0, 3.62)
    finish = next((x["type"] for x in cues if x["type"] in ("tile", "panel", "paper")), "plaster")
    rooms = {
        "main": Room(
            size=(width, depth),
            lining=finish,
            floor="tile" if finish == "tile" else "wood" if finish == "panel" else "stone",
            wall=guide.palette.get("plaster", "cdc5ad"),
            trim=guide.palette.get("paint", "628883"),
        )
    }
    openings, services = {}, {}
    side = hint("door", "side", "front")
    if groups["corridor"]:
        delta = 1 if side in ("front", "right") else -1
        along = side in ("left", "right")
        rooms["corridor"] = Room(
            size=(2.6, depth) if along else (width, 2.6),
            at=(delta * (width + 2.6) / 2, 0) if along else (0, delta * (depth + 2.6) / 2),
            lining=finish,
            wall="a6a18b",
            trim="505e53",
        )
    if groups["door"] or groups["corridor"]:
        wide = any(row["word"].startswith(("fluegel", "doppel")) for row in groups["door"])
        openings["entry"] = Opening(
            side=side,
            width=1.86 if wide else 1.24,
            closed=marked("door", "closed") and not marked("door", "open"),
            broken=marked("door", "broken"),
        )
    win = hint("window", "side", "left")
    if win == side and "entry" in openings:
        win = "right" if side == "left" else "left"
        if hint("window", "side"):
            review.append(dict(issue="check_window_side", side=win))
    if (groups["window"] or guide.windows) and guide.windows is not False:
        span = depth if win in ("left", "right") else width
        count = max([1, *[r.get("count", 1) for r in groups["window"]]])
        if span / count < 1.07:
            review.append(dict(issue="check_window_count", requested=count))
            count = int(span / 1.07)
        pitch = span / count
        for i in range(count):
            glazing = next(
                (
                    k
                    for k in ("shattered", "cracked", "frosted")
                    if marked("window", k) and (i == 0 or k == "frosted")
                ),
                "clear",
            )
            broken = glazing == "clear" and marked("window", "broken") and not i
            openings[f"window{i + 1}"] = Opening(
                kind="window",
                side=win,
                width=min(2.42, pitch - 0.55),
                height=min(height - 1.42, 2.44),
                sill=0.98,
                offset=round(pitch * (i + 0.5) - span / 2, 4),
                broken=broken,
                glazing=glazing,
                residue=None
                if broken
                else 0.85
                if marked("window", "dirty")
                else 0.0
                if marked("window", "clean")
                else None,
            )
    for kind, wall, y, w in (
        ("radiator", win, 0.445, 1.66),
        ("pipes", "back", height - 0.3, 4.25),
        ("cable", "right", height - 0.68, 3.86),
    ):
        if not groups[kind]:
            continue
        wall = hint(kind, "side", wall)
        if kind in ("pipes", "cable") and wall == win and groups["window"]:
            wall = "right" if win != "right" else "back"
        n = hint(kind, "count", 1) if kind == "radiator" else 1
        for i in range(n):
            key = kind if not i else f"{kind}{i + 1}"
            if kind == "radiator" and n == 1 and wall == win and "window1" in openings:
                x = openings["window1"].offset
            else:
                x = None
            span = depth if wall in ("left", "right") else width
            services[key] = Service(
                kind=kind, side=wall, width=min(w, span - 0.64), y=round(y, 5), offset=x
            )
    # A proposal can omit an impossible service. A user-supplied plan must fail loudly.
    # Wear on a single old prop is not evidence that the whole building is damaged.
    damaged = any(
        not neg
        and matches(word, "verlassen* zerfall* verfall* verwahrlost* abandoned derelict ruined decaying")
        for _, word, neg in clauses(story)
    )
    damaged = damaged or any(
        "broken" in c.get("states", []) and c["type"] in ("tile", "plaster", "room", "wall") for c in cues
    )
    plan = FloorPlan(
        height=height,
        rooms=rooms,
        openings=openings,
        damage=condition["wear"] if damaged or guide.wear is not None else 0.0,
        frame=guide.palette.get("frame", "5a5544"),
    )
    for name, s in services.items():
        try:
            plan = FloorPlan.model_validate({**plan.model_dump(), "services": {**plan.services, name: s}})
        except ValueError:
            review.append(dict(issue="check_service_position", service=name, side=s.side))
    review.append(dict(issue="confirm_floorplan", rooms=list(rooms), openings=list(openings)))
    return plan


def doorway_view(text, plan, connections):
    """Only choose a side when a single shared opening identifies the reverse angle."""
    doors = [
        k
        for k, o in plan.openings.items()
        if o.kind in ("door", "passage") and len(connections[k]) == 2 and not o.closed
    ]
    if len(doors) != 1:
        return None, None
    for before, word, negative in clauses(text):
        if negative or category(word, PLACES) != "door":
            continue
        if set(before) & {"durch", "through"}:
            return doors[0], "through"
        if set(before) & {"zur", "zum", "toward", "towards", "facing"} and re.search(
            r"\b(?:blick|gegenblick|rueckblick|reverse|looking|view)\b", plain(text)
        ):
            return doors[0], "towards"
    return None, None


def architectural_target(text, plan):
    for _, word, neg in clauses(text):
        if neg:
            continue
        kind = category(word, PLACES)
        if kind in plan.rooms and kind != "room":
            return kind
        for key, item in [*plan.openings.items(), *plan.services.items()]:
            if item.kind == kind or kind == "door" and item.kind == "passage":
                return key
    return "center"
