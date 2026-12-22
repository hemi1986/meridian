"""Sequence planning, cut continuity and safe offline review."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np

from meridian.coreslopper import board_for
from meridian.coverage import Brief, Choice, best_path, coverage
from meridian.io import HOME, checksum, read, write_yaml
from meridian.project import Project
from meridian.screen import page_html, url


class Coverage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.scene = read(HOME / "fixtures/gauge.yaml")
        self.file = self.root / "studio/scene.yaml"
        self.cfg = self.root / "intent.yaml"
        self.brief = read(HOME / "fixtures/gauge-takes.yaml")
        for t in self.brief["takes"]:
            t["arc"] = 0
        write_yaml(self.file, self.scene)
        write_yaml(self.cfg, self.brief)

    def test_seekable_variants(self):
        before = checksum(self.file)
        a = coverage(self.root, self.cfg, self.root / "first")
        b = coverage(self.root, self.cfg, self.root / "second")
        self.assertEqual(a["source"], b["source"])
        self.assertEqual(checksum(self.file), before)
        self.assertEqual(checksum(a["bindings"]), checksum(b["bindings"]))
        self.assertEqual(checksum(a["report"]), checksum(b["report"]))
        self.assertEqual(a["frames"], 24)
        dest = self.root / "first"
        with self.assertRaisesRegex(ValueError, "new output"):
            coverage(self.root, self.cfg, dest)
        snap = read(dest / "snapshot.json")
        self.assertTrue(all(checksum(dest / name) == digest for name, digest in snap["files"].items()))
        self.assertEqual(
            Brief.model_validate(read(dest / "coverage.yaml")), Brief.model_validate(self.brief)
        )
        self.assertNotEqual(Project(dest).identity, Project(self.root).identity)
        self.assertTrue(all(s.portrait is not None for s in Project(dest).scene.shots))

    def test_portrait_overrides_only_reframe_the_tall_lens(self):
        baseline = coverage(self.root, self.cfg, self.root / "default")
        self.brief["takes"][0]["portrait"] = {"fov": 31, "bias": [0.01, 0.015, 0], "iris_mm": 12}
        write_yaml(self.cfg, self.brief)
        reframed = coverage(self.root, self.cfg, self.root / "changed")
        self.assertTrue(reframed["ok"])
        a = read(baseline["bindings"])["takes"][0]
        b = read(reframed["bindings"])["takes"][0]
        self.assertEqual(a["auto"], b["auto"])
        self.assertEqual(b["portrait"]["fov"], 31)
        self.assertEqual(b["portrait"]["iris_mm"], 12)
        self.assertEqual(b["portrait"]["bias"], [0.01, 0.015, 0])
        item = self.brief["takes"][0]
        item["must_see"] = ["hand"]
        item["safe_margin"] = 0.08
        item["portrait"].update(must_see=["hand", "glow"], safe_margin=0.05)
        shot = Brief.model_validate(self.brief).takes[0]
        self.assertEqual(shot.framing(True).safe_margin, 0.08)
        self.assertEqual(shot.framing(True).must_see, ["hand", "glow"])
        self.assertEqual(shot.framing(False).must_see, ["hand"])
        item["portrait"]["target"] = "glow"
        with self.assertRaises(ValueError):
            Brief.model_validate(self.brief)

    def test_board_without_camera(self):
        write_yaml(self.root / "storyboard.yaml", board_for(Project(self.root)))
        self.scene.pop("shots")
        write_yaml(self.file, self.scene)
        self.brief["source"] = "board"
        write_yaml(self.cfg, self.brief)
        a = coverage(self.root, self.cfg, self.root / "from-board")
        self.assertEqual(a["frames"], 24)
        self.assertFalse((self.root / "studio/direct.yaml").exists())
        write_yaml(self.root / "studio/direct.yaml", read(a["bindings"]))
        self.assertEqual(Project(self.root).identity, a["source"])

    def test_standalone_brief(self):
        self.scene.pop("shots")
        write_yaml(self.file, self.scene)
        self.brief["source"] = "brief"
        for t in self.brief["takes"]:
            t.update(frames=18, note="Choose an angle.")
        write_yaml(self.cfg, self.brief)
        a = coverage(self.root, self.cfg, self.root / "standalone")
        self.assertEqual(36, a["frames"])
        self.assertEqual(Project(self.root / "standalone").rig.spans["shot-001"], (0, 18))
        self.brief["source"] = "board"
        with self.assertRaises(ValueError):
            Brief.model_validate(self.brief)

    def test_failed_axis_is_not_published(self):
        self.brief["takes"][0]["left_of"] = ["hand", "housing"]
        self.brief["takes"][0].update(yaw=-57, pitch=0, mode="hold")
        write_yaml(self.cfg, self.brief)
        folder = self.root / "blocked"
        data = coverage(self.root, self.cfg, folder)
        self.assertFalse(data["ok"])
        self.assertIn("shot-001", data["blocked"])
        self.assertFalse(folder.exists())

    def test_global_selection(self):
        def option(v, q):
            return Choice({"score": q, "screen_mean": 0.27}, np.asarray(v), np.asarray(v))

        a = option([1, 0, 0], 0.9)
        b = option([0, 1, 0], 0.88)
        groups = [[(a, a)], [(a, a), (b, b)], [(a, a)]]
        self.assertEqual(best_path(groups, [{"head"}] * 3), [0, 1, 0])
        self.assertEqual(best_path(groups, [{"head"}, {"apart"}, {"head"}]), [0, 0, 0])

    def test_escape_and_paths(self):
        msg = "</script><script>window.pwn()</script>&"
        parsed = page_html({"films": [{"note": msg}]})
        self.assertNotIn(msg, parsed)
        data = re.search(r'<script type="application/json" id="data">(.*)</script>', parsed).group(1)
        self.assertEqual(json.loads(data)["films"][0]["note"], msg)
        self.assertNotIn(str(HOME), parsed)
        self.assertNotIn("/*DATA*/", parsed)
        (self.root / "#Licht & Ton.mp4").write_bytes(b"test")
        self.assertEqual(url(self.root, "#Licht & Ton.mp4"), "%23Licht%20%26%20Ton.mp4")
        with self.assertRaises(ValueError):
            url(self.root, "../other.mp4")
