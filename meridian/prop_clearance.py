"""Conservative horizontal clearance for two stationary rigid shapes."""

from dataclasses import dataclass

import numpy as np

from .layout import EPS, PlacementGoal

# Supporting lines every 5.625 degrees enclose the convex hull, even for
# non-convex parts, handles and holes. Use exact zeros for cardinal axes.
angles = np.arange(64) * (np.pi / 32)
NORMALS = np.column_stack([np.cos(angles), np.sin(angles)])
NORMALS[np.abs(NORMALS) < 1e-12] = 0.0


def support(points):
    """Bound memory independently of imported mesh size."""
    best = np.full(len(NORMALS), -np.inf)
    for i in range(0, len(points), 4096):
        best = np.maximum(best, (points[i : i + 4096] @ NORMALS.T).max(0))
    return best


@dataclass(frozen=True)
class Clearance:
    envelope: PlacementGoal
    limits: np.ndarray

    @classmethod
    def between(cls, envelope, base, prop, gap):
        # If any two points on the shapes violate the square safety
        # margin then their centre displacement is inside this polygon.
        # h(A - B + gap) = h(A) + h(-B) + h(square(gap)).
        edge = support(base) + support(-prop) + gap * np.abs(NORMALS).sum(axis=1)
        return cls(envelope, edge)

    def occupied(self, box):
        return self.envelope.occupied(box)

    def blocked(self, prop, base):
        delta = np.subtract(prop, base)
        center = (delta[:2] + delta[2:]) * 0.5
        return bool((NORMALS @ center < self.limits - EPS).all())

    def depth(self, x):
        """Open interval of forbidden relative Z at a fixed relative X."""
        nx, nz = NORMALS.T
        rhs = self.limits - x * nx
        if np.any(rhs[nz == 0] <= EPS):
            return None
        a = np.max(rhs[nz < 0] / nz[nz < 0])
        b = np.min(rhs[nz > 0] / nz[nz > 0])
        return (a, b) if a < b else None
