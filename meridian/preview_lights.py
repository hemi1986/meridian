"""One explicit lamp sample for the CPU design preview.

The two-sided triangles are already sorted by the static ray BVH. For every
cosine sample, draw one additional point on the luminous mesh. Evaluate both
proposals on the same measure, balancing them at the actual visible point.
A mirror query still returns all the radiance along its one direction.
"""

import numpy as np


def power(rgb):
    return rgb @ np.array([0.2126, 0.7152, 0.0722])


def cosine_weight(cosine, incidence, distance, area_pdf):
    """p_cos / (p_cos + p_area * distance**2 / abs(cos_lamp))."""
    projected = np.maximum(0.0, cosine) * np.abs(incidence)
    denominator = projected + np.pi * distance**2 * area_pdf
    return np.divide(projected, denominator, where=denominator > 0, out=np.zeros_like(projected))


def strata(pixels, width, rng):
    """16 points per 4 x 4 tile, with independent digital shifts across tiles.

    Assign four bits ABCD in spatial Bayer order and use (A^B^D, B^C, B, A)
    along the other axis. Every block samples all sixteen cells of every
    dyadic partition into 16 equal rectangles (1x16, 2x8, 4x4, 8x2, 16x1).
    Every aligned 2 x 2 sub-tile already covers the four quadrants.
    """
    y, x = np.divmod(pixels, width)
    pattern = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
    block = (y // 4) * ((width + 3) // 4) + x // 4
    first = pattern[y % 4, x % 4]
    a, b, c, d = first >> 3, (first >> 2) & 1, (first >> 1) & 1, first & 1
    second = 8 * (a ^ b ^ d) + 4 * (b ^ c) + 2 * b + a
    shift = rng.integers(16, size=(1 + int(block.max(initial=-1)), 2))
    rank = np.column_stack((first, second)) ^ shift[block]
    samples = rng.random((len(pixels), 3))
    # Adding a jitter close to one to 15 can round to exactly 16.
    samples[:, :2] = np.minimum((samples[:, :2] + rank) / 16, np.nextafter(1.0, 0.0))
    return samples


def hemisphere(normals, sample):
    """Cosine-weighted solid angle about the normal, including both poles."""
    u = sample[:, 0]
    phi = (2 * np.pi) * sample[:, 1]
    disk = np.sqrt(u)
    x, z = disk * np.cos(phi), disk * np.sin(phi)
    nx, ny, nz = normals.T
    sign = np.copysign(1.0, ny)
    # Reflect the local xz plane into the tangent plane without crossing
    # a nearly parallel vector into the normal. Its axes need no UV map.
    delta = (nx * x + nz * z) / (sign + ny)
    world = np.column_stack((x - sign * nx * delta, -sign * (nx * x + nz * z), z - sign * nz * delta))
    return world + np.sqrt(1 - u)[:, None] * normals


class LuminousFaces:
    def __init__(self, triangles):
        # Indices refer to the unmodified BVH, including masked geometry.
        self.ids = np.flatnonzero(triangles[:, 0, 3] < 0)
        if not len(self.ids):
            return
        lights = triangles[self.ids].astype(np.float64)
        cross = np.cross(lights[:, 1, :3], lights[:, 2, :3])
        twice_area = np.linalg.norm(cross, axis=1)
        luminance = power(-lights[:, :, 3])
        valid = (twice_area > 1e-11) & (luminance > 0)
        self.ids = self.ids[valid]
        if not len(self.ids):
            return
        self.tri = lights[valid, :, :3]
        self.emission = -lights[valid, :, 3]
        self.normal = cross[valid] / twice_area[valid, None]
        self.cdf = np.cumsum(0.5 * twice_area[valid] * luminance[valid])
        self.integral = self.cdf[-1]
        self.cdf /= self.integral
        self.area_pdf = luminance[valid] / self.integral

    def __bool__(self):
        return bool(len(self.ids))

    def balance(self, emission, direction, normal, face, distance):
        """Keep the cosine proposal's share, only on rays that struck an emitter."""
        cosine = np.einsum("ij,ij->i", direction, normal)
        incidence = np.einsum("ij,ij->i", direction, face)
        weight = cosine_weight(cosine, incidence, distance, power(emission) / self.integral)
        return emission * weight[:, None]

    def sample(self, origins, normals, random, trace):
        """Square-root barycentric sampling preserves the uniform area measure."""
        which, u, v = random.T
        k = np.searchsorted(self.cdf, which, side="right")
        a, b, c = self.tri[k].transpose(1, 0, 2)
        r = np.sqrt(u)
        delta = (a - origins) + (r * (1 - v))[:, None] * b + (r * v)[:, None] * c
        distance = np.linalg.norm(delta, axis=1)
        direction = delta / np.maximum(distance[:, None], 1e-12)
        cosine = np.einsum("ij,ij->i", direction, normals)
        incidence = np.einsum("ij,ij->i", direction, self.normal[k])
        weight = cosine_weight(cosine, incidence, distance, self.area_pdf[k])
        active = np.flatnonzero((weight > 0) & (distance > 0.0001) & (distance < 1400))
        result = np.zeros_like(delta)
        if not len(active):
            return result
        # The nearest actual hit must be the selected triangle. A back-facing
        # surface behind the near wall of the lamp is a different endpoint.
        info = np.full((len(active), 3), -1.0)
        trace(origins[active], direction[active], info)
        visible = active[info[:, 0] == self.ids[k[active]]]
        result[visible] = self.emission[k[visible]] * weight[visible, None]
        return result
