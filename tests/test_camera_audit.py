"""Exposure-accurate comparisons of camera poses before rendering."""

import copy
import hashlib
from unittest.mock import patch

from test_engine import Sandbox

from meridian.io import read, write_json, write_yaml
from meridian.project import Project
from meridian.quality import camera_bytes


class ExposureAudit(Sandbox):
    def setUp(self):
        super().setUp()
        self.a = self.root / "a"
        self.b = self.root / "b"
        self.lens = dict(keys=[dict(t=t, eye=[0, 0, 4], aim=[0, 0, 0], fov=46) for t in (0, 0.5, 1)])
        self.story["shots"] = [
            dict(
                id="detail",
                frames=2,
                note="Look across the dial",
                camera=self.lens,
                portrait=copy.deepcopy(self.lens),
            )
        ]
        self.put(self.a)

    def put(self, where):
        write_yaml(where / "studio/scene.yaml", self.story)

    def check(self, code, *args):
        return self.cli(code, "camera-check", self.a, self.b, *args)

    def test_only_the_fractional_poses_differ(self):
        self.lens["keys"][1]["eye"][0] = 0.5
        self.put(self.b)
        with patch.object(Project, "compile", side_effect=AssertionError("CPU only")):
            self.check(0)
            self.check(0, "--samples", 4, "--shutter", 0)
            self.check(0, "--samples", 4, "--shutter", 180, "--format", "9x16")
            report = self.check(3, "--samples", 4, "--shutter", 180)
        self.assertEqual((report["frame_checks"], report["sample_checks"]), (4, 16))
        self.assertEqual((report["frames_different"], report["samples_different"]), (0, 8))
        first = report["first_difference"]
        self.assertEqual((first["format"], first["film_frame"], first["sample"]), ("16x9", 0, 1))
        self.assertEqual(first["local_time"], 0.0625)
        self.assertGreater(first["delta"]["eye_m"], 0.0)
        self.assertIn("focus_m", first["delta"])
        self.assertTrue(report["tracks"][1]["same"])
        a, b = [report["tracks"][0][k] for k in ("original", "revised")]
        self.assertEqual(a["camera_sha256"], b["camera_sha256"])
        self.assertNotEqual(a["samples_sha256"], b["samples_sha256"])

    def test_cut_boundaries_are_shifted_as_in_film(self):
        self.lens["keys"][1]["ev"] = 0.5
        second = copy.deepcopy(self.story["shots"][0])
        second["id"] = "reverse"
        second["frames"] = 3
        self.story["shots"].append(second)
        self.put(self.a)
        self.put(self.b)
        rig = Project(self.a).rig
        # Independent sample times for a half-frame shutter and two strata.
        result = self.check(0, "--samples", 2, "--shutter", 180, "--format", "16x9")
        self.assertEqual(result["sample_checks"], 10)
        for i, times in enumerate(
            ((0.125, 0.375, 0.625, 0.875), (2.125, 2.375, 2.875, 3.125, 3.625, 3.875))
        ):
            digest = hashlib.sha256()
            for t in times:
                digest.update(camera_bytes(rig.camera(t)))
            self.assertEqual(result["tracks"][i]["original"]["samples_sha256"], digest.hexdigest())

    def test_portrait_iris_focus_exposure_and_field_of_view(self):
        portrait = self.story["shots"][0]["portrait"]
        portrait.update(iris_mm=12)
        for k in portrait["keys"]:
            k.update(focus_m=5, fov=50, ev=-1)
        self.put(self.b)
        self.check(0, "--format", "16x9")
        row = self.check(3)["first_difference"]
        self.assertEqual(row["format"], "9x16")
        self.assertIsNone(row["sample"])
        self.assertEqual(row["delta"], dict(aperture_radius_m=0.006, focus_m=1, fov_deg=4, ev=1))
        del self.story["shots"][0]["portrait"]
        self.put(self.b)
        self.check(0, "--format", "16x9")
        self.assertIn("missing 9x16", self.check(2)["message"])

    def test_inputs_and_timing(self):
        self.put(self.b)
        for arg, value in (("--samples", 0), ("--samples", 257), ("--shutter", 361), ("--shutter", "nan")):
            self.check(2, arg, value)
        self.story["fps"] = 20
        self.put(self.b)
        self.check(2)
        self.story["fps"] = 24
        self.story["shots"][0]["frames"] = 3
        self.put(self.b)
        self.check(2)

    def test_repeated_takes_in_an_edit(self):
        self.put(self.b)

        def plan(folder):
            p = self.root / (folder + ".yaml")
            write_yaml(
                p,
                dict(
                    version=1,
                    id="reel",
                    title="Review",
                    sets={"hall": dict(project=folder)},
                    edit=[dict(world="hall", shot="detail")] * 2,
                ),
            )
            return p

        r = self.cli(0, "camera-check", plan("a"), plan("b"), "--format", "16x9", "--samples", 5)
        self.assertEqual(r["tracks"][1]["film"], [2, 4])
        self.assertEqual(r["tracks"][1]["local"], [0, 2])
        self.assertEqual(r["frames"], 4)
        self.assertEqual(r["sample_checks"], 20)

    def test_stage_replays_source_and_rejects_stale_records(self):
        write_yaml(
            self.root / "world.yaml",
            dict(
                version=1,
                seed=5,
                environment={"sun": [1, 0.2, 1]},
                objects=[dict(id="case", asset="kit.solid@1", params={"size": [0.5, 0.4, 0.7]})],
            ),
        )
        write_yaml(
            self.root / "board.yaml",
            dict(
                version=1,
                id="walk",
                title="Test",
                sets={"hall": "world.yaml"},
                shots=[
                    dict(
                        shot="detail",
                        world="hall",
                        target="case",
                        mode="cross",
                        frames=12,
                        yaw=0,
                        pitch=0,
                        arc=0,
                        pitch_arc=0,
                        note="A measured box",
                    )
                ],
            ),
        )
        out = self.root / "stage"
        self.cli(0, "stage", self.root / "board.yaml", "--out", out)
        doc = read(out / "stage.json")
        r = self.cli(0, "camera-check", out, out / "production.yaml", "--samples", 3)
        check = doc["sets"]["hall"]["checks"]["16x9"]["shots"][0]
        self.assertEqual(r["tracks"][0]["original"]["camera_sha256"], check["camera_sha256"])
        bad = out / "old.json"

        def rejected():
            write_json(bad, doc)
            self.cli(2, "camera-check", out, bad)

        check["camera_sha256"] = "0" * 64
        rejected()
        del check["camera_sha256"]
        rejected()
        del doc["sets"]["hall"]["checks"]["9x16"]["shots"][0]["camera_sha256"]
        write_json(bad, doc)
        self.cli(0, "camera-check", out, bad)
        doc["shots"][0]["film"] = [1, 13]
        rejected()
        doc["shots"][0]["film"] = [0, 12]
        doc["sets"]["hall"]["source"] = "0" * 64
        rejected()
        doc["shots"][0]["world"] = "../world"
        rejected()
