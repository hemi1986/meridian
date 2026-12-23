"""Numerical checks of emissive surfaces at the real compute-shader boundary."""

import os
import unittest
from contextlib import ExitStack

import numpy as np
from test_engine import Sandbox

from meridian.io import digest
from meridian.light import Transport, context, payload_id, shader, uniforms
from meridian.mesh_lights import distribution, proposals
from meridian.pacing import Paused, gpu_work, limit_gpu, window
from meridian.render import Profile
from meridian.spec import Environment


def rectangle(x, z, y, color, reverse=False):
    a, b = x
    l, r = z
    v = np.array([[a, y, l], [a, y, r], [b, y, r], [b, y, l]])
    faces = v[[[0, 1, 2], [0, 2, 3]]]
    if reverse:
        faces = faces[:, ::-1].copy()
    out = np.empty((2, 3, 4), np.float32)
    out[:, :, :3] = faces
    out[:, 1:, :3] -= out[:, :1, :3]
    out[:, :, 3] = color
    return out


def expected(x, z, y, n=96):
    # Independent integral over a horizontal light. The Lambertian receiver
    # sees cosines of y/r at both ends and inverse-square attenuation.
    nodes, weights = np.polynomial.legendre.leggauss(n)

    def coords(bounds):
        a, b = bounds
        return (a + b) * 0.5 + (b - a) * 0.5 * nodes

    radius2 = coords(x)[:, None] ** 2 + coords(z)[None, :] ** 2 + y**2
    area = (x[1] - x[0]) * (z[1] - z[0])
    return np.sum(np.outer(weights, weights) * y**2 / radius2**2) * area / (4 * np.pi)


class Weights(Sandbox):
    def test_payload_order_types_and_stride(self):
        v = np.ones((65537, 12), dtype=np.float32)
        v[0, :3] = 0.1
        normal = v[:, :6]
        groups = np.arange(len(v), dtype=np.int32)
        key = payload_id(normal, groups)
        self.assertEqual(key, payload_id(normal.copy(), groups))
        for g in (None, groups[::-1], groups.view(np.uint32), groups.reshape(-1, 1)):
            self.assertNotEqual(key, payload_id(normal, g))
        self.assertNotEqual(key, payload_id(normal[::-1], groups))
        normal[-1, -1] = -1.0
        self.assertNotEqual(key, payload_id(normal, groups))

    def test_integer_intervals_leave_no_holes(self):
        a = rectangle((-1, 1), (-1, 1), 1, [-1, -1, -1])
        a[1, :, 3] = (0.2, 0.2, 0.2)
        b = rectangle((0, 3), (0, 2), 1, [-1, -1, -1])
        b[0, :, 3] = (-0.5, -0.5, -0.5)
        b[1, :, 3] = (-1e-14, -1e-14, -1e-14)
        empty = rectangle((1, 1), (0, 1), 1, [-1, -1, -1])
        out = distribution(np.concatenate([a, empty, b]), 53)
        self.assertEqual(out.dtype, np.uint32)
        np.testing.assert_array_equal(out[:, 0], [53, 57, 58])
        counts = np.diff(np.r_[-1, out[:, 1].astype(np.int64)])
        self.assertEqual(int(counts.sum()), 2**32)
        self.assertEqual(counts[-1], 1)
        np.testing.assert_allclose(counts[:2] / 2**32, [2 / 3.5, 1.5 / 3.5], rtol=1e-8)
        self.assertEqual(len(distribution(empty)), 0)
        self.assertEqual(int(distribution(a)[0, 1]), 2**32 - 1)

    def test_preserve_default_and_separate_frame_cache(self):
        e = self.story["environment"]
        self.assertNotIn("sample_emitters", Environment.model_validate(e).model_dump())
        with self.assertRaises(ValueError):
            Environment.model_validate(dict(e, sample_emitters="false"))
        orig = self.project()
        cfg = Profile()
        key = cfg.key(orig, orig.scene.shots[0].id)
        e["sample_emitters"] = True
        p = self.project()
        self.assertNotEqual(key, cfg.key(p, p.scene.shots[0].id))


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
class Compute(Sandbox):
    count = 512

    def begin(self):
        ctx = self.ctx = context()
        self.addCleanup(ctx.release)
        src = shader("bake.comp", channels=2)
        self.programs = []
        for flag in (False, True):
            source = (
                src.replace("#version 430\n", "#version 430\n#define MESH_SAMPLING\n", 1) if flag else src
            )
            self.programs.append(ctx.compute_shader(source))
            self.addCleanup(self.programs[-1].release)
        self.assertIn("emitterCount", self.programs[1])
        self.models = ctx.buffer(reserve=96)
        self.addCleanup(self.models.release)
        self.models.bind_to_storage_buffer(4)

    def chart(self, triangles, slots, active=True, holes=()):
        """All faces in a single leaf. One work group per independent receiver."""
        ctx = self.ctx
        # The production kernel raises each receiver by 1.1 mm.
        pts = np.zeros((self.count, 8), "f")
        pts[:, 1] = -0.0011
        pts[:, 5] = 1.0
        t = np.concatenate(triangles)
        indexes = np.full(len(t), -1, np.int32)
        indexes[list(holes)] = 0
        meta = np.full((128, 4), -1, "f")
        meta[0] = [0, 0.5, 0, 0]
        flags = np.r_[indexes, np.repeat(slots, 2)].astype(np.int32)
        n = np.array([[-10, -10, -10, 0, 10, 10, 10, -len(t)]], "f")
        zero = (0.0, 0.0, 0.0)
        cs = self.programs[int(active)]
        with ExitStack() as stack:

            def data(i, q):
                obj = ctx.buffer(q)
                obj.bind_to_storage_buffer(i)
                stack.callback(obj.release)
                return obj

            data(0, n)
            data(1, t)
            data(2, pts)
            result = data(3, np.zeros((self.count, 3, 4), "f"))
            data(5, np.zeros((4, 4), "f"))
            data(6, meta.tobytes() + flags.tobytes())
            data(7, np.array([[0.5, 0.5, 1, 0]] * 3, "f"))
            atlas = ctx.texture_array((1, 1, 1), 1, b"\x00", alignment=1, dtype="f1")
            stack.callback(atlas.release)
            atlas.use(15)
            uniforms(
                cs,
                hasMasks=bool(holes),
                channelOffset=len(t),
                cardCount=0,
                sun=(0.0, 1.0, 0.0),
                sunlight=zero,
                fillDir=(0.0, 1.0, 0.0),
                ambient=zero,
                fill=zero,
                edge=0.0,
                endNode=1,
                first=0,
                samples=64,
                start=0,
                **{"pass": 0},
            )
            with proposals(ctx, cs, self.models, distribution(t) if active else None), gpu_work(ctx):
                cs.run(self.count)
                ctx.memory_barrier()
                out = np.frombuffer(result.read(), "f").reshape(-1, 3, 4)
        self.assertTrue(np.all(np.isfinite(out)))
        self.assertTrue(np.array_equal(out[:, 0, :3], np.zeros((self.count, 3))))
        return out

    def test_energy_circuits_sidedness_and_occlusion(self):
        self.begin()
        color = np.array([1.8, 0.34, 0.15])
        cool = np.array([0.04, 0.93, 2.4])
        z = (-0.164, 0.164)
        x = (-0.18, 0.18)
        black = (0, 0, 0)
        with limit_gpu(14):
            for height, back in ((3.1, False), (0.24, True), (0.061, False)):
                a = rectangle(x, z, height, -color, back)
                expected_color = expected(x, z, height) * color
                base = self.chart([a], [1], False)
                area = self.chart([a], [1])
                np.testing.assert_array_equal(base[:, 0, 3], area[:, 0, 3])
                np.testing.assert_allclose(area[:, 1, :3].mean(0), expected_color, rtol=0.007)
                self.assertFalse(area[:, 2, :3].any())
                if height > 1:
                    # The innermost cosine ring may miss the entire distant
                    # emitter. Compare to the integral including the bias.
                    def rmse(values):
                        return np.sqrt(np.mean((values[:, 1, :3] - expected_color) ** 2))

                    self.assertLess(rmse(area), rmse(base) * 0.01)
            # Unequal areas, unequal luminance and independent switches.
            a = rectangle(x, z, 0.87, -color)
            b = rectangle((0.2, 0.27), z, 0.87, -cool)
            different = self.chart([a, b], [1, 2])
            np.testing.assert_allclose(
                different[:, 1, :3].mean(0), expected(x, z, 0.87) * color, rtol=0.008
            )
            np.testing.assert_allclose(
                different[:, 2, :3].mean(0), expected((0.2, 0.27), z, 0.87) * cool, rtol=0.01
            )
            near = rectangle(x, z, 0.38, -cool)
            stacked = self.chart([a, near], [1, 2])
            self.assertFalse(stacked[:, 1, :3].any())
            np.testing.assert_allclose(stacked[:, 2, :3].mean(0), expected(x, z, 0.38) * cool, rtol=0.01)
            clipped = self.chart([a, near], [1, 2], holes=(2, 3))
            self.assertFalse(clipped[:, 2, :3].any())
            np.testing.assert_allclose(clipped[:, 1, :3].mean(0), expected(x, z, 0.87) * color, rtol=0.01)
            shade = rectangle((-0.11, 0.0), z, 0.42, black)
            half = self.chart([a, shade], [1, 0])
            np.testing.assert_allclose(
                half[:, 1, :3].mean(0), expected(x, z, 0.87) * color * 0.5, rtol=0.012
            )

    def test_ceiling_bounce_from_a_light_behind_the_receiver(self):
        self.begin()
        color = np.array([2.4, 0.74, 0.15])
        albedo = np.array([0.22, 0.77, 0.44])
        span = (-0.16, 0.16)
        reach = (-9.0, 9.0)
        source = rectangle(span, span, -0.25, -color)
        ceiling = rectangle(reach, reach, 1.0, albedo)
        # Integrate twice. The small light cannot be seen along any
        # primary ray. On the diffuse ceiling there is a second cosine.
        u, v = np.polynomial.legendre.leggauss(80)
        z, w = np.polynomial.legendre.leggauss(12)
        x = 9 * u
        a = x[:, None] - z[None, :] * 0.16
        distance2 = (a * a)[:, None, :, None] + (a * a)[None, :, None, :]
        d = 1.25 - 0.00086
        irradiance = d**2 / np.pi / (distance2 + d * d) ** 2
        reflected = np.sum(irradiance * np.outer(w, w)[None, None, :, :], axis=(2, 3)) * 0.16**2
        falloff = 1.0 / np.pi / (1.0 + x[:, None] ** 2 + x[None, :] ** 2) ** 2
        value = np.sum(reflected * falloff * np.outer(v, v)) * 81.0
        with limit_gpu(14):
            blocked = self.chart([source], [2])
            self.assertFalse(blocked[:, :, :3].any())
            using = self.chart([source, ceiling], [2, 0])
            control = self.chart([source, ceiling], [2, 0], False)
        target = value * color * albedo
        np.testing.assert_allclose(using[:, 2, :3].mean(0), target, rtol=0.014)
        np.testing.assert_array_equal(using[:, 0, 3], control[:, 0, 3])
        self.assertLess(using[:, 2, 0].std(), control[:, 2, 0].std() * 0.12)
        self.assertFalse(using[:, 1, :3].any())

    def test_transport_cache_and_resume(self):
        self.story["environment"]["sample_emitters"] = True
        p = self.project()
        ctx = context()
        self.addCleanup(ctx.release)

        def run():
            t = Transport(p, ctx)
            try:
                status = t.bake(128)
                self.assertGreater(status["emissive_triangles"], 0)
                return status, {k: v.copy() for k, v in t.lightmaps.items()}
            finally:
                t.release()

        with limit_gpu(14):
            with window(1) as budget, self.assertRaises(Paused) as exc:
                run()
            self.assertEqual(exc.exception.where["batch_pass"], 2)
            self.assertEqual(budget.irradiance, 1)
            self.assertTrue(list((p.cache / "light").rglob("*.part")))
            with window(10000) as rest:
                resumed, data = run()
            self.assertFalse(list((p.cache / "light").rglob("*.part")))

            # A documentation-only builder change alters its source key, but
            # identical rays and receiver order must reuse the raw lighting.
            for mesh in p.draws.values():
                mesh.key = digest(mesh.key, "new catalog text")
            with window(1) as hot:
                warm, cached = run()
            self.assertEqual(hot.irradiance, 0)
            self.assertEqual(warm, resumed)

            p = self.project()
            p.cache = self.root / "cold"
            with window(10000) as full:
                fresh, reference = run()
        self.assertEqual(fresh, resumed)
        self.assertEqual(full.irradiance, 1 + rest.irradiance)
        for group in (cached, data):
            self.assertEqual(group.keys(), reference.keys())
            for key in group:
                np.testing.assert_array_equal(group[key], reference[key])

        # Positions can stay the same while one receiver's normal changes.
        # Neither the previous whole map nor its first pass is applicable.
        receiver = next(m for name, m in p.draws.items() if name not in p.rig.plates)
        receiver.v = receiver.v.copy()
        receiver.v[0, 3:6] *= -1
        receiver.key = digest(receiver.key, "new normal")
        with limit_gpu(14), window(1) as changed, self.assertRaises(Paused):
            run()
        self.assertEqual(changed.irradiance, 1)
