"""Direct and offline readings of the same guide channels."""

import base64
import hashlib
import json
import tempfile
import unittest
import zlib
from contextlib import ExitStack
from pathlib import Path

import numpy as np
from PIL import Image

from meridian.compare import compare
from meridian.io import checksum, write_json, write_yaml
from meridian.measure import DIRECTIONS, depth_view, motion_view, pack, probe
from meridian.proxy import depth_codes, movie, store_arrays


class Diagnostics(unittest.TestCase):
    def test_log_depth_scale_is_constant_between_frames(self):
        z = np.array([[0, 0.05, 0.25, 1, 4, 16, 20]], dtype="f")
        rgb = depth_view(z, 0.25, 16)
        np.testing.assert_array_equal(rgb[0, 0], [0, 0, 0])
        np.testing.assert_array_equal(rgb[0, 1], rgb[0, 2])
        np.testing.assert_array_equal(rgb[0, -1], rgb[0, -2])
        self.assertEqual(len(np.unique(rgb.reshape(-1, 3), axis=0)), 5)
        np.testing.assert_array_equal(depth_view(z[:, 3:5], 0.25, 16), rgb[:, 3:5])

    def test_arrows_and_direction_tints_are_signed_and_invalid_is_black(self):
        valid = np.ones((18, 23), dtype=bool)
        flow = np.zeros((18, 23, 2), dtype="f")
        self.assertTrue((motion_view(flow, valid) == [28, 34, 41]).all())
        for xy, color in zip([(12, 0), (0, 12), (-12, 0), (0, -12)], DIRECTIONS):
            flow[:] = xy
            view = motion_view(flow, valid)
            np.testing.assert_array_equal(view[0, 0], list(bytes.fromhex(color)))
            self.assertTrue(view[8, 8].min() > 210)
            self.assertFalse(motion_view(flow, ~valid).any())
        flow[:] = [0.46, -0.1]
        a = motion_view(flow, valid)
        self.assertTrue((a[0, 0] > [28, 34, 41]).all())
        self.assertLess(a[0, 0].max(), 180)

    def test_little_endian_packet_and_error_bounds(self):
        r = np.random.default_rng(16)
        z = np.exp(r.uniform(-5, 9, (15, 70))).astype("f")
        ids = r.integers(1, 65536, z.shape, dtype="u2")
        ids[:, 5] = 0
        z[:, 5] = 0
        valid = (r.random(z.shape) < 0.73) & (ids != 0)
        flow = r.uniform(-1919, 1919, z.shape + (2,)).astype("f")
        flow[~valid] = 0
        data = dict(z_m=z, object_id=ids, valid=valid, flow_px=flow)
        payload = pack(data)
        self.assertEqual(payload, pack(data))
        channels = np.frombuffer(zlib.decompress(payload), dtype="<u2").reshape(4, *z.shape)
        raw = np.cumsum(channels, axis=2, dtype=np.uint16)
        np.testing.assert_array_equal(raw[0], ids)
        np.testing.assert_array_equal(raw[1] == 0, z == 0)
        restored = 2.0 ** (raw[1].astype(float) / 2048 - 12)
        np.testing.assert_allclose(restored[z != 0], z[z != 0], rtol=0.00017)
        motion = np.moveaxis(raw[2:].view("i2"), 0, 2)
        np.testing.assert_array_equal(motion[:, :, 0] == -32768, ~valid)
        np.testing.assert_allclose(motion[valid] / 16.0, flow[valid], atol=1 / 32)
        z[0, 0] = 1.0e8
        with self.assertRaisesRegex(ValueError, "depth outside"):
            pack(data)


class GuidePoints(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "source"
        for d in ("ends", "depth", "data"):
            (self.folder / d).mkdir(parents=True)
        w, h = 256, 144
        cam = dict(
            vertical_fov_deg=90.0,
            focus_m=2.0,
            K=[[72, 0, 127.5], [0, 72, 71.5], [0, 0, 1]],
            camera_to_world=[[0, 0, 1, 1], [0, 1, 0, 2], [-1, 0, 0, 3], [0, 0, 0, 1]],
        )
        doc = dict(
            version=1,
            guides=True,
            portrait=False,
            scene="abc",
            size=[w, h],
            fps=24,
            frames=4,
            files={},
            objects={"train": 1, "door": 2},
            channels=dict(near_m=0.2, far_m=5.0),
            samples=[],
        )

        def add(f):
            doc["files"][f] = checksum(self.folder / f)
            return f

        for i in range(4):
            group = "in" if i < 3 else "out"
            row = dict(
                shot=group, frame=i, camera=cam, next_frame=i + 1 if i < 2 else None, outside_range=0
            )
            ends = []
            if i in (0, 3):
                ends.append("start")
            if i >= 2:
                ends.append("end")
            if ends:
                pic = f"ends/{i:07d}.png"
                Image.new("RGB", (w, h)).save(self.folder / pic)
                row.update(image=add(pic), endpoints=ends)
            org = np.zeros((h, w), dtype="u2")
            org[60:80, 125 + i : 158 + i] = 1
            org[60:80, 140 + i : 154 + i] = 2
            mask = org != 0
            valid = mask & (i < 2)
            valid[60, 125 + i] = False
            z = mask.astype("f") * 2
            v = np.zeros((h, w, 2), dtype="f")
            v[valid, 0] = 0.984375
            normals = np.zeros((h, w, 3), dtype="f2")
            normals[mask, 0] = -1
            key = f"data/{i:07d}.npz"
            store_arrays(
                self.folder / key, object_id=org, z_m=z, normal_world=normals, flow_px=v, valid=valid
            )
            depth = f"depth/{i:07d}.png"
            Image.fromarray(depth_codes(z, 0.2, 5)).save(self.folder / depth)
            row.update(data=add(key), depth=add(depth), valid_pixels=int(valid.sum()))
            doc["samples"].append(row)
        self.doc = doc
        self.src = self.folder / "reference.json"
        write_json(self.src, doc)

    def test_point_unprojects_and_follows_local_pixels_to_cut(self):
        answer = probe(self.folder, 0, 141, 74, follow=95)
        self.assertEqual(answer["stop"], "boundary")
        picks = answer["samples"]
        self.assertEqual([x["pixel"] for x in picks], [[141, 74], [142, 74], [143, 74]])
        self.assertEqual([x["object"] for x in picks], ["door"] * 3)
        p = picks[0]
        np.testing.assert_allclose(p["world_xyz_m"], [3, 2 + 2.5 / 36, 3 - 13.5 / 36])
        self.assertAlmostEqual(p["z_m"], 2.0)
        self.assertGreater(p["distance_m"], 2.0)
        np.testing.assert_array_equal(p["normal_world"], [-1, 0, 0])
        self.assertEqual(p["flow_px"], [0.984375, 0])
        self.assertIsNone(picks[-1]["flow_px"])
        self.assertFalse(picks[-1]["valid"])

    def test_stop_at_sky_invalid_and_limit(self):
        sky = probe(self.src, 0, 0, 0, follow=2)
        self.assertEqual(sky["stop"], "sky")
        self.assertIsNone(sky["samples"][0]["world_xyz_m"])
        self.assertEqual(probe(self.src, 0, 125, 60, follow=2)["stop"], "invalid")
        self.assertEqual(probe(self.src, 0, 125, 61)["stop"], "limit")
        for a, b, c, d in ((4, 0, 0, 0), (2, -1, 0, 0), (0, 256, 1, 0), (0, 0, 144, 0), (1, 3, 3, -1)):
            with self.assertRaises(ValueError):
                probe(self.src, a, b, c, d)

    def test_local_checks_and_rejection_of_inconsistent_samples(self):
        self.doc["samples"][2]["camera"]["K"][0][0] = 200
        write_json(self.src, self.doc)
        with self.assertRaisesRegex(ValueError, "camera K"):
            probe(self.src, 2, 40, 72)
        self.doc["samples"][2]["camera"]["K"][0][0] = 72
        self.doc["files"]["data/0000002.npz"] = "0" * 64
        write_json(self.src, self.doc)
        self.assertEqual(probe(self.src, 0, 127, 72)["stop"], "limit")
        with self.assertRaisesRegex(ValueError, "checksum"):
            probe(self.src, 0, 127, 72, follow=4)

    def test_build_measured_player_and_reject_tampering(self):
        for name in ("proxy.mp4", "depth.mp4", "flow.mp4"):
            path = self.folder / name
            with ExitStack() as stack:
                send = movie(stack, path, (256, 144), 24)
                for _ in range(4):
                    send(bytes(256 * 144 * 3))
            self.doc["files"][name] = checksum(path)
        write_json(self.src, self.doc)
        stage = dict(
            version=1,
            frames=4,
            title="Example",
            fps=24,
            sets={"shop": dict(source="abc")},
            shots=[
                dict(shot=name, note="", world="shop", film=interval, local=interval, target="train")
                for name, interval in [("in", [0, 3]), ("out", [3, 4])]
            ],
        )
        write_json(self.root / "plan/stage.json", stage)
        config = self.root / "edit.yaml"
        write_yaml(config, dict(version=1, stage="plan", views={"16x9": dict(reference="source")}))
        out = self.root / "A & B.html"
        digest = checksum(self.src)
        result = compare(config, out, measure=True)
        self.assertEqual(checksum(self.src), digest)
        payload = json.loads(out.read_text("utf8").split('id="data">', 1)[1].split("</script>", 1)[0])
        view = payload["views"]["16x9"]
        self.assertEqual(view["measure"]["prefix"], "A%20%26%20B.Messung/16x9/")
        self.assertEqual(view["measure"]["names"], [None, "train", "door"])
        self.assertEqual(view["videos"]["depth"], view["measure"]["prefix"] + "depth.mp4")
        files = result["measurements"] / "16x9"
        for i, sha in enumerate(view["measure"]["hashes"]):
            s = (files / f"{i:07d}.html").read_bytes()
            raw = base64.b64decode(s.split(b"hidden id=b>", 1)[1].split(b"</div>")[0], validate=True)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), sha)
        (self.folder / "data/0000001.npz").write_bytes(b"changed")
        another = self.root / "again.html"
        with self.assertRaisesRegex(ValueError, "checksum"):
            compare(config, another, measure=True)
        self.assertFalse(another.exists())
        self.assertFalse(another.with_suffix(".Messung").exists())
        self.assertFalse(list(self.root.glob(".compare-*")))
