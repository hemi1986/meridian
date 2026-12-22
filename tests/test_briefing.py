"""An agent can start with one timed table and local photographic studies."""

from PIL import Image
from test_engine import Sandbox

from meridian.briefing import load_brief, parse, prepare
from meridian.io import read, write, write_yaml
from meridian.staging import stage


class Preparation(Sandbox):
    def setUp(self):
        super().setUp()
        self.out = self.root / "draft"
        self.path = self.root / "Storyboard.md"
        self.image = self.root / "photo.png"
        Image.new("RGB", (64, 21), (11, 43, 177)).save(self.image)
        self.md = "# Test <script>\n\n| Time | Picture |\n| --- | --- |\n| 0–0.12 | First shot |\n| 0,12–0:00.48 | Next shot |\n"
        write(self.path, self.md)
        self.credits = self.root / "credits.yaml"
        self.credit = dict(role="lighting", origin="supplied", credit="Test", use="Compare blue highlights")
        write_yaml(self.credits, {"photo.png": self.credit})

    def test_scaffold_no_guessed_rights_or_targets(self):
        result = self.cli(0, "brief", self.path, "--out", self.out)
        self.assertFalse(result["ready"])
        self.assertEqual((result["shots"], result["frames"], result["studies"]), (2, 12, 1))
        doc = load_brief(self.out / "brief.json")
        self.assertEqual([beat.frames for beat in doc.shots], [(0, 3), (3, 12)])
        self.assertEqual(doc.studies[0].highlights, "0b2bb1")
        self.assertEqual(read(self.out / "studio/studies.json"), {})
        self.assertNotIn("<script>", (self.out / "Brief.html").read_text("utf8"))
        self.cli(2, "brief", self.path, "--out", self.out)
        with self.assertRaisesRegex(ValueError, "changed since"):
            write(self.out / "Storyboard.md", self.md + "extra")
            load_brief(self.out / "brief.json")

    def test_contract_joins_role_timing_and_actual_assignment(self):
        result = prepare(self.path, self.out, credits=self.credits)
        self.assertEqual(result["unassigned"], [])
        doc = load_brief(result["brief"])
        key = doc.studies[0].id
        board = read(result["board"])
        board["shots"][0]["refs"] = [key]
        for s in board["shots"]:
            s.update(target="box", arc=0, pitch_arc=0)
        venue = read(result["venue"])
        venue.update(objects=[dict(id="box", asset="kit.solid@1")])
        write_yaml(result["venue"], venue)

        def run():
            write_yaml(result["board"], board)
            return stage(result["board"], plan_only=True)["plan"]

        self.assertEqual(run()["brief"]["assigned"], [key])
        board["shots"][1]["frames"] += 1
        with self.assertRaisesRegex(ValueError, "shot 2"):
            run()
        board["shots"][1]["frames"] -= 1
        board["shots"][0]["refs"] = []
        with self.assertRaisesRegex(ValueError, "assign these studies"):
            run()
        board["omit_studies"] = {key: "Incorrect time of day"}
        self.assertEqual(run()["brief"]["omitted"], board["omit_studies"])
        Image.new("RGB", (64, 21), (11, 43, 175)).save(self.out / doc.studies[0].file)
        with self.assertRaisesRegex(ValueError, "changed since"):
            run()

    def test_boundaries_and_no_content_execution(self):
        _, rows = parse(self.md.replace("First shot", r"First \| shot"), 25)
        self.assertEqual(rows[0].text, "First | shot")
        for value in ["0,14–0:00.48", "0,12-0:60", "0,12–0:00.05", "0,12 to 1", "1–2 | more"]:
            with self.assertRaises(ValueError):
                parse(self.md.replace("0,12–0:00.48", value), 24)
        for change in (
            dict(origin="cloud-model"),
            dict(sha256="0" * 64),
            dict(role="mesh"),
            dict(rights="own"),
        ):
            write_yaml(self.credits, {"photo.png": {**self.credit, **change}})
            with self.assertRaises(ValueError):
                prepare(self.path, self.out, credits=self.credits)
            self.assertFalse(self.out.exists())
        Image.new("RGB", (64, 21), (11, 43, 177)).save(self.root / "duplicate.png")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            prepare(self.path, self.out)
        self.assertFalse(self.out.exists())
