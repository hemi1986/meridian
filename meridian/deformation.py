"""Refit an actor's stackless BVH in its original triangle order at any shutter time."""

import numpy as np
from numba import njit


@njit(cache=True)
def refit(vertices, faces, nodes, triangles, node_base, face_base):
    # Indices may be global (rendering) or local (camera scouting and clearance).
    # Children follow each parent in depth-first order, so reverse order is bottom-up.
    for i in range(len(nodes) - 1, -1, -1):
        after = int(nodes[i, 7])
        if after > 0:
            left = i + 1
            right = int(nodes[left, 7]) - node_base if nodes[left, 7] > 0 else left + 1
            for c in range(3):
                nodes[i, c] = min(nodes[left, c], nodes[right, c])
                nodes[i, c + 4] = max(nodes[left, c + 4], nodes[right, c + 4])
        else:
            start = int(nodes[i, 3]) - face_base
            for c in range(3):
                lo, hi = 1e30, -1e30
                for j in range(start, start - after):
                    a, b, d = vertices[faces[j, 0], c], vertices[faces[j, 1], c], vertices[faces[j, 2], c]
                    triangles[j, 0, c] = a
                    triangles[j, 1, c] = b - a
                    triangles[j, 2, c] = d - a
                    lo = min(lo, a, b, d)
                    hi = max(hi, a, b, d)
                nodes[i, c] = lo - 0.000045
                nodes[i, c + 4] = hi + 0.000045


class Deformed:
    """One mutable scratch copy per instance, shared by its primary and secondary rays."""

    def __init__(self, player, mesh, order, nodes, triangles, first=0, base=0):
        self.player = player
        self.v = mesh.v.copy()
        self.f = np.ascontiguousarray(mesh.f[order], dtype=np.int32)
        self.nodes = nodes
        self.triangles = triangles
        self.first = first
        self.base = base
        self.time = None
        if not len(self.f) == len(mesh.f) == len(triangles):
            raise ValueError("actor acceleration requires all triangles")

    @classmethod
    def from_project(cls, p, name):
        from .light import accel

        mesh = p.draws[name]
        nodes, triangles, order = accel(mesh, p.cache, p.materials, ordered=True)
        return cls(p.rig.deformers[name], mesh, order, nodes, triangles)

    def update(self, t):
        if self.time == t:
            return False
        self.player.vertices(t, self.v)
        refit(self.v, self.f, self.nodes, self.triangles, self.first, self.base)
        if not np.isfinite(self.nodes[0]).all():
            raise ValueError("nonfinite bounds after skinning")
        self.time = t
        return True

    def bounds(self):
        lo, hi = self.nodes[0, :3], self.nodes[0, 4:7]
        return (lo + hi) * 0.5, (hi - lo) * 0.5
