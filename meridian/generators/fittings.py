"""Shared industrial fittings, in metres. All turned pieces face local +Z."""

from .finishes import *
from .hardware import *

NICKEL = "aca18c"
GUN = "55544f"
IRON = "49423a"
OAKUM = "211e19"
TIN = "aea896"
YELLOW = "bb823b"
RUSSET = "884329"
IVORY = "e0d9bc"


def torus(r, z, thick, m=STEELWORK, c=SILVER, n=56, s=6, span=(0, tau)):
    """Local +Z ring. Major angle runs across each row so faces point out.

    Start at -Y, matching the angle convention of the turned components.
    Keep the vertex order of legacy ring meshes intact for archived scenes.
    """
    a = np.linspace(*span, n + 1)[None, :]
    b = np.linspace(0, tau, s + 1)[:, None]
    radial = coord(np.sin(a), -np.cos(a), 0)
    normal = radial * np.cos(b)[:, :, None] + coord(0, 0, np.sin(b))
    grid(radial * r + normal * thick + Z * z, m, c, n=normal)


def turn(profile, m, c, n=40, *, smooth=True):
    """Pairs of radius/Z. Duplicate material boundaries as separate pieces."""
    zlathe(profile, m, c, n, hard=not smooth)


def cap(radius, z0, z1, m, c, bevel, n=40):
    """Solid of revolution with flat end caps and a rolled shoulder."""
    r = radius
    b = min(bevel, (z1 - z0) * 0.46, r * 0.42)
    edge = [
        (r - b, z0),
        (r - b * 0.293, z0 + b * 0.293),
        (r, z0 + b),
        (r, z1 - b),
        (r - b * 0.293, z1 - b * 0.293),
        (r - b, z1),
    ]
    # A short coplanar segment at each cap provides the tangent at the join.
    turn([(0, z0), (r - b * 1.12, z0), *edge, (r - b * 1.12, z1), (0, z1)], m, c, n)


def washer(r, hole, z0, z1, m=STEELWORK, c=GUN, n=32, bevel=0.0006):
    b = min((z1 - z0) * 0.35, (r - hole) * 0.36, bevel)
    turn(
        [
            (hole + b, z0),
            (r - b, z0),
            (r, z0 + b),
            (r, z1 - b),
            (r - b, z1),
            (hole + b, z1),
            (hole, z1 - b),
            (hole, z0 + b),
            (hole + b, z0),
        ],
        m,
        c,
        n,
        smooth=False,
    )


def hexhead(r, z0, z1, m=STEELWORK, c=NICKEL, phase=0):
    """Flat wrench lands with a tapered rim and a planar end face."""
    d = min(r * 0.148, (z1 - z0) * 0.27)
    with tr(O, RZ(phase)):
        rim = arc2d(0, 0, r, r, 0, tau, 7)[:-1]
        poly(rim, z1 - d, z1 - z0 - d, m, c)
        inner = rim * ((r - d) / r)
        poly(inner, z1, 0, m, c)
        for i in range(6):
            ids = [i, (i + 1) % 6]
            grid(np.array([np.c_[rim[ids], [z1 - d] * 2], np.c_[inner[ids], [z1] * 2]]), m, c)


def thread(r, z0, z1, pitch, m=STEELWORK, c=NICKEL, n=18):
    """Continuous crest, with the runout buried in the root diameter."""
    revolutions = (z1 - z0) / pitch
    t = np.linspace(0, revolutions * tau, max(6, ceil(revolutions * n) + 1))
    path = np.stack((r * np.cos(t), r * np.sin(t), z0 + t * (pitch / tau)), axis=1)
    rod(Z * z0, Z * z1, r - 0.11 * pitch, m, tint(c, 0.6), max(12, n), caps=True)
    tube(path, pitch * 0.321, m, c, 5, up=Z)


def screw(pos, r=0.0045, c=NICKEL, angle=None, material=STEELWORK):
    """Slotted pan head. The slot is a cut between two distinct raised lands."""
    with tr(pos, RZ(rr(-pi, pi) if angle is None else angle), scale=r):
        drum(1.11, -0.22, 0.045, GUM, OAKUM, 18)
        turn([(1, 0), (1, 0.19), (0.939, 0.333), (0.876, 0.396), (0.834, 0.416)], material, c, 20)
        drum(0.885, 0.151, 0.239, GUM, "221c17", 16)
        for t in (0, pi):
            with tr(O, RZ(t)):
                poly(arc2d(0, 0, 0.852, 0.852, 0.115, pi - 0.115, 11), 0.425, 0.19, material, c)


def stud(pos, r, c=GUN, *, long=False):
    """Washer, chamfered hex nut and exposed threaded end."""
    with tr(pos, scale=r):
        drum(1.205, -0.13, 0.061, GUM, OAKUM, 16)
        drum(1.165, 0.038, 0.203, STEELWORK, c, 20)
        hexhead(1, 0.194, 0.94, STEELWORK, c, rr(0, 1.04))
        if long:
            thread(0.515, 0.918, 1.273, 0.143, STEELWORK, NICKEL, 14)
            drum(0.49, 1.247, 1.29, STEELWORK, GUN, 16)
        else:
            drum(0.52, 0.922, 1.094, STEELWORK, tint(c, 0.8), 16, caps=True)


def rounded_loop(w, h, r, segments=5):
    """Counterclockwise closed contour and outward XY normals."""
    r = min(r, w * 0.499, h * 0.499)
    xy = []
    normals = []
    for k in range(4):
        t = np.linspace(k * pi / 2, (k + 1) * pi / 2, segments + 1)
        n = np.stack((np.cos(t), np.sin(t)), axis=1)
        x = (w / 2 - r) * (1 if k in (0, 3) else -1)
        y = (h / 2 - r) * (1 if k < 2 else -1)
        xy.append(n * r + [x, y])
        normals.append(n)
    return np.vstack(xy), np.vstack(normals)


def shell(p, size, r, lip, m, c, count=5):
    """Cast or pressed shell. Quarter-round corners and front/rear fillets."""
    w, h, d = size
    r = min(w * 0.499, h * 0.499, r)
    b = min(r * 0.96, lip, 0.49 * d)
    if b <= 0:
        raise ValueError("shell needs a positive edge radius")
    contour, normal = rounded_loop(w, h, r, count)
    inset = contour - normal * b
    with tr(p):
        poly(inset, d / 2, 0, m, c)
        with tr(O, RY(pi)):
            poly(inset, d / 2, 0, m, c)
        contour = np.concatenate([contour, contour[:1]])
        normal = np.concatenate([normal, normal[:1]])
        pts, ns = [], []
        for s in (-1, 1):
            for theta in np.linspace(-pi / 2, 0, 4) if s < 0 else np.linspace(0, pi / 2, 4):
                z = s * (d / 2 - b) + b * sin(theta)
                ring = contour - normal * b * (1 - cos(theta))
                pts.append(np.c_[ring, np.full(len(ring), z)])
                ns.append(np.c_[normal * cos(theta), np.full(len(ring), sin(theta))])
        grid(np.asarray(pts), m, c, n=np.asarray(ns))


def nameplate(p, w, h, top, letters, fontsize, ink=GRAPHITE, *, pitch=0.63):
    """Thin insulator under a pressed, screw-mounted engraved strip."""
    with tr(p):
        r = min(0.0045, h * 0.078)
        shell([0, 0, 0.00062], [w + 0.002, h + 0.002, 0.0016], r * 1.29, 0.0006, GUM, RUBBER, 3)
        shell([0, 0, 0.00246], [w, h, 0.00265], r, 0.00079, DIAL, top, 4)
        stamp([0, 0, 0.00401], letters, fontsize, ink, pitch)
        for side in (-1, 1):
            screw([side * (w * 0.5 - 2.27 * r), 0, 0.00379], r * 0.95)
