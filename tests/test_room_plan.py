"""Scene meaning, shared topology and an offline handoff to the ordinary director."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from meridian.artdirection import Guide
from meridian.breakdown import breakdown
from meridian.catalog import recipe
from meridian.design import design
from meridian.geo import build
from meridian.io import read, write
from meridian.room_plan import FloorPlan
from meridian.scene_reading import understand

EXAMPLE = Path(__file__).resolve().parents[1] / "fixtures/rooms"


class RoomPlanTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_components_and_credits(self):
        path = self.root / "script.md"
        write(
            path,
            """# Fragmente
Im Flur ist die Stromversorgung abgeschaltet.

| Sekunden | Einstellung |
| --- | --- |
| 0–2 | Durch die offene Tür in den gefliesten Raum. Ein Gerätewagen mit rostigen Rädern. |
| 2–3 | Ein OP-Tisch mit geteilter Auflage. Darüber hängt die Operationsleuchte. |

## Bildnachweise
Ein Kleinflugzeug, eine Fotografin und drei Fenster.
| Autor | Sammlung |
| --- | --- |
| Ana | Nord |
""",
        )
        out = breakdown(path, self.root / "parts")
        d = read(out["report"])
        self.assertEqual(set(d["missing"]), {"geraetewagen", "op-tisch", "operationsleuchte"})
        self.assertEqual(d["objects"]["geraetewagen"]["parts"][0]["states"], ["rust"])
        self.assertEqual(d["reading"]["relations"][0]["target"], "op-tisch")
        self.assertEqual(d["reading"]["states"][0]["value"], "off")
        self.assertEqual(set(d["architecture"]["connections"]), {"entry"})
        self.assertEqual(d["needs_placement"], {"operationsleuchte": ["suspended"]})

    def test_explicit_and_independent_part(self):
        guide = Guide.model_validate({"props": {"cartmodel": {"words": ["Testwagen"]}}})
        from meridian.prop_library import PropEntry

        for line in ("Requisiten: Räder", "Ein Testwagen. Lose Räder liegen daneben."):
            entries = {**guide.props, "raeder": PropEntry(words=["Räder"])}
            cues = understand([(1, None, line)], entries, guide)
            self.assertFalse(cues["parts"])
            self.assertIn("raeder", entries)

    def test_shared_wall_and_free_aperture(self):
        rooms = {"main": {"size": [6, 6]}, "hallway": {"size": [4, 2], "at": [1, 4], "lining": "paper"}}
        cuts = {"entry": {"side": "front", "width": 1.68, "offset": 0.44}}
        spec = FloorPlan(
            rooms=rooms,
            openings=cuts,
            services={"heat": {"kind": "radiator", "side": "front", "width": 0.85}},
        )
        layout = spec.resolve()
        self.assertEqual(set(layout.links["entry"]), {"hallway", "main"})
        self.assertEqual(sum(bool(w.holes) for w in layout.walls), 1)
        self.assertGreater(abs(layout.fittings["heat"] - 0.44), 1.26)
        draw = recipe("room.plan@1").build
        v, f = build(draw, 33, **spec.model_dump())
        # Intersections of a +Z ray with the shared wall. A closed second skin
        # on the hallway side would be visible at eye height inside the aperture.
        triangles = v[f, :3]
        a, b, c = triangles[triangles[:, :, 2].min(1) > 2.7].transpose(1, 0, 2)

        def blocked(x, y):
            u, v = b - a, c - a
            dx, dy = x - a[:, 0], y - a[:, 1]
            det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
            nz = abs(det) > 1e-8
            i = (dx * v[:, 1] - dy * v[:, 0])[nz] / det[nz]
            j = (dy * u[:, 0] - dx * u[:, 1])[nz] / det[nz]
            z = a[nz, 2] + i * u[nz, 2] + j * v[nz, 2]
            return np.any((i >= 0) & (j >= 0) & (i + j <= 1) & (z < 3.35))

        self.assertFalse(blocked(0.35, 1.43))
        self.assertTrue(blocked(0.35, 2.77))
        self.assertTrue(blocked(1.72, 1.43))
        with self.assertRaisesRegex(ValueError, "overlapping openings"):
            FloorPlan(rooms=rooms, openings={**cuts, "other": {"room": "hallway", "side": "back"}})
        with self.assertRaisesRegex(ValueError, "shared door"):
            FloorPlan(rooms=rooms)
        with self.assertRaisesRegex(ValueError, "no clear wall"):
            FloorPlan(
                rooms=rooms,
                openings=cuts,
                services={"heat": {"kind": "radiator", "side": "front", "offset": 0.44}},
            )

    def test_replay_and_clearances(self):
        automatic = breakdown(EXAMPLE / "Storyboard.md", self.root / "automatic")
        # A book and a cabinet alone must not replace the two rooms by an archive.
        self.assertEqual(read(automatic["report"])["architecture"]["asset"], "room.plan@1")
        auto_set = design(automatic["report"], self.root / "auto-set", draft_only=True)
        shots = read(auto_set["report"])["analysis"]["beats"]
        self.assertEqual(
            [(b["architecture"], b["opening_view"]) for b in shots],
            [("entry", "through"), ("entry", "towards")],
        )
        chosen = breakdown(EXAMPLE / "Storyboard.md", self.root / "plan", guide=EXAMPLE / "Regie.yaml")
        report = read(chosen["report"])
        self.assertTrue(report["ready"])
        self.assertEqual(report["room_m"], [7.6, 6.4, 3.6])
        self.assertIn("<svg", (self.root / "plan" / "Auftrag.html").read_text("utf-8"))
        self.assertEqual(len(report["architecture"]["plan"]["openings"]), 3)
        dest = self.root / "draft"
        design(chosen["report"], dest, draft_only=True)
        venue = read(dest / "venue.yaml")
        shell = next(obj for obj in venue["objects"] if obj["id"] == "hall")
        self.assertEqual(shell["params"], report["architecture"]["plan"])
        self.assertEqual(len(venue["environment"]["panes"]), 2)
        self.assertTrue(venue["floor"]["keep_clear"])
        self.assertEqual(read(dest / "design.json")["targets"]["shot-001"], "hall:entry")

    def test_small_room_direct_and_via_breakdown(self):
        source = self.root / "small.md"
        write(
            source,
            """# Kleiner Raum
Raum 4 × 3,5 × 2,7 m. Die Stromversorgung ist abgeschaltet.

| Zeit | Einstellung |
| --- | --- |
| 0–2 | Die Lampe im gefliesten Raum. Durch die Tür in den Flur. |
""",
        )
        res = breakdown(source, self.root / "small-plan")
        self.assertEqual(read(res["report"])["room_source"], "storyboard")
        direct = design(source, self.root / "small-set", draft_only=True)
        venue = read(direct["venue"])
        self.assertEqual(venue["floor"]["size"], [4, 3.5])
        self.assertEqual(venue["floor"]["height"], 2.7)
        self.assertTrue(read(direct["report"])["analysis"]["condition"]["power_off"])
