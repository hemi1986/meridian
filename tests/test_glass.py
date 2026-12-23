"""Plane-parallel glazing. Separate numerical checks and captured pixel displacement."""

import math
import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.glass import response
from meridian.render import Profile, Renderer, pane_clearance
from meridian.spec import Pane


def glass_scene(story, z=0.0, yaw=40, thickness=84, absorption=(0, 0, 0), reflectance=0.04):
    pane = dict(
        pos=[0, 0, 1.14],
        rot=[0, yaw, 0],
        size=[1.6, 1.4],
        reflectance=reflectance,
        roughness=0.0,
        thickness_mm=thickness,
        absorption_m=absorption,
    )
    story["environment"] = dict(
        sun=[1, 1, 1], ambient=[0.0] * 3, fill=[0.0] * 3, sun_rgb=[0.0] * 3, panes=[pane]
    )
    story["objects"] = [
        dict(
            id="step",
            asset="kit.solid@1",
            pos=[-0.37, 0, z - 0.01],
            params=dict(shape="box", surface="light", size=[0.74, 0.56, 0.02], color="909090"),
        )
    ]
    key = dict(eye=[0, 0, 2.0], aim=[0, 0, 0], fov=40, t=0.0)
    story["shots"] = [
        dict(
            id="optics",
            note="Measure a vertical edge.",
            frames=2,
            camera=dict(keys=[key, dict(key, t=1.0)]),
        )
    ]
    return story


class Slab(Sandbox):
    def test_energy_and_oblique_absorption(self):
        clear = Pane(size=(1, 1), thickness_mm=18, reflectance=0.04)
        self.assertAlmostEqual(response(clear, 1.0)["reflectance"][0], 2 * 0.04 / 1.04)
        self.assertAlmostEqual(response(clear, 1.0)["lateral_m"], 0)
        tinted = clear.model_copy(update=dict(absorption_m=(18, 2, 0)))
        for c in np.linspace(0.001, 1, 151):
            plain = response(clear, c)
            obs = response(tinted, c)
            np.testing.assert_allclose(plain["transmission"] + plain["reflectance"], 1.0, atol=2e-12)
            self.assertTrue(np.all(obs["transmission"] + obs["reflectance"] <= 1.0 + 1e-12))
            self.assertTrue(np.all(np.diff(obs["transmission"]) > 0))
            self.assertLessEqual(obs["lateral_m"], 0.018)
        self.assertGreater(response(tinted, 0.2)["distance_m"], response(tinted, 0.78)["distance_m"])
        air = Pane(size=(1, 1), thickness_mm=40, reflectance=0)
        np.testing.assert_allclose(response(air, 0.5)["transmission"], 1.0)
        self.assertAlmostEqual(response(air, 0.5)["lateral_m"], 0.0)

    def test_near_clip_accounts_for_finite_moving_thin_or_thick_panes(self):
        for thickness in (0, 12):
            pane = Pane(size=(1, 2), attach="window", thickness_mm=thickness)
            window = np.eye(4)
            window[:3, 3] = [2, 0, 3]
            frame = np.eye(4)
            frame[:3, :3] = [[0, 0, 1], [0, 1, 0], [-1, 0, 0]]

            def radius(point, limit=9):
                return pane_clearance([(pane, frame)], {"window": window}, np.array(point), limit)

            self.assertAlmostEqual(radius([2.35, 0.8, 2.7]), 0.35)
            self.assertAlmostEqual(radius([1.65, -0.8, 3.3]), 0.35)
            self.assertAlmostEqual(radius([2.0, 1.4, 3.8]), 0.5)
            self.assertAlmostEqual(radius([2.0, 1.4, 3.8], 0.12), 0.12)
            self.assertAlmostEqual(radius([2.0, 1.4, 40.0]), 9)

    def test_wire_compatibility_and_inspection(self):
        default = Pane(size=(1, 1)).model_dump()
        self.assertNotIn("thickness_mm", default)
        self.assertNotIn("absorption_m", default)
        for kw in [
            dict(thickness_mm=7, absorption_m=[0, -1, 0]),
            dict(absorption_m=[0.1, 0.2, 0.3]),
            dict(thickness_mm=-1),
        ]:
            with self.assertRaises(ValueError):
                Pane(size=[1, 1], **kw)
        self.story = glass_scene(self.story)
        p = self.project()
        point = p.rig.inspect(0)["slabs"][0]
        self.assertAlmostEqual(point["cosine"], math.cos(math.radians(40)))
        self.assertGreater(point["lateral_m"], 0.02)
        self.story = glass_scene(self.story, thickness=0)
        self.assertNotIn("slabs", self.project().rig.inspect(0))

    def capture(self, **changes):
        self.story = glass_scene(self.story, **changes)
        project = self.project()
        with Renderer(project, Profile(216, 1, 64, 1024, reflect=False)) as renderer:
            pixels = renderer.frame(0, linear=True)
            self.assertTrue(np.isfinite(pixels).all())
            self.assertEqual(renderer.ctx.error, "GL_NO_ERROR")
            return pixels

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_screen_displacement_decays_and_reverses(self):
        def edge(pixels):
            line = pixels[105:111, 177:207, 1].mean(axis=0)
            self.assertGreater(line[:5].mean(), 0.2)
            line /= line[:5].mean()
            return np.clip(line, 0, 1).sum() - 15

        def predicted(z):
            theta = math.radians(40)
            c = math.cos(theta)
            k = math.sqrt(1 - (math.sin(theta) / 1.5) ** 2)
            shift = 0.084 * math.sin(theta) * (1 - c / (1.5 * k))
            return shift * 108 / math.tan(math.radians(20)) / (2 - z)

        near = edge(self.capture())
        far = edge(self.capture(z=-2))
        back = edge(self.capture(yaw=-40))
        reverse_face = edge(self.capture(yaw=-140))
        self.assertAlmostEqual(near, predicted(0), delta=0.36)
        self.assertAlmostEqual(far, predicted(-2), delta=0.28)
        self.assertAlmostEqual(back, -near, delta=0.36)
        self.assertAlmostEqual(reverse_face, near, delta=0.1)
        self.assertAlmostEqual(edge(self.capture(yaw=0)), 0, delta=0.15)
        self.assertAlmostEqual(edge(self.capture(reflectance=0)), 0, delta=0.15)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_green_tint_uses_metric_path_length(self):
        clear = self.capture(yaw=0)
        tinted = self.capture(yaw=0, absorption=(12, 0, 6))
        ratio = tinted[108, 184] / clear[108, 184]
        c = math.cos(math.atan(7.5 / 108 * math.tan(math.radians(20))))
        pane = Pane(size=[1.6, 1.4], thickness_mm=84, reflectance=0.04)
        key = "transmission"
        expected = (
            response(pane.model_copy(update=dict(absorption_m=(12, 0, 6))), c)[key] / response(pane, c)[key]
        )
        np.testing.assert_allclose(ratio, expected, rtol=0.004)
