"""Directional wind waves, exposure, surface contact and shootable shore geometry."""

import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.artdirection import Guide, location, mentions
from meridian.film_channels import select
from meridian.generators import finishes, waterside
from meridian.geo import build, seed
from meridian.io import read, write, write_yaml
from meridian.lake import LONG, contacts, contour_tree, evaluate, header, spectrum, waterline
from meridian.light import context, shader
from meridian.pacing import gpu_work, limit_gpu
from meridian.render import Profile, Renderer
from meridian.spec import Rain


def basin(chop=1.0):
    keys = [dict(t=t, eye=[0.025, 1.36, 3.8], aim=[0, 0, 0], fov=47) for t in (0, 1)]
    return dict(
        version=1,
        id="lake",
        title="Test",
        fps=24,
        seed=946,
        environment=dict(
            sun=[0.2, 0.73, 0.11],
            sky="92a9ba",
            weather=dict(wind=[-1.6, 0.75], clouds=0.18, mist=0.12),
            haze=dict(center=[0, 2, 0], size=[90, 30, 90], extinction=0.016, reflections=True),
        ),
        objects=[
            dict(id="lake", asset="land.lake@1", params=dict(span=19, chop=chop, phase=2.7)),
            dict(
                id="pin",
                asset="kit.solid@1",
                pos=[0.5, 0.36, -1.3],
                params=dict(size=[0.29, 1.77, 0.27], surface="cedar", color="AC3326"),
            ),
        ],
        shots=[dict(id="open", frames=36, note="Wind.", camera=dict(keys=keys), portrait=dict(keys=keys))],
    )


class Shore(Sandbox):
    def test_dispersion_rotation_and_analytic_slopes(self):
        waves = spectrum()
        k = np.linalg.norm(waves[:, :2], axis=1)
        np.testing.assert_allclose(waves[:, 2] ** 2, k * (9.81 + 7.3e-5 * k * k), atol=1.0e-11)
        self.assertTrue(np.all(np.diff(k) > 0))
        rng = np.random.default_rng(1347)
        p = rng.normal(size=(109, 2))
        t = rng.random(109) * 43
        settings = dict(chop=np.linspace(0.13, 1.623, len(t)), phase=rng.uniform(0, 6, len(p)))
        rise, grad = evaluate(p, t, **settings)
        eps = 1.0e-6
        for i in range(2):
            d = np.eye(2)[i] * eps
            front = evaluate(p + d, t, **settings)[0]
            rear = evaluate(p - d, t, **settings)[0]
            np.testing.assert_allclose(grad[:, i], (front - rear) / (2 * eps), atol=2.0e-8)
        r = np.array([[0, 1], [-1, 0]])
        y, s = evaluate(p @ r, t, wind=(0, 12), **settings)
        np.testing.assert_allclose(rise, y, atol=1.0e-12)
        np.testing.assert_allclose(grad @ r, s, atol=1.0e-11)
        self.assertLess(float((np.abs(rise) / settings["chop"]).max()), waves[:, 3].sum())
        self.assertLess(np.abs(evaluate(p, t, chop=0)[1]).max(), 1.0e-10)
        self.assertLess(k[LONG - 1] * 0.125, 1.34)

    def test_waterline_half_open_edges_and_rest_plane(self):
        faces = np.array(
            [
                [[-1, -1, 0], [1, 1, 0], [-1, 1, 2]],
                [[-1, 0, 1], [1, 0, 1], [0, 2, 1]],
                [[-1, 0, 1], [1, 0, 1], [0, -2, 1]],
                [[0, 0, 2], [0, 1, 3], [0, 1, 1]],
                [[0, 0, 0], [0, 0, 2], [1, 0, 1]],
            ]
        )
        cuts = waterline(faces, 0)
        np.testing.assert_array_equal(cuts, [[[0, 0, 0], [-1, 0, 1]], [[1, 0, 1], [-1, 0, 1]]])
        self.assertEqual(len(waterline(faces, 3)), 0)
        self.assertEqual(contour_tree([]).shape, (0, 2, 4))
        tree = contour_tree(np.concatenate([cuts + np.array([i * 0.271, 0, 0]) for i in range(14)]))

        def walk(node):
            left, right = tree[node]
            n = int(right[3])
            if n:
                verts = tree[node + 1 : node + 1 + n, :, :3].reshape(-1, 3)
            else:
                lo, v = walk(node + 1)
                hi, w = walk(lo)
                self.assertEqual(hi, node + int(left[3]))
                verts = np.vstack([v, w])
            np.testing.assert_array_equal(left[:3], verts.min(0))
            np.testing.assert_array_equal(right[:3], verts.max(0))
            return node + int(left[3]), verts

        last, verts = walk(0)
        self.assertEqual((last, len(verts)), (len(tree), 56))
        self.story = basin()
        p = self.project()
        p.compile()
        rim = contacts(p.draws["@world"])
        np.testing.assert_allclose(rim[0, 0, :3], [0.355, 0, -1.435], atol=1.0e-6)
        np.testing.assert_allclose(rim[0, 1, :3], [0.645, 0, -1.165], atol=1.0e-6)

    def test_water_level_and_conservative_bound(self):
        self.story = basin(1.65)
        self.story["objects"][0]["rot"] = [0, 71, 0]
        p = self.project()
        p.compile()
        self.assertAlmostEqual(p.wave_chop, 1.65)
        q = p.nodes["lake"].v
        self.assertTrue((q[:, 1] == 0).all())
        np.testing.assert_allclose(q[:, 4], 1)
        np.testing.assert_allclose(q[:, 7], 2.7)
        self.assertTrue((q[:, 11] == finishes.LAKE).all())
        self.story["objects"][0]["rot"] = [1, 71, 0]
        with self.assertRaisesRegex(ValueError, "horizontal"):
            self.project().compile()
        for value in (1.66, -0.1):
            with self.assertRaises(ValueError):
                waterside.Lake(chop=value)

    def test_mesh_contours_and_seeded_density(self):
        for size in (16, 570, 1200):
            a = waterside.lake_axis(size)
            np.testing.assert_allclose(a, -a[::-1])
            self.assertEqual(a[-1], size * 0.5)
            self.assertGreater(np.diff(a).min(), 0.009)
        for i in range(3):
            seed(17)
            xyz = waterside.shore_mesh(i, 119, 19, 1, 7)
            np.testing.assert_array_equal(xyz[:, -1], xyz[:, 0])
            self.assertLess(xyz[0, :, 1].max(), 0)
            self.assertGreater((xyz[:, :, 1].max(axis=0)).min(), 0)
        config = waterside.Ridge(detail=0, trees=0).model_dump()
        plain, _ = build(waterside.ridge, 270, **config)
        config["trees"] = 108
        trees, _ = build(waterside.ridge, 270, **config)
        self.assertGreater(len(trees), len(plain))
        np.testing.assert_array_equal(trees[: len(plain)], plain)

    def test_clocks_and_half_life(self):
        data = dict(center=[0, 0, 0], size=[10, 20, 10], wetness=0.81, mm_per_hour=10)
        self.assertNotIn("end", Rain(**data).model_dump())
        for offset in (0, 0.5, 2):
            r = Rain(**data, offset_s=offset, end=dict(at_s=4, fade_s=2, dry_half_life_s=8))
            self.assertEqual(r.state(4 - offset), (0, 0.81))
            self.assertEqual(r.state(2 - offset), (1, 0.81))
            self.assertEqual(r.state(12 - offset), (0, 0.405))
            self.assertEqual(r.state(3 - offset), (0.5, 0.81))
        r = Rain(**data, end=dict(at_s=1, fade_s=0))
        self.assertEqual(r.state(0.999), (1, 0.81))
        self.assertEqual(r.state(1), (0, 0.81))
        self.story = basin()
        self.story["environment"]["rain"] = dict(**data, end=dict(at_s=0.5))
        self.assertEqual(
            self.project().rig.inspect(12)["rain"], dict(clock_s=0.5, mm_per_hour=0, wetness=0.81)
        )
        for end in (dict(at_s=-1), dict(at_s=0, dry_half_life_s=0), dict(at_s=0, fade_s=-0.3)):
            with self.assertRaises(ValueError):
                Rain(**data, end=end)

    def test_context_and_exclusions(self):
        for words, expected in (
            ("The lake beyond the forest", "shore"),
            ("Holzsteg am See", "shore"),
            ("Wir stehen am stillen See", "shore"),
            ("Anlegesteg im Abendlicht", "shore"),
            ("We see the gate of the shrine", "valley"),
            ("Bach und Holzsteg im Bergdorf", "valley"),
            ("Werkstatt ohne Seeufer", "workshop"),
        ):
            with self.subTest(words=words):
                self.assertEqual(location(words, None, mentions(words)[0]), expected)
        with self.assertRaises(ValueError):
            Guide(setting="shore", room=(9, 9, 4))

    def test_reusable_shore_and_a_real_support(self):
        src = self.root / "Story.md"
        write(
            src,
            "# Ort\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Nach dem Regen. Vom Holzsteg am Bergsee auf das Torii. |\n| 1–2 | Nah an der Kiste auf dem Holzsteg. |\n",
        )
        guide = self.root / "regie.yaml"
        out = self.root / "probe"
        write_yaml(guide, dict(density="bare", objects={"crate": dict(on="pier")}))
        report = self.cli(0, "design", src, "--out", out, "--guide", guide, "--preview-height", "0")
        self.assertEqual(report["setting"], "shore")
        stage = read(out / "venue.yaml")
        self.assertEqual(stage["environment"]["rain"]["end"]["at_s"], 0.0)
        self.assertEqual(stage["surfaces"]["pier"]["on"], "pier:top")
        self.assertEqual(
            {o["asset"] for o in stage["objects"]}, {"rural.watergate@1", "land.lake@1", "rural.pier@1"}
        )
        self.assertEqual(read(out / "board.yaml")["shots"][0]["target"], "gate:opening")
        for i, opts in enumerate(
            [
                dict(exclude=["lake"]),
                dict(exclude=["pier"]),
                dict(objects={"gate": dict(pos=(1, 0.3, 0))}),
                dict(objects={"lake": dict(params={"span": 21})}),
            ]
        ):
            write_yaml(guide, opts)
            self.cli(2, "design", src, "--out", self.root / f"bad-{i}", "--guide", guide, "--draft-only")


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
class Optics(Sandbox):
    def test_dispersion_table_in_shader(self):
        src = (
            "#version 430\n"
            + header()
            + shader("waves.glsl")
            + """
layout(local_size_x=64)in;
layout(std430,binding=0)buffer Signals{vec4 result[];};
layout(std430,binding=1)readonly buffer Positions{vec4 queries[];};
void main(){
    uint k=gl_GlobalInvocationID.x;
    vec4 r=queries[k*2],a=queries[k*2+1];
    float y=waveDisplacement(r.xy,r.z,a.xy,a.zw,.125);
    vec3 n=waveSlope(r.xy,r.z,a.xy,a.zw,vec2(0),vec2(0));
    result[k*2]=vec4(y,n);
    result[k*2+1]=vec4(waveSlope(r.xy,r.z,a.xy,a.zw,vec2(24,0),vec2(0,24)),0.);
}"""
        )
        ctx = context()
        self.addCleanup(ctx.release)
        cs = ctx.compute_shader(src)
        self.addCleanup(cs.release)
        data = np.random.default_rng(216).uniform(-4, 4, (256, 8)).astype("f")
        data[:, 4] = np.linspace(0.01, 1.63, len(data))
        data[:, 5] += 1.7
        out = ctx.buffer(reserve=data.nbytes)
        self.addCleanup(out.release)
        out.bind_to_storage_buffer(0)
        q = ctx.buffer(data)
        self.addCleanup(q.release)
        q.bind_to_storage_buffer(1)
        with limit_gpu(14), gpu_work(ctx):
            cs.run(len(data) // 64)
            ctx.memory_barrier()
            result = np.frombuffer(out.read(), "f").reshape(-1, 8)
        self.assertTrue(np.isfinite(result).all())
        heights = []
        slopes = []
        for r in data.astype(float):
            args = r[:2], r[2], r[4], r[5], r[6:8]
            heights.append(evaluate(*args, long=True)[0])
            slopes.append(evaluate(*args)[1])
        np.testing.assert_allclose(result[:, 0], heights, atol=2.0e-6)
        np.testing.assert_allclose(result[:, 1:3], slopes, atol=5.0e-5)
        np.testing.assert_allclose(result[:, 3:6], 0, atol=1.0e-7)
        k = spectrum()
        expected = (0.5 * (k[:, :2] * k[:, 3:4]) ** 2).sum() * data[:, 4] ** 2
        np.testing.assert_allclose(result[:, 6], expected, atol=1.0e-8)
        self.assertEqual(ctx.error, "GL_NO_ERROR")

    def test_surface_motion_seek_and_rain_end(self):
        self.story = basin()
        self.story["environment"]["rain"] = dict(
            center=[0, 3, 0],
            size=[14, 11, 14],
            resolution=512,
            mm_per_hour=10,
            wetness=0.81,
            end=dict(at_s=0.5, fade_s=0.25, dry_half_life_s=0.85),
        )
        p = self.project()
        with (
            limit_gpu(14),
            Renderer(p, Profile(144, 2, 64, 1024, shutter=0), film_mask=select(p, "lake")) as r,
        ):
            self.assertTrue(r.waves and r.rain.animated)
            self.assertGreater(r.wave_bound, 0.012)
            dry = r.film_channels(25)
            self.assertEqual(r.rain.active, 0)
            wet = r.film_channels(2)
            self.assertGreater(r.rain.active, 0)
            repeat = r.film_channels(25)
            np.testing.assert_array_equal(repeat.beauty, dry.beauty)
            for k, v in dry.fields.items():
                self.assertTrue(np.isfinite(v).all(), k)
                np.testing.assert_array_equal(repeat.fields[k], v)
            self.assertLess(dry.peak_error, 0.0002)
            f = dry.fields
            sel = (f["mask.Y"] > 0.99) & (f["coverage.Y"] > 0.99) & (f["depth.Z"] < 7)
            self.assertGreater(sel.sum(), 4096)
            self.assertGreater(np.mean(np.abs(f["motion.Y"][sel])), 0.009)
            self.assertGreater(np.mean(f["motion.visible"][sel]), 0.8)
            self.assertGreater(np.abs(f["depth.Z"] - wet.fields["depth.Z"])[sel].mean(), 0.002)
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")

    def test_reflected_air_affects_water_and_preserves_sky(self):
        self.story = basin(0)
        self.story["environment"]["haze"]["extinction"] = 0.11
        images = []
        for air in [False, True]:
            self.story["environment"]["haze"]["reflections"] = air
            p = self.project()
            with (
                limit_gpu(14),
                Renderer(p, Profile(144, 2, 64, 1024, shutter=0), film_mask=select(p, "lake")) as r,
            ):
                shot = r.film_channels(4)
                images.append(shot)
                self.assertEqual(r.ctx.error, "GL_NO_ERROR")
        inside = images[0].fields["mask.Y"] > 0.999
        # The post has its own reflective coating. Only rays reaching the
        # open sky are certain to have no second leg.
        outside = images[0].fields["coverage.Y"] == 0
        for key in ("depth.Z", "coverage.Y", "mask.Y"):
            np.testing.assert_array_equal(images[0].fields[key], images[1].fields[key])
        self.assertGreater(inside.sum(), 10000)
        self.assertGreater(outside.sum(), 500)
        diff = np.abs(images[0].beauty - images[1].beauty)
        self.assertGreater(diff[inside].mean(), 0.0003)
        np.testing.assert_array_equal(diff[outside], 0.0)
