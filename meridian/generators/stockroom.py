"""Precompute oil transport and abrasion in a slab's own coordinates.

Broad accumulation belongs on the contact surface. There is one sealed
plane, including the marks. At render time fine aggregate, displaced
shoulders, supported reflection and footprint filtering remain continuous.
"""

import numpy as np
from scipy.ndimage import gaussian_filter

from ..geo import Y, box, coord, grid, rgb, rr
from .finishes import CONCRETE, HARDWOOD, SEALER


def deposit(w, d, x, z, count, seed):
    """Diffuse a collection of finite spills through a porous surface.

    Coarse diffusion yields a migrating pale front. Retain the dark centre
    and cap overlapping deposits rather than erasing an earlier spill.
    The seeded grid spans a fixed physical size in both directions.
    """
    rng = np.random.default_rng(seed)
    field = np.zeros_like(x)
    scale = min(w / 3.0, d / 2.0, 1.0)
    for _ in range(count):
        a, b = rng.uniform(-w * 0.5, w * 0.5), rng.uniform(-d * 0.5, d * 0.5)
        r = scale * rng.uniform(0.058, 0.414) ** 1.11
        s = r * rng.uniform(0.43, 1.52)
        angle = rng.uniform(0, 6.28318530718)
        cs, sn = np.cos(angle), np.sin(angle)
        left = np.searchsorted(x[0], a - 2.8 * max(r, s))
        right = np.searchsorted(x[0], a + 2.8 * max(r, s))
        start = np.searchsorted(-z[:, 0], -b - 2.8 * max(r, s))
        end = np.searchsorted(-z[:, 0], -b + 2.8 * max(r, s))
        patch = np.s_[start:end, left:right]
        u, v = x[patch] - a, z[patch] - b
        norm = ((cs * u + sn * v) / r) ** 2 + ((cs * v - sn * u) / s) ** 2
        field[patch] += rng.uniform(0.62, 2.4) * np.exp(-norm)
    mottled = field * rng.uniform(0.56, 1.44, x.shape)
    primary = gaussian_filter(mottled, 0.67, mode="nearest")
    migration = gaussian_filter(mottled, 2.64, mode="nearest")
    coverage = 1.0 - np.exp(-0.87 * primary - 0.41 * migration)
    return coverage


def slab(size, surface, color, stains, tracks):
    """Centre in XZ, origin on the top surface. No added contact height."""
    w, thickness, d = size
    timber = surface == "hardwood"
    # Bound mesh cost even on a large apron.
    step = max(0.011 if timber else 0.038, max(w, d) / 314)
    xx = np.linspace(-w / 2, w / 2, int(np.ceil(w / step)) + 1)
    zz = np.linspace(d / 2, -d / 2, int(np.ceil(d / step)) + 1)
    x, z = np.meshgrid(xx, zz)
    seed = int(rr(1, 2**30))
    coverage = deposit(w, d, x, z, stains, seed)
    distance = np.full_like(x, 1.0)
    # A track is [lateral centre at the origin, lateral excursion, tread
    # width]. Signed distance divided by width lets the shader distinguish
    # left from right shoulders. Stop blending neighbouring tracks well
    # outside their contact patches.
    for offset, bow, width in tracks:
        lane = (x - offset - bow * np.sin(z * 1.72 * np.pi / d)) / width
        distance = np.where(abs(lane) < abs(distance), lane, distance)
    tint = np.broadcast_to(rgb(color), (*x.shape, 3)).copy()
    if timber:
        # Stock is sawn and glued in narrow strips along X.
        strips = np.floor((z + d / 2) / 0.097)
        tint *= 1.0 + 0.071 * np.sin(41.961 * strips + 0.17 * seed)[:, :, None]
        tint *= 1.0 - coverage[:, :, None] * [0.314, 0.387, 0.463]
    else:
        tint *= 1.0 - coverage[:, :, None] * [0.172, 0.191, 0.221]
    box([0, -thickness / 2, 0], size, HARDWOOD if timber else CONCRETE, color, skip="Y", step=0.61)
    coords = coord(x, 0, z)
    field = np.stack([coverage, distance], axis=-1)
    grid(coords, HARDWOOD if timber else SEALER, tint, uv=field, n=Y)
