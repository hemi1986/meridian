"""One continuous interior shell, clipped finishes and wall-mounted fittings."""

from math import ceil, cos, pi, radians, sin, tau

from ..geo import RX, RY, box, colorvar, finish_edges, poly, rod, rr, tint, tr, tube
from ..room_plan import HALF, SIDES, FloorPlan
from .finishes import (
    BRASS,
    CARDSTOCK,
    CAST,
    CONCRETE,
    COPPER,
    ENAMEL,
    GUM,
    HARDWOOD,
    LIME,
    MASONRY,
    OPTICAL_GLASS,
    PORCELAIN,
    SCREED,
    STEELWORK,
    STONEWARE,
    ZINC,
)


def slabs(room, height):
    w, d = room.size
    with tr([room.at[0], 0, room.at[1]]):
        box([0, -0.098, 0], [w, 0.144, d], SCREED, "49443c", step=0.65)
        box([0, height + 0.086, 0], [w, 0.172, d], LIME, room.wall, step=0.46)
        if room.floor == "stone":
            nx, nz, mat = ceil(w / 1.26), ceil(d / 1.26), SCREED
        elif room.floor == "tile":
            nx, nz, mat = round(w / 0.354), round(d / 0.354), PORCELAIN
        else:
            nx, nz, mat = round(w / 0.155), ceil(d / 2.26), HARDWOOD
        dx, dz = w / nx, d / nz
        for i in range(nx):
            z = -d / 2
            for j in range(nz + 1):
                if z >= d / 2 - 0.01:
                    break
                length = min(d / 2 - z, dz * (rr(0.31, 0.95) if mat == HARDWOOD and not j else 1))
                tone = colorvar(room.paving, 0.105)
                if mat == PORCELAIN and (i + j) % 2:
                    tone *= 0.81
                box(
                    [(i + 0.5) * dx - w / 2, -0.013, z + length / 2],
                    [dx - 0.003, 0.026, length - 0.003],
                    mat,
                    tone,
                )
                z += length


def spall(x, y, w, h, z):
    # A thin, torn margin surrounds a darker exposed render coat.
    points = []
    for j in range(32):
        a = tau * j / 32
        r = rr(0.48, 1.04) * (0.86 + 0.17 * cos(3 * a))
        points.append((r * w * cos(a), r * h * sin(a)))
    with tr([x, y, z]):
        poly(points, 0.0014, 0.0016, LIME, "dad1b9")
        poly([(u * 0.94, v * 0.94) for u, v in points], 0.0019, 0.00055, MASONRY, colorvar("786d57", 0.26))


def tiles(lo, hi, low, top, room, damage):
    pitch = 0.234
    height = room.dado / round(room.dado / pitch)
    for i in range(int((hi - lo) / pitch) + 1):
        a = lo + pitch * i
        w = min(hi - a, pitch)
        if w < 0.018:
            continue
        for j in range(int(low / height), ceil(top / height)):
            b = max(low, height * j)
            h = min(top, height * (j + 1)) - b
            if h < 0.015:
                continue
            c = colorvar(room.trim, 0.085)
            damaged = rr(0, 1) < damage * (0.041 if j > 1 else 0.13)
            if damaged and min(w, h) > 0.033:
                if rr(0, 1) < 0.42:
                    continue
                # Cut a monotone, irregular fracture into a randomly chosen corner.
                u, v = w - 0.004, h - 0.004
                sx, sy = rr(0.19, 0.87) * u, rr(0.14, 0.8) * v
                pts = [(0, 0), (u, 0), (u, v - sy)]
                for k in range(1, 9):
                    t = k / 9
                    pts.append((u - sx * t, v - sy * (1 - t) * rr(0.61, 1.08)))
                pts.extend([(u - sx, v), (0, v)])
                fx, fy = rr(0, 1) < 0.5, rr(0, 1) < 0.5
                pts = [(0.002 + (u - x if fx else x), 0.002 + (v - y if fy else y)) for x, y in pts]
                with tr([a, b, 0]):
                    poly(pts, 0.020, 0.016, STONEWARE, c, side=CONCRETE)
            else:
                box(
                    [a + w / 2, b + h / 2, 0.012], [w - 0.0035, h - 0.0035, rr(0.0148, 0.016)], STONEWARE, c
                )


def finish(lo, hi, low, high, room, plan):
    w = hi - lo
    mid = (hi + lo) / 2
    h = high - low
    # Change the surface on each side independently. The backing wall is shared.
    box([mid, low + h / 2, 0.002], [w, h, 0.004], LIME, room.wall, step=0.45)
    cap = min(plan.height - 0.19, room.dado)
    limit = min(high, cap)
    if room.lining == "paper":
        count = ceil(w / 0.48)
        pitch = w / count
        for i in range(count):
            x = lo + (i + 0.5) * pitch
            box([x, low + h / 2, 0.006], [pitch - 0.0018, h, 0.004], CARDSTOCK, colorvar(room.wall, 0.04))
            for j in range(4):
                box(
                    [x + (j - 1.5) * pitch / 4, low + h / 2, 0.0084],
                    [0.009, h, 0.001],
                    CARDSTOCK,
                    tint(room.wall, 0.79),
                )
    if limit > low and room.lining in ("tile", "panel"):
        dy = limit - low
        if room.lining == "tile":
            box([mid, low + dy / 2, 0.0046], [w, dy, 0.0012], CONCRETE, "8d8978")
            tiles(lo, hi, low, limit, room, plan.damage)
        else:
            n = ceil(w / 0.129)
            for i in range(n):
                box(
                    [lo + (i + 0.5) * w / n, low + dy / 2, 0.013],
                    [w / n - 0.003, dy, 0.018],
                    HARDWOOD,
                    colorvar(room.trim),
                )
        if high >= cap:
            box(
                [mid, cap, 0.019],
                [w, 0.054, 0.038],
                ENAMEL if room.lining == "tile" else HARDWOOD,
                room.trim,
            )
            box([mid, cap + 0.049, 0.008], [w, 0.019, 0.012], ENAMEL, tint(room.trim, 0.6))
    start = max(low, cap + 0.075 if room.lining in ("tile", "panel") else 0.17)
    if high - start > 0.21 and w > 0.22:
        for i in range(ceil(w * (high - start) * 0.63)):
            if rr(0, 1) < plan.damage:
                rx = min(w * 0.36, rr(0.06, 0.32))
                ry = min((high - start) * 0.37, rx * rr(0.56, 1.61))
                spall(
                    rr(lo + rx, hi - rx),
                    rr(start + ry, high - ry),
                    rx,
                    ry,
                    0.009 if room.lining == "paper" else 0.004,
                )
    if low == 0 and high > 0.18:
        box([mid, 0.067, 0.016], [w, 0.134, 0.032], HARDWOOD, tint(room.trim, 0.49))
        box([mid, 0.139, 0.019], [w, 0.014, 0.038], HARDWOOD, tint(room.trim, 0.59))
    if high == plan.height:
        box([mid, high - 0.056, 0.022], [w, 0.112, 0.044], LIME, room.wall)
        box([mid, high - 0.126, 0.011], [w, 0.024, 0.022], LIME, tint(room.wall, 0.88))


def leaf(w, h, paint, broken):
    # Hinge runs along local x=0. Model both sides for reverse shots.
    box([w / 2, h / 2, 0], [w, h, 0.046], HARDWOOD, paint)
    for s in (-1, 1):
        for y, dy in ((h * 0.243, h * 0.34), (h * 0.704, h * 0.464)):
            box([w / 2, y, s * 0.027], [w - 0.187, dy, 0.009], HARDWOOD, tint(paint, 0.85))
            for t in (-1, 1):
                box(
                    [w / 2 + t * (w / 2 - 0.091), y, s * 0.035], [0.021, dy + 0.019, 0.024], HARDWOOD, paint
                )
                box([w / 2, y + t * dy / 2, s * 0.035], [w - 0.183, 0.022, 0.024], HARDWOOD, paint)
        x = w - 0.056
        box([x, 0.98, s * 0.028], [0.041, 0.195, 0.012], BRASS, "927144")
        if not broken:
            tube(
                [
                    [x, 1.018, s * 0.031],
                    [x, 1.018, s * 0.077],
                    [x - 0.012, 1.018, s * 0.087],
                    [x - 0.121, 1.018, s * 0.087],
                ],
                0.013,
                BRASS,
                "ac8653",
                12,
                caps=True,
            )
        for y in (0.23, h - 0.24):
            rod([0, y, s * 0.02], [0, y + 0.118, s * 0.02], 0.013, STEELWORK, "5a5046", caps=True)


def opening(o, frame):
    w = o.width
    h = o.height
    for s in (-1, 1):
        x = s * (w / 2 - 0.029)
        box([x, h / 2, 0], [0.058, h, 0.188], HARDWOOD, frame)
        for face in (-1, 1):
            box([s * (w / 2 + 0.016), h / 2, face * 0.122], [0.094, h, 0.039], HARDWOOD, frame)
            box([s * (w / 2 + 0.048), h / 2, face * 0.144], [0.012, h, 0.015], HARDWOOD, tint(frame, 1.14))
        box([0, h + 0.018, s * 0.123], [w + 0.135, 0.092, 0.041], HARDWOOD, frame)
    box([0, h - 0.029, 0], [w - 0.116, 0.058, 0.187], HARDWOOD, frame)
    if o.kind == "window":
        box([0, 0.025, 0], [w + 0.178, 0.05, 0.398], LIME, "bdb49b")
        if o.glazing == "shattered":
            # Solid splinters on the reveal, separate from the planar fracture.
            span = min(w * 0.62, 1.05)
            for i in range(10):
                x = w * (-0.09) + (i - 4.5) * span / 10
                size = span * (0.021 + 0.019 * sin(i * 10.4) ** 2)
                with tr([x, 0.0501, 0.066 + 0.084 * sin(i * 7.7) ** 2], RY(i * 3.1) @ RX(-pi / 2)):
                    poly(
                        [(-size, -size * 0.53), (size * 0.84, -size * 0.29), (0.34 * size, 0.84 * size)],
                        0.0042,
                        0.0042,
                        OPTICAL_GLASS,
                        "c8ecde",
                    )
        n = max(1, round(w / 0.56))
        for i in range(1, n):
            if o.broken and i == 1:
                continue
            x = w * (i / n - 0.5)
            box([x, h / 2, 0], [0.047, h - 0.07, 0.083], HARDWOOD, frame)
            box([x, h / 2, 0.052], [0.03, h - 0.067, 0.022], HARDWOOD, tint(frame, 1.19))
        for f in (0.47, 0.78):
            box([0, h * f, 0.008], [w - 0.094, 0.037, 0.106], HARDWOOD, frame)
        for s in (-1, 1):
            box([s * (w / 2 - 0.072), h / 2, 0], [0.028, h - 0.112, 0.109], HARDWOOD, tint(frame, 0.76))
    elif o.kind == "door":
        count = 2 if w >= 1.36 else 1
        for i in range(count):
            direction = 1 if i == 0 else -1
            turn = 0 if o.closed else -pi / 2
            with tr(
                [-direction * (w / 2 - 0.062), 0.015, 0 if o.closed else 0.144],
                RY(turn if direction == 1 else pi - turn),
            ):
                leaf((w - 0.128) / count, h - 0.084, frame, o.broken)


def service(s):
    w = s.width
    if s.kind == "radiator":
        for y in (-0.221, 0.221):
            rod([-w / 2, y, 0.159], [w / 2, y, 0.159], 0.041, CAST, "686454", 16, caps=True)
            for sign in (-1, 1):
                x = sign * (w / 2 - 0.041)
                rod([x, y, 0], [x, y, 0.159], 0.019, COPPER, "8b6038", 12)
                rod([x - 0.014, y, 0.159], [x + 0.014, y, 0.159], 0.053, BRASS, "806345", 6, caps=True)
        n = round((w - 0.145) / 0.081)
        with finish_edges(8.5, {ENAMEL}):
            for i in range(n):
                x = (i - (n - 1) / 2) * (w - 0.145) / n
                c = colorvar("c6bda8", 0.065)
                box([x, 0, 0.163], [0.044, 0.594, 0.124], ENAMEL, c)
                for y in (-0.224, 0.224):
                    box([x, y, 0.163], [0.064, 0.127, 0.152], ENAMEL, c)
        rod([w / 2 - 0.04, 0.24, 0.16], [w / 2 - 0.04, 0.32, 0.16], 0.023, BRASS, "805a36", 12)
        rod([w / 2 - 0.04, 0.291, 0.16], [w / 2 - 0.04, 0.336, 0.16], 0.039, GUM, "413731", 12, caps=True)
    elif s.kind == "pipes":
        for y, r in ((-0.072, 0.033), (0.061, 0.048)):
            x = w / 2 - r
            tube(
                [
                    [-x, y, 0],
                    [-x, y, 0.086],
                    [-x + 0.019, y, 0.139],
                    [-x + 0.055, y, 0.154],
                    [x - 0.055, y, 0.154],
                    [x - 0.019, y, 0.139],
                    [x, y, 0.086],
                    [x, y, 0],
                ],
                r,
                CAST,
                "74573f",
                16,
            )
            for sign in (-1, 1):
                rod([sign * x, y, 0], [sign * x, y, 0.062], r * 1.35, STEELWORK, "615449", 16, caps=True)
            n = ceil(w / 1.6)
            for i in range(n):
                x = w * ((i + 0.5) / n - 0.5)
                rod([x - 0.023, y, 0.154], [x + 0.023, y, 0.154], r + 0.011, ZINC, "786b56", 16, caps=True)
                box([x, y, 0.07], [0.023, 0.032, 0.14], STEELWORK, "4e4437")
    else:
        n = ceil(w / 1.74)
        for j in range(3):
            sag = rr(0.065, 0.19)
            pts = []
            for i in range(n * 14 + 1):
                x = (w - 0.092) * (i / (14 * n) - 0.5)
                pts.append([x, 0.032 + j * 0.016 - sag * sin(pi * (i % 14) / 14), 0.072 + j * 0.011])
                if i % 14 == 0 and not j:
                    box([x, 0.046, 0.058], [0.066, 0.094, 0.097], ZINC, "6c6455")
            tube(pts, 0.0068, GUM, "231f1c", 7)


def build(**params):
    plan = FloorPlan.model_validate(params)
    layout = plan.resolve()
    for _, room in sorted(plan.rooms.items()):
        slabs(room, plan.height)
    joints = set()
    for wall in layout.walls:
        for edge in (wall.lo, wall.hi):
            joints.add(wall.point(edge, plan.height / 2))
        blocks = []
        lo = wall.lo + HALF
        for a, b, key in sorted(wall.holes):
            o = plan.openings[key]
            blocks.extend(
                [(lo, a, 0, plan.height), (a, b, 0, o.sill), (a, b, o.sill + o.height, plan.height)]
            )
            lo = b
            with tr(wall.point((a + b) / 2, o.sill), RY(radians(SIDES[o.side][1]))):
                opening(o, plan.frame)
        blocks.append((lo, wall.hi - HALF, 0, plan.height))
        for a, b, bottom, top in blocks:
            if top <= bottom:
                continue
            center = (a + b) / 2
            dims = [b - a, top - bottom, 2 * HALF]
            box(
                wall.point(center, (top + bottom) / 2),
                dims[::-1] if wall.axis else dims,
                CONCRETE,
                "807b70",
                step=0.52,
            )
            for name, side in wall.faces.items():
                with tr(wall.point(center, 0), RY(radians(SIDES[side][1]))), tr([0, 0, HALF]):
                    finish((a - b) / 2, (b - a) / 2, bottom, top, plan.rooms[name], plan)
    for pt in sorted(joints):
        box(pt, [2 * HALF, plan.height, 2 * HALF], LIME, "aeaa98", step=0.43)
    for name in sorted(plan.services):
        pose = layout.anchors[name]
        with tr(pose.pos, RY(radians(pose.rot[1]))), tr([0, 0, HALF]):
            service(plan.services[name])
