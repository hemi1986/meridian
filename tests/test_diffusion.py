"""Independent CDF quadrature, synthetic boundaries and a real deforming surface."""

import os
import unittest

import numpy as np
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model, cutout

from meridian.diffusion import RINGS, rings
from meridian.glb import Material
from meridian.light import context, shader, uniforms
from meridian.pacing import gpu_work
from meridian.render import Profile, Renderer


class RadialProfile(unittest.TestCase):
    def test_optics(self):
        for v in (
            [1, 1],
            [0.2, "1", 1],
            [False, 0, 1],
            [2, 1, -1],
            [0, 0, 0.0001],
            [1, 1, 21],
            float("nan"),
        ):
            with self.assertRaisesRegex(ValueError, "scatter_mm"):
                Material(None, dict(extras=dict(meridian=dict(scatter_mm=v))))
        m = Material(None, dict(extras=dict(meridian=dict(scatter_mm=[2, 1, 0.25]))))
        self.assertEqual(m.diffusion_mm, (2.0, 1.0, 0.25))
        self.assertEqual(m.scatter, 2)
        for v in ([0, 0, 0], 0.21, 0):
            self.assertIsNone(Material(None, dict(extras=dict(meridian=dict(scatter_mm=v)))).diffusion_mm)

    def test_normalization_and_sampling_strata(self):
        for lengths in [(1, 1, 1), (0.025, 1.0, 3.2), (0, 0.5, 20), (0.001, 0, 20)]:
            active = np.array(lengths) > 0
            values = rings(lengths)
            self.assertTrue(np.all(np.diff(values[:, 0]) > 0))
            np.testing.assert_allclose(values[:, 1:].sum(axis=0), active, atol=2e-7)
            x = values[:, 0, None].astype(float) * 1000 / np.array(lengths)[active]
            u = 1 - (np.exp(-x) + 3 * np.exp(-x / 3)).mean(axis=1) / 4
            np.testing.assert_allclose(u[:-1], np.arange(RINGS - 1) / (RINGS - 1), atol=3e-7)
            self.assertTrue(np.all(values >= 0))
            np.testing.assert_allclose(
                values[:, 0].astype(float) @ values[:, 1:] * 1000, np.array(lengths) * 2.5, rtol=2e-6
            )
            longer = rings(lengths, 1024).astype(float)
            self.assertTrue(np.isfinite(longer).all())
            # E[r] from integrating the two radial exponentials.
            np.testing.assert_allclose(
                longer[:, 0] @ longer[:, 1:] * 1000, np.array(lengths) * 2.5, rtol=2e-6
            )
        with self.assertRaises(ValueError):
            rings((0, 0, 0))


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
class Diffusion(Sandbox):
    def test_no_colour_bleed_across_silhouettes_or_materials(self):
        c = context()
        self.addCleanup(c.release)

        def keep(x):
            self.addCleanup(x.release)
            return x

        fs = shader("diffuse.frag").replace("\n", "\n#define SPECTRAL_DIFFUSION\n", 1)
        prog = keep(c.program(vertex_shader=shader("quad.vert"), fragment_shader=fs))
        draw = keep(c.vertex_array(prog, []))
        w, h = 128, 64
        lights = np.zeros((h, w, 4), np.float32)
        lights[:, :, :3] = 0.25
        lights[:, w // 2 :, :3] = 0.75
        lights[:, :, 3] = -1.0
        albedo = keep(c.texture((w, h), 4, lights, dtype="f4"))
        fields = keep(c.texture((w, h), 4, dtype="f4"))
        kernels = keep(c.texture((RINGS, 2), 4, np.stack([rings((4.0, 0.9, 0))] * 2), dtype="f4"))
        result = keep(c.texture((w, h), 4, dtype="f4"))
        fb = keep(c.framebuffer([result]))
        for slot, t in enumerate([albedo, fields, kernels]):
            t.use(slot)
        fb.use()

        def render(spacing, second):
            # One millimetre to the chosen number of pixels, at a depth of one metre.
            x = w * 0.5 * spacing
            y = h * 0.5 * spacing
            uniforms(
                prog,
                irradiance=0,
                hitSurface=1,
                kernels=2,
                angle=0.517,
                axisX=(x, 0, 0),
                axisY=(0, y, 0),
                axisZ=(0, 0, -1),
                pixel=(0, 0),
                viewProjection=np.diag([1 / x, 1 / y, 1, 1]),
            )
            data = np.full((h, w, 4), [0, 0, 1, 1], np.float32)
            data[:, w // 2 :] = second
            fields.write(data)
            fb.clear()
            with gpu_work(c):
                draw.render(vertices=3)
            return np.frombuffer(result.read(), np.float32).reshape(h, w, 4)

        opaque = [0, 0, 1, 1]
        a = render(0.001, opaque)
        self.assertTrue(np.isfinite(a).all())
        self.assertGreater(a[32, 60, 0], a[32, 60, 1] + 0.025)
        self.assertGreater(a[32, 62, 1], 0.01)
        np.testing.assert_array_equal(a[:, :, 2:], 0)
        np.testing.assert_allclose(a[32, 55:64, :], -a[32, 72:63:-1, :], atol=2e-6)
        b = render(0.002, opaque)
        self.assertGreater(a[32, 60, 0], b[32, 60, 0])
        for neighbor in ([0, 0, 1, 2], [0, 0, 1, 129], [0, 0, 1.05, 1], [1, 1, 1, 1], [0, 0, 0, 0]):
            with self.subTest(neighbor=neighbor):
                np.testing.assert_array_equal(render(0.001, neighbor), 0)
        self.assertEqual(c.error, "GL_NO_ERROR")

    def test_spectral_pass_is_signed_seekable_and_keeps_blue(self):
        model = self.root / "assets/references/test.glb"
        model.parent.mkdir(parents=True)

        def edit(doc, add):
            cutout(doc, add)
            m = doc["materials"][0]
            m.update(
                alphaMode="OPAQUE",
                emissiveFactor=[0, 0, 0],
                extras=dict(meridian=dict(scatter_mm=[19, 4, 0])),
            )
            m.pop("occlusionTexture")

        create_model(model, edit)
        self.story = make_scene(self.root, model, [actor()], 25, role="mesh")
        self.story["environment"].update(ambient=[0.3] * 3, sun_rgb=[0.6] * 3)
        p = self.project()
        cfg = Profile(144, 2, 64, 1024, shutter=0)
        with Renderer(p, cfg, film_mask=("hinge",)) as engine:
            first = engine.film_channels(0)
            change = first.fields["diffusion.R"]
            self.assertGreater(change.max(), 0.02)
            self.assertLess(change.min(), -0.02)
            np.testing.assert_array_equal(first.fields["diffusion.B"], 0)
            self.assertLess(first.peak_error, 1e-4)
            engine.film_channels(12)
            again = engine.film_channels(0)
            np.testing.assert_array_equal(change, again.fields["diffusion.R"])
            np.testing.assert_array_equal(first.beauty, again.beauty)
        with Renderer(p, cfg) as simple:
            np.testing.assert_allclose(simple.frame(0, linear=True), first.beauty, atol=0.0002, rtol=0.0004)
