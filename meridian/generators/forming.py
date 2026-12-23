"""Sheet metal in metres. Lofted sections, returned edges and turned profiles.

A row is a path across the die. Closed seams appear twice for the U coordinate
but share one tangent. Normal estimation uses chord length rather than vertex
index, so inserting a short support edge does not tip the adjacent highlight.
"""

from math import hypot, pi, tau

import mapbox_earcut
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

from ..geo import WHITE, O, Z, coord, emit, grid, tr, unit


def steps(anchors, count):
    """Endpoint-exact subdivision, at least one interval per control span."""
    a = np.asarray(anchors, dtype=float)
    n = np.broadcast_to(count, len(a) - 1)
    return np.concatenate(
        [np.linspace(x, y, int(m), endpoint=False) for x, y, m in zip(a, a[1:], n)] + [a[-1:]]
    )


def rail(knots, count=4, *, closed=False, monotone=False):
    """Interpolate shape stations by distance. Accept 2D and 3D control points."""
    p = np.asarray(knots, dtype=float)
    if closed and not np.array_equal(p[0], p[-1]):
        p = np.vstack([p, p[0]])
    delta = np.linalg.norm(np.diff(p, axis=0), axis=-1)
    if len(delta) < 1 or min(delta) < 1e-8:
        raise ValueError("the rail needs distinct consecutive knots")
    arc = np.r_[0, np.cumsum(delta)]
    if monotone:
        if closed:
            raise ValueError("monotone rails are open")
        fn = PchipInterpolator(arc, p)
    else:
        fn = CubicSpline(arc, p, bc_type="periodic" if closed else "natural")
    r = fn(steps(arc, count))
    r[0], r[-1] = p[0], p[-1]
    return r


def equal_steps(knots, pitch):
    """Redistribute stations before bending a small hose around a large part."""
    nodes = np.asarray(knots, dtype=float)
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(nodes, axis=0), axis=1))]
    if pitch <= 0 or arc[-1] < 1.0e-8 or np.any(np.diff(arc) < 1.0e-8):
        raise ValueError("use a positive pitch and distinct consecutive knots")
    t = np.linspace(0, arc[-1], 1 + int(np.ceil(arc[-1] / pitch)))
    return np.column_stack([np.interp(t, arc, col) for col in nodes.T])


def _tangent(g, axis, closed):
    a = np.moveaxis(g, axis, 0)
    if closed:
        if len(a) < 4 or not np.allclose(a[0], a[-1], rtol=0, atol=1.0e-7):
            raise ValueError("closed loft needs a repeated seam")
        a = np.concatenate((a[-2:-1], a, a[1:2]))
    d = np.diff(a, axis=0)
    ds = np.linalg.norm(d, axis=-1, keepdims=True)
    t = d / np.maximum(ds, 1.0e-12)
    # Differentiate a quadratic through the three points in arc-length space.
    mid = unit(t[:-1] * ds[1:] + t[1:] * ds[:-1])
    if not closed:
        mid = np.concatenate((t[:1], mid, t[-1:]))
    return np.moveaxis(mid, 0, axis)


def normals(points, *, loop=False, wrap=False):
    """Unit normals on a non-uniform grid. loop closes rows, wrap closes columns."""
    g = np.asarray(points, dtype=float)
    u = _tangent(g, 1, loop)
    v = _tangent(g, 0, wrap)
    return unit(np.cross(u, v))


def skin(rows, m, c=WHITE, *, loop=False, wrap=False, flip=False, normal=None):
    """Emit the sheet with metric coordinates. Winding is column cross row."""
    g = np.asarray(rows, dtype=float)
    n = normals(g, loop=loop, wrap=wrap) if normal is None else normal
    uv = np.zeros((*g.shape[:2], 2))
    uv[:, 1:, 0] = np.cumsum(np.linalg.norm(np.diff(g, axis=1), axis=2), axis=1)
    uv[1:, :, 1] = np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2), axis=0)
    grid(g, m, c, uv=uv, n=n, flip=flip)


def perimeter(w, h, r, segments=7, flats=1):
    """CCW closed rounded rectangle and outward normals. Straight sections share
    a tangent with the arc. Positive X is the starting edge."""
    if not (0 < r < min(w, h) / 2):
        raise ValueError("corner radius must leave a straight part of every side")
    theta = steps(np.linspace(0, tau, 5), segments)
    # Each fillet includes both tangent endpoints.
    theta = np.concatenate([theta[i * segments : i * segments + segments + 1] for i in range(4)])
    n = np.stack((np.cos(theta), np.sin(theta)), axis=-1)
    center = np.repeat([(1, 1), (-1, 1), (-1, -1), (1, -1)], segments + 1, axis=0) * [w / 2 - r, h / 2 - r]
    points = center + n * r
    if flats > 1:
        pos = []
        norm = []
        for i in range(4):
            k = (i + 1) * (segments + 1) - 1
            q = (k + 1) % len(points)
            pos.extend((points[k - segments : k + 1], np.linspace(points[k], points[q], flats + 1)[1:-1]))
            norm.extend((n[k - segments : k + 1], np.repeat(n[k : k + 1], flats - 1, axis=0)))
        points = np.concatenate(pos)
        n = np.concatenate(norm)
    return np.vstack([points, points[0]]), np.vstack([n, n[0]])


def sampled_face(loops, divisions):
    """Uniform interior samples for a convex skin with circular holes, in local metres.

    Keep the supplied boundary vertices. Each circular aperture is an empty
    circumdisk, so its consecutive edges are Delaunay edges. Discard its cap.
    """
    from scipy.spatial import ConvexHull, Delaunay

    outline = loops[0]
    pitch = max(0.0012, np.ptp(outline, axis=0).max() / divisions)
    lo, hi = outline.min(axis=0), outline.max(axis=0)
    i, j = np.meshgrid(np.arange(lo[0], hi[0], pitch), np.arange(lo[1], hi[1], 0.866 * pitch))
    i[1::2] += pitch * 0.5
    samples = np.stack((i.ravel(), j.ravel()), axis=1)
    # A small deterministic jitter keeps the indirect-light samples off long diagonals.
    samples += 0.135 * pitch * np.sin(samples[:, ::-1] / pitch * [92.17, 35.8])
    planes = ConvexHull(outline).equations
    samples = samples[np.all(samples @ planes[:, :2].T + planes[:, 2] < -0.40 * pitch, axis=1)]
    for circle in loops[1:]:
        origin = circle.mean(axis=0)
        safe = np.linalg.norm(circle[0] - origin) + 0.40 * pitch
        samples = samples[np.sum((samples - origin) ** 2, axis=1) > safe**2]
    uv = np.vstack([*loops, samples])
    f = Delaunay(uv).simplices
    if len(loops) > 1:
        group = np.repeat([*range(len(loops)), 0], [*map(len, loops), len(samples)])
        h = group[f]
        f = f[(h[:, 0] == 0) | (h[:, 1] != h[:, 0]) | (h[:, 2] != h[:, 0])]
    return uv, f


def _fill(loop, z, m, c, reverse, divisions=1):
    # A fan avoids narrow triangles across an elongated cap and integrates GI
    # at its centre, instead of interpolating only between the four edges.
    pts = loop[:-1]
    center = pts.mean(axis=0)
    if divisions > 1:
        uv, faces = sampled_face([pts], divisions)
        emit(coord(*uv.T, z), faces, Z, m, c, uv, flip=reverse)
        return
    n = len(pts)
    v = np.vstack((pts, center))
    j = np.arange(n)
    emit(np.c_[v, np.full(n + 1, z)], np.c_[j, (j + 1) % n, np.full(n, n)], Z, m, c, v, flip=reverse)


def draw(p, size, corner, section, m, c, segments=7, flats=1, *, cap=True, divisions=1):
    """Sweep (inset, depth) along a rounded rectangle. Useful for stamped
    recesses, returning flanges and closed profiles. Depths are local to p."""
    w, h = size
    ring, face = perimeter(w, h, corner, segments, flats)
    profile = np.asarray(section, dtype=float)
    if profile[:, 0].max() >= corner:
        raise ValueError("the profile would fold at a corner")
    closed = np.array_equal(profile[0], profile[-1])
    t = _tangent(profile, 0, closed)
    rows = ring[None, :, :] - face[None, :, :] * profile[:, 0, None, None]
    g = coord(rows[:, :, 0], rows[:, :, 1], profile[:, 1:2])
    ns = coord(face[:, 0] * t[:, 1:2], face[:, 1] * t[:, 1:2], t[:, 0:1])
    with tr(p):
        skin(g, m, c, loop=True, wrap=closed, normal=ns)
        if cap and not closed:
            _fill(rows[0], profile[0, 1], m, c, True, divisions)
            _fill(rows[-1], profile[-1, 1], m, c, False, divisions)


def press(p, size, r, m, c, lip=0.005, segments=7, flats=1, returns=4, *, divisions=1):
    """Double-sided rolled part. No projection of the corners into the sheet."""
    w, h, d = size
    b = min(lip, d * 0.4999, r * 0.9999)
    if b <= 0:
        raise ValueError("formed edge needs positive thickness")
    a = np.linspace(0, pi / 2, returns + 1)
    row = np.c_[b * (1 - np.sin(a)), -d / 2 + b * (1 - np.cos(a))]
    profile = np.vstack([row, row[::-1] * [1, -1]])
    draw(p, (w, h), r, profile, m, c, segments, flats, divisions=divisions)


def spin(profile, m, c, segments=64, *, angle=(0.0, tau), flip=False):
    """Revolve a section in (radius, z) about Z with a smooth tangent."""
    q = np.asarray(profile, dtype=float)
    if np.min(q[:, 0]) <= 0:
        raise ValueError("use a positive radius and close the ends separately")
    circle = np.linspace(*angle, segments + 1)
    cs, sn = np.cos(circle), np.sin(circle)
    r, z = q[:, 0:1], q[:, 1:2]
    tangent = _tangent(q, 0, np.array_equal(q[0], q[-1]))
    dr, dz = tangent[:, 0:1], tangent[:, 1:2]
    g = coord(r * cs, r * sn, z)
    skin(g, m, c, normal=coord(cs * dz, sn * dz, -dr), flip=flip)


def bead(r, z, thick, m, c, n=56, s=6, span=(0, tau)):
    """Circular wire, outside winding, continuous profile across both seams."""
    if r <= thick or thick <= 0:
        raise ValueError("the wire radius must fit the bead")
    a = np.linspace(0, tau, s + 1)
    section = np.c_[r + thick * np.cos(a), z + thick * np.sin(a)]
    section[-1] = section[0]
    spin(section, m, c, n, angle=span)


def loft(sections, m, c, *, segments=7, flats=2, steps_per_span=3, ends=True):
    """Open or capped body from rounded XY stations in increasing Z order.
    Columns are depth, width, height, corner radius and offsets X, Y.
    Interpolating the straight spans keeps every intermediate radius feasible.
    """
    s = np.asarray(sections, dtype=float)
    z = steps(s[:, 0], steps_per_span)
    spans = s[:, 1:].copy()
    spans[:, :2] -= 2 * spans[:, 2:3]
    values = PchipInterpolator(s[:, 0], spans)(z)
    points = []
    for depth, (sx, sy, r, x, y) in zip(z, values):
        k = perimeter(sx + 2 * r, sy + 2 * r, r, segments, flats)[0] + [x, y]
        points.append(np.c_[k, np.full(len(k), depth)])
    skin(points, m, c, loop=True)
    if ends:
        _fill(points[0][:, :2], z[0], m, c, True)
        _fill(points[-1][:, :2], z[-1], m, c, False)


def validate_punch(size, corner, edge, holes):
    """Clearance between rounded rectangles as distance between rectangle cores.

    Each loop is a rectangle dilated by a circle. Rolling two opposed edges
    consumes two return radii of the flat area before any triangulation.
    """
    w, h, d = size
    if not (0 < edge < corner < min(w, h) * 0.5 and 2 * edge < d):
        raise ValueError("the return radius must fit the depth and the rounded corners")
    cores = []
    for cx, cy, width, height, r in holes:
        ax, ay = width * 0.5 - r, height * 0.5 - r
        if min(ax, ay) < 0.00005:
            raise ValueError("the aperture corner must leave a straight edge")
        dx = abs(cx) + ax - (w * 0.5 - corner)
        dy = abs(cy) + ay - (h * 0.5 - corner)
        sd = hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - corner
        if sd + r + 2 * edge > -0.0001:
            raise ValueError("the aperture and both rolled edges must fit inside the panel")
        for x, y, a, b, radius in cores:
            space = hypot(max(0, abs(cx - x) - a - ax), max(0, abs(cy - y) - b - ay)) - r - radius
            if space < 2 * edge + 0.0001:
                raise ValueError("keep a flat strip between adjacent rolled apertures")
        cores.append((cx, cy, ax, ay, r))


def punch(p, size, corner, holes, m, c, edge=0.002, segments=8, returns=4):
    """Double-sided face with actual through cuts and continuous rolled rims.

    Holes use local [cx, cy, width, height, radius]. Their nominal dimensions
    are measured at the narrowest point. No masking, overlapping caps or CSG.
    """
    validate_punch(size, corner, edge, holes)
    w, h, d = size
    theta = np.linspace(0, pi / 2, returns + 1)
    bend = np.r_[-theta[::-1], theta]
    cs, sn = np.cos(bend), np.sin(bend)
    depth = (d / 2 - edge) * np.repeat([-1.0, 1.0], returns + 1) + sn * edge
    groups = []
    with tr(p):
        for i, (cx, cy, sx, sy, r) in enumerate([(0, 0, w, h, corner), *holes]):
            rim, n = perimeter(sx, sy, r, segments)
            sign = 1 if i == 0 else -1
            inset = sign * edge * (1 - cs)
            xy = rim[None] + [cx, cy] - n[None] * inset[:, None, None]
            pts = coord(xy[:, :, 0], xy[:, :, 1], depth[:, None])
            normal = coord(n[:, 0] * cs[:, None], n[:, 1] * cs[:, None], sign * sn[:, None])
            skin(pts, m, c, loop=True, flip=bool(i), normal=normal)
            groups.append(xy[0, :-1])
        cap = np.vstack(groups)
        ends = np.cumsum([len(x) for x in groups], dtype=np.uint32)
        f = mapbox_earcut.triangulate_float64(cap, ends).reshape(-1, 3)
        for side in (-1, 1):
            emit(coord(*cap.T, side * d / 2), f, Z, m, c, cap, flip=side < 0)


def turn(stations, bore, edge, m, c, segments=72):
    """Face and bore an axial blank, leaving rolled corners at each end."""
    (z0, r0), (z1, r1) = stations[0], stations[-1]
    a = np.linspace(0, pi / 2, 5)
    arc = np.c_[np.sin(a), -np.cos(a)] * edge
    section = np.vstack(
        [
            arc + [r0 - edge, z0 + edge],
            np.asarray(stations[1:-1], float).reshape(-1, 2)[:, ::-1],
            arc[::-1] * [1, -1] + [r1 - edge, z1 - edge],
            -arc + [bore + edge, z1 - edge],
            arc[::-1] * [-1, 1] + [bore + edge, z0 + edge],
        ]
    )
    spin(np.vstack([section, section[0]]), m, c, segments)


def turning(stations, bore, edge, segments, surface, color):
    from .finishes import material

    turn(stations, bore, edge, material(surface), color, segments)


def belt_path(wheels, facets=72):
    """External tangents of a closed drive. Return contact points and outward normals.

    The centers are in counterclockwise order, seen from +Z. Both touching
    radii must have the same support line. Fail for a hidden or skipped pulley
    instead of letting the drive pass through a neighbouring wheel.
    """
    s = np.asarray(wheels, dtype=float)
    xy, r = s[:, :2], s[:, 2]
    if len(r) < 2 or min(r) <= 0 or facets < 8:
        raise ValueError("use at least two pulleys of positive radius and eight facets")
    separation = np.linalg.norm(xy[:, None] - xy[None], axis=-1)
    if np.any(np.triu(separation <= r[:, None] + r[None], k=1)):
        raise ValueError("the pulleys must have positive clearance")
    span = np.roll(xy, -1, axis=0) - xy
    length = np.linalg.norm(span, axis=1)
    along = span / length[:, None]
    right = along[:, ::-1] * [1, -1]
    slope = (r - np.roll(r, -1)) / length
    support = along * slope[:, None] + right * np.sqrt(1 - slope**2)[:, None]
    distances = xy @ support.T + r[:, None]
    if np.any(distances > np.diag(distances)[None] + 1e-8):
        raise ValueError("pulleys must be in counterclockwise order around the outside of the drive")
    angle = np.arctan2(support[:, 1], support[:, 0])
    arc = (angle - np.roll(angle, 1)) % tau
    if min(arc) < 1e-6 or abs(arc.sum() - tau) > 1e-6:
        raise ValueError("each pulley needs a positive contact arc in a single wrap")
    contacts = []
    normals = []
    for i, sweep in enumerate(arc):
        ar = np.linspace(angle[i] - sweep, angle[i], max(2, int(np.ceil(sweep * facets / tau))) + 1)
        n = np.c_[np.cos(ar), np.sin(ar)]
        n[0], n[-1] = support[i - 1], support[i]
        contacts.append(xy[i] + r[i] * n)
        normals.append(n)
    return np.vstack([*contacts, contacts[0][0]]), np.vstack([*normals, normals[0][0]])


def belt(wheels, width, thickness, m, c, facets=72):
    """Sweep a filleted rubber section, with the *inside* face on the pulleys."""
    inner, n = belt_path(wheels, facets)
    section, f = perimeter(thickness, width, min(thickness, width) * 0.225, 2)
    xy = inner[None] + n[None] * (thickness / 2 + section[:, 0, None, None])
    g = coord(xy[:, :, 0], xy[:, :, 1], section[:, 1:2])
    ns = coord(n[:, 0] * f[:, 0:1], n[:, 1] * f[:, 0:1], f[:, 1:2])
    skin(g, m, c, loop=True, wrap=True, normal=ns)


def drive(wheels, width, thickness, surface, color):
    from .finishes import material

    belt(wheels, width, thickness, material(surface), color)


def pierced(size, corner, edge, segments, surface, color, holes):
    from .finishes import material

    punch(O, size, corner, holes, material(surface), color, edge, segments)


def stamping(size, corner, edge, segments, surface, color):
    from .finishes import material

    press(O, size, corner, material(surface), color, edge, segments, flats=3)


def body(sections, segments, surface, color, ends):
    from .finishes import material

    loft(sections, material(surface), color, segments=segments, ends=ends)
