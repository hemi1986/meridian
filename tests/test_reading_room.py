"""What an archive shot must be able to see in the final, reusable room."""

import unittest
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
from test_engine import Sandbox

from meridian import geo, room_check
from meridian.artdirection import Guide, compounds, describe, library
from meridian.catalog import builder_sources, recipe
from meridian.design import design
from meridian.generators import courtyard, reading
from meridian.generators.finishes import LEATHER
from meridian.io import HOME, read, write_yaml
from meridian.venue import Hall, ReadingHall

ROOM = "room.archive@1"
STREET = "city.courtyard@1"


def build(name=ROOM, **params):
    r = recipe(name)
    return geo.build(r.build, 736021, **r.schema(**params).model_dump())


def describe_room(*lines, **params):
    doc = SimpleNamespace(shots=[SimpleNamespace(text=t) for t in lines])
    return describe(doc, "", Guide(**params))


class Architecture(unittest.TestCase):
    def test_two_languages_distinguish_shelf_desk_and_window(self):
        for rows in [
            ("Bücherregal.", "Nahaufnahme des Karteifachs.", "Rechtes Fenster.", "Eingangstür."),
            ("Bookshelves.", "Close-up on the drawer-pull.", "Right window.", "Entrance."),
        ]:
            info = describe_room(*rows)
            self.assertEqual(info["setting"], "archive")
            self.assertEqual(info["architecture"]["asset"], ROOM)
            self.assertEqual(
                [x.get("architecture") for x in info["beats"]],
                ["shelves", "index", "right_window", "entrance"],
            )
            self.assertFalse(info["words"])
            self.assertFalse(info["review"])
        info = describe_room("Im Archiv steht ein Buch am linken Fenster.")
        self.assertIn("ledger", info["words"])
        self.assertNotIn("architecture", info["beats"][0])
        self.assertEqual(library()["variants"]["archive"]["hall"]["asset"], ROOM)

    def test_aliases_and_compounds(self):
        custom = {("steel", "drawer", "pulls"): "twin"}
        self.assertEqual(
            compounds("Steel drawer pulls. Book shelf.", custom), "Steel drawer pulls. bookshelf."
        )
        self.assertEqual(compounds("Card catalogue, drawer pulls.", {}), "card-catalog, drawer-pulls.")
        shot = describe_room("Look at the left window.", architecture="archive")
        self.assertEqual(shot["beats"][0]["architecture"], "left_window")

    def test_cues_overrides_negation_and_label_isolation(self):
        a = describe_room("Leere Regale im Lesesaal ohne Fenster und Beleuchtung.")
        self.assertEqual(
            a["architecture"], dict(asset=ROOM, fill=0, lamps=False, windows=False, courtyard=False)
        )
        a = describe_room(
            "Archive with empty shelves.", "Mappe „Ohne Fenster“.", "Blick zum linken Fenster."
        )
        self.assertEqual(a["architecture"]["fill"], 0)
        self.assertTrue(a["architecture"]["windows"])
        self.assertEqual(a["beats"][-1]["architecture"], "left_window")
        a = describe_room(
            "Archiv. Kein Fenster, aber die Regalwand.",
            windows=True,
            shelf_fill=1,
            shelf_lights=False,
            courtyard=False,
        )
        self.assertEqual(
            a["architecture"], dict(asset=ROOM, fill=1, lamps=False, windows=True, courtyard=False)
        )
        self.assertEqual(a["beats"][0]["architecture"], "shelves")
        a = describe_room("Archiv.", density="bare")
        self.assertFalse(a["architecture"]["courtyard"])
        self.assertEqual(a["architecture"]["fill"], 0)
        self.assertEqual(
            describe_room("Archiv.", architecture="works")["architecture"]["asset"], "room.works@2"
        )
        self.assertNotIn("architecture", describe_room("Eine Pumpe im Wasserwerk."))
        for opts, reason in [
            (dict(windows=False, courtyard=True), "courtyard"),
            (dict(architecture="works", shelf_fill=0.8), "shelf_fill"),
            (dict(setting="valley", shelf_lights=True), "hall options"),
            (dict(setting="shore", windows=False), "hall options"),
            (dict(setting="glasshouse", courtyard=False), "hall options"),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                describe_room("Archiv.", **opts)
        with self.assertRaisesRegex(ValueError, "windowless"):
            describe_room("Archive. Look at the left window.", windows=False)
        for opts in [
            dict(shelf_fill=-0.1),
            dict(shelf_fill=True),
            dict(shelf_fill=1.2),
            dict(windows="no"),
            dict(architecture="hotel"),
        ]:
            with self.assertRaises(ValueError):
                Guide(**opts)

    def test_legacy_defaults_and_dependency_boundaries(self):
        self.assertEqual(Hall().asset, "room.works@1")
        with self.assertRaises(ValueError):
            Hall(asset=ROOM)
        with self.assertRaises(ValueError):
            Hall(asset="room.works@2", fill=0.5)
        self.assertEqual(ReadingHall(asset=ROOM).fill, 0.78)
        self.assertTrue(
            {"generators/archive.py", "generators/letterpress.py", "generators/finishes.py"}
            <= set(builder_sources(reading.hall))
        )
        self.assertTrue(
            {"generators/civic.py", "generators/grove.py", "generators/joinery.py"}
            <= set(builder_sources(courtyard.court))
        )

    def test_footprint_stays_clear_including_caps_and_cornice(self):
        r = recipe(ROOM)
        for w, d, h, open_ in [(6, 6, 3.4, False), (8.8, 9.4, 3.78, True), (36, 60, 12, True)]:
            v, f = build(width=w, depth=d, height=h, windows=open_, fill=0.25)
            xyz = v[f, :3]
            a, b, c = xyz.transpose(1, 0, 2)
            self.assertTrue((np.einsum("ij,ij->i", np.cross(b - a, c - a), v[f, 3:6].mean(1)) > 0).all())
            # Test entire triangle intervals, not only individual vertices.
            low, high = xyz.min(1), xyz.max(1)
            lo = np.array([-w / 2, 0, -d / 2]) + 0.00001
            hi = np.array([w / 2, h - 0.44, d / 2]) - 0.00001
            self.assertFalse(np.any(np.all((low < hi) & (high > lo), axis=1)))
            spec = r.schema(width=w, depth=d, height=h, windows=open_)
            anchors = r.anchors(spec)
            self.assertEqual("left_window" in anchors, open_)
            self.assertEqual("right_window" in anchors, open_)
            for pos in reading.Plan(w, d, h).fixtures():
                self.assertGreater(pos[1], h - 0.44)
            if open_:
                self.assertEqual(anchors["left_window"].rot[1], 90)
                self.assertEqual(anchors["right_window"].rot[1], -90)

    def test_contents_do_not_rebuild_floor_or_frames(self):
        v, f = build(fill=0.72)
        a, b = build(fill=0.72)
        np.testing.assert_array_equal(v, a)
        np.testing.assert_array_equal(f, b)
        blank, _ = build(fill=0)
        self.assertGreater(np.count_nonzero(v[:, 11] == LEATHER), 100)
        self.assertFalse((blank[:, 11] == LEATHER).any())
        for part in (lambda v: v[:, 2] > -4.9, lambda v: v[:, 1] < 0.884):
            np.testing.assert_array_equal(blank[part(blank)], v[part(v)])

    def test_evening_windows_share_day_positions_and_stay_outside(self):
        v, f = build(STREET)
        night, g = build(STREET, night=True)
        np.testing.assert_array_equal(v[:, :6], night[:, :6])
        np.testing.assert_array_equal(f, g)
        self.assertLessEqual(v[:, 2].max(), 0)
        lit = night[:, 11] == courtyard.CABIN
        self.assertTrue(lit.any())
        self.assertTrue(np.all(v[lit, 11] == courtyard.GLASS))
        self.assertTrue(np.all(lit[f].all(1) == lit[f].any(1)))
        self.assertGreater((v[:, 11] == courtyard.grove.LEAF).sum(), 3000)


class Shots(Sandbox):
    def test_stage_and_openings_in_both_formats(self):
        target = self.root / "Set"
        cache = self.root / "Cache"
        result = design(
            HOME / "fixtures/nah/Lesesaal.md", target, cache=cache, name="lesesaal", preview_height=0
        )
        self.assertTrue(result["ok"])
        self.assertFalse(result["review"])
        self.assertEqual(result["views"], 0)
        plan = read(target / "design.json")
        self.assertEqual(plan["room_checks"], result["room_checks"])
        self.assertEqual(plan["targets"]["shot-001"], "hall:center")
        self.assertEqual(set(plan["architecture"]["exterior"]), {"court-east", "court-west"})
        self.assertEqual(len(plan["room_checks"]), 4)
        self.assertNotIn("drawers", plan["objects"])
        self.assertTrue(plan["prop_neighbours"]["stool"]["matched"])
        self.assertEqual(plan["analysis"]["placement_cues"]["stool"]["basis"], "context")
        self.assertEqual(plan["prop_neighbours"]["stool"]["side"], "front")
        self.assertEqual(plan["objects"]["table"]["params"]["joinery"], "timber")
        venue = read(target / "venue.yaml")
        self.assertEqual(venue["hall"]["asset"], ROOM)
        self.assertEqual(len(venue["environment"]["panes"]), 2)
        for row in result["room_checks"].values():
            for tag in ["landscape", "portrait"]:
                summary = row[tag]
                self.assertEqual(summary["frames"], 48)
                self.assertGreater(summary["minimum"], row["min_fraction"])
                self.assertNotIn("first_failures", summary)
                self.assertEqual(summary["rays_per_frame"], 391)
                if row["target"] == "right_window":
                    self.assertGreater(summary["court_minimum"], 0.05)
                    self.assertLessEqual(summary["court_minimum"], summary["minimum"])
        # Rotate a working camera halfway round. A silhouette check on the whole
        # room alone would still pass because the same object is in view.
        checks, view = room_check.inspect(target, cache, plan)
        self.assertEqual(checks, result["room_checks"])
        cam = view.p.rig.camera(168)
        back = replace(cam, ahead=-cam.ahead, right=-cam.right)
        bounds = room_check.owner_map(view)
        floor = reading.Plan(*plan["architecture"]["size_m"])
        probe = room_check.sample(view, bounds, floor, "right_window", back, room_check.grid(False))
        self.assertEqual(probe, (0, 0))
        owner = view.p.rig.camera
        view.p.rig.camera = lambda i, portrait=False: back if i == 168 and portrait else owner(i, portrait)
        checks, _ = room_check.inspect(target, cache, plan, view)
        warning = plan["analysis"]["review"][-1]
        self.assertEqual(
            (warning["shot"], warning["format"], warning["frame"], warning["issue"]),
            ("shot-004", "portrait", 168, "room_visibility"),
        )
        self.assertNotIn("first_failures", checks["shot-004"]["landscape"])

    def test_loose_cabinets_are_still_available(self):
        source = HOME / "fixtures/nah/Lesesaal.md"
        guide = self.root / "study.yaml"
        for name, cfg, count in (
            ("former", dict(architecture="works"), 2),
            ("camera", dict(shots={"shot-001": {"target": "drawers-002"}}), 2),
            ("one", dict(shots={"shot-001": {"target": "drawers:top"}}), 1),
            ("stand", dict(objects={"dossier": {"on": "drawers"}}), 1),
            ("seats", dict(objects={"drawers": {"count": 3}, "stool": {"zone": "back"}}), 3),
        ):
            write_yaml(guide, cfg)
            design(source, self.root / name, guide=guide, name="tisch", draft_only=True)
            plan = read(self.root / name / "design.json")
            self.assertEqual(plan["objects"]["drawers"]["count"], count, name)
            if name in ("former", "seats"):
                self.assertNotIn("beside", plan["objects"]["stool"])
            if name == "stand":
                self.assertEqual(plan["objects"]["dossier"]["support"], "drawers")

    def test_manual_target_and_absence_of_windows(self):
        guide = self.root / "wall.yaml"
        source = HOME / "fixtures/nah/Lesesaal.md"
        write_yaml(
            guide,
            dict(windows=False, courtyard=False, shots={"shot-004": dict(target="hall:entrance", pitch=7)}),
        )
        target = self.root / "closed"
        res = design(source, target, guide=guide, name="vault", draft_only=True)
        self.assertTrue(res["ok"])
        self.assertNotIn("room_checks", res)
        plan = read(target / "design.json")
        self.assertEqual(plan["targets"]["shot-004"], "hall:entrance")
        self.assertEqual(plan["lenses"]["shot-004"]["pitch"], 7)
        self.assertFalse(plan["architecture"]["exterior"])
        venue = read(target / "venue.yaml")
        self.assertFalse(venue["hall"]["windows"])
        self.assertFalse(venue["environment"].get("panes"))
        write_yaml(guide, dict(windows=False, shots={"shot-004": dict(target="hall:left_window")}))
        with self.assertRaisesRegex(ValueError, "no anchor"):
            design(source, self.root / "missing", guide=guide, draft_only=True, name="vault")
