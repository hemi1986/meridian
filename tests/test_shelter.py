"""Direct sky paths are checked independently of brightness in the final shot."""

import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.io import read, write_yaml
from meridian.proof import RainTest, review
from meridian.render import Profile, Renderer
from meridian.shelter import Coverage


class Shelter(Sandbox):
    def setUp(self):
        super().setUp()
        self.env = self.story["environment"]
        self.env["rain"] = dict(center=[0, 2, 0], size=[16, 6, 16], wind=[0, 0], speed=6, resolution=512)
        self.road = dict(id="road", asset="kit.solid@1", pos=[0, -0.05, 0], params=dict(size=[18, 0.1, 18]))
        self.cover = dict(id="cover", asset="kit.solid@1", pos=[0, 2.1, 0], params=dict(size=[2, 0.2, 2]))
        self.story["objects"] = [self.road, self.cover]
        self.story["shots"] = [
            dict(
                id="road",
                note="Hold steady",
                frames=12,
                camera=dict(keys=[dict(t=i, eye=[0, 1.17, 4], aim=[0, 0.5, -1], fov=41) for i in [0, 1]]),
            )
        ]
        self.rule = dict(
            id="wet", kind="rain", center=[0, 0.2, 0], size=[1, 1], grid=[5, 5], maximum=0, start=0, stop=12
        )

    def simulate(self, rule=None, ok=True):
        self.project()
        rules = self.root / "proof.yaml"
        write_yaml(rules, dict(version=1, fps=24, frames=12, checks=[rule or self.rule]))
        out = self.root / ("report" + str(len(list(self.root.glob("report*")))))
        r = review(self.root, rules, out=out, phase="motion")
        self.assertEqual(r["ok"], ok)
        self.assertIn("Regenschutz", (out / "Proof.html").read_text("utf8"))
        return read(out / "proof.json")["checks"][0]

    def test_wind_can_pass_the_edge_facing_the_rain(self):
        dry = self.simulate()
        self.assertEqual(dry["rain"]["always_dry"], 25)
        self.env["rain"]["wind"] = [3, 0]
        wet = self.simulate(ok=False)
        self.assertGreater(wet["samples"][0], 0.2)
        self.assertLess(wet["samples"][0], 0.8)
        self.assertEqual(wet["rain"]["always_dry"] + wet["rain"]["always_open"], 25)
        self.assertEqual(wet["inspect"][0], 0)
        self.assertEqual(wet["rain"]["open_frames"][0][0], 12)
        self.assertEqual(wet["rain"]["open_frames"][0][-1], 0)

    def test_rounded_glass_and_an_overhead_roof_above_the_weather_box(self):
        self.cover["pos"][1] = 8
        self.assertEqual(self.simulate()["rain"]["always_dry"], 25)
        self.story["objects"] = [self.road]
        self.env["panes"] = [dict(pos=[0, 2, 0], rot=[90, 0, 0], size=[1, 1], corner=0.48)]
        glass = self.simulate(ok=False)
        self.assertEqual(glass["rain"]["always_open"], 4)
        self.env["panes"][0]["rot"] = [0, 0, 0]
        self.assertEqual(self.simulate(ok=False)["rain"]["always_open"], 25)

    def test_moving_roof_has_the_expected_transition_on_the_edit_clock(self):
        self.cover["motion"] = dict(
            type="path", keys=[dict(frame=f, pos=[x, 0, 0]) for f, x in ((0, 0), (5, 0), (6, 3), (11, 3))]
        )
        trial = dict(self.rule, maximum=None, threshold=0.5, sequence=[0, 1], changes=[6])
        a = self.simulate(trial)
        self.assertEqual(a["events"], [[0, 0], [6, 1]])
        self.assertEqual(a["rain"]["open_frames"][2][2], 6)
        self.assertFalse(self.simulate(dict(trial, changes=[7]), ok=False)["timing_ok"])

    def test_missing_rain_or_impossible_exposure_never_pass(self):
        for delta in [
            dict(maximum=1.1),
            dict(size=[0, 1]),
            dict(grid=[8, 0]),
            dict(grid=[80, 80], stop=1000),
        ]:
            with self.assertRaises(ValueError):
                RainTest.model_validate(dict(self.rule, **delta))
        with self.assertRaisesRegex(ValueError, "rain volume"):
            self.simulate(dict(self.rule, center=[7.9, 0.2, 0]))
        self.env.pop("rain")
        with self.assertRaisesRegex(ValueError, "rain volume"):
            self.simulate()

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_predicted_cells_match_live_shelter_depth(self):
        self.env["rain"]["wind"] = [2, -0.81]
        self.cover["motion"] = dict(
            type="path", keys=[dict(frame=f, pos=[x, 0, 0]) for f, x in ((0, -0.5), (11, 1))]
        )
        self.env["panes"] = [dict(pos=[-0.7, 2.4, 0.61], rot=[90, 0, 0], size=[1, 1], corner=0.27)]
        p = self.project()
        rule = RainTest.model_validate(dict(self.rule, size=[2.6, 2.4], grid=[17, 13]))
        study = Coverage(p, rule, {})
        with Renderer(p, Profile(height=144, samples=1, rays=64, atlas=1024, shutter=0)) as r:
            for t in (0, 5, 11, 0):
                poses = p.rig.matrices(t)
                before = study.count.copy()
                study.measure(poses)
                r.rain.update(poses, t / p.scene.fps)
                a = np.frombuffer(r.rain.roof.read(), "<f4").reshape(study.resolution[::-1])
                z = a[study.pixels[:, 1], study.pixels[:, 0]].astype(float)
                m = r.rain.proj
                hits = (2 * z - 1 - m[2, 3]) / m[2, 1]
                np.testing.assert_array_equal(study.count - before, hits <= rule.center[1])
