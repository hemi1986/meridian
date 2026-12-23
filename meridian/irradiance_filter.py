"""Area-conserving exchange of indirect light on finely sampled insert props.

The bake remains raw. The graph lives in the same index space as the draw's
light buffer, before static copies share vertex buffers. No screen history,
extra rays, curve fitting or filtering of direct lights, gloss or film grain.
"""

from dataclasses import dataclass

import numpy as np

from .generators import finishes as ft


@dataclass
class Receivers:
    ids: np.ndarray
    area: np.ndarray
    left: np.ndarray
    right: np.ndarray
    conductance: np.ndarray

    def exchange(self, field, iterations):
        """For each edge transfer exactly the same flux in both directions."""
        A, B = self.left, self.right
        for _ in range(iterations):
            delta = self.conductance * (field[B] - field[A])
            received = np.bincount(A, delta, len(field)) - np.bincount(B, delta, len(field))
            field += received / self.area


def graph(mesh, light):
    """Only edges inside one material on one continuous triangle surface."""
    v = mesh.v
    slot = v[:, 11]
    keep = (slot >= ft.JOINERY) & (slot <= ft.LAST_INSERT)
    if not keep.any():
        return None
    f = mesh.f[keep[mesh.f[:, 0]]]
    if not len(f):
        return None
    f = f[(slot[f[:, 0]] == slot[f[:, 1]]) & (slot[f[:, 0]] == slot[f[:, 2]])]
    if not len(f):
        return None
    ids, tri = np.unique(f.ravel(), return_inverse=True)
    tri = tri.reshape(-1, 3)
    p = v[ids, :3].astype(float)
    n = v[ids, 3:6].astype(float)
    ao = light[ids, 3].astype(float)
    a, b, c = tri.T
    weights = np.linalg.norm(np.cross(p[b] - p[a], p[c] - p[a]), axis=1) / 6
    area = sum(np.bincount(face, weights, len(p)) for face in (a, b, c))
    # A degenerate face contributes neither mass nor an exchange edge.
    good = weights > 0
    if not good.any():
        return None
    starts = tri[good]
    ends = starts[:, [1, 2, 0]]
    keys = np.unique(np.minimum(starts, ends).astype(np.int64) * len(p) + np.maximum(starts, ends))
    A, B = np.divmod(keys, len(p))
    distance2 = np.square(p[A] - p[B]).sum(1)
    angle2 = np.square(n[A] - n[B]).sum(1)
    # Optical separation is based on actual geometry and path occlusion,
    # independent of the current circuit gains or albedo.
    # The same absolute AO change that is barely detectable on an open
    # surface may cross the shadow of a tight contact. Measure that change
    # relative to the darker endpoint, with a noise floor near zero.
    openness = np.maximum(0.025, np.minimum(ao[A], ao[B]))
    ao_scale = np.minimum(0.106, openness / 8.0)
    strength = distance2 / (0.008**2) + angle2 / (0.131**2) + np.square((ao[A] - ao[B]) / ao_scale)
    ok = strength < 8.5
    if not ok.any():
        return None
    A, B = A[ok], B[ok]
    mass = np.maximum(area, np.finfo(float).tiny)
    shared = 2 * mass[A] * mass[B] / (mass[A] + mass[B])
    g = shared * np.exp(-0.5 * strength[ok])
    density = (np.bincount(A, g, len(p)) + np.bincount(B, g, len(p))) / mass
    # A symmetric bound leaves at least 22% on each receiver. Even a very
    # small bevel adjoining a broad face cannot overshoot either neighbour.
    conductance = 0.78 * g / np.maximum(1.0, np.maximum(density[A], density[B]))
    return Receivers(ids, mass, A, B, conductance)


def resolve(mesh, light, rays):
    """A convex average per RGB basis. Alpha stores AO and circuit codes."""
    count = max(0, min(7, 640 // rays))
    if not count:
        return light
    receivers = graph(mesh, light)
    if receivers is None:
        return light
    result = light.copy()
    for channel in range(light.shape[1]):
        if channel % 4 == 3:
            continue
        field = light[receivers.ids, channel].astype(np.float64)
        receivers.exchange(field, count)
        result[receivers.ids, channel] = field
    return result
