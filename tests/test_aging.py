"""CPU contracts for seeded damage, film registration and catalogue hand-off."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from meridian.aging import register
from meridian.breakdown import breakdown
from meridian.forge import Prop
from meridian.generators import finishes
from meridian.io import read, write_yaml
from meridian.kit import Kit, build_prop
from meridian.sourcing import acquire

EXAMPLE = Path(__file__).resolve().parents[1] / "fixtures/hardware"


class AgingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_explicit_zero_keeps_original_and_surface_only_keeps_mesh(self):
        recipe = EXAMPLE / "Wagen.kit.yaml"
        raw = build_prop(recipe, self.root / "raw.mprop")
        zero = build_prop(recipe, self.root / "zero.mprop", aging=dict(damage=0, wear=0, seed=378))
        self.assertEqual(raw["sha256"], zero["sha256"])
        stained = build_prop(recipe, self.root / "paint.mprop", aging=dict(wear=0.81, seed=378))
        a, b = (Prop(d["file"]) for d in (raw, stained))
        np.testing.assert_array_equal(a.f, b.f)
        np.testing.assert_array_equal(a.v[:, :6], b.v[:, :6])
        self.assertFalse(np.array_equal(a.v[:, 8:11], b.v[:, 8:11]))
        self.assertAlmostEqual(b.info.aging.wear, 0.81)
        self.assertTrue(np.all(b.v[:, 7] > 0))

    def test_same_impacts_in_two_poses_resize_with_real_mounts(self):
        recipe = EXAMPLE / "Wagen.kit.yaml"
        aging = dict(wear=0.89, damage=0.88, seed=378)
        sized = dict(width=0.90, height=0.875, depth=0.51)
        a = build_prop(recipe, self.root / "up.mprop", aging=aging, sizes=sized)
        repeat = build_prop(recipe, self.root / "copy.mprop", aging=aging, sizes=sized)
        self.assertEqual(a["sha256"], repeat["sha256"])
        self.assertAlmostEqual(a["anchors"]["contact"].pos[1], 0)
        self.assertEqual(len(a["links_m"]["posts"]), 4)
        b = build_prop(
            recipe,
            self.root / "down.mprop",
            aging=aging,
            rest_on="back",
            sizes=dict(width=0.90, height=0.51, depth=0.875),
        )
        self.assertEqual(b["lower"][1], 0)
        left, right = (Prop(d["file"]) for d in (a, b))
        np.testing.assert_array_equal(left.f, right.f)
        np.testing.assert_array_equal(left.v[:, 6:], right.v[:, 6:])
        coords = [register(m.v.copy(), m.v[:, 6:8], m.info.aging) for m in (left, right)]
        np.testing.assert_allclose(*coords, atol=1.0e-6)
        # Compare actual rolled metal at the front against the nominal lip.
        v = left.v
        lip = v[(v[:, 11] == finishes.ENAMEL) & (v[:, 1] > 0.84) & (v[:, 2] > 0.18)]
        self.assertTrue(np.any((lip[:, 1] < 0.868) & (lip[:, 2] < 0.25)))

    def test_chipped_tile_has_closed_core_and_protection_is_local(self):
        base = dict(
            version=1,
            title="Tile",
            finishes=dict(tile=dict(surface="ceramic", color="e8eee8")),
            parts=dict(skin=dict(shape=dict(kind="box", size=[0.15, 0.15, 0.014]), finish="tile")),
        )

        def mesh(**options):
            kit = Kit.model_validate(dict(base, aging=options))
            return kit.assemble()[:2]

        clean, _ = mesh()
        safe, _ = mesh(damage=1.0, protect=["skin"])
        np.testing.assert_array_equal(clean[:, :6], safe[:, :6])
        v, f = mesh(damage=0.95, seed=17)
        self.assertIn(finishes.MASONRY, v[:, 11])
        self.assertIn(finishes.CERAMIC, v[:, 11])
        # Every physical edge (including the exposed core) has two incident faces.
        _, mapping = np.unique(np.round(v[:, :3].astype(float), 6), axis=0, return_inverse=True)
        tri = mapping.reshape(-1)[f]
        edges = np.sort(np.stack((tri, np.roll(tri, 1, axis=1)), axis=2).reshape(-1, 2), axis=1)
        _, count = np.unique(edges, axis=0, return_counts=True)
        self.assertTrue(np.all(count == 2))
        with self.assertRaisesRegex(ValueError, "unknown protected"):
            mesh(wear=1.0, protect=["absent"])

    def test_plank_break_exposes_lighter_wood_and_respects_parent_protection(self):
        data = dict(
            version=1,
            title="Board",
            finishes=dict(wood=dict(surface="hardwood", color="3b2415")),
            parts=dict(
                top={},
                plank=dict(parent="top", shape=dict(kind="box", size=[0.85, 0.042, 0.37]), finish="wood"),
            ),
        )
        raw = Kit.model_validate(data).assemble()[0]
        split = Kit.model_validate(dict(data, aging=dict(damage=0.88))).assemble()[0]
        safe = Kit.model_validate(dict(data, aging=dict(damage=0.88, protect=["top"]))).assemble()[0]
        self.assertTrue(np.all(split[:, 11] == finishes.HARDWOOD))
        self.assertGreater(float(split[:, 8].max()), float(raw[:, 8].max()) + 0.15)
        np.testing.assert_array_equal(raw[:, :6], safe[:, :6])

    def test_apertures_stay_open_after_resampling(self):
        raw = read(EXAMPLE / "Leuchte.kit.yaml")
        raw["parts"] = {"head": {k: v for k, v in raw["parts"]["head"].items() if k in ("finish", "shape")}}
        raw["parameters"] = {"pitch": 0.248}
        for key in ["sizing", "links", "anchors"]:
            raw.pop(key)
        kit = Kit.model_validate(dict(raw, aging={"damage": 0.78, "seed": 378}))
        v, f, _, _ = kit.assemble()
        head = kit.parts["head"].shape
        for p in [np.zeros(3), *head.centers()]:
            a = v[f, :2] - p[:2]
            b = np.roll(a, -1, axis=1)
            side = a[:, :, 0] * b[:, :, 1] - a[:, :, 1] * b[:, :, 0]
            self.assertFalse(np.any((side.min(axis=1) > 1.0e-10) | (side.max(axis=1) < -1.0e-10)))

    def test_guide_to_catalog_bakes_once_and_per_prop_rule_wins(self):
        guide = read(EXAMPLE / "Regie.yaml")
        guide["kit_aging"] = dict(wear=0.87, damage=0.42, seed=71)
        guide["props"]["arbeitslicht"]["kit_aging"] = dict(wear=0.25)
        write_yaml(self.root / "Guide.yaml", guide)
        initial = breakdown(EXAMPLE / "Storyboard.md", self.root / "plan", guide=self.root / "Guide.yaml")
        result = acquire(initial["report"], self.root / "models", catalog=[EXAMPLE / "Katalog.yaml"])
        self.assertTrue(result["ready"])
        picked = read(result["report"])
        self.assertEqual(picked["objects"]["rollwagen"]["model"]["aging"]["wear"], 0.87)
        self.assertEqual(picked["objects"]["arbeitslicht"]["model"]["aging"]["wear"], 0.25)
        again = acquire(result["report"], self.root / "offline")
        self.assertEqual(read(again["report"])["selections"], picked["selections"])
