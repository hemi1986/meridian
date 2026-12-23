"""Thin seams under broad props, never support beyond an open edge."""

import unittest
from types import SimpleNamespace

import numpy as np

from meridian.dressing import Support
from meridian.generators import washitsu
from meridian.generators.finishes import IGUSA
from meridian.geo import RY, box, build, tr
from meridian.layout import Footprint
from meridian.venue import Surface


class Joints(unittest.TestCase):
    def shelf(self, draw, width=0.0075):
        v, f = build(draw, 128)
        project = SimpleNamespace(
            nodes={"stock": SimpleNamespace(v=v, f=f)},
            rig=SimpleNamespace(actors={}, plates={}),
        )
        surface = Surface(
            on="stock",
            origin=(0, 0, 0),
            size=(3.0, 3.0),
            height=0.86,
            joint_width_m=width,
            items=[dict(id="cup", asset="kit.solid@1")],
        )
        if width == 0:
            self.assertNotIn("joint_width_m", surface.model_dump())
        return Support(project, surface)

    def test_mat_edge_and_three_way_tee(self):
        def draw():
            with tr([0.0, 0.0, 2.73]):
                washitsu.floor(5, 3, 1.82)

        table = Footprint("table", (1.48, 0.78))
        strict = self.shelf(draw, 0)
        self.assertEqual(strict.accepts(table, 0.0, -0.643, 0.37), "unsupported footprint")
        support = self.shelf(draw)
        for z in (-0.643, -0.91, 0.0, 0.91):
            notes = []
            self.assertIsNone(support.accepts(table, 0.0, z, 0.37, notes))
            self.assertEqual(len(notes), 1)
            self.assertLessEqual(notes[0]["width_m"], 0.0075)
            self.assertGreaterEqual(notes[0]["width_m"], 0.00519)
            self.assertAlmostEqual(sum(notes[0]["sides_m"]), notes[0]["width_m"])
        self.assertEqual(
            support.accepts(Footprint("pin", (0.007, 0.009)), 0.0, -0.643, 0.1), "unsupported footprint"
        )

    def test_joint_width_boundaries_and_rotation(self):
        def split(width, angle, one_sided=False):
            def draw():
                with tr([0.0, 0.0, 0.0], RY(angle)):
                    for side in (-1, 1) if not one_sided else (-1,):
                        box((side * (0.4 + width / 2), -0.02, 0.0), (0.8, 0.04, 1.6), IGUSA, "bbaa85")

            return draw

        block = Footprint("table", (0.69, 0.48))
        for angle in (0, np.pi / 2, np.pi / 4, -np.pi / 4):
            support = self.shelf(split(0.007, angle))
            evidence = []
            self.assertIsNone(support.accepts(block, 0.0005, 0.0009, 0.4, evidence))
            self.assertAlmostEqual(evidence[0]["width_m"], 0.007, places=6)
            for draw in (split(0.0077, angle), split(0.12, angle), split(0.002, angle, True)):
                self.assertEqual(self.shelf(draw).accepts(block, 0.0, 0.0, 0.1), "unsupported footprint")
        with self.assertRaises(ValueError):
            self.shelf(split(0.025, 0), 0.026)

    def test_overhead_obstacle_is_still_solid(self):
        def draw():
            for side in (-1, 1):
                box((side * 0.402, -0.02, 0.0), (0.8, 0.04, 1.6), IGUSA, "bbaa85")
            box((0.09, 0.12, 0.0), (0.04, 0.04, 0.14), IGUSA, "bbaa85")

        self.assertEqual(
            self.shelf(draw).accepts(Footprint("box", (0.36, 0.43)), 0.0, 0.0, 0.3),
            "obstruction above shelf",
        )
