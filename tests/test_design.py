"""Public contracts for deterministic sets and measured reference observations."""

import numpy as np
from PIL import Image
from test_engine import Sandbox

from meridian.artdirection import Guide
from meridian.design import design
from meridian.generators.landscape import Channel, channel
from meridian.io import HOME, checksum, read, write, write_yaml
from meridian.spec import Weather
from meridian.weather import lightning


class Design(Sandbox):
    def setUp(self):
        super().setUp()
        self.page = self.root / "story.md"
        self.guide = self.root / "guide.yaml"
        self.photo = self.root / "Study.png"
        self.dest = self.root / "set"
        write(
            self.page,
            "# Werkstatt </script>\n\n| Zeit | Bild |\n| --- | --- |\n"
            "| 0–1 | Nah an einer angeschlagenen Tonschale auf einer alten Werkbank. Keine Lampe. |\n",
        )
        pixels = np.zeros((50, 100, 3), dtype="uint8")
        pixels[:, :50] = [129, 53, 81]
        Image.fromarray(pixels).save(self.photo)
        self.rules = dict(
            density="bare",
            observations=[
                dict(
                    source="Study.png",
                    subjects=["table"],
                    samples=[dict(slot="clay", rect=[0, 0, 0.5, 1], strength=1)],
                    measurements=[
                        dict(
                            object="table",
                            field="width",
                            baseline=[[0, 0], [0, 1]],
                            span=[[0, 0], [1, 0]],
                            baseline_m=0.95,
                            assumption="Orthographic studio test, adjacent ruler.",
                        )
                    ],
                )
            ],
        )
        write_yaml(self.guide, self.rules)

    def test_from_pixels_to_venue_and_replay(self):
        result = self.cli(
            0, "design", self.page, "--out", self.dest, "--guide", self.guide, "--preview-height", "96"
        )
        self.assertTrue(result["staged"])
        self.assertEqual(result["views"], 1)
        self.assertFalse(result["rendered"])
        report = read(self.dest / "design.json")
        details = report["objects"]
        self.assertEqual(details["table"]["params"]["width"], 1.9)
        self.assertEqual(details["crock"]["params"]["color"], "813551")
        self.assertEqual(details["crock"]["params"]["wear"], 0.94)
        self.assertEqual(details["crock"]["support"], "table")
        self.assertNotIn("lamp", details)
        self.assertEqual(checksum(self.dest / report["views"][0]["file"]), report["views"][0]["sha256"])
        self.assertNotIn("Werkstatt </script>", (self.dest / "Design.html").read_text("utf8"))
        second = self.root / "again"
        design(self.dest / "brief.json", second, guide=self.dest / "guide.yaml", draft_only=True)
        self.assertEqual(read(second / "design.json")["files"], report["files"])
        with self.assertRaises(ValueError):
            design(self.page, self.dest)
        write(self.dest / "Storyboard.md", "edited")
        with self.assertRaisesRegex(ValueError, "changed since"):
            design(self.dest / "brief.json", self.root / "conflict")

    def test_reference_constraints_and_cli(self):
        self.assertIn("observations", self.cli(0, "schema", "design")["schema"]["properties"])
        self.assertIn("brook", self.cli(0, "design-library")["objects"])
        with self.assertRaises(ValueError):
            Guide(objects=dict(crock=dict(count=2, at=[1, 1])))
        with self.assertRaises(ValueError):
            Guide(observations=[dict(source="x", samples=[dict(slot="stone", rect=[0.6, 0, 0.4, 1])])])
        self.rules["objects"] = dict(table=dict(params=dict(width=2)))
        write_yaml(self.guide, self.rules)
        with self.assertRaisesRegex(ValueError, "single measurement"):
            design(self.page, self.dest, guide=self.guide)
        self.assertFalse(self.dest.exists())

    def test_no_project_code_needed_for_valley(self):
        src = HOME / "fixtures/valley/Storyboard.md"
        design(src, self.dest, name="ame", draft_only=True)
        plan = read(self.dest / "design.json")
        self.assertEqual(plan["frames"], 480)
        self.assertEqual(plan["targets"]["shot-004"], "house:inside")
        self.assertEqual(plan["targets"]["shot-002"], "brook:rapid")
        w = Weather.model_validate(plan["weather"])
        self.assertEqual(w.flashes[0].at_s, 2)
        self.assertLess(lightning(w, 1.8), lightning(w, 2.0))
        self.assertEqual(lightning(w, 3.8), 0)
        self.assertEqual(
            plan["objects"]["forest"]["params"]["course"], plan["objects"]["brook"]["params"]["course"]
        )
        _, height, radii = channel(Channel().model_dump(), np.linspace(-33, 33, 720))
        self.assertTrue((np.diff(height) < 0).all())
        self.assertTrue((radii > 0).all())
