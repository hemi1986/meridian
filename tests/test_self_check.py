"""One two-shot workshop, plus bounded unit tests on small masks and meshes."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from meridian import geo
from meridian.check_changes import budget, compare, requested_changes, validate_previous
from meridian.check_layout import contact, deviation, intersections
from meridian.check_plan import Feedback, Rating, ShotGoal
from meridian.check_views import measure, reframe
from meridian.design import design
from meridian.io import checksum, read, write_json
from meridian.project import Mesh
from meridian.self_check import assess, self_check

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/fitting"


class SelfCheck(unittest.TestCase):
    def test_story_contact_correction_first_attempt_and_independent_visual_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            start, cache, review = root / "stage", root / "cache", root / "check"
            design(
                FIXTURE / "Storyboard.md",
                start,
                guide=FIXTURE / "Regie.yaml",
                cache=cache,
                preview_height=0,
            )
            pin = checksum(start / "guide.yaml")
            result = self_check(start, review, plan=FIXTURE / "Pruefplan.yaml", cache=cache, repair=True)
            data = read(result["report"])
            self.assertEqual(result["action"], "accepted", data["history"])
            self.assertTrue(result["technical_ok"])
            self.assertFalse(result["ready"])
            self.assertEqual(result["pending"], 8)
            self.assertEqual(result["rounds_remaining"], 1)
            self.assertEqual(data["history"][0]["requested"], {"props.akkuschrauber.on": "table"})
            self.assertEqual(read(review / "before.json")["objects"]["akkuschrauber"]["support"], "floor")
            self.assertEqual(data["objects"]["akkuschrauber"]["support"], "table")
            self.assertAlmostEqual(data["objects"]["akkuschrauber"]["gap_m"], 0, places=5)
            self.assertEqual(checksum(start / "guide.yaml"), pin)
            for view in data["views"].values():
                self.assertEqual(len(view["subjects"]["akkuschrauber"]), 3)
                for folder in ("before", "views"):
                    self.assertTrue((review / folder / view["preview"]).is_file())
            feedback = read(result["feedback"])
            feedback["views"]["shot-002-16x9"].update(material="issue", note="Grip looks angular.")
            write_json(root / "rating.json", feedback)
            rated = self_check(
                result["design"],
                root / "rated",
                previous=review,
                feedback=root / "rating.json",
                cache=cache,
            )
            self.assertTrue(rated["technical_ok"])
            self.assertFalse(rated["ready"] or rated["ok"])
            self.assertEqual(rated["visual_issues"][0]["aspect"], "material")
            self.assertEqual(rated["rounds_remaining"], 1)

    def test_masks_distinguish_covered_clipped_small_and_absent(self):
        subject = np.zeros((10, 20), bool)
        subject[2:8, :10] = True
        owners = np.zeros(subject.shape, int)
        owners[:, :7] = 1
        data = measure(subject, subject & (owners == 0), owners, ["prop", "wall"], ShotGoal(), True)
        self.assertAlmostEqual(data["fraction"], 0.3)
        self.assertEqual(data["blockers"], {"wall": 42})
        self.assertEqual(data["failures"], ["occluded", "framing"])
        tiny = measure(subject, subject, owners, [], ShotGoal(min_area=0.4), False)
        self.assertEqual(tiny["failures"], ["small"])
        empty = measure(~owners.astype(bool) & False, subject & False, owners, [], ShotGoal(), True)
        self.assertEqual(empty["failures"], ["outside"])
        lens = dict(shot="shot-001", fill=0.8)
        fix = reframe("framing", lens, ShotGoal(whole=True), [data], None)
        self.assertLess(fix["value"], 0.8)
        self.assertIsNone(reframe("framing", lens, ShotGoal(whole=True), [data], SimpleNamespace(fill=0.7)))

    def test_scale_contact_and_real_triangle_intersection(self):
        v, f = geo.build(lambda: geo.box(geo.O, [1, 1, 1], 1), 7)
        model = Mesh("box", "test", v, f)
        base = (np.eye(4), np.zeros(3), [2, 2])
        gap, inside = contact(v[:, :3] + [0, 0.54, 0], base, 0.003)
        self.assertTrue(inside)
        self.assertAlmostEqual(gap, 0.04, places=5)
        self.assertFalse(contact(v[:, :3] + [3, 0.5, 0], base, 0.003)[1])
        self.assertEqual(deviation(dict(width=1.0), dict(width=0.8), dict(width=0.05)), ["width"])
        poses = {"a": np.eye(4), "b": np.eye(4)}
        for shift, count in (([1, 0, 0], 0), ([0.4, 0.2, 0.3], 1)):
            poses["b"][:3, 3] = shift
            boxes = {name: (p[:3, 3] - 0.5, p[:3, 3] + 0.5) for name, p in poses.items()}
            hits = list(intersections(boxes, poses, {"a": model, "b": model}, 0.003))
            self.assertEqual(len(hits), count)

    def test_feedback_is_scoped_and_pinned(self):
        view = dict(subjects={"lamp": []}, shot="shot-001", frame=0, sha256="one", mask_sha256="two")
        row = dict(design_sha256="x", views={"a": view}, objects={}, plan={})
        with self.assertRaisesRegex(ValueError, "fresh feedback"):
            validate_previous(row, dict(row, views={"a": dict(view, sha256="different")}))
        bad = dict(view="a", path="objects.other.wear", value=0.7)
        notes = Feedback(
            version=1,
            check_sha256="0" * 64,
            views={"a": Rating(wear="issue", note="Too clean")},
            changes=[bad],
        )
        with self.assertRaisesRegex(ValueError, "relevant"):
            requested_changes(notes, row)
        notes.changes[0].path = "objects.lamp.wear"
        self.assertEqual(requested_changes(notes, row), {"objects.lamp.wear": 0.7})
        with self.assertRaises(ValueError):
            Rating(material="pass")

    def test_budget_is_global_and_regression_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = SimpleNamespace(
                report={"sightlines": {"attempts": [{}]}}, record={"design_sha256": "a"}
            )
            history, left = budget(Path(tmp), source, None)
            self.assertEqual(left, 1)
            history.append(dict(status="rejected"))
            self.assertEqual(budget(Path(tmp), source, dict(history=history))[1], 0)
            row = dict(
                source="a",
                setting="works",
                seed=3,
                models={},
                views_order=["shot-001"],
                objects={},
                issues=[],
            )
            with self.assertRaisesRegex(ValueError, "new technical"):
                compare(row, dict(row, issues=[dict(code="framing")]), {})
            assess(
                row,
                {
                    "shot-001": Rating(
                        material="pass", wear="pass", scale="pass", light="pass", note="Checked"
                    )
                },
                history,
            )
            self.assertTrue(row["ready"])
            self.assertEqual(row["rounds_remaining"], 0)
