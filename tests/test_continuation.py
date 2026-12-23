"""A new story may move the camera. It must leave the set untouched."""

from PIL import Image
from test_engine import Sandbox
from test_prop_library import credit

from meridian.design import design
from meridian.io import checksum, read, write, write_json, write_yaml
from meridian.project import Project
from meridian.staging import stage
from tools.make_oiler import make


def write_story(target, *rows, title="The next day"):
    text = "# " + title + "\n\n| Time | Picture |\n| --- | --- |\n"
    text += "".join(f"| {i}–{i + 1} | {row} |\n" for i, row in enumerate(rows))
    write(target, text)


class Reuse(Sandbox):
    def setUp(self):
        super().setUp()
        self.original = self.root / "production"
        self.next = self.root / "pickup"
        self.after = self.root / "episode"
        self.script = self.root / "text/a.md"
        self.guide = self.root / "notes.yaml"
        self.cache = self.root / "mesh"
        self.args = dict(cache=self.cache, preview_height=0)
        self.fixed = dict(**self.args, set_from=self.original)
        write_story(
            self.script,
            "An old ledger under a lamp on the workbench at night.",
            "Close-up of the ledger.",
            title="Old workshop",
        )

    def build(self):
        write_yaml(self.guide, dict(setting="workshop", density="bare"))
        result = design(self.script, self.original, name="first", guide=self.guide, **self.args)
        self.assertTrue(result["staged"])
        return result

    def test_new_words_new_clock_same_table_and_lamp(self):
        a = self.build()
        original = self.original / "design.json"
        old = checksum(original)
        write_story(self.script, "Detailaufnahme vom Buch.", title="Wiedersehen")
        output = self.cli(
            0,
            "design",
            self.script,
            "--id",
            "second",
            "--set-from",
            original,
            "--out",
            self.next,
            "--fps",
            "12",
            "--preview-height",
            "96",
            "--cache",
            self.cache,
        )
        self.assertTrue(output["reused_set"]["verified"])
        self.assertEqual(output["signature"], a["signature"])
        self.assertEqual(checksum(original), old)
        self.assertEqual(checksum(self.original / "venue.yaml"), checksum(self.next / "venue.yaml"))
        new = read(self.next / "design.json")
        self.assertEqual(new["reused_set"]["design_sha256"], old)
        self.assertEqual(new["reused_set"]["title"], "Old workshop")
        self.assertEqual(new["targets"], {"shot-001": "ledger"})
        self.assertEqual(new["analysis"]["condition"]["light"], "night")
        self.assertNotIn("fixed_condition", {t["issue"] for t in new["analysis"]["review"]})
        self.assertEqual(new["objects"], read(original)["objects"])
        self.assertIn("lamp", new["objects"])
        self.assertEqual(new["frames"], 12)
        plan = read(self.next / "shoot/stage.json")
        self.assertEqual(plan["matched"], ["set"])
        initial = read(self.original / "shoot/stage.json")["sets"]["set"]
        after = plan["sets"]["set"]
        self.assertNotEqual(initial["checks"], after["checks"])
        for field in ("signature", "floor", "surfaces", "placements", "lights_in", "objects", "triangles"):
            self.assertEqual(after[field], initial[field])
        self.assertTrue((self.next / new["views"][0]["file"]).is_file())
        self.original.rename(self.root / "unused")
        self.assertTrue(stage(self.next / "board.yaml", plan_only=True, cache=self.cache)["ok"])
        b = design(self.script, self.after, set_from=self.next, **self.args)
        self.assertTrue(b["reused_set"]["verified"])
        self.assertEqual(b["signature"], a["signature"])

    def test_photographic_evidence_follows_the_set_camera_marks_are_per_take(self):
        photo = self.script.parent / "Paper.png"
        Image.new("RGB", (37, 21), "#efe4dc").save(photo)
        obs = dict(source=photo.name, subjects=["ledger"], samples=[dict(slot="paper", rect=[0, 0, 1, 1])])
        write_yaml(self.guide, dict(setting="workshop", density="bare", observations=[obs]))
        first = design(self.script, self.original, guide=self.guide, **self.args)
        prior = read(self.original / "design.json")
        self.assertTrue(first["staged"])
        write_story(self.script, "Nah am Buch.", title="Einlage")
        board = self.root / "new"
        board.mkdir()
        Image.new("RGB", (200, 125), "blue").save(board / "Angle.png")
        write_yaml(
            self.guide,
            dict(
                observations=[
                    dict(
                        source="Angle.png",
                        screens=[
                            dict(shot="shot-001", format="landscape", point=[0.46, 0.49], target="ledger")
                        ],
                    )
                ]
            ),
        )
        photo.write_bytes(b"not a photograph any more")
        write(self.original / "secret.txt", "unlisted")
        b = design(self.script, self.next, images=board, guide=self.guide, **self.fixed)
        self.assertTrue(b["staged"])
        self.assertFalse((self.next / "secret.txt").exists())
        report = read(self.next / "design.json")
        self.assertEqual(report["palette"], prior["palette"])
        self.assertEqual(len(report["observations"]), 2)
        self.assertEqual(report["observations"][0], prior["observations"][0])
        self.assertEqual(report["stage"], prior["stage"])
        self.assertIn("composition_checks", report)
        self.assertEqual(len(read(self.next / "brief.json")["studies"]), 2)
        write_story(self.script, "The old lamp stands still.", title="Another insert")
        c = design(self.script, self.after, set_from=self.next, **self.args)
        self.assertTrue(c["staged"])
        self.assertNotIn("composition_checks", c)
        self.assertEqual(read(self.after / "design.json")["observations"], prior["observations"])
        self.assertEqual(read(self.next / "studio/studies.json"), read(self.after / "studio/studies.json"))
        for study in read(self.after / "brief.json")["studies"]:
            self.assertEqual(checksum(self.after / study["file"]), study["sha256"])

    def test_imported_prop_retains_its_name_anchor_and_provenance(self):
        model = make(self.root / "tin.mprop")
        prop = dict(words=["Motoröldose", "Oil can"], on="table", anchor="label", mesh=credit(model.name))
        write_yaml(self.guide, dict(setting="workshop", density="bare", props={"tin": prop}))
        write_story(self.script, "Nahaufnahme der Motoröldose.", title="Werkstatt")
        before = design(self.script, self.original, guide=self.guide, **self.args)
        self.assertTrue(before["staged"])
        model.rename(self.root / "retired.mprop")
        write_story(self.script, "Close-up of the oil can.", title="Blue")
        new = design(self.script, self.next, **self.fixed)
        self.assertTrue(new["staged"])
        report = read(self.next / "design.json")
        self.assertEqual(report["targets"]["shot-001"], "tin:label")
        self.assertEqual(report["props"], read(self.original / "design.json")["props"])
        self.assertEqual(read(self.next / "references.yaml"), read(self.original / "references.yaml"))
        self.assertEqual(new["signature"], before["signature"])
        self.assertIn("tin:label", Project(self.next / "shoot/sets/set", self.cache).rig.matrices(0))
        c = design(self.script, self.after, set_from=self.next, **self.args)
        self.assertTrue(c["reused_set"]["verified"])

    def test_external_record_cannot_change_inputs_or_update_existing_file(self):
        before = self.build()
        original = self.original / "set-proof.json"
        copy = self.root / "receipt.json"
        result = self.cli(0, "set-proof", self.original, "--cache", self.cache, "--out", copy)
        self.assertEqual(result["signature"], before["signature"])
        self.assertEqual(checksum(copy), checksum(original))
        self.assertEqual(read(self.original / "design.json")["set_proof"]["sha256"], checksum(original))
        self.assertGreater(result["anchors"], 0)
        self.assertIn("new JSON", self.cli(2, "set-proof", self.original, "--out", copy)["message"])
        with self.assertRaisesRegex(ValueError, "requires --set-from"):
            design(self.script, self.next, set_proof=copy)
        self.assertFalse(self.next.exists())

    def test_earlier_builders_are_admitted_only_for_byte_identical_models_and_anchors(self):
        from unittest.mock import patch

        from meridian.io import digest, revision

        before = self.build()
        proof = self.original / "set-proof.json"
        original = checksum(proof)
        first = checksum(self.original / "shoot/stage.json")
        write_story(self.script, "A brief view of the lamp.", title="Another shot")

        def changed(*files):
            return digest("a changed builder source", revision(*files))

        with patch("meridian.project.revision", side_effect=changed):
            rejected = design(self.script, self.next, **self.fixed)
            self.assertFalse(rejected["ok"])
            self.assertIn("physical set differs", rejected["message"])
            with self.assertRaisesRegex(ValueError, "studio revision"):
                from meridian.model_record import record

                record(self.original, self.root / "wrong-era.json", cache=self.cache)
            result = design(self.script, self.after, set_proof=proof, **self.fixed)
            self.assertTrue(result["staged"])
            self.assertNotEqual(before["signature"], result["signature"])
            witness = result["reused_set"]["model_check"]
            self.assertEqual(witness["signature"], result["signature"])
            self.assertEqual(witness["source_signature"], before["signature"])
            self.assertEqual(len(witness["revised"]), witness["models"])
            self.assertEqual(witness["sha256"], original)
            self.assertEqual(witness["anchors"], len(read(proof)["anchors"]))
            self.assertTrue(result["reused_set"]["verified"])
            self.assertEqual(read(self.after / "shoot/stage.json")["matched"], ["set"])
        self.assertEqual(checksum(proof), original)
        self.assertEqual(checksum(self.original / "shoot/stage.json"), first)

    def test_bad_evidence_is_never_an_override(self):
        self.build()
        file = self.root / "altered.json"
        for field, message in (
            ("attributes", "attributes"),
            ("indices", "indices"),
            ("auxiliary", "auxiliary"),
            ("key", "source keys"),
            ("anchor", "transform or anchor"),
            ("stage_sha256", "does not describe"),
        ):
            with self.subTest(field=field):
                record = read(self.original / "set-proof.json")
                entry = next(iter(record["models"].values()))
                if field == "anchor":
                    record["anchors"]["unknown"] = "0" * 64
                elif field == "stage_sha256":
                    record[field] = "0" * 64
                else:
                    entry[field] = "0" * 64
                write_json(file, record)
                with self.assertRaisesRegex(ValueError, message):
                    design(self.script, self.next, set_proof=file, **self.fixed)
                self.assertFalse(self.next.exists())

    def test_refuse_tampering_and_draft_without_a_matching_stage(self):
        self.build()
        write_story(self.script, "A close-up of the book.")
        old = self.original / "venue.yaml"
        content = old.read_bytes()
        old.write_bytes(content + b"\n")
        with self.assertRaisesRegex(ValueError, "changed venue.yaml"):
            design(self.script, self.next, **self.fixed)
        self.assertFalse(self.next.exists())
        old.write_bytes(content)
        file = self.original / "shoot/stage.json"
        prior = read(file)
        prior["sets"]["set"]["signature"] = "0" * 64
        write_json(file, prior)
        err = self.cli(2, "design", self.script, "--set-from", self.original, "--out", self.next)
        self.assertIn("source stage", err["message"])
        self.assertFalse(self.next.exists())
        design(self.script, self.after, guide=self.guide, draft_only=True)
        with self.assertRaisesRegex(ValueError, "fully staged"):
            design(self.script, self.next, set_from=self.after)

    def test_visible_mismatch_marks_a_failed_result_instead_of_accepting_another_set(self):
        self.build()
        path = self.original / "venue.yaml"
        old = read(path)
        # Even if the source manifest's file checksum is updated, the stage must match.
        old["environment"]["exposure"] = -3.2
        write_yaml(path, old)
        report = read(self.original / "design.json")
        report["files"]["venue.yaml"] = checksum(path)
        write_json(self.original / "design.json", report)
        result = design(self.script, self.next, **self.fixed)
        self.assertFalse(result["ok"])
        self.assertFalse(result["reused_set"]["verified"])
        self.assertFalse(read(self.next / "design.json")["staged"])
        self.assertIn("physical set differs", result["message"])
        self.assertFalse((self.next / "shoot").exists())

    def test_missing_props_or_physical_overrides_cannot_change_the_set(self):
        self.build()
        write_story(self.script, "An oil pump with a gauge on a rainy day.")
        with self.assertRaisesRegex(ValueError, "not in --set-from"):
            design(self.script, self.next, **self.fixed)
        write_story(self.script, "The ledger in daylight.", title="Returns")
        write_yaml(self.guide, dict(light="night"))
        with self.assertRaisesRegex(ValueError, "fixes the world"):
            design(self.script, self.next, guide=self.guide, **self.fixed)
        write_yaml(self.guide, dict(observations=[dict(source="item.png", subjects=["ledger"])]))
        with self.assertRaisesRegex(ValueError, "camera marks only"):
            design(self.script, self.next, guide=self.guide, **self.fixed)
        for option in ("draft_only", "protect_views"):
            with self.assertRaisesRegex(ValueError, "--set-from"):
                design(self.script, self.next, **{option: True}, **self.fixed)
        self.assertFalse(self.next.exists())
        b = design(self.script, self.next, **self.fixed)
        self.assertEqual(b["signature"], read(self.original / "design.json")["stage"]["signature"])
        self.assertIn("fixed_condition", {r["issue"] for r in b["review"]})
