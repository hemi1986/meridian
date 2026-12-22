import tempfile
import unittest
from pathlib import Path

import numpy as np

from meridian.io import HOME, dumps, read, write_yaml
from meridian.project import Project
from meridian.quality import spatial
from meridian.scout import distances, save_variant, scout


class Search(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.note = read(HOME / "fixtures/gauge.yaml")
        self.spec = self.root / "studio/scene.yaml"
        write_yaml(self.spec, self.note)
        self.p = Project(self.root)

    def test_ray_distance(self):
        eye = np.array([0.3, 0.3, 1.0])
        rays = np.array([[0.0, 0.0, -1.0], [0.0, 0.0, 1.0], [1, 1, -1]])
        nodes = np.array([[0, 0, -0.00001, 0, 1, 1, 0.00001, -1]], dtype="f4")
        tri = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]])
        d = distances(eye, rays, nodes, tri)
        self.assertAlmostEqual(d[0], 1.0)
        self.assertTrue((d[1:] > 1.0e18).all())

    def test_search_is_seekable(self):
        opts = dict(shot="shot-001", subject="housing", include=["hand", "glow"], pitch=8.0, yaw=-44.0)
        before = self.p.identity
        one = scout(self.p, **opts)
        two = scout(Project(self.root), **opts)
        self.assertEqual(dumps(one), dumps(two))
        self.assertTrue(one["ok"])
        self.assertGreaterEqual(one["landscape"]["probed"], 20)
        self.assertEqual(one["landscape"]["ranked"][0]["visible_min"], 1.0)
        result = save_variant(self.p, one["take"], self.root / "alternate")
        other = Project(result["folder"])
        self.assertEqual(Project(self.root).identity, before)
        self.assertNotEqual(other.identity, before)
        self.assertEqual(other.geometry, self.p.geometry)
        self.assertEqual(other.scene.shots[1], self.p.scene.shots[1])
        self.assertTrue(spatial(other, portrait=True)["ok"])

    def test_low_angle_keeps_pitch_during_search(self):
        opts = dict(shot="shot-001", subject="housing", include=["hand", "glow"], pitch=8.0, yaw=-24.0)
        paths = scout(self.p, **opts, pitch_arc=0)
        self.assertTrue(paths["ok"])
        for variant in ("landscape", "portrait"):
            self.assertEqual({p["auto"]["pitch"] for p in paths[variant]["ranked"]}, {8.0})
        with self.assertRaisesRegex(ValueError, "vertical search arc"):
            scout(self.p, **opts, pitch_arc=-1)

    def test_recheck_small_sign_without_defeating_a_real_cover(self):
        # The 17 × 31 grid sees only the centre of this plate.
        self.note["objects"] = [
            dict(id="housing", asset="kit.solid@1", params=dict(size=[0.118, 0.064, 0.012]))
        ]
        self.note["shots"] = [
            dict(
                id="check",
                frames=3,
                note="small plate",
                camera=dict(keys=[dict(t=t, eye=[0, 0, 2.4], aim=[0, 0, 0], fov=41) for t in (0, 1)]),
            )
        ]
        opts = dict(mode="hold", yaw=0, pitch=0, arc=0, pitch_arc=0, radius=0.62, fov=41)
        write_yaml(self.spec, self.note)
        result = scout(Project(self.root), "check", "housing", **opts)
        self.assertTrue(result["ok"])
        self.assertEqual(result["portrait"]["ranked"][0]["refined_frames"], 3)
        self.note["objects"].append(
            dict(id="cover", asset="kit.solid@1", pos=[0, 0, 0.62], params=dict(size=[0.4, 0.4, 0.04]))
        )
        write_yaml(self.spec, self.note)
        self.assertFalse(scout(Project(self.root), "check", "housing", **opts)["ok"])

    def test_occlusion_and_invalid_input(self):
        with self.assertRaises(ValueError):
            scout(self.p, "unknown", "housing")
        with self.assertRaises(ValueError):
            scout(self.p, "shot-001", "housing:missing")
        self.note["objects"].append(
            dict(
                id="wall",
                asset="kit.solid@1",
                params=dict(shape="box", size=[20, 20, 0.3]),
                pos=[0, 0, 1.0],
            )
        )
        write_yaml(self.spec, self.note)
        hidden = scout(Project(self.root), "shot-001", "housing", arc=0, yaw=0.0, pitch=0.0)
        self.assertFalse(hidden["ok"])
        self.assertEqual(3, hidden["landscape"]["rejected"]["obscured_or_small"])
        self.assertNotIn("take", hidden)
