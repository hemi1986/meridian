"""Identify the actual picked surface and authored binding on rigid sets."""

import json
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox

from meridian import surfaces
from meridian.generators import finishes as ft
from meridian.generators import hardware as hw
from meridian.io import checksum, read, write_yaml
from meridian.project import Project
from meridian.tour import payload
from meridian.workspace import freeze_props


class SurfacePicking(Sandbox):
    def fixture(self):
        self.story["objects"] = [
            dict(id="housing", asset="kit.punch@1", params=dict(holes=[[0, 0, 0.24, 0.14, 0.016]])),
            dict(
                id="panel",
                asset="kit.solid@1",
                attach="housing:back",
                pos=[0, 0, -0.038],
                params=dict(surface="enamel", size=[0.4, 0.455, 0.027]),
                edge_mm=1.6,
                finish_map={"enamel": "lacquer"},
            ),
        ]
        self.story["shots"] = self.story["shots"][:1]
        self.story["shots"][0]["auto"].update(mode="hold", yaw=0, pitch=0, radius=0.4)
        return self.project()

    def test_substrate_through_a_real_hole_both_formats(self):
        p = self.fixture()
        for tall, w, h in ((False, 1920, 1080), (True, 1080, 1920)):
            with self.subTest(portrait=tall):
                c = p.rig.camera(5, tall)
                u, v, _ = c.project(np.array([0.146, 0, 0.0465]), w / h)
                pts = [[w // 2, h // 2], [int(u * w), int(v * h)], [1, 1]]
                with patch("meridian.light.context", side_effect=AssertionError("unexpected context")):
                    page = surfaces.query(p, 5, tall, 1080, pts)
                self.assertEqual(page["size"], [w, h])
                inside, lid, empty = page["samples"]
                self.assertEqual(inside["object"], "panel")
                self.assertEqual(inside["material"], "lacquer")
                self.assertEqual(inside["finish_slot"], "enamel")
                self.assertEqual(lid["object"], "housing")
                self.assertEqual(lid["material"], "porcelain")
                self.assertIsNone(empty["object"])
                for pick in (inside, lid):
                    n = pick["object"]
                    geo = p.nodes[n]
                    self.assertEqual(geo.v[geo.f[pick["triangle"], 0], 11], pick["material_id"])
                    self.assertAlmostEqual(np.linalg.norm(pick["normal_world"]), 1)
                    self.assertLess(float(c.ahead @ pick["normal_world"]), 0)
                    xyz = pick["world_xyz_m"]
                    image = c.project(xyz, w / h)
                    np.testing.assert_allclose(
                        np.array(image[:2]) * [w, h], np.array(pick["pixel"]) + 0.5, atol=0.0003
                    )
                    self.assertAlmostEqual(np.linalg.norm(xyz - c.eye), pick["distance_m"], places=5)
                    m = p.rig.matrices(5)[n]
                    np.testing.assert_allclose(m[:3, :3] @ pick["local_xyz_m"] + m[:3, 3], xyz, atol=1.0e-7)

    def test_cli_batch_and_errors_preserve_plain_inspect(self):
        self.fixture()
        cmd = ("inspect", self.root, "--frame", 3)
        usual = self.cli(0, *cmd)
        self.assertNotIn("surfaces", usual)
        batch = self.cli(0, *cmd, "--pixel", 960, 540, "--pixel", 0, 0)
        data = batch.pop("surfaces")
        self.assertEqual(usual, batch)
        self.assertEqual(data["samples"][0]["asset"], "kit.solid@1")
        self.assertIsNone(data["samples"][1]["object"])
        for args in [
            ("--height", 720),
            ("--pixel", -1, 0),
            ("--pixel", 1920, 0),
            ("--pixel", 1, 720, "--height", 720),
            ("--pixel", 1, 1, "--height", 721),
        ]:
            self.cli(2, *cmd, *args)

    def test_probe_binds_a_frozen_surface_using_its_new_slot(self):
        p = self.fixture()
        target = self.root / "portable"
        freeze_props(p, target)
        doc = target / "studio/scene.yaml"
        source = read(doc)
        obj = next(o for o in source["objects"] if o["id"] == "panel")
        obj["finish_map"] = {"lacquer": "tinplate"}
        write_yaml(doc, source)
        picked = surfaces.query(Project(target), 0, False, 1080, [[960, 540]])["samples"][0]
        self.assertEqual(picked["asset"], "library.prop@1")
        self.assertEqual(picked["material"], "tinplate")
        self.assertEqual(picked["finish_slot"], "lacquer")

    def test_world_hit_follows_same_material_when_an_object_moves(self):
        p = self.project()
        for frame in (1, 9, 16):
            c = p.rig.camera(frame)
            eye = p.rig.matrices(frame)["hand"] @ np.array([0.372, 0, 0.045, 1])
            u, v, _ = c.project(eye[:3], 16 / 9)
            x, y = int(u * 1920), int(v * 1080)
            hit = surfaces.query(p, frame, False, 1080, [[x, y]])["samples"][0]
            self.assertEqual(hit["object"], "hand")
            self.assertEqual(hit["material_id"], hw.PAINT)
            np.testing.assert_allclose(hit["local_xyz_m"], [0.372, 0, 0.045], atol=0.004)

    def test_map_matches_independent_rays_and_never_overwrites(self):
        p = self.fixture()
        for tall, w, h in ((False, 256, 144), (True, 144, 256)):
            opt = ("--portrait",) if tall else ()
            path = self.root / f"{w}.npz"
            cmd = ("inspect", self.root, "--frame", 5, "--height", 144, "--surface-map", path, *opt)
            with patch("meridian.light.context", side_effect=AssertionError("unexpected context")):
                record = self.cli(0, *cmd, "--pixel", w // 2, h // 2)
            result = record["surface_map"]
            self.assertEqual(result["sha256"], checksum(path))
            self.assertEqual(result["geometry"], p.geometry)
            self.cli(2, *cmd)
            self.assertEqual(result["sha256"], checksum(path))
            with np.load(path, allow_pickle=False) as data:
                m = json.loads(data["metadata"].item())
                self.assertEqual(m, {k: v for k, v in result.items() if k not in ("path", "sha256")})
                o, a, s = [data[k] for k in ("object_id", "material_id", "finish_slot")]
            self.assertEqual(o.shape, (h, w))
            self.assertEqual(m["materials"][str(a[h // 2, w // 2])], "lacquer")
            self.assertTrue(np.all(s[o == 0] == 255))
            self.assertEqual(m["slots"][str(s[h // 2, w // 2])], "enamel")
            self.assertEqual(record["surfaces"]["samples"][0]["finish_slot"], "enamel")
            pts = np.random.default_rng(42).integers([0, 0], [w, h], (256, 2)).tolist()
            for hit in surfaces.query(p, 5, tall, 144, pts)["samples"]:
                x, y = hit["pixel"]
                if not o[y, x]:
                    self.assertIsNone(hit["object"])
                    continue
                self.assertEqual(hit["object"], m["objects"][str(o[y, x])]["object"])
                self.assertEqual(hit["material_id"], a[y, x])
                self.assertEqual(hit["finish_slot"], m["slots"].get(str(s[y, x])))
        bad = self.root / "invalid.zip"
        self.cli(2, "inspect", self.root, "--frame", 5, "--surface-map", bad)
        self.assertFalse(bad.exists())

    def test_map_clips_faces_across_eye_ignoring_type_and_print(self):
        from meridian.materialmap import _draw

        # The big face behind the labels has one corner behind the camera.
        # Its homogeneous coordinates cover the centre even after clipping.
        v = np.asarray([[-12.0, -8.0, 1.0], [22.0, -8.0, 1.0], [-5.0, 16.0, -1.0]])
        f = np.array([[0, 1, 2]], dtype=np.int32)
        d = np.zeros((10, 10))
        o = np.zeros((10, 10), dtype=np.uint32)
        for k in (hw.INK, hw.LABEL):
            _draw(v, f, np.full(3, 65536 + k, dtype=np.uint32), d, o)
            self.assertFalse(o.any())
        _draw(v, f, np.full(3, 65536 + hw.STEEL, dtype=np.uint32), d, o)
        self.assertEqual(o[5, 5], 65536 + hw.STEEL)
        saved = o.copy()
        _draw(v * 2, f, np.full(3, 65536 + hw.NEON, dtype=np.uint32), d, o)
        np.testing.assert_array_equal(saved, o)
        _draw(v * 0.5, f, np.full(3, 65536 + hw.NEON, dtype=np.uint32), d, o)
        self.assertEqual(o[5, 5], 65536 + hw.NEON)

    def test_tour_identifies_effective_slots_without_paths(self):
        p = self.fixture()
        doc, _ = payload(p)
        self.assertEqual(doc["materials"], {str(ft.PORCELAIN): "porcelain", str(ft.LACQUER): "lacquer"})
        for obj in doc["objects"]:
            self.assertEqual(obj["asset"], p.rig.ids[obj["id"]].asset)
        for k in range(ft.START + len(ft.DIFFUSE)):
            self.assertFalse(surfaces.label(k).startswith("material["))
        self.assertEqual(surfaces.label(32), "glTF[0]")
        self.assertNotIn(hw.NEON, surfaces.SLOTS)
        self.assertEqual(surfaces.label(hw.NEON), "neon")
        self.assertEqual(surfaces.label(ft.SEALER), "sealer")
        self.assertEqual(surfaces.label(ft.HEMP), "hemp")
        self.assertEqual(surfaces.label(ft.SPUN), "spun_hemp")
