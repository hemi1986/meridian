"""Framing cues, measured subjects and projection of the two frozen cameras."""

import os
import re
import unittest
from itertools import product

import numpy as np
from PIL import Image
from test_engine import Sandbox

from meridian import composition, floorplan
from meridian.artdirection import Guide
from meridian.coverage import Intent
from meridian.design import design
from meridian.director import compose
from meridian.film_channels import select
from meridian.io import HOME, checksum, read, write, write_yaml
from meridian.motion import Lens
from meridian.project import Project
from meridian.quality import camera_bytes
from meridian.render import Profile, Renderer, optics
from meridian.spec import Camera, ScreenPath


class Projection(unittest.TestCase):
    def camera(self, **kw):
        keys = [dict(t=t, eye=[0, 0, 3], aim=[0, 0, 0], fov=47, roll=-23) for t in (0, 1)]
        return Camera(keys=keys, **kw)

    def test_frustum_including_rolled_and_vertical_views(self):
        points = [(0, 0), (1, 1), (0, 1), (1, 0), (0.27, 0.58), (0.5, 0.5)]
        for tall, (x, y), roll, fov, eye in product(
            (True, False),
            points,
            (0, -68, 179),
            (4, 53, 113),
            ([0.0, 0.0, 3.0], [0.0, -2.0, 0.0], [8.0, 9.0, -1.0]),
        ):
            cam = self.camera(screen=dict(at=[x, y]))
            for k in cam.keys:
                k.fov, k.eye, k.roll = fov, eye, roll
            c = Lens(cam, portrait=tall).sample(0.5, "x", 3, {})
            u, v, z = c.project(c.aim, 9 / 16 if tall else 16 / 9)
            np.testing.assert_allclose([u, v], [x, y], rtol=0, atol=2e-14)
            self.assertAlmostEqual(z, c.focus, places=12)
            basis = np.array([c.right, c.up, -c.ahead])
            np.testing.assert_allclose(basis @ basis.T, np.eye(3), atol=2e-15)
            self.assertAlmostEqual(float(np.linalg.det(basis)), 1)
            np.testing.assert_allclose(c.eye, eye, atol=1e-14)

    def test_center_is_identical_and_bad_uv_is_rejected(self):
        self.assertNotIn("screen", self.camera().model_dump())
        a = Lens(self.camera()).sample(0.3, "x", 1, {})
        b = Lens(self.camera(screen=dict(at=[0.5, 0.5]))).sample(0.3, "x", 1, {})
        self.assertEqual(camera_bytes(a), camera_bytes(b))
        for value in (False, True, "0.3", None, float("nan"), float("inf"), -0.01, 1.001):
            with self.assertRaises(ValueError):
                ScreenPath(at=(0.3, value))
        with self.assertRaisesRegex(ValueError, "aim_on"):
            self.camera(screen=dict(at=[0.1, 0.1], basis="anchor"))
        with self.assertRaises(ValueError):
            Guide(auto_composition="yes")

    def test_actual_lens_matrix_even_with_rounded_delivery_and_lens_samples(self):
        for tall, (u, v), (x, y) in product(
            (False, True), ((0.23, 0.38), (0.63, 0.5)), ((0, 0), (0.71, -0.36), (-0.2, 0.9))
        ):
            camera = self.camera(screen=dict(at=[u, v]), iris_mm=37)
            cam = Lens(camera, portrait=tall).sample(0.5, "cut", 1, {})
            for short in (144, 170, 270, 1080):
                w, h = Profile(short, portrait=tall).size
                eye, vp, _ = optics(cam, w, h, (0, 0), (x, y))
                clip = vp @ np.array([*cam.aim, 1.0])
                actual = clip[:2] / clip[3] * [0.5, -0.5] + 0.5
                np.testing.assert_allclose(actual, [u, v], rtol=0, atol=2e-15)
                np.testing.assert_allclose(cam.project(cam.aim, w / h)[:2], [u, v], rtol=0, atol=2e-15)
                self.assertAlmostEqual(float((cam.aim - eye) @ cam.ahead), cam.focus)

    def test_window_focus_and_subframe_clock(self):
        camera = self.camera(
            window=dict(start=0.25, end=0.75), screen=dict(at=(0.25, 0.25), to=(0.75, 0.65))
        )
        lens = Lens(camera)
        for t, blend in ((-0.001, 0), (0.25, 0), (0.375, 0.15625), (0.5, 0.5), (0.75, 1), (1.001, 1)):
            c = lens.sample(t, "a", 7 * t, {})
            u, v, z = c.project(c.aim, 16 / 9)
            np.testing.assert_allclose([u, v], [0.25 + 0.5 * blend, 0.25 + 0.4 * blend], rtol=0, atol=2e-15)
            self.assertAlmostEqual(z, c.focus)
        for key in camera.keys:
            key.focus_m = 1.36
        self.assertAlmostEqual(Lens(camera).sample(0.4, "a", 2, {}).focus, 1.36)
        rack = self.camera(screen=camera.screen, focus=dict(target="b", source="a"))
        poses = {"a": np.eye(4), "b": np.eye(4)}
        poses["b"][:3, 3] = [0.8, 0.2, -4.0]
        sample = Lens(rack).sample(0.5, "a", 0.5, poses)
        z1, z2 = [sample.project(m[:3, 3], 16 / 9)[2] for m in poses.values()]
        self.assertAlmostEqual(sample.focus, 2 / (1 / z1 + 1 / z2))

    def test_annotated_anchor_does_not_change_eye_or_inherit_estimated_offset(self):
        intent = Intent(
            shot="cut",
            target="book:label",
            radius=0.3,
            bias=[0.04, -0.01, 0],
            screen=dict(at=[0.4, 0.53], basis="anchor"),
            portrait=dict(screen=dict(at=[0.63, 0.37], basis="anchor")),
        )
        pose = np.eye(4)
        pose[:3, 3] = [6, 0.9, 3]
        for tall, uv in ((False, [0.4, 0.53]), (True, [0.63, 0.37])):
            move = intent.framing(tall).motion()
            change = move.model_copy(update={"screen": None})
            for t in (0, 0.432, 1):
                target = {"book:label": pose}
                current = Lens(compose(move, tall), portrait=tall).sample(t, "cut", t, target)
                original = Lens(compose(change, tall), portrait=tall).sample(t, "cut", t, target)
                np.testing.assert_array_equal(current.eye, original.eye)
                np.testing.assert_array_equal(current.aim, pose[:3, 3])
                np.testing.assert_allclose(
                    current.project(pose[:3, 3], 9 / 16 if tall else 16 / 9)[:2], uv, atol=1e-13
                )
                pose[1, 3] += 0.02


class Reading(unittest.TestCase):
    def test_text_motion_and_conflicts(self):
        for text, at, to in (
            ("im linken Bilddrittel", (1 / 3, 0.5), None),
            ("auf der unteren Drittellinie", (0.5, 2 / 3), None),
            ("in the upper third of the picture", (0.5, 1 / 3), None),
            ("in der Bildmitte", (0.5, 0.5), None),
            ("vom linken ins rechte Bilddrittel", (1 / 3, 0.5), (2 / 3, 0.5)),
            ("Vom oberen Bilddrittel ins untere Bilddrittel", (0.5, 1 / 3), (0.5, 2 / 3)),
            ("from the left third of the frame to the right third", (1 / 3, 0.5), (2 / 3, 0.5)),
            ("from the right to the left third of the image", (2 / 3, 0.5), (1 / 3, 0.5)),
        ):
            self.assertEqual(list(composition.directives(text, {})), [(at, to)], text)
        for text in (
            "links neben der Tasse",
            "im linken Drittel der Tür",
            "Das rechte Bilddrittel frei lassen",
            "Kein Motiv im oberen Bilddrittel.",
            "nicht im linken Bilddrittel",
            "Text im rechten Bilddrittel",
            "im linken Teil",
            "left third of the table",
            "leave the left third of the image empty",
            'says "left third of the frame"',
            "Die Aufschrift „Im rechten Bilddrittel“ auf dem Buch.",
        ):
            self.assertFalse(composition.directives(text, {}), text)
        self.assertFalse(
            composition.directives("Das linke Bilddrittel", {("linke", "bilddrittel"): "brand"})
        )
        for enabled in (False, True):
            review = []
            setup = dict(target="book")
            composition.resolve(
                Guide(auto_composition=enabled),
                dict(review=review),
                "take",
                "im linken Bilddrittel, im rechten Bilddrittel",
                setup,
                {},
                {},
            )
            self.assertEqual(len(review), int(enabled))
            self.assertNotIn("screen", setup)

    def test_guide_precedence_and_independent_reference(self):
        guide = Guide()
        setup = dict(target="book", screen=dict(at=[0.6, 0.6]))
        analysis = {}
        composition.resolve(guide, analysis, "take", "im linken Bilddrittel", setup, {}, {})
        self.assertEqual(setup["screen"]["at"], [0.6, 0.6])
        self.assertEqual(analysis["composition_cues"]["take"]["portrait"]["source"], "guide")
        self.assertEqual(
            Guide(
                shots={
                    "take": dict(
                        target="key", left_of=["key", "book"], portrait=dict(must_see=["lamp:body"])
                    )
                }
            )
            .shots["take"]
            .target,
            "key",
        )


class Shot(Sandbox):
    def setUp(self):
        super().setUp()
        self.page = self.root / "script.md"
        self.guide = self.root / "guide.yaml"
        self.result = self.root / "design"
        self.study = self.root / "camera.jpg"
        self.mark = dict(shot="shot-001", target="crock", point=[0.38, 0.47])
        self.rules = dict(
            density="bare",
            shots={"shot-001": dict(target="crock")},
            observations=[dict(source=self.study.name, screens=[self.mark])],
        )
        write(
            self.page,
            "# Werkstatt\n\n| Zeit | Bild |\n| --- | --- |\n"
            "| 0–1 | Nah an einer Tonschale auf einer alten Werkbank. Keine Lampe. |\n",
        )
        im = Image.new("RGB", (120, 80), (63, 105, 107))
        exif = im.getexif()
        exif[274] = 6
        im.save(self.study, exif=exif)

    def test_replay_measured_upright_point_and_both_lenses(self):
        write_yaml(self.guide, self.rules)
        result = design(self.page, self.result, guide=self.guide, preview_height=96)
        self.assertTrue(result["staged"], result)
        report = read(self.result / "design.json")
        check = report["composition_checks"]["shot-001"]
        self.assertEqual(set(check), {"landscape", "portrait"})
        self.assertEqual(check["landscape"]["basis"], "anchor")
        self.assertEqual(check["landscape"]["frames"], 24)
        self.assertLess(check["landscape"]["max_error_uv"], 1e-13)
        self.assertEqual(check["portrait"]["screen"]["at"], [0.5, 0.5])
        np.testing.assert_allclose(check["landscape"]["samples"][1]["anchor"], self.mark["point"])
        self.assertTrue(all(not v["source"] for v in report["palette"].values()))
        source = report["observations"][0]
        self.assertEqual(source["upright_size"], [80, 120])
        self.assertEqual(source["sha256"], checksum(self.study))
        np.testing.assert_allclose(source["screens"][0]["xy_px"], [30.4, 56.4])
        view = report["views"][0]
        self.assertEqual(view["frame"], 11)
        for tall, x in ((False, view), (True, view["portrait"])):
            self.assertEqual(x["sha256"], checksum(self.result / x["file"]))
            with Image.open(self.result / x["file"]) as image:
                self.assertEqual(image.size, (54 if tall else 171, 96))
        alt = self.root / "alt"
        design(self.result / "brief.json", alt, guide=self.result / "guide.yaml", draft_only=True)
        self.assertEqual(report["files"], read(alt / "design.json")["files"])

    def test_conflicting_image_marks_stop_before_staging(self):
        base = dict(self.mark)
        for reason, marks in (
            ("duplicate", [base, base]),
            ("start and end", [dict(base, edge="end")]),
            ("does not match", [dict(base, target="lamp")]),
            ("unknown composition shot", [dict(base, shot="shot-999")]),
            ("either screen", [base]),
        ):
            self.rules["observations"][0]["screens"] = marks
            if reason == "either screen":
                self.rules["shots"]["shot-001"]["screen"] = dict(at=[0.21, 0.57])
            write_yaml(self.guide, self.rules)
            with self.assertRaisesRegex(ValueError, reason):
                design(self.page, self.result, guide=self.guide, draft_only=True)
            self.assertFalse(self.result.exists())

    def test_tabletop_preserved_and_no_spurious_first_shot_reference(self):
        write(
            self.page,
            "# Werkstatt\n\n| Zeit | Bild |\n| --- | --- |\n"
            "| 0–1 | Kamera vor der Werkbank im linken Bilddrittel. |\n"
            "| 1–2 | Nah an der Tonschale auf der Werkbank. |\n",
        )
        self.rules["shots"] = {"shot-002": dict(target="crock")}
        self.mark.update(shot="shot-002", format="portrait")
        write_yaml(self.guide, self.rules)
        design(self.page, self.result, guide=self.guide, draft_only=True)
        wide, tall = read(self.result / "board.yaml")["shots"]
        self.assertEqual(wide["refs"], [])
        self.assertEqual(len(tall["refs"]), 1)
        self.assertEqual(wide["screen"]["at"], [1 / 3, 0.5])
        self.assertNotIn("screen", tall)
        self.assertEqual(tall["portrait"]["screen"]["at"], self.mark["point"])

    def test_examples_are_executable_and_keep_the_same_room(self):
        manual = (HOME / "docs/Bildaufteilung.md").read_text("utf8")
        blocks = re.findall(r"\x60{3}yaml\n(.*?)\n\x60{3}", manual, re.S)
        self.assertEqual(len(blocks), 3)
        photos = self.root / "images"
        photos.mkdir()
        for name, size in (("Weit.png", (128, 72)), ("Hoch.png", (72, 128))):
            Image.new("RGB", size, (210, 110, 15)).save(photos / name)
        docs = []
        for i, block in enumerate(blocks):
            doc = self.root / f"example-{i}.yaml"
            write(doc, block + "\n")
            docs.append(doc)
        base = HOME / "fixtures/nah"
        venue = None
        for label, script, opts in (
            ("a", "Akte", {}),
            ("b", "Bildaufteilung", {}),
            ("c", "Bildaufteilung", dict(guide=docs[0])),
            ("d", "Akte", dict(images=photos, credits=docs[1], guide=docs[2])),
        ):
            dest = self.root / f"take-{label}"
            plan = design(base / (script + ".md"), dest, name="kartei", draft_only=True, **opts)
            self.assertFalse(plan["review"])
            if venue is None:
                venue = read(dest / "venue.yaml")
            self.assertEqual(venue, read(dest / "venue.yaml"))
            data = read(dest / "design.json")
            self.assertEqual(data["targets"]["shot-002"], "dossier:label")
            if label != "a":
                source = data["analysis"]["composition_cues"]["shot-002"]
                for key in ("landscape", "portrait"):
                    self.assertEqual(
                        source[key]["source"], dict(b="storyboard", c="guide", d="observation")[label]
                    )

    def test_explicit_cue_near_named_object(self):
        write(
            self.page,
            "# Tisch\n\n| Zeit | Bild |\n| --- | --- |\n"
            "| 0–1 | Die Kamera schaut auf den Tisch. Die Tasse im rechten Bilddrittel. |\n",
        )
        write_yaml(self.guide, dict(architecture="works", density="bare"))
        design(self.page, self.result, guide=self.guide, draft_only=True)
        s = read(self.result / "board.yaml")["shots"][0]
        self.assertEqual(s["target"], "mug")
        self.assertEqual(s["screen"]["at"], [2 / 3, 0.5])
        write_yaml(
            self.guide, dict(architecture="works", density="bare", shots={"shot-001": {"target": "table"}})
        )
        dest = self.root / "fixed"
        plan = design(self.page, dest, guide=self.guide, draft_only=True)
        self.assertIn("composition_subject", [r["issue"] for r in plan["review"]])
        self.assertNotIn("screen", read(dest / "board.yaml")["shots"][0])
        self.assertEqual(read(dest / "venue.yaml"), read(self.result / "venue.yaml"))

    def test_measured_start_and_end_overrides_text_only_for_one_aspect(self):
        write(
            self.page,
            "# Tisch\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Eine Tonschale im rechten Bilddrittel. |\n",
        )
        Image.new("RGB", (80, 120), (192, 233, 97)).save(self.root / "end.png")
        self.mark.update(edge="start")
        self.rules["observations"].append(
            dict(source="end.png", screens=[dict(self.mark, point=[0.57, 0.63], edge="end")])
        )
        write_yaml(self.guide, self.rules)
        plan = design(self.page, self.result, guide=self.guide, draft_only=True)
        self.assertTrue(plan["ok"])
        shot = read(self.result / "board.yaml")["shots"][0]
        self.assertEqual(shot["screen"], dict(basis="anchor", at=self.mark["point"], to=[0.57, 0.63]))
        self.assertEqual(shot["portrait"]["screen"], dict(at=[2 / 3, 0.5]))
        self.assertEqual(len(shot["refs"]), 2)
        cues = read(self.result / "design.json")["analysis"]["composition_cues"]["shot-001"]
        self.assertEqual(len(cues["landscape"]["marks"]), 2)
        self.assertEqual(cues["portrait"]["source"], "storyboard")

    def test_portrait_has_its_own_mandatory_landmark(self):
        world = dict(
            version=1,
            seed=10,
            environment={"sun": (1, 0.2, 1)},
            objects=[dict(id="case", asset="set.dossier@1", params=dict(inscription="X17"))],
        )
        shot = dict(
            shot="entry",
            world="deck",
            target="case:label",
            mode="hold",
            frames=4,
            radius=0.13,
            pitch=55,
            yaw=0,
            fov=38,
            arc=0,
            pitch_arc=0,
            note="File from above",
            portrait=dict(screen=dict(at=[0.47, 0.53]), must_see=["case:label_left"], safe_margin=0.07),
        )
        board = dict(version=1, id="walk", title="File", sets={"deck": "deck.yaml"}, shots=[shot])
        path = self.root / "board.yaml"
        write_yaml(path, board)
        write_yaml(self.root / "deck.yaml", world)
        self.cli(0, "stage", path, "--out", self.result)
        take = read(self.result / "stage.json")["shots"][0]
        self.assertEqual(take["must_see"], [])
        self.assertEqual(take["portrait_must_see"], ["case:label_left"])
        self.assertNotIn("landmarks", take["lenses"]["16x9"])
        self.assertGreater(take["lenses"]["9x16"]["landmarks"]["case:label_left"]["margin"], 0.07)
        self.assertEqual(take["portrait_safe_margin"], 0.07)

    def test_locked_sensor_path_and_plot(self):
        world = dict(
            version=1,
            seed=10,
            environment={"sun": (1, 0.2, 1)},
            objects=[dict(id="case", asset="kit.solid@1", params={"size": [0.5, 0.4, 0.7]})],
        )
        shot = dict(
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
            screen=dict(at=[0.29, 0.43], to=[0.63, 0.51]),
            portrait=dict(screen=dict(at=[0.42, 0.37])),
        )
        board = dict(version=1, id="walk", title="Sensor", sets={"deck": "deck.yaml"}, shots=[shot])
        path = self.root / "board.yaml"
        write_yaml(path, board)
        write_yaml(self.root / "deck.yaml", world)
        self.cli(0, "stage", path, "--out", self.result)
        proof = self.result / "stage.json"
        row = read(proof)["shots"][0]
        p = Project(self.result / "sets/deck")
        for fmt, tall in (("16x9", False), ("9x16", True)):
            info = row["lenses"][fmt]["composition"]
            self.assertEqual(info["frames"], 12)
            self.assertLess(info["max_error_uv"], 1e-13)
            for i, *pathrow in floorplan.view(p, row, tall):
                c = p.rig.camera(i, tall)
                axis = np.subtract(pathrow[3:6], pathrow[:3])
                np.testing.assert_allclose(axis / np.linalg.norm(axis), c.ahead, atol=3e-7)
        self.cli(0, "stage", path, "--plan-only", "--cameras-from", proof)
        shot["screen"]["to"] = [0.38, 0.6]
        write_yaml(path, board)
        report = self.cli(3, "stage", path, "--plan-only", "--cameras-from", proof)
        failure = report["report"][0]["landscape"]["failure"]
        self.assertEqual(failure["reason"], "screen_position")
        self.assertEqual(failure["frame"], 1)


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
class Capture(Sandbox):
    def test_sensor_from_actual_coverage_masks(self):
        cameras = [
            dict(
                keys=[
                    dict(t=t, eye=[0.42, 0.12, 2], aim=[0, 0, 0], roll=19 * t, fov=36 + 5 * t)
                    for t in (0, 1)
                ],
                screen=dict(at=at, to=to),
                iris_mm=13,
            )
            for at, to in (((0.34, 0.42), (0.64, 0.57)), ((0.43, 0.30), (0.48, 0.62)))
        ]
        self.story = dict(
            version=1,
            id="pin",
            title="Pin",
            fps=24,
            seed=12,
            environment=dict(sun=[0.4, 0.8, 0.2]),
            objects=[dict(id="pin", asset="kit.solid@1", params=dict(shape="ellipsoid", size=[0.103] * 3))],
            shots=[
                dict(
                    id="take",
                    frames=9,
                    note="A moving off-axis sensor mark",
                    camera=cameras[0],
                    portrait=cameras[1],
                )
            ],
        )
        p = self.project()
        p.compile()
        for tall, spec in enumerate(cameras):
            cfg = Profile(216, 4, 64, 1024, portrait=bool(tall), shutter=0)
            scale = np.array(cfg.size)
            first, last = [np.array(spec["screen"][s]) for s in ("at", "to")]
            with Renderer(p, cfg, film_mask=select(p, "pin")) as renderer:
                for i in [0, 2, 4, 8]:
                    mask = renderer.film_channels(i).fields["mask.Y"]
                    t = i / 8
                    expected = scale * (first + (last - first) * t * t * (3 - 2 * t))
                    yy, xx = np.indices(mask.shape)
                    self.assertGreater(float(mask.sum()), 110)
                    actual = [np.sum((a + 0.5) * mask) / mask.sum() for a in (xx, yy)]
                    np.testing.assert_allclose(actual, expected, rtol=0, atol=0.48)
