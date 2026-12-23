"""Deterministic, local wear on assembled props. Geometry is baked into the portable mesh.

The two authoring channels of dry industrial finishes normally become random phases
in Project.mesh. Only props with an explicit Stamp use them for stress and wear.
Other UV channels (including glass, plants, water, and labels) keep their meaning.
"""

from typing import Annotated, Literal

import numpy as np
from pydantic import Field

from . import geo
from .generators import finishes as mat
from .io import digest
from .spec import Name, Record

Level = Annotated[float, Field(ge=0, le=1, strict=True)]
Rest = Literal["bottom", "top", "left", "right", "front", "back"]
REST_ANGLES = {
    "bottom": (0, 0, 0),
    "top": (0, 0, 180),
    "left": (0, 0, 90),
    "right": (0, 0, -90),
    "front": (90, 0, 0),
    "back": (-90, 0, 0),
}


class Aging(Record):
    """Only supplied kits are weathered. Zero levels retain the authored, unmodified model."""

    wear: Level = 0.0
    damage: Level = 0.0
    seed: int | None = Field(None, ge=0, le=4294967295, strict=True)
    protect: list[Name] = Field(default_factory=list, max_length=512)


class Stamp(Aging):
    """Recipe resolved at build time. Do not weather a compiled prop again."""

    seed: int = Field(ge=0, le=4294967295, strict=True)
    rest_on: Rest | None = None

    def stream(self, key, index):
        return np.random.default_rng(int(digest("metal-fatigue-1", self.seed, key, index)[:16], 16))

    def hits(self, key):
        return self.damage if key not in self.protect else 0.0


def rest_matrix(side):
    from .motion import pose
    from .spec import Pose

    return pose(Pose(rot=REST_ANGLES[side]))[:3, :3].round() if side else np.eye(3)


COATED = (
    mat.ENAMEL,
    mat.CAST,
    mat.LIVERY,
    mat.FASCIA,
    mat.PRESSED,
    mat.PORCELAIN,
    mat.LACQUER,
    mat.CARPAINT,
)
BARE = (mat.STEELWORK, mat.ZINC, mat.BRIGHTWORK, mat.TINPLATE, mat.BRASS, mat.COPPER)
BRITTLE = (mat.CERAMIC, mat.CONCRETE, mat.MASONRY, mat.PAVER, mat.PLINTH)
SOFT = (mat.TEXTILE, mat.LEATHER, mat.GUM, mat.VULCANIZED, mat.PHENOLIC)
ELIGIBLE = (*COATED, *BARE, *BRITTLE, *SOFT, mat.HARDWOOD, mat.CARDSTOCK)


def register(v, channels, stamp):
    """Keep stains fixed in the *upright* frame, even if a finished model lies on its side."""
    hit = (channels[:, 1] > 0) & np.isin(v[:, 11], ELIGIBLE)
    local = v[:, :3].copy()
    if hit.any():
        phase = stamp.stream("grain", 0).uniform(-4, 4, 3)
        center = (local.min(axis=0).astype(float) + local.max(axis=0)) * 0.5
        local[hit] = (local[hit] - center) @ rest_matrix(stamp.rest_on) + phase
        # The shader reads a negative marker only on dry procedural materials.
        v[hit, 6] = np.clip(channels[hit, 0], 0, 1)
        v[hit, 7] = -2.0 - np.clip(channels[hit, 1], 0, 1)
    return local


def ramp(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def contact_stains(v, parts, frames, spans):
    """Local cross-component transfer around bracket feet, pins and rod ends."""
    from scipy.spatial import cKDTree

    small, large = [], []
    for key, matrices in frames.items():
        shape = parts[key].shape
        if not shape or shape.kind not in ("caster", "pull", "hinge"):
            continue
        is_wheel = shape.kind == "caster"
        sockets = shape.sockets()
        for name in ["mount"] if is_wheel else ["left", "right"]:
            marks = large if is_wheel else small
            marks.extend((matrix @ sockets[name])[:3, 3] for matrix in matrices)
    for pairs in spans.values():
        for a, b in pairs:
            small.extend((a, b))
    use = (v[:, 7] > 0) & np.isin(v[:, 11], (*COATED, *BARE))
    if not use.any():
        return
    p = v[use, :3]
    exposure = v[use, 6]
    for points, radius in [(small, 0.028), (large, 0.056)]:
        if points:
            distance, _ = cKDTree(points).query(p, distance_upper_bound=radius * 1.6)
            exposure = np.maximum(exposure, 0.79 * ramp(1.7 - distance / radius))
    v[use, 6] = exposure


def bell(x):
    return np.exp(-x * x)


def warp(v, offset):
    """Move a continuous sheet, including both faces. Transport normals by the cofactor.

    Differentiating this field at a point avoids averaging across hard corners and
    duplicated seams. Thin sheet thickness and deliberately split caps are preserved.
    """
    p = v[:, :3].astype(float)
    step = 0.00002
    delta = offset(p)
    axes = [e + (offset(p + step * e) - offset(p - step * e)) / (2 * step) for e in np.eye(3)]
    a, b, c = axes
    n = v[:, 3:6]
    transported = np.cross(b, c) * n[:, 0:1] + np.cross(c, a) * n[:, 1:2] + np.cross(a, b) * n[:, 2:3]
    v[:, :3] = p + delta
    v[:, 3:6] = geo.unit(transported)
    return np.linalg.norm(delta, axis=1)


def tray_field(shape, strength, rng):
    """Crush the rolled lip inwards. Spare the base, centre mounts and corner posts."""
    w, h, d = shape.size
    t = shape.gauge
    span = min(w, d)
    punch = min(0.52 * h, 0.15 * span, 0.50 * shape.inset)
    strikes = []
    for side in [1, -1]:
        centre = rng.uniform(0.115, 0.285) * w * rng.choice([-1, 1])
        half = rng.uniform(0.064, 0.112) * w
        energ = strength * rng.uniform(0.78, 1.0) * (1.0 if side > 0 else 0.78)
        strikes.append((side, centre, half, energ))
    x0, z0 = rng.uniform(-0.22, 0.22, 2) * [w, d]
    slope = rng.uniform(-0.55, 0.55)

    def offset(p):
        x, y, z = p.T
        dist = np.zeros_like(p)
        lip = ramp((y - 1.6 * t) / (h - 1.6 * t))
        for side, centre, half, energ in strikes:
            q = (x - centre) / half
            crease = np.exp(0.12 - np.sqrt((1.65 * q) ** 2 + 0.12**2))
            dent = (0.35 * bell(q) + 0.65 * crease) * bell((z - side * d * 0.5) / (0.18 * d))
            dent *= ramp((w * 0.5 - np.abs(x)) / (w * 0.16)) * ramp(np.abs(x) / (0.085 * w))
            dist[:, 2] -= side * lip * energ * punch * 1.12 * dent
            dist[:, 1] -= (
                lip * energ * min(0.49 * (h - 1.6 * t), punch) * dent * (0.9 + 0.10 * np.cos(6 * q))
            )
        # A shallow pressed-in crease, fading out before all four roller mounts.
        bed = ramp((w * 0.5 - np.abs(x)) / (w * 0.28)) * ramp((d * 0.5 - np.abs(z)) / (d * 0.28))
        bed *= bell((x - x0) / (0.265 * w)) * bell((z - z0 + slope * (x - x0)) / (0.072 * span))
        bed *= ramp(np.hypot(x, z) / (0.16 * span))
        bed *= ramp((w * 0.5 - np.abs(x) - shape.inset) / (0.10 * w))
        dist[:, 1] += strength * min(0.014, 0.19 * h, 0.026 * span) * bed
        return dist

    return offset


def cushion_field(shape, strength, rng):
    """A permanent seat impression with gathered vinyl. Keep the support plane fixed."""
    w, h, d = shape.size
    cx, cz = rng.uniform(-0.10, 0.10, 2) * [w, d]
    folds = rng.uniform([-0.39, -0.45, 0.017, 0.24], [0.39, 0.45, 0.042, 0.41], (6, 4))

    def offset(p):
        x, y, z = p.T
        delta = np.zeros_like(p)
        t = ramp(y / h)
        edge = ramp((w * 0.5 - np.abs(x)) / (w * 0.20)) * ramp((d * 0.5 - np.abs(z)) / (d * 0.19))
        u = (x - cx) / w
        v = (z - cz) / d
        compression = bell(u / 0.29) * bell(v / 0.33)
        wrinkles = np.zeros_like(u)
        for root, slant, width, length in folds:
            line = (x / w - root + (z / d - 0.45) * slant + 0.17 * (z / d - 0.31) ** 2) / width
            wrinkles += (bell(line) - 0.23 * bell(line * 0.39)) * bell((z / d - 0.44) / length)
        delta[:, 1] = -h * strength * t * edge * (0.27 * compression + 0.048 * wrinkles + 0.025)
        delta[:, 2] = (
            -min(0.006, 0.046 * h)
            * strength
            * t
            * wrinkles
            * bell((z / d - 0.46) / 0.11)
            * ramp((w * 0.5 - np.abs(x)) / (w * 0.1))
        )
        return delta

    return offset


def rim_field(shape, strength, rng):
    """Short impact on the outer rolled return, clear of the aperture seats and centre band."""
    r, h = shape.radius, shape.depth
    angle = rng.uniform(0, 2 * np.pi)
    width = rng.uniform(0.18, 0.32)
    reach = min(0.42 * h, 0.70 * (r - shape.pitch_radius - shape.hole_radius - 2 * shape.edge))

    def offset(p):
        x, y, z = p.T
        radius = np.hypot(x, y)
        d = 2 * np.sin(0.5 * (np.arctan2(y, x) - angle))
        t = ramp((z / h - 0.12) / 0.38) * ramp((radius - r + reach + shape.edge) / (reach + shape.edge))
        dent = strength * reach * t * bell(d / width)
        scale = -0.81 * dent / np.maximum(radius, 1e-6)
        return np.column_stack((x * scale, y * scale, -0.45 * dent))

    return offset


def bezel_field(shape, strength, rng):
    """A spring ring that has come away from its seat between two screws."""
    theta = (rng.integers(0, 4) + 0.5) * np.pi / 2
    r = shape.radius

    def offset(p):
        x, y, z = p.T
        t = np.cos(np.arctan2(y, x) - theta)
        flex = ramp((t - 0.725) / 0.275)
        return np.column_stack((np.zeros(len(p)), np.zeros(len(p)), strength * 0.225 * r * flex))

    return offset


def handle_field(shape, strength, rng):
    reach, span = shape.reach, shape.span
    direction = rng.choice([-1, 1])

    def offset(p):
        x, _, z = p.T
        t = ramp((z / reach - 0.28) / 0.72) * bell((x / span - direction * 0.19) / 0.115)
        t *= ramp((0.36 - np.abs(x) / span) / 0.12) * ramp(np.abs(x) / (0.095 * span))
        delta = np.zeros_like(p)
        length = min(0.17 * reach, 0.036 * span)
        delta[:, 1] = strength * 0.48 * length * t * direction
        delta[:, 2] = -strength * length * t
        return delta

    return offset


def bowed_link(a, b, r, damage, rng):
    """A kink in a slender stay. End collars and tangent directions remain seated."""
    axis = b - a
    length = np.linalg.norm(axis)
    axis = axis / length
    t = np.linspace(0, 1, 29)
    normal = geo.unit(np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))]))
    angle = rng.uniform(0, 2 * np.pi)
    side = normal * np.cos(angle) + np.cross(axis, normal) * np.sin(angle)
    at = rng.uniform(0.36, 0.65)
    kink = np.exp(0.15 - np.sqrt(((t - at) / 0.175) ** 2 + 0.15**2))
    bounds = ramp((np.minimum(t, 1.0 - t) - 0.10) / 0.22)
    offset = damage * min(length * 0.083, 4.0 * r) * bounds * (0.49 * kink + 0.51 * np.sin(np.pi * t))
    return a + t[:, None] * (b - a) + offset[:, None] * side


def fracture(v, f, damage, rng):
    """Clip one convex blank. Split crossed faces, then close the cut with a recessed core."""
    p = v[:, :3].astype(float)
    span = np.ptp(p, axis=0)
    if span.min() < 0.002 or damage < 0.08:
        return v, f
    thickness, short, long = np.argsort(span)
    reach = np.empty(3)
    reach[short] = damage * 0.19 * span[short]
    timber = v[0, 11] == mat.HARDWOOD
    # A wooden edge splits along the plank. Masonry breaks more locally.
    reach[long] = (
        min(0.38 * span[long], reach[short] * rng.uniform(1.9, 3.8))
        if timber
        else reach[short] * rng.uniform(0.72, 1.48)
    )
    reach[thickness] = min(0.91 * span[thickness], reach[short] * 0.6)
    normal = geo.unit(rng.choice([-1.0, 1.0], 3) / reach)
    distance = p @ normal
    cut = distance.max() - abs(normal[short]) * reach[short]
    d = distance - cut
    keep = d <= 0
    inside = keep[f].sum(axis=1)
    # Share new vertices along edges of each sheet. Do not weld hard normals.
    extra, faces, edges = [], [], {}
    for tri in f[(inside == 1) | (inside == 2)]:
        loop = []
        for i, j in zip(tri, np.roll(tri, -1)):
            if keep[i]:
                loop.append(i)
            if keep[i] == keep[j]:
                continue
            edge = tuple(sorted((int(i), int(j))))
            if edge not in edges:
                q = v[i].astype(float) + (v[j].astype(float) - v[i]) * (d[i] / (d[i] - d[j]))
                q[3:6] = geo.unit(q[3:6])
                edges[edge] = len(v) + len(extra)
                extra.append(q)
            loop.append(edges[edge])
        for k in range(1, len(loop) - 1):
            faces.append((loop[0], loop[k], loop[k + 1]))
    if len(extra) < 3:
        return v, f
    rim = np.asarray(extra)
    _, indices = np.unique(np.round(rim[:, :3], 7), axis=0, return_index=True)
    rim = rim[indices]
    if len(rim) < 3:
        return v, f
    middle = rim[:, :3].mean(axis=0)
    plane = (rim[:, :3] - middle) @ geo.basis(normal)[:, 1:]
    rim = rim[np.argsort(np.arctan2(plane[:, 1], plane[:, 0]))]
    middle -= normal * min(0.0019, 0.11 * reach.min())
    # Duplicate cap vertices to give the exposed core a hard break and a new material.
    facets = np.stack((rim, np.roll(rim, -1, axis=0), rim.copy()), axis=1)
    facets[:, 2, :3] = middle
    a, b, c = facets[:, :, :3].transpose(1, 0, 2)
    facets[:, :, 3:6] = geo.unit(np.cross(b - a, c - a))[:, None, :]
    core = {mat.CERAMIC: "b58768", mat.HARDWOOD: "bc915f"}.get(v[0, 11], "9b8b73")
    facets[:, :, 8:11] = geo.rgb(core) * rng.uniform(0.83, 1.06, (len(rim), 1, 1))
    facets[:, :, 11] = mat.HARDWOOD if timber else mat.MASONRY
    cap = np.arange(3 * len(rim)).reshape(-1, 3) + len(v) + len(extra)
    verts = np.vstack((v, extra, facets.reshape(-1, 12)))
    used, remap = np.unique(np.vstack((f[inside == 3], faces, cap)), return_inverse=True)
    return verts[used].astype(np.float32), remap.reshape(-1, 3).astype(np.int32)


def local_wear(v, shape, shift, amount):
    """Bake the broad colour and rough contact masks. Film resolves individual pits."""
    use = np.isin(v[:, 11], ELIGIBLE)
    v[use, 6:8] = 0
    if not amount or not use.any():
        return
    p = v[:, :3]
    x, y, z = p.T
    stress = np.clip(shift / 0.018, 0, 1) * 0.84
    kind = shape.kind if shape else "link"
    if kind == "tray":
        w, h, d = shape.size
        rim = ramp((y / h - 0.68) / 0.31)
        # Deposition near the inside rolled foot and on the rim.
        wall = np.minimum(w * 0.5 - np.abs(x), d * 0.5 - np.abs(z))
        stress = np.maximum(stress, 0.79 * rim + 0.26 * bell((wall - 0.007) / 0.009) * (1 - rim))
    elif kind == "cushion":
        w, h, d = shape.size
        seam = np.minimum(w * 0.5 - np.abs(x), d * 0.5 - np.abs(z))
        stress = np.maximum(stress, 0.42 * ramp(1 - seam / 0.009))
    elif kind == "flange":
        # The end faces are spanned by long triangles. Restrict deposits to
        # the returns instead of interpolating across the whole aperture cap.
        stress = np.maximum(stress, 0.51 * ramp((1 - np.abs(v[:, 5])) * 1.6))
        if shift.any():
            for center in shape.centers():
                dist = np.abs(np.hypot(x - center[0], y - center[1]) - shape.hole_radius)
                stress = np.maximum(stress, 0.45 * bell(dist / max(0.005, shape.edge * 1.67)))
    elif kind in ("pull", "handwheel", "caster", "hinge", "ring"):
        stress = np.maximum(stress, 0.20)
    # Colour here feeds diffuse transport, rough reflections and the offline viewer.
    # The film pass uses the same mask for primer, rust, scuffing and relief.
    grade = np.clip(stress, 0.0, 1.0)
    paint = use & np.isin(v[:, 11], COATED)
    iron = use & np.isin(v[:, 11], BARE)
    v[use, 8:11] *= 1.0 - amount * (0.055 + 0.16 * grade[use, None])
    v[paint, 8:11] += amount * (0.045 - 0.04 * grade[paint, None])
    v[iron, 8:11] *= 1.0 - 0.25 * amount
    v[use, 6] = grade[use]
    v[use, 7] = amount


def dressed(template, stamp, key, index, shape, *, loose=False):
    """Work on one copy in part space. Each instance has its own reproducible impacts."""
    v, f = template
    v = v.copy()
    active = key not in stamp.protect
    damage = stamp.hits(key)
    rng = stamp.stream(key, index)
    field = None
    kind = shape.kind if shape else "link"
    if damage:
        if (
            kind in ("box", "panel")
            and v[0, 11] in (*BRITTLE, mat.HARDWOOD)
            and not getattr(shape, "holes", None)
        ):
            if index == 0 or rng.random() < damage * 0.34:
                v, f = fracture(v, f, damage, rng)
        elif kind == "ring" and loose:
            field = bezel_field(shape, damage, rng)
        elif kind in ("tray", "cushion", "flange", "pull"):
            field = dict(tray=tray_field, cushion=cushion_field, flange=rim_field, pull=handle_field)[kind](
                shape, damage, rng
            )
    shift = warp(v, field) if field else np.zeros(len(v))
    local_wear(v, shape, shift, stamp.wear if active else 0)
    return v, f
