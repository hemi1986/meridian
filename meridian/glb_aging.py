"""Wear and small, permanent impacts for rigid glTF props.

All effects use object metres *after* axes and unit conversion. Keep each
author's UV seams, material ids, linear coverage and PBR textures intact.
"""

import re
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from . import geo
from .aging import Aging, ramp, warp
from .generators import finishes as mat
from .glb import FIRST
from .io import digest
from .spec import Name

Surface = Literal[
    "auto",
    "painted-metal",
    "steel",
    "zinc",
    "copper",
    "wood",
    "stone",
    "plastic",
    "leather",
    "fabric",
    "paper",
    "rubber",
]
# DIAL is a sentinel for evaluation of the actual metallic-roughness channel
# in the fragment shader. These ids never replace glTF texture-array indices.
FINISH = {
    "auto": mat.DIAL,
    "painted-metal": mat.ENAMEL,
    "steel": mat.STEELWORK,
    "zinc": mat.ZINC,
    "copper": mat.COPPER,
    "wood": mat.HARDWOOD,
    "stone": mat.MASONRY,
    "plastic": mat.PHENOLIC,
    "leather": mat.LEATHER,
    "fabric": mat.TEXTILE,
    "rubber": mat.GUM,
    "paper": mat.CARDSTOCK,
}


class ImportAging(Aging):
    """Slot mN is glTF material N in this file, independent of other scene objects."""

    surfaces: dict[Name, Surface] = Field(default_factory=dict, max_length=128)

    @model_validator(mode="after")
    def check_slots(self):
        for key in [*self.protect, *self.surfaces]:
            if not re.fullmatch(r"m(0|[1-9][0-9]{0,2})", key) or int(key[1:]) >= 128:
                raise ValueError(f"{key}: use GLB slots m0 to m127 from study")
        if set(self.protect).intersection(self.surfaces):
            raise ValueError("a protected GLB slot cannot have a surface override")
        return self

    @property
    def enabled(self):
        return bool(self.wear or self.damage)

    def rng(self, purpose):
        return np.random.default_rng(int(digest("glb-impact-1", self.seed or 0, purpose)[:16], 16))


# Use names only as hints. In particular a painted steel shell often has
# metallicFactor=0, whereas metallicFactor=1 is just the default on a mixed ORM.
HINTS = (
    (
        "protected",
        r"\b(glass|glas|lens|mirror|spiegel|display|led\b|bulb|neon|screen|decal|label|sticker|skin|eye|hair|lashes|teeth|water|wasser)\w*",
    ),
    (
        "painted-metal",
        r"\b(enamel|emaille|carpaint|lackiert|painted[ _-]?(metal|steel)|paint[ _-]?metal)\w*",
    ),
    ("zinc", r"\b(zinc|zink|galvani|alumin|alumi|verzinkt|inox|stainless|edelstahl|chrome|chrom)\w*"),
    ("copper", r"\b(copper|bronze|brass|messing|kupfer)\w*"),
    ("steel", r"\b(steel|iron|metal\b|stahl|eisen|rost|rust)\w*"),
    ("wood", r"\b(wood|timber|holz|plywood|oak|pine|parquet|birch|walnut)\w*"),
    ("stone", r"\b(ceramic|concrete|tile|stone|marble|plaster|porcelain|beton|stein|fliese|keramik)\w*"),
    ("fabric", r"\b(textile|fabric|linen|canvas|cloth|cotton|velvet|stoff)\w*"),
    ("leather", r"\b(leather|leder)\w*"),
    ("rubber", r"\b(rubber|gummi|tyre|tire)\w*"),
    ("paper", r"\b(cardboard|printed board|paper|papier|carton|pappe)\w*"),
    ("plastic", r"\b(plastic|polymer|resin|kunststoff|vinyl)\w*"),
)


def slot_report(model, policy=None):
    """Return only slots used by primitives in the active scene."""
    policy = policy or ImportAging()
    if model.skin is not None:
        raise ValueError("GLB aging needs a rigid mesh, not an actor")
    slots = {}
    for i in sorted({part[-1] for part in model.parts}):
        key = f"m{i}"
        m = model.materials[i]
        raw = {} if i == model._default else model.data["materials"][i]
        name = str(raw.get("name", ""))[:128]
        words = re.sub(r"([a-z])([A-Z])", r"\1 \2", name).replace("_", " ").lower()
        locked = m.masked or m.translucency or m.scatter or np.any(m.hot * m.strength > 0)
        if key in policy.protect:
            kind, why = "protected", "protect"
        elif locked:
            if key in policy.surfaces:
                raise ValueError(f"{key}: masked, transmitting or luminous GLB slots are protected")
            kind, why = "protected", "optical"
        elif key in policy.surfaces:
            kind, why = policy.surfaces[key], "override"
        else:
            hint = next((role for role, pattern in HINTS if re.search(pattern, words)), None)
            if hint:
                kind, why = hint, "name"
            elif "mr" in m.maps:
                kind, why = "auto", "metallic_map"
            elif m.metal >= 0.55 and "metallicFactor" in raw.get("pbrMetallicRoughness", {}):
                kind, why = "steel", "metallic_factor"
            else:
                kind, why = "plastic", "neutral"
        slots[key] = dict(name=name, surface=kind, reason=why)
    missing = (set(policy.protect) | set(policy.surfaces)) - slots.keys()
    if missing:
        raise ValueError(f"unknown GLB material slots {sorted(missing)}, available {sorted(slots)}")
    return slots


def strikes(p, kind, free, rng, strength):
    """Choose exposed points on the actual mesh, biased towards upper edges."""
    if not strength or not free.any():
        return []
    # Even a quad with only two free corners can be struck. Measure it with
    # the whole active surface, including its seams with locked materials.
    body = p[kind != 0]
    lo, hi = body.min(0).astype(float), body.max(0).astype(float)
    indices = np.flatnonzero(free)
    sample = p[indices]
    span = hi - lo
    length = max(span)
    if length < 1.0e-5:
        return []
    # The minor axes distinguish thin rails from compact bodies. Never make
    # a building-sized dent when a whole room is imported as one prop.
    scale = min(0.31, np.clip(0.232 * np.median(span), 0.072 * length, 0.17 * length))
    scores = (sample - (lo + hi) * 0.5) / np.maximum(span, 0.24 * length)
    angle = rng.uniform(-np.pi, np.pi)
    hits = []
    for i in range(1 + int(strength > 0.36) + int(strength > 0.75)):
        a = angle + i * 2.4 + rng.uniform(-0.25, 0.25)
        radial = np.array([np.sin(a), rng.uniform(0.17, 0.57), np.cos(a)])
        support = scores @ radial
        # Avoid selecting the identical extreme vertex of a box for every seed.
        choices = np.flatnonzero(support >= support.max() - 0.046)
        index = indices[rng.choice(choices)]
        center = p[index].astype(float)
        finish = kind[index]
        radius = scale * rng.uniform(0.82, 1.21)
        if any(np.linalg.norm(center - hit[0]) < 1.6 * radius for hit in hits):
            continue
        axis = geo.unit((center - (lo + hi) * 0.5) * [1.0, 0.0, 1.0])
        if np.linalg.norm(axis) < 0.99:
            axis = geo.unit(radial * [1.0, 0.0, 1.0])
        tangent = np.cross(axis, [0.0, 1.0, 0.0])
        size = strength * (0.36 if i == 0 else 0.222) * radius
        push = -size * axis
        push[1] = -min(0.65 * size, 0.19 * span[1])
        # A dent moves both sides of the sheet together. Use the material
        # at the strike origin to choose one field across all material seams.
        if finish == mat.CARDSTOCK:
            push *= 0.44
            push[1] = min(0.46 * size, 0.19 * span[1])
        elif finish in (mat.MASONRY, mat.HARDWOOD):
            push *= 0.58
        elif finish in (mat.TEXTILE, mat.LEATHER, mat.GUM):
            push[[0, 2]] *= 0.64
            push[1] = -min(0.97 * size, 0.21 * span[1])
        hits.append((center, radius, tangent, push, finish))
    return hits


def refine(v, f, aux, free, hits):
    """Split long edges near an impact. Marking by edge, rather than face,
    keeps both sides of UV seams conforming. Locked corners never move.
    """
    budget = min(len(f) + 72_000, 2_000_000)
    initial = len(v)
    for _ in range(6):
        if not hits or len(f) >= min(budget, 155_000) or len(v) >= 2_000_000:
            break
        edges, back = np.unique(
            np.sort(f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1), axis=0, return_inverse=True
        )
        a, b = edges.T
        mid = (v[a, :3] + v[b, :3]) * 0.5
        length = np.linalg.norm(v[a, :3] - v[b, :3], axis=1)
        use = np.zeros(len(edges), bool)
        for center, radius, *_ in hits:
            use |= (length > 0.32 * radius) & (
                np.linalg.norm(mid - center, axis=1) < radius * 1.68 + 0.505 * length
            )
        use &= free[a] | free[b]
        count = np.count_nonzero(use)
        if not count or len(v) + count > min(initial + 48_000, 2_000_000):
            break
        ids = np.full(len(edges), -1, np.int32)
        ids[use] = np.arange(len(v), len(v) + count)
        cut = ids[back.reshape(-1, 3)]
        if len(f) + np.count_nonzero(cut >= 0) > budget:
            break
        left, right = a[use], b[use]
        new = (v[left] + v[right]) * 0.5
        normals = new[:, 3:6]
        zero = np.linalg.norm(normals, axis=1) < 1.0e-7
        normals[zero] = v[left[zero], 3:6]
        new[:, 3:6] = geo.unit(normals)
        v = np.vstack([v, new])
        free = np.concatenate([free, np.ones(count, dtype=bool)])
        if aux is not None:
            aux = np.vstack([aux, (aux[left] + aux[right]) * 0.5])
        # Cyclic permutations preserve the authored winding. For two split
        # edges choose the shorter remaining diagonal of the quadrilateral.
        cuts = (cut >= 0).sum(axis=1)
        out = [f[cuts == 0]]
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            mask = (cuts == 1) & (cut[:, k] >= 0)
            x, y, z = f[mask][:, [k, i, j]].T
            u = cut[mask, k]
            out.extend((np.column_stack([x, u, z]), np.column_stack([u, y, z])))
            mask = (cuts == 2) & (cut[:, j] < 0)
            x, y, z = f[mask][:, [k, i, j]].T
            u, w = cut[mask][:, [k, i]].T
            out.append(np.column_stack([u, y, w]))
            first = np.linalg.norm(v[x, :3] - v[w, :3], axis=1) < np.linalg.norm(
                v[u, :3] - v[z, :3], axis=1
            )
            out.extend(
                (
                    np.column_stack([x, u, np.where(first, w, z)]),
                    np.column_stack([np.where(first, x, u), w, z]),
                )
            )
            mask = cuts == 3
            out.append(np.column_stack([f[mask, k], cut[mask, k], cut[mask, j]]))
        out.append(cut[cuts == 3])
        f = np.ascontiguousarray(np.vstack(out), np.int32)
    return v, f, aux, free


def bend(v, free, hits, anchors):
    """A continuous metric displacement across both faces of thin sheet.
    Preserve the authored floor contact and fade impacts around protected parts.
    """
    p = v[:, :3]
    bottom = float(p[:, 1].min())
    height = float(p[:, 1].max()) - bottom
    shift = np.zeros(len(p), np.float32)
    for center, radius, tangent, push, finish in hits:
        foot = min(0.44 * height, 0.84 * radius)

        def field(points):
            d = (points - center) / radius
            radial = np.sum(d * d, axis=1)
            along = d @ tangent
            if finish in (mat.TEXTILE, mat.LEATHER, mat.GUM):
                pressure = np.exp(-1.05 * radial)
            elif finish in (mat.MASONRY, mat.HARDWOOD):
                # Flatten a corner and taper it into an angular facet.
                notch = np.maximum(np.abs(along) * 1.78, np.sqrt(np.maximum(0.0, radial - along**2)))
                pressure = np.maximum(0.0, 1.0 - notch)
            elif finish == mat.CARDSTOCK:
                pressure = np.exp(-radial) * ramp(1.0 - np.abs(along + 0.58 * d[:, 1]))
            else:
                crease = np.exp(-3.9 * along**2)
                pressure = np.exp(-1.41 * radial) * (0.53 + 0.47 * crease)
            pressure *= ramp((3.24 - radial) * 0.8)
            # Ease into the support plane, leaving an actual planar sheet free
            # to deform in its own plane.
            if foot > 1.0e-8:
                pressure *= ramp((points[:, 1] - bottom) / foot)
            if anchors is not None:
                distance, _ = anchors.query(points, distance_upper_bound=radius)
                pressure *= ramp(distance / (radius * 0.82))
            return pressure[:, None] * push

        for start in range(0, len(p), 32768):
            points = p[start : start + 32768]
            relevant = free[start : start + 32768] & (
                np.sum((points - center) ** 2, axis=1) < (1.81 * radius) ** 2
            )
            if not relevant.any():
                continue
            ids = start + np.flatnonzero(relevant)
            patch = v[ids]
            shift[ids] += warp(patch, field) / radius
            v[ids] = patch
    return shift


def limit_foldover(v, f, before, shift):
    """Keep long, thin triangles from flipping at the edge of a dent.

    The signed area along the original normal is quadratic in the strength
    of the displacement. Bound its negative terms with one common multiplier
    so coincident seams stay joined even on badly tessellated imports.
    """
    limit = 1.0
    for start in range(0, len(f), 65536):
        tri = f[start : start + 65536]
        tri = tri[np.any(shift[tri] > 0, axis=1)]
        if not len(tri):
            continue
        x, y, z = before[tri, :3].astype(float).transpose(1, 0, 2)
        a, b = y - x, z - x
        x, y, z = v[tri, :3].astype(float).transpose(1, 0, 2)
        da, db = (y - x) - a, (z - x) - b
        axis = np.cross(a, b)
        normal = axis / np.maximum(np.sum(axis * axis, axis=1, keepdims=True), 1.0e-36)
        linear = np.sum(normal * (np.cross(da, b) + np.cross(a, db)), axis=1)
        quadratic = np.sum(normal * np.cross(da, db), axis=1)
        loss = (-np.minimum(linear, 0) - np.minimum(quadratic, 0)).max()
        if loss > 0.92:
            limit = min(limit, float(0.92 / loss))
    if limit < 1.0:
        moved = shift > 0
        v[moved, :6] = before[moved] + limit * (v[moved, :6] - before[moved])
        v[moved, 3:6] = geo.unit(v[moved, 3:6])
        shift *= limit
    return limit


def edge_stress(v, f, scale):
    """Estimate sharp splits as well as rolled edges with smooth normals."""
    p, n = v[:, :3], v[:, 3:6]
    stress = np.zeros(len(v), np.float32)
    if len(v) <= 360_000:
        _, ids, counts = np.unique(p, axis=0, return_inverse=True, return_counts=True)
        ids = ids.ravel()
        total = np.column_stack([np.bincount(ids, weights=x) for x in n.T])
        stress[:] = np.clip((1 - np.linalg.norm(total, axis=1) / counts)[ids] * 1.47, 0, 0.49)
    for start in range(0, len(f), 65536):
        tri = f[start : start + 65536]
        a, b = tri.ravel(), tri[:, [1, 2, 0]].ravel()
        angle = np.linalg.norm(n[a] - n[b], axis=1)
        run = np.linalg.norm(p[a] - p[b], axis=1)
        bend = np.minimum(0.66, angle * 0.056 * scale / np.maximum(run, 0.0008 * scale))
        np.maximum.at(stress, a, bend)
        np.maximum.at(stress, b, bend)
    return stress


def dress(model, v, f, policy):
    """Return the render geometry, its optional auxiliary lanes and an audit."""
    slots = slot_report(model, policy)
    aux = model.auxiliary
    offset = FIRST + model.offset
    codes = np.zeros(len(model.materials), np.int32)
    for key, row in slots.items():
        codes[int(key[1:])] = FINISH.get(row["surface"], 0)
    kind = codes[v[:, 11].astype(np.int32) - offset]
    active = kind != 0
    report = dict(**policy.model_dump(), slots=slots, source_triangles=len(f), max_shift_m=0.0, impacts=0)
    if not active.any() or not policy.enabled:
        return v, f, aux, None, report
    v = v.copy()
    free = active.copy()
    anchors = None
    if policy.damage and not active.all():
        from scipy.spatial import cKDTree

        anchors = cKDTree(v[~active, :3])
        # Coincident vertices split by material assignment must stay coincident.
        tolerance = max(1.0e-9, 1.0e-7 * np.ptp(v[:, :3], axis=0).max())
        free &= anchors.query(v[:, :3], distance_upper_bound=tolerance)[0] > tolerance
    hits = strikes(v[:, :3], kind, free, policy.rng("impact"), policy.damage)
    v, f, aux, free = refine(v, f, aux, free, hits)
    before = v[:, :6].copy() if hits else v[:, :6]
    original = before[:, :3]
    shift = bend(v, free, hits, anchors)
    if hits:
        report["strength_scale"] = limit_foldover(v, f, before, shift)
        report["max_shift_m"] = float(np.linalg.norm(v[:, :3] - original, axis=1).max())
        report["impacts"] = len(hits)
    stream = None
    if policy.wear:
        kind = codes[v[:, 11].astype(np.int32) - offset]
        active = kind != 0
        scale = np.clip(np.ptp(original, axis=0).max(), 0.03, 1.0)
        stress = np.clip(edge_stress(v, f, scale) + shift * 2.15, 0, 1)
        # Feed broad deposits to secondary light transport. The actual texture
        # and metallic response are still sampled in the film pass.
        v[active, 8:11] *= 1 - policy.wear * (0.044 + 0.163 * stress[active, None])
        stream = np.zeros((len(v), 4), np.float32)
        center = (original.max(0).astype(float) + original.min(0)) * 0.5
        stream[active, :3] = original[active] - center + policy.rng("finish").uniform(-3.0, 3.0, 3)
        # One float32-exact integer per vertex. Decode before interpolation.
        # 6 bits for the finish, 9 each for exposure and wear. Zero is protected.
        tag = (kind[active] - mat.START + 1) * 512 + max(1, round(policy.wear * 511))
        stream[active, 3] = tag * 512 + np.rint(stress[active] * 511).astype(np.int32)
    return v, f, aux, stream, report


def inspect(model, params, policy):
    """Use the exact compile path for placement bounds and the sourcing budget."""
    from .glb import build

    v, f = geo.build(build, 0, model=model, **params)
    v, f, _, _, report = dress(model, v, f, policy)
    return v[:, :3].min(0).astype(float), v[:, :3].max(0).astype(float), len(v), len(f), report


def stream_for_draw(project, owner, layout=None):
    """Assemble local material coordinates in expanded or instanced vertex order."""
    if owner != "@world":
        mesh = project.draws[owner]
        return mesh.import_wear if mesh.import_wear is not None else np.zeros((len(mesh.v), 4), "f")
    if layout is not None:
        names = [part.owner for part in layout.parts]
        size = layout.vertices
    else:
        names = [o.id for o in project.rig.order if project.rig.static[o.id]]
        size = len(project.draws[owner].v)
    stream = np.zeros((size, 4), np.float32)
    start = 0
    for name in names:
        mesh = project.nodes[name]
        if mesh.import_wear is not None:
            stream[start : start + len(mesh.v)] = mesh.import_wear
        start += len(mesh.v)
    if start != size:
        raise ValueError("inconsistent GLB aging stream")
    return stream
