import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from meridian.io import read
from meridian.pacing import limit_gpu
from meridian.render import Profile
from meridian.studyview import View
from tools.light_chart import FRAMES, LIGHTS, SURFACES, prepare
from tools.light_study import difference, observations, run, sample_at, witnesses


class LightStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.projects, cls.plan = prepare(cls.root / "test")

    def test_move_is_shared_and_materials_are_linear(self):
        projects = self.projects
        self.assertEqual(list(projects), list(LIGHTS))
        self.assertEqual(len(set(self.plan["camera_sha256"].values())), 1)
        self.assertEqual(len({p.identity for p in projects.values()}), 3)
        for p in projects.values():
            self.assertEqual(len(p.materials), len(SURFACES))
            for material, (level, metal, rough) in zip(p.materials, SURFACES.values(), strict=True):
                np.testing.assert_allclose(material.factor, level)
                self.assertAlmostEqual(metal, material.metal)
                self.assertAlmostEqual(rough, material.rough)
            self.assertLess(p.rig.camera(0).eye[0], p.rig.camera(FRAMES - 1).eye[0])

    def test_every_reading_stays_on_its_physical_surface(self):
        view = View(self.projects["sun"])
        pts = np.vstack(list(witnesses().values()))
        error = []
        for i in range(FRAMES):
            cam = view.p.rig.camera(i)
            rays = pts - cam.eye
            distance = np.linalg.norm(rays, axis=1)
            depth, _ = view.trace(cam.eye[None, :], rays / distance[:, None])
            error.append(np.abs(depth - distance).max())
        # Sphere probes lie on an analytic sphere while the fixture is triangulated.
        self.assertLess(max(error), 0.001)

    def test_projection_matches_camera_including_centres_and_vertical_sign(self):
        cam = self.projects["sun"].rig.camera(4)
        image = np.stack(np.meshgrid(np.arange(256), np.arange(144)), axis=-1)
        for pts in witnesses().values():
            chosen = pts[::61]
            expected = np.array([cam.project(p, 16 / 9)[:2] for p in chosen]) * [256, 144] - 0.5
            np.testing.assert_allclose(sample_at(cam, image, chosen), expected, atol=1e-10)
        with self.assertRaisesRegex(ValueError, "outside"):
            sample_at(cam, image, np.array([cam.eye - cam.ahead]))

    def test_temporal_metric_rejects_changes_but_removes_true_motion(self):
        ref = np.arange(1, 9, dtype=float).reshape(4, 1, 2)
        same = difference(ref, ref.copy())
        self.assertEqual(same["log_rmse"], 0)
        self.assertEqual(same["temporal_nits_rmse"], 0)
        static = ref.copy()
        static[..., 1] += 3
        self.assertEqual(difference(static, ref)["temporal_nits_rmse"], 0)
        static[::2, :, 1] -= 6
        self.assertEqual(difference(static, ref)["temporal_nits_rmse"], 6)
        with self.assertRaises(ValueError):
            difference(ref, np.repeat(ref, 2, axis=0))
        cam = self.projects["edge"].rig.camera(0)
        lin = np.full((144, 256, 3), 0.18)
        pq = np.zeros(lin.shape, dtype=np.uint16)
        pat = observations(cam, lin, pq)
        np.testing.assert_allclose(pat["polish"][:, 0], 0.18)
        np.testing.assert_equal(pat["polish"][:, 1], 0)
        lin[0, 0, 0] = np.inf
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            observations(cam, lin, pq)

    def test_plan_is_repeatable_without_a_context_and_preserves_user_files(self):
        prof = Profile(144, 3, 64, 1024, shutter=0, hdr=True)
        with patch("tools.light_study.Renderer", side_effect=AssertionError):
            fresh = run(self.root / "plan", prof, 5, False)
            self.assertEqual(fresh, self.plan)
            self.assertEqual(run(self.root / "plan", prof, 5, False), fresh)
            with self.assertRaisesRegex(ValueError, "reference"):
                run(self.root / "invalid", prof, 2, False)
            with self.assertRaisesRegex(ValueError, "empty"):
                run(self.root / "test", prof, 5, False)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_three_lights_replay_and_measure_all_targets(self):
        prof = Profile(144, 2, 64, 1024, shutter=0, hdr=True)
        with limit_gpu(14):
            result = run(self.root / "render", prof, 5, True)
        report = read(result["report"])
        self.assertTrue(report["valid"])
        self.assertTrue(result["preview"].is_file())
        for name in LIGHTS:
            item = report["results"][name]
            self.assertEqual(len(item["move"]["frames"]), FRAMES)
            for region, error in item["errors"].items():
                self.assertEqual(error["frames"], 7, region)
                self.assertGreaterEqual(error["temporal_log_rmse"], 0)
                self.assertGreater(error["points"], 100)
