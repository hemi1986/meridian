"""Anchor math, agent-facing schemas and the CoreSlopper footage contract."""

import tempfile
import unittest
from pathlib import Path

from meridian.coreslopper import Board, anchor, board_for, conform, frames_for
from meridian.director import suggest
from meridian.io import HOME, read, write_yaml
from meridian.project import Project
from meridian.quality import spatial


class Editor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = read(HOME / "fixtures/gauge.yaml")
        self.spec = self.root / "studio/scene.yaml"
        self.story = self.root / "storyboard.yaml"
        write_yaml(self.spec, self.source)
        self.p = Project(self.root)
        self.board = board_for(self.p)
        write_yaml(self.story, self.board)

    def test_anchors_and_rounding(self):
        timing = {
            "audio": {"duration": 4},
            "beats": [0, 0.5, 1],
            "downbeats": [0, 2],
            "sections": [{"id": "turn", "start": 1.1, "end": 3.95}],
            "lines": [{"id": "one", "start": 1.2, "end": 2, "words": [{"start": 1.4, "end": 1.6}]}],
        }

        def at(mode, **opts):
            return anchor(dict(type=mode, **opts), timing)

        self.assertAlmostEqual(at("word", line="one", index=0, edge="end", offset=-0.1), 1.5)
        self.assertEqual(at("beat", index=1), 0.5)
        self.assertEqual(at("downbeat", index=1), 2)
        self.assertEqual(at("section", id="turn", edge="end", offset=0.07), 4)
        self.assertEqual(at("time", seconds=-0.035), 0)
        self.assertEqual(at("line", id="one"), 1.2)
        self.assertEqual(
            anchor(dict(type="line", id="one", edge="cue"), timing, {"one": {"held": True, "cue": 0.3}}),
            1.5,
        )
        for spec in [
            dict(type="beat", index=4),
            dict(type="word", line="absent", index=0),
            dict(type="time", seconds=4.051),
            dict(type="line", id="one", edge="cue"),
        ]:
            with self.assertRaises(ValueError):
                anchor(spec, timing)
        shot = dict(
            id="cut", start=dict(type="time", seconds=0.5 / 24), end=dict(type="time", seconds=2.5 / 24)
        )
        self.assertEqual(frames_for(shot, None, 24), (1, 3))
        shot["end"] = shot["start"]
        with self.assertRaises(ValueError):
            frames_for(shot, None, 24)

    def test_layers_and_provenance_targets(self):
        first = self.board["shots"][0]
        first["source"] = "mixed"
        first["layers"] = [
            {"type": "footage", "zIndex": 0, "asset": first.pop("asset")},
            {"type": "motion", "zIndex": 1, "component": "Grid"},
        ]
        self.source["shots"][0]["layer"] = 0
        write_yaml(self.story, self.board)
        write_yaml(self.spec, self.source)
        a = Project(self.root)
        board = Board(self.root, 24)
        self.assertEqual(len(board.plan(a.scene)), 2)
        self.assertEqual(suggest(a, board)["slots"][0]["layer"], 0)
        with self.assertRaises(ValueError):
            board.plan(self.p.scene)
        with self.assertRaises(ValueError):
            Board(self.root, 25).plan(a.scene)
        for bad in [
            "../bad.mp4",
            "assets/footage/bad.wav",
            "assets/footage/a/b.mp4",
            self.board["shots"][1]["asset"],
        ]:
            first["layers"][0]["asset"] = bad
            write_yaml(self.story, self.board)
            with self.assertRaises(ValueError):
                Board(self.root, 24).plan(a.scene)

    def test_anchor_aware_retiming(self):
        self.board["shots"][0]["end"]["seconds"] = 0.75
        self.board["shots"][1]["start"]["seconds"] = 0.75
        self.source["objects"][2]["motion"] = {
            "type": "path",
            "keys": [
                {"frame": 0, "pos": [0.0, 0.0, 0.0]},
                {"frame": 14, "pos": [0.08, 0.0, 0.0]},
                {"frame": 23, "pos": [0.08, 0.1, 0.0]},
            ],
        }
        write_yaml(self.spec, self.source)
        write_yaml(self.story, self.board)
        takes = [dict(shot=row["id"], lens=row["id"]) for row in self.board["shots"]]
        f = self.root / "studio/direct.yaml"
        write_yaml(f, dict(version=1, takes=takes, timing="stretch"))
        a = Project(self.root)
        self.assertEqual(a.rig.spans["shot-001"], (0, 18))
        self.assertEqual(a.scene.objects[2].motion.keys[1].frame, 18)
        write_yaml(f, dict(version=1, takes=takes, timing="absolute"))
        self.assertEqual(Project(self.root).scene.objects[2].motion.keys[1].frame, 14)
        takes.reverse()
        write_yaml(f, dict(version=1, takes=takes))
        with self.assertRaisesRegex(ValueError, "storyboard order"):
            Project(self.root)

    def test_no_lenses_needed_in_layout(self):
        self.source.pop("shots")
        write_yaml(self.spec, self.source)
        takes = [
            dict(shot=row["id"], auto=dict(target="housing", radius=1.5, mode="cross"))
            for row in self.board["shots"]
        ]
        write_yaml(self.root / "studio/direct.yaml", dict(version=1, timing="absolute", takes=takes))
        q = Project(self.root)
        self.assertEqual(q.scene.length, 24)
        self.assertTrue(all(shot.portrait for shot in q.scene.shots))
        self.assertEqual(q.scene.shots[0].note, self.board["shots"][0]["description"])

    def test_plate_contracts(self):
        board = board_for(self.p, plates=True, vertical=True)
        write_yaml(self.story, board)
        b = Board(self.root, 24)
        self.assertEqual(len(suggest(None, b)["slots"]), 2)
        self.assertTrue(b.plan(self.p.scene, portrait=True)[0]["asset"].endswith("-9x16.mp4"))
        self.assertFalse(b.plan(self.p.scene)[0]["asset"].endswith("-9x16.mp4"))
        board["shots"][0]["motion"]["local"]["portrait"] = board["shots"][0]["motion"]["local"]["clip"]
        write_yaml(self.story, board)
        with self.assertRaisesRegex(ValueError, "separate"):
            Board(self.root, 24).plan(self.p.scene)

    def test_official_schemas(self):
        root = HOME / "projects/orbital"
        for name in ["timing", "storyboard", "references", "project"]:
            conform(read(root / (name + (".json" if name == "timing" else ".yaml"))), name)
        with self.assertRaises(ValueError):
            Board(root, 30)
        p = Project(root, self.root / "cache")
        data = Board(root).plan(p.scene, (1920, 1080))
        self.assertEqual(data[3]["frames"], 144)
        with self.assertRaisesRegex(ValueError, "size mismatch"):
            Board(root).plan(p.scene, (1280, 720))
        bad = board_for(self.p)
        bad["shots"][0]["id"] = "wrong"
        with self.assertRaises(ValueError):
            conform(bad, "storyboard")

    def test_bad_camera_fails_qa(self):
        self.assertTrue(spatial(self.p, proximity=False)["ok"])
        key = dict(eye=[0, 0, 3], aim=[0, 0, 6], fov=45)
        shot = self.source["shots"][0]
        shot.pop("auto")
        shot["subject"] = "housing"
        shot["camera"] = dict(keys=[dict(t=v, **key) for v in [0, 1]])
        write_yaml(self.spec, self.source)
        qa = spatial(Project(self.root), proximity=False)
        self.assertFalse(qa["ok"])
        self.assertIn("never projects", qa["errors"][0])
