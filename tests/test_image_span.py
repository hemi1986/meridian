"""Two-point size transfer in real, staged camera paths."""

import math
import os
import re
import unittest
from types import SimpleNamespace

import numpy as np
from PIL import Image
from test_engine import Sandbox

from meridian import composition, image_span
from meridian.artdirection import Guide
from meridian.coverage import Intent
from meridian.design import design
from meridian.director import compose
from meridian.io import HOME, read, write, write_yaml
from meridian.motion import Lens
from meridian.project import Project
from meridian.render import Profile, Renderer
from meridian.scout import Scout
from meridian.spec import ScreenSpan


class Scale(unittest.TestCase):
    def test_distance_in_pixels_and_input_contract(self):
        points = [[0.4, 0.3], [0.2, 0.7]]
        for w, h in ((80, 120), (1920, 1080), (1080, 1920)):
            self.assertAlmostEqual(image_span.length(points, w / h), math.hypot(w * 0.2, h * 0.4) / w)
        anchors = ["a", "b"]
        for edits in [
            dict(anchors=["a", "a"]),
            dict(width=0.0001),
            dict(width=True),
            dict(width="0.5"),
            dict(frame=False),
            dict(frame=-1),
        ]:
            with self.assertRaises(ValueError):
                ScreenSpan.model_validate(dict(anchors=anchors, width=0.4) | edits)
        for t, want in (("start", 0), ("end", 17), ("middle", 8), (4, 4)):
            self.assertEqual(ScreenSpan(anchors=anchors, width=0.4, frame=t).index(18), want)
        with self.assertRaisesRegex(ValueError, "outside shot"):
            ScreenSpan(anchors=anchors, width=0.4, frame=18).index(18)
        single = Intent(shot="two", target="note", span=dict(anchors=anchors, width=0.38))
        self.assertIsNone(single.framing(True).span)
        first = single.model_copy(update={"span": None})
        self.assertEqual(first.framing(True).motion(), single.framing(True).motion())

    def test_composed_lens_with_roll_motion_bias_and_locks(self):
        poses = {name: np.eye(4) for name in ("pin", "a", "b")}
        poses["a"][:3, 3] = [-0.095, 0.049, 0.004]
        poses["b"][:3, 3] = [0.081, -0.054, -0.02]
        rig = SimpleNamespace(matrices=lambda i: poses, spans={"pan": (13, 62)})
        search = SimpleNamespace(p=SimpleNamespace(rig=rig), start=13, stop=62, shot="pan", pose={})
        search.camera = lambda lens, frame: Scout.camera(search, lens, frame)
        for portrait in (False, True):
            for mode in ("hold", "orbit", "cross", "approach", "crane", "depart"):
                item = Intent(
                    shot="pan",
                    target="pin",
                    mode=mode,
                    yaw=13,
                    pitch=31,
                    roll=37,
                    bias=(0.034, 0, -0.013),
                    sweep=64,
                    travel=0.91,
                    window={"start": 0.1, "end": 0.92},
                    screen=dict(at=(0.3, 0.24), to=(0.49, 0.62), basis="anchor"),
                    lock_eye_at=0.3,
                    focus={"target": "b"},
                    radius=0.7112,
                )
                span = ScreenSpan(anchors=["a", "b"], width=0.284, frame=31)
                fit = image_span.fitter(search, portrait, span, 44)
                solved = fit(item.motion())
                self.assertIsNotNone(solved, (portrait, mode))
                lens = Lens(compose(solved, portrait), rig, "pan", portrait=portrait)
                camera = search.camera(lens, 44)
                width, uv = image_span.project(camera, poses, span, lens.aspect)
                self.assertAlmostEqual(width, span.width, places=10)
                self.assertAlmostEqual(camera.focus, float(camera.ahead @ (poses["b"][:3, 3] - camera.eye)))
                other = fit(item.motion().model_copy(update={"radius": 0.02}))
                self.assertEqual(solved, other)
                self.assertLess(min(np.ravel(uv)), 0.53)
        poses["b"] = poses["a"].copy()
        self.assertIsNone(fit(item.motion()))

    def test_two_photos_form_one_path_and_one_size_per_format(self):
        mark = dict(shot="pan", target="sign", point=[0.38, 0.47], format="landscape")
        span = dict(anchors=["pin", "ring"], points=[[0.1, 0.5], [0.4, 0.74]])

        def photo(key, edge, size=None):
            data = dict(mark, edge=edge)
            if size:
                data["span"] = size
            return dict(id=key, sha256="0" * 64, upright_size=[800, 600], screens=[data])

        def resolve(photos, settings=None, manual=None):
            guide = Guide(shots=manual or {})
            sources, lookup = composition.collect(guide, photos)
            setup = {"target": "sign", **(settings or {})}
            composition.resolve(guide, dict(review=[]), "pan", "", setup, sources["pan"], lookup)
            return setup

        a, b = photo("r000001", "start"), photo("r000002", "end", span)
        view = resolve([a, b])
        self.assertEqual(view["span"]["frame"], "end")
        self.assertAlmostEqual(view["span"]["width"], math.hypot(0.30, 0.18))
        self.assertNotIn("span", view["portrait"])
        with self.assertRaisesRegex(ValueError, "only one span"):
            resolve([photo("r000001", "start", span), b])
        with self.assertRaisesRegex(ValueError, "only one span"):
            resolve([a, b], view | {"screen": None})
        with self.assertRaisesRegex(ValueError, "either radius or span"):
            resolve([a, b], manual={"pan": dict(radius=0.62)})
        with self.assertRaisesRegex(ValueError, "distinct"):
            Guide(
                observations=[
                    dict(source="a.jpg", screens=[dict(mark, span=dict(span, points=[[0, 0], [0, 0]]))])
                ]
            )


def rig_test(case, *, blocked=False):
    items = [
        dict(id="card", asset="kit.solid@1", params=dict(size=[0.48, 0.21, 0.03]), pos=[0, 0, -0.045]),
        *[
            dict(
                id=name,
                asset="kit.solid@1",
                params=dict(shape="torus", size=[0.045, 0.045, 0.009]),
                pos=[i * 0.18, i * 0.06, 0],
            )
            for name, i in [("west", -1), ("east", 1)]
        ],
    ]
    if blocked:
        items.append(
            dict(
                id="plug",
                asset="kit.solid@1",
                pos=[0.18, 0.06, 0.02],
                params=dict(size=[0.064, 0.044, 0.02]),
            )
        )
    world = dict(version=1, seed=53, environment={"sun": [0.5, 0.4, 0.7]}, objects=items)
    shot = dict(
        shot="ride",
        world="bench",
        target="card",
        mode="cross",
        frames=14,
        yaw=0,
        pitch=0,
        arc=0,
        pitch_arc=0,
        roll=5,
        travel=0.23,
        note="Cross a metal card",
        screen=dict(at=[0.38, 0.49], to=[0.59, 0.48]),
        span=dict(anchors=["west", "east"], width=0.38),
        portrait=dict(
            screen=dict(at=[0.51, 0.45]), span=dict(anchors=["west", "east"], width=0.70, frame=9)
        ),
    )
    board = dict(version=1, id="meter", title="Drawing scale", sets={"bench": "bench.yaml"}, shots=[shot])
    write_yaml(case.root / "bench.yaml", world)
    write_yaml(case.root / "board.yaml", board)
    return board, shot


class Paired(Sandbox):
    def test_stage_replays_both_lengths_and_rejects_an_incompatible_lock(self):
        board, shot = rig_test(self)
        source = self.root / "board.yaml"
        out = self.root / "shoot"
        self.cli(0, "stage", source, "--out", out)
        proof = read(out / "stage.json")["shots"][0]["lenses"]
        p = Project(out / "sets/bench")
        for fmt, tall, idx, goal in (("16x9", False, 6, 0.38), ("9x16", True, 9, 0.7)):
            data = proof[fmt]["span"]
            self.assertEqual(data["frame"], idx)
            self.assertLess(data["error"], 1e-10)
            self.assertAlmostEqual(data["actual"], goal)
            self.assertNotIn("span", proof[fmt]["move"])
            poses = p.rig.matrices(idx)
            c = p.rig.camera(idx, tall)
            uv = [c.project(poses[k][:3, 3], 9 / 16 if tall else 16 / 9)[:2] for k in ["west", "east"]]
            np.testing.assert_allclose(data["uv"], uv)
        self.cli(0, "stage", source, "--plan-only", "--cameras-from", out / "stage.json")
        shot["portrait"]["span"]["width"] = 0.655
        write_yaml(source, board)
        rejected = self.cli(3, "stage", source, "--plan-only", "--cameras-from", out / "stage.json")
        failure = rejected["report"][0]["portrait"]["failure"]
        self.assertEqual((failure["reason"], failure["frame"]), ("span_width", 9))
        self.assertAlmostEqual(failure["actual"], 0.7)
        self.assertEqual(failure["expected"], 0.655)

    def test_obscured_endpoint_and_impossible_or_missing_targets(self):
        source = self.root / "board.yaml"
        rig_test(self, blocked=True)
        report = self.cli(3, "stage", source, "--plan-only")
        self.assertIn("framing_or_screen_order", report["report"][0]["landscape"]["rejected"])
        board, shot = rig_test(self)
        shot["span"]["width"] = 1.99
        write_yaml(source, board)
        report = self.cli(3, "stage", source, "--plan-only")
        self.assertIn("span_width", report["report"][0]["landscape"]["rejected"])
        shot["span"]["anchors"][0] = "bad"
        write_yaml(source, board)
        self.assertIn("unknown span anchor", str(self.cli(2, "stage", source, "--plan-only")))


class Manual(Sandbox):
    def test_examples_are_runnable_and_leave_object_sizes_intact(self):
        def blocks(file):
            manual = (HOME / "docs" / file).read_text("utf8")
            return re.findall(r"\x60{3}yaml\n(.*?)\n\x60{3}", manual, re.S)

        fixed, source = blocks("Bildgroesse.md")
        guide, credits = self.root / "guide.yaml", self.root / "credits.yaml"
        imgs = self.root / "images"
        imgs.mkdir()
        write(credits, blocks("Bildaufteilung.md")[1] + "\n")
        for file, size in [("Weit.png", (128, 72)), ("Hoch.png", (72, 128))]:
            Image.new("RGB", size, (196, 115, 48)).save(imgs / file)
        venue = None
        for label, snippet, opts in (
            ("fixed", fixed, {}),
            ("source", source, dict(images=imgs, credits=credits)),
        ):
            dest = self.root / label
            write(guide, snippet + "\n")
            result = design(
                HOME / "fixtures/nah/Akte.md", dest, name="kartei", guide=guide, draft_only=True, **opts
            )
            self.assertFalse(result["review"])
            physical = read(dest / "venue.yaml")
            if venue is None:
                venue = physical
            self.assertEqual(venue, physical)
            shot = read(dest / "board.yaml")["shots"][1]
            self.assertEqual(shot["target"], "dossier:label")
            for view, goal in zip(
                (shot, shot["portrait"]),
                (0.24, 0.43)
                if label == "fixed"
                else (math.hypot(229, 11) / 960, math.hypot(231, 11) / 540),
                strict=True,
            ):
                self.assertAlmostEqual(view["span"]["width"], goal, places=6)

    def test_diagonal_respects_exif_upright_dimensions(self):
        photo = self.root / "card.jpg"
        guide = self.root / "guide.yaml"
        im = Image.new("RGB", (120, 80), (63, 105, 107))
        exif = im.getexif()
        exif[274] = 6
        im.save(photo, exif=exif)
        mark = dict(
            shot="shot-002",
            target="dossier:label",
            point=[0.46, 0.49],
            span=dict(
                anchors=["dossier:label_left", "dossier:label_right"], points=[[0.15, 0.42], [0.44, 0.68]]
            ),
        )
        write_yaml(guide, dict(observations=[dict(source=photo.name, screens=[mark])]))
        dest = self.root / "take"
        design(
            HOME / "fixtures/nah/Akte.md",
            dest,
            name="kartei",
            guide=guide,
            images=photo.parent,
            draft_only=True,
        )
        shot = read(dest / "board.yaml")["shots"][1]
        self.assertAlmostEqual(shot["span"]["width"], math.hypot(0.29, 0.26 * 120 / 80))
        self.assertNotIn("span", shot["portrait"])


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
class Capture(Sandbox):
    def test_pixel_distance_between_two_rendered_rings(self):
        rig_test(self)
        out = self.root / "shoot"
        self.cli(0, "stage", self.root / "board.yaml", "--out", out)
        p = Project(out / "sets/bench")
        for tall, frame, goal in ((False, 6, 0.38), (True, 9, 0.7)):
            cfg = Profile(288, 4, 64, 1024, portrait=tall, shutter=0)
            with Renderer(p, cfg, film_mask=("west", "east")) as renderer:
                mask = renderer.film_channels(frame).fields["mask.Y"]
            yy, xx = np.indices(mask.shape)
            width = mask.shape[1]
            centers = []
            for side in (xx < width / 2, xx >= width / 2):
                ring = mask * side
                self.assertGreater(float(ring.sum()), 40)
                centers.append([np.sum(axis * ring) / ring.sum() for axis in (xx, yy)])
            self.assertAlmostEqual(math.dist(*centers), goal * width, delta=0.55)
