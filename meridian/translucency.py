"""Opt-in direct backlighting through a closed, consistently wound GLB shell."""

import numpy as np


def profile(data):
    """Three attenuation lengths in metres, then the share of the diffuse budget."""
    if data is None:
        return None
    if isinstance(data, dict) and set(data) == {"length_mm", "strength"}:
        rgb = data["length_mm"]
        amount = data["strength"]
        if (
            type(amount) in (float, int)
            and 0 <= amount <= 1
            and isinstance(rgb, list)
            and len(rgb) == 3
            and all(type(v) in (float, int) and (v == 0 or 0.001 <= v <= 100) for v in rgb)
        ):
            if not amount or not any(rgb):
                return None
            return (*(float(v) * 0.001 for v in rgb), float(amount))
    raise ValueError(
        "GLB translucency needs strength in 0..1 and three RGB length_mm values in 0.001..100 or zero"
    )


def closed_shell(points, faces):
    """Check edge pairing and signed volume even across duplicated UV/normal seams.

    Every local primitive is checked independently. This is a topology check
    on the supplied pose, not a proof against intersections after deformation.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    # Compare in the same precision as the ray geometry. Do not repair
    # gaps by expanding an arbitrary welding tolerance.
    xyz, inverse = np.unique(np.asarray(points, dtype=np.float32), axis=0, return_inverse=True)
    n = len(xyz)
    ids = inverse.ravel()[faces].astype(np.int64)
    u = ids.ravel()
    v = ids[:, [1, 2, 0]].ravel()
    forward = np.sort(n * u + v)
    if (
        np.any(u == v)
        or np.any(forward[1:] == forward[:-1])
        or not np.array_equal(forward, np.sort(n * v + u))
    ):
        raise ValueError("GLB translucency needs a closed, consistently wound triangle primitive")
    # Adjacent edges already exist in both directions. Check the orientation
    # of each island separately so a larger shell cannot hide a reversed one.
    graph = coo_matrix((np.ones(len(u), np.uint8), (u, v)), shape=(n, n))
    _, component = connected_components(graph, directed=False)
    first, labels = np.unique(component[ids[:, 0]], return_index=True, return_inverse=True)[1:]
    labels = labels.ravel()
    start = xyz[ids[first, 0]].astype(np.float64)
    total = np.zeros(len(first))
    for base in range(0, len(ids), 65536):
        group = labels[base : base + 65536]
        a, b, c = xyz[ids[base : base + 65536]].astype(np.float64).transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        if np.any(~normal.any(axis=1)):
            raise ValueError("degenerate GLB translucency triangle")
        volume = np.einsum("ij,ij->i", a - start[group], normal)
        np.add.at(total, group, volume)
    if not np.all(total > 0):
        raise ValueError("GLB translucency needs outward-facing shells with positive volume")
