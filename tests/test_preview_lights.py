"""CPU light sampling checks against a physical area integral and real BVH hits."""

import unittest
from types import SimpleNamespace

import numpy as np

from meridian.bvh import build_bvh
from meridian.preview_lights import LuminousFaces, hemisphere, strata
from meridian.studyview import View


def quad(y, x0, x1, radius):
    p = [(x0, y, -radius), (x0, y, radius), (x1, y, radius), (x1, y, -radius)]
    return np.array(p, np.float32)[[[0, 1, 2], [0, 2, 3]]]


def booth(height, wall):
    light = [1.71, 0.57, 0.19]
    xyz = quad(height, -0.5, 0.5, 0.5)
    if wall:
        xyz = np.vstack([xyz, quad(height / 2, 0.0 if wall == "half" else -2.0, 2.0, 2.0)])
    view = View.__new__(View)
    view.sun = np.array([0.0, 1.0, 0.0])
    view.sky = view.fill = view.sunlight = np.zeros(3)
    view.nodes, order = build_bvh(xyz.min(axis=1) - 0.000045, xyz.max(axis=1) + 0.000045)
    view.tris = np.zeros((len(xyz), 3, 4), dtype=np.float32)
    xyz[:, 1:] -= xyz[:, :1]
    view.tris[:, :, :3] = xyz
    view.tris[:2, :, 3] = -np.array(light)
    view.tris = view.tris[order]
    view.emitters = LuminousFaces(view.tris)
    view.imported = None
    if wall == "cutout":
        mask = np.where(order >= 2, 1, -1)

        def holes(hits):
            ids = hits[:, 0].astype(int)
            return np.flatnonzero((ids >= 0) & (mask[ids] == 1))

        view.imported = SimpleNamespace(cutouts=mask, holes=holes)
    return view, np.array(light)


def area_integral(height):
    """Cosines at both ends, divided by pi and the squared distance."""
    x, w = np.polynomial.legendre.leggauss(72)
    r2 = ((x[:, None] ** 2 + x[None, :] ** 2) * 0.25) + height**2
    return (w @ (height**2 / r2**2) @ w) / (4 * np.pi)


class Proposals(unittest.TestCase):
    def test_energy_near_far_and_behind_a_cutout(self):
        # A low-discrepancy quadrature is independent of the production sampler.
        count = 32768
        i = np.arange(count) + 0.5
        a, b = i / count, np.mod(i * np.sqrt(2.0), 1.0)
        cos = np.sqrt(1 - a)
        u = b * 2 * np.pi
        rays = np.column_stack((np.sqrt(a) * np.cos(u), cos, np.sqrt(a) * np.sin(u)))
        ordinary = np.column_stack((a, np.mod(i * np.sqrt(3), 1), np.mod(i * np.sqrt(5), 1)))
        origins = np.zeros_like(rays)
        normals = np.zeros_like(rays)
        normals[:, 1] = 1.0
        for h, wall, fraction in [
            (0.22, None, 1),
            (2, None, 1),
            (1, "half", 0.5),
            (1, "full", 0),
            (1, "cutout", 1),
        ]:
            view, emission = booth(h, wall)
            mix = view.emitters.sample(origins, normals, ordinary, view.trace)
            diffuse, _ = view.reflected(origins, rays, normals)
            self.assertTrue(np.all(np.isfinite(mix + diffuse)))
            expected = emission * area_integral(h) * fraction
            np.testing.assert_allclose((mix + diffuse).mean(0), expected, rtol=0.005, atol=1e-10)
            if wall is None:
                # A mirror query sees the undivided source radiance.
                specular, _ = view.reflected(origins[:1], normals[:1])
                np.testing.assert_allclose(specular[0], emission, rtol=1e-6)
                self.assertGreater(mix.sum(), 0)
                self.assertGreater(diffuse.sum(), 0)

    def test_two_sided_faces_and_identity_through_bvh_order(self):
        room, _ = booth(0.9, None)
        back = room.tris.copy()
        back[:, [1, 2], :3] = back[:, [2, 1], :3]
        a, b = room.emitters, LuminousFaces(back)
        np.testing.assert_allclose(a.normal, -b.normal, atol=1e-6)
        np.testing.assert_array_equal(a.ids, b.ids)
        origins = np.zeros((294, 3))
        normal = np.zeros_like(origins)
        normal[:, 1] = 1
        z = np.random.default_rng(39).random(origins.shape)
        flipped = z.copy()
        flipped[:, 2] = 1 - flipped[:, 2]
        x = a.sample(origins, normal, z, room.trace)
        np.testing.assert_allclose(x, b.sample(origins, normal, flipped, room.trace), atol=1e-9)
        np.testing.assert_array_equal(a.sample(origins, -normal, z, room.trace), 0)

    def test_strata_are_complete_stable_and_tolerate_misses(self):
        pixels = np.arange(64)
        a = strata(pixels, 8, np.random.default_rng(42))
        self.assertTrue(((a >= 0.0) & (a < 1.0)).all())
        np.testing.assert_array_equal(a, strata(pixels, 8, np.random.default_rng(42)))
        # Every complete 4 x 4 group covers the entire luminous distribution.
        for start in (0, 4, 32, 36):
            ids = start + np.arange(4)[None, :] + np.arange(4)[:, None] * 8
            for x_count in (1, 2, 4, 8, 16):
                y_count = 16 // x_count
                xy = np.floor(a[ids.ravel(), :2] * [x_count, y_count]).astype(int)
                np.testing.assert_array_equal(np.sort(xy[:, 0] + x_count * xy[:, 1]), np.arange(16))
            for top in (0, 2, 16, 18):
                ids2 = start + top + np.array([0, 1, 8, 9])
                bins = (2 * a[ids2, :2]).astype(int)
                np.testing.assert_array_equal(np.sort(bins[:, 0] + 2 * bins[:, 1]), np.arange(4))
        sparse = np.array([3, 10, 28, 31, 39])
        self.assertEqual(strata(sparse, 7, np.random.default_rng(2)).shape, (5, 3))
        self.assertEqual(strata(sparse[:0], 7, np.random.default_rng(2)).shape, (0, 3))

    def test_rounding_at_final_stratum(self):
        class UpperEdge:
            def integers(self, maximum, size):
                return np.full(size, maximum - 1, dtype=int)

            def random(self, size):
                return np.full(size, np.nextafter(1.0, 0.0))

        points = strata(np.array([0]), 3, UpperEdge())
        self.assertTrue((points < 1).all())

    def test_lamp_selection_uses_power_and_surface_area(self):
        room, _ = booth(0.9, None)
        tri = room.tris.copy()
        tri[0, :, 3] = [-0.5, -0.5, -0.5]
        tri[1, :, 3] = [-1.0, -1.0, -1.0]
        tri[1, 1, :3] *= 3
        lights = LuminousFaces(tri)
        np.testing.assert_allclose(lights.cdf, [1 / 7, 1])
        np.testing.assert_allclose(lights.area_pdf, [2 / 7, 4 / 7])

    def test_cosine_distribution_including_both_poles(self):
        points = strata(np.arange(128**2), 128, np.random.default_rng(42))
        for axis in ([0, 1, 0], [1, 0, 0], [-0.12, -0.75, 0.6], [0, -1, 0], [0, -1e-8, -1]):
            n = np.asarray(axis) / np.linalg.norm(axis)
            directions = hemisphere(np.tile(n, (len(points), 1)), points)
            np.testing.assert_allclose(np.linalg.norm(directions, axis=1), 1, atol=1e-12)
            np.testing.assert_allclose(directions @ n, np.sqrt(1 - points[:, 0]), atol=1e-12)
            np.testing.assert_allclose(directions.mean(0), n * (2 / 3), atol=0.004)
            np.testing.assert_allclose(
                directions.T @ directions / len(points), (np.eye(3) + np.outer(n, n)) / 4, atol=0.006
            )

    def test_no_lights_and_collapsed_faces(self):
        tri = np.zeros((4, 3, 4), dtype=np.float32)
        self.assertFalse(LuminousFaces(tri))
        tri[:, :, -1] = -2
        self.assertFalse(LuminousFaces(tri))
        tri[2, :, :3] = np.eye(3)
        lights = LuminousFaces(tri)
        self.assertTrue(lights)
        np.testing.assert_array_equal(lights.ids, [2])
        self.assertTrue(np.isfinite(lights.area_pdf).all())
