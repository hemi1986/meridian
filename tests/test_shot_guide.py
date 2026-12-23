"""Generate an agent guide from an earlier shot without reading its pixels."""

import math
from pathlib import Path

import numpy as np
from test_engine import Sandbox

from meridian.artdirection import Guide
from meridian.catalog import recipe
from meridian.director import Move, compose
from meridian.generators import archive
from meridian.image_span import angles
from meridian.io import checksum, read, write_yaml
from meridian.project import Project
from meridian.shot_guide import shot_guide


class Transfer(Sandbox):
    def setUp(self):
        super().setUp()
        self.target = "dossier:label"
        self.span = ["dossier:label_left", "dossier:label_right"]
        self.shot = dict(id="detail", frames=18, note="A printed label")
        for tall, key, point in [(False, "camera", (0.41, 0.44)), (True, "portrait", (0.53, 0.57))]:
            move = Move(
                target=self.target,
                mode="cross",
                radius=0.067,
                fill=0.71,
                pitch=51,
                yaw=-4,
                roll=11 if tall else 6,
                fov=31,
                screen=dict(at=point, basis="anchor"),
            )
            self.shot[key] = compose(move, tall).model_dump(exclude_none=True)
        self.story = dict(
            version=1,
            id="desk",
            title="Letters",
            fps=24,
            seed=5,
            environment=dict(sun=[0.4, 0.6, 0.1]),
            objects=[dict(id="dossier", asset="set.dossier@1", params=dict(inscription="Kammer 14"))],
            shots=[dict(self.shot, id="first", frames=9), self.shot],
        )
        self.out = self.root / "marks"
        self.args = ["shot-guide", self.root, "--frame", 15, "--target", self.target, "--span", *self.span]

    def test_roundtrip_into_a_different_geometry_and_duration(self):
        p = self.project()
        t = self.cli(0, *self.args, "--out", self.out)
        self.assertEqual(t["measurement"]["local_frame"], 6)
        self.assertEqual(t["measurement"]["scene"], p.identity)
        self.assertEqual(t["measurement"]["shot"], "detail")
        self.assertEqual(t["guide"], read(Path(t["file"])))
        self.assertEqual(t["measurement"], self.cli(0, *self.args)["measurement"])
        loaded = read(Path(t["capture"]))
        self.assertEqual(loaded.pop("guide_sha256"), checksum(self.out / "guide.yaml"))
        self.assertEqual(loaded, t["measurement"])
        self.assertEqual(t["guide"]["shots"]["shot-002"]["must_see"], [self.target, *self.span])
        self.assertEqual(set(x.name for x in self.out.iterdir()), {"guide.yaml", "capture.json"})
        guide = Guide.model_validate(t["guide"])
        self.assertEqual(guide.shots["shot-002"].target, self.target)
        take = t["guide"]["shots"]["shot-002"]
        for tall, key, uv in ((False, "landscape", [0.41, 0.44]), (True, "portrait", [0.53, 0.57])):
            lens = take["portrait"] if tall else take
            np.testing.assert_allclose(lens["screen"]["at"], uv)
            self.assertEqual(lens["screen"]["basis"], "anchor")
            rows = loaded[key]["points"]
            self.assertTrue(all(x["transmission"] == 1 for x in rows.values()))
            x, y = np.subtract(*(rows[k]["uv"] for k in self.span))
            self.assertAlmostEqual(lens["span"]["width"], math.hypot(x, y * (16 / 9 if tall else 9 / 16)))
        # A shorter inscription requires a different camera distance, even
        # when both takes share the same two anchor names.
        self.story["objects"][0]["params"]["inscription"] = "Lager"
        world = {k: self.story[k] for k in ("version", "seed", "environment", "objects")}
        write_yaml(self.root / "world.yaml", world)
        shot = dict(
            take,
            world="archive",
            shot="cut",
            frames=27,
            mode="hold",
            yaw=15,
            pitch=58,
            arc=0,
            pitch_arc=0,
            note="A shorter word",
        )
        source = self.root / "board.yaml"
        write_yaml(
            source,
            dict(version=1, id="new", title="An insert", sets={"archive": "world.yaml"}, shots=[shot]),
        )
        original = read(source)
        first = read(source)
        first["shots"][0]["span"]["adapt_lens"] = False
        write_yaml(source, first)
        rejected = self.cli(3, "stage", source, "--plan-only")
        self.assertIn("travel_or_clearance", rejected["report"][0]["landscape"]["rejected"])
        write_yaml(source, original)
        self.cli(0, "stage", source, "--out", self.root / "shoot")
        lenses = read(self.root / "shoot/stage.json")["shots"][0]["lenses"]
        wide = lenses["16x9"]["span"]["lens_trials"]
        tall = lenses["9x16"]["span"]["lens_trials"]
        self.assertGreater(len(wide), 1)
        self.assertEqual(len(tall), 1)
        self.assertEqual(wide[0]["accepted"], 0)
        self.assertLess(wide[-1]["fov_deg"], wide[0]["fov_deg"])
        self.assertGreater(wide[-1]["accepted"], 0)
        self.assertGreater(tall[0]["accepted"], 0)
        kept = self.root / "fixed"
        self.cli(0, "stage", source, "--out", kept, "--cameras-from", self.root / "shoot/stage.json")
        for fmt in ("16x9", "9x16"):
            frozen = read(kept / "stage.json")["shots"][0]["lenses"][fmt]
            self.assertNotIn("lens_trials", frozen["span"])
            self.assertEqual(lenses[fmt]["move"], frozen["move"])
        other = Project(self.root / "shoot/sets/archive")
        self.assertNotEqual(other.geometry, p.geometry)
        match = shot_guide(other, 13, self.target, self.span)
        for key in ("landscape", "portrait"):
            a, b = (result["measurement"][key] for result in (t, match))
            np.testing.assert_allclose(a["points"][self.target]["uv"], b["points"][self.target]["uv"])
            self.assertAlmostEqual(a["width"], b["width"])
            self.assertLess(b["points"][self.target]["depth_m"], a["points"][self.target]["depth_m"] * 0.86)

    def test_letter_height_and_border_are_separate_from_text_width(self):
        asset = recipe("set.dossier@1")
        for detailed in (False, True):
            widths = []
            for text in ("C7", "Schlüssel 17", "ARCHIV HAUPTEINGANG"):
                marks = asset.anchors(asset.schema(inscription=text, close_detail=detailed))
                _, width, h = archive.title_box(text)

                def point(key):
                    return np.array(marks[key].pos)

                self.assertAlmostEqual(np.linalg.norm(point("cap_top") - point("cap_bottom")), h)
                self.assertAlmostEqual(np.linalg.norm(point("label_left") - point("label_right")), width)
                self.assertAlmostEqual(np.linalg.norm(point("border_top") - point("border_bottom")), 0.052)
                self.assertAlmostEqual(np.linalg.norm(point("border_left") - point("border_right")), 0.154)
                widths.append(width)
            self.assertLess(widths[0], widths[1])
            self.assertLess(widths[1], widths[2])
            self.assertNotIn("cap_top", asset.anchors(asset.schema(inscription="", close_detail=detailed)))
            # Trace actual rays to all six measurement positions on a worn slip.
            self.story["objects"][0]["params"].update(close_detail=detailed, wear=0.99)
            p = self.project()
            for a, b in (
                ("cap_top", "cap_bottom"),
                ("border_top", "border_bottom"),
                ("border_left", "border_right"),
            ):
                result = shot_guide(p, 15, self.target, ["dossier:" + a, "dossier:" + b])
                self.assertGreater(result["measurement"]["landscape"]["width"], 0.005)

    def test_guide_without_size_and_explicit_destination(self):
        p = self.project()
        sample = shot_guide(p, 12, self.target, into="shot-007")
        take = sample["guide"]["shots"]["shot-007"]
        self.assertNotIn("span", take)
        self.assertNotIn("span", take["portrait"])
        self.assertEqual(take["must_see"], [self.target])
        self.assertNotIn("file", sample)
        self.assertFalse(self.out.exists())

    def test_failures_leave_the_previous_guide_and_the_project_untouched(self):
        self.project()
        original = checksum(self.file)
        for args, message in [
            (["--into", "shot-000"], "destination"),
            (["--span", "dossier:label", "dossier:label"], "two different"),
            (["--target", "absent"], "unknown visible anchor"),
            (["--frame", 27], "out of range"),
        ]:
            result = self.cli(2, *self.args, *args, "--out", self.out)
            self.assertIn(message, result["message"])
            self.assertFalse(self.out.exists())
        self.out.mkdir()
        (self.out / "guide.yaml").write_text("previous", "utf8")
        self.cli(2, *self.args, "--out", self.out)
        self.assertEqual((self.out / "guide.yaml").read_text("utf8"), "previous")
        self.assertEqual(checksum(self.file), original)
        del self.shot["portrait"]
        self.project()
        message = self.cli(2, *self.args)["message"]
        self.assertIn("both source", message)

    def test_fallbacks_are_distinct_and_bounded_after_portrait_conversion(self):
        for portrait in (False, True):
            for fov in (8.0, 12.0, 38.0, 61.0, 82.0, 91.0):
                proposed = list(angles(fov, portrait))
                self.assertEqual(proposed[0], fov)
                self.assertTrue(1 < len(proposed) <= 7)
                actual = []
                for angle in proposed:
                    move = Move(target=self.target, radius=0.56, fov=angle)
                    actual.append(compose(move, portrait).keys[0].fov)
                self.assertEqual(len(set(round(x, 8) for x in actual)), len(proposed))
                self.assertLessEqual(max(actual), 82.0 if portrait else 91.0)
                self.assertGreaterEqual(min(actual), 10.8 if portrait else 8.0)

    def test_dense_air_or_unreliable_measurement_fails_without_a_guide(self):
        for key in ("camera", "portrait"):
            for row in self.shot[key]["keys"]:
                row["eye"] = [x * 9 for x in row["eye"]]
        self.story["environment"]["haze"] = dict(center=[0, 0, 0], size=[16, 16, 16], extinction=0.5)
        self.project()
        why = self.cli(2, *self.args, "--out", self.out)
        self.assertIn("insufficient transmission", why["message"])
        self.assertFalse(self.out.exists())
        self.story["environment"].pop("haze")
        for key in ("camera", "portrait"):
            for row in self.shot[key]["keys"]:
                row["eye"] = [x * 32 for x in row["eye"]]
        self.project()
        why = self.cli(2, *self.args, "--out", self.out)
        self.assertIn("smaller than", why["message"])
        self.assertFalse(self.out.exists())

    def test_blocker_and_out_of_frame_are_reported(self):
        p = self.project()
        poses = p.rig.matrices(15)
        eye = p.rig.camera(15).eye
        pos = eye * 0.3 + poses[self.span[0]][:3, 3] * 0.7
        self.story["objects"].append(
            dict(id="blocker", asset="kit.solid@1", params=dict(size=[0.013] * 3), pos=pos.tolist())
        )
        self.project()
        err = self.cli(2, *self.args, "--out", self.out)
        self.assertIn("label_left occluded by blocker", err["message"])
        self.assertFalse(self.out.exists())
        self.story["objects"].pop()
        self.shot["portrait"]["screen"]["at"] = [0.97, 0.41]
        self.project()
        err = self.cli(2, *self.args, "--out", self.out)
        self.assertIn("9x16", err["message"])
        self.assertIn("safe margin", err["message"])
        self.assertFalse(self.out.exists())
