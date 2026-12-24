"""Place optional details after the main objects have settled. Never repack the main set."""

from collections import Counter
from math import cos, radians, sin
from random import Random

from .decor import Accents, Piece
from .io import digest
from .room_plan import SIDES, FloorPlan
from .spec import Object

# Conservative extents in metres, including paper curl, handles and feet.
TOP = {
    "phone": (0.326, 0.258),
    "organizer": (0.406, 0.312),
    "papers": (0.355, 0.309),
    "pencils": (0.184, 0.172),
    "bottles": (0.314, 0.178),
    "tools": (0.363, 0.264),
    "books": (0.336, 0.275),
    "plant": (0.31, 0.31),
}
WALL = {
    "board": (1.47, 0.94),
    "clock": (0.46, 0.46),
    "hooks": (0.80, 0.48),
    "shelf": (1.26, 0.62),
    "print": (0.73, 0.92),
    "rack": (1.16, 0.65),
}
FLOOR = {"bin": 0.43, "boxes": 0.74, "basket": 0.62}
RADII = {"sheet": 0.19, "chips": 0.158, "leaf": 0.11, "litter": 0.074, "grit": 0.122}
# Tabletop, vertical storage and room-edge items, in order of importance.
SETS = {
    "office": (
        ("phone", "organizer", "pencils", "papers", "books"),
        ("board", "hooks", "clock", "shelf"),
        ("bin", "boxes"),
    ),
    "workshop": (
        ("tools", "bottles", "papers", "pencils"),
        ("rack", "shelf", "clock", "board"),
        ("boxes", "bin"),
    ),
    "home": (("plant", "books", "bottles", "papers"), ("print", "shelf", "clock"), ("basket", "plant")),
    "care": (("bottles", "organizer", "papers", "pencils"), ("clock", "shelf", "board"), ("bin", "boxes")),
    "shop": (("bottles", "organizer", "papers", "phone"), ("shelf", "clock", "board"), ("boxes", "bin")),
    "neutral": (("books", "plant", "papers"), ("print", "clock"), ("plant",)),
}
FLOOR["plant"] = 0.46


def rect(x, z, w, d, yaw=0):
    c, s = abs(cos(radians(yaw))), abs(sin(radians(yaw)))
    a, b = (c * w + s * d) / 2, (s * w + c * d) / 2
    return (x - a, z - b, x + a, z + b)


def clear(box, blocks, gap=0.014):
    x, z, u, v = box
    return not any(x < r + gap and l < u + gap and z < t + gap and b < v + gap for l, b, r, t in blocks)


def within(box, w, d, gap):
    return max(-box[0], box[2]) <= w / 2 - gap and max(-box[1], box[3]) <= d / 2 - gap


def footprint(row):
    a, b = row.get("sweep_m", (row["lower_m"], row["upper_m"]))
    return (a[0], a[2], b[0], b[2])


def layout(venue, project, objects, placements, surfaces):
    style = venue.dressing
    width, depth = venue.floor.size
    pieces = []
    skipped = []
    tables, walls, floor = SETS[style.use]
    occupied = list(venue.floor.keep_clear) + [footprint(row) for row in placements.values()]
    blocked_ids = {name for row in placements.values() for name in row["members"]}
    info = {o.id: o for o in objects}
    project.compile()
    matrices = project.rig.matrices(0)
    # Pinned imports and other non-packed foreground props also take up space.
    for obj in objects:
        if obj.id in blocked_ids or obj.attach or obj.asset.startswith(("room.", "city.")):
            continue
        mesh = project.nodes.get(obj.id)
        if mesh is None:
            continue
        m = matrices[obj.id]
        pts = mesh.v[:, :3] @ m[:3, :3].T + m[:3, 3]
        a, b = pts.min(axis=0), pts.max(axis=0)
        if b[1] > 0.005 and a[1] < 2.5:
            occupied.append((a[0], a[2], b[0], b[2]))

    def stream(*key):
        return Random(digest("dressing-1", venue.seed, *key))

    over_budget = 0

    def put(kind, host, pos, yaw=0, scale=1):
        nonlocal over_budget
        if len(pieces) >= 320:
            over_budget += 1
            return
        key = int(digest("piece-1", venue.seed, kind, host, pos)[:8], 16)
        pieces.append(Piece(kind=kind, host=host, pos=pos, yaw=yaw, scale=scale, seed=key))

    def desired(sequence, n):
        return [k for k in sequence if k not in style.omit][: round(style.amount * n)]

    # Support coordinates and the original swept rectangles are already known.
    for name, obj in sorted(info.items()):
        if (
            obj.asset not in ("set.table@1", "set.drawers@1")
            or obj.attach
            or not project.rig.static[name]
            or obj.rot[0]
            or obj.rot[2]
        ):
            continue
        params = project.rig.params[name]
        w, d = params["width"], params["depth"]
        ox, oy, oz = obj.pos
        a = radians(obj.rot[1])
        used = []
        for key, row in surfaces.items():
            if row["on"] != name + ":top":
                continue
            x0, _, z0 = row["origin_m"]
            for block in [*venue.surfaces[key].keep_clear, *[footprint(p) for p in row["items"].values()]]:
                used.append(tuple(u + t for u, t in zip(block, (x0, z0, x0, z0))))
        if any(
            o.attach
            and o.attach.partition(":")[0] == name
            and not any(o.id in q["members"] for row in surfaces.values() for q in row["items"].values())
            for o in objects
        ):
            continue
        cabinet = obj.asset == "set.drawers@1"
        sequence = (
            (("bottles", "organizer") if style.use == "care" else ("books", "plant")) if cabinet else tables
        )
        for i, k in enumerate(desired(sequence, 2 if cabinet else 6)):
            rng = stream("top", name, k)
            yaw = rng.uniform(-1, 1) * (0.5 + style.disorder * 23)
            # Work from corners inward, leaving writing space in front.
            targets = [
                (-0.315, -0.19),
                (-0.088, -0.22),
                (0.176, -0.275),
                (-0.26, 0.23),
                (0.34, -0.16),
                (0, 0.14),
            ]
            for j in range(24):
                u, v = targets[(i + j) % len(targets)]
                x, z = (
                    (u if j < 6 else rng.uniform(-0.39, 0.39)) * w,
                    (v if j < 6 else rng.uniform(-0.35, 0.35)) * d,
                )
                box = rect(x, z, *TOP[k], yaw)
                if within(box, w, d, 0.031) and clear(box, used, 0.018):
                    used.append(box)
                    put(
                        k,
                        name,
                        (
                            ox + cos(a) * x + sin(a) * z,
                            oy + params["height"] + 0.0015,
                            oz - sin(a) * x + cos(a) * z,
                        ),
                        obj.rot[1] + yaw,
                    )
                    break
            else:
                skipped.append(f"{name}/{k}")

    hall = next(
        (
            o
            for o in objects
            if o.asset == "room.plan@1" and not o.attach and not any(o.pos) and not any(o.rot)
        ),
        None,
    )
    plan = FloorPlan.model_validate(hall.params) if hall else None
    if plan:
        resolved = plan.resolve()
        for room_id, room in sorted(plan.rooms.items()):
            w, d = room.size
            main = room_id == "main"
            holes = {side: [] for side in SIDES}
            for k, links in resolved.links.items():
                if room_id not in links:
                    continue
                o = plan.openings[k]
                side = (
                    o.side
                    if room_id == o.room
                    else {"left": "right", "right": "left", "front": "back", "back": "front"}[o.side]
                )
                axis = SIDES[side][0]
                u = resolved.anchors[k].pos[2 * axis] - room.at[axis]
                holes[side].append(rect(u, o.sill + o.height / 2, o.width + 0.29, o.height + 0.27))
            for k, s in plan.services.items():
                if s.room == room_id:
                    holes[s.side].append(
                        rect(
                            resolved.fittings[k],
                            s.level(plan.height),
                            s.width + 0.09,
                            0.81 if s.kind == "radiator" else 0.48,
                        )
                    )
            sequence = walls if main else (("shelf" if style.use == "office" else walls[-1]),)
            for i, k in enumerate(desired(sequence, len(sequence) + 1)):
                span, h = WALL[k]
                y = min(
                    plan.height - 0.29 - h / 2,
                    {
                        "clock": 2.21,
                        "board": 1.95,
                        "rack": 1.72,
                        "hooks": 1.57,
                        "shelf": 1.85,
                        "print": 1.76,
                    }[k],
                )
                if y < h / 2 + 0.24:
                    continue
                options = ("back", "front", "back", "right") if main else ("front", "back")
                preferred = options[i % len(options)]
                for side in dict.fromkeys((preferred, "right", "back", "front", "left")):
                    axis, yaw, _ = SIDES[side]
                    length = room.size[axis]
                    (_, line), _, _ = room.side(side)
                    # Keep fittings on the wall finish, away from the raised dado rail.
                    advance = (
                        0.042
                        if room.lining in ("panel", "tile") and y - h / 2 < room.dado + 0.07
                        else 0.009
                    )
                    for t in (
                        (-0.09, 0.25, -0.28, 0) if i == 0 and main else (0, -0.243, 0.243, 0.351, -0.351)
                    ):
                        u = t * length
                        b = rect(u, y, span, h)
                        if abs(u) + span / 2 > length / 2 - 0.24 or not clear(b, holes[side], 0.085):
                            continue
                        x, z = (line, room.at[1] + u) if axis else (room.at[0] + u, line)
                        nx, nz = sin(radians(yaw)), cos(radians(yaw))
                        envelope = rect(x + 0.235 * nx, z + 0.235 * nz, span, 0.45, yaw)
                        if not clear(envelope, occupied, 0.025):
                            continue
                        holes[side].append(b)
                        put(k, room_id, (x + (0.091 + advance) * nx, y, z + (0.091 + advance) * nz), yaw)
                        break
                    else:
                        continue
                    break
                else:
                    skipped.append(f"{room_id}/{k}")

    margin = max(0.22, venue.floor.gap + 0.08)
    for i, k in enumerate(desired(floor, 3)):
        size = FLOOR[k]
        rng = stream("floor", k)
        spots = []
        if k == "bin":
            for name, p in sorted(placements.items()):
                if info[name].asset == "set.table@1":
                    x, z, u, v = footprint(p)
                    spots.extend([(x - 0.31, (z + v) / 2), (u + 0.31, (z + v) / 2)])
        x, z = width / 2 - size / 2 - margin - 0.12, depth / 2 - size / 2 - margin - 0.12
        spots.extend(
            [(x * t, -z) for t in (-0.46, 0.42, -0.95, 0.94)]
            + [(s * x, t * z) for s in (-1, 1) for t in (0.75, 0, -0.6)]
        )
        yaw = rng.uniform(-1, 1) * (1 + style.disorder * 14)
        for x, z in spots:
            box = rect(x, z, size, size, yaw)
            if within(box, width, depth, margin) and clear(box, occupied, 0.045):
                occupied.append(box)
                put(k, "floor", (x, 0.001, z), yaw, 1.3 if k == "plant" else 1)
                break
        else:
            skipped.append("floor/" + k)

    # Cluster windblown debris at the wall and at the feet of furniture.
    # Loose paper remains separate from dirt. Neither follows the wear knob.
    litter = ["sheet", "litter", "leaf", "chips"]
    if style.use == "office":
        litter.extend(["sheet", "sheet"])
    if plan and plan.damage < 0.18:
        litter.remove("chips")
    area = width * depth
    clusters = [(-width / 2 + margin + 0.35, t * depth) for t in (-0.32, 0.19)]
    # Wind catches on either side of the opening. The centre of the passage stays clear.
    if plan:
        for key, o in sorted(plan.openings.items()):
            if "main" not in resolved.links[key] or o.closed:
                continue
            x, _, z = resolved.anchors[key].pos
            for sign in (-1, 1):
                edge = sign * (o.width * 0.5 + 0.37)
                clusters.append(
                    (x + edge, z * 0.79) if o.side in ("front", "back") else (x * 0.79, z + edge)
                )
    for name, row in sorted(placements.items()):
        x, z, u, v = footprint(row)
        clusters.extend([(x - 0.19, v + 0.17), (u + 0.16, z - 0.18)])
    for idx, level, kinds, rate in (
        ("litter", style.litter, litter, 2.45),
        ("dust", style.soil if style.soil > 0.3 else 0, ["grit"], 1.61),
    ):
        allowed = [k for k in kinds if k not in style.omit]
        if not allowed or level <= 0:
            continue
        for i in range(min(105, round(area * level**1.45 * rate))):
            rng = stream(idx, i)
            k = rng.choice(allowed)
            size = rng.uniform(0.8, 1.13)
            radius = RADII[k] * size
            for _ in range(14):
                x, z = rng.choice(clusters)
                if rng.random() < 0.54:
                    x, z = rng.gauss(x, 0.41), rng.gauss(z, 0.32)
                else:
                    x, z = rng.uniform(-width / 2, width / 2), rng.uniform(-depth / 2, depth / 2)
                b = rect(x, z, 2 * radius, 2 * radius)
                if within(b, width, depth, margin) and clear(b, occupied, 0.004):
                    occupied.append(b)
                    put(k, "floor", (x, 0.0012, z), rng.uniform(0, 360), size)
                    break
    report = dict(
        settings=style.model_dump(),
        counts=dict(Counter(p.kind for p in pieces)),
        omitted_no_space=skipped,
        **({"omitted_budget": over_budget} if over_budget else {}),
        placements=[p.model_dump() for p in pieces],
    )
    if not pieces:
        return None, report
    if "room-details" in info:
        raise ValueError("room-details is reserved when automatic dressing is enabled")
    params = Accents(pieces=pieces, disorder=style.disorder, soil=style.soil)
    return Object(id="room-details", asset="set.dressing@1", params=params.model_dump()), report
