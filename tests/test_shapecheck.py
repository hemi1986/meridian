"""Independent pinhole projections, moving control points and held-out silhouettes."""

import json
from pathlib import Path

import numpy as np
from PIL import Image
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model, cutout, with_shapes

from meridian.io import checksum, read, write_yaml
from meridian.shapecheck import ShapeCheck, metrics


def rectangle(tall=False):
    w, h = (180, 320) if tall else (320, 180)
    f = 0.5 * h / np.tan(np.deg2rad(23))
    y, x = np.indices((h, w))
    px, py = (x + 0.5 - w / 2) * 2 / f, (h / 2 - y - 0.5) * 2 / f
    return (px >= -0.58) & (px <= 0.5) & (np.abs(py) <= 0.12)


class ShapeTests(Sandbox):
    def make(self, edit=None):
        file = self.root / "assets/references/model.glb"
        file.parent.mkdir(parents=True)
        create_model(file, edit)
        self.story = make_scene(self.root, file, [actor()], 25, role="mesh")
        self.story["title"] = "Example </script> & color"
        self.plan = self.root / "plan.yaml"
        self.request = dict(version=1, subjects=["hinge"], marks={}, views=[])

    def bind(self, mask, *, alpha=False, **changes):
        n = len(self.request["views"])
        name = f"r{len(self.story['references']):08d}"
        path = self.root / f"assets/references/{name}.png"
        gray = Image.fromarray(mask.astype(np.uint8) * 255)
        if alpha:
            img = Image.new("RGB", gray.size, "#A7A7A7")
            img.putalpha(gray)
        else:
            img = gray
        img.save(path)
        key = self.root / "references.yaml"
        manifest = read(key)
        manifest["references"].append(
            dict(id=name, file=path.relative_to(self.root).as_posix(), kind="image")
        )
        write_yaml(key, manifest)
        self.story["references"][name] = dict(
            origin="authored",
            role="geometry",
            rights="study",
            credit="Generated test",
            use="External, known silhouette.",
            sha256=checksum(path),
        )
        view = dict(
            id=f"check-{n}",
            reference=name,
            frame=0,
            channel="alpha" if alpha else "mask",
            scope="isolated",
            purpose="holdout",
            min_iou=1,
            max_contour_px=0,
        )
        view.update(changes)
        self.request["views"].append(view)
        return view

    def execute(self, expected, folder="check"):
        write_yaml(self.file, self.story)
        write_yaml(self.plan, self.request)
        return self.cli(expected, "shape-check", self.root, self.plan, "--out", self.root / folder)

    def pin(self):
        return self.cli(0, "inspect", self.root, "--frame", 0, "--height", 180, "--pixel", 196, 97)[
            "surfaces"
        ]["samples"][0]["pin"]

    def test_authored_names_are_escaped_metadata_and_never_used_for_shading(self):
        def named(doc, add):
            doc["materials"][0]["name"] = "Seam </script>"

        self.make(named)
        pick = self.cli(0, "inspect", self.root, "--frame", 0, "--height", 180, "--pixel", 196, 97)[
            "surfaces"
        ]["samples"][0]
        self.assertEqual(pick["material_name"], "Seam </script>")
        self.assertEqual(pick["material"], "glTF[0]")
        self.request["marks"]["tip"] = pick["pin"]
        self.bind(rectangle(), points=dict(tip=[196, 97]), max_point_px=0.01)
        out = self.execute(0)
        row = read(Path(out["report"]))["views"][0]["points"][0]
        self.assertEqual(row["material_name"], pick["material_name"])
        self.assertEqual(row["hit_material"], pick["material_name"])
        self.assertNotIn("Seam </script>", Path(out["viewer"]).read_text(encoding="utf-8"))

    def test_exact_alpha_grayscale_and_unscaled_crop_both_cameras(self):
        self.make()
        self.request["marks"]["tip"] = self.pin()
        self.bind(rectangle(), alpha=True, points=dict(tip=[196, 97]), max_point_px=0.0001)
        self.bind(rectangle(True), portrait=True)
        self.bind(
            rectangle()[72:110, 115:215],
            purpose="fit",
            window=dict(height=180, origin=[115, 72]),
            points=dict(tip=[81, 25]),
            max_point_px=0.0001,
        )
        reply = self.execute(0)
        self.assertEqual(
            reply["groups"]["holdout"], dict(views=2, passed=2, distinct_sources=2, min_iou=1.0)
        )
        report = Path(reply["report"])
        doc = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(doc["views"][1]["camera"]["size"], [180, 320])
        for result in doc["views"]:
            self.assertEqual(result["metrics"]["max_px"], 0)
            for item in result["images"].values():
                self.assertEqual(checksum(report.parent / item["file"]), item["sha256"])
        page = Path(reply["viewer"]).read_text(encoding="utf-8")
        self.assertNotIn("Example </script>", page)
        self.assertIn(r"\u003c/script>", page)
        self.execute(2)
        self.assertEqual(self.cli(0, "schema", "shape-check")["schema"]["title"], "ShapeCheck")

    def test_known_four_pixel_shift_visible_overlay_and_failure_status(self):
        self.make()
        original = rectangle()
        shifted = np.roll(original, 4, axis=1)
        self.bind(shifted)
        out = self.execute(3)
        self.assertEqual(out["failed"], ["check-0"])
        row = read(Path(out["report"]))["views"][0]
        self.assertEqual(row["failed"], ["iou", "contour"])
        n = row["metrics"]
        self.assertAlmostEqual(
            n["iou"], np.count_nonzero(original & shifted) / np.count_nonzero(original | shifted)
        )
        self.assertEqual(n["contour_p95_px"], 4)
        self.assertEqual(n["max_px"], 4)
        with Image.open(self.root / "check" / row["images"]["overlay"]["file"]) as image:
            np.testing.assert_array_equal(
                np.asarray(image), shifted.astype(np.uint8) + original.astype(np.uint8) * 2
            )

    def test_occluded_mark_fails_at_zero_projection_error_and_reappears_in_isolation(self):
        self.make()
        self.request["marks"]["tip"] = self.pin()
        self.story["objects"].append(
            dict(id="door", asset="kit.solid@1", pos=[0.1, 0, 0.2], params=dict(size=[1.6, 1, 0.1]))
        )
        for scope in ("isolated", "visible"):
            self.bind(rectangle(), scope=scope, points=dict(tip=[196, 97]), max_point_px=0.01)
        out = self.execute(3)
        self.assertEqual(out["failed"], ["check-1"])
        a, b = read(Path(out["report"]))["views"]
        self.assertTrue(a["points"][0]["visible"])
        self.assertIn("point/tip", b["failed"])
        self.assertEqual(b["metrics"]["actual"], 0)
        self.assertIsNone(b["metrics"]["contour_p95_px"])
        self.assertLess(b["points"][0]["error_px"], 0.01)
        self.assertEqual(b["points"][0]["hit"], "door")
        self.assertFalse(b["points"][0]["visible"])

    def test_skin_and_morph_follow_their_original_triangle(self):
        self.make(with_shapes)
        pin = self.pin()
        self.request["marks"]["tip"] = pin
        t = 0.25
        theta = t * np.pi / 2
        x, y = np.cos(theta), np.sin(theta)
        a = [-0.58, -0.12]
        b = [0.125 + x * 0.375 - y * (-0.12 + t * 0.25), y * 0.375 + x * (-0.12 + t * 0.25)]
        c = [0.125 + x * 0.375 - y * (0.12 + t * 0.06), y * 0.375 + x * (0.12 + t * 0.06)]
        xyz = np.asarray(pin["weights"]) @ np.array([a, b, c])
        predicted = [159.5, 89.5] + xyz * np.array([45, -45]) / np.tan(np.deg2rad(23))
        for dx in (0, 5):
            self.bind(
                rectangle(),
                frame=6,
                points=dict(tip=(predicted + [dx, 0]).tolist()),
                max_point_px=0.001,
                min_iou=0.01,
                max_contour_px=100,
            )
        out = self.execute(3)
        a, b = read(Path(out["report"]))["views"]
        self.assertTrue(a["ok"])
        self.assertEqual(b["failed"], ["point/tip"])
        self.assertAlmostEqual(b["points"][0]["error_px"], 5, places=4)

    def test_alpha_cutout_matches_independently_picked_samples(self):
        self.make(cutout)
        self.bind(rectangle())
        out = self.execute(3)
        row = read(Path(out["report"]))["views"][0]
        with Image.open(self.root / "check" / row["images"]["model"]["file"]) as image:
            mask = np.array(image)
        self.assertLess(mask.sum(), 0.53 * rectangle().sum())
        self.assertTrue(mask[90, 191])
        self.assertFalse(mask[90, 130])
        pixels = [(x, 90) for x in range(90, 230, 3)]
        batch = self.cli(
            0,
            "inspect",
            self.root,
            "--frame",
            0,
            "--height",
            180,
            *(word for xy in pixels for word in ("--pixel", *xy)),
        )["surfaces"]
        for (x, y), obj in zip(pixels, batch["samples"], strict=True):
            self.assertEqual(mask[y, x], obj["object"] == "hinge")

    def test_limits_and_false_holdout_rejected_without_partial_delivery(self):
        self.make()
        first = self.bind(rectangle())
        second = self.bind(rectangle(), purpose="fit")
        self.assertIn("fitting view", str(self.execute(2)))
        self.request["views"].pop()
        self.assertNotEqual(first["reference"], second["reference"])
        for change in (
            dict(channel="alpha"),
            dict(window=dict(height=180, origin=[10, 1])),
            dict(reference="rdeadbeef"),
            dict(frame=25),
            dict(portrait=True),
            dict(points=dict(missing=[5, 6]), max_point_px=4),
        ):
            self.request["views"][0] = dict(first, **change)
            self.execute(2)
            self.assertFalse((self.root / "check").exists())
        self.request["views"] = [first]
        for extra in (
            dict(subjects=["hinge", "hinge"]),
            dict(subjects=[]),
            dict(marks={"unused": self.pin()}),
            dict(views=[first, first]),
        ):
            with self.assertRaises(ValueError):
                ShapeCheck.model_validate(dict(self.request, **extra))
        self.bind(np.ones_like(rectangle()))
        self.assertIn("foreground and background", str(self.execute(2)))
        self.assertFalse((self.root / "check").exists())

    def test_bidirectional_contours_include_extra_components_and_holes(self):
        a, b = np.zeros((128, 128), bool), np.zeros((128, 128), bool)
        a[20:40, 20:40] = True
        b[:] = a
        b[80:90, 80:90] = True
        row = metrics(a, b)
        self.assertEqual(row["edges"]["reference"]["max_px"], 0)
        self.assertGreater(row["edges"]["model"]["p95_px"], 55)
        self.assertAlmostEqual(row["iou"], 0.8)
        b[:] = a
        b[29:31, 29:31] = False
        self.assertGreater(metrics(a, b)["max_px"], 6)
