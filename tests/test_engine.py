"""CPU contract tests. No network, UI or mutable shared project state."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from meridian.cli import main
from meridian.delivery import RenderJob, frame_list, review_frames
from meridian.director import Move, compose, map_frame
from meridian.io import HOME, dumps, local, read, write, write_yaml
from meridian.motion import Rig
from meridian.project import Project
from meridian.render import Profile
from meridian.spec import Reference, Scene
from meridian.workspace import create, freeze, skills

DEMO = HOME / "fixtures/gauge.yaml"


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.file = self.root / "studio/scene.yaml"
        self.story = read(DEMO)

    def project(self):
        write_yaml(self.file, self.story)
        return Project(self.root)

    def cli(self, why, *args):
        buf = io.StringIO()
        with patch.dict(os.environ, {"MERIDIAN_DEBUG": ""}), contextlib.redirect_stdout(buf):
            code = main([str(a) for a in args] + ["--json"])
        self.assertEqual(len(buf.getvalue().splitlines()), 1)
        result = json.loads(buf.getvalue())
        self.assertEqual(code, why, result)
        self.assertEqual(result["ok"], why == 0)
        return result


class Contracts(Sandbox):
    def test_bad_yaml_and_paths(self):
        for text in ["x: 2\nx: 2", "v: &q [1]\nw: *q", "34: no"]:
            write(self.file, text)
            with self.assertRaises(ValueError):
                read(self.file)
        write(self.file, "date: 2042-06-03\nword: no\ntruth: true\n")
        self.assertEqual(read(self.file), {"date": "2042-06-03", "word": "no", "truth": True})
        for name in ["../out", str(self.root / "sub"), "a/../b"]:
            with self.assertRaises(ValueError):
                local(self.root, name)

    def test_typed_inputs(self):
        self.project()
        self.story["shots"][0]["frames"] = 1.5
        with self.assertRaises(ValueError):
            self.project()
        self.story = read(DEMO)
        self.story["objects"][1]["asset"] = "download.this@2"
        with self.assertRaises(ValueError):
            self.project()
        self.story = read(DEMO)
        self.story["objects"][1]["params"]["typo"] = True
        with self.assertRaises(ValueError):
            self.project()
        self.story = read(DEMO)
        self.story["objects"][2]["id"] = "housing"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.project()

    def test_mount_dependencies(self):
        for parent in ["hand", "housing:bad", "unknown"]:
            self.story["objects"][0]["attach"] = parent
            with self.assertRaises(ValueError):
                self.project()
        self.story = read(DEMO)
        self.story["objects"][1]["attach"] = "hand"
        p = self.project()
        self.assertFalse(p.rig.static["glow"])
        self.assertNotEqual(p.rig.order[1].id, "glow")
        mat = p.rig.matrices(8)
        np.testing.assert_allclose(mat["glow"][:3, :3], mat["hand"][:3, :3])

    def test_profiles_and_frame_intervals(self):
        p = self.project()
        self.assertEqual(frame_list(p, "0:19:2,18,22", "shot-002"), [14, 16, 18, 22])
        self.assertEqual(frame_list(p, ":4,1,1"), [0, 1, 2, 3])
        self.assertEqual(frame_list(p, "0,13,14,23"), [0, 13, 14, 23])
        for arg in ["-1", "24", "10:3", "1:2:0", "2:25", "1:2:3:4"]:
            with self.assertRaises(ValueError):
                frame_list(p, arg)
        for arg in ["bad", "shot-002,shot-002"]:
            with self.assertRaises(ValueError):
                frame_list(p, None, arg)
        self.assertEqual(p.rig.shot(13.99), "shot-001")
        self.assertEqual(p.rig.shot(14), "shot-002")
        self.assertEqual(Profile(2160, portrait=True).size, (2160, 3840))
        for args in [
            dict(height=145),
            dict(samples=0),
            dict(rays=70),
            dict(shutter=361),
            dict(gi="madeup"),
        ]:
            with self.assertRaises(ValueError):
                Profile(**args)

    def test_exported_cli_schema_and_json_errors(self):
        self.project()
        self.assertEqual(self.cli(0, "validate", self.root)["length"], 24)
        self.assertIn("schema", self.cli(0, "schema", "story"))
        self.assertIn("kit.solid@1", self.cli(0, "catalog")["assets"])
        self.assertIn("shot", self.cli(0, "inspect", self.root, "--frame", 14)["camera"])
        self.cli(2, "inspect", self.root, "--frame", 24)
        self.cli(2, "frame", self.root, "--frame", 0, "--out", "bad.mp4")
        self.cli(2, "validate", self.root, "--typo")
        self.story["unexpected"] = True
        write_yaml(self.file, self.story)
        self.assertIn("issues", self.cli(2, "validate", self.root))

    def test_study_and_provenance(self):
        raw = dict(role="geometry", origin="cloud-model", credit="artist", use="Learn silhouette")
        with self.assertRaises(ValueError):
            Reference(**raw)
        Reference(**raw, prompt="three views", model="concept-run", seed=0)
        for role in ["mesh", "texture"]:
            with self.assertRaises(ValueError):
                Reference(role=role, origin="real", use="Surface color", credit="author", sha256="a" * 64)
        src = self.root / "guide.png"
        Image.new("RGB", (84, 82), "#887766").save(src)
        self.cli(
            0,
            "ref-add",
            self.root,
            src,
            "--role",
            "material",
            "--origin",
            "authored",
            "--use",
            "Surface roughness",
            "--credit",
            "example tests",
            "--bind",
        )
        p = self.project()
        self.assertEqual(len(p.refs), 1)
        key = next(iter(p.refs))
        self.story["objects"][0]["refs"] = [key]
        p = self.project()
        media = local(self.root, p.refs[key]["file"])
        self.assertNotEqual(media, src)
        self.assertEqual(src.read_bytes(), media.read_bytes())
        Image.new("RGB", (84, 82), "#ffffff").save(media)
        with self.assertRaisesRegex(ValueError, "SHA|digest|changed|hash|mismatch"):
            Project(self.root)

    def test_study_only_link(self):
        self.cli(
            0,
            "ref-add",
            self.root,
            "--url",
            "https://example.org/study",
            "--role",
            "lighting",
            "--origin",
            "real",
            "--use",
            "Observe shadows",
            "--credit",
            "test",
            "--bind",
        )
        p = self.project()
        self.assertEqual(next(iter(p.refs.values()))["status"], "link-only")
        self.cli(
            2,
            "ref-add",
            self.root,
            "--url",
            "file:///c:/path",
            "--role",
            "lighting",
            "--origin",
            "real",
            "--use",
            "Observe shadows",
            "--credit",
            "test",
            "--bind",
        )

    def test_skills_have_no_side_effects(self):
        dest = self.root / "project/.agents/skills"
        skills(dest)
        files = list(dest.glob("*/SKILL.md"))
        names = {p.parent.name for p in files}
        self.assertIn("studio-coreslopper", names)
        self.assertIn("studio-character-reference", names)
        for f in files:
            text = f.read_text("utf-8")
            self.assertNotIn("<!--STUDIO_ROOT-->", text)
            self.assertIn(f.parent.name, text)
            self.assertIn("description:", text)
        skills(dest)
        write(files[0], "preserve")
        with self.assertRaises(ValueError):
            skills(dest)
        self.assertEqual(files[0].read_text().strip(), "preserve")

    def test_clone_template_and_freeze(self):
        folder = self.root / "new-room"
        create(folder, "bandmaschine")
        with self.assertRaises(ValueError):
            create(folder, "bandmaschine")
        p = Project(folder)
        self.assertTrue(p.models)
        result = freeze(p, self.root / "frozen")
        self.assertEqual(p.identity, result["source"])
        self.assertEqual(Project(result["folder"]).identity, p.identity)
        self.assertFalse((folder / "assets/footage").exists())
        with self.assertRaises(ValueError):
            freeze(p, self.root / "frozen")


class Simulation(Sandbox):
    def test_compiled_id_is_repeatable(self):
        a = self.project()
        b = Project(self.root, self.root / "cache-b")
        self.assertEqual(a.identity, b.identity)
        self.assertEqual(a.geometry, b.geometry)
        self.assertGreater(len(a.draws["@world"].f), 50)
        for key in a.draws:
            self.assertEqual(a.draws[key].v.tobytes(), b.draws[key].v.tobytes())
            self.assertEqual(a.draws[key].f.tobytes(), b.draws[key].f.tobytes())

    def test_shot_local_invalidation(self):
        a = self.project()
        profile = Profile(144, 1, 64, 1024)
        ja = RenderJob(a, profile)
        self.story["shots"][0]["auto"]["pitch"] -= 2
        b = self.project()
        jb = RenderJob(b, profile)
        self.assertNotEqual(a.identity, b.identity)
        self.assertEqual(a.geometry, b.geometry)
        self.assertNotEqual(ja.file(0), jb.file(0))
        self.assertEqual(ja.file(14), jb.file(14))
        self.story["environment"]["sun_rgb"][0] += 0.01
        c = self.project()
        jc = RenderJob(c, profile)
        self.assertEqual(c.geometry, b.geometry)
        self.assertNotEqual(jc.file(14), jb.file(14))

    def test_lens_and_clock(self):
        p = self.project()
        for shot in p.scene.shots:
            start, end = p.rig.spans[shot.id]
            for t in (start, (start + end - 1) * 0.5, end - 1):
                for upright in (False, True):
                    cam = p.rig.camera(t, upright)
                    axes = np.stack([cam.up, cam.right, cam.ahead])
                    np.testing.assert_allclose(axes @ axes.T, np.eye(3), atol=2e-6)
        for mode in ("hold", "orbit", "approach", "depart", "cross", "crane"):
            move = Move(mode=mode, target="housing", radius=2)
            lens = compose(move)
            self.assertNotEqual(lens, compose(move, True))
            self.assertEqual(lens.keys[0].eye == lens.keys[-1].eye, mode == "hold")
        state = dumps(p.rig.inspect(7))
        for t in (20, 13, 3, 7):
            p.rig.inspect(t)
        self.assertEqual(state, dumps(p.rig.inspect(7)))
        s = p.scene.shots
        target = [a.model_copy(update=dict(frames=a.frames * 2)) for a in s]
        for frame in [0, 5, 14, 20, 24, 30]:
            self.assertEqual(map_frame(frame, s, target), frame * 2 if frame <= 24 else frame + 24)

    def test_port_phases_and_seating(self):
        p = Project(HOME / "projects/orbital", self.root)
        ids = review_frames(p)
        for port, ship, contact, locked in [("alpha", "tug", 288, 324), ("bravo", "liner", 456, 494)]:
            drive = p.rig.berths[port]
            self.assertTrue(set([contact - 1, contact, locked]) <= set(ids))
            self.assertEqual(drive.state(contact)["phase"], "CONTACT")
            self.assertEqual(drive.state(locked)["phase"], "LOCKED")
            self.assertEqual(drive.state(contact)["capture"], 0)
            self.assertEqual(drive.state(locked)["capture"], 1)
            gap = [drive.state(t)["gap_m"] for t in np.arange(0, locked + 1, 0.5)]
            self.assertTrue(np.all(np.diff(gap) <= 1e-8))
            self.assertEqual(min(gap), 0)
            for t in (contact, locked, p.scene.length - 1):
                poses = p.rig.matrices(t)
                np.testing.assert_allclose(poses[port + ":face"], poses[ship], atol=1.0e-7)
        data = p.scene.model_dump()
        tug = next(o for o in data["objects"] if o["id"] == "tug")
        tug["pos"] = [0.01, 0, 0]
        with self.assertRaisesRegex(ValueError, "zero local pose"):
            Rig(Scene.model_validate(data))
        tug["pos"] = [0, 0, 0]
        tug["attach"] = "bravo:face"
        with self.assertRaisesRegex(ValueError, "two ships"):
            Rig(Scene.model_validate(data))
