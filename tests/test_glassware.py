"""Metric boundaries, packed hit data and the storyboard handoff to film rendering."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from meridian.artdirection import compounds, mentions
from meridian.breakdown import breakdown
from meridian.catalog import recipe
from meridian.design import design
from meridian.generators.finishes import MENISCUS, OPTICAL_GLASS, WET_GLASS
from meridian.generators.glassware import Vessel
from meridian.geo import build
from meridian.io import read, write, write_yaml
from meridian.light import optical_codes
from meridian.room_plan import Opening
from meridian.spec import Pane


def crossings(v, f, y):
    # Intersect a horizontal camera ray at a non-vertex azimuth.
    a, b, c = v[f, :3].transpose(1, 0, 2)
    u, w = b - a, c - a
    x = 0.00031 - a[:, 0]
    h = y - a[:, 1]
    d = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
    ok = abs(d) > 1e-12
    i = (x * w[:, 1] - h * w[:, 0])[ok] / d[ok]
    j = (h * u[:, 0] - x * u[:, 1])[ok] / d[ok]
    z = a[ok, 2] + u[ok, 2] * i + w[ok, 2] * j
    hit = (i >= 0) & (j >= 0) & (i + j <= 1)
    return sorted(zip(z[hit], v[f[ok, 0][hit], 11], np.sign(d[ok][hit]), strict=True))


class OpticalTest(unittest.TestCase):
    def test_drinking_glass_requires_a_specific_cue(self):
        for line in ("Ein Glas Wasser.", "A glass of water."):
            hits, negative, modifiers = mentions(compounds(line, {}))
            self.assertIn("tumbler", hits)
            self.assertIn(modifiers["tumbler"][-1][0], ("water", "wasser"))
            self.assertEqual(negative, {})
        self.assertNotIn("tumbler", mentions("Die Fassade ist aus Glas.")[0])

    def test_fill_has_one_boundary_per_interface(self):
        for shape in ("bottle", "jar", "tumbler"):
            spec = Vessel(shape=shape, diameter=0.08, height=0.22, thickness_mm=3.0, fill=0.36)
            v, f = build(recipe("set.glass@1").build, 11, **spec.model_dump())
            self.assertTrue(np.all(np.isfinite(v)))
            self.assertAlmostEqual(max(v[v[:, 11] == MENISCUS, 1]), spec.level(), places=6)
            for y, inner in ((0.04, WET_GLASS), (0.102, OPTICAL_GLASS)):
                hits = crossings(v, f, y)
                self.assertEqual([h[1] for h in hits], [OPTICAL_GLASS, inner, inner, OPTICAL_GLASS])
                self.assertEqual([h[2] for h in hits], [-1, 1, -1, 1])
                self.assertAlmostEqual(hits[1][0] - hits[0][0], 0.003, delta=0.00001)

    def test_index_and_roughness_survive_float32_storage(self):
        kinds = np.array([OPTICAL_GLASS, WET_GLASS, MENISCUS])
        packed = (
            optical_codes(kinds, np.array([[1.52, 0.04], [2.0, 0.5], [1.333, 0.008]]))
            .astype(np.float32)
            .astype(int)
        )
        np.testing.assert_array_equal(packed >> 18, [1, 2, 3])
        np.testing.assert_array_equal((packed >> 8) & 1023, [520, 1000, 333])
        np.testing.assert_array_equal(packed & 255, [20, 250, 4])

    def test_clear_defaults_and_invalid_combinations(self):
        self.assertNotIn("fracture", Pane(size=(1, 1)).model_dump())
        self.assertGreater(Pane(size=(1, 1), frost=0.6).thickness_mm, 0)
        with self.assertRaises(ValueError):
            Pane(size=(1, 1), impact=(0.5, 0.4))
        with self.assertRaises(ValueError):
            Opening(kind="window", side="left", broken=True, glazing="shattered")
        with self.assertRaises(ValueError):
            Vessel(diameter=0.05, thickness_mm=12)

    def test_story_uses_the_glass_and_its_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "Story.md"
            write(
                script,
                "# Morgenlicht\n\nEin zersplittertes Fenster. Auf dem Tisch stehen eine halbvolle grüne Glasflasche, ein Einmachglas und ein Trinkglas mit Wasser.\n\n| Zeit | Einstellung |\n|---|---|\n| 0–2 | Nahaufnahme der Flasche. |\n",
            )
            write_yaml(root / "Regie.yaml", dict(setting="interior", architecture="plan", density="bare"))
            res = breakdown(script, root / "Plan", guide=root / "Regie.yaml")
            report = read(res["report"])
            self.assertTrue(report["ready"], report["missing"])
            design(res["report"], root / "Set", draft_only=True)
            data = read(root / "Set/venue.yaml")
            self.assertEqual(data["environment"]["panes"][0]["fracture"], "shattered")
            props = {v["id"]: v for surf in data["surfaces"].values() for v in surf["items"]}
            self.assertEqual(props["bottle"]["asset"], "set.glass@1")
            self.assertEqual(props["bottle"]["params"]["fill"], 0.5)
            self.assertEqual(props["tumbler"]["params"]["fill"], 0.65)
            self.assertEqual(props["glassjar"]["params"]["shape"], "jar")
