"""An agent and a human should measure the same generated component."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from meridian.catalog import recipe
from meridian.geo import X, Y, Z
from meridian.indexer import ANGLES, catalogue, placement
from meridian.io import checksum, read
from meridian.spec import Object


class Indexer(unittest.TestCase):
    def test_axes_project_in_the_advertised_direction(self):
        points = np.array([[-3, -4, -5], [3, 4, 5]], dtype="f")
        for key, right, upward in (("front", X, Y), ("right", -Z, Y), ("top", X, -Z)):
            _, transform = placement(points, ANGLES[key])
            np.testing.assert_allclose(transform[:2, 3], [0.5, 0.5])
            self.assertGreater(transform[0, :3] @ right, 0)
            self.assertLess(transform[1, :3] @ upward, 0)

    def test_detail_choices_and_thin_parts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "parts"
            result = catalogue(root, "layby.pavement@1,layby.pump@1,kit.solid@1")
            slab, pump, block = read(result["manifest"])["assets"]
            self.assertEqual(pump["refinement"], "layby.pump@2")
            self.assertIn("enamel", pump["finish_slots"])
            self.assertNotIn("light", pump["finish_slots"])
            self.assertIsNone(block["refinement"])
            self.assertEqual(block["finish_slots"], {"paint": 0})
            for name, view in slab["views"].items():
                self.assertEqual(view["tilt_deg"], 9 if name in ("front", "right") else 0)
                with Image.open(root / view["image"]) as image:
                    self.assertGreater(image.getchannel("A").getextrema()[1], 230)

    def test_front_plate_and_sockets_are_aligned_with_real_geometry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "parts"
            result = catalogue(root, "street.second@1,kit.cable@1,library.actor@1,street.second@1")
            self.assertEqual((result["assets"], result["illustrated"]), (3, 2))
            index = read(result["manifest"])
            hand, cable, actor = index["assets"]
            self.assertEqual(set(hand["views"]), set(ANGLES))
            self.assertEqual(cable["required"], ["points", "radius"])
            for part in (cable, hand):
                config = Object.model_validate(part["object"])
                recipe(config.asset).schema.model_validate(config.params)
                for view in part["views"].values():
                    path = root / view["image"]
                    self.assertEqual(checksum(path), view["sha256"])
                    with Image.open(path) as im:
                        self.assertEqual(list(im.size), index["size"])
                        self.assertGreater(im.getchannel("A").getextrema()[1], 230)
            self.assertEqual(actor["views"], {})
            self.assertNotIn("object", actor)
            self.assertIn("source", actor["required"])
            np.testing.assert_allclose(hand["size_m"], [0.094, 0.604, 0.011], atol=1e-5)
            cam = hand["views"]["front"]["project"]
            tip = np.array(cam) @ [*hand["anchors"]["tip"]["pos"], 1]
            self.assertAlmostEqual(tip[0], 0.5, places=4)
            self.assertLess(tip[1], 0.2)
            self.assertGreater(tip[1], 0)
            html = result["viewer"].read_text("utf-8")
            self.assertNotIn("/*DATA*/", html)
            self.assertIn("street.second@1", html)
            with self.assertRaisesRegex(ValueError, "new folder"):
                catalogue(root, "kit.solid@1")
            bad = root.parent / "unknown"
            with self.assertRaisesRegex(ValueError, "unknown asset"):
                catalogue(bad, "../missing")
            self.assertFalse(bad.exists())
