"""Oblique references, guard rails and transfer into a real design."""

import unittest
from copy import deepcopy

import numpy as np
from PIL import Image
from test_engine import Sandbox

from meridian.artdirection import Observation
from meridian.io import checksum, read, write, write_yaml
from meridian.metrology import SQUARE, baseline, observe, transform


def project(x, y):
    # Independent perspective camera. A known tabletop recedes to the right.
    return [
        (0.081 + 0.912 * x + 0.048 * y) / (1.0 + 0.719 * x),
        (0.117 + 0.314 * x + 0.697 * y) / (1.0 + 0.719 * x),
    ]


def study():
    return dict(
        source="Study.png",
        planes=dict(
            tabletop=dict(
                corners=[project(*xy) for xy in SQUARE],
                width_m=2.5,
                height_m=1.2,
                basis="measured",
                assumption="Independent known dimensions of the table top.",
                checks=[
                    dict(
                        id="inlay",
                        span=[project(0.92, 0.1), project(0.92, 0.85)],
                        expected_m=0.9,
                        tolerance_m=0.005,
                    )
                ],
            )
        ),
        measurements=[
            dict(
                object="table",
                field="width",
                plane="tabletop",
                span=[project(0.1, 0.45), project(0.8, 0.45)],
            )
        ],
    )


class Projection(unittest.TestCase):
    def test_exact_plane_in_both_image_shapes(self):
        for size in [(1920, 1080), (1080, 1920)]:
            data = study()
            obs = Observation(**data)
            result = observe(size, obs)
            self.assertTrue(result["ok"])
            p = result["planes"]["tabletop"]
            np.testing.assert_allclose(
                transform(np.asarray(p["unit_to_image"]), SQUARE, "test"), obs.planes["tabletop"].corners
            )
            self.assertEqual(len(p["grid"]), 10)
            self.assertEqual(p["checks"][0]["delta_m"], 0.0)
            m = result["measurements"][0]
            self.assertEqual(m["value_m"], 1.75)
            self.assertEqual(m["endpoints_m"], [[0.25, 0.54], [2.0, 0.54]])
            self.assertGreater(m["shift_m"], 0)
            data["measurements"][0].pop("plane")
            data["measurements"][0].update(
                baseline=[project(0.2, 0.3), project(0.4, 0.3)],
                baseline_m=0.5,
                assumption="Use a local scale only.",
            )
            naive = baseline(size, Observation(**data).measurements[0])
            self.assertGreater(abs(naive["value_m"] - 1.75), 0.18)

    def test_random_oblique_views_and_finite_difference(self):
        rng = np.random.default_rng(16)
        data = study()
        size = (1280, 720)
        p = data["planes"]["tabletop"]
        p.pop("checks")
        for _ in range(50):
            angle = rng.uniform(-0.31, 0.31)
            c, s = np.cos(angle), np.sin(angle)
            d, e = rng.uniform(-0.24, 0.24, 2)

            def lens(x, y):
                a, b = (x - 0.5) * 0.51, (y - 0.5) * 0.41
                return [
                    0.5 + (a * c - b * s) / (1 + a * d + b * e),
                    0.5 + (a * s + b * c) / (1 + a * d + b * e),
                ]

            p["corners"] = [lens(*xy) for xy in SQUARE]
            x, y = rng.uniform(0.15, 0.83, (2, 2))
            if np.linalg.norm(x - y) < 0.12:
                continue
            data["measurements"][0]["span"] = [lens(*xy) for xy in (x, y)]
            result = observe(size, Observation(**data))
            value = result["measurements"][0]
            self.assertAlmostEqual(value["raw_m"], np.linalg.norm((x - y) * [2.5, 1.2]), places=7)
            self.assertFalse(value["extrapolated"])
        # Explicitly run every indicated one-pixel error again as independent inputs.
        shifts = []
        for i in range(6):
            for j in (0, 1):
                for sign in (-1, 1):
                    moved = deepcopy(data)
                    marks = moved["planes"]["tabletop"]["corners"] + moved["measurements"][0]["span"]
                    marks[i][j] += sign / size[j]
                    got = observe(size, Observation(**moved))["measurements"][0]
                    shifts.append(abs(got["raw_m"] - value["raw_m"]))
        self.assertAlmostEqual(max(shifts), value["shift_m"], places=7)

    def test_refuse_mixed_modes_degenerate_fit_and_horizon(self):
        for changed in (
            dict(plane="missing"),
            dict(baseline=[[0.1, 0.1], [0.3, 0.3]], baseline_m=0.5, assumption="Use two competing scales"),
            dict(allow_extrapolation="false"),
            dict(span=[[0.1, 0.4], [1.2, 0.9]]),
            dict(max_shift_m=-1.0),
        ):
            data = study()
            data["measurements"][0].update(changed)
            with self.assertRaises(ValueError):
                Observation(**data)
        for corners in (
            [[0.1, 0.1], [0.1, 0.9], [0.9, 0.9], [0.9, 0.1]],
            [[0.1, 0.1], [0.9, 0.9], [0.1, 0.9], [0.9, 0.1]],
            [[0, 0], [0.5, 0], [0.6, 0], [0, 0.8]],
            [[0, 0], [0.001, 0], [0.001, 0.8], [0, 0.8]],
        ):
            data = study()
            data["planes"]["tabletop"]["corners"] = corners
            with self.assertRaises(ValueError):
                observe((1920, 1080), Observation(**data))
        data = study()
        p = data["planes"]["tabletop"]
        p["checks"] = []
        p["corners"] = [[0.08, 0.05], [0.44, 0.36], [0.44, 0.64], [0.08, 0.95]]
        data["measurements"][0].update(span=[[0.42, 0.5], [0.93, 0.5]], allow_extrapolation=True)
        with self.assertRaisesRegex(ValueError, "horizon"):
            observe((1920, 1080), Observation(**data))

    def test_check_is_independent_and_outside_must_be_deliberate(self):
        data = study()
        p = data["planes"]["tabletop"]
        check = p["checks"][0]
        check["span"] = [p["corners"][0], p["corners"][1]]
        with self.assertRaisesRegex(ValueError, "independent"):
            Observation(**data)
        check.update(span=[project(1.09, 0.1), project(1.09, 0.85)])
        gauge = data["measurements"][0]
        gauge["span"] = [project(0.9, 0.35), project(1.3, 0.35)]
        for permit in (False, True):
            check["allow_extrapolation"] = gauge["allow_extrapolation"] = permit
            r = observe((1920, 1080), Observation(**data))
            self.assertEqual(len(r["errors"]), 0 if permit else 2)
            self.assertEqual(r["ok"], permit)
            self.assertTrue(r["measurements"][0]["extrapolated"])
            self.assertEqual(r["measurements"][0]["value_m"], 1.0)
        gauge["max_shift_m"] = 0.0001
        check["expected_m"] = 0.2
        failed = observe((1920, 1080), Observation(**data))
        self.assertFalse(failed["ok"])
        self.assertEqual(len(failed["errors"]), 2)
        self.assertEqual(failed["measurements"][0]["value_m"], 1.0)
        self.assertEqual(failed["planes"]["tabletop"]["checks"][0]["delta_m"], 0.7)


class Workflow(Sandbox):
    def setUp(self):
        super().setUp()
        self.page = self.root / "story.md"
        self.guide = self.root / "rules.yaml"
        self.image = self.root / "Study.png"
        self.out = self.root / "study.html"
        self.dest = self.root / "set"
        write(
            self.page,
            "# Papier\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Nah an der Tonschale auf einer alten Werkbank. |\n",
        )
        Image.new("RGB", (640, 360), "#9c8154").save(self.image)
        self.obs = study()
        self.obs["sha256"] = checksum(self.image)
        self.settings = dict(density="bare", observations=[self.obs])
        write_yaml(self.guide, self.settings)
        self.command = ["measure", self.image, "--guide", self.guide]
        self.design = ["design", self.page, "--guide", self.guide, "--out", self.dest, "--draft-only"]

    def test_cli_view_and_production_share_exact_measurement(self):
        p = self.obs["planes"]["tabletop"]
        p.update(basis="assumed", assumption="Panel </script> and beam")
        write_yaml(self.guide, self.settings)
        credit = self.root / "credits.json"
        write_yaml(
            credit.with_suffix(".yaml"),
            {
                "Study.png": dict(
                    role="scale", origin="authored", credit="Test </script>", use="Measure table width."
                )
            },
        )
        result = self.cli(0, *self.command, "--out", self.out, "--credits", credit.with_suffix(".yaml"))
        self.assertEqual(result["attribution"]["role"], "scale")
        text = self.out.read_text(encoding="utf-8")
        self.assertIn("data:image/png;base64,", text)
        self.assertNotIn("Panel </script>", text)
        self.assertNotIn("Test </script>", text)
        self.assertNotIn("/*APP*/", text)
        self.cli(0, *self.design)
        design = read(self.dest / "design.json")
        self.assertEqual(design["objects"]["table"]["params"]["width"], 1.75)
        self.assertIn("measurement", [i["issue"] for i in design["analysis"]["review"]])
        inspected = result["observations"][0]
        for k in ("measurements", "planes"):
            self.assertEqual(inspected[k], design["observations"][0][k])
        replay = self.root / "replay"
        self.cli(
            0,
            "design",
            self.dest / "brief.json",
            "--guide",
            self.dest / "guide.yaml",
            "--out",
            replay,
            "--draft-only",
        )
        self.assertEqual(design["files"], read(replay / "design.json")["files"])
        self.cli(2, *self.command, "--out", self.out)
        self.assertEqual(self.out.read_text(encoding="utf-8"), text)
        self.cli(2, *self.command, "--out", self.image)
        self.assertEqual(checksum(self.image), self.obs["sha256"])

    def test_refuse_wrong_reference_and_bad_control_before_geometry(self):
        self.obs["planes"]["tabletop"]["checks"][0]["expected_m"] = 0.52
        write_yaml(self.guide, self.settings)
        answer = self.cli(3, *self.command, "--out", self.out)
        self.assertTrue(self.out.is_file())
        self.assertFalse(answer["observations"][0]["ok"])
        self.assertIn("independent", self.cli(2, *self.design)["message"])
        self.assertFalse(self.dest.exists())
        Image.new("RGB", (641, 360), "#9c8154").save(self.image)
        for args in (self.design, self.command):
            self.assertIn("another image", self.cli(2, *args)["message"])

    def test_metadata_size_matches_complete_decode(self):
        from io import BytesIO

        from PIL import ImageOps

        from meridian.metrology import upright_size

        for ext in ("JPEG", "PNG", "TIFF", "WEBP"):
            for code in range(1, 9):
                with self.subTest(format=ext, orientation=code):
                    exif = Image.Exif()
                    exif[274] = code
                    payload = BytesIO()
                    Image.new("RGB", (381, 219), "white").save(payload, format=ext, exif=exif)
                    with Image.open(BytesIO(payload.getvalue())) as src:
                        expected = ImageOps.exif_transpose(src).size
                    with Image.open(BytesIO(payload.getvalue())) as src:
                        self.assertEqual(upright_size(src), expected)
                        if ext == "JPEG":
                            self.assertIsNotNone(src.fp)
                        ImageOps.exif_transpose(src, in_place=True)
                        self.assertEqual(src.size, expected)

    def test_upright_dimensions_and_ratio_may_share_the_same_study(self):
        image = self.root / "landscape.jpg"
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "do not copy this metadata"
        Image.new("RGB", (320, 180), "#888850").save(image, exif=exif)
        self.obs["sha256"] = checksum(image)
        self.obs["measurements"].append(
            dict(
                object="second",
                field="depth",
                span=[[0, 0], [1, 0]],
                baseline=[[0, 0], [0, 1]],
                baseline_m=0.8,
                assumption="Known adjacent scale.",
            )
        )
        write_yaml(self.guide, self.settings)
        self.cli(2, "measure", image, "--guide", self.guide)
        r = self.cli(0, "measure", image, "--source", "Study.png", "--guide", self.guide, "--out", self.out)
        self.assertEqual(r["upright_size"], [180, 320])
        plane, ratio = r["observations"][0]["measurements"]
        self.assertEqual(plane["value_m"], 1.75)
        self.assertEqual(ratio["value_m"], 0.45)
        self.assertNotIn("plane", ratio)
        import base64
        import io
        import re

        data = re.search(r"base64,([^\x22]+)", self.out.read_text("utf8")).group(1)
        with Image.open(io.BytesIO(base64.b64decode(data))) as im:
            self.assertEqual(im.size, (180, 320))
            self.assertFalse(im.getexif())
