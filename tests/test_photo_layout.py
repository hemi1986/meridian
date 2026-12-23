"""Photo placements must survive both a second independent projection and actual staging."""

import math
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np
from PIL import Image
from test_engine import Sandbox

from meridian.artdirection import Guide, Observation
from meridian.io import read, write, write_yaml
from meridian.metrology import SQUARE, observe
from meridian.photo_layout import Placements, check_staged
from meridian.project import Project

WIDTH, DEPTH = 1.91, 0.88


def uv(p, secondary=False):
    """Two independent, non-affine images of the same top."""
    x = p[0] / WIDTH + 0.5
    z = p[1] / DEPTH + 0.5
    if secondary:
        return [
            (0.23 + 0.66 * x - 0.126 * z) / (1 - 0.12 * z),
            (0.12 + 0.095 * x + 0.616 * z) / (1 - 0.12 * z),
        ]
    return [
        (0.078 + 0.87 * x + 0.025 * z) / (1 + 0.31 * x),
        (0.137 + 0.26 * x + 0.676 * z) / (1 + 0.31 * x),
    ]


def marks(secondary=False, yaw=21.5, center=(-0.28, 0.116)):
    a = math.radians(yaw)
    axis = [
        uv([center[0] + u * math.cos(a), center[1] - u * math.sin(a)], secondary) for u in (-0.14, 0.14)
    ]
    return dict(center=uv(center, secondary), axis=axis, max_shift_m=0.01, max_turn_deg=2)


def photo(secondary=False):
    if secondary:
        layout = dict(
            on="table", verify=dict(ledger=dict(**marks(True), tolerance_m=0.005, tolerance_deg=0.2))
        )
    else:
        layout = dict(
            on="table", match_top=True, pin=dict(ledger=marks(), mug=dict(center=uv([0.46, -0.135])))
        )
    return dict(
        source="west.png" if secondary else "east.png",
        planes=dict(
            wood=dict(
                corners=[uv([(x - 0.5) * WIDTH, (y - 0.5) * DEPTH], secondary) for x, y in SQUARE],
                width_m=WIDTH,
                height_m=DEPTH,
                basis="measured",
                assumption="Measured width and depth at the rim.",
                layout=layout,
            )
        ),
    )


def projected(photo, size=(1600, 900)):
    return observe(size, Observation.model_validate(photo))


def resolve(guide):
    notes = [
        dict(id=o.source, sha256=o.source, upright_size=[1600, 900], **observe((1600, 900), o))
        for o in guide.observations
    ]
    return Placements(guide, notes, dict(review=[]))


class Marks(unittest.TestCase):
    def test_per_pixel_bounds_and_directions_at_wrap(self):
        image = photo()
        plane = image["planes"]["wood"]
        layout = plane["layout"]
        layout["pin"]["ledger"] = marks(yaw=179.98)
        r = projected(image)
        self.assertTrue(r["ok"], r)
        rows = r["planes"]["wood"]["layout"]["pin"]
        self.assertAlmostEqual(rows["ledger"]["yaw_deg"], 179.98)
        self.assertEqual(rows["ledger"]["at_m"], [-0.28, 0.116])
        self.assertEqual(rows["mug"]["at_m"], [0.46, -0.135])
        self.assertEqual(rows["ledger"]["perturbations"], 28)
        self.assertEqual(rows["mug"]["perturbations"], 20)
        self.assertNotIn("yaw_deg", rows["mug"])
        self.assertGreater(rows["ledger"]["turn_deg"], 0)
        self.assertLess(rows["ledger"]["turn_deg"], 1)
        self.assertGreater(rows["ledger"]["shift_m"], 0)
        layout["pin"]["ledger"].update(max_shift_m=1e-6, max_turn_deg=1e-5)
        self.assertEqual(len(projected(image)["errors"]), 2)

    def test_sub_rectangle_and_quarter_turn(self):
        east, west = photo(), photo(True)
        for o in [east, west]:
            o["planes"]["wood"]["layout"].update(match_top=False, origin_m=[0.4, -0.01], yaw_deg=90)
        p = resolve(Guide(observations=[west, east]))
        self.assertEqual(p.guide.objects["ledger"].at, (0.516, 0.27))
        self.assertAlmostEqual(p.guide.objects["ledger"].yaw, 111.5)
        self.assertAlmostEqual(p.pins["ledger"]["checks"][0]["error_px"], 0, places=4)
        self.assertEqual(p.guide.objects["mug"].at, (0.265, -0.47))

    def test_independent_view_never_retargets_or_reorders(self):
        east, west = photo(), photo(True)
        row = west["planes"]["wood"]["layout"]["verify"]["ledger"]
        row.update(**marks(True, 21.64, (-0.278, 0.113)))
        a = resolve(Guide(observations=[west, east]))
        b = resolve(Guide(observations=[east, west]))
        self.assertEqual(a.pins, b.pins)
        proof = a.pins["ledger"]["checks"][0]
        self.assertEqual(a.guide.objects["ledger"].at, (-0.28, 0.116))
        self.assertAlmostEqual(proof["delta_m"], math.hypot(0.002, 0.003), places=7)
        self.assertAlmostEqual(proof["delta_deg"], 0.14)
        self.assertGreater(proof["error_px"], 1)
        np.testing.assert_allclose(proof["reprojected"], marks(True)["center"], atol=1e-9)
        row.update(**marks(True, 21.86))
        with self.assertRaisesRegex(ValueError, "orientation differs"):
            resolve(Guide(observations=[east, west]))
        row.update(**marks(True, 21.5, (0.01, 0.01)))
        with self.assertRaisesRegex(ValueError, "footprint differs"):
            resolve(Guide(observations=[east, west]))

    def test_no_outside_repeated_or_ambiguous_marks(self):
        obj = photo()
        l = obj["planes"]["wood"]["layout"]
        l["pin"]["mug"]["center"] = [0.0, 0.0]
        self.assertFalse(projected(obj)["ok"])
        l["pin"]["mug"].update(axis=[[0.5, 0.5], [0.5001, 0.5001]])
        with self.assertRaisesRegex(ValueError, "pixels"):
            projected(obj)
        for opt in [dict(at=[0, 0]), dict(count=3), dict(yaw=0), dict(on="floor"), dict(zone="left")]:
            with self.subTest(opt=opt), self.assertRaises(ValueError):
                resolve(Guide(observations=[photo()], objects=dict(ledger=opt)))
        with self.assertRaisesRegex(ValueError, "verification needs"):
            resolve(Guide(observations=[photo(True)]))
        with self.assertRaisesRegex(ValueError, "one photograph"):
            resolve(Guide(observations=[photo(), photo()]))
        with self.assertRaisesRegex(ValueError, "same local support"):
            e, w = photo(), photo(True)
            w["planes"]["wood"]["layout"]["on"] = "drawers"
            resolve(Guide(observations=[e, w]))
        with self.assertRaisesRegex(ValueError, "distinct images"):
            w = photo(True)
            w["source"] = "east.png"
            resolve(Guide(observations=[photo(), w]))


class Build(Sandbox):
    def setUp(self):
        super().setUp()
        self.page = self.root / "Storyboard.md"
        self.rules = self.root / "guide.yaml"
        self.dest = self.root / "set"
        write(self.page, "# Gedeck\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Nah an der Tasse. |\n")
        for i, photo_name in enumerate(("east.png", "west.png")):
            Image.new("RGB", (1600, 900), (70 + i, 75, 82)).save(self.root / photo_name)
        self.settings = dict(
            setting="interior",
            density="bare",
            objects=dict(table=dict(at=[0.2, -0.7], yaw=31.5)),
            observations=[photo(), photo(True)],
        )
        self.command = [
            "design",
            self.page,
            "--guide",
            self.rules,
            "--preview-height",
            "0",
            "--out",
            self.dest,
        ]

    def test_packed_coordinates_and_rotated_support_on_disk(self):
        write_yaml(self.rules, self.settings)
        measured = self.cli(0, "measure", self.root / "east.png", "--guide", self.rules)
        res = self.cli(0, *self.command)
        self.assertTrue(res["staged"])
        self.assertEqual(res["placements"]["ledger"]["checks"], 1)
        report = read(self.dest / "design.json")
        self.assertEqual(report["observations"][0]["planes"], measured["observations"][0]["planes"])
        objects = report["objects"]
        self.assertEqual(objects["table"]["dimensions"], dict(width=WIDTH, depth=DEPTH))
        self.assertEqual(objects["ledger"]["placement"]["staged"]["delta_m"], 0)
        self.assertEqual(objects["mug"]["placement"]["staged"]["at_m"], [0.46, -0.135])
        self.assertIn("layout", [row["issue"] for row in report["analysis"]["review"]])
        ledger = read(self.dest / "shoot/stage.json")["sets"]["set"]
        self.assertAlmostEqual(ledger["placements"]["table"]["yaw"], 31.5)
        self.assertEqual(ledger["surfaces"]["table"]["items"]["ledger"]["center_m"], [-0.28, 0.116])
        self.assertAlmostEqual(ledger["surfaces"]["table"]["items"]["ledger"]["yaw"], 21.5)
        # Compare actual transformed vertices, not only the requested pivot.
        p = Project(self.dest / "shoot/sets/set", self.root / "cache")
        p.compile()
        matrices = p.rig.matrices(0)
        angle = math.radians(53.0)
        np.testing.assert_allclose(
            matrices["ledger"][:3, 0], [math.cos(angle), 0, -math.sin(angle)], atol=2e-6
        )
        world_to_table = np.linalg.inv(matrices["table"])

        def vertices(key):
            m = world_to_table @ matrices[key]
            return p.nodes[key].v[:, :3] @ m[:3, :3].T + m[:3, 3]

        # The top socket describes the wood. Cup rings can project above it elsewhere.
        top = p.rig.anchors["table"]["table:top"][1, 3]
        surface = vertices("table")[p.nodes["table"].f]
        panels = surface[(np.abs(surface[:, :, 1] - top) < 1e-6).all(1)][:, :, [0, 2]]
        edges = (panels[:, 1:] - panels[:, :1]).transpose(0, 2, 1)
        usable = np.abs(np.linalg.det(edges)) > 1e-10
        for key, xz in (("ledger", [-0.28, 0.116]), ("mug", [0.46, -0.135])):
            xyz = vertices(key)
            center = (xyz.max(axis=0) + xyz.min(axis=0)) * 0.5
            np.testing.assert_allclose(center[[0, 2]], xz, atol=2e-6)
            self.assertAlmostEqual(xyz[:, 1].min(), top, places=5)
            uvw = np.linalg.solve(edges[usable], (xz - panels[usable, 0])[..., None])[..., 0]
            self.assertTrue(((uvw.min(1) >= -1e-6) & (uvw.sum(1) <= 1 + 1e-6)).any())
        changed = deepcopy(ledger)
        changed["surfaces"]["table"]["items"]["ledger"]["center_m"][0] += 0.001
        with self.assertRaisesRegex(ValueError, "changed during staging"):
            check_staged(objects, changed)

    def test_published_example_with_a_held_out_perspective(self):
        root = Path(__file__).resolve().parents[1]
        example = (
            (root / "docs/Bildpositionen.md")
            .read_text(encoding="utf-8")
            .split("```yaml\n", 1)[1]
            .split("```", 1)[0]
        )
        write(self.rules, example)
        guide = Guide.model_validate(read(self.rules))
        pin = resolve(guide).pins["ledger"]
        self.assertEqual(pin["at_m"], [-0.3, 0.1])
        self.assertEqual(pin["yaw_deg"], 0)
        self.assertLess(pin["checks"][0]["error_px"], 0.0001)
        for previous, nxt in (("east.png", "Tisch.png"), ("west.png", "Seite.png")):
            (self.root / previous).rename(self.root / nxt)
        report = self.cli(0, *self.command)
        self.assertEqual(report["placements"]["ledger"]["checks"], 1)

    def test_overlap_is_not_repacked_and_unmeasured_axes_use_the_guide(self):
        marks = self.settings["observations"][0]["planes"]["wood"]["layout"]["pin"]
        marks["mug"]["center"] = marks["ledger"]["center"]
        self.settings["objects"]["mug"] = dict(yaw=-24.25)
        write_yaml(self.rules, self.settings)
        self.cli(3, *self.command)
        report = read(self.dest / "design.json")
        self.assertFalse(report["staged"])
        self.assertEqual(report["objects"]["mug"]["yaw"], -24.25)
        self.assertIn("pinned", report["failure"]["message"])

    def test_floor_and_drawer_cap_share_units(self):
        # The physical lid projects 7 mm beyond the carcass on each side.
        self.settings["observations"] = [photo()]
        p = self.settings["observations"][0]["planes"]["wood"]
        p["height_m"] = 0.71
        p["layout"]["on"] = "drawers"
        floor = deepcopy(p)
        floor["layout"] = dict(
            on="floor", origin_m=[-1.6, 0.89], yaw_deg=90, pin=dict(stool=dict(center=uv([0.1, 0])))
        )
        self.settings["observations"][0]["planes"]["floor"] = floor
        self.settings["objects"] = dict(drawers=dict(at=[0.15, -0.43], yaw=12))
        write_yaml(self.rules, self.settings)
        result = self.cli(0, *self.command)
        report = read(self.dest / "design.json")
        self.assertEqual(result["placements"]["stool"]["at_m"], [-1.6, 0.79])
        self.assertEqual(report["objects"]["drawers"]["dimensions"], dict(width=1.896, depth=0.696))
        self.assertEqual(report["objects"]["mug"]["placement"]["on"], "drawers")
        self.assertEqual(report["objects"]["mug"]["support"], "drawers")

    def test_wrong_mark_and_bad_control_stop_before_publication(self):
        self.settings["objects"]["table"]["params"] = dict(width=WIDTH)
        write_yaml(self.rules, self.settings)
        self.assertIn("explicit dimension", self.cli(2, *self.command)["message"])
        self.assertFalse(self.dest.exists())
        self.settings["objects"]["table"].pop("params")
        witness = self.settings["observations"][1]["planes"]["wood"]["layout"]["verify"]["ledger"]
        witness["center"] = uv([0.38, 0.2], True)
        write_yaml(self.rules, self.settings)
        self.assertIn("footprint differs", self.cli(2, *self.command)["message"])
        self.assertFalse(self.dest.exists())
        witness["max_shift_m"] = 0.000001
        write_yaml(self.rules, self.settings)
        m = self.cli(3, "measure", self.root / "west.png", "--guide", self.rules)
        self.assertIn("one-pixel", m["observations"][0]["errors"][0])
