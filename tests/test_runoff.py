"""Water on the set clock, view attenuation and light from actual spark positions."""

import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.effects import LIGHTS, STRIDE, spark_energy, transmittance
from meridian.render import Profile, Renderer
from meridian.runoff import HZ, Runoff, discharge
from meridian.spec import BootTrail, Emitter, Haze
from meridian.spec import Runoff as Outlet


def faucet(**kwargs):
    config = dict(
        source="wash:spout",
        drain=[0, 0, 0.37],
        width=0.53,
        start_s=0,
        flow_l_s=0.22,
        slope=0.032,
        duration_s=4,
    )
    return Outlet(**(config | kwargs))


class Film(unittest.TestCase):
    def assert_conservative(self, f):
        v = f.balance()
        self.assertAlmostEqual(v["inlet_l"], v["retained_l"] + v["drain_l"], places=10)
        self.assertGreaterEqual(f.depth.min(), 0)
        self.assertGreaterEqual(f.damp.min(), 0)
        self.assertLessEqual(f.damp.max(), 1)
        self.assertTrue(np.all(np.isfinite(f.surface())))

    def test_arrival_drying_and_backward_seek(self):
        f = Runoff(faucet(), [0, 0.565, 0], 4703)
        self.assertAlmostEqual(f.velocity * f.flight + 4.905 * f.flight**2, f.drop)
        self.assertEqual(f.time(-1), 0)
        f.seek(int(f.flight * HZ))
        self.assertEqual(f.fed, 0)
        f.seek(205)
        early = f.surface()
        self.assertGreater(f.fed, 0)
        self.assert_conservative(f)
        f.seek(5 * HZ)
        charged = f.fed
        self.assertGreater(f.drained, 0)
        self.assert_conservative(f)
        f.seek(7 * HZ)
        self.assertEqual(f.fed, charged)
        self.assertGreater(f.drained, 0.75 * f.fed)
        self.assertTrue(np.any((f.damp > 0.3) & (f.depth < 1e-5)))
        self.assert_conservative(f)
        f.seek(205)
        np.testing.assert_array_equal(early, f.surface())
        f.seek(12 * HZ)
        f.seek(205)
        np.testing.assert_array_equal(early, f.surface())
        self.assertEqual(discharge(0, 4), 0)
        self.assertEqual(discharge(4, 4), 0)

    def test_local_axes_seed_and_limiter(self):
        spec = faucet(flow_l_s=0.6, bore_mm=19, width=0.45, slope=0.04)
        a = Runoff(spec, [0.37, 0.565, 0.37], 826)
        b = Runoff(spec, [0, 0.565, 0], 826)
        c = Runoff(spec, [0, 0.565, 0], 827)
        np.testing.assert_allclose(a.axis, [-1.0, 0.0])
        np.testing.assert_allclose(a.axis @ a.side, 0.0)
        np.testing.assert_array_equal(a.bed, b.bed)
        self.assertFalse(np.array_equal(a.bed, c.bed))
        a.seek(430)
        self.assert_conservative(a)
        b.seek(430)
        np.testing.assert_array_equal(a.surface(), b.surface())

    def test_diagonal_bed_terminates_along_the_grate(self):
        cfg = faucet(drain=[0.13, 0, 0.37], drain_normal=[0, 2], fall_m=0.06)
        f = Runoff(cfg, [0, 0.565, 0], 21)
        np.testing.assert_array_equal(f.axis, [0.0, 1.0])
        self.assertAlmostEqual(f.start[1] + (f.ny - 1) * f.dx, cfg.drain[2])
        self.assertAlmostEqual(f.offset, cfg.drain[0])
        f.seek(6 * HZ)
        self.assertGreater(f.drained, 0)
        self.assert_conservative(f)
        for normal in ([0, -1], [1, 0]):
            with self.assertRaisesRegex(ValueError, "drain_normal"):
                Runoff(faucet(drain_normal=normal), [0, 0.565, 0], 21)
        with self.assertRaises(ValueError):
            faucet(drain_normal=[0, 0])

    def test_invalid_inputs(self):
        for source in ([0, 0.01, 0], [0, 0.5, 0.37], [0, 9.0, 0], [20.0, 0.5, 0]):
            with self.assertRaisesRegex(ValueError, "drop"):
                Runoff(faucet(), source, 0)
        for kwargs in (dict(bore_mm=5, flow_l_s=0.6), dict(duration_s=0), dict(width=-1), dict(slope=-1)):
            with self.assertRaises(ValueError):
                faucet(**kwargs)
        with self.assertRaises(ValueError):
            BootTrail(start=[0, 0], end=[0.1, 0.1])
        with self.assertRaises(ValueError):
            Haze(center=[0, 0, 0], size=[1, 0, 1])
        with self.assertRaisesRegex(ValueError, "only sparks"):
            Emitter(id="exhaust", kind="smoke", light_gain=2, stop=5)

    def test_finite_haze_segments_and_combined_optical_depth(self):
        haze = Haze(center=[1, 1, 1], size=[2, 2, 2], extinction=0.2)
        eye = np.array([-2.0, 1.0, 1.0])
        pts = [[-1, 1, 1], [1, 1, 1], [2, 1, 1], [6, 1, 1], [6, 7, 1], eye]
        tx = transmittance(None, eye, pts, haze)
        np.testing.assert_allclose(tx, np.exp(-0.2 * np.array([0, 1, 2, 2, 0, 0])))
        outside = transmittance(None, [-2, 3, 1], [[5, 3, 1]], haze)
        np.testing.assert_array_equal(outside, [1])
        dust = np.zeros((1, STRIDE))
        dust[0, :4] = [0, 1, 1, 0.2]
        dust[0, 7] = 0.3
        np.testing.assert_allclose(transmittance(dust, eye, pts, haze), tx * transmittance(dust, eye, pts))
        np.testing.assert_allclose(
            transmittance(None, [1, 1, 1], [[2, 2, 2]], haze), [np.exp(-0.2 * np.sqrt(3))]
        )


def arc(gain=16):
    return dict(
        id="flash",
        kind="sparks",
        pos=[0.14, 0.11, 0.41],
        start=1,
        stop=8,
        velocity=[0, 0, 0],
        rate=240,
        radius=0.004,
        life=0.35,
        light_gain=gain,
    )


class SetEffects(Sandbox):
    def test_fixed_anchor(self):
        for name in ("hand", "nothing", "housing:nothing"):
            self.story["environment"]["runoff"] = faucet(source=name).model_dump()
            with self.assertRaisesRegex(ValueError, "fixed outlet"):
                self.project()

    def test_stratified_lights_are_live_and_conserve_power(self):
        self.story["effects"] = [arc()]
        fx = self.project().rig.fx
        self.assertIsNone(fx.lights(0, 0.1))
        self.assertIsNone(fx.lights(22, 0.6))
        data = fx.all(5.25)
        self.assertGreater(len(data), LIGHTS)
        pos, power = fx.lights(5.25, 0.25)
        self.assertEqual(len(pos), LIGHTS)
        self.assertTrue(all(np.any(np.all(data[:, :4] == p, axis=1)) for p in pos))
        energy = spark_energy(data, 16)
        np.testing.assert_allclose(power.max(axis=1).sum(), energy.max(axis=1).sum(), rtol=1e-6)
        np.testing.assert_array_equal(pos, fx.lights(5.25, 0.25)[0])
        self.story["effects"] = [arc(8)]
        np.testing.assert_allclose(power / 2, self.project().rig.fx.lights(5.25, 0.25)[1])
        self.story["effects"] = [arc(0)]
        self.assertIsNone(self.project().rig.fx.lights(5.25, 0.25))

    def supply(self):
        self.story["objects"] = [
            dict(id="supply", asset="works.wash@1"),
            dict(
                id="ground",
                asset="kit.solid@1",
                pos=[0, -0.045, 0],
                params=dict(shape="box", size=[5, 0.09, 5], surface="concrete"),
            ),
        ]
        key = dict(t=0.0, eye=[0.95, 0.36, 0.91], aim=[0.392, 0.214, 0], fov=41)
        self.story["shots"] = [
            dict(id="test", note="Water", frames=72, camera=dict(keys=[key, dict(key, t=1.0)]))
        ]
        self.story["environment"]["runoff"] = faucet(
            source="supply:spout", drain=[0.408, 0, 0.413], width=0.55, start_s=0.18, duration_s=1.3
        ).model_dump()

    def test_supply_inspection(self):
        self.supply()
        p = self.project()
        cfg = p.rig.inspect(23)["runoff"]
        np.testing.assert_allclose(cfg["source_m"], [0.413, 0.565, 0], atol=1e-8)
        self.assertGreater(cfg["retained_l"], 0)
        self.assertAlmostEqual(cfg["inlet_l"], cfg["drain_l"] + cfg["retained_l"], places=10)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_water_and_air_linear_light_and_seek(self):
        self.supply()
        env = self.story["environment"]
        env["haze"] = dict(center=[0, 0.5, 0], size=[4, 3, 4], extinction=0.025)
        profile = Profile(height=144, samples=4, rays=64, atlas=1024)
        with Renderer(self.project(), profile) as r:
            active = r.frame(23, linear=True)
            after = r.frame(61, linear=True)
            dry = r.frame(0, linear=True)
            for view in (dry, active, after):
                self.assertTrue(np.all(np.isfinite(view)))
            self.assertGreater(np.abs(active - dry).max(), 0.03)
            self.assertGreater(np.abs(after - dry).max(), 0.01)
            np.testing.assert_array_equal(active, r.frame(23, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")
        del env["runoff"]
        del env["haze"]
        with Renderer(self.project(), profile) as r:
            clear = r.frame(0, linear=True)
            self.assertGreater(np.abs(dry - clear).mean(), 1.0e-4)
        # Entirely behind the camera. The open upper right can see a box at -Z.
        env["haze"] = dict(center=[0, 0.5, 50], size=[4, 3, 4], extinction=0.2)
        with Renderer(self.project(), profile) as r:
            np.testing.assert_array_equal(clear, r.frame(0, linear=True))
        # This one lies under the opaque slab, on rays towards the drain.
        env["haze"] = dict(center=[0, -0.5, 0], size=[1, 0.5, 1], extinction=0.4)
        with Renderer(self.project(), profile) as r:
            np.testing.assert_array_equal(clear, r.frame(0, linear=True))

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_spark_illumination_follows_lifetime(self):
        self.story["objects"] = self.story["objects"][:1]
        self.story["objects"][0]["params"].update(shape="box", size=[12, 10, 0.4])
        self.story["shots"][0]["auto"].update(mode="hold", yaw=0, pitch=0, radius=1.1)
        self.story["effects"] = [arc()]
        pf = Profile(height=144, samples=4, rays=64, atlas=1024, gi="baked", shutter=0)
        with Renderer(self.project(), pf) as r:
            bright = r.frame(5, linear=True)
            dark = r.frame(22, linear=True)
            np.testing.assert_array_equal(bright, r.frame(5, linear=True))
        self.story["effects"] = [arc(0)]
        with Renderer(self.project(), pf) as r:
            reference = r.frame(5, linear=True)
            self.assertGreater((bright - reference).max(), 0.001)
            np.testing.assert_array_equal(dark, r.frame(22, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_smoke_behind_lens_intercepts_only_light_segments_crossing_it(self):
        # An oblique sun reaches a front-facing receiver through smoke that
        # cannot project onto the image. When the cloud dies the shadow must go.
        self.story["objects"] = self.story["objects"][:1]
        self.story["objects"][0]["params"].update(shape="box", size=[12, 10, 0.4], surface="paint")
        key = dict(eye=[0, 0, 1.3], aim=[0, 0, 0], fov=52)
        self.story["shots"] = [
            dict(
                id="test",
                note="Transmittance",
                frames=24,
                camera=dict(keys=[dict(key, t=0.0), dict(key, t=1.0)]),
            )
        ]
        env = self.story["environment"]
        env.update(sun=[1, 0, 1], panels=[])
        self.story["effects"] = [
            dict(
                id="smudge",
                kind="smoke",
                pos=[1.6, 0, 1.8],
                velocity=[0, 0, 0],
                rate=240,
                life=0.4,
                radius=0.083,
                density=3,
                start=1,
                stop=4,
            )
        ]
        pf = Profile(height=144, samples=4, rays=64, atlas=1024, gi="baked", shutter=0)
        with Renderer(self.project(), pf) as r:
            clean = r.frame(3, linear=True)
            end = r.frame(21, linear=True)
        env["medium_shadows"] = True
        with Renderer(self.project(), pf) as r:
            shaded = r.frame(3, linear=True)
            np.testing.assert_array_equal(end, r.frame(21, linear=True))
            np.testing.assert_array_equal(shaded, r.frame(3, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")
        self.assertGreater((clean - shaded)[68:76, 124:132].mean(), 0.02)
        np.testing.assert_array_equal(clean[:10, :10], shaded[:10, :10])
