"""Single-view measurements from two orthogonal line families and one vertical scale.

Only pinhole geometry is used. Input pixels refer to the oriented image with
integer pixel centres. No photograph is sampled for the exported geometry.
"""

from math import atan, degrees, radians, tan

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def pixels(values, size):
    p = np.asarray(values, dtype=float)
    if not np.all(np.isfinite(p)) or np.any(p < 0) or np.any(p > np.array(size) - 1):
        raise ValueError(f"pixel outside oriented image {size}")
    return p


def axis(lines, size):
    """Fit a vanishing point in centered, scaled homogeneous coordinates."""
    p = (lines - (np.asarray(size) - 1) * 0.5) / max(size)
    lifted = np.concatenate((p, np.ones((*p.shape[:2], 1))), axis=2)
    normals = np.cross(lifted[:, 0], lifted[:, 1])
    normals /= np.linalg.norm(normals[:, :2], axis=1, keepdims=True)
    _, s, v = np.linalg.svd(normals, full_matrices=True)
    if s[1] < s[0] * 0.002:
        raise ValueError("use several separated parallel edges for each direction")
    return v[-1]


def orient(lines, size, fov=None):
    """Estimate world-to-camera rotation with x right, y down, depth positive."""
    origin = (np.array(size) - 1) * 0.5
    mids = []
    chords = []
    indices = []
    for i, group in enumerate(lines):
        if not group:
            continue
        p = pixels(np.asarray(group).reshape(-1, 2, 2), size)
        d = (p[:, 1] - p[:, 0]) * 0.5
        if np.any(np.linalg.norm(d, axis=1) < 4):
            raise ValueError("use lines at least 8 pixels long")
        mids.extend(p.mean(1) - origin)
        chords.extend(d)
        indices.extend([i] * len(d))
    x, z = (axis(np.asarray(lines[i]).reshape(-1, 2, 2), size) for i in [0, 2])
    if fov is None:
        divisor = x[2] * z[2]
        if abs(divisor) < 1.0e-7 or (ff := -(x[:2] @ z[:2]) / divisor) <= 0:
            raise ValueError(
                "unstable vanishing points. Specify a known vertical fov or use a more oblique view"
            )
        f = max(size) * np.sqrt(ff)
    else:
        f = size[1] * 0.5 / tan(radians(fov / 2))
    if not size[1] * 0.1 < f < size[1] * 40:
        raise ValueError("poor focal length estimate. Check line directions and lens")
    for v in x, z:
        v[:2] *= max(size) / f
        v /= np.linalg.norm(v)
    if x[0] < 0:
        x = -x
    y = np.cross(z, x)
    if np.linalg.norm(y) < 0.2:
        raise ValueError("inconsistent axis directions")
    if y[1] > 0:
        y = -y
    y /= np.linalg.norm(y)
    seed = Rotation.from_matrix(np.column_stack((x, y, np.cross(x, y)))).as_rotvec()
    indices = np.asarray(indices)
    mids = np.asarray(mids)
    chords = np.asarray(chords)

    def decode(p):
        return Rotation.from_rotvec(p[:3]).as_matrix(), f if fov is not None else f * np.exp(
            np.clip(p[3], -8, 8)
        )

    def residual(p):
        rotation, focal = decode(p)
        d = rotation.T[indices]
        rays = focal * d[:, :2] - mids * d[:, 2:3]
        norm = np.maximum(np.linalg.norm(rays, axis=1), 1e-10)
        return (rays[:, 0] * chords[:, 1] - rays[:, 1] * chords[:, 0]) / norm

    start = seed if fov is not None else np.append(seed, 0.0)
    fit = least_squares(
        residual, start, loss="soft_l1", f_scale=1.5, max_nfev=160, xtol=1.0e-13, ftol=1.0e-13, gtol=1.0e-13
    )
    r, focal = decode(fit.x)
    if not fit.success or not r[0, 0] > 0 or r[1, 1] > -0.2 or not size[1] * 0.1 < focal < size[1] * 40:
        raise ValueError("unable to orient camera. Check horizontal edge directions")
    # The unweighted Jacobian describes the effect of small marks on the inferred lens.
    jac = np.column_stack(
        [(residual(fit.x + col) - residual(fit.x - col)) * 5.0e5 for col in np.eye(len(start)) * 1.0e-6]
    )
    if np.linalg.matrix_rank(jac) < len(start):
        raise ValueError("ambiguous lens or axes")
    inv = np.linalg.pinv(jac)
    angle = size[1] * 0.5 / focal
    sensitivity = degrees(2 * angle / (1 + angle**2) * np.linalg.norm(inv[-1])) if fov is None else 0.0
    return dict(
        rotation=r,
        focal_px=float(focal),
        principal=origin,
        fov=degrees(2 * atan(angle)),
        line_error_px=np.abs(residual(fit.x)),
        lens_sensitivity_deg_per_px=sensitivity,
        pose_sensitivity_deg_per_px=degrees(np.linalg.norm(inv[:3])),
    )


class Ruler:
    def __init__(self, lens, size, base, top, height_m):
        self.size = size
        self.lens = lens
        if np.linalg.norm(np.asarray(base) - np.asarray(top)) < 8:
            raise ValueError("use a scale at least 8 pixels high")
        a = self.ray(base)
        b = self.ray(top)
        s, t = np.linalg.lstsq(np.stack((-a, b), 1), np.array([0.0, height_m, 0.0]), rcond=None)[0]
        self.eye = -s * a
        if min(t, s) < 0.01 or self.eye[1] < 0.005 or np.linalg.norm(self.eye) > 1.0e4:
            raise ValueError(
                "invalid vertical scale. The eye must be above its foot and looking towards it"
            )
        self.deviation = float(np.linalg.norm(self.pixel([0.0, height_m, 0.0]) - top))

    def ray(self, at):
        xy = (pixels(at, self.size) - self.lens["principal"]) / self.lens["focal_px"]
        return np.append(xy, 1.0) @ self.lens["rotation"]

    def pixel(self, point):
        d = self.lens["rotation"] @ (np.asarray(point) - self.eye)
        if d[2] <= 0.001:
            raise ValueError("point behind lens")
        return self.lens["principal"] + self.lens["focal_px"] * d[:2] / d[2]

    def plane(self, point, axis, offset):
        v = self.ray(point)
        if abs(v[axis]) < 1.0e-6:
            raise ValueError("ray parallel to plane")
        k = (offset - self.eye[axis]) / v[axis]
        if not 0.005 <= k <= 1.0e4:
            raise ValueError(
                "plane does not intersect this viewing ray. Check the horizon and point height"
            )
        return self.eye + v * k

    def vertical(self, foot, point):
        v = self.ray(point)
        a = np.asarray(foot) - self.eye
        dz = v[[0, 2]] @ v[[0, 2]]
        if dz < 1.0e-8:
            raise ValueError("vertical seen end-on")
        t = v[[0, 2]] @ a[[0, 2]] / dz
        if t < 0.005:
            raise ValueError("vertical behind camera")
        top = foot.copy()
        top[1] = self.eye[1] + v[1] * t
        if top[1] < foot[1] + 0.001:
            raise ValueError("top must be above foot")
        return top, float(np.linalg.norm(self.pixel(top) - point))
