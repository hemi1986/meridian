"""Check the edit and finished pixels, including negative controls."""

import os
import unittest
from contextlib import ExitStack

import numpy as np
from test_engine import Sandbox

from meridian.io import read, write_yaml
from meridian.proof import PictureTest, Proof, measure, review, summarize
from meridian.proxy import movie, proxy


class Checks(Sandbox):
    def setUp(self):
        super().setUp()
        self.story["environment"]["circuits"] = [
            dict(
                id="lamp",
                objects=["glow"],
                keys=[dict(frame=i, level=v) for i, v in [(3, 0), (6, 1), (8, 0), (10, 1), (12, 0)]],
            )
        ]
        self.doc = dict(
            version=1,
            fps=24,
            frames=24,
            cuts=[14],
            checks=[
                dict(
                    kind="motion",
                    target="hand",
                    metric="turn_deg",
                    start=0,
                    stop=24,
                    id="turn",
                    minimum=116,
                    maximum=117,
                ),
                dict(
                    kind="motion",
                    target="hand",
                    metric="distance_m",
                    relative_to="housing",
                    start=13,
                    stop=24,
                    id="distance",
                    minimum=0.381,
                    maximum=0.383,
                ),
                dict(
                    kind="motion",
                    target="hand",
                    metric="travel_m",
                    start=0,
                    stop=24,
                    id="fixed",
                    maximum=0.00001,
                ),
                dict(
                    kind="circuit",
                    circuit="lamp",
                    start=0,
                    stop=24,
                    id="flicker",
                    threshold=0.5,
                    sequence=[1, 0, 1, 0, 1, 0],
                ),
            ],
        )
        self.rules = self.root / "proof.yaml"
        self.movie = self.root / "scene.mp4"

    def test_motion_totals_and_exact_events(self):
        self.project()
        write_yaml(self.rules, self.doc)
        result = self.cli(0, "proof", self.root, self.rules)
        turn, dist, travel, events = result["checks"]
        self.assertAlmostEqual(turn["total"], 122 * 23 / 24)
        self.assertEqual(events["events"], [[0, 1], [3, 0], [6, 1], [8, 0], [10, 1], [12, 0]])
        self.doc["checks"][0]["maximum"] = 116.1
        self.doc["checks"][-1]["sequence"] = [1, 0, 1, 0]
        write_yaml(self.rules, self.doc)
        reply = self.cli(3, "proof", self.root, self.rules, "--out", self.root / "proof")
        self.assertEqual(reply["failed"], ["turn", "flicker"])
        report = read(self.root / "proof/proof.json")
        self.assertFalse(report["checks"][-1]["transitions_ok"])
        self.assertTrue(report["checks"][0]["advice"])
        self.doc["cuts"] = [15]
        write_yaml(self.rules, self.doc)
        with self.assertRaisesRegex(ValueError, "edit timing"):
            review(self.root, self.rules)

    def test_keyframes_check_both_sides_of_each_switch_using_actual_frame_numbers(self):
        test = PictureTest(
            id="puddle",
            kind="picture",
            metric="red",
            start=7,
            stop=44,
            threshold=0.3,
            sequence=[1, 0, 1, 0],
            changes=[11, 32, 34],
        )
        doc = Proof(version=1, fps=24, frames=44, checks=[test])
        frames = doc.probes()
        self.assertEqual(frames, [7, 10, 11, 25, 31, 32, 33, 34, 43])
        signal = [0.5, 0.5, 0.1, 0.1, 0.1, 0.5, 0.5, 0.1, 0.1]
        self.assertTrue(summarize(test, signal, frames)["ok"])
        signal[2] = 0.44
        signal[-2] = 0.437
        result = summarize(test, signal, frames)
        self.assertFalse(result["ok"])
        self.assertEqual(result["first_failure"], 11)
        self.assertEqual(result["failed"], 2)
        self.assertEqual(result["inspect"], [10, 11, 12, 33, 34, 35])

    def test_unchanged_sequence_detects_single_late_frame(self):
        self.project()
        rule = self.doc["checks"][-1]
        rule["changes"] = [3, 6, 8, 10, 12]
        write_yaml(self.rules, self.doc)
        self.assertTrue(review(self.root, self.rules)["checks"][-1]["timing_ok"])
        rule["changes"][0] += 1
        write_yaml(self.rules, self.doc)
        test = self.cli(3, "proof", self.root, self.rules)["checks"][-1]
        self.assertTrue(test["transitions_ok"])
        self.assertFalse(test["timing_ok"])
        self.assertEqual((test["first_failure"], test["failed"]), (3, 1))
        self.assertEqual(test["inspect"], [2, 3, 4])
        for bad in ([3], [3, 6, 6, 10, 12], [0, 6, 8, 10, 12], [3, 6, 8, 10, 24]):
            rule["changes"] = bad
            write_yaml(self.rules, self.doc)
            with self.assertRaisesRegex(ValueError, "ordered frame"):
                review(self.root, self.rules)

    def test_relative_timing_after_recut(self):
        self.project()
        path = self.root / "production.yaml"
        write_yaml(
            path,
            dict(
                version=1,
                id="recut",
                title="B then A",
                sets={"dial": {"project": "."}},
                edit=[dict(world="dial", shot="shot-002"), dict(world="dial", shot="shot-001")],
            ),
        )
        self.doc["checks"] = [dict(self.doc["checks"][-1], sequence=[0, 1, 0, 1, 0, 1, 0])]
        self.doc["cuts"] = [10]
        write_yaml(self.rules, self.doc)
        result = self.cli(0, "proof", path, self.rules, "--edit")
        self.assertEqual(result["checks"][0]["events"][1], [10, 1])
        self.doc["checks"][0]["changes"] = [11, 13, 16, 18, 20, 22]
        write_yaml(self.rules, self.doc)
        failed = self.cli(3, "proof", path, self.rules, "--edit", "--phase", "motion")
        self.assertFalse(failed["verified"])
        self.assertEqual(
            [(i["frame"], i["world"], i["source_frame"]) for i in failed["inspect"]],
            [(9, "dial", 23), (10, "dial", 0), (11, "dial", 1)],
        )

    def test_partial_review_never_claims_final_delivery(self):
        self.project()
        self.doc["checks"].extend(
            [
                dict(
                    id="visible", kind="picture", metric="area", mask="body", start=0, stop=24, minimum=0.03
                ),
                dict(id="color", kind="picture", metric="luma", start=13, stop=18, minimum=0.1),
            ]
        )
        write_yaml(self.rules, self.doc)
        out = self.root / "first"
        result = self.cli(0, "proof", self.root, self.rules, "--phase", "motion", "--out", out)
        self.assertTrue(result["partial"])
        self.assertFalse(result["verified"])
        self.assertEqual(result["pending"], ["visible", "color"])
        self.assertIn("VORPRÜFUNG", (out / "Proof.html").read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "proxy"):
            review(self.root, self.rules, phase="guides")
        with self.assertRaisesRegex(ValueError, "later proof"):
            review(self.root, self.rules, phase="motion", movie=self.movie)
        self.doc["checks"] = self.doc["checks"][-1:]
        write_yaml(self.rules, self.doc)
        with self.assertRaisesRegex(ValueError, "no checks"):
            review(self.root, self.rules, phase="motion")

    def test_color_independent_from_state(self):
        self.project()
        with ExitStack() as stack:
            emit = movie(stack, self.movie, (256, 144), 24)
            for i in range(24):
                rgb = np.zeros((144, 256, 3), "u1")
                rgb[72:, :, 0] = 225 if i < 9 else 4
                emit(rgb.tobytes())
        self.doc["checks"].append(
            dict(
                id="reflection",
                kind="picture",
                metric="red",
                region=[0, 0.5, 1, 1],
                start=0,
                stop=24,
                threshold=0.5,
                sequence=[1, 0],
            )
        )
        write_yaml(self.rules, self.doc)
        result = self.cli(0, "proof", self.root, self.rules, "--movie", self.movie)
        self.assertEqual(result["checks"][-1]["events"], [[0, 1], [9, 0]])
        self.doc["checks"][-1]["sequence"] = self.doc["checks"][-2]["sequence"]
        write_yaml(self.rules, self.doc)
        self.assertEqual(
            self.cli(3, "proof", self.root, self.rules, "--movie", self.movie)["failed"], ["reflection"]
        )
        with self.assertRaisesRegex(ValueError, "require a finished"):
            review(self.root, self.rules)

    def test_mask_alignment_and_empty_is_not_black(self):
        test = PictureTest(
            id="lights", kind="picture", metric="red", mask="lamp", start=0, stop=4, minimum=0.5
        )
        image = np.zeros((16, 32, 3), "u1")
        image[8:, :, 0] = 255
        mask = np.zeros((8, 16), bool)
        self.assertIsNone(measure(test, image, mask))
        mask[4:] = True
        self.assertAlmostEqual(measure(test, image, mask), 1.0)
        self.assertAlmostEqual(measure(test.model_copy(update={"metric": "area"}), None, mask), 0.5)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_anchors_and_failing_controls(self):
        p = self.project()
        path = self.root / "reference"
        proxy(p, path, height=144, guides=True)
        anchors = self.root / "anchors"
        self.doc["checks"].extend(
            [
                dict(
                    id="dial", kind="picture", metric="area", mask="housing", start=0, stop=24, minimum=0.01
                ),
                dict(id="image", kind="picture", metric="luma", start=2, stop=21, minimum=0.0001),
                dict(
                    id="untimed",
                    kind="picture",
                    metric="green",
                    start=0,
                    stop=12,
                    threshold=0.2,
                    sequence=[1, 0],
                ),
            ]
        )
        write_yaml(self.rules, self.doc)
        result = self.cli(
            0,
            "anchors",
            self.root,
            "--reference",
            path,
            "--proof",
            self.rules,
            "--out",
            anchors,
            "--height",
            144,
            "--samples",
            2,
            "--rays",
            64,
            "--atlas",
            1024,
        )
        self.assertEqual(result["created"], 7)
        self.assertIn(11, [s["frame"] for s in read(anchors / "anchors.json")["samples"]])
        args = dict(guide=path, anchors=anchors, phase="stills")
        proof = review(self.root, self.rules, **args)
        self.assertTrue(proof["ok"])
        self.assertTrue(proof["partial"])
        self.assertFalse(proof["verified"])
        self.assertEqual(proof["sampled"], ["image"])
        self.assertEqual(proof["pending"], ["untimed"])
        self.assertEqual(proof["checks"][-1]["sample_frames"], [2, 11, 13, 14, 20])
        self.doc["checks"][-2]["start"] = 3
        write_yaml(self.rules, self.doc)
        with self.assertRaisesRegex(ValueError, "missing proof frames"):
            review(self.root, self.rules, **args)
        self.doc["checks"][-2]["start"] = 2
        write_yaml(self.rules, self.doc)
        (anchors / "0000011.png").write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "modified anchor"):
            review(self.root, self.rules, **args)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_whole_guide_provenance(self):
        p = self.project()
        path = self.root / "reference"
        proxy(p, path, height=144, guides=True)
        self.doc["checks"].append(
            dict(id="dial", kind="picture", metric="area", mask="housing", start=0, stop=24, minimum=0.01)
        )
        write_yaml(self.rules, self.doc)
        self.assertTrue(review(self.root, self.rules, guide=path)["ok"])
        self.story["seed"] += 1
        self.project()
        with self.assertRaisesRegex(ValueError, "exact full scene"):
            review(self.root, self.rules, guide=path)
