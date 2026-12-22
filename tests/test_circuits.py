"""Light continuity is a property of the set, not a behaviour of the player."""

import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.io import read, write_yaml
from meridian.light import card_data
from meridian.project import Project
from meridian.render import Profile, Renderer, exposure_center, samples
from meridian.spec import Circuit, Switch
from meridian.staging import stage


class Circuits(Sandbox):
    def setUp(self):
        super().setUp()
        self.env = self.story["environment"]
        self.env.update(sun_rgb=[0, 0, 0], fill=[0, 0, 0], ambient=[0, 0, 0])
        self.env["panels"][0]["circuit"] = "sign"
        self.env["circuits"] = [dict(id="sign", objects=["glow"], keys=[dict(frame=6, level=0)])]
        self.story["shots"] = [
            dict(
                id="hold",
                frames=14,
                note="Look at the sign",
                auto=dict(target="housing", mode="hold", yaw=0, pitch=0, radius=1, fill=0.75),
            )
        ]
        del self.story["objects"][2]["motion"]

    def test_fractional_time_is_seekable(self):
        c = Circuit(
            id="bar",
            initial=0.25,
            keys=[Switch(frame=4, level=0.75, curve="linear"), Switch(frame=5, level=0)],
        )
        self.assertEqual([c.level(t) for t in (15, 2.5, 0, 4.99, 5)], [0, 0.5625, 0.25, 0.75, 0])
        self.assertEqual(c.level(4.99, exposure=5), 0)
        self.assertEqual(c.level(2.94, exposure=3), c.level(2.94))
        env = self.project().scene.environment
        cards = card_data(env.panels, np.eye(4), slots={"sign": 3})
        self.assertEqual(cards[0, 3, 3], 3.0)
        off = card_data(env.panels, np.eye(4), levels=env.levels(6))
        self.assertFalse(off[0, 3].any())

    def test_shutter_covers_the_entire_interval_even_at_cuts(self):
        for width in (0.4, 1):
            for f in (12, 15, 19):
                center = exposure_center(12, 20, f, width)
                t = [center + dt * width for _, dt, _, _ in samples(16)]
                self.assertGreater(min(t), 12)
                self.assertLess(max(t), 19)
                np.testing.assert_allclose(np.diff(t), width / 16)
        self.assertEqual(exposure_center(12, 20, 12, 0), 12)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_shutter_blurs_motion_but_keeps_switch_frames_black(self):
        self.env["circuits"][0]["keys"].append(dict(frame=7, level=1))
        with Renderer(self.project(), Profile(height=144, samples=6, atlas=1024, shutter=180)) as r:
            self.assertGreater(r.frame(5, linear=True).mean(), 0.025)
            self.assertLess(r.frame(6, linear=True).max(), 0.0005)
            on = r.frame(7, linear=True)
            self.assertGreater(on.mean(), 0.025)
            np.testing.assert_array_equal(on, r.frame(7, linear=True))

    def test_switchable_static_mesh_retains_batching(self):
        p = self.project()
        p.compile()
        self.assertEqual(list(p.draws), ["@world"])
        ids = p.draws["@world"].circuits
        self.assertEqual(int(sum(ids)), len(p.nodes["glow"].v))
        self.env["circuits"][0]["keys"][0]["frame"] = 11
        q = self.project()
        self.assertEqual(p.geometry, q.geometry)
        self.assertNotEqual(Profile().key(p, "hold"), Profile().key(q, "hold"))

    def test_reject_ambiguous_or_dangling_switches(self):
        for error, field, value in [
            ("strictly increasing", "keys", [dict(frame=3, level=1)] * 2),
            ("unknown circuit objects", "objects", ["missing"]),
            ("after the end", "keys", [dict(frame=14, level=1)]),
            ("duplicate light source", "objects", ["glow", "glow"]),
        ]:
            doc = self.env["circuits"][0]
            prev = doc[field]
            doc[field] = value
            with self.assertRaisesRegex(ValueError, error):
                self.project().scene
            doc[field] = prev
        self.env["circuits"].append(dict(id="extra", objects=["glow"]))
        with self.assertRaisesRegex(ValueError, "only use one circuit"):
            self.project().scene
        self.env["circuits"].clear()
        with self.assertRaisesRegex(ValueError, "unknown panel circuit"):
            self.project().scene

    def test_stage_carries_light_and_never_fades_across_cut(self):
        venue = dict(
            version=1,
            seed=10,
            environment=dict(sun=[1, 0.2, 1], circuits=[dict(id="bulb", objects=["bulb"])]),
            objects=[
                dict(id="bulb", asset="kit.solid@1", params=dict(size=[0.5, 0.4, 0.7], surface="light"))
            ],
        )
        take = dict(world="deck", target="bulb", mode="hold", frames=18, arc=0, note="Stationary light")
        board = dict(
            version=1,
            id="fade",
            title="Fade",
            sets=dict(deck="deck.yaml"),
            shots=[
                dict(take, shot="a"),
                dict(take, shot="b", switches=[dict(frame=12, level=0, circuit="bulb", curve="linear")]),
            ],
        )
        path = self.root / "script.yaml"
        write_yaml(self.root / "deck.yaml", venue)
        write_yaml(path, board)
        out = self.root / "out"
        self.assertTrue(stage(path, out)["ok"])
        first = read(out / "stage.json")
        self.assertEqual(first["shots"][1]["switches"][0]["film"], 30)
        env = Project(out / "sets/deck").scene.environment
        self.assertEqual([env.levels(t)["bulb"] for t in (0, 17, 18, 24, 30, 35)], [1, 1, 1, 0.5, 0, 0])
        board["requires_lights"] = dict(deck=dict(bulb=0))
        board["shots"].pop()
        write_yaml(path, board)
        with self.assertRaisesRegex(ValueError, "initial brightness"):
            stage(path, plan_only=True)
        other = self.root / "next"
        self.assertTrue(stage(path, other, match=out / "stage.json", carry=True)["ok"])
        self.assertEqual(Project(other / "sets/deck").scene.environment.levels(0), dict(bulb=0))

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_four_channels_shared_generator_independent_gains(self):
        lights = self.env["circuits"]
        self.env["panels"].clear()
        for i in range(1, 4):
            name = f"glow{i}"
            self.story["objects"].append(
                {**self.story["objects"][1], "id": name, "seed": 123, "pos": [(i - 2) * 0.55, 0.5, 0.267]}
            )
            lights.append(
                dict(id=f"channel{i}", objects=[name], initial=0, keys=[dict(frame=6 + i, level=1)])
            )
        with Renderer(self.project(), Profile(height=144, samples=1, atlas=1024, shutter=0)) as r:
            np.testing.assert_allclose(r.frame(6, linear=True), 0, atol=0.0002)
            steps = [r.frame(i, linear=True).sum() for i in (7, 8, 9)]
            self.assertTrue(0 < steps[0] < steps[1] < steps[2])
            self.assertEqual(next(iter(r.transport.lightmaps.values())).shape[1], 20)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_off_removes_direct_reflected_and_baked_light(self):
        profile = Profile(height=144, samples=2, atlas=1024, shutter=0)
        with Renderer(self.project(), profile) as r:
            dark = r.frame(8, linear=True)
            on = r.frame(3, linear=True)
            np.testing.assert_array_equal(r.frame(8, linear=True), dark)
            m = next(iter(r.transport.lightmaps.values()))
            self.assertGreater(m[:, 4:7].max(), 0.01)
            self.assertLess(m[:, :3].max(), 0.00001)
            self.assertGreater(on.mean(), 0.025)
            self.assertLess(dark.max(), 0.0005)
        self.env["circuits"].clear()
        del self.env["panels"][0]["circuit"]
        with Renderer(self.project(), profile) as r:
            np.testing.assert_allclose(r.frame(3, linear=True), on, rtol=0.002, atol=0.0002)
