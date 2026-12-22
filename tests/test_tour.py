"""An agent can inspect a rigid scene without running a browser or loading a renderer."""

import base64
import json
import os
import unittest
import zlib
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox

from meridian.io import write_json
from meridian.project import Project
from meridian.tour import Buffer, payload, quantize


class Tours(Sandbox):
    def test_exact_poses_and_lenses_for_both_viewports(self):
        p = self.project()
        for tall in (False, True):
            meta, data = payload(p, 14, tall)
            self.assertEqual(len(data), meta["bytes"])
            self.assertEqual(meta["geometry"], p.geometry)
            self.assertEqual([x["first"] for x in meta["shots"]], [0, 14])
            self.assertEqual([x["last"] for x in meta["shots"]], [13, 23])
            self.assertEqual(meta["triangles"], sum(len(m.f) for m in p.draws.values()))
            cams = np.frombuffer(data, "<f4", 24 * 19, meta["camera"]).reshape(-1, 19)
            for i in [0, 7, 13, 14, 23]:
                actual = p.rig.camera(i, tall)
                np.testing.assert_allclose(cams[i, :3], actual.eye, atol=1.0e-6)
                np.testing.assert_allclose(cams[i, 6:9], actual.right, atol=1.0e-6)
                np.testing.assert_allclose(cams[i, 12:15], actual.ahead, atol=1.0e-6)
                self.assertAlmostEqual(cams[i, 15], actual.fov, places=4)
                pose = p.rig.matrices(i)
                for obj in meta["objects"]:
                    name = obj["id"]
                    offset = obj["model"] + (0 if obj["fixed"] else 64 * i)
                    m = np.frombuffer(data, "<f4", 16, offset).reshape(4, 4).T
                    np.testing.assert_allclose(m, pose[name], atol=1.0e-6)
                    mesh = p.nodes[name]
                    np.testing.assert_array_equal(
                        np.frombuffer(data, "<f4", len(mesh.v) * 3, obj["position"]).reshape(-1, 3),
                        mesh.v[:, :3],
                    )
                    np.testing.assert_array_equal(
                        np.frombuffer(data, "<u4", obj["indices"], obj["index"]), mesh.f.ravel()
                    )

    def test_self_contained_repeatable_cli_ignores_markup_in_titles(self):
        self.story["title"] = "</script><img src=x>"
        self.project()
        outputs = []
        for name in ["a", "b"]:
            dest = self.root / (name + ".html")
            check = self.cli(0, "tour", self.root, "--out", dest, "--frame", 5)
            self.assertEqual(check["objects"], 3)
            self.assertEqual(check["bytes"], dest.stat().st_size)
            text = dest.read_text("utf8")
            self.assertNotIn(str(self.root), text)
            self.assertNotIn(self.story["title"], text)
            self.assertNotIn("@@", text)
            self.assertNotIn("<script src=", text)
            outputs.append(text)
        self.assertEqual(*outputs)
        meta = json.loads(text.split('id="data">', 1)[1].split("</script>", 1)[0])
        base = text.split('id="binary">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(meta["title"], self.story["title"])
        self.assertEqual(meta["bytes"], len(zlib.decompress(base64.b64decode(base, validate=True))))
        self.cli(2, "tour", self.root, "--out", dest)
        self.assertEqual(dest.read_text("utf8"), text)

    def test_lamp_time_and_rain_without_graphics_device(self):
        e = self.story["environment"]
        e["circuits"] = [dict(id="sign", objects=["glow"], keys=[dict(frame=11, level=0)])]
        e["panels"][0]["circuit"] = "sign"
        e["rain"] = dict(center=[2, 2, 2], size=[15, 8, 15], mm_per_hour=37, offset_s=4.125)
        p = self.project()
        with patch("meridian.light.context", side_effect=AssertionError("unexpected context")):
            d, b = payload(p)
        self.assertEqual(d["environment"]["rain"]["strength"], 37)
        self.assertEqual(d["environment"]["rain"]["offset_s"], 4.125)
        self.assertEqual(len(d["environment"]["rain"]["projection"]), 16)
        cards = np.frombuffer(b, "<f4", 24 * 16, d["cards"]).reshape(-1, 4, 4)
        power = np.frombuffer(b, "<f4", 24 * 4, d["power"]).reshape(-1, 4)
        self.assertListEqual(power[10:12, 0].tolist(), [1, 0])
        self.assertTrue(cards[10, 3, :3].any())
        self.assertFalse(cards[11, 3, :3].any())
        for obj in d["objects"]:
            color = np.frombuffer(b, "u1", obj["vertices"] * 4, obj["color"]).reshape(-1, 4)
            self.assertTrue(np.all(color[:, 3] == (1 if obj["id"] == "glow" else 0)))
            self.assertEqual(obj["lighting"], [])

    def test_invalid_export_never_touches_destination(self):
        p = self.project()
        for frame, rays in [(-1, 0), (24, 0), (1, 5121), (2, 2), (4, -64)]:
            with self.assertRaises(ValueError):
                payload(p, frame, rays=rays)
        self.cli(2, "tour", self.root, "--out", self.root / "malformed.txt")
        self.assertFalse((self.root / "malformed.txt").exists())
        with self.assertRaisesRegex(ValueError, "rigid"):
            with patch.object(p.rig, "actors", {"hand": object()}):
                payload(p)
        with patch("meridian.tour.LIMIT", 1024), self.assertRaises(ValueError):
            payload(p)
        with self.assertRaises(ValueError):
            Buffer().add([0.0, np.inf])
        with self.assertRaises(ValueError):
            Buffer().add([0, 2, 1], "u1")

    def fixed_view(self, name, eye, iris=16, roll=0):
        v = dict(eye=eye, aim=[0, 0, 0], fov=47, roll=roll, focus_m=3.0)
        file = self.root / name
        write_json(file, dict(iris_mm=iris, keys=[dict(t=0, **v), dict(t=1, **v)]))
        return file

    def test_browser_camera_roundtrip_keeps_geometry_and_the_other_shots(self):
        p = self.project()
        before = self.file.read_bytes()
        v = self.fixed_view("pick.json", [1, 2, 3])
        d = self.root / "retake"
        r = self.cli(0, "reframe", self.root, v, "--shot", "shot-001", "--out", d, "--subject", "hand")
        self.assertEqual((r["first"], r["last"], r["field"]), (0, 13, "camera"))
        self.assertEqual(self.file.read_bytes(), before)
        alt = Project(d)
        self.assertEqual(r["original"], p.identity)
        self.assertEqual(r["source"], alt.identity)
        self.assertEqual(p.geometry, alt.geometry)
        self.assertEqual(p.scene.shots[1], alt.scene.shots[1])
        self.assertEqual(p.scene.shots[0].portrait, alt.scene.shots[0].portrait)
        self.assertEqual(alt.scene.shots[0].subject, "hand")
        for t in (0, 4.87, 13):
            np.testing.assert_allclose(alt.rig.camera(t).eye, [1, 2, 3])
            np.testing.assert_allclose(alt.rig.matrices(t)["hand"], p.rig.matrices(t)["hand"])
        self.cli(2, "reframe", self.root, v, "--shot", "shot-001", "--out", d)
        self.assertEqual(Project(d).identity, alt.identity)

    def test_second_fixed_view_makes_a_move_and_preserves_short_roll(self):
        p = self.project()
        a = self.fixed_view("a.json", [1.0, 1.0, 3.0], roll=179)
        b = self.fixed_view("b.json", [-1.0, 1.0, 3.0], roll=-179)
        out = self.root / "other"
        self.cli(0, "reframe", self.root, a, "--end", b, "--portrait", "--shot", "shot-002", "--out", out)
        alt = Project(out)
        s = alt.scene.shots[1]
        self.assertEqual(s.camera, p.scene.shots[1].camera)
        self.assertEqual(s.portrait.keys[1].roll, 181)
        for t, x in [(14, 1), (18.5, 0), (23, -1)]:
            np.testing.assert_allclose(alt.rig.camera(t, True).eye, [x, 1, 3], atol=1.0e-6)

    def test_invalid_moves_are_rejected_before_freezing(self):
        self.project()
        a = self.fixed_view("a.json", [0, 0, 3])
        b = self.fixed_view("b.json", [0, 0, -3])
        c = self.fixed_view("c.json", [0, 0, 3], iris=18)
        out = self.root / "refused"
        for shot, extra in [
            ("missing", []),
            ("shot-001", ["--subject", "missing"]),
            ("shot-001", ["--end", b]),
            ("shot-001", ["--end", c]),
        ]:
            self.cli(2, "reframe", self.root, a, "--shot", shot, "--out", out, *extra)
            self.assertFalse(out.exists())

    def test_irradiance_encoding_is_monotone(self):
        samples = np.geomspace(0.001, 60, 512)
        vals = np.column_stack([samples, samples, samples, np.linspace(0, 1, len(samples))])
        encoded = quantize(vals)
        recovered = (2 ** (encoded[:, 0].astype(float) / 25.5) - 1) / 16
        self.assertTrue((np.diff(recovered) >= 0).all())
        np.testing.assert_allclose(recovered, samples, atol=0.001, rtol=0.014)
        np.testing.assert_allclose(encoded[:, 3] / 255.0, vals[:, 3], atol=1 / 510)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_baked_receiver_slices_match_authoritative_lights(self):
        e = self.story["environment"]
        e["circuits"] = [dict(id="sign", objects=["glow"], keys=[dict(frame=4, level=0)])]
        e["panels"][0]["circuit"] = "sign"
        p = self.project()
        d, b = payload(p, rays=64)
        self.assertEqual(d["rays"], 64)
        self.assertTrue(all(len(item["lighting"]) == 2 for item in d["objects"]))
        self.assertTrue(
            any(
                np.frombuffer(b, "u1", item["vertices"] * 4, item["lighting"][0]).any()
                for item in d["objects"]
            )
        )
        again = payload(p, rays=64)[1]
        self.assertEqual(b, again)
