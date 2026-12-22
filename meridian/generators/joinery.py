"""Joinery in metre units. Openings have an actual throat and a separate rolled lip."""

from .fittings import *


def reuse(mesh, center=O, rotation=None):
    with tr(center, rotation):
        world.reuse(mesh)


def profile_loop(w, h, r, sections, m, c, n=4):
    """Sweep (outward distance, z) pairs around a rounded rectangle."""
    pts, normals = rounded_loop(w, h, r, n)
    pts = np.vstack((pts, pts[0]))
    normals = np.vstack((normals, normals[0]))
    for (a, z), (b, k) in zip(sections, sections[1:]):
        p = np.c_[pts + a * normals, np.full(len(pts), z)]
        q = np.c_[pts + b * normals, np.full(len(pts), k)]
        norm = unit(np.c_[(k - z) * normals, np.full(len(pts), a - b)])
        grid(np.stack((p, q)), m, c, n=np.broadcast_to(norm, (2, *norm.shape)))


def jamb(w, h, r, depth, m, c, n=4):
    """Small corner infills between a square structural hole and round window seal."""
    if r <= 0:
        return
    for i in range(4):
        with tr(O, RZ(i * pi / 2)):
            x, y = (w * 0.5, h * 0.5) if not i % 2 else (h * 0.5, w * 0.5)
            curve = arc2d(x - r, y - r, r, r, 0, pi / 2, n + 1)
            poly(np.vstack(([x, y], curve)), 0, depth, m, c)


def seal(w, h, r, metal=BRASS, color="b39b74", width=0.038, n=4):
    """Compression gasket, bright metal retainer and black inner liner."""
    a = width
    profile_loop(
        w,
        h,
        r,
        [(0.18 * a, -0.048), (0.18 * a, 0.005), (0.09 * a, 0.013), (-a, 0.013), (-a, -0.054)],
        GUM,
        "251f1a",
        n,
    )
    profile_loop(
        w,
        h,
        r,
        [
            (-0.13 * a, 0.012),
            (-0.21 * a, 0.022),
            (-0.35 * a, 0.025),
            (-0.58 * a, 0.024),
            (-0.72 * a, 0.012),
        ],
        metal,
        color,
        n,
    )


def arch(w, h, curve, steps=14):
    """Front contour of a segmental arch, jambs starting at the floor."""
    return np.vstack(([w / 2, 0], arc2d(0, h - curve, w / 2, curve, 0, pi, steps + 1), [-w / 2, 0]))


def plaque(p, w, h, top, letters, fontsize, ink=GRAPHITE, *, pitch=0.67, raised=True):
    """Enamel nameplate with an embossed pinstripe. Normal along +Z."""
    with tr(p):
        r = min(0.032, 0.118 * h)
        poly(rounded_loop(w, h, r, 3)[0], 0.014, 0.018, ENAMEL, top)
        if raised:
            edge = min(0.025, h * 0.079)
            profile_loop(w - 2 * edge, h - 2 * edge, r, [(0, 0.0145), (-edge * 0.22, 0.0145)], DIAL, ink, 3)
        stamp(Z * 0.015, letters, fontsize, ink, pitch)
        for side in (-1, 1):
            with tr([side * (w * 0.5 - 0.53 * r), 0, 0.014]):
                drum(min(r * 0.24, 0.005), 0, 0.003, STEELWORK, NICKEL, 8, caps=True)


def rivet_strip(p, along, count, m, c, r=0.013):
    """Low domed rivet heads, cached within each strip."""
    detail = template(ball, O, [r, r, r * 0.53], m, c, n=6, h=4)
    for k in range(count):
        reuse(detail, np.array(p) + k * along)
