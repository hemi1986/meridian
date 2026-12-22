"""Identify the footprint of a reflected object in an independently rendered guide.

Only the location is predicted. Brightness, switch timing and highlight colour
are measured in the actual film, never inferred from the light controls.
"""

from math import ceil

import numpy as np
from pydantic import Field, model_validator
from scipy.ndimage import maximum_filter

from .spec import Name, Point, Record


class Reflector(Record):
    """Planar reflector in the receiver object's local coordinates (metres)."""

    receiver: Name
    point: Point = (0, 0, 0)
    normal: Point = (0, 1, 0)
    tolerance_m: float = Field(0.04, ge=0.0001, le=1)
    spread: float = Field(0.015, ge=0, le=0.1, description="Search margin in fractions of frame height")

    @model_validator(mode="after")
    def valid(self):
        if not 1e-8 <= sum(c * c for c in self.normal) <= 1e8:
            raise ValueError("specify a nonzero reflection normal")
        if max(map(abs, self.point)) > 1e5:
            raise ValueError("reflection plane too far away")
        return self


def footprint(plane, pose, camera, layers, source, receiver):
    """Reflect the visible source samples and clip the result to the visible receiver."""
    cam = np.asarray(camera["camera_to_world"], float)
    k = np.asarray(camera["K"], float)
    centre = pose[:3, :3] @ plane.point + pose[:3, 3]
    normal = pose[:3, :3] @ plane.normal
    normal /= np.linalg.norm(normal)
    gap = (cam[:3, 3] - centre) @ normal
    h, w = source.shape
    image = np.zeros_like(source, dtype=bool)
    if abs(gap) < 1e-5 or not source.any() or not receiver.any():
        return image
    if gap < 0:
        normal = -normal
        gap = -gap
    nx, ny, nz = cam[:3, :3].T @ normal
    zmap = layers["z_m"]
    u, v = k[0, 2], k[1, 2]
    fx, fy = k[0, 0], k[1, 1]

    def batches(mask):
        # Keep peak temporary storage bounded on large guide rasters.
        rows = max(1, 65536 // w)
        for start in range(0, h, rows):
            j, i = np.nonzero(mask[start : start + rows])
            if not len(i):
                continue
            j += start
            z = zmap[j, i].astype(float)
            x = (i - u) * z / fx
            y = (j - v) * z / fy
            distance = gap + x * nx + y * ny + z * nz
            yield j, i, x, y, z, distance

    for _, _, x, y, z, d in batches(source):
        depth = z - 2 * d * nz
        keep = (depth > 0.001) & (z > 0) & (d > 0)
        px = fx * (x - 2 * d * nx)[keep] / depth[keep] + u
        py = fy * (y - 2 * d * ny)[keep] / depth[keep] + v
        inside = (px >= -0.5) & (px < w - 0.5) & (py >= -0.5) & (py < h - 0.5)
        image[np.floor(py[inside] + 0.5).astype(int), np.floor(px[inside] + 0.5).astype(int)] = True

    radius = ceil(plane.spread * h)
    if radius and image.any():
        image = maximum_filter(image, size=2 * radius + 1, mode="constant")
    # Reject the back of a wall, a car in front of the mirror or another
    # surface belonging to a large compound receiver such as a workshop.
    image &= receiver
    for j, i, _, _, z, d in batches(image):
        alignment = layers["normal_world"][j, i].astype(float) @ normal
        image[j, i] = (z > 0) & (np.abs(d) <= plane.tolerance_m) & (np.abs(alignment) > 0.65)
    return image
