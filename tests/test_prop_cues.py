"""Spatial instructions, table coordinates and actual beam visibility."""

import unittest
from types import SimpleNamespace

import numpy as np
from test_engine import Sandbox

from meridian.artdirection import Guide, condition, location, mentions
from meridian.design import design
from meridian.io import read, write, write_yaml
from meridian.lamp_placement import lower_envelope, probe
from meridian.layout import Floor, Footprint, PlacementGoal, arrange, overlap
from meridian.prop_cues import collect
from meridian.spec import Panel
from meridian.venue import Venue


def extract(*shots, guide=None, lookup=None):
    doc = SimpleNamespace(shots=[SimpleNamespace(text=t) for t in shots])
    review = []
    rows = collect(guide or Guide(), doc, "", lookup or {}, review)
    return rows, review


class Words(unittest.TestCase):
    def test_orders_languages_and_compound_nouns(self):
        for text in (
            "Unter der Schreibtischlampe liegt ein Buch. Rechts neben dem Buch steht eine Tasse mit Tee.",
            "Ein Buch liegt direkt unter der grünen Tischlampe. Die Tasse steht rechts vom Buch.",
            "A ledger rests under the desk lamp. A cup of tea is to the right of the ledger.",
            "Under a green lamp lies an old book. Right of the book sits a cup.",
        ):
            cues, review = extract(text)
            self.assertFalse(review)
            self.assertEqual(set(cues), {"ledger", "mug"})
            self.assertEqual(cues["ledger"]["kind"], "lit_by")
            self.assertEqual(cues["mug"]["source"], "ledger")
            self.assertEqual(cues["mug"]["side"], "right")
        self.assertEqual(location("Im Nachtarchiv", None, {}), "archive")
        self.assertEqual(condition("Im Nachtarchiv", Guide())["light"], "night")
        self.assertEqual(condition("Nachtarchiv", Guide(light="day"))["light"], "day")
        self.assertEqual(condition("Ein Nachttisch", Guide())["light"], "day")
        self.assertNotIn("ledger", mentions("Draußen wächst Buchs.")[0])
        self.assertIn("ledger", mentions("Nahaufnahme des abgewetzten Buchs.")[0])

    def test_depth_and_furniture_phrases(self):
        for direction, text in (
            ("front", "Vor dem Tisch steht ein hölzerner Hocker."),
            ("front", "A stool stands in front of the desk."),
            ("front", "In front of the desk stands a wooden stool."),
            ("front", "Ein Hocker vorm Tisch."),
            ("back", "Der Hocker steht hinterm Tisch."),
            ("back", "Behind the table is a stool."),
            ("right", "Rechts neben dem Tisch steht ein Hocker."),
            ("left", "A stool sits to the left of the desk."),
        ):
            cues, review = extract(text)
            self.assertFalse(review)
            self.assertEqual(cues["stool"]["source"], "table", text)
            self.assertEqual(cues["stool"]["side"], direction, text)
        for text in (
            "Hinterm Tisch steht kein Hocker.",
            "A stool is not in front of the table.",
            "A stool in the desk.",
            "The camera moves behind the desk.",
            "Vor dem Buch steht der Tisch.",
            "A stool next to the desk lamp.",
            "An empty room with no stool next to the desk.",
        ):
            self.assertFalse(extract(text)[0], text)

    def test_negation_nonlocal_nouns_and_supplied_phrases(self):
        for text in (
            "No book under the desk lamp.",
            "The book is not under the lamp.",
            "Die Kamera fährt unter die Lampe. Daneben ein Buch.",
            "Eine Tasse ohne Buch unter der Lampe.",
            "Unter der Lampe liegt kein Buch.",
            "Die Kamera steht neben dem Buch.",
            "Die Tasse steht nicht rechts neben dem Buch.",
            "Ohne Tasse neben dem Buch.",
        ):
            self.assertFalse(extract(text)[0], text)
        lookup = {("blue", "notebook"): "prop-a"}
        cues, _ = extract(
            "A blue notebook lies under the lamp. The mug sits beside the blue notebook.", lookup=lookup
        )
        self.assertEqual(set(cues), {"prop-a", "mug"})
        self.assertEqual(cues["mug"]["source"], "prop-a")
        self.assertNotIn("ledger", cues)

    def test_conflicts_loops_and_overrides(self):
        self.assertFalse(extract("A ledger under a lamp.", guide=Guide(auto_relations=False))[0])
        a, b = "Left of the book sits a mug.", "Right of the book sits a mug."
        cues, review = extract(a, b)
        self.assertFalse(cues)
        self.assertEqual(review[0]["issue"], "conflicting_placement")
        cues, review = extract(a, "A book beside the mug.")
        self.assertFalse(cues)
        self.assertEqual(review[0]["issue"], "cyclic_placement")
        settings = Guide(objects={"mug": dict(beside="ledger", side="left")})
        cues, review = extract(a, b, guide=settings)
        self.assertFalse(review)
        self.assertEqual(cues["mug"]["basis"], "guide")
        self.assertEqual(cues["mug"]["side"], "left")
        for bad in [
            {"mug": dict(beside="ledger", lit_by="lamp")},
            {"mug": dict(beside="ledger"), "ledger": dict(beside="mug")},
            {"mug": dict(side="right")},
            {"mug": dict(lit_by="lamp", count=2)},
            {"mug": dict(lit_by="ghost")},
            {"mug": dict(beside="ghost")},
        ]:
            with self.assertRaises(ValueError):
                Guide(objects=bad)


class Packing(unittest.TestCase):
    def test_only_the_named_pair_can_share_projected_space(self):
        table = Floor(size=(1.5, 1.3), height=1, gap=0.02)
        lamp = Footprint("lamp", (0.2, 0.48), at=(0, 0))
        book = Footprint("book", (0.18, 0.22), at=(0, 0.2))
        low = (-0.1, -0.24, 0.1, 0.02)
        link = {"book": PlacementGoal("lamp", (0, 0.2), low)}
        self.assertTrue(overlap(lamp.box(*lamp.at), book.box(*book.at), table.gap))
        with self.assertRaisesRegex(ValueError, "conflicts"):
            arrange(table, [lamp, book], 9)
        for group in ([book, lamp], [lamp, book]):
            result = arrange(table, group, 9, goals=link)
            self.assertEqual(result["book"], book.at)
        bad = Footprint("book", book.size, at=(0, 0.13))
        with self.assertRaisesRegex(ValueError, "conflicts"):
            arrange(table, [lamp, bad], 9, goals=link)
        stray = Footprint("stray", (0.02, 0.02), at=(0.05, 0.06))
        with self.assertRaisesRegex(ValueError, "conflicts"):
            arrange(table, [lamp, book, stray], 9, goals=link)
        reverse = Footprint("lamp", lamp.size)
        np.testing.assert_allclose(arrange(table, [book, reverse], 1, goals=link)["lamp"], (0, 0))

    def test_nearest_free_position_pins_and_reordering(self):
        table = Floor(size=(1.9, 1.3), height=1, gap=0.02)
        items = [
            Footprint("book", (0.24, 0.22)),
            Footprint("lamp", (0.22, 0.28), at=(0, 0)),
            Footprint("mug", (0.09, 0.11)),
            Footprint("ink", (0.075, 0.105), at=(0.22, 0.31)),
        ]
        goals = {
            "mug": PlacementGoal("book", (0.22, 0), either_side=True),
            "book": PlacementGoal("lamp", (0, 0.31)),
        }
        result = arrange(table, items, 21, goals=goals)
        self.assertEqual(result, arrange(table, items[::-1], 21, goals=goals))
        np.testing.assert_allclose(result["mug"], (-0.22, 0.31))
        goals["book"] = PlacementGoal("lamp", (0, 0.09))
        moved = arrange(table, items, 21, goals=goals)
        np.testing.assert_allclose(moved["book"], (0, 0.27))
        with self.assertRaisesRegex(ValueError, "cyclic"):
            arrange(table, items, 1, goals={**goals, "lamp": PlacementGoal("mug", (0, 0))})

    def test_round_foot_and_handle_use_physical_clearance(self):
        from meridian.prop_clearance import Clearance

        angles = np.arange(64) * (np.pi / 32)
        ring = np.column_stack([np.cos(angles), np.sin(angles)])
        lamp = Footprint("lamp", (0.2, 0.2), at=(0, 0))
        mug = Footprint("mug", (0.1, 0.1), at=(0.13, 0.13))
        broad = PlacementGoal("lamp", (0, 0), (-0.1, -0.1, 0.1, 0.1))
        mask = Clearance.between(broad, ring * 0.1, ring * 0.05, 0.01)
        self.assertTrue(overlap(lamp.box(0, 0), mug.box(*mug.at), 0.01))
        self.assertFalse(mask.blocked(mug.box(*mug.at), lamp.box(0, 0)))
        self.assertTrue(mask.blocked(mug.box(0.10, 0.10), lamp.box(0, 0)))
        self.assertIsNone(mask.depth(0.19))
        for x, z in np.random.default_rng(413).uniform(-0.19, 0.19, (250, 2)):
            band = mask.depth(x)
            blocked = mask.blocked(mug.box(x, z), lamp.box(0.0, 0.0))
            self.assertEqual(blocked, band is not None and band[0] < z < band[1])
            # The true inscribed circle cannot overlap any accepted placement.
            if not blocked:
                self.assertGreaterEqual(np.hypot(x, z), 0.16 - 1e-6)
        table = Floor(size=(1.0, 0.8), height=1, gap=0.01)
        for a, b in [(mug, lamp), (lamp, mug)]:
            p = arrange(table, [a, b], 5, clearances={("mug", "lamp"): mask})
            self.assertEqual(p["mug"], mug.at)
        # A handle pointing towards the base invalidates the diagonal gap.
        longer = Clearance.between(broad, 0.1 * ring, np.vstack([ring * 0.05, [-0.06, -0.06]]), 0.01)
        self.assertTrue(longer.blocked(mug.box(*mug.at), lamp.box(*lamp.at)))

    def test_joint_placement_preserves_pins_and_clear_zones(self):
        from dataclasses import replace

        from meridian.group_placement import pack

        table = Floor(size=(1.34, 0.759), height=1, gap=0.014)
        lamp = Footprint("lamp", (0.410, 0.238))
        book = Footprint("book", (0.231, 0.278))
        mug = Footprint("mug", (0.129, 0.090))
        beam = {"book": PlacementGoal("lamp", (-0.188, 0), (-0.028, -0.117, 0.205, 0.117))}
        near = {"mug": PlacementGoal("book", (0.216, 0))}

        def solve(t, parts):
            return pack(t, parts, 442, None, beam, near, {"lamp": "back-left"})

        result = solve(table, [book, mug, lamp])
        self.assertEqual(result, solve(table, [mug, lamp, book]))
        self.assertAlmostEqual(result["mug"][0] - result["book"][0], 0.216)
        self.assertLessEqual(abs(result["mug"][1] - result["book"][1]), 0.04 + 1e-7)
        self.assertGreaterEqual(abs(result["mug"][1] - result["lamp"][1]), 0.178 - 1e-7)
        fixed = replace(lamp, at=(0.1, 0.02))
        pinned = solve(table, [fixed, book, mug])
        self.assertEqual(pinned["lamp"], fixed.at)
        clear = table.model_copy(update={"keep_clear": [(-0.45, -0.03, -0.39, 0.02)]})
        placed = solve(clear, [fixed, book, mug])
        for item in (fixed, book, mug):
            self.assertFalse(overlap(item.box(*placed[item.name]), clear.keep_clear[0], clear.gap))

    def test_crossing_triangle_is_conservatively_kept(self):
        positions = np.array(
            [[0, 0, 0], [0.04, 0.4, 0.06], [0.01, 0.22, 0.11], [1, 0.5, 1], [1, 0.4, 0], [0, 0.6, 1]]
        )
        mesh = SimpleNamespace(v=positions, f=np.arange(6).reshape(2, 3))
        p = SimpleNamespace(rig=SimpleNamespace(static={"m": True}), nodes={"m": mesh})
        item = SimpleNamespace(ids=["m"])
        space = lower_envelope(p, item, {"m": np.eye(4)}, np.zeros(3), 0.08)
        self.assertEqual(space, (0, 0, 0.04, 0.11))
        p.rig.static["m"] = False
        self.assertIsNone(lower_envelope(p, item, {"m": np.eye(4)}, np.zeros(3), 0.08))

    def test_direct_witness_sees_an_occluder_and_the_cone(self):
        panel = Panel(pos=(0, 0.32, 0), aim=(0, 0, 0), size=(0.002, 0.002), radiance=(5, 5, 5))
        scene = SimpleNamespace(environment=SimpleNamespace(levels=lambda t: {}))
        project = SimpleNamespace(rig=SimpleNamespace(matrices=lambda t: {}), scene=scene)
        q = SimpleNamespace(p=project, trace=lambda a, b: (np.where(a[:, 0] > 0.001, 0.06, 2.0), None))
        row = dict(lower_m=[-0.23, 0, -0.23], upper_m=[0.23, 0.04, 0.23])
        full = probe(q, np.eye(4), np.zeros(3), row, panel, n=8)
        self.assertEqual(full["clear_rays"], 8**4 // 2)
        self.assertAlmostEqual(full["visibility"], 0.5)
        spot = panel.model_copy(update={"cone_deg": (17.0, 17.0)})
        tight = probe(q, np.eye(4), np.zeros(3), row, spot, n=8)
        self.assertLess(tight["relative_light"], full["relative_light"] * 0.2)
        self.assertGreater(tight["relative_light"], 0)


class Direction(Sandbox):
    def make(self, name, txt, config=None, *, draft=False):
        file = self.root / "Story.md"
        write(file, "# Study\n\n| Zeit | Bild |\n| --- | --- |\n" + txt + "\n")
        guide = self.root / "Direction.yaml"
        if config is not None:
            write_yaml(guide, config)
        out = self.root / name
        result = design(
            file,
            out,
            guide=guide if config is not None else None,
            cache=self.root / "cache",
            name="ablage",
            draft_only=draft,
            preview_height=0,
        )
        self.assertTrue(result["ok"], result.get("message"))
        return read(out / "design.json")

    def test_floor_and_desktop_measure_turned_envelopes(self):
        story = "| 0–1 | Vor dem Tisch steht ein Hocker. Hinter dem Buch liegt ein Bleistift. |"
        setting = dict(
            setting="interior",
            density="bare",
            objects={
                "table": dict(at=[0.35, -0.41], yaw=26),
                "stool": dict(yaw=-13),
                "ledger": dict(at=[0, 0], yaw=14),
                "pencil": dict(yaw=-12),
            },
        )
        report = self.make("floor", story, setting)
        floor = report["floor_plan"]
        self.assertFalse(report["analysis"]["review"])
        self.assertEqual(floor["items"]["table"]["center_m"], [0.35, -0.41])
        for item, deck, host, partner, side, gap in [
            ("stool", floor, "floor", "table", "front", 0.105),
            ("pencil", report["tabletops"]["table"], "table", "ledger", "back", 0.036),
        ]:
            relation = report["prop_neighbours"][item]
            self.assertEqual(relation["other"], partner)
            self.assertTrue(relation["matched"])
            self.assertEqual(relation["on"], host)
            self.assertEqual(relation["side"], side)
            self.assertAlmostEqual(relation["gap_m"], gap)
            a, b = deck["items"][item], deck["items"][partner]
            if side == "back":
                a, b = b, a
            self.assertAlmostEqual(a["lower_m"][2] - b["upper_m"][2], gap)
            self.assertAlmostEqual(a["center_m"][0], b["center_m"][0])
        off = self.make("off", story, dict(**setting, auto_relations=False), draft=True)
        self.assertNotIn("placement_cues", off["analysis"])

    def test_floor_pins_and_bad_pairings(self):
        story = "| 0–1 | Der Blick auf den Tisch. |"
        items = {"stool": dict(at=[-2.6, 0.41], beside="table", side="right"), "table": dict(at=[0, 0.41])}
        report = self.make("pins", story, dict(setting="interior", density="bare", objects=items))
        actual = report["prop_neighbours"]["stool"]
        self.assertFalse(actual["matched"])
        self.assertEqual(actual["center_m"], [-2.6, 0.41])
        self.assertEqual(actual["side"], "left")
        self.assertEqual(report["analysis"]["review"][0]["reason"], "off_target")
        for reason, pair in [
            ("different_supports", {"pencil": {"beside": "stool"}}),
            ("multiple_items", {"stool": {"beside": "table"}, "table": {"count": 2}}),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                self.make(reason, story, dict(setting="interior", density="bare", objects=pair), draft=True)

    def test_mesh_light_switch_reaches_the_staged_environment(self):
        story = "| 0–1 | Under the desk lamp lies a book. |"
        for name, enabled in (("lit", True), ("base", False)):
            self.make(name, story, dict(setting="interior", density="bare", sample_emitters=enabled))
            scene = read(self.root / name / "shoot/sets/set/studio/scene.yaml")
            env = scene["environment"]
            self.assertEqual("sample_emitters" in env, enabled)
            self.assertIs(env.get("sample_emitters", False), enabled)
        with self.assertRaises(ValueError):
            Guide.model_validate(dict(sample_emitters=1))

    def test_no_guide_light_and_neighbour_and_replay(self):
        story = (
            "| 0–2 | Die Kamera nähert sich dem Tisch im Nachtarchiv. Unter der Schreibtischlampe liegt ein Buch. "
            "Rechts neben dem Buch steht eine Tasse mit Tee. |\n"
            "| 2–4 | Detailfahrt entlang des abgewetzten Buchs. |\n"
            "| 4–7 | Nahaufnahme der Tasse mit Tee. |"
        )
        report = self.make("auto", story)
        self.assertFalse(report["analysis"]["review"])
        self.assertEqual(report["setting"], "archive")
        self.assertEqual(report["analysis"]["condition"]["light"], "night")
        self.assertEqual(report["objects"]["ledger"]["params"]["count"], 1)
        self.assertGreater(report["objects"]["ledger"]["params"]["wear"], 0.7)
        self.assertEqual(report["targets"]["shot-002"], "ledger")
        self.assertEqual(report["objects"]["mug"]["params"]["drink"], "tea")
        beam = report["prop_lighting"]["ledger"]
        self.assertTrue(beam["on_target"] and beam["overhang"])
        self.assertEqual(beam["axis_hit"]["object"], "ledger")
        self.assertTrue(beam["axis_hit"]["target"])
        self.assertGreater(beam["axis_hit"]["distance_m"], 0.2)
        self.assertGreaterEqual(beam["clearance_m"], 0.014 - 1e-6)
        self.assertAlmostEqual(beam["offset_m"], 0, places=5)
        self.assertEqual(beam["probe"]["rays"], 625)
        self.assertAlmostEqual(np.mean(beam["probe"]["grid"]), beam["probe"]["relative_light"])
        self.assertIn("table", report["tabletops"])
        self.assertGreater(beam["probe"]["relative_light"], 0.6)
        pair = report["prop_neighbours"]["mug"]
        self.assertTrue(pair["matched"])
        self.assertEqual(pair["side"], "right")
        self.assertAlmostEqual(pair["gap_m"], 0.036)
        replay = design(
            self.root / "auto/brief.json",
            self.root / "copy",
            guide=self.root / "auto/guide.yaml",
            cache=self.root / "cache",
            preview_height=0,
        )
        self.assertEqual(replay["signature"], report["stage"]["signature"])
        self.assertEqual(replay["prop_lighting"], report["prop_lighting"])
        off = self.make("off", story, dict(auto_relations=False))
        self.assertNotIn("prop_lighting", off)
        self.assertNotIn("prop_neighbours", off)
        self.assertNotEqual(off["stage"]["signature"], report["stage"]["signature"])

    def test_turning_a_table_and_a_named_lamp_preserves_local_intent(self):
        settings = dict(
            setting="interior",
            density="bare",
            auto_relations=False,
            objects=dict(
                table=dict(at=[0.2, 0.3], yaw=124.8, params=dict(depth=1.1)),
                desk=dict(kind="lamp", at=[-0.16, -0.16], yaw=19),
                journal=dict(kind="ledger", yaw=5, lit_by="desk", params=dict(count=1)),
                mug=dict(beside="journal", side="right", yaw=43),
            ),
        )
        report = self.make("tilt", "| 0–1 | Blick auf den Tisch. |", settings)
        self.assertTrue(report["prop_lighting"]["journal"]["on_target"])
        self.assertTrue(report["prop_neighbours"]["mug"]["matched"])
        self.assertGreater(report["prop_lighting"]["journal"]["probe"]["relative_light"], 0.45)
        venue = read(self.root / "tilt/venue.yaml")
        Venue.model_validate(venue)
        venue["environment"]["panels"] = []
        with self.assertRaisesRegex(ValueError, "exactly one panel"):
            Venue.model_validate(venue)

    def test_beam_follows_real_faces_at_a_difficult_angle(self):
        cfg = dict(
            setting="interior",
            density="bare",
            objects=dict(lamp=dict(yaw=-91.375), ledger=dict(yaw=9.905), mug=dict(yaw=123.95)),
        )
        story = "| 0–1 | Under the lamp lies a book. A mug is right of the book. |"
        report = self.make("oblique", story, cfg)
        self.assertTrue(report["prop_lighting"]["ledger"]["axis_hit"]["target"])
        self.assertTrue(report["prop_neighbours"]["mug"]["matched"])
        self.assertFalse(report["analysis"]["review"])
        self.assertEqual(report["objects"]["lamp"]["prefer_zone"], "back-left")

    def test_furniture_outside_the_beam_is_reported_without_repositioning(self):
        cfg = dict(
            setting="interior",
            density="bare",
            objects=dict(lamp=dict(at=[-0.3, 0]), ledger=dict(at=[0.3, 0], lit_by="lamp")),
        )
        info = self.make("far", "| 0–1 | A book on the table. |", cfg)
        beam = info["prop_lighting"]["ledger"]
        self.assertEqual(beam["center_m"], [0.3, 0])
        self.assertFalse(beam["on_target"] or beam["axis_hit"]["target"])
        self.assertIn("outside_beam_axis", [q.get("reason") for q in info["analysis"]["review"]])
        info = self.make(
            "high",
            "| 0–1 | Unter der Lampe steht eine Flasche. |",
            dict(setting="interior", density="bare", objects={"bottle": dict(params={"scale": 1.8})}),
        )
        self.assertEqual(info["prop_lighting"]["bottle"]["reason"], "above_light")
        self.assertIn("above_light", [q.get("reason") for q in info["analysis"]["review"]])

    def test_fixed_placements_disabled_lights_and_conflicting_hosts(self):
        story = "| 0–1 | A book lies under the lamp on the desk. |"
        for reason, items in [
            ("fixed_positions", dict(lamp=dict(at=[-0.3, -0.13]), ledger=dict(at=[0.3, 0]))),
            ("unlit", dict(lamp=dict(params=dict(lit=False)))),
            ("multiple_items", dict(lamp=dict(count=2))),
            ("ambiguous_lamp", dict(other=dict(kind="lamp"))),
            ("different_supports", dict(ledger=dict(on="drawers"), drawers={})),
        ]:
            cfg = dict(setting="interior", density="bare", objects=items)
            report = self.make(reason, story, cfg, draft=True)
            self.assertEqual(report["analysis"]["placement_cues"]["ledger"]["skipped"], reason)
            self.assertNotIn("lit_by", report["objects"]["ledger"])
        with self.assertRaisesRegex(ValueError, "unlit"):
            self.make(
                "fail",
                story,
                dict(objects=dict(lamp=dict(params=dict(lit=False)), ledger=dict(lit_by="lamp"))),
                draft=True,
            )
