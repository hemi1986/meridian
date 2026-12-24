"""A handful of contact, determinism and live-surface checks without a graphics context."""

import tempfile
import unittest

import numpy as np

from meridian.crowd import Company, Player, step
from meridian.deformation import Deformed
from meridian.generators.wardrobe import side
from meridian.io import HOME
from meridian.project import Project
from meridian.timing import sheet


class CrowdTests(unittest.TestCase):
    def test_planted_shoe_does_not_skate(self):
        for config in [
            Company(speed_m_s=1.38),
            Company(advances=[dict(frame=2, duration=19, distance_m=0.62)]),
        ]:
            player = Player(config, 193, 24)
            last = {}
            strikes = 0
            for frame in np.arange(0.0, 26.0, 0.5):
                sample = step(config, player.people[0], 0, frame, 24)
                matrices = player.sample(frame)
                for k, (_, lift, _) in enumerate(sample.feet):
                    if lift:
                        last.pop(k, None)
                        continue
                    toe = matrices[side(k) + 2] @ [(2 * k - 1) * 0.096, 0.0, 0.16, 1.0]
                    self.assertAlmostEqual(toe[1], 0.0, places=6)
                    if k in last:
                        np.testing.assert_allclose(toe, last[k], atol=2e-6)
                    else:
                        strikes += 1
                    last[k] = toe
            self.assertGreaterEqual(strikes, 3)

    def test_cast_and_timing_are_independent(self):
        original = Player(Company(count=2, cast=[dict(seed=7)]), 15, 24)
        revised = Player(Company(count=4, cast=[dict(seed=7, color="ed4521")]), 15, 24)
        self.assertEqual(original.people[1], revised.people[1])
        self.assertEqual(original.people[0].skin, revised.people[0].skin)
        self.assertEqual(revised.people[0].color, "ed4521")
        first = original.sample(12.375)
        np.testing.assert_array_equal(first, revised.sample(12.375)[: len(first)])
        self.assertNotEqual(original.people[0].phase, original.people[1].phase)

    def test_queue_and_render_geometry_on_both_sides_of_cut(self):
        with tempfile.TemporaryDirectory() as cache:
            project = Project(HOME / "fixtures/crowd", cache=cache)
            project.compile()
            rig = project.rig
            company = rig.crowds["schlange"]
            self.assertFalse(rig.static["schlange"])
            self.assertGreater(company.state(9)[0]["travel_m"], 0)
            self.assertEqual(company.state(9)[1]["travel_m"], 0)
            self.assertEqual(company.state(95)[4]["travel_m"], 1.06)
            self.assertEqual(sum(r["count"] for r in sheet(project)["tracks"] if r["kind"] == "crowd"), 12)
            body = Deformed.from_project(project, "unterwegs")
            body.update(38.25)
            saved = body.v.copy()
            body.update(17.5)
            self.assertGreater(np.abs(body.v[:, :3] - saved[:, :3]).max(), 1.0)
            body.update(38.25)
            np.testing.assert_array_equal(saved, body.v)
            np.testing.assert_allclose(np.linalg.norm(saved[:, 3:6], axis=1), 1.0, atol=0.00001)
            self.assertTrue(np.all(body.nodes[0, :3] <= body.v[:, :3].min(0)))
            self.assertTrue(np.all(body.nodes[0, 4:7] >= body.v[:, :3].max(0)))

    def test_invalid_layouts(self):
        cue = dict(frame=0, duration=20, stagger=8)
        bad = [
            dict(count=3, columns=2),
            dict(count=2, formation="circle", speed_m_s=0.4),
            dict(count=2, advances=[cue, dict(frame=21, stagger=0)]),
            dict(advances=[cue], speed_m_s=1),
            dict(count=2, spacing_m=0.71, jitter_m=0.24),
            dict(cast=[{}, {}]),
        ]
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ValueError):
                Company(**args)
