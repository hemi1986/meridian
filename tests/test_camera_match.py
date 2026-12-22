"""Paired camera replay on changed geometry, independent of set identity."""

import hashlib
import struct

import numpy as np
from test_engine import Sandbox

from meridian.io import checksum, read, write, write_json, write_yaml
from meridian.project import Project


class CameraMatch(Sandbox):
    def setUp(self):
        super().setUp()
        self.world = dict(
            version=1,
            seed=10,
            environment={"sun": (1, 0.2, 1)},
            objects=[dict(id="case", asset="kit.solid@1", params={"size": [0.5, 0.4, 0.7]})],
        )
        self.board = dict(
            version=1,
            id="walk",
            title="Camera test",
            sets={"deck": "deck.yaml"},
            shots=[
                dict(
                    shot="entry",
                    world="deck",
                    target="case",
                    mode="cross",
                    frames=12,
                    yaw=0,
                    pitch=0,
                    arc=0,
                    pitch_arc=0,
                    note="Look across the case",
                )
            ],
        )
        self.path = self.root / "board.yaml"
        self.out = self.root / "first"
        self.previous = self.out / "stage.json"
        self.run_stage(0, "--out", self.out)

    def run_stage(self, code, *args):
        write_yaml(self.path, self.board)
        write_yaml(self.root / "deck.yaml", self.world)
        return self.cli(code, "stage", self.path, *args)

    def test_change_surface_and_camera_suggestion_keep_the_two_actual_paths(self):
        previous = read(self.previous)
        self.world["objects"][0]["params"]["color"] = "adc2c7"
        self.board["shots"][0].update(yaw=16, pitch=11, iris_mm=14)
        # A standalone report carries enough information, no original meshes.
        report = self.root / "retake.json"
        write_json(report, previous)
        out = self.root / "again"
        result = self.run_stage(0, "--cameras-from", report, "--out", out)
        self.assertEqual(result["cameras_from_sha256"], checksum(report))
        now = read(out / "stage.json")
        self.assertEqual(now["cameras_from_sha256"], checksum(report))
        self.assertNotEqual(now["sets"]["deck"]["signature"], previous["sets"]["deck"]["signature"])
        p = Project(out / "sets/deck")
        source = Project(self.out / "sets/deck")
        for tall, tag in enumerate(("16x9", "9x16")):
            proofs = now["sets"]["deck"]["checks"][tag]["shots"]
            m = hashlib.sha256()
            for f in range(12):
                c = p.rig.camera(f, bool(tall))
                prior = source.rig.camera(f, bool(tall))
                self.assertEqual(vars(c).keys(), vars(prior).keys())
                for key in ("eye", "aim", "ahead", "up", "right", "fov", "focus", "aperture", "ev"):
                    np.testing.assert_array_equal(getattr(c, key), getattr(prior, key))
                m.update(
                    struct.pack("<16d", *c.eye, *c.aim, *c.ahead, *c.up, c.fov, c.focus, c.aperture, c.ev)
                )
            self.assertEqual(proofs[0]["camera_sha256"], m.hexdigest())
            self.assertEqual(
                now["shots"][0]["lenses"][tag]["move"], previous["shots"][0]["lenses"][tag]["move"]
            )
        self.assertIn(
            "physical set differs",
            self.run_stage(2, "--plan-only", "--match", report, "--cameras-from", report)["message"],
        )

    def test_read_only_replay_of_older_stage_verifies_original_scene(self):
        data = read(self.previous)
        for group in data["sets"]["deck"]["checks"].values():
            for record in group["shots"]:
                del record["camera_sha256"]
        write_json(self.previous, data)
        original = self.out / "sets/deck/studio/scene.yaml"
        sha = checksum(original)
        self.run_stage(0, "--plan-only", "--cameras-from", self.previous)
        self.assertEqual(sha, checksum(original))
        self.assertFalse((self.out / "sets/deck/.meridian").exists())
        stale = read(original)
        stale["title"] = "unknown"
        write_yaml(original, stale)
        self.assertIn(
            "changed since", self.run_stage(2, "--plan-only", "--cameras-from", self.previous)["message"]
        )

    def test_same_move_on_displaced_subject_is_not_the_same_camera(self):
        self.world["objects"][0].update(pos=[0.35, 0, 0])
        target = self.root / "moved"
        error = self.run_stage(2, "--cameras-from", self.previous, "--out", target)
        self.assertIn("deck/entry/16x9", error["message"])
        self.assertFalse(target.exists())

    def test_invalid_or_partial_old_report_never_disables_a_check(self):
        for kind in ("missing", "lens", "target", "path", "timing", "fps", "invalid"):
            metadata = read(self.previous)
            shot = metadata["shots"][0]
            key = metadata["sets"]["deck"]["checks"]["9x16"]["shots"][0]
            if kind == "missing":
                del key["camera_sha256"]
            if kind == "lens":
                del shot["lenses"]["9x16"]
            if kind == "target":
                shot["lenses"]["16x9"]["move"]["target"] = "gone"
            if kind == "path":
                key["camera_sha256"] = "0" * 64
            if kind == "timing":
                shot["film"] = [0, 5]
            if kind == "fps":
                metadata["fps"] += 1
            if kind == "invalid":
                metadata["sets"]["deck"]["checks"]["16x9"] = None
            path = self.root / f"{kind}.json"
            write_json(path, metadata)
            with self.subTest(kind=kind):
                self.run_stage(2, "--plan-only", "--cameras-from", path)

    def test_new_constraint_names_the_exact_occluder_without_reframing(self):
        self.board["shots"][0]["must_see"] = ["case"]
        # The asset's origin is inside the box. Its front wall blocks the ray.
        error = self.run_stage(3, "--plan-only", "--cameras-from", self.previous)
        self.assertEqual(error["blocked"], ["entry"])
        for fmt in ("landscape", "portrait"):
            result = error["report"][0][fmt]
            self.assertEqual(result["probed"], 1)
            failure = result["failure"]
            self.assertEqual(failure["reason"], "occluded")
            self.assertEqual(failure["blocker"], "case")
            self.assertEqual(failure["target"], "case")
            self.assertEqual(failure["frame"], 0)

    def test_design_receives_camera_plan_and_never_ignores_draft_flag(self):
        page = self.root / "film.md"
        write(
            page,
            "# Archiv\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Nah an der Schale auf der Werkbank. |\n",
        )
        first, second = self.root / "draftA", self.root / "draftB"
        self.cli(0, "design", page, "--out", first, "--preview-height", "0")
        report = first / "shoot/stage.json"
        self.cli(0, "design", page, "--out", second, "--cameras-from", report, "--preview-height", "0")
        self.assertEqual(read(second / "design.json")["cameras_from_sha256"], checksum(report))
        self.cli(2, "design", page, "--out", self.root / "skip", "--draft-only", "--cameras-from", report)
