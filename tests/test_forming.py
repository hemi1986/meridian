"""The generic dies must stand on their own, without a location or a GPU."""

import unittest
from math import pi

import numpy as np

from meridian import forge, geo
from meridian.catalog import recipe
from meridian.generators import finishes as ft
from meridian.generators import forming as die
from meridian.generators import hardware as hw


def tool(name, seed=80, **params):
    item = recipe("kit." + name + "@1")
    mesh = geo.build(item.build, seed, **item.schema(**params).model_dump())
    forge.validate(*mesh)
    return mesh


def plane_area(x, y, r):
    return x * y - (4 - pi) * r**2


class Forming(unittest.TestCase):
    def assert_oriented(self, v, f):
        p = v[f, :3]
        normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        self.assertGreaterEqual((normal * v[f, 3:6].mean(1)).sum(1).min(), -1e-8)

    def assert_closed(self, v, f):
        # UV and smoothing seams may have distinct vertices. Each directed
        # edge of the physical solid needs exactly one opposite mate.
        k = np.unique(np.round(v[:, :3].astype(float), 6), axis=0, return_inverse=True)[1].reshape(-1)[f]
        edges = np.stack((k, np.roll(k, -1, axis=1)), axis=2).reshape(-1, 2)
        oriented, counts = np.unique(edges, axis=0, return_counts=True)
        self.assertEqual(counts.max(), 1)
        np.testing.assert_array_equal(oriented, np.unique(edges[:, ::-1], axis=0))

    def test_registered_tools_are_replayable_and_finite(self):
        for name in ("press", "punch", "loft", "turn", "belt", "neon", "slab", "letters"):
            with self.subTest(tool=name):
                v, f = tool(name)
                a, b = tool(name)
                np.testing.assert_array_equal(v, a)
                np.testing.assert_array_equal(f, b)
                self.assert_oriented(v, f)
                if name not in ("neon", "slab"):
                    self.assert_closed(v, f)

    def test_rolled_rounded_apertures_remove_material_from_both_faces(self):
        size = (1.34, 0.81, 0.053)
        openings = [(-0.237, 0, 0.427, 0.58, 0.087), (0.351, 0.074, 0.311, 0.249, 0.036)]
        v, f = tool("punch", size=size, holes=openings, corner=0.176, edge=0.013, segments=22)
        p = v[f, :3]
        area = plane_area(1.314, 0.784, 0.163) - sum(
            plane_area(w + 0.026, h + 0.026, r + 0.013) for _, _, w, h, r in openings
        )
        for side in (-1, 1):
            face = p[np.isclose(p[:, :, 2], side * 0.0265, atol=1.0e-7).all(1)]
            signed = np.cross(face[:, 1] - face[:, 0], face[:, 2] - face[:, 0])[:, 2] * side
            self.assertTrue((signed > 0).all())
            self.assertAlmostEqual(signed.sum() / 2, area, places=4)
        self.assert_closed(v, f)
        self.assert_oriented(v, f)
        for holes in (
            [(0, 0, 0.16, 0.17, 0.08)],
            [(0.58, 0.294, 0.13, 0.177, 0.034)],
            openings + [(-0.237, 0, 0.1, 0.132, 0.025)],
        ):
            with self.subTest(cuts=holes), self.assertRaises(ValueError):
                tool("punch", size=size, holes=holes, corner=0.176, edge=0.013)

    def test_wear_is_signed_metric_curvature_at_the_exact_radius(self):
        radii = {0.018: 0.5, 0.006: 0.75}
        for segments in (13, 33, 90):
            for r, expected in radii.items():

                def cylinder():
                    die.spin([(r, -0.126), (r, 0.126)], ft.LACQUER, "BADADA", segments)

                v, f = geo.build(cylinder, 17)
                k = ft.curvature(v, f)
                np.testing.assert_allclose(k, expected, rtol=6.0e-6)
                v[:, 3:6] *= -1
                np.testing.assert_allclose(ft.curvature(v, f), -k, rtol=6.0e-6)
        # Existing hardware keeps its UVs.
        v, f = tool("solid", shape="ellipsoid", surface="steel")
        self.assertFalse(ft.curvature(v, f).any())

    def test_metric_subdivision_and_seam(self):
        path = die.rail([[0, 0], [0.04, 0.02], [1, 0.2], [0.6, 0.59]], closed=True)
        np.testing.assert_array_equal(path[0], path[-1])
        uniform = die.equal_steps(path, 0.03)
        self.assertLessEqual(np.linalg.norm(np.diff(uniform, axis=0), axis=1).max(), 0.03001)
        p, n = die.perimeter(0.5, 0.2, 0.04, 9, 3)
        np.testing.assert_array_equal(p[0], p[-1])
        grid = np.stack([geo.coord(*p.T, z) for z in (0.0, 0.002, 0.154)])
        normal = die.normals(grid, loop=True)
        np.testing.assert_array_equal(normal[:, 0], normal[:, -1])
        self.assertGreater((normal[1, :, :2] * n).sum(1).min(), 0.995)
        with self.assertRaisesRegex(ValueError, "seam"):
            die.normals(grid[:, :-1], loop=True)
        with self.assertRaisesRegex(ValueError, "distinct"):
            die.rail([[0, 0], [0, 0], [1, 1]])
        for name, args in [
            ("loft", {"sections": [[0, 0.21, 0.23, 0.053, 0, 0], [0, 0.22, 0.33, 0.041, 0, 0]]}),
            ("press", {"corner": 0.331}),
            ("turn", {"bore": 0.109}),
            ("turn", {"stations": [[0.4, 0.15], [0.401, 0.3]]}),
            ("neon", {"bend": 0.0015}),
            ("neon", {"points": [[0, 0], [1, 0], [0.1, 0]]}),
            ("slab", {"tracks": [[1.8, 0, 0.213]]}),
            ("letters", {"text": "   "}),
        ]:
            with self.subTest(tool=name), self.assertRaises(ValueError):
                tool(name, **args)

    def test_belt_matches_each_wheel_and_has_true_tangent_spans(self):
        wheels = [(-0.18, 0.055, 0.086), (0, -0.105, 0.106), (0.188, 0.039, 0.061), (0, 0.122, 0.058)]
        p, n = die.belt_path(wheels)
        np.testing.assert_array_equal(p[0], p[-1])
        np.testing.assert_array_equal(n[0], n[-1])
        radii = np.array(wheels)
        gaps = np.linalg.norm(p[:, None] - radii[None, :, :2], axis=2) - radii[:, 2]
        np.testing.assert_allclose(gaps.min(axis=1), 0.0, atol=1.0e-14)
        self.assertEqual(len(set(np.argmin(gaps, axis=1))), 4)
        along = np.diff(p, axis=0)
        span = np.linalg.norm(along, axis=1) > 0.075
        self.assertEqual(span.sum(), 4)
        for normal in (n[:-1], n[1:]):
            np.testing.assert_allclose((along[span] * normal[span]).sum(1), 0.0, atol=1.0e-13)
        self.assert_closed(*tool("belt", wheels=wheels))
        for bad in (wheels[::-1], wheels + [(0, 0, 0.005)], [(0, 0, 0.1), (0.1, 0, 0.11)]):
            with self.assertRaises(ValueError):
                tool("belt", wheels=bad)

    def test_open_neon_terminals_and_elbow_on_closed_loop(self):
        item = recipe("kit.neon@1")
        for pts in [[(0, 0), (0.3, 0)], [(0, 0), (0.3, 0), (0.3, 0.4), (0, 0.4), (0, 0)]]:
            args = item.schema(points=pts)
            anchors = item.anchors(args)
            v, _ = tool("neon", points=pts)
            glass = v[v[:, 11] == hw.NEON, :3]
            for a in anchors.values():
                self.assertAlmostEqual(np.linalg.norm(glass - a.pos, axis=1).min(), args.radius, places=5)
        self.assertEqual(anchors["start"], anchors["end"])
        self.assertNotEqual(anchors["start"].pos, (0, 0, args.stand))

    def test_letters_have_open_counters_and_separate_dots(self):
        from meridian.generators.letterpress import outlines

        self.assertEqual([len(g) for g in outlines("B")], [3])
        self.assertEqual([len(g) for g in outlines(":")], [1, 1])
        for txt in ("ABCD 09", "GAS / OIL", "WAX: 0.39", "LARK BEND", "& @ # %"):
            v, f = tool("letters", text=txt)
            self.assert_closed(v, f)
            self.assert_oriented(v, f)
            self.assertAlmostEqual(v[:, 2].max(), 0.037)

    def test_sealer_fields_do_not_move_the_contact_plane(self):
        opts = dict(size=[1.91, 0.083, 1.429], tracks=[[-0.521, 0.075, 0.22], [0.521, 0.075, 0.22]])
        v, _ = tool("slab", **opts)
        j = v[:, 11] == ft.SEALER
        self.assertTrue(np.all(v[j, 1] == 0.0))
        self.assertTrue(np.all(v[j, 3:6] == geo.Y))
        self.assertGreater(v[j, 6].max(), 0.5)
        self.assertLess(v[j, 7].min(), -0.8)
        self.assertGreater(v[j, 7].max(), 0.8)
        u, _ = tool("slab", seed=94, **opts)
        self.assertFalse(np.array_equal(v[j, 6], u[j, 6]))
        np.testing.assert_array_equal(v[j, 7], u[j, 7])
        clean, _ = tool("slab", stains=0, **opts)
        self.assertFalse(clean[j, 6].any())
