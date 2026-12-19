"""Particle clocks and spatial checks, plus opt-in scene-linear GPU coverage."""

import os
import unittest
from unittest.mock import MagicMock

import numpy as np
from test_engine import Sandbox

from meridian.effects import RECIPES, STRIDE, integrate, transmittance
from meridian.io import write_yaml
from meridian.particle_pass import ParticlePass, depth_parameters
from meridian.render import Profile, Renderer, optics


class Effects(Sandbox):
    def test_seek_subframes_and_input_order(self):
        self.story["effects"] = [
            dict(id=k, kind=k, stop=15, extent=[0.4, 0.51, 0.2], warmup=0.55) for k in RECIPES
        ]
        p = self.project()
        fx = p.rig.fx
        e, d = np.array([0.5, 0.4, 4]), np.array([0, 0, -1])
        mid = fx.packet(12.375, e, d)
        self.assertGreater(len(mid), 100)
        self.assertEqual(mid.dtype, np.float32)
        self.assertTrue(mid.flags.c_contiguous)
        self.assertEqual(mid.shape[1], STRIDE)
        self.assertTrue((mid[:, 3] > 0).all())
        self.assertTrue((mid[:, 7] >= 0).all())
        self.assertTrue(np.all(np.diff(mid[:, :3] @ d) <= 0))
        self.assertGreater(mid[:, 14].max(), 5)
        self.assertEqual(fx.packet(500, e, d).shape, (0, STRIDE))
        self.assertGreater(len(fx.packet(0, e, d)), 0)
        np.testing.assert_array_equal(mid, fx.packet(12.375, e, d))
        self.story["effects"].reverse()
        np.testing.assert_array_equal(mid, self.project().rig.fx.packet(12.375, e, d))
        self.story["seed"] += 1
        self.assertFalse(np.array_equal(mid, self.project().rig.fx.packet(12.375, e, d)))

    def test_follow_source_only_until_release(self):
        self.story["effects"] = [
            dict(id="leak", kind="steam", stop=2, rate=48, attach="hand", pos=[0.49, 0, 0])
        ]
        before = self.project()
        report = before.rig.fx.inspect(16)["leak"]
        self.assertEqual(report["live"], 4)
        self.assertFalse(report["emitting"])
        lag = before.rig.fx.all(16)
        np.testing.assert_array_equal(lag, before.rig.fx.all(16))
        self.story["objects"][2]["motion"] = {
            "type": "path",
            "keys": [
                dict(frame=0),
                dict(frame=2, rot=[0, 0, 122 * 2 / 24]),
                dict(frame=16, rot=[0, 0, 640]),
            ],
        }
        after = self.project()
        self.assertGreater(
            np.linalg.norm(report["origin_m"] - after.rig.fx.inspect(16)["leak"]["origin_m"]), 0.25
        )
        # Compare with a changed track that is identical right up to the last birth.
        self.story["objects"][2]["motion"]["keys"][-1]["rot"] = [0, 0, 77]
        self.story["objects"][2]["motion"]["keys"][1]["rot"] = [0, 0, 0]
        self.story["objects"][2]["motion"]["keys"].insert(2, dict(frame=3))
        first = self.project().rig.fx
        self.story["objects"][2].pop("motion")
        static = self.project().rig.fx
        np.testing.assert_array_equal(first.all(16), static.all(16))
        self.assertFalse(np.array_equal(static.all(16), lag))
        np.testing.assert_allclose(
            integrate(np.array([[0.2, 0, 0]]), (0.2, 0, 0), 1.2, 0, np.array([[3.0]])), [[0.6, 0, 0]]
        )

    def test_medium_integral_matches_quadrature_and_clips_at_surface(self):
        a = np.zeros((1, STRIDE), np.float32)
        a[0, :4] = [0, 0, 3, 1]
        a[0, 7] = 2
        origin = np.zeros(3)
        ends = np.array([[0, 0, z] for z in [1, 2, 3, 4, 10, -5]] + [[3, 0, 3]])
        np.testing.assert_allclose(
            transmittance(a, origin, ends), np.exp([0, 0, -1, -2, -2, 0, 0]), atol=1e-8
        )
        np.testing.assert_allclose(
            transmittance(np.repeat(a, 2, axis=0), origin, ends),
            np.exp([0, 0, -2, -4, -4, 0, 0]),
            atol=1e-8,
        )
        pts = np.array([[0.24, 0.03, z] for z in np.linspace(2.2, 4.4, 27)])
        distances = np.linalg.norm(pts, axis=1)
        ray = pts / distances[:, None]
        s = np.linspace(0, 1, 2049)
        v = ray[:, None, :] * (distances[:, None] * s[None, :])[:, :, None] - a[0, :3]
        kernel = np.maximum(0, 1 - (v * v).sum(2)) ** 2
        tau = np.trapezoid(kernel, x=s, axis=1) * distances * 2 * 15 / 16
        np.testing.assert_allclose(transmittance(a, origin, pts), np.exp(-tau), atol=1e-6)
        np.testing.assert_allclose(transmittance(a, np.array([0, 0, 3]), [[0, 0, 5]]), [np.exp(-1)])
        a[:, 14] = 10
        np.testing.assert_array_equal(transmittance(a, origin, ends), np.ones(len(ends)))

    def test_depth_decode_for_wide_and_tall_jittered_lens(self):
        rig = self.project().rig
        for tall in (False, True):
            cam = rig.camera(8.27, tall)
            cam.aperture = 0.025
            eye, m, axes = optics(cam, *Profile(144, portrait=tall).size, [0.31, -0.27], [0.26, 0.15], 1.2)
            a, b = depth_parameters(m, eye, axes["axisZ"])
            for z in (0.8, 1.25, 4, 11.3, 391.0, 1500.0):
                clip = m @ np.r_[eye + z * cam.ahead + 0.15 * cam.up + 0.31 * cam.right, 1.0]
                depth = (clip[2] / clip[3] + 1) * 0.5
                self.assertAlmostEqual(b / (2 * depth - 1 + a), z, places=7)

    def test_stage_rejects_smoke_hiding_mandatory_landmark(self):
        world = {
            "version": 1,
            "seed": 21,
            "environment": {"sun": [1, 1, 1]},
            "objects": [{"id": "mask", "asset": "kit.panel@1", "params": {"size": [0.94, 0.97, 0.05]}}],
        }
        shot = dict(
            world="bay",
            shot="hold",
            frames=10,
            note="Watch the face",
            target="mask",
            must_see=["mask:face"],
            mode="hold",
            arc=0,
            yaw=0,
            pitch=0,
            radius=0.78,
            effects=[
                dict(
                    id="cloud",
                    kind="smoke",
                    pos=[0, 0, 0.54],
                    radius=0.46,
                    velocity=[0, 0, 0],
                    rate=240,
                    density=4,
                    life=1,
                    warmup=0.45,
                    stop=10,
                )
            ],
        )
        story = dict(id="screen", version=1, title="Obscured", sets={"bay": "bay.yaml"}, shots=[shot])
        write_yaml(self.root / "bay.yaml", world)
        file = self.root / "list.yaml"
        write_yaml(file, story)
        self.assertIn("hold", self.cli(3, "stage", file, "--plan-only")["blocked"])
        shot["min_transmission"] = 0
        write_yaml(file, story)
        self.cli(0, "stage", file, "--plan-only")
        shot["min_transmission"] = 0.55
        # A large source behind the sign can expand into the sightline.
        shot["effects"][0]["pos"] = [0, 0, -1.7]
        write_yaml(file, story)
        self.cli(3, "stage", file, "--plan-only")
        shot["effects"][0]["pos"] = [0, 0, -7.0]
        write_yaml(file, story)
        self.cli(0, "stage", file, "--plan-only")

    def test_validate_sources_and_explicit_budget(self):
        self.assertIn("schema", self.cli(0, "schema", "effect"))
        base = dict(id="fog", kind="smoke", start=1, stop=24)
        for update, reason in [
            ({"attach": "hand:tip"}, "anchor"),
            ({"start": 24}, "stop"),
            ({"stop": 25}, "timeline"),
            ({"extent": [1, -2, 3]}, "extent"),
            ({"rate": 2000, "life": 11, "warmup": 5}, "budget"),
            ({"wind": [1e9, 0, 0]}, "wind"),
            ({"kind": "fog"}, "kind"),
        ]:
            self.story["effects"] = [dict(base, **update)]
            with self.assertRaisesRegex(ValueError, reason):
                self.project()
        self.story["effects"] = [base, base.copy()]
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.project()

    def test_cache_identity_and_effect_inspection(self):
        profile = Profile(144)
        plain = self.project()
        self.assertIsNone(plain.rig.fx)
        self.assertNotIn("effects", plain.scene.model_dump())
        self.story["effects"] = [
            dict(id="pipe", kind="steam", stop=21, attach="housing", pos=[0.38, 0.2, 0.3])
        ]
        p = self.project()
        report = self.cli(0, "inspect", self.root, "--frame", 18)["effects"]["pipe"]
        self.assertTrue(report["emitting"])
        self.assertGreater(report["live"], 25)
        self.assertEqual(report["origin_m"], [0.38, 0.2, 0.3])
        self.assertNotEqual(profile.key(plain, "shot-001"), profile.key(p, "shot-001"))
        self.story["effects"][0]["density"] = 2.2
        self.assertNotEqual(profile.key(p, "shot-002"), profile.key(self.project(), "shot-002"))
        self.assertEqual(p.geometry, plain.geometry)

    def test_particle_pass_splits_on_transparent_layers_without_double_draw(self):
        self.story["effects"] = [dict(id="dust", kind="dust", extent=[1.6, 1.3, 1.8], rate=240, stop=24)]
        p = self.project()
        renderer = MagicMock()
        renderer.p = p
        renderer.transport.illum = {}
        renderer.depth.height = 144
        renderer.items = []
        layer = ParticlePass(renderer)
        renderer.ctx.framebuffer.assert_called_once_with([renderer.raw])
        self.assertEqual(layer.depth.compare_func, "")
        cam = p.rig.camera(10)
        eye, m, axes = optics(cam, 256, 144, [0, 0], [0, 0])
        layer.prepare(10, eye, axes, m, (0, 0), (0.5, 0.5))
        boundary = -layer.distances[len(layer.distances) // 2]
        layer.behind(boundary)
        layer.behind(boundary)
        layer.behind()
        layer.behind()
        self.assertEqual(layer.vao.render.call_count, 2)
        values = np.concatenate([c.args[0] for c in layer.stream.write.call_args_list])
        np.testing.assert_array_equal(values, layer.particles)
        self.assertEqual(len(values), sum(c.kwargs["instances"] for c in layer.vao.render.call_args_list))
        layer.prepare(0, eye, axes, m, (0, 0), (0.5, 0.5))
        layer.behind()
        self.assertEqual(layer.vao.render.call_count, 2)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_scene_linear_effects_repeat_and_obey_opaque_depth(self):
        self.story["objects"] = self.story["objects"][:1]
        self.story["objects"][0]["params"].update(shape="box", size=[12, 10, 0.4])
        self.story["shots"][0]["auto"].update(mode="hold", yaw=0, pitch=0, radius=1.1)
        self.story["effects"] = [
            dict(
                id="flash",
                kind="sparks",
                pos=[0, 0, -1.1],
                velocity=[0, 0, 0],
                rate=350,
                life=0.18,
                radius=0.026,
                stop=14,
            )
        ]
        profile = Profile(height=144, samples=2, atlas=1024, gi="baked", shutter=0)
        with Renderer(self.project(), profile) as r:
            occluded = r.frame(8, linear=True)
            np.testing.assert_array_equal(occluded, r.frame(8, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")
        self.story["effects"][0]["pos"] = [0, 0, 0.98]
        with Renderer(self.project(), profile) as r:
            active = r.frame(8, linear=True)
            self.assertTrue(np.isfinite(active).all())
            self.assertGreater((active - occluded).max(), 1.0)
            np.testing.assert_array_equal(active, r.frame(8, linear=True))
        self.story["effects"] = []
        with Renderer(self.project(), profile) as r:
            np.testing.assert_allclose(r.frame(8, linear=True), occluded, atol=0.002)
