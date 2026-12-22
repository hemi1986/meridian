"""An obstacle may be invisible or lie between two shutter samples."""

import numpy as np
from test_engine import Sandbox

from meridian.io import read, write_yaml
from meridian.passage import Body, straight, time_fraction, touches
from meridian.pathmap import section
from meridian.proof import PassageTest, review
from meridian.staging import FilmAction, schedule_actions


def item(name, pos=(0, 0, 0), size=(0.2, 0.3, 0.2), **changes):
    return dict(
        id=name,
        asset="kit.solid@1",
        pos=list(pos),
        params=dict(shape="box", size=list(size), color="d8c6b0"),
        **changes,
    )


class Crossing(Sandbox):
    def setUp(self):
        super().setUp()
        self.story["objects"] += [
            item(
                "car",
                motion=dict(
                    type="path",
                    keys=[
                        dict(frame=0, pos=[-4, 2, -1]),
                        dict(frame=1, pos=[4, 2, 1], curve="linear"),
                    ],
                ),
            ),
            item("gate", (0, 2, 0), (0.04, 1, 1.8), rot=[0, 24, 0]),
        ]
        self.rule = dict(id="entry", target="car", against=["gate"], start=0, stop=2, kind="passage")
        self.rules = self.root / "rule.yaml"

    def report(self, **changes):
        self.project()
        write_yaml(self.rules, dict(version=1, fps=24, frames=24, checks=[dict(self.rule, **changes)]))
        return review(self.root, self.rules, phase="motion")

    def test_subframe_sweep_and_witness(self):
        self.assertTrue(self.report(mode="samples")["verified"])
        self.assertFalse(self.report(mode="samples", substeps=2)["ok"])
        self.assertFalse(self.report()["ok"])
        out = self.root / "check"
        self.cli(3, "proof", self.root, self.rules, "--out", out)
        d = read(out / "proof.json")
        self.assertEqual([x["frame"] for x in d["inspect"]], [0, 1])
        self.assertEqual(d["checks"][0]["samples"], [0, 1])
        w = d["checks"][0]["passage"]["witnesses"][0]
        self.assertEqual((w["obstacle"], w["from_frame"], w["to_frame"]), ("gate", 0, 1))
        self.assertTrue(0.35 < w["chord_fraction"] < 0.65)
        self.assertAlmostEqual(w["contact_frame"], w["chord_fraction"], places=7)
        html = (out / "Proof.html").read_text("utf8")
        self.assertIn('class="map"', html)
        self.assertIn("Kontakt · car · gate", html)
        self.story["objects"][-1]["pos"] = [0, 3.8, 0]
        self.assertTrue(self.report()["verified"])

    def test_section_is_bounded_and_pose_independent(self):
        project = self.project()
        project.compile()
        a = Body(project.nodes["gate"])
        pose = project.rig.matrices(0)["gate"]
        cuts = np.vstack(list(section(a, pose, 2)))
        self.assertGreater(len(cuts), 2)
        self.assertEqual(list(section(a, pose, 2.52)), [])
        b = Body(project.nodes["car"])
        # Diagonal motion may miss this corner even when swept boxes overlap.
        start = np.eye(4)[:3]
        end = start.copy()
        start[:, 3] = [-4, 0, 1.1]
        end[:, 3] = [1, 0, 7]
        self.assertIsNone(touches(a, b, start, end))
        end[:, 3] = [4, 0, -1.1]
        self.assertIsNotNone(touches(a, b, start, end))

    def test_cubic_chord_and_rotating_parent(self):
        z = np.zeros(3)
        d = np.array([0.0, 0.0, 1.0])
        self.assertTrue(straight(z, d * 5 / 9, d * 8 / 9, d))
        self.assertAlmostEqual(time_fraction(z, d * 5 / 9, d * 8 / 9, d, 0.75), 0.5)
        self.assertFalse(straight(z, d * 1.1, d * 0.9, d))
        self.assertFalse(straight(z, d + 1, d * 0.1, d))
        self.assertFalse(straight(z, d / 9, d / 9, z))
        self.story["objects"][-1]["attach"] = "hand"
        with self.assertRaisesRegex(ValueError, "samples"):
            self.report()
        self.assertIn("checks", self.report(mode="samples", substeps=3))

    def test_curve_off_the_straight_line_needs_samples(self):
        self.story["objects"][-2]["motion"]["keys"] = [
            dict(frame=0, pos=[-5, 2, -1]),
            dict(frame=1, pos=[-3, 2, 2]),
            dict(frame=2, pos=[4, 2, 2]),
        ]
        with self.assertRaisesRegex(ValueError, "curved"):
            self.report()
        self.assertTrue(self.report(mode="samples", substeps=4)["ok"])

    def test_unknown_self_and_duplicate_obstacles(self):
        with self.assertRaisesRegex(ValueError, "no object"):
            self.report(against=["fence"])
        for bad in [
            dict(against=[]),
            dict(against=["car"]),
            dict(against=["gate", "gate"]),
            dict(maximum=1),
            dict(substeps=0),
        ]:
            with self.assertRaises(ValueError):
                PassageTest.model_validate(dict(self.rule, **bad))

    def test_action_can_request_an_independent_passage_draft(self):
        board = [dict(film=[0, 4], local=[0, 4], actions=[], world="yard")]
        cue = FilmAction(
            object="car", world="yard", start=0, end=2, pos=(0, 0, 3), passage=dict(against=["gate"])
        )
        event = schedule_actions(board, [cue])[0]
        self.assertEqual(event["passage"], dict(against=["gate"], mode="sweep", substeps=1))
