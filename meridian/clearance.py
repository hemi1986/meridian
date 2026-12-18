"""Continuous collision checks for a pair of linearly translating triangle meshes."""

import numpy as np
from numba import njit

from .geo import RZ
from .motion import HOOK_CLOSED, HOOK_OPEN

BEARING_FACE = 0.1885
from .generators import hardware as hw


@njit(cache=True)
def triangle_interval(a, b, low, high):
    """Intersect the separation intervals of the triangle normals and edge axes.

    Triangle a moves along local +Y. Extra in-plane axes handle coplanar faces.
    Numerical tolerance is in metres. A 2 µm separation is below test precision.
    """
    ea = np.empty((3, 3))
    eb = np.empty((3, 3))
    for j in range(3):
        ea[j] = a[(j + 1) % 3] - a[j]
        eb[j] = b[(j + 1) % 3] - b[j]
    na = np.cross(ea[0], ea[1])
    nb = np.cross(eb[0], eb[1])
    for n in range(17):
        if n == 0:
            axis = na
        elif n == 1:
            axis = nb
        elif n < 11:
            axis = np.cross(ea[(n - 2) // 3], eb[(n - 2) % 3])
        elif n < 14:
            axis = np.cross(na, ea[n - 11])
        else:
            axis = np.cross(nb, eb[n - 14])
        scale = np.sqrt(axis @ axis)
        if scale < 1e-14:
            continue
        axis /= scale
        lo1 = hi1 = a[0] @ axis
        lo2 = hi2 = b[0] @ axis
        for j in range(1, 3):
            p = a[j] @ axis
            q = b[j] @ axis
            lo1 = min(lo1, p)
            hi1 = max(hi1, p)
            lo2 = min(lo2, q)
            hi2 = max(hi2, q)
        lower = lo2 - hi1 - 2e-6
        upper = hi2 - lo1 + 2e-6
        if abs(axis[1]) < 1e-11:
            if lower > 0.0 or upper < 0.0:
                return 1.0, 0.0
        else:
            t = lower / axis[1]
            s = upper / axis[1]
            low = max(low, min(t, s))
            high = min(high, max(t, s))
            if low > high:
                return 1.0, 0.0
    return low, high


@njit(cache=True)
def intersecting_pairs(a, b, lo, hi, limit, allow_bearing=False):
    found = []
    for i in range(len(a)):
        for j in range(len(b)):
            overlap = True
            for k in range(3):
                left = min(a[i, 0, k], a[i, 1, k], a[i, 2, k]) + (lo if k == 1 else 0.0)
                right = max(a[i, 0, k], a[i, 1, k], a[i, 2, k]) + (hi if k == 1 else 0.0)
                if (
                    max(b[j, 0, k], b[j, 1, k], b[j, 2, k]) < left - 2e-6
                    or min(b[j, 0, k], b[j, 1, k], b[j, 2, k]) > right + 2e-6
                ):
                    overlap = False
                    break
            if overlap:
                # The hook pad is designed to slide flush along the rear face
                # of the passive ring. Exempt only this tangency, never a
                # crossing. Normals and edge tests still cover the rest.
                if allow_bearing:
                    back = max(b[j, 0, 2], b[j, 1, 2], b[j, 2, 2])
                    front = min(a[i, 0, 2], a[i, 1, 2], a[i, 2, 2])
                    if abs(back - BEARING_FACE) < 2e-6 and abs(front - BEARING_FACE) < 2e-6:
                        continue
                start, end = triangle_interval(a[i], b[j], lo, hi)
                if start <= end:
                    found.append((i, j, start, end))
                    if len(found) >= limit:
                        return found
    return found


def physical(mesh):
    kind = mesh.v[mesh.f[:, 0], 11]
    return ~np.isin(kind, [hw.INK, hw.LABEL])


def sweep(shoe, body, slot, limit=1):
    """Sweep one shoe against physical triangles in the local flange frame."""
    a = shoe.v[shoe.f[physical(shoe)], :3].astype("d")
    # First cull far-away triangles independent of clock position.
    pts = body.v[:, :3].astype("d") @ RZ(slot * np.pi / 4)
    low = a.min((0, 1)) + [0, HOOK_CLOSED, 0] - 0.00001
    high = a.max((0, 1)) + [0, HOOK_OPEN, 0] + 0.00001
    ok = physical(body)
    for k in (2, 1, 0):
        idx = np.flatnonzero(ok)
        axis = pts[:, k][body.f[idx]]
        ok[idx] = (axis.min(1) <= high[k]) & (axis.max(1) >= low[k])
    b = pts[body.f[ok]]
    ids = np.flatnonzero(ok)
    return [
        dict(
            finger=int(i),
            triangle=int(ids[j]),
            from_m=float(x),
            to_m=float(y),
            shoe_xyz=a[i].mean(0).round(5),
            other_xyz=b[j].mean(0).round(5),
        )
        for i, j, x, y in intersecting_pairs(
            a, b, HOOK_CLOSED, HOOK_OPEN, limit, body.name.startswith("ship.")
        )
    ]
