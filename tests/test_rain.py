"""Directional weather is clipped by actual moving covers and the camera depth buffer."""

import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.rain import ContactSpray, field
from meridian.render import Profile, Renderer
from meridian.spec import Rain


class Weather(Sandbox):
    def test_falling_point_has_stationary_texel_coordinates(self):
        for wind in ([0, 0], [1.2, -4], [-3, 1.3]):
            spec = Rain(center=[3, 12, -4], size=[16, 7, 10], speed=6, wind=wind)
            m, size, extent = field(spec)
            a = np.array([9.0, 15.0, -2.0, 1.0])
            b = a + [wind[0], -6, wind[1], 0]
            np.testing.assert_allclose((m @ a)[:2], (m @ b)[:2], atol=1e-14)
            self.assertLess((m @ a)[2], (m @ b)[2])
            self.assertEqual(max(size), spec.resolution)
            np.testing.assert_allclose(extent, np.array([16, 10]) + np.abs(wind) * 7 / 6)
            for x in (-8, 8):
                for z in (-5, 5):
                    for y in (-3.5, 3.5):
                        u = m @ np.array([3 + x, 12 + y, -4 + z, 1])
                        self.assertLessEqual(np.max(abs(u[:3])), 1.00001)

    def test_nonsensical_field(self):
        for invalid in [
            dict(mm_per_hour=0),
            dict(wind=[-50, 16]),
            dict(resolution=1234),
            dict(wetness=1.1),
        ]:
            with self.assertRaises(ValueError):
                Rain(center=[0, 0, 0], size=[7, 7, 7], **invalid)

    def scene(self, cover, spray=False):
        self.story["environment"].update(
            rain=dict(
                center=[0, 2, 0],
                size=[12, 5, 12],
                wind=[0, 0],
                scattering=4,
                mm_per_hour=50,
                resolution=512,
            ),
            haze=dict(center=[0, 2, 0], size=[10, 5, 10], local_lights=True),
        )
        self.story["objects"] = [
            dict(
                id="road",
                asset="kit.solid@1",
                pos=[0, -0.05, 0],
                params=dict(size=[18, 0.1, 18], surface="asphalt", color="3b3c41"),
            )
        ]
        if cover:
            self.story["objects"].append(
                dict(
                    id="roof",
                    asset="kit.solid@1",
                    pos=[0, 5, 0],
                    params=dict(size=[14, 0.4, 14]),
                    motion=dict(
                        type="path", keys=[dict(frame=0, pos=[0, 0, 0]), dict(frame=6, pos=[17, 0, 0])]
                    ),
                )
            )
        if spray:
            self.story["objects"].append(
                dict(
                    id="hub",
                    asset="kit.solid@1",
                    pos=[0, 0.37, 0],
                    params=dict(size=[0.10, 0.10, 0.10]),
                    motion=dict(
                        type="path",
                        keys=[
                            dict(frame=0, pos=[-1.6, 0, 0]),
                            dict(frame=8, pos=[0.3, 0, 0], curve="linear"),
                            dict(frame=23, pos=[0.3, 0, 0]),
                        ],
                    ),
                )
            )
            self.story["environment"]["rain"]["wakes"] = [
                dict(attach="hub", radius=0.37, pos=[0, 0, 0.4], gain=3.0),
                dict(attach="hub", radius=0.37, pos=[0, 0, -0.4], gain=3.0),
            ]
        self.story["shots"] = [
            dict(
                id="road",
                note="Hold steady",
                frames=24 if spray else 12,
                camera=dict(keys=[dict(t=i, eye=[0, 1.17, 4], aim=[0, 0.5, -1], fov=41) for i in [0, 1]]),
            )
        ]
        return self.project()

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_wet_track_is_seekable(self):
        profile = Profile(height=144, samples=3, atlas=1024)
        with Renderer(self.scene(False, True), profile) as r:
            field = r.rain.spray
            active = r.frame(6, linear=True)
            after = r.frame(23, linear=True)
            r.rain.spray = None
            self.assertGreater((active - r.frame(6, linear=True)).max(), 0.002)
            np.testing.assert_array_equal(after, r.frame(23, linear=True))
            r.rain.spray = field
            np.testing.assert_array_equal(active, r.frame(6, linear=True))

    def test_wheel_contact_keeps_its_old_drops_while_braking(self):
        p = self.scene(False, True)
        s = ContactSpray(p.rig, p.scene.environment.rain)
        start = s.rows(0.20)
        self.assertGreater(len(start), 10)
        np.testing.assert_allclose(start[:, 1], 0, atol=1.0e-6)
        np.testing.assert_allclose(start[:, 4], 5.7, atol=1.0e-5)
        self.assertAlmostEqual(np.ptp(start[:, 2]), 0.8, places=5)
        tail = s.rows(0.45)
        self.assertGreater(len(tail), 0)
        self.assertGreater(tail[:, 3].min(), 0.10)
        self.assertEqual(len(s.rows(0.9)), 0)
        np.testing.assert_array_equal(start, s.rows(0.20))
        self.assertLessEqual(len(s.samples), s.bins + 1)

    def test_swept_water_reaches_current_subframe_then_disappears(self):
        p = self.scene(False, True)
        spray = ContactSpray(p.rig, p.scene.environment.rain)

        def at(t):
            return spray.tracks(p.rig.matrices(t), t / p.scene.fps)

        count, axes, params = at(6.125)
        self.assertEqual(count, 4)
        self.assertAlmostEqual(axes[0, 0], -1.6 + 6.125 * 1.9 / 8, places=6)
        self.assertAlmostEqual(params[0, 1], 0.1, places=6)
        self.assertGreater(params[0, 2], params[2, 2])
        self.assertEqual(params[2, 3], 0)
        self.assertEqual(at(23)[0], 0)
        self.assertEqual(at(0)[0], 0)
        np.testing.assert_array_equal(axes, at(6.125)[1])

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_weather_clock_replays_in_an_independent_project(self):
        self.story["fps"] = 24
        self.story["environment"]["panes"] = [dict(pos=[0.6, 1, 2.2], size=[1.0, 1.6], beads=1)]
        p = self.scene(False)
        profile = Profile(height=144, samples=4, atlas=1024, shutter=144)
        baseline = profile.key(p, "road")
        with Renderer(p, profile) as r:
            ref = r.frame(8, linear=True)
            early = r.frame(2, linear=True)
        self.assertGreater(np.max(np.abs(early - ref)), 0.01)
        self.story["environment"]["rain"]["offset_s"] = 0.25
        following = self.project()
        self.assertNotEqual(baseline, profile.key(following, "road"))
        with Renderer(following, profile) as r:
            np.testing.assert_array_equal(r.frame(2, linear=True), ref)
            r.frame(11, linear=True)
            np.testing.assert_array_equal(r.frame(2, linear=True), ref)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_horizontal_glass_shelters_the_same_volume(self):
        self.story["environment"]["panes"] = [
            dict(pos=[0, 5, 0], rot=[90, 0, 0], size=[16, 16], corner=0.05)
        ]
        with Renderer(self.scene(False), Profile(height=144, samples=1, atlas=1024, shutter=0)) as r:
            wet = r.frame(4, linear=True)
            r.rain.spec.scattering = 0.0
            np.testing.assert_array_equal(wet, r.frame(4, linear=True))

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_canopy_and_seeded_replay(self):
        profile = Profile(height=144, samples=3, atlas=1024, shutter=0)
        with Renderer(self.scene(True), profile) as r:

            def capture(t):
                r.rain.spec.scattering = 4.0
                wet = r.frame(t, linear=True)
                r.rain.spec.scattering = 0.0
                base = r.frame(t, linear=True)
                return wet - base

            opened = capture(9)
            self.assertGreater(np.max(opened), 0.01)
            self.assertGreater(np.count_nonzero(opened), 300)
            self.assertFalse(capture(0).any())
            np.testing.assert_array_equal(opened, capture(9))
            self.assertFalse(np.array_equal(opened, capture(10)))
