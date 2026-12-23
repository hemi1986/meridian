"""Area-light proposals for emissive triangles, in acceleration-structure order.

The table contains the global face ID and the *inclusive* upper bound of
a 32-bit integer interval. Even weak lights receive at least one code.
The compute shader reconstructs the exact mass from the adjacent bounds
for both the cosine and area proposals.
"""

from contextlib import contextmanager

import numpy as np


def distribution(triangles, base=0):
    """Use area times linear luminance. Exclude degenerate faces."""
    ids = np.flatnonzero(triangles[:, 0, 3] < 0)
    weights = np.empty(len(ids), np.float64)
    for i in range(0, len(ids), 32768):
        subset = ids[i : i + 32768]
        hot = triangles[subset].astype(np.float64)
        cross = np.cross(hot[:, 1, :3], hot[:, 2, :3])
        area = 0.5 * np.linalg.norm(cross, axis=1)
        luminance = -hot[:, :, 3] @ np.array([0.2126, 0.7152, 0.0722])
        weights[i : i + len(hot)] = np.where(area > 5e-11, area * luminance, 0.0)
    if not np.isfinite(weights).all():
        raise ValueError("nonfinite luminous mesh")
    keep = weights > 0
    count = int(np.count_nonzero(keep))
    rows = np.empty((count, 2), np.uint32)
    if count:
        rows[:, 0] = base + ids[keep]
        cumulative = np.cumsum(weights[keep])
        # Allocate one code each before rounding the remaining intervals.
        cumulative /= cumulative[-1]
        rows[:, 1] = np.rint(cumulative * (2**32 - count)) + np.arange(count)
    return rows


@contextmanager
def proposals(ctx, program, models, table):
    """The object-space bake can borrow the instance buffer's binding."""
    if table is None:
        if "emitterCount" in program:
            program["emitterCount"].value = 0
        yield
        return
    buffer = ctx.buffer(table)
    try:
        buffer.bind_to_storage_buffer(4)
        program["emitterCount"].value = len(table)
        yield
    finally:
        models.bind_to_storage_buffer(4)
        buffer.release()
