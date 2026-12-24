"""Compile concept choices to the ordinary Venue and Place contracts.

The same word has different roles in different settings. The site grammar
owns support relationships and clearances. Coordinates never come from
a picture filename or arbitrary code attached to an input.
"""

import math
import random
import re

from .artdirection import MOORING, STOCK, WATERGATE, Request, Stock, clauses, matches, plain, prop_targets
from .catalog import recipe
from .generators import landscape, rural
from .inscriptions import direction
from .io import digest
from .photo_layout import Placements
from .spec import Object
from .venue import Venue

# Primary subject, sparse complements, normal dressing, rich extras.
CONTEXT = {
    "shore": ("lake", ("ridge",), (), ()),
    "valley": ("house", ("ground", "forest"), ("leaves",), ("crate", "jar", "pot")),
    "glasshouse": (
        "table",
        ("houseglass", "fern", "crock"),
        ("tap", "leaves", "crate", "pot"),
        ("jar", "stool"),
    ),
    "workshop": (
        "table",
        ("stool", "tools"),
        ("drawers", "case", "lamp", "oil"),
        ("hose", "crate", "mug", "trolley"),
    ),
    "pump-room": (
        "pump",
        ("switchgear", "hose"),
        ("trolley", "case", "table", "tools"),
        ("oil", "crate", "lamp"),
    ),
    "archive": ("drawers", ("table", "ledger"), ("stool", "lamp", "crate"), ("paper", "mug", "suitcase")),
    "interior": ("table", ("stool",), ("drawers", "mug"), ("lamp", "ledger", "crate")),
}
# A fully constrained suggestion can still be overridden in the guide.
ZONES = dict(
    table="center",
    stool="left",
    drawers="back-left",
    crate="back-right",
    pump="left",
    switchgear="back",
    case="right",
    hose="front-left",
    trolley="right",
    bench="left",
    suitcase="right",
    lamp="back-left",
    tap="back",
    dossier="center",
    pencil="front-right",
    ledger="right",
    crock="center",
    mug="front-right",
    tools="center",
    oil="back-right",
    pot="left",
    jar="right",
    bottle="back",
    tumbler="front-left",
    glassjar="left",
    paper="left",
    fern="back",
    tyres="back-right",
)
COLORS = {
    "red": ("rot rote roten roter rotes rotem red crimson", "9e3829"),
    "blue": ("blau* blue navy", "345770"),
    "green": ("gruen* green", "45624b"),
    "white": ("weiss* white", "e6decb"),
    "black": ("schwarz* black", "272826"),
    "yellow": ("gelb* yellow", "cfa043"),
    "grey": ("grau* gray grey", "797972"),
}
MATERIALS = {
    "porcelain": "porzellan* porcelain",
    "ceramic": "keramik* ton terrakotta* clay ceramic terracotta",
    "hardwood": "holz* hoelzern* wooden timber oak",
    "enamel": "emaille* enamel*",
    "brass": "messing* brass",
    "copper": "kupfer* copper",
    "zinc": "zink* zinc",
    "steelwork": "stahl* eisern* metall* steel iron metal",
    "leather": "leder* leather",
}
COUNTS = {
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


def mentioned_modifiers(kind, notes):
    """Only modifiers in the local noun phrase may override a finish."""
    features = {}
    for context in notes:
        local = []
        for word in reversed(context):
            if word in (
                "der",
                "das",
                "den",
                "dem",
                "vor",
                "auf",
                "um",
                "ein",
                "eine",
                "einer",
                "einem",
                "einen",
                "und",
                "mit",
                "steht",
                "of",
                "by",
                "on",
                "the",
                "a",
                "and",
                "near",
            ):
                break
            local.append(word)
        for word in reversed(local):
            if word in COUNTS:
                features["count"] = COUNTS[word]
            if word.isdigit() and len(word) <= 2 and 1 <= int(word) <= 24:
                features["count"] = int(word)
            if matches(word, "niedrig* flach* low"):
                features["low"] = True
            if matches(
                word,
                "rostig* rostend* angeschlagen* zerlesen* abgeplatz* verwittert* rusty* chipped* broken",
            ):
                features["wear"] = 0.94
            if kind == "table" and matches(word, "abgenutzt* abgerieben* worn scuffed"):
                features["wear"] = 0.82
            if kind in ("dossier", "pencil") and matches(word, "abgewetzt* scuffed threadbare worn"):
                features["wear"] = 0.82
            if matches(word, "makellos* unbenutzt* neu neue neuer neuen neues new clean pristine"):
                features["wear"] = 0.018
            for key, pair in COLORS.items():
                if matches(word, pair[0]):
                    features["color"] = pair[1]
            for key, pattern in MATERIALS.items():
                if matches(word, pattern):
                    features["surface"] = key
    return features


def reading_room(analysis):
    return (
        analysis["setting"] == "archive"
        and analysis.get("architecture", {}).get("asset") == "room.archive@1"
    )


def furnishings(analysis):
    if analysis["setting"] == "interior" and analysis.get("dressing", {}).get("use") == "care":
        return "table", ("stool",), ("drawers", "lamp"), ("trolley",)
    if reading_room(analysis):
        # The rear wall already contains the catalogue and its storage.
        return "table", ("ledger",), ("stool", "lamp", "paper"), ("mug", "crate", "suitcase")
    return CONTEXT[analysis["setting"]]


def cabinet_targets(guide):
    for shot in guide.shots.values():
        for anchor in shot.anchors():
            name = (anchor or "").partition(":")[0]
            if name == "drawers" or name.startswith("drawers-") and name[8:].isdigit():
                yield name


def choose(analysis, guide):
    setting = analysis["setting"]
    disabled = set(analysis["excluded"])
    items = {}

    def suggest(kind, why):
        if kind not in disabled:
            items.setdefault(kind, why)

    for k in guide.objects:
        items[k] = "guide"
    for k in analysis["words"]:
        suggest(k, "storyboard")
    for item in guide.objects.values():
        if item.partner:
            suggest(item.partner, "lit_by" if item.lit_by else "beside")
    for k in analysis["observations"]:
        suggest(k, "observation")
    for k in prop_targets(guide):
        suggest(k, "camera")
    if setting == "exterior":
        # Keep the requested inventory. No primary table, automatic supports or room decor.
        return items
    primary, *levels = furnishings(analysis)
    if reading_room(analysis):
        if any(cabinet_targets(guide)):
            suggest("drawers", "camera")
        if any(q.on == "drawers" and q.pos is None for q in guide.objects.values()):
            suggest("drawers", "support")
    for k in list(items):
        if k not in guide.props:
            continue
        placement = guide.objects.get(k, Request())
        if placement.pos is not None:
            continue
        host = placement.on or guide.props[k].on
        if host in ("table", "drawers"):
            if host in disabled:
                raise ValueError(f"{k}: the {host} was excluded. Supply on or pos")
            suggest(host, "support")
        if setting == "valley" and host in ("floor", "table", "drawers", "room"):
            if "house" in disabled:
                raise ValueError(f"{k}: the house was excluded. Supply a position")
            suggest("house", "support")
    shore_only = {"lake", "ridge", "pier"}
    for k in list(items):
        if k not in STOCK or STOCK[k].support != "site" or k == "houseglass":
            continue
        if setting == "shore":
            if k in shore_only | {"gate", "lantern", "leaves"}:
                continue
        elif k not in shore_only and (setting == "valley" or k == "leaves"):
            continue
        if k in guide.objects:
            raise ValueError(
                f"{k}: this site object requires the {'shore' if k in shore_only else 'valley'} setting"
            )
        items.pop(k)
        if not (setting == "glasshouse" and k in ("house", "forest")):
            analysis["review"].append(dict(subject=k, issue="outside_setting"))
    if setting != "glasshouse" and "houseglass" in items:
        if "houseglass" in guide.objects:
            raise ValueError("houseglass requires the glasshouse setting")
        items.pop("houseglass")
        analysis["review"].append(dict(subject="houseglass", issue="outside_setting"))
    empty = guide.floorplan and analysis.get("dressing", {}).get("amount") == 0
    if not empty and ((not items and not guide.floorplan) or guide.density != "bare"):
        suggest(primary, "setting")
    if setting == "shore":
        if "lake" in disabled:
            raise ValueError("shore needs lake")
        suggest("lake", "support")
        if any(
            guide.objects.get(k, Request()).pos is None
            for k in items.keys() - {"lake", "ridge", "pier", "gate"}
        ):
            if "pier" in disabled:
                raise ValueError("supply a position or allow a pier to support the requested props")
            suggest("pier", "support")
    if setting == "valley":
        if "ground" in disabled:
            raise ValueError("valley needs ground")
        suggest("ground", "support")
        if "bridge" in items:
            suggest("brook", "support")
        if "shrine" in items and guide.density != "bare":
            suggest("gate", "setting")
            suggest("lantern", "setting")
        if "house" in items and guide.density in ("normal", "rich"):
            suggest("chest", "context")
            if "table" in items:
                suggest("cushion", "context")
        if "rock" in items and "brook" in items and "rock" not in guide.objects:
            items.pop("rock")
    if setting == "glasshouse":
        if "houseglass" in disabled:
            raise ValueError("glasshouse needs houseglass")
        suggest("houseglass", "support")
    count = 0 if empty else ["bare", "sparse", "normal", "rich"].index(guide.density)
    for level in levels[:count]:
        for k in level:
            suggest(k, "context")
    if setting == "archive":
        if guide.density == "rich" and items.get("ledger") == "context":
            suggest("dossier", "context")
        if "dossier" in items:
            for k in ("ledger", "paper"):
                if items.get(k) == "context":
                    del items[k]
            if guide.density == "rich":
                suggest("pencil", "context")
    for k in list(items):
        opt = guide.objects.get(k, Request())
        item = STOCK.get(opt.kind or k)
        if item and not opt.asset and item.support == "table" and not (opt.pos or opt.on):
            if "table" in disabled:
                if items[k] == "context":
                    del items[k]
                    continue
                raise ValueError(f"{k}: the table was excluded. Supply on or pos")
            suggest("table", "support")
    return items


def unpack_channels(parts):
    return {entry.partition(":")[0]: entry.split(":")[-1] for entry in parts}


def reserve_terrace(plot, occupied, extent):
    """Minimum horizontal shift of an automatic building lot.

    A lot is the axis-aligned envelope of its rotated posts. Each reserved
    rectangle excludes a corresponding rectangle of possible new centres.
    A nearest feasible point is the original centre or lies on these edges,
    including an intersection of edges from two separate obstacles.
    """
    x, z, h, w, d = plot
    xmax, zmax = extent - w, extent - d
    if xmax < 0 or zmax < 0:
        raise ValueError("the building lot is larger than ground.params.extent")
    limits = []
    xs, zs = {x, -xmax, xmax}, {z, -zmax, zmax}
    for index, (u, v, y, a, b) in occupied:
        # The terrain pass grades the plates in order. A later *higher*
        # terrace must keep the entire grading shoulder off the lower deck.
        rise = (h - y) * (1 if index < 0 else -1)
        gap = landscape.SHOULDER if rise > 0.21 else 1.0
        left, right = u - a - w - gap, u + a + w + gap
        back, front = v - b - d - gap, v + b + d + gap
        xs.update((left, right))
        zs.update((back, front))
        limits.append((left, right, back, front))
    candidates = (
        ((p - x) ** 2 + (q - z) ** 2, p, q)
        for p in xs
        if abs(p) <= xmax
        for q in zs
        if abs(q) <= zmax
        if not any(l < p < r and b < q < f for l, r, b, f in limits)
    )
    choice = min(candidates, default=None)
    if choice is None:
        raise ValueError("no open terrace. Use fewer houses or increase ground.params.extent")
    return (*choice[1:], h, w, d)


def visible_bolt(text):
    """Distinguish a lit landscape from a request for the discharge itself."""
    line = plain(text)
    if re.search(
        r"\b(?:ohne|kein\w*|no|without)\s+(?:(?:a|any|the|einen?|den)\s+)?"
        r"(?:(?:sichtbar\w*|verzweigt\w*|gezackt\w*|visible|branching|jagged|forked)\s+)*"
        r"(?:lightning(?:\s+bolt\w*)?|bolt\w*|blitz\w*|gabelblitz\w*)\b",
        line,
    ):
        return False
    if re.search(
        r"\b(?:nicht sichtbar|not visible|off[- ]screen|ausserhalb des bildes|off camera)\b", line
    ):
        return False
    return bool(
        re.search(
            r"\b(?:gabelblitz\w*|blitzschlag\w*|(?:sichtbar\w*|verzweigt\w*|gezackt\w*)\s+blitz\w*"
            r"|blitz(?:e)?\s+(?:(?:ist |wird )?sichtbar|schlaegt|am himmel|ueber dem|zuckt|zerreisst|durchzuckt)"
            r"|(?:forked|branching|visible|jagged)\s+lightning|lightning\s+(?:bolt\w*|forks|streaks))\b",
            line,
        )
    )


class Arrangement:
    def __init__(self, doc, analysis, guide, palette, subjects, observations=()):
        self.photographs = Placements(guide, observations, analysis)
        guide = self.photographs.guide
        self.doc, self.guide, self.analysis = doc, guide, analysis
        self.setting = analysis["setting"]
        self.seed = guide.seed
        if self.seed is None:
            self.seed = int(digest("design-1", guide.location or doc.id, self.setting)[:8], 16)
        self.palette, self.subjects = palette, subjects
        self.condition = analysis["condition"]
        self.reason = choose(analysis, guide)
        self.props = {}
        self.dimensions = {}
        for record in observations:
            for m in record["measurements"]:
                if m["object"] not in self.reason:
                    raise ValueError(f"{m['object']}: measured object outside setting or suppressed")
                self.dimensions.setdefault(m["object"], {})[m["field"]] = m["value_m"]
                if "plane" in m:
                    shape = record["planes"][m["plane"]]
                    concerns = []
                    if shape["basis"] == "assumed":
                        concerns.append("Bezugsmaß angenommen")
                    if not shape["checks"]:
                        concerns.append("kein unabhängiges Kontrollmaß")
                    if m["extrapolated"]:
                        concerns.append("Strecke außerhalb des Rechtecks")
                    if concerns:
                        analysis["review"].append(
                            dict(
                                issue="measurement",
                                subject=m["object"] + "." + m["field"],
                                source=record["id"],
                                plane=m["plane"],
                                text=", ".join(concerns),
                            )
                        )
        self.items, self.audit, self.fixed, self.placements = {}, {}, [], []
        self.shelves = {}
        self.specs = {}

        self.width, self.depth, self.height = guide.room or (
            (9.1, 15.6, 6.2)
            if self.setting == "glasshouse"
            else (10.4, 12.6, 4.7)
            if self.setting == "pump-room"
            else (8.8, 9.4, 3.78)
        )
        if guide.floorplan:
            self.width, self.depth = guide.floorplan.rooms["main"].size
            self.height = guide.floorplan.height
        self.rooms = {}

        self.primary = None if self.setting == "exterior" else furnishings(analysis)[0]

    def stream(self, key):
        return random.Random(digest("distribution", self.seed, key))

    def item(self, key):
        opt = self.guide.objects.get(key, Request())
        kind = opt.kind or key
        if key in self.props:
            data = self.props[key]
            stock = Stock(
                "", data["asset"], support=self.guide.props[key].on, preset=tuple(data["params"].items())
            )
            return opt, kind, stock
        tied = (
            self.setting == "shore"
            and kind == "pier"
            and (
                "hitch" in opt.params
                or "fibre_detail" in opt.params
                or self.analysis.get("pier_hitch")
                and opt.params.get("line", True)
            )
        )
        if opt.asset:
            stock = Stock("", opt.asset)
        elif tied:
            stock = MOORING
        else:
            if kind not in STOCK:
                raise ValueError(f"{key}: supply kind or asset in guide.objects")
            stock = WATERGATE if self.setting == "shore" and kind == "gate" else STOCK[kind]
            if kind == "bottle" and (
                "surface" in opt.params
                or "surface" in mentioned_modifiers(kind, self.analysis["modifiers"].get(kind, []))
            ):
                stock = Stock(
                    "",
                    "set.crock@1",
                    ("color:frame",),
                    "table",
                    preset=(("shape", "bottle"), ("surface", "enamel")),
                )
            if self.setting == "shore" and kind in ("lantern", "leaves"):
                stock = Stock(stock.words, stock.asset, stock.colors, "pier")
        if self.setting == "shore" and key in ("lake", "ridge", "gate", "pier"):
            expected = WATERGATE if key == "gate" else MOORING if tied else STOCK[key]
            if stock.asset != expected.asset:
                raise ValueError(
                    f"{key}: shore requires {expected.asset}. Give another object its own name"
                )
        if recipe(stock.asset).family != "static":
            raise ValueError(f"{key}: choose a rigid built-in recipe")
        return opt, kind, stock

    def params(self, key, defaults=None, *, source=None):
        if key in self.items or source and key in self.reason:
            raise ValueError(f"{key}: reserved by a repeated placement")
        opt, kind, stock = self.item(source or key)
        q = recipe(stock.asset)
        fields = q.schema.model_fields
        params = dict(stock.preset)
        channels = unpack_channels(stock.colors)
        hints = mentioned_modifiers(kind, self.analysis["modifiers"].get(kind, []))
        refs = set(self.subjects.get(kind, [])) | set(self.subjects.get(key, []))
        if key in self.props:
            refs.add(self.props[key]["id"])
        for field, role in channels.items():
            color = self.palette[role]
            params[field] = color["color"]
            if color["source"]:
                refs.add(color["source"])
        for attr in ("wear", "growth", "wet"):
            if attr in fields:
                params[attr] = self.condition[attr]
        params.update(defaults or {})
        if "wear" in fields and "wear" in hints:
            params["wear"] = hints["wear"]
        if stock.asset == "set.glass@1":
            from .generators.glassware import cues

            params.update(cues(self.analysis["modifiers"].get(kind, [])))
        if "surface" in fields and "surface" in hints:
            from typing import get_args

            if hints["surface"] in get_args(fields["surface"].annotation):
                params["surface"] = hints["surface"]
        if stock.asset == "set.ledger@1" and kind == "ledger":
            notes = self.analysis["modifiers"].get(kind, [])
            # Number of groups and books per stack are separate controls.
            if "count" in hints or any(
                set(context) & {"ein", "eines", "einem", "einen", "des", "das", "a", "one", "single"}
                for context in notes
            ):
                if "count" not in opt.params:
                    params.setdefault("count", 1)
            if (
                self.guide.wear is None
                and "wear" not in hints
                and any(
                    matches(word, "abgewetzt* scuffed threadbare") for context in notes for word in context
                )
            ):
                params["wear"] = 0.82
        if hints.get("low") and kind == "table":
            params["height"] = 0.37 if self.setting == "valley" else 0.57
        color_field = "color" if stock.asset == "set.dossier@1" else next(iter(channels), "color")
        if "color" in hints and color_field in fields and stock.asset != "set.glass@1":
            params[color_field] = hints["color"]
        if opt.color:
            params[color_field] = opt.color
        if opt.wear is not None:
            params["wear"] = opt.wear
        # A supplied GLB is uniformly scaled when it is measured and bound.
        self.photographs.dimensions(key, stock.asset, self.dimensions)
        measured = {} if key in self.props else self.dimensions.get(key, {})
        for name, value in measured.items():
            if name not in fields or fields[name].annotation is not float:
                raise ValueError(f"{key}.{name}: expected a metric float parameter on {stock.asset}")
            params[name] = value
        label = source or key
        if stock.asset == "set.dossier@1" and label in self.analysis.get("inscriptions", {}):
            params["inscription"] = self.analysis["inscriptions"][label]
        inserts = self.analysis.get("close_detail_shots", {})
        if label in inserts and "close_detail" in fields:
            surface = opt.params.get("surface", params.get("surface", "hardwood"))
            if kind != "table" or surface == "hardwood":
                params["close_detail"] = True
            beverage = self.analysis.get("drinks", {}).get(label)
            if beverage and opt.params.get("liquid", True):
                params["liquid"] = True
                params["drink"] = beverage
        params.update(opt.params)
        if source == "house":
            # Room dimensions and front door apply only to the lead building.
            params.update(defaults)
            params.pop("washitsu", None)
        validated = q.schema.model_validate(params)
        self.specs[key] = validated
        self.items[key] = dict(id=key, asset=stock.asset, params=params, refs=sorted(refs))
        if key in self.props and self.guide.props[key].finish_map:
            self.items[key]["finish_map"] = self.guide.props[key].finish_map
        self.audit[key] = dict(
            kind=kind,
            asset=stock.asset,
            source=self.reason.get(source or key, "context"),
            cues=self.analysis["words"].get(kind),
            channels=channels,
            studies=sorted(refs),
            modifiers=hints,
            dimensions=self.dimensions.get(key, {}),
            params=params,
        )
        if key in self.props:
            self.audit[key].update(mesh=self.props[key]["id"], finish_map=self.guide.props[key].finish_map)
            if "aging" in self.props[key]:
                self.audit[key]["aging"] = self.props[key]["aging"]
        return opt, validated

    def put(self, key, pos=(0, 0, 0), *, yaw=0, defaults=None, source=None):
        opt, config = self.params(key, defaults, source=source)
        if any(v is not None for v in (opt.at, opt.zone, opt.on)):
            raise ValueError(f"{key}: use pos in metres for a site object, not at/zone/on")
        if opt.count is not None and opt.count != 1 and (source or key) not in ("house", "lantern"):
            raise ValueError(f"{key}: site objects have one position. Use recipe params for scattering")
        angle = opt.yaw if opt.yaw is not None and not source else yaw
        where = opt.pos if opt.pos is not None and not source else pos
        obj = Object(**self.items[key], pos=where, rot=(0, angle, 0))
        self.fixed.append(obj.model_dump(exclude_defaults=True))
        self.audit[key].update(pos=list(where), yaw=angle, support="world")
        return config

    def observed_count(self, key, fallback):
        opt, kind, _ = self.item(key)
        if opt.at or opt.pos and key != "house":
            return 1
        return opt.count or mentioned_modifiers(kind, self.analysis["modifiers"].get(kind, [])).get(
            "count", fallback
        )

    def space_houses(self, pads, movable):
        """Keep authored sites and the primary doorway fixed during layout."""
        options = self.guide.objects.get("ground", Request()).params
        if not movable or "pads" in options:
            return
        extent = landscape.Ground.model_validate(options).extent
        fixed = {obj["id"]: obj for obj in self.fixed}
        reserved = {i: p for i, p in enumerate(pads) if i not in movable}
        for index, key in movable.items():
            previous = pads[index]
            occupied = [(i - index, other) for i, other in reserved.items()]
            try:
                current = reserve_terrace(previous, occupied, extent)
            except ValueError as exc:
                raise ValueError(f"{key}: {exc}") from exc
            reserved[index] = pads[index] = current
            if current == previous:
                continue
            x, y, z = self.audit[key]["pos"]
            dx, dz = current[0] - previous[0], current[1] - previous[1]
            fixed[key]["pos"] = [x + dx, y, z + dz]
            self.audit[key].update(pos=list(fixed[key]["pos"]), plot_shift=[dx, dz])

    def valley(self):
        plan = self.stream("valley")
        pads, paths, movable = [], [], {}
        self.site = dict(pads=pads, paths=paths)
        valley = self.site
        n = ["bare", "sparse", "normal", "rich"].index(self.guide.density)
        if "brook" in self.reason:
            c = landscape.Channel(phase=round(plan.uniform(-0.49, 0.49), 4))
            brook = self.put("brook", defaults=dict(course=c.model_dump(), boulders=(54, 105, 179, 246)[n]))
            valley["course"] = brook.course.model_dump()
            if any(self.audit["brook"]["pos"]) or self.audit["brook"]["yaw"]:
                raise ValueError("place the brook using params.course to keep the valley aligned")
        else:
            valley["course"] = None
        if "house" in self.reason:
            selected = self.guide.objects.get("house", Request()).params
            finish = self.analysis.get("washitsu") and selected.get("detailed", True)
            main = self.put("house", defaults={"washitsu": True} if finish else None)
            if not isinstance(main, rural.House):
                raise ValueError("the primary house must retain the rural.house geometry and sockets")
            x, y, z = self.audit["house"]["pos"]
            if self.audit["house"]["yaw"]:
                raise ValueError("the primary house faces +Z. Rotate an additional house instead")
            w = main.bays * rural.BAY / 2
            d = main.depth * rural.BAY
            self.rooms["house"] = (x, y, z, w, d)
            pads.append((x, z - d / 2 + 0.9, y - rural.LIFT, w + 0.21, d / 2 + 1.39))
            paths += [(x, z - 0.1, x, z + 7, 1.36), (x, z + 5.9, x - 4.9, z + 6.6, 0.85)]
            self.shelves["room"] = dict(
                on="house:room", size=(2 * w - 0.54, d - 0.54), height=2.12, gap=0.11, items=[]
            )
            if main.washitsu:
                # A 2 mm gap plus two 1.6 mm bevels, including diagonal
                # crossings of the tee between three mats.
                self.shelves["room"]["joint_width_m"] = 0.0075
            # Keep the entire walk from the porch to the front of the table free.
            self.shelves["room"]["keep_clear"] = [(-0.61, 0.25, 0.61, d / 2 - 0.31)]
            count = self.observed_count("house", (1, 2, 4, 6)[n])
            locations = [
                (-15.35, 0.13, 1.91, 13),
                (16.71, 2.93, -7.24, -23),
                (-2.35, 3.78, -13.13, 7),
                (-17.36, 5.37, -11.67, 8),
                (19.69, -1.32, 8.67, -29),
                (6.45, 7.07, -21.4, -15),
            ]
            if count > 1 + len(locations):
                raise ValueError(
                    "up to seven terrace houses. Use additional positioned assets for a larger site"
                )
            for i, (x, y, z, yaw) in enumerate(locations[: count - 1], 2):
                r = self.stream(f"house-{i}")
                x, y, z = (round(v + r.uniform(-0.19, 0.19), 3) for v in (x, y, z))
                yaw += round(r.uniform(-2, 2), 1)
                detail = dict(
                    bays=3 if i != 4 else 5,
                    depth=r.choice((2, 3)),
                    pitch=round(r.uniform(0.32, 0.65), 2),
                    opening=0.64 if i % 3 == 0 else 0,
                    detailed=False,
                    finish="boards" if i in (3, 6) else "tile",
                    shutters="closed" if i % 2 else "patched",
                    wear=round(min(1.0, main.wear * r.uniform(0.82, 1.35)), 3),
                    growth=round(min(1.0, main.growth * r.uniform(0.92, 1.41)), 3),
                )
                data = self.put(f"house-{i}", (x, y, z), yaw=yaw, defaults=detail, source="house")
                a = math.radians(yaw)
                t = data.depth * rural.BAY / 2 - 0.77
                half_w = data.bays * rural.BAY / 2 + 0.3
                half_d = t + 2.17
                movable[len(pads)] = f"house-{i}"
                pads.append(
                    (
                        x - t * math.sin(a),
                        z - t * math.cos(a),
                        y - rural.LIFT,
                        half_w * abs(math.cos(a)) + half_d * abs(math.sin(a)),
                        half_d * abs(math.cos(a)) + half_w * abs(math.sin(a)),
                    )
                )
        if "bridge" in self.reason:
            if not valley["course"]:
                raise ValueError("a river crossing needs a brook")
            c = valley["course"]
            z = c["z"] + min(2.42, 0.22 * c["length"])
            center, level, _ = landscape.channel(c, z)
            h = float(level) + 0.87
            bridge = self.put(
                "bridge", (float(center), h, z), defaults=dict(length=max(5.36, 1.2 * c["width"] + 2.32))
            )
            x, y, z = self.audit["bridge"]["pos"]
            a = bridge.length / 2
            for sign in (-1, 1):
                pads.append((x + sign * (a + 0.32), z, y - 0.14, 0.65, bridge.width / 2 + 0.26))
            paths.append((x - a - 1.6, z, x + a + 1.74, z, bridge.width * 0.68))
        if {"shrine", "gate", "lantern"} & self.reason.keys():
            x, z = round(plan.uniform(9.03, 9.84), 3), round(plan.uniform(-4.99, -4.17), 3)
            if "shrine" in self.reason:
                self.put("shrine", (x, 0.32, z))
                x, y, z = self.audit["shrine"]["pos"]
                pads.append((x, z, y, 2.29, 2.12))
            else:
                y = 0.32
            if "gate" in self.reason:
                self.put("gate", (x, y - 0.651, z + 5.54), defaults=dict(height=3.32))
            if "lantern" in self.reason:
                count = self.observed_count("lantern", 2)
                if count > 10:
                    raise ValueError("at most ten lanterns on the approach")
                for i in range(count):
                    k = "lantern" if i == 0 else f"lantern-{i + 1}"
                    lane = 0.82 if i < 2 else 1.46
                    self.put(
                        k,
                        (x + (1 if i % 2 else -1) * lane, y - 0.651, z + 4.107 + 1.94 * (i // 2)),
                        source="lantern" if i else None,
                    )
            pads.append((x, z + 6.06, y - 0.651, 1.93, 2.41))
            if "lantern" in self.reason and count > 2:
                pads.append((x, z + 9.69, y - 0.651, 1.93, 2.28))
            paths += [(x, z + 0.61, x, z + 10.98, 1.17), (0, 5.9, x, z + 10.98, 1.05)]
            if "shrine" in self.reason:
                for i in range(5):
                    name = f"step-{i + 1}"
                    self.fixed.append(
                        dict(
                            id=name,
                            asset="kit.solid@1",
                            pos=[x, y - i * 0.128 - 0.143, z + 1.71 + i * 0.429],
                            params=dict(
                                size=[2.19, 0.298, 0.475],
                                surface="slate",
                                color=self.palette["stone"]["color"],
                            ),
                        )
                    )
        self.space_houses(pads, movable)
        land = self.put("ground", defaults=dict(**valley, detail=(1, 1, 2, 3)[n]))
        if (
            any(self.audit["ground"]["pos"])
            or self.audit["ground"]["yaw"]
            or land.course != (self.specs["brook"].course if "brook" in self.specs else None)
        ):
            raise ValueError("ground, trees and water share one coordinate system and course")
        # A channel can cut through a graded pad, especially at the outer
        # corner of a rotated house. Resolve supports after all cuts and paths.
        for obj in self.fixed:
            key = obj["id"]
            spec = self.specs.get(key)
            if not isinstance(spec, rural.House):
                continue
            if spec.footings:
                raise ValueError(
                    f"{key}: design derives footings from ground. Edit the site or the position"
                )
            site = self.audit[key]
            try:
                drops = rural.foundation(land, spec, site["pos"], site["yaw"])
            except ValueError as e:
                raise ValueError(f"{key}: {e}") from e
            site["foundation"] = dict(
                contacts=len(drops), extended=sum(d > 0 for d in drops), deepest=max(drops)
            )
            if any(drops):
                obj["params"]["footings"] = drops
                self.items[key]["params"]["footings"] = drops
                self.specs[key] = spec.model_copy(update={"footings": drops})
        if "forest" in self.reason:
            site = land.model_dump(include=set(landscape.Site.model_fields))
            trees = self.put(
                "forest",
                defaults=dict(
                    **site,
                    trees=(24, 53, 108, 158)[n],
                    shrubs=(24, 53, 111, 188)[n],
                    tufts=(190, 810, 1900, 3300)[n],
                    ferns=(6, 14, 27, 38)[n],
                    reach=min(land.extent, 34.0),
                    density=(0.45, 0.71, 1.03, 1.22)[n],
                ),
            )
            if trees.model_dump(include=set(landscape.Site.model_fields)) != site or (
                any(self.audit["forest"]["pos"]) or self.audit["forest"]["yaw"]
            ):
                raise ValueError("change the site on ground to keep all roots planted")
        if "rock" in self.reason:
            self.put("rock", (2.43, -0.44, 1.98))
        if "leaves" in self.reason:
            if "house" in self.rooms:
                x, y, z, w, d = self.rooms["house"]
                self.put(
                    "leaves",
                    (x, y + 0.001, z + 0.63),
                    defaults=dict(width=2 * w - 0.21, depth=1.1, count=219),
                )
            else:
                self.reason.pop("leaves")
        return {"camera_inside": False}

    def shore(self):
        """Own one still water level and an unbroken horizon for all shots."""
        n = ["bare", "sparse", "normal", "rich"].index(self.guide.density)
        sea = self.condition
        chop = 0.57 if sea["storm"] else 0.4 if sea["wind"] else 0.21
        if self.guide.weather:
            chop = min(1.28, 0.18 + 0.14 * math.hypot(*self.guide.weather.wind))
        water = self.put("lake", defaults={"chop": chop})
        origin = self.audit["lake"]["pos"]
        if "ridge" in self.reason:
            hills = self.put(
                "ridge",
                origin,
                defaults=dict(
                    radius=119,
                    relief=22,
                    trees=(0, 1600, 4650, 9150)[n],
                    detail=n,
                ),
            )
            if self.audit["ridge"]["pos"] != origin:
                raise ValueError("the ridge and lake must share their origin")
            # The entire inner ridge fits inside a circle of radius
            # 1.313 + .329 nominal radii. Include it at any relative yaw.
            if water.span < 3.29 * hills.radius:
                raise ValueError(
                    "lake.span must cover the entire inner bank (at least 3.29 × ridge.radius)"
                )
        x, y, z = origin
        if "gate" in self.reason:
            # Painted shrine timber is red unless a measured or authored
            # colour or a noun modifier describes it more precisely.
            defaults = {}
            if self.palette["paint"]["method"] not in ("guide", "region"):
                defaults["paint"] = "bc3922"
            self.put("gate", (x - 2.7, y, z - 0.5), yaw=-9, defaults=defaults)
        if "pier" in self.reason:
            fields = self.guide.objects.get("pier", Request()).params
            hitch = self.analysis.get("pier_hitch") and fields.get("line", True)
            defaults = {"hitch": True} if hitch else {}
            if self.analysis.get("fibre_detail_shots") and fields.get("hitch", hitch):
                defaults["fibre_detail"] = True
            pier = self.put(
                "pier",
                (x + 1.32, y, z + 7.64) if "gate" in self.reason else origin,
                yaw=14 if "gate" in self.reason else 0,
                defaults=defaults,
            )
            self.shelves["pier"] = dict(
                on="pier:top", size=(pier.width - 0.14, pier.length - 0.07), height=3, gap=0.024, items=[]
            )
        for name in ("gate", "pier"):
            if name not in self.items:
                continue
            u, v, w = self.audit[name]["pos"]
            if abs(v - y) > 1e-6:
                raise ValueError(
                    f"{name}: pos.y must be at the still level of the lake. Adjust height instead"
                )
            ext = (
                math.hypot(pier.length, pier.width * 0.5 + 0.25)
                if name == "pier"
                else math.hypot(
                    self.specs[name].opening * 0.5 + 0.356 * self.specs[name].height,
                    0.35 * self.specs[name].height,
                )
            )
            if math.hypot(u - x, w - z) + ext > min(
                water.span * 0.5, hills.radius * 0.687 if "ridge" in self.items else math.inf
            ):
                raise ValueError(f"{name}: move the structure within the guaranteed stretch of open water")
        return {"camera_inside": False}

    def outside_archive(self):
        for side, label in ((-1, "west"), (1, "east")):
            key = "court-" + label
            if key in self.reason:
                raise ValueError(f"{key}: reserved by courtyard. Rename the object or set courtyard: false")
            self.fixed.append(
                dict(
                    id=key,
                    asset="city.courtyard@1",
                    pos=(side * (self.width / 2 + 0.522), -3.49, 0),
                    rot=(0, -side * 90, 0),
                    params=dict(
                        length=self.depth,
                        distance=17.87 if side > 0 else 21.31,
                        floors=4 if side > 0 else 3,
                        night=self.condition["light"] in ("night", "dusk", "dawn"),
                        # Keep both the materials and the positions explicit in the handoff.
                        trim=self.palette["plaster"]["color"],
                        wall=self.palette["clay"]["color"] if side > 0 else self.palette["stone"]["color"],
                        roof=self.palette["roof"]["color"],
                        leaf=self.palette["leaf"]["color"],
                        trees=self.guide.density not in ("bare", "sparse"),
                    ),
                )
            )

    def illuminate_archive(self, env, shell):
        from .generators.reading import Plan

        plan = Plan(self.width, self.depth, self.height)
        if shell["windows"]:
            # The blue sky fill comes from outside the glass, with visibility
            # and colour response from the real timber bars and interior.
            env["panes"] = list(plan.glass(self.condition["wear"], self.condition["rain"]))
            for side in (-1, 1):
                env["panels"].append(
                    dict(
                        pos=(side * (self.width / 2 + 0.723), (0.955 + plan.lintel) / 2, 0),
                        aim=(0, (0.955 + plan.lintel) / 2, 0),
                        size=(min(self.depth, 12), plan.lintel - 0.955),
                        radiance=[v * 2.35 for v in env["fill"]],
                        specular=0.28,
                    )
                )
        if shell["lamps"]:
            strength = 1.0 if self.condition["light"] == "night" else 1.79
            for x, y, z in plan.fixtures():
                env["panels"].append(
                    dict(
                        pos=(x, y - 0.042, z),
                        aim=(x, 1.08, -self.depth / 2 - 0.27),
                        size=(1.237, 0.089),
                        radiance=[v * strength for v in (13.7, 9.71, 5.86)],
                        specular=0.35,
                    )
                )

    def outside_plan(self, plan):
        # A single street, beyond the outermost wall even with a projecting side room.
        from .room_plan import SIDES

        layout = plan.resolve()
        side = next(
            (
                o.side
                for k, o in sorted(plan.openings.items())
                if o.kind == "window" and len(layout.links[k]) == 1
            ),
            None,
        )
        if not side:
            raise ValueError("courtyard needs an exterior window")
        axis, yaw, _ = SIDES[side]
        sign = 1 if side in ("front", "right") else -1
        edge = max(sign * r.side(side)[0][1] for r in plan.rooms.values()) + 0.45
        start = min(r.side(side)[1] for r in plan.rooms.values())
        end = max(r.side(side)[2] for r in plan.rooms.values())
        center = (start + end) / 2
        pos = (sign * edge, -3.49, center) if axis else (center, -3.49, sign * edge)
        self.fixed.append(
            dict(
                id="court-view",
                asset="city.courtyard@1",
                pos=pos,
                rot=(0, yaw, 0),
                params=dict(
                    length=min(60, max(6, end - start)),
                    distance=21.31,
                    floors=3,
                    night=self.condition["light"] in ("night", "dusk", "dawn"),
                    leaf=self.palette["leaf"]["color"],
                    trees=True,
                ),
            )
        )

    def illuminate_plan(self, env):
        plan = self.guide.floorplan
        layout = plan.resolve()
        sun = False
        for key, o in sorted(plan.openings.items()):
            if o.kind != "window":
                continue
            pose = layout.anchors[key]
            angle = math.radians(pose.rot[1])
            dx, dz = math.sin(angle), math.cos(angle)
            x, _, z = pose.pos
            y = o.sill + o.height / 2
            if not o.broken:
                env.setdefault("panes", []).append(
                    dict(
                        pos=(x - 0.058 * dx, y, z - 0.058 * dz),
                        rot=pose.rot,
                        size=(o.width - 0.09, o.height - 0.08),
                        thickness_mm=4.2,
                        absorption_m=(1.72, 0.35, 1.0),
                        roughness=0.024 + 0.04 * plan.damage,
                        residue=0.08 + 0.39 * plan.damage if o.residue is None else o.residue,
                        frost=0.78 if o.glazing == "frosted" else 0.0,
                        fracture=o.glazing if o.glazing in ("cracked", "shattered") else None,
                        beads=0.65 if self.condition["rain"] else 0,
                    )
                )
            if len(layout.links[key]) > 1:
                continue
            if not sun and self.condition["light"] == "day":
                env["sun"] = (-0.88 * dx - 0.31 * dz, 0.41, -0.88 * dz + 0.31 * dx)
                sun = True
            env["panels"].append(
                dict(
                    pos=(x - dx * 0.34, y, z - dz * 0.34),
                    aim=(x, y, z),
                    size=(o.width, o.height),
                    radiance=[v * 3.35 for v in env["fill"]],
                    specular=0.38,
                )
            )

    def interior(self):
        floor = dict(size=(self.width, self.depth), height=self.height, gap=0.105)
        room = dict(floor=floor)
        if plan := self.guide.floorplan:
            self.fixed.append(dict(id="hall", asset="room.plan@1", params=plan.model_dump()))
            if self.guide.courtyard:
                self.outside_plan(plan)
            floor.update(gap=0.163, keep_clear=plan.resolve().clearance)
            room["camera_inside"] = len(plan.rooms) == 1
        elif self.setting == "glasshouse":
            glass = self.put(
                "houseglass", defaults=dict(width=self.width, depth=self.depth, height=self.height)
            )
            if any(self.audit["houseglass"]["pos"]) or self.audit["houseglass"]["yaw"]:
                raise ValueError("houseglass must align with the interior floor")
            self.width, self.depth, self.height = glass.width, glass.depth, glass.height
            floor.update(size=(self.width, self.depth), height=self.height)
            floor["keep_clear"] = [(-0.96, self.depth * 0.2, 0.96, self.depth / 2)]
            room["camera_inside"] = False
        else:
            room["hall"] = dict(
                asset="room.works@2",
                wall=self.palette["plaster"]["color"],
                stripe=self.palette["paint"]["color"],
                frame=self.palette["frame"]["color"],
            )
            if geometry := self.analysis.get("architecture"):
                room["hall"].update({k: v for k, v in geometry.items() if k != "courtyard"})
                if geometry.get("courtyard"):
                    self.outside_archive()
                if geometry["asset"] == "room.archive@1":
                    room["hall"].update(
                        timber=self.palette["wood"]["color"],
                        paper=self.palette["paper"]["color"],
                        wear=self.condition["wear"],
                    )
        if "leaves" in self.reason:
            self.put(
                "leaves",
                (0, 0.0016, 0),
                defaults=dict(
                    width=self.width - 0.42,
                    depth=self.depth - 0.51,
                    count=round(self.width * self.depth * 3.48),
                ),
            )
        return room

    def dress(self):
        # Create finite packing surfaces first. Their 3D loops, overhangs and
        # obstructions are checked again against the actual meshes by stage.
        for key in list(self.reason):
            if key in self.items:
                continue
            opt, kind, stock = self.item(key)
            if opt.pos:
                if opt.count and opt.count > 1:
                    raise ValueError(f"{key}: pin a single object")
                self.put(key)
                continue
            defaults = {}
            if kind == "table":
                if self.setting == "valley":
                    defaults.update(
                        width=1.48,
                        height=0.37,
                        depth=0.78,
                        joinery="timber",
                        wet=self.condition["wet"] * 0.056,
                        frame=self.palette["wood"]["color"],
                    )
                elif self.setting == "glasshouse":
                    defaults.update(width=2.41, height=0.91, depth=0.96)
                elif self.setting == "workshop":
                    defaults.update(width=2.31, height=0.904)
                elif reading_room(self.analysis):
                    defaults.update(joinery="timber", frame=self.palette["wood"]["color"])
            if kind == "crock" and self.condition["wet"] > 0.6:
                defaults.update(liquid=True)
            if kind == "ledger" and self.setting == "valley":
                defaults.update(count=1, surface="textile")
            if kind == "fern":
                defaults.update(size=0.52, pot=True)
            if kind == "drawers" and self.setting == "archive":
                defaults.update(rows=6, surface="hardwood", color=self.palette["wood"]["color"])
            if kind == "lamp":
                defaults.update(lit=self.setting != "valley" and not self.condition.get("power_off"))
            self.params(key, defaults)
        for key, spec in self.specs.items():
            if self.items[key]["asset"] in ("set.table@1", "set.drawers@1"):
                self.shelves[key] = dict(
                    on=f"{key}:top",
                    size=(spec.width - 0.039, spec.depth - 0.039),
                    height=1.08,
                    gap=0.014,
                    items=[],
                )
        for key in self.reason:
            if "support" in self.audit[key]:
                continue
            opt, kind, stock = self.item(key)
            on = opt.on or stock.support
            if on == "floor" and self.setting == "shore":
                on = "pier"
            if on == "floor" and self.setting == "valley":
                on = "room"
            if on != "floor" and on not in self.shelves:
                raise ValueError(
                    f"{key}: support {on} unavailable. Add the host, use pos, or change setting"
                )
            if on == key:
                raise ValueError(f"{key}: self support")
            if on == "floor":
                dest = self.placements
            else:
                dest = self.shelves[on]["items"]
            how_many = 1
            if kind == "fern" and self.setting == "glasshouse":
                how_many = {"bare": 1, "sparse": 4, "normal": 9, "rich": 17}[self.guide.density]
            if kind == "drawers" and self.setting == "archive" and self.guide.density != "bare":
                # A surface with a prop needs an unambiguous owner.
                hosts_prop = any(
                    (self.guide.objects.get(name, Request()).on or self.guide.props[name].on) == key
                    and self.guide.objects.get(name, Request()).pos is None
                    for name in self.props
                )
                cues = self.analysis.get("placement_cues", {})
                individual = key in cues or any(cue["source"] == key for cue in cues.values())
                if reading_room(self.analysis):
                    individual |= not any(k != key for k in cabinet_targets(self.guide))
                how_many = 1 if hosts_prop or individual else 2
            count = self.observed_count(key, how_many)
            if opt.kind and opt.count is None:
                count = 1
            zone = ZONES.get(kind, "any")
            pinned, yaw = None, 0
            if kind == "chest" and on == "room":
                w, d = self.rooms["house"][-2:]
                pinned = (-min(w - 1.19, 1.372), -d / 2 + 0.806)
            if kind == "cushion" and on == "room":
                pinned, yaw = (1.192, -0.557), -8
            if key == "table":
                pinned = (
                    (0, -0.643)
                    if on == "room"
                    else (-1.78, -0.39)
                    if self.setting == "glasshouse"
                    else (0, 0)
                )
                if self.setting == "pump-room":
                    pinned = (2.12, -0.19)
            if kind == "fern" and self.setting == "glasshouse":
                zone = "any"
            if kind == "drawers" and count > 1:
                zone = "back"
            if on in self.shelves and on != "room":
                zone = {
                    "lamp": "back-left",
                    "mug": "front-right",
                    "dossier": "center",
                    "pencil": "front-right",
                    "ledger": "right",
                    "jar": "back-right",
                    "oil": "back-right",
                    "pot": "back-left",
                }.get(kind, "any")
                if kind == "crock":
                    pinned = (-0.12, 0.079)
                    if self.setting == "valley":
                        pinned, yaw = (-0.135, -0.125), 151
                if kind == "tap":
                    pinned = (-0.11, -0.273)
                if kind == "tools":
                    pinned = (-0.104, 0)
                if kind == "ledger" and self.setting == "valley":
                    pinned, yaw = (0.231, 0.118), -11
            if count > 1:
                pinned = None
                if on != "floor":
                    zone = "any"
            if opt.zone is not None:
                zone, pinned = opt.zone, None
            if opt.at is not None:
                pinned = opt.at
            yaw = yaw if opt.yaw is None else opt.yaw
            if pinned is not None:
                zone = "any"
            entry = dict(**self.items[key], count=count, zone=zone, yaw=yaw)
            if count > 1 and opt.yaw is None and kind in ("fern", "crate", "ledger", "pot", "jar"):
                entry["yaw_jitter"] = 24
            if pinned is not None:
                entry["at"] = list(pinned)
            dest.append(entry)
            self.audit[key].update(support=on, count=count, at=pinned, zone=zone, yaw=yaw)
        for surface in self.shelves.values():
            if not surface["items"]:
                continue
            host = surface["on"].partition(":")[0]
            if self.audit[host].get("count", 1) > 1:
                raise ValueError(f"give the support {host} a single identity before placing props on it")

    def weather(self):
        self.visible_flashes = []
        if self.guide.weather:
            return self.guide.weather.model_dump()
        storm = self.condition["storm"]
        wind = self.condition["wind"]
        strikes = []
        for b in self.doc.shots:
            text = direction(b.text)
            cues = [word for _, word, negated in clauses(text) if not negated]
            if not any(matches(k, "blitz blitze blitzt lightning gabelblitz* blitzschlag*") for k in cues):
                continue
            line = plain(text)
            a, end = [f / self.doc.fps for f in b.frames]
            timestamp = re.search(r"\b(?:sekunde|second)\s+([0-9]+(?:[.,][0-9]+)?)\b", line)
            if not timestamp:
                timestamp = re.search(r"\b([0-9]+(?:[.,][0-9]+)?)\s*(?:s|seconds|sekunden)\b", line)
            at = float(timestamp[1].replace(",", ".")) if timestamp else round(a + (end - a) * 0.45, 4)
            if not a <= at < end:
                raise ValueError(f"line {b.line}: lightning time outside shot. Use absolute seconds")
            strikes.append(dict(at_s=at, strength=0.154) if self.setting == "shore" else dict(at_s=at))
            if visible_bolt(line):
                self.visible_flashes.append(at)
        return dict(
            wind=(2.84, -0.75) if storm else (1.14, 0.26) if wind else (0, 0),
            gust=0.82 if storm else 0.45,
            clouds=0.994 if storm else 0.19,
            mist=0.83 if self.condition["mist"] else 0,
            flashes=strikes,
        )

    def illumination(self):
        light = self.condition["light"]
        direction, sun, sky, fill, ambient = {
            "storm": (
                (-0.42, 0.61, 0.68),
                (0.311, 0.352, 0.37),
                "859bad",
                (0.63, 0.755, 0.844),
                (0.048, 0.053, 0.069),
            ),
            "day": (
                (-0.49, 0.67, 0.58),
                (3.15, 2.87, 2.58),
                self.palette["sky"]["color"],
                (0.33, 0.41, 0.56),
                (0.013, 0.017, 0.024),
            ),
            "night": (
                (-0.4, 0.52, -0.52),
                (0.091, 0.129, 0.19),
                "112339",
                (0.038, 0.063, 0.11),
                (0.006, 0.009, 0.014),
            ),
            "dusk": (
                (0.79, 0.29, -0.34),
                (3.88, 2.17, 0.91),
                "e5b28a",
                (0.27, 0.33, 0.46),
                (0.017, 0.019, 0.024),
            ),
            "dawn": (
                (-0.87, 0.32, -0.31),
                (4.39, 2.97, 1.68),
                "cebeac",
                (0.28, 0.39, 0.55),
                (0.019, 0.024, 0.034),
            ),
        }[light]
        if self.setting == "shore" and light == "storm":
            direction, sun, sky, fill, ambient = (
                (0.26, 0.64, -1),
                (0.056, 0.058, 0.066),
                "34405a",
                (0.096, 0.128, 0.177),
                (0.048, 0.071, 0.09),
            )
        if self.palette["sky"]["method"] in ("guide", "region"):
            sky = self.palette["sky"]["color"]
        panels = []
        env = dict(
            sun=direction,
            sun_rgb=sun,
            sky=sky,
            fill=fill,
            ambient=ambient,
            exposure=0.615 if light == "storm" else 0.29,
            panels=panels,
            denoise=0.31,
            reflected_lights=True,
            sample_emitters=self.guide.sample_emitters,
        )
        if "house" in self.rooms:
            # Translucent shoji re-emit diffuse sky on their inner face. The
            # light cards follow the bay grid, including a resized house.
            w, d = self.rooms["house"][-2:]
            scale = min(1.0, (w / 4.55) ** 1.37)
            panels.append(
                dict(
                    attach="house:door",
                    pos=(0, 0.09, 0.08),
                    aim=(0.24, -0.39, -2.91),
                    size=(max(0.2, self.specs["house"].opening), 1.94),
                    radiance=[v * 3.86 for v in fill],
                    specular=0.46,
                )
            )
            panels.append(
                dict(
                    attach="house:room",
                    pos=(-w + 0.107, 1.18, 0.91 - d / 2),
                    aim=(0, 1.18, 0.91 - d / 2),
                    size=(1.67, 1.62),
                    radiance=[v * scale * k for v, k in zip(fill, (9.91, 9.52, 8.35))],
                    specular=0.72,
                )
            )
            panels.append(
                dict(
                    attach="house:room",
                    pos=(w - 0.109, 1.16, 0.87 - d / 2),
                    aim=(0, 1.16, 0.87 - d / 2),
                    size=(1.64, 1.62),
                    radiance=[v * scale * k for v, k in zip(fill, (4.3, 4.7, 4.9))],
                    specular=0.52,
                )
            )
            panels.append(
                dict(
                    attach="house:door",
                    pos=(1.82, 0.13, -0.108),
                    aim=(1.82, 0.13, -3.39),
                    size=(1.62, 1.69),
                    radiance=[v * k for v, k in zip(fill, (1.59, 1.7, 1.79))],
                    specular=0.23,
                )
            )
        elif self.setting == "shore":
            x, y, z = self.audit["lake"]["pos"]
            if light == "storm":
                env["exposure"] = 0.665
                panels.append(
                    dict(
                        pos=(x - 4.6, y + 8.6, z + 5),
                        aim=(x, y, z),
                        size=(23, 12),
                        radiance=(0.49, 0.498, 0.522),
                        specular=0.3,
                    )
                )
        elif self.guide.floorplan:
            self.illuminate_plan(env)
        elif self.analysis.get("architecture", {}).get("asset") == "room.archive@1":
            if light == "day":
                env["sun"] = (-0.718, 0.376, 0.554)
            self.illuminate_archive(env, self.analysis["architecture"])
        elif self.setting != "valley":
            panels.append(
                dict(
                    pos=(self.width * 0.36, self.height * 0.67, self.depth * 0.22),
                    aim=(0, 0.68, 0),
                    size=(2.18, 1.79),
                    radiance=[v * 4.73 for v in fill],
                )
            )
        for key, obj in self.items.items():
            if obj["asset"] == "set.lamp@1" and self.specs[key].lit:
                count = self.audit[key].get("count", 1)
                for i in range(count):
                    host = key if count == 1 else f"{key}-{i + 1:03}"
                    panels.append(
                        dict(
                            attach=f"{host}:light",
                            pos=(0, 0, 0),
                            aim=(0, -0.34, 0.114),
                            size=(0.126, 0.126),
                            radiance=(22, 14.86, 8.31),
                        )
                    )
        weather = self.weather()
        if (
            self.guide.weather
            or self.condition["wind"]
            or self.condition["storm"]
            or weather["mist"]
            or weather["flashes"]
        ):
            env["weather"] = weather
        if weather["mist"] or light == "storm":
            env["haze"] = dict(
                center=[0, 4.9, -4],
                size=[100, 19, 110],
                extinction=0.015 if light == "storm" else 0.009,
                albedo="ced8e2" if light == "storm" else "eee8dc",
                anisotropy=0.42,
            )
        if self.setting == "shore":
            env["haze"] = dict(
                center=(x, y + 45, z),
                size=(1100, 150, 1100),
                extinction=(0.0058 if light == "storm" else 0.0047 if weather["mist"] else 0.0021),
                albedo="c7d8ec" if light in ("night", "storm") else "eee8dc",
                anisotropy=0.31,
                reflections=True,
            )
        damp = self.condition.get("after_rain", False)
        if self.condition["rain"] or damp:
            env["rain"] = dict(
                center=[x, y + 6, z] if self.setting == "shore" else [0, 6, 0],
                size=[49, 19, 44],
                wind=weather["wind"],
                scattering=4.3 if self.condition["storm"] else 1.74,
                mm_per_hour=51 if self.condition["storm"] else 18,
                wetness=self.condition["wet"],
            )
            if damp:
                env["rain"]["end"] = dict(at_s=0.0)
        return env

    def seating(self):
        """Keep the suggested reading seat close, respecting all specific directions."""
        if not (
            reading_room(self.analysis)
            and self.guide.auto_relations
            and self.reason.get("stool") == "context"
        ):
            return
        floor = {q["id"] for q in self.placements if q["count"] == 1}
        if not {"stool", "table"} <= floor:
            return
        cues = self.analysis.get("placement_cues", {})
        if any(k in ("stool", "table") or v["source"] == "stool" for k, v in cues.items()):
            return
        self.analysis.setdefault("placement_cues", {})["stool"] = dict(
            kind="beside", source="table", side="front", basis="context", shots=[]
        )

    def build(self):
        params = {"valley": self.valley, "shore": self.shore}.get(self.setting, self.interior)()
        from .prop_cues import bind

        self.dress()
        self.seating()
        bind(self)
        self.photographs.attach(self.audit)
        venue = Venue(
            version=1,
            seed=self.seed,
            environment=self.illumination(),
            dressing=self.analysis.get("dressing"),
            objects=self.fixed,
            titles=self.guide.titles,
            choreography=self.guide.choreography,
            place=self.placements,
            surfaces={k: v for k, v in self.shelves.items() if v["items"]},
            **params,
        )
        if self.visible_flashes:
            venue = Venue.model_validate(
                {**venue.model_dump(exclude_unset=True), "visible_flashes": self.visible_flashes}
            )
        return venue
