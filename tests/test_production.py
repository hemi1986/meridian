"""A producer can intercut worlds with different local clocks and render each required image once."""

import os
import tempfile
import unittest
from pathlib import Path

from meridian.coreslopper import Board
from meridian.delivery import measure
from meridian.io import HOME, checksum, read, write_yaml
from meridian.production import Edit, Production, produce
from meridian.project import Project
from meridian.proof import review
from meridian.render import Profile
from tools.compare_edits import raw


class Producing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        source = read(HOME / "fixtures/gauge.yaml")
        write_yaml(self.root / "first.yaml", source)
        source["objects"][0]["params"]["color"] = "016388"
        write_yaml(self.root / "second.yaml", source)
        self.spec = dict(
            version=1,
            id="test-reel",
            title="Two rooms",
            portrait=True,
            coreslopper=True,
            sets={"a": dict(project="first.yaml"), "b": dict(project="second.yaml")},
            edit=[
                dict(world="a", shot="shot-002"),
                dict(world="b", shot="shot-001"),
                dict(world="a", shot="shot-002"),
            ],
        )
        self.file = self.root / "film.yaml"
        self.out = self.root / "edit"
        write_yaml(self.file, self.spec)
        self.profile = Profile(144, 1, 64, 1024, hdr=True)

    def test_edit_maps_local_clocks(self):
        cfg = Production.model_validate(self.spec)
        shelf = {k: Project(self.root / v.project) for k, v in cfg.sets.items()}
        edit = Edit(cfg, shelf, self.root / ".work")
        self.assertEqual(edit.scene.length, 34)
        for k, pos in (
            (0, ("a", 14)),
            (9, ("a", 23)),
            (10, ("b", 0)),
            (23, ("b", 13)),
            (24, ("a", 14)),
            (33, ("a", 23)),
        ):
            self.assertEqual(edit.locate(k), pos)
        job = edit.render_job(self.profile)
        self.assertEqual(job.file(24), job.file(0))
        self.assertNotEqual(job.file(10), job.file(0))
        self.assertEqual(job.file(10).stem, "000000")
        with self.assertRaises(ValueError):
            edit.locate(34)
        with self.assertRaises(ValueError):
            edit.locate(-1)

    def test_set_and_timing_guards(self):
        with self.assertRaises(ValueError):
            Production.model_validate(dict(self.spec, edit=[]))
        with self.assertRaises(ValueError):
            Production.model_validate(dict(self.spec, edit=self.spec["edit"][:1]))
        self.spec["sets"]["b"]["project"] = "../outside.yaml"
        write_yaml(self.file, self.spec)
        with self.assertRaisesRegex(ValueError, "relative"):
            produce(self.file, None, self.profile, plan_only=True)
        self.spec["sets"]["b"]["project"] = "second.yaml"
        write_yaml(self.file, self.spec)
        value = read(self.root / "second.yaml")
        value["fps"] = 25
        write_yaml(self.root / "second.yaml", value)
        with self.assertRaisesRegex(ValueError, "frame rate"):
            produce(self.file, self.out, self.profile)
        self.assertFalse(self.out.exists())

    def test_intentions_from_receipt(self):
        self.spec["sets"]["b"]["coverage"] = "choose.yaml"
        write_yaml(self.file, self.spec)
        brief = read(HOME / "fixtures/gauge-takes.yaml")
        for t in brief["takes"]:
            t["arc"] = 0
        write_yaml(self.root / "choose.yaml", brief)
        report = produce(self.file, None, self.profile, plan_only=True)
        self.assertEqual(report["plan"]["edit"]["length"], 34)
        self.assertFalse(report["complete"])
        self.assertTrue(report["checks"]["9x16"]["a"]["ok"])
        self.assertFalse(self.out.exists())

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "requires real OpenGL and FFmpeg")
    def test_real_intercut_and_resume(self):
        a = produce(self.file, self.out, self.profile, strict=True)
        self.assertEqual(a["renders"]["16x9"]["a"]["created"], 10)
        self.assertEqual(a["renders"]["16x9"]["b"]["created"], 14)
        self.assertTrue(a["player"].is_file())
        project = self.out / "CoreSlopper/projects/test-reel"
        self.assertEqual(Board(project).span("shot-003"), (24, 34))
        for view in ["16x9", "9x16"]:
            d = self.out / view
            self.assertEqual(checksum(d / "clips/shot-001.mp4"), checksum(d / "clips/shot-003.mp4"))
            decoded = raw(d / "test-reel.mp4")
            self.assertEqual(len(decoded), 34)
            self.assertTrue((decoded[:10] == decoded[24:]).all())
            self.assertFalse((decoded[:10] == decoded[10:20]).all())
        self.assertEqual(measure(self.out / "16x9/test-reel-hdr.mp4")["frames"], 34)
        contract = self.root / "proof.yaml"
        receipt = self.out / "production.json"
        write_yaml(
            contract,
            dict(
                version=1,
                fps=read(receipt)["edit"]["fps"],
                frames=34,
                checks=[
                    dict(id="visible", kind="picture", metric="contrast", start=0, stop=34, minimum=0.001)
                ],
            ),
        )
        proof = review(self.file, contract, edit=True, movie=receipt)
        self.assertTrue(proof["verified"])
        self.assertEqual(proof["inputs"]["movie"], checksum(self.out / "16x9/test-reel.mp4"))
        changed = dict(self.spec, title="Unexpected edit")
        write_yaml(self.file, changed)
        with self.assertRaisesRegex(ValueError, "match this edit"):
            review(self.file, contract, edit=True, movie=receipt)
        write_yaml(self.file, self.spec)
        b = produce(self.file, self.out, self.profile, strict=True)
        self.assertTrue(b["reused"])
        self.assertEqual(a["key"], b["key"])
        a["player"].write_text("Edited", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "modified"):
            produce(self.file, self.out, self.profile, strict=True)
        self.assertEqual(a["player"].read_text("utf-8"), "Edited")
        (self.out / "16x9/test-reel.mp4").write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "missing or modified"):
            review(self.file, contract, edit=True, movie=receipt)
