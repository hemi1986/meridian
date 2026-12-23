"""Only loose details may move to reveal a required landmark."""

import numpy as np
from test_engine import Sandbox

from meridian.design import design
from meridian.generators.rural import Gate, rope_point
from meridian.io import checksum, read, write, write_yaml
from meridian.layout import Floor
from meridian.sightlines import clear_knots, clear_surface, crosses


class Sightlines(Sandbox):
    def setUp(self):
        super().setUp()
        self.cache = self.root / "cache"
        self.page = self.root / "story.md"
        write(
            self.page, "# Werkstatt\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Blick auf die Werkbank. |\n"
        )
        self.decisions = dict(
            setting="workshop",
            density="bare",
            seed=19,
            shots={
                "shot-001": dict(
                    target="table:top",
                    must_see=["table:top"],
                    mode="hold",
                    yaw=0,
                    pitch=19,
                    arc=0,
                    pitch_arc=0,
                    radius=0.56,
                    iris_mm=0,
                )
            },
        )
        self.file = self.root / "guide.yaml"

    def make(self, name, jar=None, **kwargs):
        config = dict(self.decisions)
        if jar is not None:
            config["objects"] = {"jar": dict(on="table", **jar)}
        write_yaml(self.file, config)
        original = checksum(self.file)
        result = design(
            self.page, self.root / name, guide=self.file, cache=self.cache, preview_height=0, **kwargs
        )
        self.assertEqual(checksum(self.file), original)
        return result

    def test_move_along_rope(self):
        gate = Gate(height=3.32, opening=2.0512)
        p = np.array(rope_point(gate.opening, gate.height, 28)) + [0, -0.12, 0]
        lines = np.array([[p + [u, 0, 1], p + [u, 0, -1]] for u in (-0.03, 0.03)])
        r = clear_knots(gate, lines)
        self.assertNotEqual(r[2], 28)
        self.assertEqual((*r[:2], *r[3:]), (6, 14, 35, 42))
        corrected = Gate(height=gate.height, opening=gate.opening, ribbons=r)
        self.assertIsNone(clear_knots(corrected, lines))
        with self.assertRaises(ValueError):
            Gate(ribbons=[6, 14, 15, 35, 42])
        with self.assertRaises(ValueError):
            Gate(ribbons=[0, 14, 28, 35, 42])
        path = np.array([[[-8, y, 0.098], [8, y, 0.098]] for y in np.arange(2.26, 3.21, 0.04)])
        self.assertIsNone(clear_knots(gate, path))

    def test_segment_and_neighbours(self):
        lines = np.array([[[0, 0.46, 1], [0, 0.46, 0]]], float)
        self.assertFalse(crosses(lines, [-0.1, -0.1, -0.5], [0.1, 1, -0.2]))
        self.assertTrue(crosses(lines, [-0.1, 0.46, 0.99], [0.1, 1, 1.3]))
        self.assertFalse(crosses(lines, [-0.1, 0.47, 0.99], [0.1, 1, 1.3]))
        rows = dict(
            jar=dict(lower_m=[-0.1, 0, -0.1], upper_m=[0.1, 0.5, 0.1], center_m=[0, 0]),
            tin=dict(lower_m=[-0.31, 0, -0.1], upper_m=[-0.11, 0.8, 0.1]),
        )
        surface = Floor(size=(1, 0.5), gap=0.01, height=1)
        x, z = clear_surface("jar", surface, rows, "center", lines)
        self.assertGreater(x, 0.107)
        self.assertLess(x, 1 / 6)
        self.assertEqual(z, 0)
        rows["box"] = dict(lower_m=[0.11, 0, -0.1], upper_m=[0.31, 0.8, 0.1])
        self.assertIsNone(clear_surface("jar", surface, rows, "center", lines))

    def test_pack_and_replay(self):
        base = self.make("before", protect_views=True)
        self.assertTrue(base["ok"], base)
        self.assertFalse(base["sightlines"]["applied"])
        lock = self.root / "before/shoot/stage.json"
        blocked = self.make("blocked", {"zone": "center"}, cameras_from=lock)
        self.assertFalse(blocked["ok"], blocked)
        corrected = self.make("fixed", {"zone": "center"}, cameras_from=lock, protect_views=True)
        self.assertTrue(corrected["ok"], (corrected, read(corrected["report"]).get("failure")))
        receipt = corrected["sightlines"]
        self.assertTrue(receipt["applied"])
        self.assertEqual([c["object"] for c in receipt["changes"]], ["jar"])
        self.assertEqual(corrected["cameras_from_sha256"], checksum(lock))
        self.assertEqual({d["format"] for d in receipt["attempts"][0]["obstructions"]}, {"16x9", "9x16"})
        again = design(
            corrected["brief"],
            self.root / "again",
            guide=corrected["guide"],
            cache=self.cache,
            preview_height=0,
            cameras_from=lock,
        )
        self.assertTrue(again["ok"], again)
        self.assertEqual(again["signature"], corrected["signature"])
        self.assertEqual(checksum(again["venue"]), checksum(corrected["venue"]))
        self.assertEqual(checksum(again["board"]), checksum(corrected["board"]))
        for fmt in ("16x9", "9x16"):

            def track(folder):
                return read(self.root / folder / "shoot/stage.json")["sets"]["set"]["checks"][fmt]["shots"][
                    0
                ]["camera_sha256"]

            self.assertEqual(track("before"), track("fixed"))
            self.assertEqual(track("before"), track("again"))

    def test_unlocked_and_explicit_placement(self):
        result = self.make("moved", {"zone": "center"}, protect_views=True)
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["sightlines"]["applied"])
        pinned = self.make("pinned", {"at": [0, 0]}, protect_views=True)
        self.assertFalse(pinned["ok"])
        self.assertFalse(pinned["sightlines"]["applied"])
        self.assertEqual(pinned["sightlines"]["changes"], [])
        self.assertFalse((self.root / "pinned/shoot").exists())
        self.assertEqual(read(pinned["guide"])["objects"]["jar"]["at"], [0, 0])
        with self.assertRaisesRegex(ValueError, "protect-views"):
            self.make("draft", draft_only=True, protect_views=True)
