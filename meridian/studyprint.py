"""Colour, cutouts and printed marks in the CPU design previews.

The ray-tracing BVH deliberately excludes non-occluding ink. Test those small
triangles separately for the primary ray. Reuse the film UVs and atlases.
"""

from functools import lru_cache

import numpy as np

from .bvh import build_bvh
from .generators import hardware
from .glb import FIRST
from .scout import intersect


def sample(image, uv, wrap=(1, 1)):
    """Bilinear samples at normalized UVs, matching GL texel centres and glTF wraps."""

    def axis(v, size, mode):
        if mode == 0:
            v = v % 1
        elif mode == 1:
            v = np.clip(v, 0, 1)
        else:
            v = 1 - np.abs(v % 2 - 1)
        x = v * size - 0.5
        a = np.floor(x).astype(np.int32)
        f = (x - a)[:, None]
        if mode == 0:
            return a % size, (a + 1) % size, f
        return np.maximum(a, 0), np.minimum(a + 1, size - 1), f

    if image.ndim == 2:
        image = image[:, :, None]
    x0, x1, fx = axis(uv[:, 0], image.shape[1], wrap[0])
    y0, y1, fy = axis(uv[:, 1], image.shape[0], wrap[1])
    top = image[y0, x0] * (1 - fx) + image[y0, x1] * fx
    bottom = image[y1, x0] * (1 - fx) + image[y1, x1] * fx
    return (top * (1 - fy) + bottom * fy) / 255.0


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def interpolate(info, faces, attributes):
    tri, u, v = info.T
    weights = np.column_stack((1 - u - v, u, v))
    return np.einsum("ij,ijk->ik", weights, attributes[faces[tri.astype(int)]])


class Markings:
    def __init__(self, mesh, marks):
        self.v = mesh.v
        points = self.v[marks, :3]
        lo = points.min(axis=1) - 0.000045
        hi = points.max(axis=1) + 0.000045
        points[:, 1:] -= points[:, :1]
        self.nodes, order = build_bvh(lo, hi)
        self.faces = marks[order]
        self.tris = np.zeros((len(order), 3, 4), dtype=np.float32)
        self.tris[:, :, :3] = points[order]
        kinds = self.v[marks[:, 0], 11]
        if hardware.INK in kinds:
            from .textures import type_atlas

            self.glyph = np.asarray(type_atlas())
        if hardware.LABEL in kinds:
            from .placards import atlas

            self.label = np.asarray(atlas())

    def paint(self, origins, rays, depth, base):
        info = np.full((len(rays), 3), -1.0)
        at, _ = intersect(origins, np.ascontiguousarray(rays), self.nodes, self.tris, info)
        # Limit the coplanar bias so signs cannot show through nearer parts.
        hits = np.flatnonzero((at < 1600) & (at <= depth + 0.000025))
        if not len(hits):
            return
        attrs = interpolate(info[hits], self.faces, self.v[:, 6:])
        uv = attrs[:, :2]
        tint = np.clip(attrs[:, 2:5], 0, 1) ** 2.2
        ink = np.rint(attrs[:, 5]) == hardware.INK
        if ink.any():
            coverage = sample(self.glyph, uv[ink])
            # Soften the film's .41 cut at low contact-sheet resolutions.
            weight = np.clip((coverage - 0.27) / 0.28, 0, 1)
            where = hits[ink]
            base[where] = base[where] * (1.0 - weight) + tint[ink] * weight
        if (~ink).any():
            base[hits[~ink]] = tint[~ink] * sample(self.label, uv[~ink]) ** 2.2


def trace_cutouts(origin, rays, nodes, tris, imported, info=None):
    rays = np.ascontiguousarray(rays)
    if imported is None or imported.cutouts is None:
        return intersect(origin, rays, nodes, tris, info)
    if info is None:
        info = np.full((len(rays), 3), -1.0)
    depth, normal = intersect(origin, rays, nodes, tris, info)
    # A hole reveals the next actual surface. Accumulate distance from the
    # original eye so fog, shadow ranges and depth comparisons still agree.
    pending = imported.holes(info)
    while len(pending):
        eye = origin if len(origin) == 1 else origin[pending]
        start = eye + rays[pending] * depth[pending, None]
        extra = np.full((len(pending), 3), -1.0)
        step, n = intersect(start, rays[pending], nodes, tris, extra)
        depth[pending] += step
        normal[pending] = n
        info[pending] = extra
        pending = pending[imported.holes(extra)]
    return depth, normal


class Imported:
    """Bounded, per-scene CPU sampler for rigid self-contained GLBs."""

    def __init__(self, mesh, faces, materials):
        self.faces = faces
        self.v = mesh.v
        self.extra = mesh.auxiliary
        self.materials = materials
        self.cutouts = None
        if any(m.masked for m in materials):
            self.cutouts = np.full(len(faces), -1, np.int16)
            kinds = mesh.v[faces[:, 0], 11]
            for k, material in enumerate(materials):
                if material.masked:
                    self.cutouts[kinds == k + FIRST] = k

        @lru_cache(maxsize=8)
        def texture(k, channel):
            material = materials[k]
            index = material.maps["base" if channel == "coverage" else channel]
            n = min(1024, max(material.model.image_sizes[index]))
            if channel == "coverage":
                return material.coverage(n)
            return material.model.image(index, n)

        self.texture = texture

    def apply(self, kind, uv, base):
        selected = (kind >= FIRST) & (kind < FIRST + len(self.materials))
        for value in np.unique(kind[selected]):
            k = int(value) - FIRST
            material = self.materials[k]
            if "base" in material.maps:
                ids = kind == value
                base[ids] *= linear(sample(self.texture(k, "base"), uv[ids], material.wrap))

    def holes(self, info):
        """Return ray indices whose first hit is below the alpha cutoff."""
        tri = info[:, 0].astype(int)
        slots = np.where(tri >= 0, self.cutouts[tri], -1)
        holes = np.zeros(len(tri), bool)
        for k in np.unique(slots[slots >= 0]):
            material = self.materials[k]
            idx = np.flatnonzero(slots == k)
            if self.extra is None:
                alpha = np.full(len(idx), material.opacity)
            else:
                alpha = interpolate(info[idx], self.faces, self.extra)[:, 2]
            if "base" in material.maps:
                uv = interpolate(info[idx], self.faces, self.v[:, 6:8])
                alpha *= sample(self.texture(k, "coverage"), uv, material.wrap)[:, 0]
            holes[idx] = alpha < material.cutoff
        return np.flatnonzero(holes)
