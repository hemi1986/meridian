import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from meridian.director import compose
from meridian.io import read, write_yaml
from meridian.motion import Lens, Rig, TimedPath, joint
from meridian.score import Score, cues
from meridian.spec import Key, Scene
from meridian.staging import animate, stage

ROOT = Path(__file__).resolve().parents[1]


def score(beats=(4, 4, 4), bpm=96):
    return dict(
        version=1,
        id="pulse",
        title="Bahn",
        sets=dict(hall="set.yaml"),
        music=dict(bpm=bpm, marks={"stop": 8}),
        shots=[
            dict(
                shot=f"part-{i}",
                beats=n,
                world="hall",
                note="Ankunft",
                target="body",
                mode="approach",
                move_beats=[1, 3],
                yaw=0,
                pitch=0,
                radius=0.27,
            )
            for i, n in enumerate(beats)
        ],
    )


class Timing(unittest.TestCase):
    def test_long_form_has_no_rounding_drift(self):
        data = score([4] * 650, 123.45)
        data["music"]["offset_s"] = 0.372
        _, edit, meta, _ = Score.model_validate(data).resolve(ROOT)
        self.assertEqual(edit[0]["film"][0], 0)
        self.assertEqual(meta["frames"], round((650 * 4 * 60 / 123.45 + 0.372) * 24))
        self.assertLessEqual(max(abs(c["boundary"]["error_ms"]) for c in meta["cuts"]), 500 / 24 + 0.000001)
        self.assertEqual(meta["cuts"][0]["camera_film"], [21, 44])
        self.assertEqual(meta["marks"]["stop"]["frame"], 102)

    def test_measured_swing_including_pickup_and_fx(self):
        doc = score()
        doc["music"] = dict(
            times_s=[0.125, 0.625, 1, 1.75, 2, 2.4, 3.3, 4, 4.4, 5, 5.75, 6, 6.6], marks=dict(accent=1.5)
        )
        doc["shots"][1]["effects"] = [dict(id="air", kind="steam", start=0.5, stop=1)]
        plan, edit, report, _ = Score.model_validate(doc).resolve(ROOT)
        self.assertEqual(edit[0]["film"], [0, 48])
        self.assertEqual(edit[1]["effects"][0]["film"], [53, 58])
        self.assertEqual(report["marks"]["accent"]["frame"], 20)
        t = plan.shots[0]
        self.assertEqual(t.frames, 48)
        for portrait in (False, True):
            lens = Lens(compose(t.motion(), portrait))

            def eye(k):
                return lens.sample(k / 47, "a", k, {"body": np.eye(4)}).eye

            np.testing.assert_allclose(eye(0), eye(15))
            np.testing.assert_allclose(eye(42), eye(47))
            self.assertLess(eye(29)[2], eye(15)[2])

    def test_brake_straddles_two_cuts_axles_do_not_slide(self):
        doc = score()
        doc["music"]["actions"] = [
            dict(world="hall", object="body", start=0, end=8, pos=[0, 0, 15], curve="brake")
        ]
        _, timeline, _, _ = Score.model_validate(doc).resolve(ROOT)
        self.assertEqual(timeline[0]["actions"][0]["local"], [0, 120])
        s = Scene.model_validate(
            dict(
                version=1,
                id="test",
                title="Test",
                fps=24,
                seed=1,
                environment=dict(sun=[1, 1, 0]),
                objects=[
                    dict(id="body", asset="kit.solid@1", params=dict(size=[1, 1, 1])),
                    dict(
                        id="axle",
                        asset="kit.solid@1",
                        params=dict(size=[1, 1, 1]),
                        attach="body",
                        motion=dict(type="axle", radius=0.45),
                    ),
                ],
                shots=[
                    dict(
                        id="a",
                        frames=180,
                        note="Stop",
                        camera=dict(keys=[dict(t=i, fov=42, eye=[0, 0, 8], aim=[0, 0, 0]) for i in [0, 1]]),
                    )
                ],
            )
        )
        nodes, end = animate(s.objects, timeline, [], {})
        rig = Rig(s.model_copy(update={"objects": nodes}))
        self.assertEqual(end["body"].pos[-1], 15)
        for t in (64, 0, 30, 119.99, 60, 120, 121, 90, 64):
            d = 15 * (1 - max(0, 1 - t / 120) ** 2)
            transforms = rig.matrices(t)
            self.assertAlmostEqual(transforms["body"][2, 3], d)
            self.assertAlmostEqual(transforms["axle"][2, 1], np.sin(d / 0.45))
        nodes[0].motion.keys[1].rot = (0, 30, 0)
        with self.assertRaisesRegex(ValueError, "align axle"):
            Rig(s.model_copy(update={"objects": nodes}))

    def test_motion_holds(self):
        for curve, q in (("linear", 0.25), ("ease", 0.15625), ("brake", 0.4375), ("launch", 0.0625)):
            path = TimedPath(
                [Key(frame=0), Key(frame=4, pos=(1, 0, 0), curve=curve), Key(frame=15, pos=(1, 0, 0))]
            )
            for t, expected in [(-1, 0), (1, q), (4, 1), (10, 1), (18, 1)]:
                self.assertAlmostEqual(joint(path, t, 24)[0, 3], expected)

    def test_invalid_music(self):
        for fields in [
            dict(bpm=0),
            dict(bpm=96, times_s=[0, 1]),
            dict(times_s=[0, 1, 0.5]),
            dict(times_s=[0, 1]),
            dict(bpm=96, marks=dict(end=12)),
            dict(bpm=96, actions=[dict(object="body", world="hall", start=2, end=2.001)]),
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                Score.model_validate(score() | dict(music=fields)).resolve(ROOT)
        doc = score()
        doc["music"]["actions"] = [dict(object="body", world="hall", start=0, end=9)]
        doc["sets"]["ctrl"] = "ctrl.yaml"
        doc["shots"][1]["world"] = "ctrl"
        with self.assertRaisesRegex(ValueError, "inactive set"):
            Score.model_validate(doc).resolve(ROOT)
        for key, value in (
            ("beats", 0),
            ("move_beats", [3.0, 3.01]),
            ("move_beats", [3, 5]),
            ("frames", 12),
        ):
            doc = score()
            doc["shots"][0][key] = value
            with self.assertRaises(ValueError):
                Score.model_validate(doc).resolve(ROOT)

    def test_score_audio_is_checked_and_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            board = score([4])
            board["music"].update(audio="loop.wav", marks=dict(beat=0.5))
            write_yaml(
                root / "set.yaml",
                dict(
                    version=1,
                    seed=4,
                    floor=dict(size=[8, 8], height=5),
                    environment=dict(sun=[1, 1, 1]),
                    objects=[
                        dict(
                            id="body",
                            asset="kit.solid@1",
                            pos=[0, 1, 0],
                            params=dict(size=[0.24, 0.24, 0.24]),
                        )
                    ],
                ),
            )
            file = root / "score.yaml"
            write_yaml(file, board)
            for n in (17000, 20000):
                with wave.open(str(root / "loop.wav"), "wb") as w:
                    w.setparams((1, 2, 8000, n, "NONE", ""))
                    w.writeframes(bytes(n * 2))
                if n == 17000:
                    with self.assertRaisesRegex(ValueError, "cover"):
                        cues(file)
            self.assertEqual(cues(file)["frames"], 60)
            out = root / "staged"
            reply = stage(file, out)
            self.assertTrue(reply["ok"], str(reply)[:600])
            self.assertEqual(read(out / "production.yaml")["audio"], "music.wav")
            self.assertEqual((root / "loop.wav").read_bytes(), (out / "music.wav").read_bytes())
            self.assertEqual(cues(file), read(out / "stage.json")["music"])
            self.assertAlmostEqual(
                read(out / "sets/hall/studio/scene.yaml")["shots"][0]["camera"]["window"]["end"], 45 / 59
            )
