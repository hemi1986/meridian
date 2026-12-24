"""Small offline regression set for discovery, construction and portable replay."""

import tempfile
import unittest
from pathlib import Path

import jsonschema
import numpy as np

from meridian.breakdown import breakdown
from meridian.design import design
from meridian.forge import Prop
from meridian.io import checksum, read, write, write_json, write_yaml
from meridian.kit import Kit, build_prop, kit_schema

EXAMPLE = Path(__file__).resolve().parents[1] / "fixtures/workshop"


class SceneKit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_inventory_and_offline_replay(self):
        r = breakdown(EXAMPLE / "Storyboard.md", self.root / "before")
        plan = read(r["report"])
        self.assertFalse(r["ready"])
        self.assertEqual(set(r["missing"]), {"lochwand", "tischventilator"})
        self.assertEqual(r["needs_placement"], {"lochwand": ["wall"]})
        self.assertEqual(plan["room_m"], [8, 7, 3.8])
        self.assertEqual(plan["room_source"], "storyboard")
        self.assertEqual(plan["objects"]["table"]["modifiers"]["wear"], 0.82)
        self.assertEqual(plan["objects"]["lochwand"]["priority"], "background")
        fan = plan["objects"]["tischventilator"]
        self.assertEqual((fan["priority"], fan["support"]), ("hero", "table"))
        self.assertEqual(fan["shots"], ["shot-001", "shot-002", "shot-003"])
        self.assertEqual(plan["shots"][1]["target"], "tischventilator")
        plan.update(ready=True, missing=[])
        write_json(r["report"], plan)
        with self.assertRaisesRegex(ValueError, "needs a mesh.*tischventilator"):
            design(r["report"], self.root / "blocked", draft_only=True)
        self.assertFalse((self.root / "blocked").exists())

        done = breakdown(r["brief"], self.root / "ready", guide=EXAMPLE / "Regie.yaml")
        self.assertTrue(done["ready"])
        self.assertNotIn(".kit.yaml", done["guide"].read_text("utf-8"))
        shot = design(done["report"], self.root / "draft", draft_only=True)
        report = read(shot["report"])
        self.assertEqual(report["targets"]["shot-002"], "tischventilator:hub")
        self.assertEqual(
            report["props"]["tischventilator"]["sha256"],
            read(done["report"])["objects"]["tischventilator"]["model"]["sha256"],
        )
        bad = read(done["report"])
        bad["brief_sha256"] = "0" * 64
        write_json(done["report"], bad)
        with self.assertRaisesRegex(ValueError, "brief differ"):
            design(done["report"], self.root / "stale", draft_only=True)

    def test_unseen_subjects_and_local_negation(self):
        path = self.root / "source.md"
        write(
            path,
            """# <script>Untrusted</script>
Room 7 x 9 x 4 m.
Background: signal flag, dials
| Time | Direction |
| --- | --- |
| 0-2 | A rusty desk radio sits on the workbench, without a telescope. |
| 2-4 | Close-up of the desk radio. |
""",
        )
        result = breakdown(path, self.root / "analysis")
        data = read(result["report"])
        self.assertEqual(set(result["missing"]), {"desk-radio", "signal-flag", "dials"})
        self.assertEqual(data["objects"]["desk-radio"]["support"], "table")
        self.assertEqual(data["objects"]["desk-radio"]["priority"], "hero")
        self.assertEqual(data["objects"]["signal-flag"]["priority"], "background")
        self.assertNotIn("telescope", data["objects"])
        self.assertIn("telescope", data["excluded"])
        self.assertNotIn("<script>", result["viewer"].read_text("utf-8"))

    def test_street_inventory_does_not_invent_a_room(self):
        source = self.root / "street.md"
        write(
            source,
            """# Spätschicht
Freitagabend. Der Regen ist gerade vorbei. In der Großstadt weht der Wind.

| Zeit | Bild |
| --- | --- |
| 0–2 | Die nasse Straße bei Nacht. Gebrochene Lichtstreifen auf der Fahrbahn. |
| 2–4 | Näher am Bordstein. Eine türkise Limousine fährt an den Häusern vorbei. |
| 4–5 | Eine Böe erfasst die Fahnen. Am Schluss stehen sie still. |
""",
        )
        result = breakdown(source, self.root / "street")
        report = read(result["report"])
        self.assertEqual(report["setting"], "exterior")
        self.assertIsNone(report["room_m"])
        self.assertNotIn("setting", read(result["guide"]))
        self.assertIn("unresolved_exterior", [row["issue"] for row in report["review"]])
        self.assertEqual(
            set(report["objects"]), {"strasse", "fahrbahn", "bordstein", "limousine", "fahnen"}
        )
        self.assertEqual(report["shots"][1]["target"], "limousine")
        self.assertEqual(report["condition"]["light"], "night")
        self.assertTrue(report["condition"]["after_rain"])
        self.assertFalse(report["condition"]["rain"])
        broken = [r["word"] for r in report["reading"]["states"] if "broken" in r.get("states", [])]
        self.assertEqual(broken, ["lichtstreifen"])
        self.assertIn("Außenkulisse offen", result["viewer"].read_text("utf8"))
        with self.assertRaisesRegex(ValueError, "unresolved exterior"):
            design(result["report"], self.root / "bad", draft_only=True)

    def test_exterior_remains_open_without_missing_models(self):
        from meridian.sourcing import acquire

        source = self.root / "outside.md"
        write(
            source,
            "# Night\nOutdoors. The rain is over.\n| Time | Shot |\n| --- | --- |\n| 0-1 | Wind. |\n",
        )
        result = breakdown(source, self.root / "outside")
        self.assertFalse(result["ready"])
        self.assertEqual(result["missing"], [])
        self.assertIsNone(read(result["report"])["shots"][0]["target"])
        self.assertFalse(acquire(result["report"], self.root / "again")["ready"])
        guide = self.root / "inside.yaml"
        write_yaml(guide, dict(version=1, setting="interior", props={"fan": {"words": ["Wind"]}}))
        revised = breakdown(result["brief"], self.root / "explicit", guide=guide)
        self.assertEqual(read(revised["report"])["setting"], "interior")
        self.assertEqual(revised["missing"], ["fan"])

    def test_repeated_builds_and_overrides(self):
        path = EXAMPLE / "Ventilator.kit.yaml"
        jsonschema.validate(read(path), kit_schema())
        a = build_prop(path, self.root / "a.mprop")
        b = build_prop(path, self.root / "b.mprop")
        self.assertEqual(a["sha256"], checksum(b["file"]))
        c = build_prop(path, self.root / "c.mprop", ["tilt=5", "spokes=16"])
        self.assertNotEqual(a["sha256"], c["sha256"])
        self.assertEqual(a["instances"] - c["instances"], 32)
        model = Prop(c["file"])
        self.assertAlmostEqual(model.info.anchors["hub"].rot[0], 5)
        self.assertGreaterEqual(a["lower"][1], -1e-6)
        np.testing.assert_allclose(model.info.anchors["foot"].pos, [0, 0, 0])
        with self.assertRaisesRegex(ValueError, "declared parameter"):
            build_prop(path, self.root / "bad.mprop", ["typo=42"])

    def test_geometry_guards(self):
        box = dict(finish="metal", shape=dict(kind="box", size=[0.1] * 3))
        many = dict(kind="radial", count=80)
        for parts, issue in [
            (dict(a=dict(parent="b", **box), b=dict(parent="a")), "cyclic"),
            (dict(a=dict(repeat=many), b=dict(parent="a", repeat=many, **box)), "4096"),
            (dict(a=dict(parent="absent", **box)), "unknown parent"),
            (
                dict(
                    a=dict(
                        finish="metal",
                        shape=dict(kind="extrude", depth=0.1, outline=[[0, 0], [1, 1], [0, 1], [1, 0]]),
                    )
                ),
                "must not cross",
            ),
        ]:
            with self.subTest(issue=issue):
                data = dict(
                    version=1,
                    title="Fault",
                    finishes=dict(metal=dict(surface="brass", color="aabbcc")),
                    parts=parts,
                )
                f = self.root / "bad.kit.yaml"
                write_yaml(f, data)
                with self.assertRaisesRegex(ValueError, issue):
                    build_prop(f, self.root / "bad.mprop")
                self.assertFalse((self.root / "bad.mprop").exists())
        data["parts"] = dict(a=dict(repeat=many, **box))
        with self.assertRaisesRegex(ValueError, "unique parent"):
            Kit.model_validate(dict(**data, anchors=dict(b=dict(parent="a")))).layout()
