"""Metric diffusion profiles. One importance table for each material, independent of resolution."""

import numpy as np

RINGS = 20


def profile(value):
    """Preserve the scalar optical setting. A triple selects independent lengths in mm."""
    if type(value) in (float, int) and 0 <= value <= 20:
        return float(value), None
    if (
        isinstance(value, list)
        and len(value) == 3
        and all(type(v) in (float, int) and 0 <= v <= 20 and (v == 0 or v >= 0.001) for v in value)
    ):
        lengths = tuple(float(v) for v in value)
        return max(lengths), lengths if any(lengths) else None
    raise ValueError(
        "GLB invalid material scatter_mm, use 0..20 or three RGB lengths (zero or .001..20 mm)"
    )


def rings(lengths, count=RINGS):
    """Stratify the radial CDF of an equal mixture of the active colour channels.

    Christensen and Burley, Approximate Reflectance Profiles for Efficient
    Subsurface Scattering. Integrating over the azimuth cancels the 1/r
    factor of the area density. All wavelengths use the same physical taps.
    """
    _, d = profile(list(lengths))
    if d is None or type(count) is not int or count < 2:
        raise ValueError("need a nonempty diffusion profile and at least two radii")
    mm = np.array(d)
    ids = np.flatnonzero(mm > 0)
    active = mm[ids][None, :]
    u = np.arange(count - 1, dtype=float) / (count - 1)
    lo = np.zeros_like(u)
    hi = np.full_like(u, float(mm.max()) * 64)
    for _ in range(60):
        mid = (lo + hi) * 0.5
        v = mid[:, None] / active
        cdf = 1 - (0.25 * np.exp(-v) + 0.75 * np.exp(-v / 3)).mean(axis=1)
        lo = np.where(cdf < u, mid, lo)
        hi = np.where(cdf < u, hi, mid)
    radius = np.empty(count)
    radius[:-1] = (lo + hi) * 0.5
    radius[0] = 0
    # The conditional mean distance after any boundary is at most 3d
    # beyond that boundary for a mixture of these two exponentials.
    radius[-1] = radius[-2] + 3 * float(mm.max())
    # Integrate the linear basis on each interval analytically. Put the
    # entire remaining tail on the last pair of knots. This preserves mass
    # and mean path length even for very different RGB channel lengths.
    r = radius[:, None]
    short = 0.25 * np.exp(-r / active)
    long = 0.75 * np.exp(-r / (3 * active))
    survival = short + long
    moment = (r + active) * short + (r + 3 * active) * long
    survival[-1] = 0.0
    moment[-1] = 0.0
    mass = -np.diff(survival, axis=0)
    upper = (-np.diff(moment, axis=0) - r[:-1] * mass) / np.diff(r, axis=0)
    upper = np.clip(upper, 0.0, mass)
    weights = np.zeros_like(survival)
    weights[:-1] = mass - upper
    weights[1:] += upper
    table = np.zeros((count, 4), np.float32)
    table[:, 0] = radius * 0.001
    table[:, ids + 1] = weights / weights.sum(axis=0)
    return table


def texture(ctx, materials):
    values = np.zeros((len(materials), RINGS, 4), np.float32)
    for index, m in enumerate(materials):
        if m.diffusion_mm:
            values[index] = rings(m.diffusion_mm)
    return ctx.texture((RINGS, len(materials)), 4, values, dtype="f4")
