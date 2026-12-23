"""Contact-preserving insert geometry for objects in a close shot.

Dimensions in metres. Slot-specific coordinates belong to the triangles so
the finishes also work for a portable prop or a repeated static draw.
"""

from ..geo import *
from .finishes import BISCUIT, BOOKCLOTH, BRASS, DRINK, GLAZE, HARDWOOD, JOINERY, LEAVES_EDGE, material


def stations(side, radius, step, subdivisions, near=()):
    flat = side - radius
    edge = np.linspace(flat, side, subdivisions + 1)
    middle = np.linspace(-flat, flat, max(2, 1 + ceil(2 * flat / step)))
    # Do not let a supplemental cut nearly coincide with a regular vertex.
    values = list(middle)
    for x in sorted(near):
        if -flat < x < flat and all(abs(x - k) > 0.00018 for k in values):
            values.append(x)
    return np.r_[-edge[:0:-1], np.sort(values), edge[1:]]


def round_stock(center, size, radius, slot, color, uv, step, *, chips=(), divisions=2):
    """Circular fillets meet spherical corners with shared analytic normals."""
    half = 0.5 * np.asarray(size)
    core = half - radius
    cuts = [x + s * length for x, length, _, _ in chips for s in (-1, -0.56, -0.11, 0.29, 0.71, 1)]
    ticks = [stations(h, radius, step, divisions, cuts if not j else ()) for j, h in enumerate(half)]
    for j in range(3):
        a, b = (j + 1) % 3, (j + 2) % 3
        u, w = np.meshgrid(ticks[a], ticks[b])
        for sign in (-1, 1):
            q = np.empty((*u.shape, 3))
            q[:, :, j] = half[j] * sign
            q[:, :, a] = u if sign > 0 else u[:, ::-1]
            q[:, :, b] = w
            spine = np.clip(q, -core, core)
            normal = unit(q - spine)
            p = spine + radius * normal
            shade = rgb(color)
            if chips:
                # The last few mm of the front lip have taken knocks. Do
                # not move a bearing face or open an overlapping patch.
                chipped = np.zeros(p.shape[:2])
                for x, width, depth, edge in chips:
                    if j == 2 and edge != sign:
                        continue
                    span = (p[:, :, 0] - x) / width
                    profile = np.maximum(0, 1 - np.abs(span)) * (0.91 + 0.135 * np.sin(span * 9.3))
                    influence = np.clip(1 - (half[1] - p[:, :, 1]) / 0.007, 0, 1) * np.clip(
                        1 - (half[2] - edge * p[:, :, 2]) / 0.006, 0, 1
                    )
                    cut = profile * influence
                    p[:, :, 1] -= cut * depth
                    p[:, :, 2] -= cut * edge * depth * 0.67
                    chipped = np.maximum(chipped, cut)
                shade = shade[None, None, :] + chipped[:, :, None] * V(0.18, 0.13, 0.088)
                # A position is shared by up to three faces. The analytic
                # normal remains common even at the ends of the chip.
            grid(p + center, slot, shade, uv, normal)


def worktop(width, depth, h, color, wear, wet, joinery):
    """A thin wet finish lives in the grain. No opaque disc above the wood."""
    boards = 3 if joinery == "timber" else 1
    d = depth / boards
    # Leave an entire unit free on both sides of each 0..1 lane. A
    # perspective interpolator may return either side of an exact integer.
    seed = random.randrange(128)
    for i in range(boards):
        side = i - (boards - 1) // 2
        span = d - (0.00094 if boards > 1 else 0)
        chips = []
        for edge in (-1, 1):
            if side and side != edge or not side and boards > 1:
                continue
            for _ in range(round(4.8 * width * wear)):
                chips.append((rr(-0.47, 0.47) * width, rr(0.003, 0.019), rr(0.00064, 0.0027), edge))
        # Register the cut height (to 1/64 m) separately from the grain.
        code = (4 * seed + 1 + wear, 4 * (3 * round(h * 64) + side + 1) + 1 + wet)
        round_stock(
            V(0, h - 0.033, d * side),
            (width, 0.066, span),
            0.00127 if boards > 1 else 0.00265,
            JOINERY,
            colorvar(color, 0.047),
            code,
            0.061,
            chips=chips,
        )
    if boards > 1:
        for side in (-1, 1):
            # Real tongue under the joint. Less than 1.5 mm below the plane
            # even if a placement probe lands exactly over this line.
            box(
                (0, h - 0.0102, side * d * 0.5),
                (width - 0.013, 0.018, 0.005),
                HARDWOOD,
                tint(color, 0.52),
                uv0=(0, 0),
                step=0.064,
            )


def revolution(ry, sides):
    radii, y = np.transpose(ry)
    angle = np.linspace(0, tau, sides + 1)[None, :]
    return coord(np.sin(angle) * radii[:, None], y[:, None], np.cos(angle) * radii[:, None])


def shell(points, slot, color, uv):
    # Reuse the same vertices on both sides of the wrap. Irradiance and
    # normals then stay continuous where a rim fracture crosses the seam.
    body = points[:, :-1]
    across = np.roll(body, -1, axis=1) - np.roll(body, 1, axis=1)
    n = unit(np.cross(across, np.gradient(body, axis=0)))
    rows, width = body.shape[:2]
    ring, column = np.divmod(quads(width + 1, rows), width + 1)
    triangles = ring * width + (column % width)
    if np.ndim(color) == 3:
        color = color[:, :-1]
    if np.ndim(uv) == 3:
        uv = uv[:, :-1]
    emit(body, triangles, n, slot, color, uv)


def disk(center, radius, slot, color, sides, uv, up=True):
    """Seal the axis with a fan instead of zero-area polar quads."""
    rim = revolution([(radius, 0)], sides)[0, :-1]
    i = np.arange(sides)
    f = np.stack((0 * i, i + 1, 1 + (i + 1) % sides), axis=1)
    emit(center + np.vstack((O, rim)), f if up else f[:, ::-1], Y if up else -Y, slot, color, uv)


def fill(radius, level, scale, sides, drink):
    # The outermost liquid vertex is exactly on the inner wall. The
    # continuous part of the normal field approaches +Y in the middle.
    shade = {"water": "52645b", "coffee": "341908", "tea": "75411a"}[drink]
    code = (radius * scale, {"water": 0, "coffee": 1, "tea": 2}[drink])
    falloff = np.array(
        [0, 0.00013, 0.00032, 0.00059, 0.00096, 0.00136, 0.00196, 0.00285, 0.00394, 0.0053, 0.0066]
    )
    rise = 0.00167 * np.exp(-falloff / 0.000886)
    rise[-2:] = 0
    profile = np.stack([radius - falloff, level + rise], axis=1)
    shell(revolution(profile, sides), DRINK, shade, code)
    disk(Y * level, profile[-1, 0], DRINK, shade, sides, code)
    if drink != "coffee":
        return
    # Small, non-overlapping caps trapped on the inside of the meniscus.
    gaps = []
    for _ in range(3):
        cluster = rr(-pi, pi)
        for _ in range(14):
            angle = cluster + rr(-0.31, 0.31)
            r = rr(0.00021, 0.00095)
            p = rad(angle) * (radius - rr(0.0034, min(0.0086, radius * 0.7)))
            if any(np.linalg.norm(p - q) < r + s for q, s in gaps):
                continue
            gaps.append((p, r))
            base = p + Y * (level - 0.000027)
            ts = np.linspace(0, 1.51, 6)
            rim = [(r * cos(t), 0.67 * r * sin(t)) for t in ts]
            shell(base + revolution(rim, 12), DRINK, "a27145", (radius * scale, 3))
            disk(base + Y * rim[-1][1], rim[-1][0], DRINK, "bd8451", 12, (radius * scale, 3))


def fracture(angle, wear, chip):
    # Scallops, small secondary spalls and chattering on a broken edge.
    # Keep the low point above the meniscus.
    if not chip or wear <= 0.27:
        return 0 * angle
    phi = rr(-0.49, 0.51)
    scar = 0 * angle
    for phase, width, depth in [
        (phi, 0.129, 1),
        (phi + 0.127, 0.063, 0.31),
        (phi - 0.118, 0.058, 0.47),
        (phi + 1.23, 0.044, 0.23),
        (phi - 1.6, 0.096, 0.33),
    ]:
        dx = np.sin(0.5 * (angle - phase)) * 2 / width
        scar = np.maximum(scar, np.sqrt(np.clip(1 - dx * dx, 0, 1)) * depth)
    shelling = 0.82 + 0.083 * np.sin(87 * angle) + 0.054 * np.cos(166 * angle) + 0.041 * np.sin(35 * angle)
    return (0.0078 / 0.73) * (wear - 0.27) * shelling * scar


def handle(slot, color, detail):
    # Both ends enter the wall; widening at each root gives the handle
    # a real attachment in oblique, grazing and reflected views.
    points = np.array(
        [
            [0.042, 0.073, 0],
            [0.052, 0.074, 0.0001],
            [0.065, 0.074, 0.0003],
            [0.074, 0.068, 0.0005],
            [0.0765, 0.055, 0.0002],
            [0.071, 0.041, 0],
            [0.059, 0.028, 0.0003],
            [0.045, 0.023, 0],
            [0.0385, 0.022, 0],
        ]
    )
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    t = np.linspace(0, arc[-1], 65)
    curve = CubicSpline(arc, points, bc_type="natural")
    radius = np.interp(t, arc, [0.0091, 0.0069, 0.0065, 0.0067, 0.0066, 0.0062, 0.0061, 0.007, 0.0081])
    c = curve(t)
    axis = unit(curve(t, 1))
    u = unit(np.cross(axis, Z))
    v = unit(np.cross(axis, u))
    t = np.linspace(0, tau, 29)
    hoop = u[:, None, :] * np.cos(t)[None, :, None] + 1.17 * v[:, None, :] * np.sin(t)[None, :, None]
    shell(c[:, None, :] + radius[:, None, None] * hoop, slot, color, detail)


def pottery(dimensions, shape, surface, color, scale, liquid, wear, drink):
    from scipy.interpolate import PchipInterpolator

    r, h, foot, neck = dimensions
    clay = surface in ("ceramic", "porcelain")
    m = GLAZE if clay else material(surface)
    uncoated = BISCUIT if clay else m
    biscuit = "d7bc91" if surface == "porcelain" else "af784c"
    lip = r * neck
    thickness = min(0.0052 if clay else 0.0027, lip * 0.245)
    inner = lip - thickness
    sides = 224 if clay else 144
    # Sample colour and roughness in metric object coordinates. Only
    # wear and degrees of raw exposure are carried by the UVs.
    detail = (0, wear)
    with tr(scale=scale):
        disk(Y * 0.005, foot * 0.80, uncoated, biscuit if clay else color, sides, detail, False)
        footpath = [
            (foot * 0.8, 0.005),
            (foot * 0.857, 0.0033),
            (foot * 0.871, 0.00062),
            (foot * 0.889, 0),
            (foot * 0.977, 0),
            (foot, 0.00054),
            (foot, 0.0021),
        ]
        shell(revolution(footpath, sides), uncoated, tint(biscuit if clay else color, 0.84), detail)
        if neck < 1:
            outer = [
                (foot, 0.0038),
                (r * 0.96, h * 0.106),
                (r, h * 0.238),
                (r * 0.985, h * 0.565),
                (r * 0.91, h * 0.702),
                (lip * 1.14, h * 0.798),
                (lip * 0.97, h * 0.872),
            ]
        elif shape == "bowl":
            outer = [(foot, 0.004), (r * 0.62, 0.018), (r * 0.765, 0.038), (r * 0.895, 0.062)]
        else:
            outer = [(foot, 0.0042), (foot + 0.0034, 0.009), (foot + 0.0048, 0.014), (r * 0.966, h * 0.62)]
        outer += [(lip, h - 0.016)]
        radius, heights = np.transpose(outer)
        curve = PchipInterpolator(heights, radius)
        levels = np.linspace(heights[0], heights[-1], 20)
        profile = [footpath[-1], *zip(curve(levels), levels)]
        # Keep the inner wall cylindrical over the liquid contact band.
        profile += [(lip, h - 0.011), (lip + 0.00031, h - 0.0075), (lip + 0.00036, h - 0.0049)]
        rad_lip = (thickness + 0.00027) / 2
        arc_center = inner + rad_lip
        profile += [
            (arc_center + rad_lip * cos(t), h - rad_lip + rad_lip * sin(t)) for t in np.linspace(0, pi, 13)
        ]
        profile += [
            (inner, h - 0.0044),
            (inner, h - 0.0068),
            (inner, h - 0.0098),
            (inner, h - 0.01133),
            (inner, h - 0.016),
        ]
        heights = np.linspace(h - 0.016, 0.014, 17)[1:]
        opening = curve(heights) - thickness
        profile += [
            *zip(opening, heights),
            (0.952 * opening[-1], 0.0115),
            (0.887 * opening[-1], 0.011),
            (0.8 * foot, 0.011),
        ]
        points = revolution(profile, sides)
        angle = np.linspace(0, tau, sides + 1)[None, :]
        chip = fracture(angle, wear, clay)
        y = points[:, :, 1]
        cut = chip * np.clip((y - h + 0.0105) / 0.0105, 0, 1)
        y -= cut
        # The chipped lip exposes the biscuit. Fade into the glaze in a
        # thin strip, far narrower than the original cut.
        exposure = np.clip((cut - (h - y - cut) * 0.205 - 0.00018) / 0.00078, 0, 1)
        paint = np.broadcast_to(rgb(color), points.shape).copy()
        if surface == "ceramic":
            paint *= 1 - V(0.193, 0.227, 0.259) * np.clip((y - h + 0.0098) / 0.003, 0, 1)[:, :, None]
        paint += exposure[:, :, None] * (rgb(biscuit) - paint)
        shell(points, m, paint, np.stack([exposure, np.full_like(exposure, wear)], axis=-1))
        disk(Y * 0.011, 0.8 * foot, m, color, sides, detail)
        if shape == "mug":
            handle(m, color, detail)
        if liquid:
            fill(inner, h - 0.013, scale, sides, drink)


def spine(x, y, d, r, ink, code):
    """The curved hollow back encloses the signatures on one side only."""
    back = np.linspace(-pi / 2, pi / 2, 21)[:, None]
    z = np.linspace(-d / 2, d / 2, 23)[None, :]
    n = coord(-np.cos(back), np.sin(back), np.zeros_like(z))
    p = coord(x - r * np.cos(back), y + r * np.sin(back), z)
    grid(p, BOOKCLOTH, ink, code, n)
    for sign in (-1, 1):
        # The exposed fold and spine lining sit just short of the cover.
        end = p[:, 0 if sign < 0 else -1, :]
        faces = np.array([(0, j + 1, j + 2) for j in range(len(end) - 1)])
        c = V(x, y, d * 0.5 * sign)
        emit(
            np.vstack((c, end)),
            faces if sign < 0 else faces[:, ::-1],
            Z * sign,
            LEAVES_EDGE,
            "9c7654",
            (y, 0.000146),
        )
        for band in (0.36, 0.41):
            zz = sign * band * d
            for offset, extra, m, col in [
                (0, 0.00048, BOOKCLOTH, ink),
                (0.00128, 0.00022, BRASS, "937041"),
            ]:
                arc = coord(
                    x - (r + extra) * np.cos(back),
                    y + (r + extra) * np.sin(back),
                    zz + offset + np.array([[-0.00062, 0.00062]]),
                )
                grid(arc, m, col, code, n[:, :2])


def folios(color, count, wear, surface):
    """Cloth joints, rubbed cover tooling and individual folded sections."""
    h = 0
    code = ({"leather": 0, "textile": 1, "cardstock": 2}[surface], wear)
    for i in range(count):
        w, d, t = rr(0.17, 0.21), rr(0.25, 0.29), rr(0.017, 0.043)
        ink = rgb(color) if i == count - 1 else colorvar(pick(("51352a", "334540", "483c33", color)))
        pos = V(rr(-0.019, 0.019) if i else 0, h, rr(-0.013, 0.013) if i else 0)
        with tr(pos, RY(rr(-0.136, 0.136))):
            for y in (0.002, t + 0.006):
                round_stock(V(0, y, 0), (w, 0.004, d), 0.00121, BOOKCLOTH, ink, code, 0.04)
            spine(-w / 2 + 0.0015, 0.004 + t / 2, d - 0.002, t / 2 + 0.00349, ink, code)
            # Width and the fore-edge creep vary over folded sections.
            # The closed book bears on its boards, not a few random pages.
            batches = round(t / 0.00161)
            pitch = t / batches
            thickness = rr(0.000099, 0.000145)
            for k in range(batches):
                run = w - 0.006 + rr(-0.00066, 0.00066)
                depth = d - rr(0.0059, 0.008)
                y = 0.004 + (k + 0.5) * pitch
                centre = V(-w * 0.5 + 0.0014 + 0.5 * run, y, rr(-0.00038, 0.00038))
                paper = colorvar("d6c6a6", 0.051)
                round_stock(
                    centre,
                    (run, pitch, depth),
                    0.000123,
                    LEAVES_EDGE,
                    paper,
                    (0.004, thickness),
                    0.052,
                    divisions=1,
                )
            # A rolled joint near the spine and two broken runs of gilt.
            # Only the last volume in a stack has a decorated upper board.
            if i == count - 1:
                y = t + 0.008
                for station in (0.009, 0.0128):
                    p = V(-w / 2 + station, y - 0.00038, -d * 0.5 + 0.003)
                    rod(p, p + Z * (d - 0.006), 0.00068, BOOKCLOTH, tint(ink, 0.86), 10)
                for k, rim in enumerate((0.0075, 0.0094)):
                    a, b = w / 2 - rim, d / 2 - rim
                    corners = [V(-a + 0.009, y, -b), V(a, y, -b), V(a, y, b), V(-a + 0.009, y, b)]
                    for start, end in zip(corners, corners[1:] + corners[:1]):
                        dist = np.linalg.norm(end - start)
                        edge = (end - start) / dist
                        cross = np.cross(Y, edge)
                        u = 0
                        while u < dist:
                            v = min(dist, u + rr(0.004, 0.038))
                            gold = rr(0, 1) > wear * 0.35
                            c = colorvar("ad844a" if gold else "492817", 0.13)
                            panel(
                                (start + end) * 0.5 + edge * ((u + v - dist) * 0.5) + Y * 0.000073,
                                edge * (v - u),
                                cross * (0.00052 if k == 0 else 0.00025),
                                BRASS if gold else BOOKCLOTH,
                                c,
                                uv=(*code, 0, 0),
                            )
                            u = v + rr(0.00009, 0.0014) * wear
        h += t + 0.008
