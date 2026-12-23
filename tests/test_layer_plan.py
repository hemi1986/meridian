"""Check that adding modest accessories does not destroy texture detail."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from test_plate import make_scene
from test_skin import actor, create_model, cutout

from meridian.glb import Material, layer_plan
from meridian.project import Project
from meridian.render import Profile, Renderer


class TexturePools(unittest.TestCase):
    @staticmethod
    def scene(*sizes):
        model = SimpleNamespace(image_sizes=[(n, n) for n in sizes] + [(8192, 8192)])
        return [SimpleNamespace(model=model, maps={"base": i} if n else {}) for i, n in enumerate(sizes)]

    def test_unused_image_and_empty_scene(self):
        self.assertEqual(layer_plan([], 4096), ((1, []), (1, [])))
        self.assertEqual(layer_plan(self.scene(0, 128), 4096), ((128, [0, 1]), (1, [])))

    def test_hero_and_small_accessories(self):
        scene = self.scene(128, 4096, *([512] * 33))
        (width, rest), detail = layer_plan(scene, 8192)
        self.assertEqual((width, detail), (512, (4096, [1])))
        self.assertEqual(rest, [0] + list(range(2, 35)))
        self.assertEqual(layer_plan(scene, 2048)[1], (2048, [1]))
        self.assertEqual(layer_plan(scene, 512)[1], (1, []))

    def test_coverage_and_limits(self):
        scene = self.scene(*([1024, 2048, 4096, 0] * 32))
        for cap in (256, 1024, 2048, 4096, 8192):
            a, b = layer_plan(scene, cap)
            self.assertEqual(sorted(a[1] + b[1]), list(range(len(scene))))
            for width, layers in (a, b):
                self.assertLessEqual(width, cap)
                self.assertLessEqual(width * width * len(layers), 16 * 1024**2)
        self.assertEqual(layer_plan(scene, 2048)[1], (2048, [2, 6, 10, 14]))

    def test_material_extras_are_optional_and_bounded(self):
        basic = Material(None, {})
        self.assertEqual((basic.coat, basic.fiber, basic.scatter), (0.0, 0.0, 0.0))
        for field, value in [
            ("fiber", 1.01),
            ("scatter_mm", -1),
            ("coat", True),
            ("scatter_mm", float("nan")),
            ("coat", "1"),
        ]:
            with self.assertRaises(ValueError):
                Material(None, {"extras": {"meridian": {field: value}}})

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_diffusion_depth_and_replay(self):
        def surface(doc, add):
            cutout(doc, add)
            doc["materials"][0].update(extras={"meridian": dict(coat=0.52, fiber=0.45, scatter_mm=11)})

        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source = root / "assets/references/test.glb"
            source.parent.mkdir(parents=True)
            create_model(source, surface)
            make_scene(root, source, [actor()], 25, role="mesh")
            p = Project(root)
            with Renderer(p, Profile(height=144, samples=2, rays=64, atlas=1024, gi="path")) as r:
                self.assertTrue(r.diffusion)
                a = r.frame(0, linear=True)
                field = np.frombuffer(r.scatter.read(), np.float16).reshape(-1, 4)
                self.assertTrue(np.isfinite(field).all())
                self.assertGreater(field[:, 3].max(), 0.14)
                self.assertEqual(field[:, 3].min(), 0)
                r.frame(12)
                self.assertTrue(np.isfinite(a).all())
                np.testing.assert_array_equal(a, r.frame(0, linear=True))
