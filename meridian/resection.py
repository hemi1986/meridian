"""Centred pinhole camera from measured 3D landmarks. No image content or renderer access."""

from math import atan, degrees, log, radians, tan

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def projection_matrix(x, uv):
    """Homogeneous linear fit in a plane or in space. Data have already been centred."""
    x = np.column_stack((x, np.ones(len(x))))
    z = np.zeros_like(x)
    a = np.vstack((np.c_[x, z, -x * uv[:, :1]], np.c_[z, x, -x * uv[:, 1:]]))
    _, values, vt = np.linalg.svd(a, full_matrices=len(a) < a.shape[1])
    if (values[-1] if len(a) < a.shape[1] else values[-2]) < values[0] * 1.0e-9:
        return None
    return vt[-1].reshape(3, -1)


def rigid(matrix):
    """Closest proper rotation, including the handedness correction."""
    u, _, vt = np.linalg.svd(matrix)
    if np.linalg.det(u @ vt) < 0:
        u[:, -1] *= -1
    return u @ vt


def initial(world, pixels, basis, fixed):
    """Linear starts only. Every returned start is refined on actual pixel errors."""
    if basis is not None:
        m = projection_matrix(world @ basis[:, :2], pixels)
        if m is None:
            return
        m[:2] /= fixed
        for sign in (-1, 1):
            a, b = sign * m[:, 0], sign * m[:, 1]
            yield rigid(np.column_stack((a, b, np.cross(a, b) / np.linalg.norm(a))) @ basis.T), fixed
        return
    m = projection_matrix(world, pixels)
    if m is None:
        return
    rot = m[:, :3].copy()
    if np.linalg.det(rot) < 0:
        rot *= -1
    lengths = np.linalg.norm(rot, axis=1)
    if min(lengths) < 1e-10:
        return
    focal = fixed or float(np.mean(lengths[:2]) / lengths[2])
    if 0.1 <= focal <= 100:
        rot[:2] /= focal
        yield rigid(rot), focal


def translate(local, rays):
    """Linear least squares for the camera translation, given a rotation and lens."""
    pts = local[:, :2] - rays * local[:, 2:]
    a = np.broadcast_to(np.eye(2, 3), (len(rays), 2, 3)).copy()
    a[:, :, 2] = -rays
    return np.linalg.lstsq(a.reshape(-1, 3), -pts.ravel(), rcond=None)[0]


def subsets(n, required):
    """Deterministic, bounded search for a start when a marker is incorrect."""
    indices = np.arange(n)
    yield indices
    if n > required:
        for i in np.linspace(0, n - 1, min(16, n), dtype=int):
            yield np.delete(indices, i)
    if n >= required + 2:
        rng = np.random.default_rng(4137)
        for _ in range(36):
            yield np.sort(rng.choice(n, min(n - 2, required + 1), replace=False))


def solve(world, pixels, size, tolerance, fov=None):
    """Recover a metric eye, world-to-camera rows and focal length in source pixels.

    A known lens allows planar data. A free lens deliberately requires depth
    variation. Orthographic, skewed and off-centre images are outside this model.
    The input has no withheld check points. These are evaluated by the caller.
    """
    half = size[1] * 0.5
    center = (np.array(size) - 1) * 0.5
    origin = np.mean(world, axis=0)
    scale = np.linalg.norm(world - origin) / np.sqrt(len(world))
    if scale < 1e-6:
        raise ValueError("use distinct measured points")
    points = (world - origin) / scale
    target = (pixels - center) / half
    _, singular, vt = np.linalg.svd(points, full_matrices=False)
    uv = np.linalg.svd(target - np.mean(target, axis=0), compute_uv=False)
    if singular[1] < singular[0] * 1e-4 or uv[1] < max(1e-6, uv[0] * 1e-4):
        raise ValueError("image and object landmarks must span two directions")
    fixed = 1 / tan(radians(fov) * 0.5) if fov else None
    plane = singular[2] < singular[0] * 1e-5
    if plane and not fixed:
        raise ValueError("planar landmarks need a known vertical fov or more points at different depths")
    need = 4 if plane else 6
    if len(points) < need:
        raise ValueError(f"need at least {need} fit points before any independent checks")
    basis = None
    if plane:
        basis = vt.T.copy()
        # Mirror the normal only. `rigid` may flip any axis here and tilt the plane.
        basis[:, 2] *= np.sign(np.linalg.det(basis))
    low, high = 1 / tan(radians(75)), 1 / tan(radians(1))

    def unpack(x):
        return Rotation.from_rotvec(x[:3]).as_matrix(), x[3:6], fixed or np.exp(x[6])

    def residual(x, selection):
        rot, t, focal = unpack(x)
        p = points[selection] @ rot.T + t
        z = p[:, 2:]
        project = p[:, :2] * (focal / np.maximum(z, 1e-5))
        return np.c_[(project - target[selection]) * half, np.minimum(z - 1e-5, 0) * half * 10].ravel()

    def cost(x):
        # A marker that is far off must not steer the linear initialisation.
        r = residual(x, slice(None)).reshape(-1, 3)
        return np.log1p(np.sum(r * r, axis=1) / tolerance**2).sum()

    starts = []
    for ids in subsets(len(points), need):
        for rotation, f in initial(points[ids], target[ids], basis, fixed):
            f = float(np.clip(f, low, high))
            rotated = points[ids] @ rotation.T
            offset = translate(rotated, target[ids] / f)
            if np.any(rotated[:, 2] + offset[2] <= 1e-5):
                continue
            x = np.r_[Rotation.from_matrix(rotation).as_rotvec(), offset]
            if fixed is None:
                x = np.append(x, log(f))
            starts.append((cost(x), x))
    if not starts:
        raise ValueError("cannot recover a front-facing camera. Check landmark order and depth")
    bounds = (np.full_like(x, -np.inf), np.full_like(x, np.inf))
    if fixed is None:
        bounds[0][-1], bounds[1][-1] = log(low), log(high)

    def optimise(x, use, loss):
        return least_squares(
            residual,
            x,
            bounds=bounds,
            loss=loss,
            args=(use,),
            f_scale=tolerance,
            max_nfev=240,
            x_scale="jac",
            xtol=1e-12,
            ftol=1e-12,
            gtol=1e-12,
        )

    # Refine at most five distinct seeds, then check the basin with all correspondences.
    attempts = []
    for _, x in sorted(starts, key=lambda r: r[0]):
        if any(np.linalg.norm(x - a) < 1e-5 for a, _ in attempts):
            continue
        fit = optimise(x, slice(None), "soft_l1")
        attempts.append((x, fit))
        if cost(fit.x) < 1e-7 or len(attempts) >= 5:
            break
    best = min((fit for _, fit in attempts), key=lambda fit: cost(fit.x))
    distances = np.linalg.norm(residual(best.x, slice(None)).reshape(-1, 3), axis=1)
    good = distances <= tolerance
    if sum(good) >= need and not good.all():
        candidate = optimise(best.x, good, "linear")
        if cost(candidate.x) <= cost(best.x):
            best = candidate
    rot, t, focal = unpack(best.x)
    depth = (points @ rot[2] + t[2]) * scale
    if min(depth) < 0.01:
        raise ValueError("fit placed a landmark at or behind the camera")
    jac = best.jac
    _, s, vt = np.linalg.svd(jac, full_matrices=False)
    if s[-1] < 1e-9 * s[0] or not best.success:
        raise ValueError("camera is underdetermined. Spread landmarks over the image and in depth")
    # Jacobian in pixel units. This is a conditioning indicator for a 1px
    # measurement perturbation, not a confidence interval for the real lens.
    sensitivity = 0 if fixed else degrees(2 * focal / (1 + focal * focal)) * np.linalg.norm(vt[:, -1] / s)
    return dict(
        eye=origin - scale * (rot.T @ t),
        rotation=rot,
        focal_px=focal * half,
        vertical_fov_deg=degrees(2 * atan(1 / focal)),
        planar=bool(plane),
        lens_sensitivity_deg_per_px=sensitivity,
    )
