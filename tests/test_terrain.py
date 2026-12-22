"""Ground placement, real supports, surface samples and repeatability."""

import unittest

import numpy as np
from test_engine import Sandbox

from meridian import geo
from meridian.design import design
from meridian.generators import landscape as land
from meridian.generators import rural
from meridian.generators.finishes import CANOPY, CEDAR, SLATE, WASHI
from meridian.io import HOME, read, write_yaml
from meridian.scenery import reserve_terrace


class Relief(unittest.TestCase):
    def test_support_uses_rendered_triangles_including_channel_and_path(self):
        for detail, extent in [(1, 12.0), (2, 52.0), (3, 70.0)]:
            p = land.Ground(
                detail=detail,
                extent=extent,
                pads=[(-6, 3, 1.31, 2.98, 1.9)],
                paths=[(-4, 3, -9, 6, 1.34)],
            )
            v, f = geo.build(land.ground, 45, **p.model_dump())
            n = len(land.terrain_axis(extent, detail))
            # Deliberately use the emitted triangles rather than sampling the
            # height function or duplicating the grid's interpolation logic.
            count = 2 * (n - 1) ** 2
            rng = np.random.default_rng(907)
            sample = np.r_[0, 1, count - 2, count - 1, rng.integers(count, size=610)]
            face = v[f[sample], :3].astype(float)
            weights = rng.dirichlet([1, 1, 1], size=len(face))
            x, y, z = (weights[..., None] * face).sum(axis=1).T
            np.testing.assert_allclose(land.surface_height(p, x, z), y, atol=1e-5, rtol=1e-6)
            self.assertAlmostEqual(float(land.surface_height(p, -extent, extent)), v[0, 1], places=5)
        with self.assertRaisesRegex(ValueError, "extent"):
            land.surface_height(p, [0, extent + 0.001], np.zeros(2))

    def test_rotated_porch_follows_ravine_with_connected_timber_and_buried_stone(self):
        spec = rural.House(bays=3, depth=2, detailed=False)
        site = land.Ground(
            course=land.Channel(x=-2.69, bend=0.11, z=0.0),
            pads=[(0, -1.08, 2.5, 5, 6)],
        )
        pos = [0, 2.5 + rural.LIFT, 0]
        yaw = 9
        drops = rural.foundation(site, spec, pos, yaw)
        self.assertGreater(max(drops), 3.2)
        self.assertEqual(min(drops), 0.0)
        points = rural.foot_points(spec.bays, spec.depth)
        before, _ = geo.build(rural.house, 7087, **spec.model_dump())
        v, _ = geo.build(rural.house, 7087, **dict(spec.model_dump(), footings=drops))
        # Moving the stones and adding piers cannot advance the random
        # stream for the roof, torn screens or dressing.
        np.testing.assert_array_equal(v[v[:, 1] > 0.1], before[before[:, 1] > 0.1])
        for (x, y, z), shift in zip(points[:-1], drops[:-1], strict=True):
            if shift < 0.5:
                continue
            at = np.hypot(v[:, 0] - x, v[:, 2] - z) < 0.25
            timber = v[at & (v[:, 11] == CEDAR), 1]
            rock = v[at & (v[:, 11] == SLATE), 1]
            self.assertLess(float(rock.min()), y - shift)
            self.assertGreater(float(rock.max()), float(timber.min()))
            self.assertLess(float(rock.max()), y - shift + 0.28)
            self.assertTrue(np.any((timber < -0.17) & (timber >= -0.24)))

    def test_manual_support_payload_is_bounded_and_matches_the_bay_count(self):
        self.assertEqual(len(rural.House(bays=7, footings=[0.0] * 25).footings), 25)
        for values in ([1], [float("nan")] * 19, [-0.01] * 19, [18.1] * 19, [1] * 25):
            with self.assertRaises(ValueError):
                rural.House(footings=values)
        p = land.Ground(pads=[(0, 0, 0, 8, 8)], course=None)
        for height, problem in ((-1, "intersects"), (21, "18 m")):
            with self.assertRaisesRegex(ValueError, problem):
                rural.foundation(p, rural.House(), [0, height, 0], 0)

    def test_minimum_offset_and_deterministic_tie_break(self):
        lot = (0, 0, 3, 2, 2)
        lower = (-1, (0, 0, 1, 2, 2))
        self.assertEqual(reserve_terrace(lot, [lower], 14), (-4 - land.SHOULDER, 0, 3, 2, 2))
        untouched = (10, 0, 3, 2, 2)
        self.assertEqual(reserve_terrace(untouched, [lower], 14), untouched)
        with self.assertRaisesRegex(ValueError, "no open terrace"):
            reserve_terrace(lot, [lower], 6)
        with self.assertRaisesRegex(ValueError, "larger"):
            reserve_terrace(lot, [], 1.5)


class SurfaceDetail(unittest.TestCase):
    def test_paper_has_unoccluded_samples_in_each_cell_of_distant_and_near_screens(self):
        for close in (False, True):
            v, _ = geo.build(
                rural.paper_screen, 81, width=0.86, wood="64482c", paper="d1bc9a", wear=0, detailed=close
            )
            paper = v[v[:, 11] == WASHI]
            width = (0.86 - 0.064) / 4
            height = 1.661 / 7
            for i in range(4):
                for j in range(7):
                    center = ((i - 1.5) * width, 0.338 + (j + 0.5) * height)
                    interior = np.abs(paper[:, :2] - center) < [0.26 * width, 0.26 * height]
                    self.assertGreaterEqual(interior.all(axis=1).sum(), 4)

    def test_cedar_sprays_connected_and_pinned(self):
        params = dict(
            origin=np.array([[0, 3, 0], [1, 4, 2]]),
            direction=np.array([[1, -0.5, 0], [0, 0.27, 1]]),
            radius=np.array([1.37, 0.38]),
            pigment=np.array([[0.19, 0.28, 0.08]] * 2),
            teeth=6,
        )
        v, f = geo.build(land.fans, 9742, **params)
        self.assertTrue((v[:, 11] == CANOPY).all())
        self.assertTrue(((0 <= v[:, 7]) & (v[:, 7] <= 1)).all())
        self.assertEqual(int((v[:, 7] == 0).sum()), 4)
        self.assertEqual(len(np.unique(f)), len(v))
        np.testing.assert_allclose(np.linalg.norm(v[:, 3:6], axis=1), 1, atol=1e-6)
        for actual, replay in zip((v, f), geo.build(land.fans, 9742, **params), strict=True):
            np.testing.assert_array_equal(actual, replay)
        # A detached spray would not share an edge or tip with a pinned point.
        connected = v[:, 7] == 0
        for _ in range(12):
            connected[f[connected[f].any(axis=1)]] = True
        self.assertTrue(connected.all())


class HouseLayout(Sandbox):
    def test_seven_houses_have_ground_contact_and_preserve_the_lead_camera_target(self):
        page = HOME / "fixtures/valley/Storyboard.md"
        for seed in (0, 52, 209):
            guide = dict(seed=seed, density="rich", objects={"house": {"count": 7}})
            file = self.root / "adjust.yaml"
            write_yaml(file, guide)
            out = self.root / str(seed)
            design(page, out, name="ame", guide=file, draft_only=True)
            plan = read(out / "design.json")
            audit = plan["objects"]
            self.assertEqual(audit["house"]["pos"], [0, 0, 0])
            self.assertEqual(plan["targets"]["shot-004"], "house:inside")
            venue = {item["id"]: item for item in read(out / "venue.yaml")["objects"]}
            site = land.Ground.model_validate(venue["ground"]["params"])
            for index in range(1, 8):
                name = "house" if index == 1 else f"house-{index}"
                entry, loc = venue[name], audit[name]
                spec = rural.House.model_validate(entry["params"])
                self.assertEqual(loc["params"], entry["params"])
                self.assertEqual(entry.get("pos", [0, 0, 0]), loc["pos"])
                feet = rural.foot_points(spec.bays, spec.depth)
                if spec.footings:
                    feet[:, 1] -= spec.footings
                x, y, z = (feet @ geo.RY(np.deg2rad(loc["yaw"])).T + loc["pos"]).T
                error = y - land.surface_height(site, x, z)
                self.assertLess(float(error.max()), 0.046)
                self.assertGreater(float(error.min()), -0.29)
                self.assertEqual(loc["foundation"]["contacts"], len(feet))
                self.assertEqual(loc["foundation"]["extended"], sum(d > 0 for d in spec.footings))
