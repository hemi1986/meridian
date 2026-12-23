"""Small offline silhouettes with known dimensions, independent of the mesh rasterizer."""

import tempfile
import unittest
from pathlib import Path

import jsonschema
import numpy as np
from PIL import Image, ImageDraw

from meridian.fit_views import PropFit, Resection, calibrate
from meridian.fitting import fit_prop
from meridian.forge import Prop
from meridian.io import checksum, read, write_yaml
from meridian.kit import build_prop, kit_schema


class FitProp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.front = self.view("front", 0, 40)
        self.side = self.view("side", 90, 20)
        self.finish = dict(surface="phenolic", color="a23311", edge_mm=0)
        self.recipe = dict(
            version=1,
            title="Plate <A>",
            parameters=dict(width=0.3, depth=0.2),
            finishes=dict(shell=self.finish),
            parts=dict(block=dict(finish="shell", shape=dict(kind="box", size=["$width", 0.6, "$depth"]))),
            anchors=dict(right=dict(pos=[dict(param="width", factor=0.5, offset=0.01), 0, 0])),
        )
        write_yaml(self.root / "start.yaml", self.recipe)
        self.plan = dict(
            version=1,
            recipe="start.yaml",
            vary=dict(width=[0.2, 0.6], depth=[0.1, 0.3]),
            budget=13,
            views=[self.front, self.side],
        )
        self.front["points"] = dict(right=[84.5, 63.5])

    def view(self, name, yaw, width):
        image = Image.new("RGBA", (128, 128))
        ImageDraw.Draw(image).rectangle((64 - width // 2, 34, 63 + width // 2, 93), fill="white")
        image.save(self.root / (name + ".png"))
        return dict(
            id=name,
            purpose="holdout" if yaw else "fit",
            image=name + ".png",
            credit="Test",
            camera=dict(
                kind="ortho", origin_px=[63.5, 63.5], yaw=yaw, ruler=[[0, 0], [100, 0]], length_m=1
            ),
            min_iou=0.99,
            max_contour_px=1,
        )

    def run_fit(self, name, plan):
        write_yaml(self.root / "plan.yaml", plan)
        return fit_prop(self.root / "plan.yaml", self.root / name)

    def test_metric_fit_rebuild_and_withheld_pixels_never_steer_search(self):
        first = self.run_fit("first", self.plan)
        self.assertTrue(first["verified"])
        self.assertTrue(first["depth_estimated"])
        self.assertAlmostEqual(first["parameters"]["width"], 0.4)
        self.assertLessEqual(first["trials"], 13)
        self.assertEqual(read(first["report"])["search"]["no_observed_effect"], ["depth"])
        self.assertNotIn("<A>", first["review"].read_text("utf-8"))
        self.assertFalse((first["review"].parent / "front.png").exists())
        rebuilt = build_prop(first["recipe"], self.root / "rebuilt.mprop")
        self.assertEqual(rebuilt["sha256"], checksum(first["prop"]))
        self.view("side", 90, 44)
        second = self.run_fit("second", self.plan)
        self.assertFalse(second["ok"])
        self.assertFalse(second["verified"])
        self.assertEqual(checksum(first["prop"]), checksum(second["prop"]))
        self.assertEqual(read(first["report"])["search"], read(second["report"])["search"])

    def test_trace_builds_real_geometry_from_alpha_and_uses_side_depth(self):
        self.front.pop("points")
        self.side["purpose"] = "fit"
        trace = dict(view="front", title="Profile", depth_m=0.1, finish=self.finish)
        plan = dict(version=1, trace=trace, views=[self.front])
        single = self.run_fit("single", plan)
        self.assertTrue(single["ok"] and single["depth_estimated"])
        self.assertFalse(single["verified"])
        result = self.run_fit(
            "multi", dict(plan, views=[self.front, self.side], vary=dict(depth=[0.05, 0.45]))
        )
        self.assertTrue(result["ok"])
        self.assertFalse(result["depth_estimated"])
        model = Prop(result["prop"])
        np.testing.assert_allclose(np.ptp(model.v[:, :3], axis=0), [0.4, 0.6, 0.2], atol=1e-6)
        self.assertAlmostEqual(model.info.anchors["front"].pos[2], 0.1)
        with Image.open(self.root / "front.png") as original:
            image = original.copy()
        image.putpixel((64, 64), (0, 0, 0, 0))
        image.save(self.root / "front.png")
        with self.assertRaisesRegex(ValueError, "holes"):
            self.run_fit("hole", plan)
        self.assertFalse((self.root / "hole").exists())

    def test_duplicate_view_limits_and_offline_example_schema(self):
        duplicate = dict(self.front, id="check", purpose="holdout")
        result = self.run_fit("dupe", dict(self.plan, views=[self.front, duplicate]))
        self.assertFalse(result["verified"])
        self.assertIn("duplicate_reference", read(result["report"])["views"][1]["failures"])
        for bad in [
            dict(recipe="../missing.yaml"),
            dict(vary=dict(fail=[0, 1])),
            dict(views=[self.side]),
            dict(budget=4),
        ]:
            with self.assertRaises(ValueError):
                self.run_fit("bad", {**self.plan, **bad})
            self.assertFalse((self.root / "bad").exists())
        fixture = Path(__file__).resolve().parents[1] / "fixtures/fitting"
        spec = PropFit.model_validate(read(fixture / "Fit.yaml"))
        jsonschema.validate(read(fixture / spec.recipe), kit_schema())

    def test_survey_marks_recover_metric_camera(self):
        marks = [dict(pos_m=[x, y, 0], px=[63.5 + 32 * x, 63.5 - 32 * y]) for x in (-1, 1) for y in (-1, 1)]
        c = calibrate(Resection(kind="solve", marks=marks, vertical_fov_deg=90), (128, 128))
        np.testing.assert_allclose(c.project([0.5, 0.25, 1]), [95.5, 47.5], atol=1e-5)
