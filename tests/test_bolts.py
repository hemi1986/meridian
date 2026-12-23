"""Checks for light-only cues, physical direction, camera locks and sky occlusion."""

import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.bolts import grow, tree
from meridian.io import HOME, digest, read, write_json, write_yaml
from meridian.render import Profile, Renderer
from meridian.scenery import visible_bolt
from meridian.skyline import directions, locked, place
from meridian.spec import Bolt, Flash
from meridian.venue import Venue
from meridian.weather import energy, state


class Storm(Sandbox):
    def setUp(self):
        super().setUp()
        self.story = read(HOME / "fixtures/lightning.yaml")
        self.env = self.story["environment"]
        self.flash = self.env["weather"]["flashes"][0]

    def test_explicit_cue_and_backwards_compatibility(self):
        for text in (
            "Ein Blitz erhellt den Wald.",
            "Kein sichtbarer Blitz.",
            "lightning flashes off-screen",
            "Blitz ist nicht sichtbar",
            "without a visible lightning bolt",
            "kein Gabelblitz am Himmel",
        ):
            self.assertFalse(visible_bolt(text), text)
        for text in (
            "Ein Gabelblitz über dem See",
            "Verzweigter Blitz am Himmel",
            "Ein Blitz wird sichtbar",
            "Light from a lightning bolt.",
            "A branching lightning discharge.",
        ):
            self.assertTrue(visible_bolt(text), text)
        self.assertNotIn("bolt", Flash(at_s=1).model_dump())
        for data in (
            dict(ground_m=[0, 540, 0]),
            dict(cloud_m=[0, 1e6, 0]),
            dict(radius_m=0),
            dict(branches=25),
            dict(seed=-1),
            dict(wander=-0.01),
        ):
            with self.assertRaises(ValueError):
                Bolt.model_validate({**self.flash["bolt"], **data})
        self.flash.pop("bolt")
        p = self.project()
        self.assertNotIn("bolts", p.rig.inspect(12))
        self.assertAlmostEqual(state(p.scene.environment, 0.5)["flash"], 0.19)

    def test_trunk_junctions_brightness_and_bounds(self):
        f = Flash.model_validate(self.flash)
        b = f.bolt
        paths = grow(b, 310)
        main = paths[0].vertices
        np.testing.assert_array_equal(main[[0, -1]], [b.cloud_m, b.ground_m])
        other = grow(b.model_copy(update={"branches": 0, "radiance": 0.5}), 310)
        np.testing.assert_array_equal(main, other[0].vertices)
        self.assertFalse(np.array_equal(main, grow(b, 311)[0].vertices))
        self.assertGreater(len(paths), 1 + b.branches)
        for i, branch in enumerate(paths[1:], 1):
            self.assertLess(branch.parent, i)
            np.testing.assert_array_equal(
                branch.vertices[0], paths[branch.parent].vertices[branch.junction]
            )
            self.assertGreaterEqual(branch.vertices[:, 1].min(), b.ground_m[1])
            self.assertGreater(branch.radius[0], branch.radius[-1])
            self.assertEqual(branch.gain[-1], 0)
        data = tree(paths)
        np.testing.assert_array_equal(data, tree(grow(b, 310)))
        self.assertEqual(data.dtype, np.float32)
        found = []

        def check(j):
            head = data[j]
            n = int(head[1, 3])
            jump = j + int(head[0, 3])
            if n:
                self.assertEqual(jump, j + n + 1)
                rows = data[j + 1 : jump]
                self.assertTrue((rows[:, :, :3] >= head[0, :3]).all())
                self.assertTrue((rows[:, :, :3] <= head[1, :3]).all())
                found.append(rows)
            else:
                second = check(j + 1)
                for k in (j + 1, second):
                    self.assertTrue((data[k, 0, :3] >= head[0, :3]).all())
                    self.assertTrue((data[k, 1, :3] <= head[1, :3]).all())
                self.assertEqual(check(second), jump)
            return jump

        self.assertEqual(check(0), len(data))
        self.assertEqual(sum(map(len, found)), sum(len(x.vertices) - 1 for x in paths))

    def test_echo_shares_clock_with_rain_and_both_lenses(self):
        self.env["rain"] = dict(center=[0, 2, 0], size=[8, 6, 8], offset_s=0.25)
        p = self.project()
        f = p.scene.environment.weather.flashes[0]
        self.assertEqual(p.rig.inspect(0)["bolts"], [])
        echo = p.rig.inspect(9, True)["bolts"][0]
        peak = p.rig.inspect(6)["bolts"][0]
        self.assertEqual(peak["clock_s"], 0.5)
        self.assertEqual(peak["level"], f.strength)
        self.assertEqual(peak["path_sha256"], echo["path_sha256"])
        self.assertNotEqual(peak["cloud_uv"], echo["cloud_uv"])
        self.assertEqual(echo["level"], energy(f, 9 / 24 + 0.25))
        self.assertAlmostEqual(echo["level"], state(p.scene.environment, 9 / 24)["flash"])
        self.assertEqual(p.rig.inspect(47)["bolts"], [])
        self.assertEqual(peak, p.rig.inspect(6)["bolts"][0])
        key = Profile().key(p, "lake")
        self.flash["bolt"]["seed"] += 1
        self.assertNotEqual(Profile().key(self.project(), "lake"), key)

    def test_find_both_lenses_or_keep_flash_only(self):
        self.flash.pop("bolt")
        p = self.project()
        before = p.identity
        cameras = digest(p.scene.shots)
        decisions = place(p, [0.5])
        self.assertEqual(len(decisions), 1)
        item = decisions[0]
        self.assertEqual(item["status"], "placed")
        for report in item["probes"]:
            for name in ("16x9", "9x16"):
                self.assertGreaterEqual(report[name]["longest"], 7)
                self.assertGreaterEqual(report[name]["height"], 0.046)
                self.assertTrue(report[name]["origin_clear"])
        self.assertNotEqual(before, p.identity)
        self.assertEqual(p.identity, digest(p.scene, p.refs))
        self.assertEqual(cameras, digest(p.scene.shots))
        self.assertEqual(decisions, place(self.project(), [0.5]))
        self.story["objects"].append(
            dict(id="wall", asset="kit.solid@1", pos=[0, 3, -3], params=dict(size=[24, 14, 0.4]))
        )
        sheltered = self.project()
        identity = sheltered.identity
        none = place(sheltered, [0.5])
        self.assertEqual(none[0]["status"], "no_common_sky")
        self.assertEqual(identity, sheltered.identity)
        self.assertIsNone(sheltered.scene.environment.weather.flashes[0].bolt)
        fixed = locked([0.5], dict(lightning=decisions))
        again = place(self.project(), [0.5], fixed)
        self.assertEqual(again[0]["status"], "matched_hidden")
        self.assertEqual(directions(again), directions(decisions))
        fixed = locked([0.5], dict(lightning=none))
        self.story["objects"].pop()
        self.assertEqual(place(self.project(), [0.5], fixed)[0]["status"], "matched_light_only")
        self.env["rain"] = dict(center=[0, 2, 0], size=[8, 6, 8], offset_s=0.6)
        self.assertEqual(place(self.project(), [0.5])[0]["status"], "outside")

    def test_match_reuses_the_world_direction_and_detects_a_changed_sky(self):
        venue = dict(
            version=1,
            seed=19,
            environment={"sun": [1, 0.7, 0.1], "weather": {"flashes": [{"at_s": 0.5}]}},
            place=[dict(id="case", asset="kit.solid@1", params={"size": [0.5, 0.4, 0.7]}, at=[1, 0])],
            floor={"size": [16, 16], "height": 10},
        )
        self.assertNotIn("visible_flashes", Venue.model_validate(venue).model_dump())
        for wrong in [[0.5, 0.5], [3]]:
            with self.assertRaises(ValueError):
                Venue.model_validate({**venue, "visible_flashes": wrong})
        venue["visible_flashes"] = [0.5]
        board = dict(
            version=1,
            id="sky",
            title="Blick",
            sets={"deck": "deck.yaml"},
            shots=[
                dict(
                    shot="entry",
                    world="deck",
                    target="case",
                    mode="cross",
                    frames=24,
                    arc=0,
                    pitch=0,
                    pitch_arc=0,
                    fill=0.36,
                    note="Standing at the shore",
                )
            ],
        )
        path = self.root / "board.yaml"
        out = self.root / "shoot"
        write_yaml(self.root / "deck.yaml", venue)
        write_yaml(path, board)
        self.cli(0, "stage", path, "--out", out)
        prior = out / "stage.json"
        book = read(prior)
        original = book["sets"]["deck"]
        self.assertEqual(original["lightning"][0]["status"], "placed")
        scene = read(out / "sets/deck/studio/scene.yaml")
        self.assertEqual(
            scene["environment"]["weather"]["flashes"][0]["bolt"], original["lightning"][0]["bolt"]
        )
        board["shots"][0]["frames"] = 30
        write_yaml(path, board)
        args = ("stage", path, "--match", prior, "--plan-only")
        again = self.cli(0, *args)["plan"]["sets"]["deck"]
        self.assertEqual(again["signature"], original["signature"])
        self.assertEqual(directions(again["lightning"]), directions(original["lightning"]))
        original["lightning"][0]["bolt"]["ground_m"][0] += 1.0
        write_json(prior, book)
        self.assertIn("differs", self.cli(2, *args)["message"])

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_sky_mirror_occlusion_and_seek(self):
        def capture():
            p = self.project()
            with Renderer(p, Profile(216, 2, 64, 1024, shutter=0)) as r:
                peak = r.frame(12, linear=True)
                quiet = r.frame(0, linear=True)
                after = r.frame(15, linear=True)
                np.testing.assert_array_equal(r.frame(12, linear=True), peak)
                r.discharges.events = ()
                self.assertTrue(np.isfinite(peak).all())
                np.testing.assert_array_equal(r.frame(0, linear=True), quiet)
                self.assertGreater((after - r.frame(15, linear=True)).max(), 0.25)
                delta = peak - r.frame(12, linear=True)
                self.assertEqual(r.ctx.error, "GL_NO_ERROR")
                return delta

        clear = capture()
        self.story["objects"].append(
            dict(
                id="beam",
                asset="kit.solid@1",
                pos=[0, 0.44, -5],
                params=dict(size=[3, 0.86, 0.12], surface="cedar", color="21241F"),
            )
        )
        masked = capture()
        self.assertGreater(clear[:100].max(), 2)
        self.assertGreater(clear[150:185].max(), 1)
        self.assertLess(masked[150:185].max(), 0.04)
        np.testing.assert_allclose(masked[:100], clear[:100], atol=2e-5)
