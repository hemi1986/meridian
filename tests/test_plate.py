"""Portable, synthetic fixtures. No downloaded footage, models or services."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from PIL import Image

from meridian.io import checksum, write_yaml
from meridian.plate import Header, Plate, PlateSpec, Playback, Surface, pack, response
from meridian.project import Project
from meridian.proxy import Raster, correspondences
from meridian.quality import spatial
from meridian.render import Profile, Renderer


def make_scene(root, file, objects, count=4, eye=(0.0, 0.0, 2.0), aim=(0.0, 0.0, 0.0), role="plate"):
    ref = "r12345678"
    write_yaml(
        root / "references.yaml",
        dict(
            version=1,
            references=[
                dict(id=ref, file=file.relative_to(root).as_posix(), kind="footage", title="Fixture")
            ],
        ),
    )
    camera = dict(keys=[dict(t=t, eye=eye, aim=aim, fov=46) for t in (0.0, 1.0)])
    scene = dict(
        version=1,
        id="test",
        title="Test",
        fps=24,
        seed=1,
        references={
            ref: dict(
                origin="supplied",
                role=role,
                rights="project",
                credit="Fixture",
                sha256=checksum(file),
                use="Geometry and pixels for this test only.",
            )
        },
        environment=dict(
            sun=[0.0, 0.1, 1.0],
            sun_rgb=[0.0, 0.0, 0.0],
            ambient=[0.001] * 3,
            fill=[0.0, 0.0, 0.0],
            grain=0.0,
            bloom=0.0,
        ),
        objects=objects,
        shots=[
            dict(
                id="play", camera=camera, portrait=copy.deepcopy(camera), frames=count, note="Test playback"
            )
        ],
    )
    write_yaml(root / "studio/scene.yaml", scene)
    return scene


def fixture(**changes):
    params = dict(
        source="r12345678",
        height_m=1.4,
        pivot=[0.5, 0.5],
        relief_m=0.24,
        camera_m=2.0,
        rows=16,
        shadow=0.0,
        transfer="linear",
    )
    params.update(changes)
    return dict(id="film", asset="library.plate@1", params=params)


class PlateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "assets/references/clip.mplate"
        self.color = self.root / "color"
        self.depth = self.root / "depth"
        self.color.mkdir()
        self.depth.mkdir()
        self.file.parent.mkdir(parents=True)
        for k in range(3):
            rgba = np.zeros((32, 48, 4), np.uint8)
            rgba[:, :, k] = 255
            rgba[3:-3, 4:-4, 3] = 255
            rgba[3:-3, 4:10, 3] = 128
            rgba[:, :4, 0:3] = 255
            depth = np.full((32, 48), [0, 32768, 65535][k], np.uint16)
            Image.fromarray(rgba).save(self.color / f"take_{k + 13:03}.png")
            Image.fromarray(depth).save(self.depth / f"depth-{k + 13}.png")
        self.data = pack(self.color, self.file, 24, self.depth)
        self.asset = Plate(self.file)
        self.scene = make_scene(self.root, self.file, [fixture()])

    def configure(self, **changes):
        s = PlateSpec.model_validate(fixture(**changes)["params"])
        return Playback(self.asset, s, 24)

    def test_verbatim_reproducible(self):
        self.assertEqual(self.data["start_number"], 13)
        self.assertEqual(
            self.data["sha256"], pack(self.color, self.root / "copy.mplate", 24, self.depth)["sha256"]
        )
        with ZipFile(self.file) as z:
            self.assertEqual(z.read("color/000001.png"), (self.color / "take_014.png").read_bytes())
        self.assertEqual(self.asset.size, (48, 32))
        self.assertEqual(self.asset.describe()["seconds"], 3 / 24)
        rgba, z = self.asset.frame(2)
        self.assertEqual(z.dtype, np.uint16)
        self.assertTrue((z == 65535).all())
        np.testing.assert_array_equal(rgba[4, 10], [0, 0, 255, 255])
        with self.assertRaises(ValueError):
            self.asset.frame(-1)
        with self.assertRaises(ValueError):
            self.asset.frame(3)

    def test_input_alignment_and_encoding(self):
        (self.depth / "depth-15.png").rename(self.depth / "depth-16.png")
        with self.assertRaisesRegex(ValueError, "consecutive"):
            pack(self.color, self.file, 24, self.depth)
        (self.depth / "depth-16.png").unlink()
        with self.assertRaisesRegex(ValueError, "match"):
            pack(self.color, self.file, 24, self.depth)
        Image.new("RGB", (48, 32)).save(self.depth / "depth-15.png")
        with self.assertRaisesRegex(ValueError, "grayscale"):
            pack(self.color, self.file, 24, self.depth)
        Image.new("RGBA", (48, 34)).save(self.color / "take_014.png")
        with self.assertRaisesRegex(ValueError, "dimensions"):
            pack(self.color, self.file, 24)
        Image.new("RGB", (48, 32)).save(self.color / "take_014.png")
        with self.assertRaisesRegex(ValueError, "RGBA"):
            pack(self.color, self.file, 24)
        Image.new("RGBA", (48, 32)).save(self.color / "dup14.png")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            pack(self.color, self.file, 24)
        self.assertEqual(checksum(self.file), self.data["sha256"])

    def test_full_audit(self):
        from meridian.plate import inspect_plate

        report = inspect_plate(self.file)
        self.assertEqual(report["sha256"], self.data["sha256"])
        self.assertEqual(report["checked"], 3)
        self.assertEqual(report["bounds_px_xyxy"], [4, 3, 44, 29])
        self.assertEqual(report["depth_range"], [0.0, 1.0])
        self.assertEqual(report["depth_bits"], [16])
        self.assertEqual(report["warnings"], [])
        Image.new("RGBA", (48, 32)).save(self.color / "take_013.png")
        Image.new("RGBA", (48, 32), (2, 6, 9, 255)).save(self.color / "take_015.png")
        pack(self.color, self.file, 24)
        info = inspect_plate(self.file)
        self.assertEqual(info["empty_frames"], [0])
        self.assertEqual(info["opaque_frames"], 1)
        self.assertEqual(info["touches_border"]["top"], 1)
        self.assertIsNone(info["depth_range"])

    def test_no_depth(self):
        data = pack(self.color, self.file, 30)
        flat = Plate(self.file)
        self.assertFalse(data["depth"])
        self.assertIsNone(flat.frame(0)[1])
        with self.assertRaisesRegex(ValueError, "depth sequence"):
            Playback(flat, self.configure().spec, 24)
        pl = Playback(flat, self.configure(relief_m=0).spec, 60)
        self.assertEqual([pl.index(t) for t in range(7)], [0, 0, 1, 1, 2, 2, None])

    def test_invalid_zip_and_crc(self):
        idx, n, _ = self.asset.index["color/000002.png"]
        with self.file.open("r+b") as io:
            io.seek(idx + n - 6)
            byte = io.read(1)[0]
            io.seek(-1, 1)
            io.write(bytes([byte ^ 1]))
        with self.assertRaisesRegex(ValueError, "damaged"):
            self.asset.frame(2)
        with ZipFile(self.file, "a") as archive:
            archive.writestr("../unrelated", "No extraction")
        with self.assertRaises(ValueError):
            Plate(self.file)
        self.assertFalse((self.root / "assets/unrelated").exists())
        with ZipFile(self.file, "w", compression=ZIP_DEFLATED) as z:
            z.writestr("plate.json", b"{}")
        with self.assertRaisesRegex(ValueError, "stored"):
            Plate(self.file)
        self.file.write_bytes(b"No archive")
        with self.assertRaisesRegex(ValueError, "package"):
            Plate(self.file)

    def test_timing_at_arbitrary_shutter_samples(self):
        for params, expected in [
            ({}, [0, 1, 2, None, None]),
            (dict(outside="hold", start=1), [0, 0, 1, 2, 2]),
            (dict(start=1, outside="loop"), [None, 0, 1, 2, 0]),
            (dict(speed=-1, in_frame=2, outside="loop"), [2, 1, 0, 2, 1]),
            (dict(speed=-0.5, in_frame=1), [1, 1, 0, 0, None]),
            (dict(speed=0, in_frame=2), [2] * 5),
            (dict(speed=2, outside="hold"), [0, 2, 2, 2, 2]),
        ]:
            player = self.configure(**params)
            for t in [-0.49, 0, 0.49]:
                self.assertEqual([player.index(i + t) for i in range(5)], expected)
        for params in (
            dict(in_frame=3),
            dict(camera_m=0.12),
            dict(rows=1024),
            dict(speed=float("nan")),
            dict(balance=[1, -1, 1]),
        ):
            with self.assertRaises(ValueError):
                self.configure(**params)
        with self.assertRaises(ValueError):
            Header(version=1, frames=1, fps=24, width=8192, height=8192, depth=True)

    def test_geometry_reprojection_and_ray_coverage(self):
        p = Project(self.root)
        p.compile()
        body = Surface.from_project(p, "film")
        self.assertTrue(body.update(2))
        self.assertFalse(body.update(2.4))
        np.testing.assert_allclose(body.v[:, 2], 0.12, atol=1e-5)
        np.testing.assert_allclose(body.v[:, :2] * 2 / (2 - body.v[:, 2:3]), body.bind[:, :2], atol=1e-6)
        self.assertTrue(np.all(body.v[:, 5] > 0.99))
        lo, hi = body.player.bounds(2)
        self.assertTrue(np.all(lo - 1e-5 <= body.v[:, :3]) and np.all(body.v[:, :3] <= hi + 1e-5))
        self.assertGreater(body.nodes[0, 2], 0.119)
        flags = np.any(body.triangles[:, 1:, :3] != 0, axis=(1, 2))
        self.assertTrue(flags.any() and not flags.all())
        self.assertTrue((body.triangles[flags, 2, 3] < -0.5).all())
        snapshot = body.triangles.copy()
        body.update(0)
        np.testing.assert_allclose(body.v[:, 2], -0.12, atol=1e-5)
        self.assertLess(body.nodes[0, 6], -0.119)
        body.update(3)
        self.assertFalse(body.visible)
        self.assertTrue((body.triangles[:, 1:, :3] == 0).all())
        body.update(2)
        np.testing.assert_equal(snapshot, body.triangles)

    def test_check_reports_actual_view(self):
        check = spatial(Project(self.root))
        self.assertTrue(check["ok"], check)
        stats = check["shots"][0]["plates"]["film"]
        self.assertEqual((stats["visible_frames"], stats["last_source"]), (3, 2))
        self.assertEqual(stats["max_angle_deg"], 0.0)
        for eye, category in [([1.0, 0.0, 2.0], "warnings"), ([0.0, 0.0, -2.0], "errors")]:
            make_scene(self.root, self.file, [fixture()], eye=eye)
            result = spatial(Project(self.root))
            self.assertTrue(any("film" in message for message in result[category]), result)

    def test_hidden_plate_does_not_restrict_unrelated_camera(self):
        make_scene(self.root, self.file, [fixture()], eye=[0, 0, -3], aim=[0, 0, -4])
        report = spatial(Project(self.root))
        self.assertTrue(report["ok"], report)
        self.assertFalse(report["warnings"])
        self.assertEqual(report["shots"][0]["plates"]["film"], dict(visible_frames=0, active_frames=3))
        self.scene["shots"][0].update(subject="film:middle")
        write_yaml(self.root / "studio/scene.yaml", self.scene)
        review = spatial(Project(self.root))
        self.assertTrue(any("missing for 1" in x for x in review["warnings"]))

    def test_reference_and_instance_isolation(self):
        self.scene["objects"].append(dict(fixture(), id="other"))
        write_yaml(self.root / "studio/scene.yaml", self.scene)
        p = Project(self.root)
        p.compile()
        self.assertNotEqual(p.draws["film"].key, p.draws["other"].key)
        self.assertIsNot(p.rig.plates["other"], p.rig.plates["film"])
        before = Profile().key(p, "play")
        self.scene["objects"][1]["params"]["exposure"] = -2
        write_yaml(self.root / "studio/scene.yaml", self.scene)
        self.assertNotEqual(Profile().key(Project(self.root), "play"), before)
        self.file.write_bytes(self.file.read_bytes() + b"bad")
        with self.assertRaisesRegex(ValueError, "changed reference"):
            Project(self.root)

    def test_transfer_is_finite_and_monotone(self):
        for mode in ("linear", "srgb", "display"):
            lut = response(mode)
            self.assertTrue(np.isfinite(lut).all() and np.all(np.diff(lut) > 0))
            self.assertEqual(lut[0], 0)
        self.assertAlmostEqual(response("srgb")[128], 0.21586, places=4)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_proxy_plate_coverage_without_inventing_correspondences(self):
        project = Project(self.root)
        with Raster(project, Profile(height=144), range(4), True) as raster:
            a, b, _, end = [raster.frame(i) for i in range(4)]
            self.assertEqual(a.ids[72, 128], raster.tags["film"])
            self.assertGreater(a.z[72, 128], 0)
            self.assertFalse(a.ids[:, :40].any())
            self.assertFalse(end.ids.any())
            self.assertNotEqual(a.image, b.image)
            self.assertNotEqual(a.z[72, 128], b.z[72, 128])
            flow, valid = correspondences(a, b)
            self.assertFalse(valid.any())
            self.assertFalse(flow.any())
            np.testing.assert_array_equal(a.ids, raster.frame(0).ids)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_gpu_alpha_occlusion_seek_and_instances(self):
        foreground = dict(
            id="bar",
            asset="kit.solid@1",
            pos=[0.25, 0.0, 0.41],
            params=dict(size=[0.12, 0.94, 0.1], color="080808"),
        )
        distant = dict(
            fixture(speed=0, in_frame=2, relief_m=0.0, height_m=3.4), id="back", pos=[0, 0, -0.45]
        )
        make_scene(self.root, self.file, [foreground, fixture(), distant])
        p = Project(self.root)
        with Renderer(
            p, Profile(height=144, samples=4, rays=64, atlas=1024, shutter=360, gi="path")
        ) as renderer:
            green = renderer.frame(1, linear=True)
            red = renderer.frame(0, linear=True)
            clear = renderer.frame(3, linear=True)
            self.assertTrue(np.isfinite(green).all())
            for image, color in [(green, [0, 1, 0]), (red, [1, 0, 0]), (clear, [0, 0, 1])]:
                np.testing.assert_allclose(image[72, 128], color, atol=0.005)
                self.assertLess(max(image[72, 155]), 0.07)
                np.testing.assert_allclose(image[72, 45], [0, 0, 1], atol=0.02)
            np.testing.assert_allclose(green[72, 66], [0, 0.5, 0.5], atol=0.03)
            np.testing.assert_array_equal(renderer.frame(1, linear=True), green)
            self.assertEqual(renderer.ctx.error, "GL_NO_ERROR")

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_occluder_enters_and_leaves_the_light_path(self):
        box = dict(
            id="wall",
            asset="kit.solid@1",
            pos=[0, 0, -0.8],
            params=dict(size=[5.0, 3.0, 0.1], color="eeeeee"),
        )
        scene = make_scene(self.root, self.file, [box, fixture(relief_m=0.0)])
        scene["environment"].update(sun=[1.0, 0.01, 1.0], sun_rgb=[1.0, 1.0, 1.0])
        settings = Profile(height=144, samples=2, rays=64, atlas=1024, gi="baked", shutter=0)
        for flag in (True, False):
            scene["objects"][1]["params"].update(cast=flag)
            write_yaml(self.root / "studio/scene.yaml", scene)
            with Renderer(Project(self.root), settings) as r:
                covered = r.frame(1, linear=True)
                clear = r.frame(3, linear=True)
                self.assertGreater(float(clear[72, 44].mean()), 0.32)
                if flag:
                    self.assertLess(float(covered[72, 44].mean()), 0.09)
                else:
                    np.testing.assert_allclose(covered[72, 44], clear[72, 44], atol=0.01)
                np.testing.assert_allclose(covered[72, 128], [0, 1, 0], atol=0.01)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_mirror_reflects_geometry_behind_camera_with_foreground_coverage(self):
        light = dict(
            id="rear",
            asset="kit.solid@1",
            pos=[0, 0, 2.75],
            params=dict(size=[4.0, 2.0, 0.1], surface="light", color="fc1f09"),
        )
        scene = make_scene(self.root, self.file, [light, fixture()])
        panel = dict(
            attach="rear",
            pos=[0.0, 0.0, -3.15],
            size=[1.6, 1.4],
            corner=0.1,
            reflectance=1.0,
            roughness=0.0,
        )
        scene["environment"].update(panes=[panel])
        write_yaml(self.root / "studio/scene.yaml", scene)
        with Renderer(
            Project(self.root), Profile(height=144, samples=2, rays=64, atlas=1024, gi="path")
        ) as r:
            covered = r.frame(1, linear=True)
            clear = r.frame(3, linear=True)
            np.testing.assert_allclose(covered[72, 128], [0, 1, 0], atol=0.005)
            self.assertGreater(float(clear[72, 128, 0]), 0.5)
            self.assertLess(float(clear[72, 128, 2]), 0.1)
        panel.update(attach="missing")
        write_yaml(self.root / "studio/scene.yaml", scene)
        with self.assertRaisesRegex(ValueError, "pane mount"):
            Project(self.root)
