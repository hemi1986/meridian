"""An annotated study can yield a physically consistent but deliberately simple first set."""

import math
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from meridian.blockout import Blockout, blockout, measure
from meridian.briefing import prepare
from meridian.io import HOME, read, write_yaml
from meridian.project import Project
from meridian.ruler import Ruler, orient
from meridian.staging import stage


class Survey(unittest.TestCase):
    def setUp(self):
        self.size = (960, 640)
        self.eye = np.array([-6.0, 1.65, 8.0])
        self.origin = np.array([479.5, 319.5])
        self.rotation = np.array([[0.8, 0, 0.6], [0, -1.0, 0], [0.6, 0, -0.8]])
        self.focal = 680.0

        def uv(x, y, z):
            local = self.rotation @ (np.array([x, y, z]) - self.eye)
            return list(self.origin + self.focal * local[:2] / local[2])

        self.data = dict(
            version=1,
            source="r123456",
            target="column",
            x_lines=[uv(-2, y, z) + uv(3, y, z) for y, z in [(0, 2), (3.1, -1.4), (1.2, -2)]],
            z_lines=[uv(x, y, -3) + uv(x, y, 2) for x, y in [(2, 0), (-1, 2.4), (2, 3.8)]],
            y_lines=[uv(x, 0, z) + uv(x, 3.8, z) for x, z in [(0, 0), (-1, -1)]],
            scale=dict(base=uv(0, 0, 0), top=uv(0, 3.1, 0), basis="assumed", height_m=3.1),
            pins=dict(
                upper=dict(pixel=uv(2, 3.4, 1), above="right"),
                left=dict(pixel=uv(-1, 3.1, -2), plane="datum"),
                right=dict(pixel=uv(2, 3.1, 1), plane="datum"),
                hidden=dict(pixel=uv(-1, 1.3, 1), x="left"),
                front=dict(pixel=uv(-1, 2, 1), z="right"),
            ),
            blocks=dict(
                column=dict(at="origin", span=[0.3, 0.3], top="datum"),
                roof=dict(at="left", opposite="right", base="datum", top="upper"),
            ),
            checks=dict(far=dict(x="right", z="left", level="upper", pixel=uv(2, 3.4, -2))),
            max_error_px=0.1,
        )

    def evaluate(self):
        return measure(Blockout.model_validate(self.data), self.size)

    def test_exact_vertical_scale_orthogonal_planes_and_missing_foot(self):
        for fov in (None, math.degrees(2 * math.atan(320 / 680))):
            self.data["fov"] = fov
            report = self.evaluate()
            self.assertTrue(report["ok"], report["issues"])
            self.assertTrue(report["assumed"])
            self.assertLess(report["controls"]["far"]["error_px"], 1.0e-6)
            self.assertAlmostEqual(report["camera"]["focal_px"], self.focal)
            np.testing.assert_allclose(report["eye"], self.eye, atol=1.0e-8)
            np.testing.assert_allclose(report["pins"]["hidden"], [-1, 1.3, 1], atol=1.0e-8)
            np.testing.assert_allclose(report["pins"]["front"], [-1, 2, 1], atol=1.0e-8)
            np.testing.assert_allclose(report["boxes"][1]["params"]["size"], [3, 0.3, 3], atol=1.0e-8)
            self.assertEqual(report["overlaps"], [])
            self.assertGreater(report["plane_m_per_px"]["left"], 0)
        self.data["scale"]["height_m"] *= 2
        scaled = self.evaluate()
        self.assertTrue(scaled["ok"])
        np.testing.assert_allclose(scaled["eye"], self.eye * 2, atol=1.0e-8)
        np.testing.assert_allclose(scaled["pins"]["hidden"], [-2, 2.6, 2], atol=1.0e-8)

    def test_controls_cannot_fit_lens_or_reuse_clicked_points(self):
        before = self.evaluate()
        self.data["checks"]["far"]["pixel"][0] += 40
        after = self.evaluate()
        self.assertFalse(after["ok"])
        np.testing.assert_array_equal(before["eye"], after["eye"])
        self.assertAlmostEqual(after["controls"]["far"]["error_px"], 40.0)
        self.data["checks"]["far"]["pixel"] = self.data["x_lines"][0][:2]
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.evaluate()

    def test_detect_overlap_plane_conflict_and_ambiguous_pins(self):
        self.data["blocks"]["column"]["top"] = "upper"
        self.assertEqual(self.evaluate()["overlaps"][0]["b"], "roof")
        self.data["pins"]["bad"] = dict(pixel=[0, 0], x="origin", z="datum")
        with self.assertRaisesRegex(ValueError, "one plane"):
            self.evaluate()
        self.data["pins"]["bad"] = dict(pixel=[0, 0], plane="bad")
        with self.assertRaisesRegex(ValueError, "circular"):
            self.evaluate()

    def test_unsuitable_photograph_rejects_bad_lines_and_depth(self):
        x, z = self.data["x_lines"], self.data["z_lines"]
        l = orient([x, [], z], self.size)
        with self.assertRaisesRegex(ValueError, "at least 8 pixels"):
            Ruler(l, self.size, [10, 20], [10, 21], 1.0)
        gauge = self.data["scale"]
        ruler = Ruler(l, self.size, gauge["base"], gauge["top"], 3.1)
        with self.assertRaisesRegex(ValueError, "parallel"):
            ruler.plane(self.origin, 1, 0)
        with self.assertRaisesRegex(ValueError, "intersect"):
            ruler.plane([350, 40], 1, 0)
        with self.assertRaisesRegex(ValueError, "outside"):
            ruler.ray([960, 0])
        with self.assertRaisesRegex(ValueError, "separated"):
            orient([[x[0], x[0]], [], z], self.size)
        with self.assertRaisesRegex(ValueError, "unstable"):
            orient([[[60, 200, 600, 200], [60, 300, 600, 300]], [], z], self.size)

    def test_real_annotations_and_separate_staged_survey(self):
        data = Blockout.model_validate(read(HOME / "fixtures/laststop/blockout.yaml"))
        doc = measure(data, (1280, 889))
        self.assertTrue(doc["ok"])
        self.assertTrue(doc["assumed"])
        self.assertEqual(len(doc["boxes"]), 14)
        self.assertLess(max(v["error_px"] for v in doc["controls"].values()), 6)
        self.assertEqual(doc["overlaps"], [])
        self.assertGreater(doc["plane_m_per_px"]["pump-c"], 0.5)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            shutil.copyfile(HOME / "docs/lark.png", folder / "image.png")
            source = prepare(HOME / "fixtures/laststop/Storyboard.md", folder / "intro", images=folder)
            spec = HOME / "fixtures/laststop/lights.yaml"
            result = blockout(source["brief"], spec, folder / "layout")
            self.assertTrue(result["ok"])
            self.assertEqual(result["blocks"], 8)
            self.assertLess(result["worst_check_px"], 2.0)
            self.assertFalse(list((folder / "layout").rglob("*.png")))
            rendered = read(result["report"])
            self.assertEqual(rendered["sha256"], read(source["brief"])["studies"][0]["sha256"])
            self.assertIn("assets/references/", result["viewer"].read_text("utf8"))
            staged = stage(result["board"], folder / "film", cache=folder / "cache")
            self.assertTrue(staged["ok"])
            self.assertEqual(staged["frames"], 48)
            p = Project(folder / "film/sets/site", folder / "cache")
            c = p.rig.camera(0)
            np.testing.assert_allclose(c.eye, rendered["eye"], atol=1.0e-7)
            np.testing.assert_allclose(
                np.array([c.right, -c.up, c.ahead]), rendered["camera"]["rotation"], atol=1.0e-7
            )
            bad = read(spec)
            bad["checks"]["middle-light"]["pixel"][1] += 25
            write_yaml(folder / "fail.yaml", bad)
            red = blockout(source["brief"], folder / "fail.yaml", folder / "draft")
            self.assertFalse(red["ok"])
            self.assertTrue(red["viewer"].exists())
            self.assertFalse((folder / "draft/board.yaml").exists())
            self.assertFalse((folder / "draft/venue.yaml").exists())
            photo = next((folder / "intro/assets/references").iterdir())
            photo.write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "changed"):
                blockout(source["brief"], spec, folder / "changed")
