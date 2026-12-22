"""Small reusable set pieces. Sizes and print positions are metres in plate space."""

import numpy as np

from . import finishes
from . import hardware as hw


def panel(size, surface, color, screws, ink, labels, shape):
    w, h, depth = size
    short = min(w, h)
    lip = min(depth * 0.21, short * 0.011)
    if shape == "disc":
        hw.drum(w * 0.5, -depth / 2, depth / 2, finishes.material(surface), color, 120)
    else:
        hw.casing(hw.O, size, finishes.material(surface), color, short * 0.045, lip)
    if screws:
        r = min(short * 0.033, 0.0065, depth * 2)
        inset = np.sqrt(0.5) if shape == "disc" else 1.0
        hw.bank((w - 5.2 * r - 2 * lip) * inset, (h - 5.2 * r - 2 * lip) * inset, depth / 2, r)
    for mark in labels:
        x, y = mark["at"]
        hw.stamp(
            [x, y, depth / 2 + min(0.0002, depth * 0.04)],
            mark["text"],
            mark["height"],
            mark["color"] or ink,
            mark["aspect"],
        )


def cable(points, radius, surface, color, sides):
    path = hw.path_curve(points, (len(points) - 1) * 12 + 1)
    # Choose one fixed reference direction with good clearance at every sample,
    # including routes that pass through all three coordinate axes.
    tangents = hw.unit(np.gradient(path, axis=0))
    candidates = hw.unit(
        np.array([(i, j, 1) for i in range(-2, 3) for j in range(-2, 3)] + [(1, 0, 0), (0, 1, 0)])
    )
    scores = np.max(np.abs(tangents @ candidates.T), axis=0)
    if (
        np.min(np.linalg.norm(np.diff(path, axis=0), axis=1)) < 1e-7
        or np.min(np.linalg.norm(tangents, axis=1)) < 0.99
    ):
        raise ValueError("cable has a degenerate section")
    hw.tube(
        path, radius, finishes.material(surface), color, sides, caps=True, up=candidates[scores.argmin()]
    )
