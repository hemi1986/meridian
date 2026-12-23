"""Signal tests. CPU checks and opt-in paired film renders share the authored projects."""

import os
import unittest
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox
from test_instances import instrument

from meridian.exr import scan_blocks, write_exr
from meridian.film_channels import LIGHT, mask_texture, select, unpack
from meridian.io import read, write_json
from meridian.passes import composite, prepare, save, settings
from meridian.render import Profile, Renderer


def plane(scene):
    scene["objects"] = [
        dict(id="card", asset="kit.solid@1", params=dict(shape="box", size=[1.0, 1.0, 0.2]))
    ]
    keys = [dict(t=t, eye=[t * 0.3, 0, 2.1], aim=[t * 0.3, 0, 0], fov=44) for t in (0, 1)]
    scene["shots"] = [dict(id="slide", note="Metric check", frames=12, camera=dict(keys=keys))]
    return scene


class PassFiles(Sandbox):
    def test_float_zip_bottom_edge_negative_and_hot(self):
        for w, h in [(1, 1), (3, 21), (135, 32), (73, 49)]:
            data = np.random.default_rng(42).standard_normal((h, w, 3)).astype(np.float32)
            data[-1, -1] = [120071, -0.125, 0.000013]
            a = {k: data[:, :, i] for i, k in enumerate(("R", "motion.Y", "depth.Z"))}
            file = self.root / "float.exr"
            write_exr(file, a)
            parts = list(scan_blocks(file, (w, h), a))
            for k, v in a.items():
                np.testing.assert_array_equal(np.concatenate([t[k] for _, t in parts]), v)
            with self.assertRaisesRegex(ValueError, "header"):
                list(scan_blocks(file, (w + 1, h), a))
            file.write_bytes(file.read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError, "incomplete"):
                list(scan_blocks(file, (w, h), a))
            data[0, 0, 0] = np.inf
            with self.assertRaisesRegex(ValueError, "nonfinite"):
                write_exr(file, a)
            with self.assertRaisesRegex(ValueError, "name"):
                write_exr(file, {"path/bad": data[:, :, 0]})

    def test_unpremultiplication_cut_motion_and_sum_validation(self):
        rgb = np.full((2, 3, 3), 0.625, np.float32)
        packed = np.zeros((len(LIGHT) + 2, 2, 3, 4), np.float32)
        packed[3, :, :, :3] = 0.5
        packed[4, :, :, :3] = 0.125
        packed[0, 0, 0] = [12.0, 4.0, -3.0, 1.0]
        packed[1, 0, 0] = [0.0, 0.0, 3.0, 1.0]
        packed[2, 0, 0, 3] = 3.0
        packed[3, 0, 0, 3] = 0.75
        shot = unpack(rgb, packed, LIGHT, 4)
        self.assertEqual(shot.peak_error, 0)
        expected = dict(
            zip(
                ("coverage.Y", "mask.Y", "motion.valid", "motion.X", "motion.Y", "depth.Z", "normal.Z"),
                (0.75, 0.25, 0.25, 4, -3, 4, 1),
                strict=True,
            )
        )
        for k, v in expected.items():
            self.assertEqual(shot.fields[k][0, 0], v)
            self.assertEqual(shot.fields[k][1, 0], 0)
        self.assertEqual(shot.fields["motion.visible"][0, 0], 0.1875)
        packed[3, 0, 0, 3] = 1.1
        with self.assertRaisesRegex(ValueError, "invalid forward visibility"):
            unpack(rgb, packed, LIGHT, 4)
        packed[3, 0, 0, 3] = 0.75
        packed[4, 0, 0, :3] += 0.11
        with self.assertRaisesRegex(ValueError, "incomplete light"):
            unpack(rgb, packed, LIGHT, 4)

    def test_static_copy_mask_uses_expanded_ranges(self):
        self.story = instrument(self.story)
        p = self.project()
        wanted = select(p, "bolt2")
        marks = mask_texture(p, wanted).ravel()
        ptr = 0
        for o in p.rig.order:
            if p.rig.static[o.id]:
                stop = ptr + len(p.nodes[o.id].v)
                self.assertTrue(np.all(marks[ptr:stop] == (255 if o.id == "bolt2" else 0)))
                ptr = stop
        self.assertEqual(np.count_nonzero(marks), len(p.nodes["bolt2"].v))
        self.assertEqual(select(p, "housing", False), ("housing",))
        self.assertIn("hand", select(p, "housing"))
        with self.assertRaisesRegex(ValueError, "unknown"):
            select(p, "absent")

    def test_cli_plan_without_gl_and_checked_output(self):
        self.project()
        flags = ("passes", self.root, "--height", 144, "--frames", "3:10:2", "--mask", "housing")
        with patch("meridian.passes.Renderer", side_effect=AssertionError):
            a = self.cli(0, *flags, "--plan-only")
            b = self.cli(0, *flags, "--plan-only", "--no-children")
            self.assertEqual(a["frames"], [3, 5, 7, 9])
            self.assertEqual(a["size"], [256, 144])
            self.assertNotEqual(a["key"], b["key"])
            self.assertEqual(b["selected"], ["housing"])
            self.assertEqual(a["total_bytes_raw"], 4 * 144 * 256 * len(a["channels"]) * 4)
            self.cli(2, *flags)
            self.cli(2, *flags, "--out", self.root)
            self.cli(2, "passes", self.root, "--plan-only", "--mask", "absent")

    def test_mix_is_lossless_at_unity_and_checks_all_inputs(self):
        self.story = instrument(self.story)
        self.project()
        plan = self.cli(0, "passes", self.root, "--height", 144, "--frames", 3, "--plan-only")
        src = prepare(self.root / "src", plan, "passes.json")
        zero = np.zeros((144, 256), dtype="f4")
        planes = {k: zero for k in plan["channels"]}
        for c in "RGB":
            planes[c] = zero + 0.75
            planes["direct." + c] = zero + 0.5
            planes["rain." + c] = zero - 0.25
            planes["bounce." + c] = zero + 0.5
        save(src, plan, 3, planes)
        page = self.root / "view.html"
        viewer = self.cli(0, "pass-view", src, "--out", page, "--frame", 3)
        self.assertEqual(viewer["active"], ["direct", "bounce", "rain"])
        self.assertEqual(viewer["preview"], [256, 144])
        self.assertNotIn("/*DATA*/", page.read_text(encoding="utf-8"))
        self.cli(2, "pass-view", src, "--out", page, "--frame", 2)
        look = self.root / "look.json"
        write_json(look, dict(version=1, source=plan["key"], gains={"rain": 0.55, "bounce": 0.45}))
        flags = ("mix-passes", src, "--out", self.root / "grade", "--look", look)
        self.assertEqual(self.cli(0, *flags)["mixed"], 1)
        self.cli(2, *flags, "--gain", "rain=1")
        write_json(look, dict(version=1, source="other", gains={}))
        self.cli(2, *flags)
        original = src / "000003.exr"
        np.testing.assert_equal(composite(original, plan, {}), 0.75)
        out = self.root / "out"
        params = ("mix-passes", src, "--out", out, "--gain", "rain=0", "--gain", "bounce=2")
        a = self.cli(0, *params)
        self.assertEqual(a["mixed"], 1)
        self.assertTrue((out / "000003.png").exists())
        self.assertEqual(self.cli(0, *params)["cached"], 1)
        restored = out / "000003.exr"
        np.testing.assert_equal(composite(restored, read(out / "mix.json"), {}), 1.5)
        restored.write_bytes(b"partial")
        self.assertEqual(self.cli(0, *params)["mixed"], 1)
        self.cli(2, "mix-passes", src, "--out", out, "--gain", "rain=.5")
        self.cli(2, *params, "--frame", 1)
        original.write_bytes(b"partial")
        self.cli(2, *params)
        for opts in (["foo=1"], ["rain=-1"], ["rain=nan"], ["rain"], ["rain=1", "rain=2"], ["rain=9"]):
            with self.assertRaises(ValueError):
                settings(opts, ["rain"])


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
class FilmCapture(Sandbox):
    def pair(self, p, i, mask=None, **kwargs):
        config = Profile(144, 3, 64, 1024, **kwargs)
        with Renderer(p, config) as basic:
            expected = basic.frame(i, linear=True)
        with Renderer(p, config, film_mask=select(p, mask)) as engine:
            result = engine.film_channels(i)
            np.testing.assert_allclose(result.beauty, expected, rtol=4e-4, atol=0.0002)
            self.assertLess(result.peak_error, 0.0002)
            engine.film_channels(i - 1)
            repeated = engine.film_channels(i)
            np.testing.assert_array_equal(result.beauty, repeated.beauty)
            for k, v in result.fields.items():
                np.testing.assert_array_equal(v, repeated.fields[k])
        return result

    def test_metric_plane_horizontal_displacement_final_frame_and_resume(self):
        self.story = plane(self.story)
        p = self.project()
        shot = self.pair(p, 5, "card", shutter=0)
        data = shot.fields
        size = (256, 144)
        a, b = [p.rig.camera(i).project(np.array([0.0, 0.0, 0.1]), 16 / 9) for i in (5, 6)]
        expected = (np.array(b[:2]) - np.array(a[:2])) * size
        x, y = 120, 72
        for key, value in zip(("motion.X", "motion.Y"), expected, strict=True):
            self.assertAlmostEqual(data[key][y, x], value, delta=0.0002)
        self.assertAlmostEqual(data["depth.Z"][y, x], 2, delta=0.00002)
        self.assertEqual(data["coverage.Y"][y, x], 1.0)
        self.assertEqual(data["mask.Y"][y, x], 1.0)
        self.assertAlmostEqual(data["normal.Z"][y, x], 1.0, places=5)
        self.assertEqual(data["mask.Y"][0, 0], 0.0)
        self.assertAlmostEqual(data["motion.visible"][y, x], 1.0, places=5)
        command = (
            "passes",
            self.root,
            "--out",
            self.root / "expo",
            "--height",
            144,
            "--samples",
            2,
            "--rays",
            64,
            "--atlas",
            1024,
            "--frames",
            "10:12",
            "--gpu-duty",
            14,
        )
        result = self.cli(0, *command)
        self.assertEqual(result["rendered"], 2)
        self.assertEqual(self.cli(0, *command)["cached"], 2)
        info = read(self.root / "expo/passes.json")
        last = self.root / "expo/000011.exr"
        for _, fields in scan_blocks(last, size, info["channels"]):
            self.assertTrue(np.all(fields["motion.valid"] == 0))
            self.assertTrue(np.all(fields["motion.visible"] == 0))
        last.write_bytes(b"partial")
        self.assertEqual(self.cli(0, *command)["rendered"], 1)
        self.assertEqual(
            self.cli(
                0, "mix-passes", self.root / "expo", "--out", self.root / "blend", "--gain", "bounce=0.72"
            )["mixed"],
            2,
        )

    def test_copy_mask_rain_panes_and_every_drawing_order(self):
        self.story = instrument(self.story)
        self.story["environment"]["panes"] = [dict(pos=[0, 0, 0.62], size=[1.6, 0.68], reflectance=0.19)]
        self.story["effects"] = [
            dict(
                id="smoke",
                kind="smoke",
                stop=20,
                pos=[0, -0.3, 0.57],
                extent=[0.4, 0.51, 0.28],
                warmup=0.55,
            )
        ]
        p = self.project()
        a = self.pair(p, 11, "bolt2")
        b = self.pair(p, 11, "bolt2", instances=True)
        for k in ("mask.Y", "coverage.Y", "depth.Z", "motion.valid", "motion.visible"):
            np.testing.assert_array_equal(a.fields[k], b.fields[k])
        self.assertGreater(a.fields["mask.Y"].sum(), 2)
        self.assertLess(a.fields["mask.Y"].sum(), 0.1 * a.fields["coverage.Y"].sum())
        for component in ("particles", "rain", "panes", "emission", "bounce", "reflection"):
            self.assertGreater(np.abs(a.fields[component + ".R"]).max(), 1.0e-6, component)

    def test_future_occluder_preserves_flow_and_removes_support(self):
        self.story = plane(self.story)
        for key in self.story["shots"][0]["camera"]["keys"]:
            key.update(eye=[0, 0, 2.1], aim=[0, 0, 0])
        self.story["objects"].append(
            dict(
                id="door",
                asset="kit.solid@1",
                params=dict(shape="box", size=[0.22, 0.7, 0.05]),
                motion=dict(
                    type="path", keys=[dict(frame=5, pos=[-0.8, 0, 0.68]), dict(frame=6, pos=[0, 0, 0.68])]
                ),
            )
        )
        p = self.project()
        shot = self.pair(p, 5, "card", shutter=0).fields
        inside = np.s_[65:79, 122:134]
        for k in ("mask.Y", "motion.valid"):
            np.testing.assert_array_equal(shot[k][inside], 1)
        np.testing.assert_array_equal(shot["motion.visible"][inside], 0)
        np.testing.assert_allclose(shot["motion.visible"][65:79, 150:160], 1, atol=1e-6)
        np.testing.assert_allclose(shot["motion.X"][inside], 0, atol=0.00005)
        np.testing.assert_allclose(shot["motion.Y"][inside], 0, atol=0.00005)
        self.assertLessEqual(np.max(shot["motion.visible"] - shot["motion.valid"]), 0)

    def test_camera_drift_well_below_a_pixel_is_not_rounded_away(self):
        # A dead zone large enough to hide stationary rasterization error
        # would erase this intentional motion on one or both axes.
        self.story = plane(self.story)
        for key in self.story["shots"][0]["camera"]["keys"]:
            x, y = 9.6e-6 * key["t"], 4.8e-6 * key["t"]
            key.update(eye=[x, y, 2.1], aim=[x, y, 0.0])
        p = self.project()
        point = np.array([0.0, 0.0, 0.1])
        a, b = [np.array(p.rig.camera(i).project(point, 16 / 9)[:2]) for i in (5, 6)]
        expected = (b - a) * [256, 144]
        self.assertTrue(np.all((abs(expected) < 1.0e-4) & (abs(expected) > 2.0e-5)))
        data = self.pair(p, 5, "card", shutter=0).fields
        inside = np.s_[59:85, 114:142]
        for k, value in zip(("motion.X", "motion.Y"), expected, strict=True):
            np.testing.assert_allclose(data[k][inside], value, atol=1.5e-5, rtol=0.0)
        np.testing.assert_allclose(data["motion.visible"][inside], 1.0, atol=1.0e-6)

    def test_skin_and_morph_follow_barycentric_point(self):
        from test_plate import make_scene
        from test_skin import actor, create_model, with_shapes

        model = self.root / "assets/references/hinge.glb"
        model.parent.mkdir(parents=True, exist_ok=True)
        create_model(model, with_shapes)
        self.story = make_scene(self.root, model, [actor()], 25, role="mesh")
        p = self.project()
        result = self.pair(p, 6, "hinge", shutter=0).fields
        mesh = p.draws["hinge"]

        def project(frame):
            points = np.empty((len(mesh.v), 6), np.float32)
            p.rig.actors["hinge"].vertices(frame, points)
            cam = p.rig.camera(frame)
            return np.array([cam.project(x[:3], 16 / 9)[:2] for x in points]) * [256, 144]

        a, b = project(6), project(7)
        speeds = []
        for tri in mesh.f:
            x, y = np.floor(a[tri].mean(axis=0)).astype(int)
            # All three vertices have the same camera depth. The actual
            # subpixel sampling grid can displace the pixel centre slightly.
            weights = np.linalg.solve(np.vstack((a[tri].T, np.ones(3))), [x + 0.5, y + 0.5, 1.0])
            expected = weights @ (b[tri] - a[tri])
            measured = np.array([result["motion.X"][y, x], result["motion.Y"][y, x]])
            self.assertEqual(result["mask.Y"][y, x], 1)
            self.assertEqual(result["motion.valid"][y, x], 1)
            self.assertAlmostEqual(result["motion.visible"][y, x], 1, places=5)
            np.testing.assert_allclose(measured, expected, atol=0.055)
            speeds.append(float(np.linalg.norm(measured)))
        self.assertGreater(max(speeds), 0.5)
        self.assertGreater(np.ptp(speeds), 0.25)

    def test_runoff_haze_and_diffuse_are_separate(self):
        from test_runoff import SetEffects

        SetEffects.supply(self)
        self.story["environment"]["haze"] = dict(center=[0, 0.5, 0], size=[4, 3, 4], extinction=0.025)
        shot = self.pair(self.project(), 23, "supply")
        for k in ("runoff.R", "haze.B", "direct.R"):
            self.assertGreater(np.abs(shot.fields[k]).max(), 0.0001)

    def test_translucent_source_contributes_no_opaque_depth(self):
        from test_plate import PlateTests, fixture, make_scene

        from meridian.project import Project

        PlateTests.setUp(self)
        make_scene(self.root, self.file, [fixture()])
        p = Project(self.root)
        with self.assertRaisesRegex(ValueError, "excludes"):
            select(p, "film")
        data = self.pair(p, 1)
        self.assertGreater(data.fields["plates.G"][72, 128], 0.55)
        self.assertEqual(data.fields["coverage.Y"][72, 128], 0)
        self.assertEqual(data.fields["depth.Z"][72, 128], 0)
