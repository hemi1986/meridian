"""CPU-only contracts for storyboards, calibrated floor plans and measured camera constraints."""

from dataclasses import replace
from itertools import combinations
from unittest.mock import patch

import numpy as np
from PIL import Image
from test_engine import Sandbox

from meridian import catalog
from meridian.geo import RZ
from meridian.io import HOME, checksum, read, write_json, write_yaml
from meridian.layout import Floor, Footprint, Survey, arrange, from_pixel, overlap
from meridian.project import Project
from meridian.staging import Storyboard
from meridian.venue import Venue


class PlacementTests(Sandbox):
    def test_seeded_layout_is_independent_of_order(self):
        floor = Floor(size=(12, 14), height=3.5, gap=0.1, keep_clear=[(-1, -7, 1, 7)])
        stuff = [Footprint(f"case-{i}", (0.8, 0.6)) for i in range(18)]
        stuff.extend([Footprint("pinned", (2, 1), at=(3, 5)), Footprint("back", (2, 1), "back-left")])
        first = arrange(floor, stuff, 17)
        self.assertEqual(first, arrange(floor, reversed(stuff), 17))
        self.assertNotEqual(first, arrange(floor, stuff, 19))
        self.assertEqual(first["pinned"], (3, 5))
        self.assertLessEqual(first["back"][0], -2)
        self.assertLessEqual(first["back"][1], -7 / 3)
        boxes = [f.box(*first[f.name]) for f in stuff]
        for a, b in combinations([*floor.keep_clear, *boxes], 2):
            self.assertFalse(overlap(a, b, floor.gap))

    def test_pins_ceiling_and_zones(self):
        f = Floor(size=(2, 2), height=1.5, gap=0.1, keep_clear=[(-0.3, -1, 0.3, 1)])
        for prop, reason in [
            (Footprint("a", (0.1, 0.2), at=(0, 0)), "aisle"),
            (Footprint("a", (0.1, 0.2), at=(1, 0)), "margin"),
            (Footprint("a", (1, 2.1)), "fit"),
            (Footprint("a", (0.7, 0.7), "center"), "no layout"),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                arrange(f, [prop], 1)
        packed = Floor(size=(2, 1), height=3, gap=0)
        exact = arrange(packed, [Footprint("a", (1, 1)), Footprint("b", (1, 1))], 11)
        self.assertEqual(set(exact.values()), {(-0.5, 0), (0.5, 0)})
        with self.assertRaisesRegex(ValueError, "conflicts"):
            arrange(f, [Footprint(i, (0.2, 0.2), at=(0.6, 0)) for i in ("a", "b")], 11)

    def test_survey_uses_projective_coordinates(self):
        study = Survey(source="r123abc", corners=[(30, 10), (70, 10), (90, 90), (10, 90)])
        size = (4, 8)
        m = study.transform(size, (100, 100))
        for p, q in zip(study.corners, [(-2, -4), (2, -4), (2, 4), (-2, 4)], strict=True):
            np.testing.assert_allclose(from_pixel(m, p, size), q, atol=1e-8)
        np.testing.assert_allclose(from_pixel(m, (50, 10 + 80 / 3), size), (0, 0), atol=1e-8)
        with self.assertRaisesRegex(ValueError, "outside"):
            from_pixel(m, (0, 60), size)
        for corners in [study.corners[::-1], [(10, 10)] * 4, [(0, 0), (100, 0), (100, 100), (0, 100)]]:
            with self.assertRaises(ValueError):
                Survey(source="r123abc", corners=corners).transform(size, (100, 100))


class StageTests(Sandbox):
    def setUp(self):
        super().setUp()
        self.world = dict(
            version=1,
            seed=10,
            environment={"sun": (1, 0.2, 1)},
            floor={"size": (12, 12), "height": 5},
            place=[
                dict(id="case", asset="kit.solid@1", params={"size": [0.5, 0.4, 0.7]}, at=[1, 0], yaw=12)
            ],
        )
        self.board = dict(
            version=1,
            id="walk",
            title="Starting",
            sets={"deck": "deck.yaml"},
            shots=[
                dict(
                    shot="entry",
                    world="deck",
                    target="case",
                    mode="cross",
                    frames=18,
                    arc=0,
                    note="First case",
                )
            ],
        )
        self.take = self.board["shots"][0]
        self.prop = self.world["place"][0]
        self.path = self.root / "board.yaml"
        self.out = self.root / "delivery"
        self.previous = self.out / "stage.json"

    def run_board(self, exitcode, *args):
        write_yaml(self.path, self.board)
        write_yaml(self.root / "deck.yaml", self.world)
        return self.cli(exitcode, "stage", self.path, *args)

    def test_detail_locks_pivots_and_rechecks_the_new_footprint(self):
        def replacement(size, **kw):
            catalog.solid(size=(1.12, *size[1:]), **kw)

        replacement.__module__ = catalog.__name__
        wide = replace(catalog.recipe("kit.solid@1"), build=replacement)
        self.world.update(detail={}, camera_inside=False)
        self.world["floor"]["keep_clear"] = [(0.46, -6.0, 0.62, 6.0)]
        self.prop.pop("at")
        self.prop.update(yaw=0, zone="center")
        with (
            patch.dict(catalog.ASSETS, {"kit.solid@2": wide}),
            patch.dict(catalog.REFINEMENTS, {"kit.solid@1": "kit.solid@2"}),
        ):
            error = self.run_board(2, "--out", self.out)["message"]
            self.assertIn("locked detail pass failed", error)
            self.assertIn("aisle", error)
            self.assertFalse(self.out.exists())
            self.world["detail"]["lock_layout"] = False
            self.run_board(0, "--out", self.out)
            report = read(self.previous)["sets"]["deck"]
            fit = report["placements"]["case"]
            self.assertTrue(fit["upper_m"][0] <= 0.38 or fit["lower_m"][0] >= 0.70)
            np.testing.assert_allclose(
                report["detail"]["translation_m"]["case"], [fit["center_m"][0], 0, fit["center_m"][1]]
            )
            # A large placeholder may not fit yet. An explicit refit can
            # recover, but must never claim the original layout was kept.
            self.prop["params"]["size"][0] = 15
            self.run_board(0, "--out", self.root / "tighter")
            detail = read(self.root / "tighter/stage.json")["sets"]["deck"]["detail"]
            self.assertIn("fit", detail["source_layout_error"])
            self.assertIsNone(detail["translation_m"])
            # An explicit pin is still a pin, even during a refit.
            self.prop.pop("zone")
            self.prop["at"] = [0, 0]
            self.assertIn("aisle", self.run_board(2, "--plan-only")["message"])

    def test_clock_survives_a_rate_change_but_continuation_is_explicit(self):
        self.world["environment"]["rain"] = dict(center=[0, 3, 0], size=[12, 6, 12], offset_s=1.5)
        self.run_board(0, "--out", self.out)
        first = read(self.previous)["sets"]["deck"]
        self.assertEqual((first["rain_in_s"], first["rain_out_s"]), (1.5, 2.25))
        self.board.update(fps=30, rain_after={"deck": 0.125})
        self.run_board(2, "--plan-only")
        self.run_board(2, "--plan-only", "--match", self.previous)
        n = self.root / "next"
        self.run_board(0, "--out", n, "--match", self.previous, "--carry")
        later = read(n / "stage.json")["sets"]["deck"]
        self.assertEqual((later["rain_in_s"], later["rain_out_s"]), (2.375, 2.975))
        self.assertEqual(Project(n / "sets/deck").scene.environment.rain.offset_s, 2.375)
        self.assertEqual(first["signature"], later["signature"])
        del self.board["rain_after"]
        reset = self.root / "reset"
        self.run_board(0, "--out", reset, "--match", n / "stage.json", "--carry")
        self.assertEqual(read(reset / "stage.json")["sets"]["deck"]["rain_in_s"], 1.5)

    def test_do_not_guess_a_missing_weather_clock_or_silently_change_the_set(self):
        self.run_board(0, "--out", self.out)
        for option in ({"deck": -1}, {"deck": "1"}, {"deck": False}, {"other": 0}, {"deck": 0}):
            self.board.update(rain_after=option)
            self.run_board(2, "--plan-only", "--match", self.previous, "--carry")
        for value in (True, -3, "0.5", 0.5):
            data = read(self.previous)
            data["sets"]["deck"]["rain_out_s"] = value
            write_json(self.previous, data)
            self.run_board(2, "--plan-only", "--match", self.previous, "--carry")

    def test_exact_sound_and_single_delivery(self):
        import wave

        path = self.root / "storm.wav"
        self.board.update(audio="storm.wav", deliver_portrait=False)
        for frames, code in ((35985, 2), (36000, 0)):
            with wave.open(str(path), "wb") as stream:
                stream.setparams((2, 2, 48000, frames, "NONE", ""))
                stream.writeframes(bytes(frames * 4))
            self.run_board(code, "--out", self.out)
        prod = read(self.out / "production.yaml")
        self.assertFalse(prod["portrait"])
        self.assertEqual(checksum(path), checksum(self.out / prod["audio"]))
        self.assertEqual(read(self.previous)["audio_sha256"], checksum(path))

    def register(self, role, image):
        f = self.root / (role + ".png")
        image.save(f)
        result = self.cli(
            0,
            "ref-add",
            self.root,
            f,
            "--role",
            role,
            "--origin",
            "authored",
            "--credit",
            "tests",
            "--use",
            "Measure surface or layout",
            "--bind",
        )
        return next(iter(result["scene_references"]))

    def test_public_schema_and_cpu_only(self):
        for kind in ("stage", "venue"):
            self.assertIn("schema", self.cli(0, "schema", kind))
        self.assertTrue(self.cli(0, "doctor", "--cpu")["ok"])
        self.board["title"] = "</script><script>1</script>"
        with patch("meridian.light.context", side_effect=AssertionError("GPU requested")):
            plan = self.run_board(0, "--plan-only")
            self.assertFalse(plan["rendered"])
            self.assertEqual({f.name for f in self.root.iterdir()}, {"deck.yaml", "board.yaml"})
            out = self.run_board(0, "--out", self.out)
        self.assertFalse(out["rendered"])
        self.assertEqual(plan["plan"], read(self.previous))
        self.assertNotIn(self.board["title"], (self.out / "Plan.html").read_text("utf-8"))
        self.assertEqual(read(self.out / "production.yaml")["coreslopper"], False)
        snap = read(self.out / "sets/deck/snapshot.json")
        for path, sha in snap["files"].items():
            self.assertEqual(checksum(self.out / "sets/deck" / path), sha)
        self.run_board(2, "--out", self.out)
        self.assertEqual(plan["plan"], read(self.previous))
        self.run_board(2, "--out", self.root / "nested", "--cache", self.root / "nested/cache")
        self.run_board(2, "--out", self.out, "--plan-only")

    def test_survey_and_swatch_only_copy_the_selected_references(self):
        key = self.register("scale", Image.new("RGB", (100, 100), "#ffffff"))
        swatch = Image.new("RGBA", (14, 15), "#7e4126")
        swatch.putpixel((6, 7), (200, 180, 210, 255))
        swatch.putpixel((0, 0), (0, 0, 0, 0))
        color = self.register("material", swatch)
        self.register("mood", Image.new("RGB", (10, 10), "#ffaaaa"))
        self.world["floor"]["survey"] = dict(source=key, corners=[[5, 5], [95, 5], [95, 95], [5, 95]])
        self.world["swatches"] = [dict(object="case", source=color, box=[2, 2, 12, 12])]
        del self.prop["at"]
        self.prop["pixel"] = [65, 50]
        self.run_board(0, "--out", self.out)
        plan = read(self.previous)["sets"]["deck"]
        self.assertEqual(set(plan["references"]), {color, key})
        self.assertEqual(plan["swatches"][0]["srgb"], "7e4126")
        np.testing.assert_allclose(plan["placements"]["case"]["center_m"], [2, 0], atol=1e-8)
        p = Project(self.out / "sets/deck", self.root / "cache")
        self.assertEqual(p.rig.ids["case"].params["color"], "7e4126")
        self.assertIn(color, p.rig.ids["case"].refs)
        self.assertEqual(len(list((p.root / "assets/references").iterdir())), 2)
        self.assertNotIn("color", read(self.root / "deck.yaml")["place"][0]["params"])
        self.world["floor"]["survey"]["source"] = color
        self.assertIn("pinned", self.run_board(2, "--plan-only")["message"])
        self.world["floor"]["survey"]["source"] = key
        s = self.world["swatches"][0]
        for patch_data, reason in [
            (dict(source=key), "material"),
            (dict(box=[0, 0, 2, 2]), "opaque"),
            (dict(box=[3, 3, 200, 7]), "outside"),
            (dict(field="wall"), "colour"),
        ]:
            self.world["swatches"] = [{**s, **patch_data}]
            self.assertIn(reason, self.run_board(2, "--plan-only")["message"])
        self.world["swatches"] = [s]
        (self.root / p.refs[color]["file"]).write_bytes(b"changed")
        self.run_board(2, "--plan-only")

    def test_continuity_matches_world_but_permits_new_shot_and_camera(self):
        self.run_board(0, "--out", self.out)
        previous = read(self.previous)
        self.take.update(shot="new", frames=27, yaw=-10)
        result = self.run_board(0, "--plan-only", "--match", self.previous)["plan"]
        self.assertEqual(result["matched"], ["deck"])
        self.assertEqual(result["sets"]["deck"]["placements"], previous["sets"]["deck"]["placements"])
        self.assertNotEqual(result["sets"]["deck"]["source"], previous["sets"]["deck"]["source"])
        self.prop["at"] = [1.1, 0]
        self.assertIn("differs", self.run_board(2, "--plan-only", "--match", self.previous)["message"])
        self.prop["at"] = [1, 0]
        self.world["environment"]["sun"] = [-1, 0.2, 1]
        self.assertIn("differs", self.run_board(2, "--plan-only", "--match", self.previous)["message"])
        f = self.root / "wrong.json"
        for sets in [
            None,
            {},
            {"deck": None},
            {"deck": {"signature": None}},
            {"deck": {"signature": "bad"}},
        ]:
            write_json(f, dict(version=1, sets=sets))
            self.assertIn("match", self.run_board(2, "--plan-only", "--match", f)["message"])

    def test_constraints_use_all_geometry_and_stop_partial_publication(self):
        self.prop.update(asset="kit.panel@1", yaw=0, params={"size": [0.6, 0.5, 0.05]})
        self.take.update(mode="hold", yaw=0, pitch=0, front_deg=5, must_see=["case:face"])
        self.run_board(0, "--plan-only")
        self.take["must_see"] = ["case:missing"]
        self.assertIn("landmark", self.run_board(2, "--plan-only")["message"])
        self.take["must_see"] = ["case:back"]
        self.run_board(3, "--out", self.out)
        self.take.update(yaw=175, must_see=[])
        self.run_board(3, "--out", self.out)
        self.take.update(yaw=0, radius=5)
        self.run_board(3, "--out", self.out)
        self.take.pop("radius")
        self.board["sets"]["other"] = "deck.yaml"
        self.board["shots"].append(dict(self.take, world="other", shot="fail", must_see=["case:back"]))
        self.run_board(3, "--out", self.out)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob(".stage-*")))

    def test_invalid_actions_and_placements(self):
        for data in [dict(count=3), dict(zone="back"), dict(prefab="cabinet"), dict(pixel=[2, 1])]:
            with self.assertRaises(ValueError):
                Venue.model_validate({**self.world, "place": [dict(self.prop, **data)]})
        self.take["actions"] = [dict(object="case", start=1, end=18)]
        with self.assertRaisesRegex(ValueError, "start"):
            Storyboard.model_validate(self.board)
        self.take["actions"][0]["end"] = 14
        self.assertIn("anchored", self.run_board(2, "--plan-only")["message"])
        self.take["actions"][0]["object"] = "missing"
        self.assertIn("unknown action", self.run_board(2, "--plan-only")["message"])
        self.take["actions"] = []
        self.world["floor"]["height"] = 0.2
        self.assertIn("ceiling", self.run_board(2, "--plan-only")["message"])
        self.world["floor"]["height"] = 5
        del self.prop["at"]
        self.prop["pixel"] = [20, 50]
        self.assertIn("survey", self.run_board(2, "--plan-only")["message"])
        self.board["sets"]["deck"] = "../evil.yaml"
        self.assertIn("relative", self.run_board(2, "--plan-only")["message"])

    def test_mounted_motion_clearance_and_overlap(self):
        write_yaml(
            self.root / "studio/prefabs/storage.yaml",
            dict(
                version=1,
                prefabs={
                    "parcel": [
                        dict(id="base", asset="kit.solid@1", params={"size": [1, 0.35, 1]}),
                        dict(
                            id="lid",
                            attach="base",
                            pos=[0, 0.2, 0],
                            asset="kit.solid@1",
                            params={"size": [1, 0.05, 1]},
                        ),
                    ]
                },
            ),
        )
        self.world.update(libraries=["storage"], place=[dict(id="case", prefab="parcel", at=[1.5, 0])])
        self.world["floor"]["keep_clear"] = [[-0.3, -5, 0.3, 5]]
        actions = [dict(object="case-lid", start=1, end=10, pos=[-1, 0, 0])]
        self.take.update(actions=actions)
        self.assertIn("aisle", self.run_board(2, "--plan-only")["message"])
        actions[0]["pos"] = [0, 0.3, 0]
        actions.append(dict(object="case-lid", start=8, end=17))
        self.assertIn("overlapping", self.run_board(2, "--plan-only")["message"])
        actions[-1]["start"] = 12
        plan = self.run_board(0, "--plan-only")["plan"]
        group = plan["sets"]["deck"]["placements"]["case"]
        self.assertAlmostEqual(group["sweep_m"][1][1] - group["upper_m"][1], 0.3, places=5)

    def test_carry_open_lid_keeps_the_base_fixed(self):
        write_yaml(
            self.root / "studio/prefabs/storage.yaml",
            dict(
                version=1,
                prefabs={
                    "parcel": [
                        dict(id="base", asset="kit.solid@1", params={"size": [1, 0.35, 1]}),
                        dict(
                            id="lid",
                            attach="base",
                            pos=[0, 0.2, 0],
                            asset="kit.solid@1",
                            params={"size": [1, 0.05, 1]},
                        ),
                    ]
                },
            ),
        )
        self.world.update(libraries=["storage"], place=[dict(id="case", prefab="parcel", at=[1.5, 0])])
        self.take.update(actions=[dict(object="case-lid", start=1, end=10, pos=[0.3, 0, 0])])
        self.run_board(0, "--out", self.out)
        first = read(self.previous)["sets"]["deck"]
        second = self.root / "next"
        self.take.update(actions=[])
        self.run_board(2, "--plan-only", "--carry")
        self.run_board(0, "--out", second, "--match", self.previous, "--carry")
        later = read(second / "stage.json")["sets"]["deck"]
        self.assertEqual(first["signature"], later["signature"])
        self.assertEqual(first["state_out"], later["state_in"])
        self.assertEqual(first["state_out"], later["state_out"])
        a = Project(self.out / "sets/deck").rig
        b = Project(second / "sets/deck").rig
        for k in ("case", "case-lid"):
            np.testing.assert_allclose(a.matrices(17)[k], b.matrices(0)[k])
            np.testing.assert_allclose(a.matrices(17)[k], b.matrices(17)[k])

    def test_pump_cutaway_holds_the_actual_handwheel_across_the_edit(self):
        cache = self.root / "cache"
        result = self.cli(
            0, "stage", HOME / "fixtures/pump-story.yaml", "--out", self.out, "--cache", cache
        )
        self.assertEqual((result["frames"], result["shots"]), (228, 4))
        plan = read(self.previous)
        self.assertEqual([r["film"] for r in plan["shots"]], [[0, 72], [72, 120], [120, 168], [168, 228]])
        self.assertEqual(plan["shots"][-1]["local"], [120, 180])
        self.assertEqual(plan["shots"][1]["actions"][0]["film"], [77, 114])
        self.assertEqual(plan["shots"][1]["effects"][0]["film"], [93, 112])
        for lens in plan["shots"][1]["lenses"].values():
            for name in ("intake:vent", "intake-wheel:handle"):
                self.assertGreaterEqual(lens["landmarks"][name]["margin"], 0.125)
                self.assertGreaterEqual(lens["landmarks"][name]["transmission"], 0.52)
        p = Project(self.out / "sets/intake-hall", cache)
        self.assertEqual(p.rig.fx.inspect(92)["relief"]["live"], 0)
        self.assertGreater(p.rig.fx.inspect(114)["relief"]["live"], 0)
        self.assertFalse(p.rig.fx.inspect(114)["relief"]["emitting"])
        rot = lambda name, i: p.rig.matrices(i)[name][:3, :3]
        for t in (114, 119, 120, 179):
            np.testing.assert_allclose(
                rot("intake-wheel", t), rot("intake-wheel", 0) @ RZ(np.radians(112)), atol=1e-7
            )
        np.testing.assert_allclose(
            rot("intake-needle", 179), rot("intake-needle", 0) @ RZ(np.radians(162)), atol=1e-7
        )
        for part in plan["sets"]["intake-hall"]["placements"].values():
            self.assertAlmostEqual(part["lower_m"][1], 0, places=6)
        for shot in plan["shots"]:
            self.assertEqual(set(shot["lenses"]), {"9x16", "16x9"})
        pre = self.cli(
            0,
            "produce",
            self.out / "production.yaml",
            "--strict",
            "--profile",
            "draft",
            "--plan-only",
            "--cache",
            cache,
        )
        self.assertFalse(pre["complete"])
        self.assertEqual(
            [seg["id"] for seg in pre["plan"]["edit"]["shots"]], [r["cut_id"] for r in plan["shots"]]
        )
        self.assertEqual(pre["plan"]["worlds"], {k: v["source"] for k, v in plan["sets"].items()})
        sequel = HOME / "fixtures/pump-return.yaml"
        self.assertIn(
            "opening pose", self.cli(2, "stage", sequel, "--plan-only", "--match", self.previous)["message"]
        )
        out = self.root / "sequel"
        self.cli(0, "stage", sequel, "--out", out, "--cache", cache, "--match", self.previous, "--carry")
        other = Project(out / "sets/intake-hall", cache).rig
        for part in ("intake", "intake-wheel", "intake-needle", "spare"):
            np.testing.assert_allclose(p.rig.matrices(179)[part], other.matrices(0)[part], atol=1e-8)
            np.testing.assert_allclose(p.rig.matrices(0)[part], other.matrices(163)[part], atol=1e-8)
        alt = self.cli(
            0,
            "stage",
            HOME / "fixtures/pump-fault.yaml",
            "--plan-only",
            "--cache",
            cache,
            "--match",
            self.previous,
        )["plan"]
        self.assertEqual(alt["matched"], ["control"])
        self.assertFalse(alt["sets"]["control"]["state_in"])
        self.assertEqual([e["kind"] for e in alt["shots"][0]["effects"]], ["sparks", "smoke"])
