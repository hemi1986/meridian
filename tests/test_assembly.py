"""Set assembly on CPU. Exercise local libraries, deterministic sampling and real meshes."""

import math
import random
import tempfile
import unittest
from pathlib import Path

import numpy as np

from meridian.assembly import Assembly
from meridian.catalog import Cable, Faceplate
from meridian.director import Story
from meridian.io import HOME, read, write_yaml
from meridian.motion import Rig, pose
from meridian.project import Project
from meridian.spec import Pose
from meridian.workspace import freeze

BASE = {"id": "handle", "asset": "kit.solid@1"}
GRID = dict(id="rack", type="grid", prefab="bundle", rows=2, columns=3, step=(1, 3))
RING = dict(id="arc", type="ring", prefab="bundle", count=4, radius=2)
SCATTER = dict(
    id="pile",
    type="scatter",
    prefab="bundle",
    count=32,
    size=(4, 3),
    radius=0.146,
    blocked=[[-1, -1, 0.3, 1]],
)
PREFABS = {"bundle": [BASE]}


def objects(*patterns, seed=32, prefabs=None):
    assembly = Assembly(version=1, prefabs=prefabs or PREFABS, placements=patterns)
    return assembly.instantiate(seed, None)


class Dressing(unittest.TestCase):
    def test_grid_and_ring(self):
        parts = objects({**GRID, "skip": [2, 5]}, RING)
        self.assertEqual([o.id for o in parts[:4]], [f"rack-{i:03d}-handle" for i in [1, 3, 4, 6]])
        np.testing.assert_allclose(
            [o.pos for o in parts],
            [
                (-1, -1.5, 0),
                (1, -1.5, 0),
                (-1, 1.5, 0),
                (1, 1.5, 0),
                (2, 0, 0),
                (0, 2, 0),
                (-2, 0, 0),
                (0, -2, 0),
            ],
        )
        self.assertEqual(len({o.seed for o in parts}), 1)
        self.assertEqual(len({o.seed for o in objects({**RING, "vary_seed": True})}), 4)
        half = objects({**RING, "sweep": -180, "count": 3})
        self.assertEqual(half[-1].pos, (-2, 0, 0))
        self.assertEqual(half[1].rot, (0, 0, -90))

    def test_hierarchy_and_gimbal_lock(self):
        child = dict(id="child", attach="plate:face", asset="kit.solid@1", pos=(0, 0.2, 0))
        root = dict(id="plate", asset="kit.panel@1", pos=(0, 0.2, 0.3), params=dict(size=(2, 2, 0.8)))
        layout = read(HOME / "fixtures/gauge.yaml")
        layout.pop("objects")
        layout["shots"][0]["auto"]["target"] = "pin-001-child"
        layout["shots"] = layout["shots"][:1]
        for beta in (90, -90, 13.418):
            group = dict(id="pin", type="single", prefab="kit", pos=(0.33, 0.68, 2), rot=(35, beta, -23))
            layout["assembly"] = {"version": 1, "prefabs": {"kit": [root, child]}, "placements": [group]}
            scene = Story.model_validate(layout).expand()
            f = Rig(scene).matrices(0)
            ref = pose(Pose(rot=group["rot"], pos=group["pos"])) @ pose(Pose(pos=(0, 0.4, 0.7)))
            np.testing.assert_allclose(f["pin-001-child"], ref, atol=2e-10)
            self.assertEqual(scene.objects[1].attach, "pin-001-plate:face")
        # A placement mounted on a spinning object inherits its motion.
        origin = read(HOME / "fixtures/gauge.yaml")
        group["attach"] = "hand"
        origin["assembly"] = layout["assembly"]
        rig = Rig(Story.model_validate(origin).expand())
        self.assertFalse(rig.static["pin-001-child"])
        for t in (0, 3.01, 18):
            fs = rig.matrices(t)
            np.testing.assert_allclose(fs["pin-001-child"], fs["hand"] @ ref, atol=2e-10)

    def test_scatter_clearance_and_independent_random_streams(self):
        before = random.getstate()
        parts = objects(SCATTER)
        self.assertEqual(random.getstate(), before)
        self.assertEqual(parts, objects(GRID, SCATTER)[6:])
        self.assertNotEqual(parts, objects(SCATTER, seed=77))
        self.assertEqual(parts[:10], objects({**SCATTER, "count": 10}))
        self.assertEqual([o.pos for o in parts], [o.pos for o in objects({**SCATTER, "twist": (-5, 5)})])
        r = SCATTER["radius"]
        for i, p in enumerate(parts):
            x, y, z = p.pos
            self.assertLessEqual(abs(x), 2 - r)
            self.assertLessEqual(abs(z), 1.5 - r)
            self.assertGreaterEqual(math.hypot(max(-1 - x, 0, x - 0.3), max(-1 - z, 0, z - 1)), r)
            self.assertEqual(y, 0)
            for q in parts[:i]:
                self.assertGreaterEqual(math.dist(p.pos, q.pos), 2 * r)
        with self.assertRaisesRegex(ValueError, "fitted 0/"):
            objects({**SCATTER, "blocked": [[-3, -3, 3, 3]]})

    def test_safe_limits_and_failures(self):
        for pattern in [
            {**RING, "count": 2.5},
            {**RING, "sweep": 0},
            {**RING, "prefab": "nope"},
            {**GRID, "skip": [2, 2]},
            {**GRID, "skip": [7]},
            {**GRID, "columns": 512},
            {**RING, "twist": [2, 1]},
            {**GRID, "extra": True},
            {**SCATTER, "radius": 1.51},
            {**SCATTER, "blocked": [[0, 0, -1, 0]]},
            {**RING, "id": "p" * 48},
        ]:
            with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                objects(pattern)
        for group in [[{**BASE, "attach": "parent"}], [BASE, BASE], [BASE, {**BASE, "id": "other"}]]:
            with self.assertRaises(ValueError):
                objects(GRID, prefabs={"bundle": group})
        with self.assertRaisesRegex(ValueError, "512"):
            objects(GRID, {**RING, "count": 512})
        with self.assertRaisesRegex(ValueError, "duplicate placement"):
            objects(GRID, GRID)
        for lib in ["../../another", "Q:/Data", "aux", "foo:bar", "secret.yaml"]:
            with self.assertRaises(ValueError):
                Assembly(version=1, libraries=[lib], placements=[GRID]).instantiate(1, HOME)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_yaml(root / "studio/prefabs/lib.yaml", dict(version=1, prefabs=PREFABS))
            asm = Assembly(version=1, libraries=["lib"], prefabs=PREFABS, placements=[GRID])
            with self.assertRaisesRegex(ValueError, "duplicate prefab"):
                asm.instantiate(0, root)

    def test_real_console_compiles_and_freezes_without_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            p = Project(HOME / "fixtures/console.yaml", base / "scratch")
            self.assertEqual(len(p.scene.objects), 363)
            self.assertEqual(len(p.rig.spans), 3)
            p.compile()
            self.assertLess(len(p.meshes), 70)
            self.assertIs(p.nodes["channels-007-mark"], p.nodes["channels-006-mark"])
            self.assertEqual(len(p.draws), 4)
            self.assertGreater(len(p.draws["@world"].v), 100000)
            for name in ("patch", "board", "dial"):
                mesh = p.nodes[name]
                self.assertTrue(np.all(np.isfinite(mesh.v)))
                np.testing.assert_allclose(np.linalg.norm(mesh.v[:, 3:6], axis=1), 1, atol=2e-6)
            a = p.rig.matrices(0)
            np.testing.assert_allclose(a["board:face"][:3, 3], [0, 0.151, 0])
            self.assertAlmostEqual(a["patch:end"][0, 3], 0.016)
            self.assertLess(np.min(p.nodes["patch"].v[:, 1]), -0.14)
            self.assertGreater(np.min(p.nodes["patch"].v[:, 1]), -0.151)
            result = freeze(p, base / "frozen")
            self.assertEqual(result["source"], p.identity)
            raw = read(base / "frozen/studio/scene.yaml")
            self.assertNotIn("assembly", raw)
            self.assertFalse((base / "frozen/studio/prefabs").exists())
            copy = Project(base / "frozen")
            self.assertEqual(copy.identity, p.identity)
            self.assertEqual(copy.geometry, p.geometry)
            np.testing.assert_array_equal(copy.draws["@world"].v, p.draws["@world"].v)

    def test_print_and_route_validation(self):
        for text in ["Å", "   ", "multi\nline", "VERY LONG NAME"]:
            with self.assertRaises(ValueError):
                Faceplate(labels=[{"text": text, "height": 0.04}])
        with self.assertRaisesRegex(ValueError, "disc"):
            Faceplate(shape="disc", size=(1, 2, 0.1))
        with self.assertRaisesRegex(ValueError, "bounds"):
            Faceplate(shape="disc", size=(1, 1, 0.01), labels=[dict(at=(0.4, 0.4), height=0.01, text="X")])
        for path in [[(0, 0, 0)] * 2, [(0, 0, 0), (1, 0, 0), (0, 0, 0)]]:
            with self.assertRaises(ValueError):
                Cable(radius=0.03, points=path)


if __name__ == "__main__":
    unittest.main()
