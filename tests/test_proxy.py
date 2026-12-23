import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from meridian.anchors import anchors, selected
from meridian.animatic import SequenceRaster, source
from meridian.guides import audit, channels, check_data, subject
from meridian.guides import calibration as verify_camera
from meridian.io import checksum, read, write_json, write_yaml
from meridian.project import Project
from meridian.proxy import Capture, Raster, calibration, correspondences, depth_codes, proxy, store_arrays
from meridian.render import Profile

ROOT = Path(__file__).resolve().parents[1]


def fixture(root):
    data = read(ROOT / "fixtures/gauge.yaml")
    data["environment"]["sky"] = "91aec7"
    data["objects"] = [
        dict(
            id="test",
            asset="kit.solid@1",
            params=dict(shape="box", size=[2, 2, 0.1]),
            motion=dict(type="path", keys=[dict(frame=0), dict(frame=2, pos=[0.25, -0.16, 0])]),
        ),
        dict(
            id="cover",
            asset="kit.solid@1",
            params=dict(shape="box", size=[0.4, 1.8, 0.12]),
            pos=[0.55, 0, 0.7],
        ),
        dict(
            id="more",
            asset="kit.solid@1",
            params=dict(shape="box", size=[0.4, 1.8, 0.12]),
            pos=[-1.6, 0, -0.8],
        ),
    ]
    data["objects"][1]["seed"] = data["objects"][2]["seed"] = 87
    data["shots"] = [
        dict(
            id=tag,
            frames=4,
            note="Move",
            camera=dict(keys=[dict(t=t, eye=[0, 0, 3.05], aim=[0, 0, 0], fov=55) for t in (0, 1)]),
        )
        for tag in ("near", "tight")
    ]
    write_yaml(root / "test.yaml", data)
    return Project(root / "test.yaml", root / "cache")


def intercut(root):
    fixture(root)
    plan = root / "program.yaml"
    write_yaml(
        plan,
        dict(
            version=1,
            id="two",
            title="Two worlds",
            sets={key: dict(project="test.yaml") for key in ("east", "west")},
            edit=[
                dict(world=w, shot=s) for w, s in (("east", "tight"), ("west", "near"), ("east", "tight"))
            ],
        ),
    )
    return plan


class Data(unittest.TestCase):
    def test_intercut_tags_are_independent_of_order_and_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with source(intercut(root), root / "cache", True) as timeline:
                self.assertEqual(timeline.locate(0), ("east", 4))
                self.assertEqual(timeline.locate(9), ("east", 5))
                a = SequenceRaster(timeline, Profile(), range(12), True)
                b = SequenceRaster(timeline, Profile(), [5], True)
                self.assertEqual(a.tags, b.tags)
                self.assertNotEqual(a.tags["west/test"], a.tags["east/test"])
                self.assertEqual(a.times["east"], {4, 5, 6, 7})
                self.assertEqual(b.times["west"], {1})

    def test_depth_ramp_has_a_distinct_sky_code(self):
        z = np.array([[0, 0.01, 1, 1.5, 2, 20]], "f")
        d = depth_codes(z, 1, 2)
        np.testing.assert_array_equal(d, [[0, 65535, 65535, 32768, 1, 1]])
        self.assertEqual(d.dtype, np.uint16)

    def test_forward_match(self):
        def sample(i, shot="foo"):
            return Capture(
                i,
                shot,
                dict(K=[[200]]),
                b"",
                np.ones((2, 4)),
                np.ones((2, 4)),
                None,
                np.ones((2, 4, 2)),
                np.ones((2, 4)),
            )

        a, b = sample(1), sample(2)
        b.z[1, 2] = 0.87
        b.ids[1, 3] = 2
        vec, valid = correspondences(a, b)
        np.testing.assert_array_equal(valid, [[1, 0, 0, 0], [0, 0, 0, 0]])
        np.testing.assert_allclose(vec.sum(), 2)
        for other in (None, sample(4), sample(2, "bar")):
            self.assertFalse(correspondences(a, other)[1].any())

    def test_reprojection(self):
        p = Project(ROOT / "fixtures/gauge.yaml")
        for portrait in (False, True):
            cam = p.rig.camera(5, portrait)
            w, h = Profile(height=324, portrait=portrait).size
            data = calibration(cam, (w, h))
            z = np.array([0.31, 0.1, 0.4])
            cv = np.linalg.inv(data["camera_to_world"]) @ [*z, 1]
            xy = np.array(data["K"]) @ (cv[:3] / cv[2])
            u, v, d = cam.project(z, w / h)
            np.testing.assert_allclose([u * w - 0.5, v * h - 0.5, d], [*xy[:2], cv[2]], atol=1e-8)

    def test_mount_masks_include_descendants_and_reject_cycles(self):
        names = {"coach": 1, "door": 2, "handle": 3, "train": 4}
        parents = {"handle": "door", "door": "coach"}
        self.assertEqual(subject(names, parents, "train,coach", True), names)
        self.assertEqual(subject(names, parents, "door", False), {"door": 2})
        self.assertEqual(subject(names, parents, "door", True), {"door": 2, "handle": 3})
        self.assertEqual(subject(names, parents, None, False), {})
        with self.assertRaisesRegex(ValueError, "parent chain"):
            subject(names, {**parents, "coach": "handle"}, None, True)
        with self.assertRaisesRegex(ValueError, "mask object"):
            subject(names, parents, "motor", True)

    def test_calibration_rejects_mirrored_and_off_centre_poses(self):
        p = Project(ROOT / "fixtures/gauge.yaml")
        cam = calibration(p.rig.camera(5), (256, 144))
        verify_camera(cam, 256, 144)
        for row in cam["camera_to_world"]:
            row[1] = -row[1]
        with self.assertRaisesRegex(ValueError, "rigid"):
            verify_camera(cam, 256, 144)
        cam["K"][1][2] += 0.5
        with self.assertRaisesRegex(ValueError, "camera K"):
            verify_camera(cam, 256, 144)

    def test_archive_replay_and_numpy_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / s for s in ("first.npz", "second.npz"))
            data = self.sample()
            store_arrays(a, **data)
            store_arrays(b, **data)
            self.assertEqual(checksum(a), checksum(b))
            for key, value in channels(a, (2, 4)).items():
                np.testing.assert_array_equal(value, data[key])
            data["flow_px"] = data["flow_px"].astype("f8")
            store_arrays(b, **data)
            with self.assertRaisesRegex(ValueError, "flow_px"):
                channels(b, (2, 4))
            store_arrays(b, unrelated=np.zeros(4))
            with self.assertRaisesRegex(ValueError, "contents"):
                channels(b, (2, 4))

    @staticmethod
    def sample():
        shape = (2, 4)
        return dict(
            object_id=np.ones(shape, "u2"),
            z_m=np.full(shape, 1.34, dtype="f"),
            normal_world=np.tile(np.array([0, 0, 1], "f2"), (*shape, 1)),
            flow_px=np.zeros((*shape, 2), "f"),
            valid=np.ones(shape, dtype=bool),
        )

    def test_reject_clipped_cut_flow_bad_depth_and_id_swap(self):
        base = self.sample()
        row = dict(frame=6, next_frame=7, valid_pixels=8, outside_range=0)
        png = depth_codes(base["z_m"], 1, 2)

        def verify(previous=None, last=False):
            return check_data(base, row, last, png, (1, 2), previous, 2)

        dest = verify()
        with self.assertRaisesRegex(ValueError, "across boundary"):
            verify(last=True)
        base["object_id"][1, 1] = 2
        with self.assertRaisesRegex(ValueError, "changes object"):
            verify(dest)
        base["flow_px"][1, 3, 0] = 0.5
        with self.assertRaisesRegex(ValueError, "leaves frame"):
            verify()
        png[0, 0] += 1
        with self.assertRaisesRegex(ValueError, "depth PNG"):
            verify()

    def test_matches_render_endpoints_and_corrected_camera_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = fixture(Path(tmp))
            profile = Profile(height=180)
            data = dict(
                scene=p.identity, geometry=p.geometry, fps=p.scene.fps, portrait=False, size=[256, 144]
            )
            rows = [
                dict(frame=f, shot=p.rig.shot(f), camera=calibration(p.rig.camera(f), data["size"]))
                for f in range(4)
            ]
            rows[0]["endpoints"] = ["start"]
            rows[-1]["endpoints"] = ["end"]
            data["samples"] = rows
            result = selected(p, profile, data, extra="2")
            self.assertEqual(list(result), [0, 2, 3])
            self.assertEqual(result[2]["camera"]["K"][0][-1], 159.5)
            self.assertEqual(result[0]["camera"]["K"][1][-1], 89.5)
            with self.assertRaisesRegex(ValueError, "absent"):
                selected(p, profile, data, "4")
            with self.assertRaisesRegex(ValueError, "orientation"):
                selected(p, Profile(portrait=True), data)
            with self.assertRaisesRegex(ValueError, "geometry"):
                selected(p, profile, {**data, "scene": "different"})
            rows[1]["camera"]["focus_m"] += 0.1
            with self.assertRaisesRegex(ValueError, "focus_m mismatch"):
                selected(p, profile, data)

    def test_reject_invalid_request_before_opening_gpu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = fixture(root)
            for kw in [
                dict(near=0.5, far=0.1),
                dict(height=511),
                dict(portrait=True),
                dict(shots="bad"),
                dict(near=np.nan),
                dict(height=1440),
            ]:
                with self.assertRaises(ValueError):
                    proxy(p, root / "bad", **kw)
                self.assertFalse((root / "bad").exists())
            with self.assertRaises(ValueError):
                proxy(p, root)


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
class Tracking(unittest.TestCase):
    def test_subpixel_velocity_foreground_occlusion_and_seek(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = fixture(Path(tmp))
            with Raster(p, Profile(height=180), list(range(8)), True) as r:
                a, b, c = r.frame(0), r.frame(1), r.frame(0)
                self.assertEqual(a.image, c.image)
                self.assertEqual(len(r.buffers), 2)
                np.testing.assert_array_equal(a.delta, c.delta)
                flow, valid = correspondences(a, b)
                f = a.camera["K"][0][0]
                self.assertAlmostEqual(a.z[90, 154], 3.0, places=5)
                self.assertEqual(a.ids[90, 154], r.tags["test"])
                np.testing.assert_allclose(a.normal[90, 154], [0, 0, 1])
                np.testing.assert_allclose(flow[90, 154], np.array([0.125, 0.08]) * f / 3, atol=0.0001)
                self.assertTrue(valid[90, 154])
                self.assertFalse(valid[90, 182])
                self.assertTrue((a.z[a.ids == 0] == 0).all())
                self.assertGreater((a.ids == 0).sum(), 0)
                self.assertFalse(any((p.cache / folder).exists() for folder in ("light", "bvh")))

    def test_stationary_off_axis_surface_and_perspective_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture(root)
            data = read(root / "test.yaml")
            for obj in data["objects"]:
                obj.pop("motion", None)
                obj["rot"] = [5.0, -21.0, 3.0]
            for shot in data["shots"]:
                for k in shot["camera"]["keys"]:
                    k["eye"] = [0.61, 0.29, 3.05]
                    k["aim"] = [-0.32, 0.14, 0.06]
            data["shots"][1]["camera"]["keys"][-1].update(
                eye=[0.35, 0.32, 2.64], aim=[-0.17, 0.09, 0.0], fov=53.0
            )
            write_yaml(root / "test.yaml", data)
            p = Project(root / "test.yaml", root / "cache")
            with Raster(p, Profile(height=216), list(range(8)), True) as r:
                a, b = r.frame(0), r.frame(1)
                quiet, visible = correspondences(a, b)
                self.assertGreater(visible.sum(), 10000)
                np.testing.assert_array_equal(quiet[visible], 0)
                c, d = r.frame(4), r.frame(5)
                flow, visible = correspondences(c, d)
                y, x = np.where(visible)
                self.assertGreater(x.size, 10000)
                # Reconstruct the visible point at each pixel centre in float64.
                # Camera rotation, changed FOV and a dolly all affect its destination.
                xy = np.stack((x, y, np.ones_like(x)))
                cv = np.linalg.solve(c.camera["K"], xy) * c.z[y, x]
                points = np.asarray(c.camera["camera_to_world"]) @ np.vstack((cv, xy[2]))
                after = np.linalg.solve(d.camera["camera_to_world"], points)
                pixels = np.asarray(d.camera["K"]) @ after[:3]
                expected = pixels[:2] / pixels[2] - xy[:2]
                self.assertGreater(np.ptp(expected[0]), 8)
                np.testing.assert_allclose(flow[visible], expected.T, atol=0.00015)

    def test_global_mask_and_replayed_source_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kit = root / "edit"
            with source(intercut(root), root / "cache", True) as timeline:
                proxy(timeline, kit, height=144, guides=True)
                qc = audit(kit, mask="west/test", out=root / "mask")
                self.assertEqual(qc["visible_frames"], 4)
                doc = json.loads((kit / "reference.json").read_text("utf8"))
                self.assertEqual(
                    [x["frame"] for x in doc["samples"] if x["next_frame"] is None], [3, 7, 11]
                )
                self.assertEqual(
                    checksum(kit / doc["samples"][0]["data"]), checksum(kit / doc["samples"][8]["data"])
                )
                result = anchors(timeline, kit, root / "keys", Profile(height=144, samples=1, rays=64))
                self.assertEqual(result["frames"], 6)
                self.assertEqual(result["created"], 4)
                self.assertEqual(result["reused"], 2)
                self.assertEqual(checksum(root / "keys/0000000.png"), checksum(root / "keys/0000008.png"))

    def test_sequence_and_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = fixture(root)
            out = root / "kit"
            report = proxy(p, out, height=144, guides=True, frames="0:2,3:6")
            self.assertTrue(report["ok"])
            doc = json.loads((out / "reference.json").read_text("utf8"))
            self.assertEqual([x["next_frame"] for x in doc["samples"]], [1, None, None, 5, None])
            for k, sha in doc["files"].items():
                self.assertEqual(checksum(out / k), sha)
            for row in doc["samples"]:
                with (
                    np.load(out / row["data"], allow_pickle=False) as data,
                    Image.open(out / row["depth"]) as png,
                ):
                    self.assertEqual(np.asarray(png).dtype, np.uint16)
                    np.testing.assert_array_equal(np.asarray(png), depth_codes(data["z_m"], 0.2, 60))
                    self.assertEqual(data["valid"].sum(), row["valid_pixels"])
                    if row["next_frame"] is None:
                        self.assertFalse(data["valid"].any())
                        self.assertFalse(data["flow_px"].any())
            self.assertEqual(len(doc["files"]), 18)
            dest = root / "matte"
            qc = audit(out, mask="test", out=dest)
            self.assertTrue(qc["ok"])
            self.assertEqual(qc["visible_frames"], 5)
            self.assertEqual([seg["last"] for seg in qc["segments"]], [1, 3, 5])
            matte = json.loads((dest / "mask.json").read_text("utf8"))
            for entry, sample in zip(matte["samples"], doc["samples"]):
                with Image.open(dest / entry["file"]) as mask, np.load(out / sample["data"]) as values:
                    np.testing.assert_array_equal(
                        np.array(mask), (values["object_id"] == doc["objects"]["test"]) * 255
                    )
            with self.assertRaisesRegex(ValueError, "separate matte"):
                audit(out, mask="test", out=dest)
            opts = Profile(height=144, samples=1, rays=64)
            packed = root / "packed"
            missing = anchors(p, out, packed, opts, cached_only=True)
            self.assertEqual(missing["missing"], [0, 1, 3, 4, 5])
            self.assertFalse(packed.exists())
            first = anchors(p, out, packed, opts, portable=True)
            self.assertEqual(first["created"], 5)
            self.assertTrue(audit(packed / "reference")["ok"])
            keys = json.loads((packed / "anchors.json").read_text("utf8"))
            for entry in keys["samples"]:
                self.assertEqual(checksum(packed / entry["file"]), entry["sha256"])
            second = anchors(p, out, root / "cached", opts, cached_only=True)
            self.assertEqual(second["reused"], 5)
            pending = root / "damaged"
            doc["files"][doc["samples"][3]["data"]] = "0" * 64
            write_json(out / "reference.json", doc)
            with self.assertRaisesRegex(ValueError, "checksum"):
                audit(out / "reference.json", mask="test", out=pending)
            self.assertFalse(pending.exists())
            self.assertEqual(list(root.glob(".mask-*")), [])
            with self.assertRaises(ValueError):
                proxy(p, out, height=144)
