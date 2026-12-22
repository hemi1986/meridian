"""An ordinary studio installation must be able to build LAST STOP offline."""

import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from meridian.io import checksum, read
from meridian.light import card_data
from meridian.project import Project
from meridian.proof import Proof, review
from meridian.spec import Panel
from meridian.staging import stage
from tools.laststop import create


class LastStop(unittest.TestCase):
    def test_from_public_studies_to_an_edit_with_the_exact_relay_and_stop(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            board = create(temp / "src")
            cache = temp / "cache"
            result = stage(board, temp / "film", cache=cache)
            self.assertTrue(result["ok"])
            self.assertEqual((result["shots"], result["frames"]), (5, 288))
            prod = read(result["production"])
            self.assertFalse(prod["portrait"])
            self.assertFalse(prod["coreslopper"])
            report = read(result["report"])
            draft = Proof.model_validate(read(result["checklist"]))
            self.assertTrue(draft.draft)
            self.assertEqual(len(draft.checks), 41)
            self.assertEqual(report["checklist"]["kinds"]["focus"], 9)
            self.assertEqual(report["checklist"]["omitted"], 0)
            self.assertEqual(report["checklist"]["kinds"]["response"], 10)
            early = review(
                result["production"], result["checklist"], edit=True, phase="motion", cache=cache
            )
            self.assertTrue(early["ok"])
            self.assertFalse(early["verified"])
            self.assertEqual(len(early["checks"]), 21)
            self.assertEqual(
                set(draft.probes()) & {172, 173, 174, 187, 188, 189}, {172, 173, 174, 187, 188, 189}
            )
            routes = review(
                result["production"], board.parent / "passage.yaml", edit=True, phase="motion", cache=cache
            )
            self.assertTrue(routes["verified"], routes["failed"])
            self.assertEqual([x["passage"]["evaluations"] for x in routes["checks"]], [121, 361, 361])
            lark = report["sets"]["lark"]
            changes = lark["detail"]["parts"]
            self.assertEqual(lark["detail"]["translation_m"], {})
            for obj, kind in (
                ("shop", "garage"),
                ("pickup", "pickup"),
                ("regular", "pump"),
                ("rear", "axle"),
            ):
                self.assertEqual(changes[obj]["asset"], f"layby.{kind}@2")
                self.assertGreater(changes[obj]["after"], changes[obj]["before"])
            self.assertEqual(sum(v.get("asset") == "layby.stock@2" for v in changes.values()), 52)
            self.assertNotIn("swarf", changes)
            self.assertEqual(len(changes), 75)
            self.assertEqual(
                lark["triangles"] - sum(item["after"] - item["before"] for item in changes.values()), 783849
            )
            self.assertIn("lacquer", changes["pickup"]["result"]["finish_slots"])
            self.assertIn("carpaint", changes["pickup"]["stock"]["finish_slots"])
            page = Path(result["viewer"]).read_text("utf-8")
            self.assertIn('id="workshop"', page)
            self.assertIn('id="locate"', page)
            self.assertEqual(lark["lights_in"], {"sign": 1.0})
            self.assertEqual(lark["lights_out"], {"sign": 0.0})
            self.assertEqual(len(lark["references"]), 7)
            for ref in lark["references"].values():
                self.assertIsNone(ref["sha256"])
                self.assertTrue(ref["objects"] or ref["shots"])
            self.assertEqual(lark["surfaces"]["oil"]["on"], "shop:desk")
            self.assertEqual(len(lark["surfaces"]["oil"]["items"]), 2)
            for shelf, count in enumerate([16, 17, 19], 1):
                group = lark["surfaces"][f"shelf-{shelf}"]
                self.assertEqual((group["on"], len(group["items"])), ("shop", count))
                for item in group["items"].values():
                    self.assertAlmostEqual(item["lower_m"][1], 0, places=5)
                    self.assertLess(item["upper_m"][1], 0.297)
            self.assertEqual(lark["state_in"]["pickup"]["pos"], [0, 0, -12.4])
            self.assertEqual(lark["state_out"]["pickup"]["pos"], [0, 0, 0])
            self.assertEqual(report["shots"][0]["actions"][-1]["film"], [66, 120])
            next_board = board.parent / "return.yaml"
            with self.assertRaisesRegex(ValueError, "carry"):
                stage(next_board, plan_only=True, cache=cache)
            sequel = stage(next_board, temp / "next", cache=cache, match=result["report"], carry=True)
            self.assertTrue(sequel["ok"])
            again = read(sequel["report"])["sets"]["lark"]
            self.assertEqual(lark["signature"], again["signature"])
            self.assertEqual(lark["state_out"], again["state_in"])
            self.assertEqual(lark["lights_out"], again["lights_out"])
            a = Project(temp / "film/sets/lark", cache)
            b = Project(temp / "next/sets/lark", cache)
            self.assertEqual((lark["rain_in_s"], lark["rain_out_s"]), (0, 12))
            self.assertEqual((again["rain_in_s"], again["rain_out_s"]), (12, 15))
            self.assertEqual(a.scene.environment.rain.offset_s, 0)
            for rules, plan, count, pending in [
                ("shelter", result, 5, 0),
                ("focus", result, 7, 0),
                ("cashier", sequel, 10, 5),
            ]:
                draft = review(
                    plan["production"],
                    board.parent / f"{rules}.yaml",
                    edit=True,
                    phase="motion",
                    cache=cache,
                )
                self.assertTrue(draft["ok"], draft["failed"])
                self.assertEqual(draft["verified"], not pending)
                self.assertEqual(len(draft["checks"]), count)
                self.assertEqual(len(draft["pending"]), pending)
            self.assertEqual(b.scene.environment.rain.offset_s, 12)
            end = a.rig.matrices(287)
            for frame in (0, 34.375, 71):
                for k, matrix in b.rig.matrices(frame).items():
                    np.testing.assert_array_equal(matrix, end[k])
            del a, b
            contract = read(board.parent / "proof.yaml")
            Proof.model_validate(contract)
            proof = review(
                result["production"], board.parent / "proof.yaml", edit=True, cache=cache, phase="motion"
            )
            self.assertTrue(proof["partial"])
            self.assertFalse(proof["verified"])
            self.assertTrue(proof["ok"], proof["failed"])
            checks = {q["id"]: q for q in proof["checks"]}
            sound = read(board.parent / "sound.json")
            self.assertEqual(sound["stop"], 120)
            self.assertEqual(
                [s["frame"] for s in sound["sign"]], [e[0] for e in checks["stromkreis"]["events"][1:]]
            )
            track = result["production"].parent / prod["audio"]
            self.assertEqual(report["audio_sha256"], checksum(track))

            def get(file, length=576000):
                with wave.open(str(file), "rb") as f:
                    self.assertEqual(
                        (f.getnframes(), f.getframerate(), f.getnchannels()), (length, 48000, 2)
                    )
                    return np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.int32)

            reprise = sequel["production"].parent / read(sequel["production"])["audio"]
            self.assertEqual(checksum(reprise), checksum(board.parent / "kasse.wav"))
            sound_b = get(reprise, 144000)
            self.assertTrue(8000 < np.abs(sound_b).max() < 28000)
            self.assertFalse(np.array_equal(sound_b[::2], sound_b[1::2]))
            mix = get(track)
            self.assertTrue(19000 < np.abs(mix).max() < 28000)
            self.assertLessEqual(
                np.abs(
                    mix
                    - sum(get(board.parent / name) for name in ("regen.wav", "pickup.wav", "relais.wav"))
                ).max(),
                2,
            )

    def test_headlight_angles_and_card_visibility_keep_independent_bake_channels(self):
        args = dict(
            pos=[0, 0, 0],
            aim=[0, 0, 1],
            size=[0.2, 0.3],
            circuit="lights",
            radiance=[100, 80, 40],
            cone_deg=[62, 22],
            specular=0.22,
        )
        p = Panel(**args)
        for levels, slots, emission in (
            ({"lights": 0.2}, None, [20, 16, 8, -0.78]),
            (None, {"lights": 2}, [100, 80, 40, 2]),
        ):
            rec = card_data([p], np.eye(4), levels=levels, slots=slots)[0]
            np.testing.assert_allclose(rec[1:3, 3], 1 / np.tan(np.deg2rad([31, 11])))
            np.testing.assert_allclose(rec[3], emission)
        for invalid in [dict(specular=2), dict(cone_deg=[0.1, 10]), dict(cone_deg=[90, 180])]:
            with self.assertRaises(ValueError):
                Panel(**dict(args, **invalid))
