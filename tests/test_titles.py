"""Kinetic type resolves to portable geometry and ordinary object motion."""

import numpy as np
from PIL import ImageFont
from test_engine import Sandbox

from meridian.breakdown import breakdown
from meridian.design import design
from meridian.director import Story
from meridian.generators import lettering
from meridian.generators.finishes import BRASS
from meridian.generators.hardware import LIGHT
from meridian.geo import build
from meridian.io import HOME, read, write, write_yaml
from meridian.motion import pose
from meridian.project import Project
from meridian.staging import stage
from meridian.titles import Title
from meridian.workspace import freeze


class Titles(Sandbox):
    def test_world_lock_arc_and_seek_across_cut(self):
        self.story["titles"] = [
            dict(
                id="word",
                text="Öl an!",
                attach="hand",
                pos=[0.1, 0.19, 0.12],
                rot=[0, 0, 22],
                enter=dict(
                    start=[0, 3],
                    duration=8,
                    arc=[0, 0.25, 0],
                    offset=[2, 0, 1],
                    turn=[0, 90, 0],
                    curve="linear",
                    alternate=True,
                ),
                exit=dict(start=17, duration=5, stagger=1),
                face="light",
            )
        ]
        self.story["environment"]["circuits"] = [dict(id="lit", objects=["word"])]
        p = self.project()
        self.assertEqual(p.scene.environment.light_slots, {"word": 1, "word-02": 1})
        rig = p.rig

        def delta(name, t):
            m = rig.matrices(t)
            return np.linalg.inv(m["hand"] @ pose(rig.ids[name])) @ m[name]

        for name, shift, sign in (("word", 0, 1), ("word-02", 3, -1)):
            for frame in (15.8, 11, 13.95, 14, 17):
                np.testing.assert_allclose(delta(name, frame), np.eye(4), atol=1e-12)
            np.testing.assert_allclose(delta(name, shift + 4)[:3, 3], [sign, 0.25, 0.5], atol=1e-12)
            saved = delta(name, shift + 3.125)
            self.assertLess(delta(name, 23)[1, 3], -1.99)
            np.testing.assert_array_equal(saved, delta(name, shift + 3.125))
        p.compile()
        self.assertIn("word-02", p.draws)
        self.assertEqual(set(p.nodes["word"].v[:, 11]), {LIGHT, BRASS})

    def test_splitting_keeps_ink_at_the_same_position(self):
        reference = None
        for by in ("block", "line", "word", "letter"):
            title = Title(
                id="label",
                text="Grüße 80\nA & B",
                by=by,
                height=0.8,
                max_width=1.42,
                slant=9,
                align="right",
            )
            parts = []
            for part in title.expand():
                v, _ = build(lettering.build, 5, **part.params)
                parts.append(v[:, :3] + part.pos)
            pts = np.vstack(parts)
            self.assertAlmostEqual(np.ptp(pts[:, 0]), 1.42, places=6)
            if reference is None:
                reference = pts
            np.testing.assert_allclose(pts, reference, atol=1e-6)

    def test_counters_and_faces(self):
        v, f = build(lettering.build, 3, text="O", depth=0.08, face="light")
        front = f[v[f[:, 0], 11] == LIGHT]
        self.assertGreater(len(front), 3)
        self.assertTrue(np.allclose(v[front, 2], 0.08))
        # The origin must lie outside every front triangle, inside the open counter.
        p = v[front, :2]
        q = np.roll(p, -1, axis=1)
        areas = p[:, :, 0] * q[:, :, 1] - p[:, :, 1] * q[:, :, 0]
        self.assertTrue(np.all(areas.sum(axis=1) > 0))
        self.assertFalse(np.any(np.all(areas >= 0, axis=1)))

    def test_external_font_is_pinned_and_freezes(self):
        file = self.root / "sample.ttf"
        file.write_bytes(ImageFont.load_default(size=240).font_bytes)
        options = (
            "ref-add",
            self.root,
            file,
            "--role",
            "font",
            "--origin",
            "supplied",
            "--credit",
            "Pillow Aileron",
            "--use",
            "Cinema title geometry",
            "--bind",
        )
        self.cli(2, *options)
        report = self.cli(0, *options, "--rights", "licensed")
        key = next(iter(report["scene_references"]))
        self.story["titles"] = [dict(id="entry", text="Hi 8", font=key)]
        p = self.project()
        freeze(p, self.root / "frozen")
        copy = Project(self.root / "frozen")
        self.assertEqual(copy.geometry, p.geometry)
        self.assertEqual(copy.identity, p.identity)
        (self.root / report["file"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed reference"):
            self.project()

    def test_bad_timing_names_and_inputs(self):
        for fields in [
            dict(enter=dict(start=[0])),
            dict(enter=dict(start=2, duration=7), exit=dict(start=8)),
            dict(enter=dict(start=12, duration=11, stagger=1)),
            dict(enter=dict(start=[0, 2], stagger=1)),
            dict(font="r000abc"),
            dict(by="phrase"),
        ]:
            self.story["titles"] = [dict(id="a", text="two words", **fields)]
            with self.assertRaises(ValueError):
                self.project()
        self.story["titles"] = [dict(id="hand", text="B")]
        with self.assertRaisesRegex(ValueError, "duplicate object"):
            self.project()
        with self.assertRaisesRegex(ValueError, "lacks"):
            list(Title(id="other", text="漢").expand())

    def test_storyboard_guide_mounts_title_on_placed_table(self):
        script = self.root / "Storyboard.md"
        write(
            script,
            "# Spätschicht\n\nEin Tisch im Büro.\n\n| Zeit | Einstellung |\n|---|---|\n| 0–2 | Die Kamera schaut auf den Tisch. |\n| 2–3 | Detailaufnahme. |\n",
        )
        title = dict(
            id="label",
            text="Ab 8",
            height=0.1,
            attach="table:top",
            pos=[0, 0.06, -0.11],
            enter=dict(start=1, duration=12, stagger=4, offset=[0, 1, 0.3]),
        )
        guide = self.root / "Regie.yaml"
        shot = dict(target="table:top", mode="hold", radius=0.41, yaw=0, pitch=14, bias=[0, 0.07, -0.11])
        write_yaml(
            guide,
            dict(
                setting="interior",
                architecture="plan",
                density="bare",
                titles=[title],
                shots={"shot-001": shot, "shot-002": dict(target="label-02")},
            ),
        )
        res = breakdown(script, self.root / "inventory", guide=guide)
        design(res["report"], self.root / "set", draft_only=True)
        venue = read(self.root / "set/venue.yaml")
        self.assertEqual(venue["titles"][0]["attach"], "table:top")
        self.assertTrue(stage(self.root / "set/board.yaml", self.root / "shoot")["ok"])
        p = Project(self.root / "shoot/sets/set")
        self.assertEqual(p.scene.shots[1].subject, "label-02")
        m = p.rig.matrices(22)
        self.assertAlmostEqual((np.linalg.inv(m["table:top"]) @ m["label-02"])[1, 3], 0.06)

    def test_cinema_renders_from_ordinary_scene_objects(self):
        scene = Story.model_validate(read(HOME / "fixtures/nova/studio/scene.yaml")).expand()
        self.assertEqual(scene.length, 144)
        self.assertEqual(sum(o.motion is not None for o in scene.objects), 11)
        self.assertEqual(len(scene.environment.circuits[0].objects), 7)
        self.assertNotIn("titles", scene.model_dump())
