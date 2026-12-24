"""Translate use and upkeep into independent, inspectable set-dressing choices."""

from typing import Annotated, Literal

from pydantic import Field

from .spec import Name, Point, Record

Fraction = Annotated[float, Field(ge=0, le=1, strict=True)]
Use = Literal["neutral", "office", "home", "workshop", "care", "shop"]
Kind = Literal[
    "organizer",
    "papers",
    "phone",
    "pencils",
    "bottles",
    "tools",
    "plant",
    "books",
    "clock",
    "board",
    "hooks",
    "shelf",
    "print",
    "rack",
    "bin",
    "boxes",
    "basket",
    "sheet",
    "leaf",
    "chips",
    "litter",
    "grit",
]


class Dressing(Record):
    """Omitted values are inferred independently from the brief."""

    use: Use | None = None
    amount: Fraction | None = None
    disorder: Fraction | None = None
    soil: Fraction | None = None
    litter: Fraction | None = None
    omit: list[Kind] = Field(default_factory=list, max_length=32)


class Resolved(Record):
    use: Use
    amount: Fraction
    disorder: Fraction
    soil: Fraction
    litter: Fraction
    omit: list[Kind] = Field(default_factory=list, max_length=32)


class Piece(Record):
    kind: Kind
    pos: Point
    yaw: float = Field(0, ge=-720, le=720)
    scale: float = Field(1, ge=0.1, le=2)
    host: Name
    seed: int = Field(ge=0, le=4294967295, strict=True)


class Accents(Record):
    pieces: list[Piece] = Field(min_length=1, max_length=320)
    disorder: Fraction = 0.18
    soil: Fraction = 0.05


USES = {
    "care": "klinik* krankenhaus* labor laborraum* operationssaal* behandlung* praxis hospital* laboratory lab clinic* surgery ward",
    "shop": "verkaufsraum* kiosk* laden* ladenlokal* geschaeft* shop store retail checkout*",
    "office": "pfoertner* empfang* schalterraum* buero* arbeitszimmer* archiv* wachstube* bibliothek* schreibtisch* office reception* gatehouse guardhouse archive* desk library*",
    "home": "wohnung* wohnzimmer* wohnhaus* schlafzimmer* esszimmer* kueche* apartment* kitchen* living* bedroom* home domestic",
    "workshop": "werkstatt* atelier* maschinenhalle* werkbank* fabrik* wasserwerk* workshop* industrial* factory workbench*",
}


# Also consumed by the object classifier. A capitalized "Saubere" at the
# start of a shot describes the space and must not trigger a model search.
UPKEEP = {
    "pristine": "nagelneu* fabrikneu* neubau* makellos* neuwertig* frischrenoviert* pristine spotless brand-new",
    "clean": "sauber* steril* geputzt* gereinigt* gepflegt* clean sterile tidy spotless",
    "tidy": "aufgeraeumt* geordnet* ordentlich* sortiert* minimalistisch* tidy neat ordered organized minimalist*",
    "messy": "unordentlich* chaotisch* vollgestellt* zugestellt* durcheinander messy clutter* chaotic busy",
    "dirty": "schmutzig* dreckig* staubig* verdreckt* verschmutzt* filthy dirty dusty grimy",
}


def resolve(guide, setting, plan, title, story):
    from .artdirection import clauses, matches

    opt = guide.dressing
    if opt is False or opt is None and (not plan or guide.density == "bare"):
        return None
    if setting in ("valley", "shore"):
        raise ValueError("automatic dressing needs an indoor floor")
    choice = opt if isinstance(opt, Dressing) else Dressing()
    tokens = list(clauses((title or "") + "\n" + story))

    def has(pattern, neg=False):
        return any(no == neg and matches(word, pattern) for _, word, no in tokens)

    use = choice.use or next(
        (k for k, p in USES.items() if has(p)),
        {"workshop": "workshop", "pump-room": "workshop", "archive": "office"}.get(setting, "neutral"),
    )
    old = has("verlassen* verfall* zerfallen* verwahrlost* abandoned derelict ruined neglected")
    new = has(UPKEEP["pristine"])
    clean = new or has(UPKEEP["clean"]) or has("schmutz* dreck* dirt grime", True)
    tidy = has(UPKEEP["tidy"])
    messy = has(UPKEEP["messy"])
    dirty = has(UPKEEP["dirty"])
    trash = has("muell abfall abfaelle schutt* scherben* truemmer* rubbish trash debris litter rubble")
    empty = (
        any(
            matches(word, "raum zimmer saal halle room hall")
            and not no
            and any(matches(t, "leer leere leerer leeren leerem leeres empty") for t in before[-2:])
            for before, word, no in tokens
        )
        or has("unmoebliert* unfurnished")
        or any(
            word in ("leer", "empty")
            and not no
            and any(matches(t, "raum zimmer saal halle room hall") for t in before)
            for before, word, no in tokens
        )
    )
    amount = (
        0
        if empty
        else 0.94
        if messy
        else {"bare": 0.65, "sparse": 0.31, "normal": 0.68, "rich": 1.0}[guide.density]
    )
    disorder = 0.04 if tidy or new else 0.84 if messy or old else 0.14 if clean else 0.27
    soil = 0.0 if clean else 0.87 if dirty else 0.73 if old else 0.06 if use == "care" else 0.14
    litter = (
        0.0
        if clean or tidy or has("muell abfall schutt* rubbish litter debris trash rubble", True)
        else 0.87
        if trash
        else 0.67
        if old
        else 0
    )
    values = dict(use=use, amount=amount, disorder=disorder, soil=soil, litter=litter)
    values.update(choice.model_dump(exclude_none=True))
    # A missing prop should never come back through the context pass.
    banned = {
        "phone": "telefon* phone* telephone*",
        "papers": "papier* akten* paper* files",
        "books": "buch buecher* book*",
        "plant": "pflanze* blumen* plants plant flowers",
        "clock": "uhr* clock*",
        "board": "pinnwand* aushang* pinboard*",
        "bin": "papierkorb* muelleimer* wastebasket* bin bins",
        "pencils": "stifte* pencil*",
        "boxes": "karton* kisten* boxes",
        "leaf": "blaetter laub leaves",
        "bottles": "flasch* bottle*",
        "tools": "werkzeug* tools",
    }
    omit = set(choice.omit) | {k for k, p in banned.items() if has(p, True)}
    if "papers" in omit:
        omit.update(("sheet", "organizer"))
    if "tools" in omit:
        omit.add("rack")
    if "ledger" in guide.exclude:
        omit.add("books")
    if "books" in omit or "bottles" in omit:
        omit.add("shelf")
    values["omit"] = sorted(omit)
    return Resolved(**values)
