"""Motion, restart and ray geometry of cloth share a single timeline. No graphics device."""

import numpy as np
from test_engine import Sandbox

from meridian.cloth import Fabric
from meridian.deformation import Deformed
from meridian.io import HOME
from meridian.project import Project
from meridian.timing import sheet


class ClothTests(Sandbox):
    def flag(self, name="flag", **params):
        obj = dict(
            id=name,
            asset="set.cloth@1",
            seed=4,
            params=dict(size=[1.6, 1], resolution=12, settle_s=0.25, **params),
        )
        self.story["objects"].append(obj)
        return obj

    def test_seek_across_cuts_and_moving_hoist(self):
        self.story["environment"]["weather"] = dict(wind=[4, 1.5])
        self.story["shots"][1]["frames"] = 92
        self.story["objects"][0]["motion"] = dict(
            type="path", keys=[dict(frame=0), dict(frame=22, pos=[0, 0.6, 0])]
        )
        self.flag(notch=0.27, fly_ratio=0.74)["attach"] = "housing"
        p = self.project()
        c = p.rig.cloths["flag"]
        last = c.points(102.25)
        before = c.points(11.25)
        np.testing.assert_allclose(before[c.free == 0], c.flat[c.free == 0], atol=1e-6)
        self.assertAlmostEqual(p.rig.matrices(22)["flag"][1, 3], 0.6)
        self.assertGreater(np.max(np.abs(last - before)), 0.03)
        self.assertLess(np.max(np.abs(c.points(48) - c.points(47.999))), 0.001)
        # Reopening restores the actual end velocities from disk, even out of order.
        fresh = self.project().rig.cloths["flag"]
        np.testing.assert_array_equal(fresh.points(102.25), last)
        np.testing.assert_array_equal(fresh.points(11.25), before)
        fresh.cache = None
        np.testing.assert_array_equal(fresh.solve(2)[12], c.points(102))

    def test_corner_pins_floor_and_refit(self):
        self.story["environment"]["weather"] = dict(wind=[0, 1])
        self.flag(pin="corners", span=0.9, floor_y=-0.88)
        self.flag("copy", pin="corners", span=0.9, floor_y=-0.88)
        p = self.project()
        p.compile()
        self.assertNotEqual(p.draws["flag"].key, p.draws["copy"].key)
        d = Deformed.from_project(p, "flag")
        d.update(12.5)
        v = d.v[:, :3]
        self.assertGreaterEqual(v[:, 1].min(), -0.88001)
        np.testing.assert_allclose(v[[0, 12]], [[0, 0, 0], [1.44, 0, 0]], atol=1e-6)
        np.testing.assert_allclose(np.linalg.norm(d.v[:, 3:6], axis=1), 1, atol=1e-5)
        center, radius = d.bounds()
        self.assertTrue(np.all(np.abs(v - center) <= radius))
        np.testing.assert_array_equal(v, p.rig.cloths["flag"].points(12.5))

    def test_printed_group_and_timed_wind(self):
        p = Project(HOME / "fixtures/wind", self.root / "cache")
        self.assertEqual(len(p.fabric_prints), 2)
        tracks = {t["target"]: t for t in sheet(p)["tracks"] if t["kind"] == "cloth"}
        self.assertEqual([tracks[n]["keys"][0] for n in ("hana", "hana-b", "hana-c")], [38, 42, 46])
        cloth = p.rig.cloths["hana"]
        self.assertAlmostEqual(cloth.scale(49.5) / cloth.scale(38), 2.1)
        self.assertEqual(cloth.scale(61), cloth.scale(38))
        self.assertEqual(p.rig.cloths["crane"].scale(49.5), 1)
        vertices = np.zeros((len(cloth.flat), 12))
        vertices[:, 6:8] = cloth.uv.reshape(-1, 2)
        info = cloth.register(p, vertices)
        self.assertGreater(np.ptp(vertices[:, 8:11], axis=0).max(), 0.3)
        self.assertEqual(info[0, 2], 1 + p.fabric_prints.index((cloth.spec.print, cloth.spec.color)))
        self.assertEqual(info[0, 0], 0)

    def test_bad_cut_binding_and_cues(self):
        with self.assertRaisesRegex(ValueError, "left hoist"):
            Fabric(pin="top", notch=0.1)
        with self.assertRaisesRegex(ValueError, "overlap"):
            Fabric(gusts=[dict(frame=0, duration=12), dict(frame=10, duration=5)])
        self.flag(print="r123456")
        with self.assertRaisesRegex(ValueError, "role print"):
            self.project()
        self.story["choreography"] = dict(gusts=[dict(target="housing", duration=8)])
        with self.assertRaisesRegex(ValueError, "gust needs"):
            self.project()
