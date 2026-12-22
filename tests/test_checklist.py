"""An automatically suggested draft stays distinct from a signed-off test plan."""

from test_engine import Sandbox

from meridian.checklist import propose
from meridian.io import read, write_yaml
from meridian.proof import PoseTest, Proof, ResponseTest, pose_error, review, summarize
from meridian.spec import Pose
from meridian.staging import Storyboard


class Draft(Sandbox):
    def stage(self):
        board = Storyboard.model_validate(
            dict(
                version=1,
                id="test",
                title="Test",
                sets=dict(a="a.yaml", b="b.yaml"),
                shots=[
                    dict(
                        shot="intro",
                        world="a",
                        frames=12,
                        target="lamp:top",
                        note="The first test",
                        switches=[
                            dict(circuit="power", frame=4, level=0),
                            dict(circuit="power", frame=7, level=1),
                        ],
                        reflector=dict(receiver="floor"),
                    ),
                    dict(shot="elsewhere", world="b", frames=5, target="sky", note="World B"),
                    dict(
                        shot="cutback",
                        world="a",
                        frames=5,
                        target="lamp",
                        note="World A again",
                        switches=[dict(circuit="power", frame=2, level=0.3, curve="linear")],
                    ),
                ],
                actions=[
                    dict(
                        object="truck",
                        world="a",
                        start=1,
                        end=10,
                        pos=[0, 0, 9],
                        passage=dict(against=["gate"]),
                    )
                ],
            )
        )
        return dict(
            frames=board.length,
            fps=24,
            shots=board.timeline(),
            sets={
                "a": dict(
                    state_in={"truck": Pose(pos=[0, 0, -1])},
                    lights_in={"power": 1},
                    emitters={"power": ["lamp"]},
                ),
                "b": dict(state_in={}, lights_in={}, emitters={}),
            },
        )

    def test_suggest_from_intent_not_renders(self):
        config, meta = propose(self.stage())
        rules = Proof.model_validate(config)
        self.assertTrue(rules.draft)
        self.assertEqual(rules.cuts, [12, 17])
        self.assertEqual(meta["omitted"], 0)
        self.assertEqual(meta["kinds"]["response"], 4)
        (passage,) = [r for r in rules.checks if r.kind == "passage"]
        self.assertEqual(
            (passage.target, passage.start, passage.stop, passage.against), ("truck", 1, 11, ["gate"])
        )
        checks = rules.checks
        self.assertEqual(
            [
                (r.start, r.stop, r.expected.pos[2])
                for r in checks
                if r.kind == "pose" and r.metric == "translation_error_m"
            ],
            [(0, 2, -1), (10, 12, 9), (17, 22, 9)],
        )
        self.assertEqual(
            [(r.start, r.stop) for r in checks if r.kind == "circuit"],
            [(0, 4), (4, 7), (7, 12), (17, 18), (19, 22)],
        )
        self.assertEqual(
            [(r.start, r.direction) for r in checks if r.kind == "response" and r.reflection],
            [(3, "fall"), (6, "rise")],
        )
        self.assertEqual(set(rules.probes()), {3, 4, 5, 6, 7, 8, 14, 19})
        self.assertEqual(
            [r.mask for r in checks if r.kind == "picture" and r.metric == "area"], ["lamp", "sky", "lamp"]
        )

    def test_draft_flag_and_held_local_offset_on_animated_parent(self):
        self.story["objects"][0].update(
            rot=[0, 34, 4], pos=[-0.2, 0.1, 0.4], motion=dict(type="spin", axis="y", degrees_sec=20)
        )
        self.story["objects"][1].update(
            rot=[0, 0, 6],
            motion=dict(
                type="path", keys=[dict(frame=0), dict(frame=8, pos=[0, 0, 0.2], rot=[5, 14, -30])]
            ),
        )
        model = self.project()
        expected = dict(pos=[0, 0, 0.2], rot=[5, 14, -30])
        rules = [
            dict(
                id=m,
                kind="pose",
                metric=m,
                start=8,
                stop=24,
                target="glow",
                expected=expected,
                maximum=0.00001,
            )
            for m in ("translation_error_m", "rotation_error_deg")
        ]
        cfg = dict(version=1, frames=24, fps=24, draft=True, checks=rules)
        path = self.root / "q.yaml"
        write_yaml(path, cfg)
        first = review(self.root, path, out=self.root / "diagnostic")
        self.assertTrue(first["ok"])
        self.assertTrue(first["partial"])
        self.assertFalse(first["verified"])
        self.assertIn("ENTWURF", first["viewer"].read_text("utf8"))
        self.assertTrue(read(first["report"])["draft"])
        cfg["draft"] = False
        write_yaml(path, cfg)
        self.assertTrue(review(self.root, path)["verified"])
        expected["pos"] = [0, 0, 0.18]
        write_yaml(path, cfg)
        bad = review(self.root, path)
        self.assertEqual(bad["failed"], ["translation_error_m"])
        self.assertEqual(bad["checks"][0]["first_failure"], 8)
        badobj = PoseTest(**dict(rules[0], target="missing"))
        with self.assertRaisesRegex(ValueError, "missing object"):
            pose_error(badobj, model.rig, model.rig.matrices(0))

    def test_three_exposure_relay_without_absolute_colour_assumptions(self):
        args = dict(id="lamp", kind="response", direction="fall", mask="neon", start=9, stop=12)
        rule = ResponseTest(**args)
        high = summarize(rule, [0.93, 0.36, 0.33])
        self.assertTrue(high["ok"])
        self.assertAlmostEqual(high["residual"], 0.05)
        for samples in ([0.8, 0.47, 0.12], [0.1, 0.12, 0.87], [0.73, 0.72, 0.72], [None, 0.4, 0.32]):
            rejected = summarize(rule, samples)
            self.assertFalse(rejected["ok"])
            self.assertEqual(rejected["inspect"], [9, 10, 11])
        self.assertTrue(summarize(ResponseTest(**dict(args, direction="rise")), [0.02, 0.52, 0.51])["ok"])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            summarize(rule, [0.82, 0.12], [9, 11])
        with self.assertRaisesRegex(ValueError, "three exposures"):
            ResponseTest(**dict(args, stop=15))
        rule = ResponseTest(**dict(args, start=13, stop=16))
        doc = Proof(version=1, frames=24, fps=24, checks=[rule])
        with self.assertRaisesRegex(ValueError, "across a cut"):
            doc.timing(self.project())

    def test_large_proposals_report_omissions(self):
        report = self.stage()
        report["sets"]["b"]["state_in"] = {f"prop-{i}": Pose() for i in range(500)}
        cfg, meta = propose(report)
        self.assertEqual(len(cfg["checks"]), 256)
        self.assertGreater(meta["omitted"], 700)
        self.assertTrue(meta["draft"])
        cfg, meta = propose(dict(report, frames=5_000_001))
        self.assertIsNone(cfg)
        self.assertIn("limit", meta["reason"])
