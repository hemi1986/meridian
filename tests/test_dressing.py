"""Elevated packing uses real support polygons in the host's moving frame."""

from itertools import combinations

import numpy as np
from test_engine import Sandbox

from meridian import forge
from meridian.generators import hardware as hw
from meridian.io import read, write_yaml
from meridian.layout import overlap
from meridian.project import Project
from meridian.staging import stage


class Dressing(Sandbox):
    def setUp(self):
        super().setUp()

        def bench():
            for x in (-0.45, 0.45):
                hw.box((x, 0.8, 0), (0.72, 0.04, 0.65), hw.PAINT, "c19e68")
            hw.box((-0.7, 0.87, 0), (0.103, 0.13, 0.29), hw.STEEL, "c19e68")

        f = forge.make(
            self.root / "bench.mprop", bench, title="Split bench", anchors={"top": {"pos": [0, 0.82, 0]}}
        )
        self.key = next(
            iter(
                self.cli(
                    0,
                    "ref-add",
                    self.root,
                    f,
                    "--role",
                    "mesh",
                    "--origin",
                    "authored",
                    "--rights",
                    "own",
                    "--use",
                    "Measure both sides",
                    "--credit",
                    "Test",
                    "--bind",
                )["scene_references"]
            )
        )
        self.item = dict(
            id="bolt", asset="kit.solid@1", params=dict(size=[0.118, 0.16, 0.12]), count=12, yaw_jitter=35
        )
        self.shelf = dict(
            on="bench:top",
            size=[1.6, 0.64],
            height=0.26,
            gap=0.013,
            items=[self.item],
            keep_clear=[[0.47, -0.28, 0.6, -0.12]],
        )
        self.root_obj = dict(
            id="bench",
            asset="library.prop@1",
            params=dict(source=self.key),
            motion=dict(type="spin", axis="y", degrees_sec=12),
            rot=[0, 24, 0],
        )
        self.venue = dict(
            version=1,
            seed=12,
            environment=dict(sun=[1, 1, 1]),
            objects=[self.root_obj],
            surfaces=dict(work=self.shelf),
        )
        self.board = dict(
            version=1,
            id="top",
            title="Shelf",
            fps=24,
            sets=dict(deck="deck.yaml"),
            shots=[
                dict(
                    world="deck",
                    shot="one",
                    target="bench",
                    mode="hold",
                    frames=14,
                    arc=0,
                    note="See the whole desk",
                )
            ],
        )

    def build(self, out=None):
        path = self.root / "board.yaml"
        write_yaml(self.root / "deck.yaml", self.venue)
        write_yaml(path, self.board)
        return stage(path, out, plan_only=out is None, cache=self.root / "cache")

    def test_props_keep_in_geometry_and_travel_with_bench(self):
        self.assertTrue(self.build(self.root / "out")["ok"])
        sets = read(self.root / "out/stage.json")["sets"]
        rows = sets["deck"]["surfaces"]["work"]["items"]
        self.assertEqual(len(rows), 12)
        self.assertEqual(self.build()["plan"]["sets"]["deck"]["surfaces"]["work"]["items"], rows)
        p = Project(self.root / "out/sets/deck")
        limits = [(0.47, -0.28, 0.6, -0.12)]
        for key, row in rows.items():
            a, b = row["lower_m"], row["upper_m"]
            self.assertAlmostEqual(a[1], 0)
            self.assertTrue(a[0] >= 0.08 or b[0] <= -0.08)
            limits.append((a[0], a[2], b[0], b[2]))
            self.assertLessEqual(abs(row["yaw"]), 35)
            for frame in [0, 6, 13]:
                m = p.rig.matrices(frame)
                np.testing.assert_allclose(
                    np.linalg.inv(m["bench:top"]) @ m[key], p.rig.base[key], atol=1.0e-7
                )
        for a, b in combinations(limits, 2):
            self.assertFalse(overlap(a, b, 0.013))

    def test_does_not_float_above_a_void_or_sit_inside_an_obstruction(self):
        self.item.update(count=1, at=[0, 0], yaw_jitter=0)
        with self.assertRaisesRegex(ValueError, "unsupported footprint"):
            self.build()
        self.item["at"] = [-0.7, 0]
        with self.assertRaisesRegex(ValueError, "obstruction above shelf"):
            self.build()
        self.shelf["origin"] = [0, 0.03, 0]
        with self.assertRaisesRegex(ValueError, "no flat support"):
            self.build()
        self.shelf["origin"] = [0, 0, 0]
        self.shelf["height"] = 0.1
        with self.assertRaisesRegex(ValueError, "shelf height"):
            self.build()

    def test_same_mesh_two_addresses_cannot_double_book(self):
        self.item.update(count=1, at=[0.25, 0], yaw_jitter=0)
        self.venue["surfaces"]["overlap"] = dict(
            on="bench",
            origin=[0, 0.82, 0],
            size=[1.6, 0.64],
            height=0.31,
            items=[dict(self.item, id="duplicate")],
        )
        with self.assertRaisesRegex(ValueError, "overlap with"):
            self.build()
