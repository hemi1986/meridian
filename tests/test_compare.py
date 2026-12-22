import json
import tempfile
import unittest
import wave
from pathlib import Path

from meridian.compare import compare
from meridian.io import checksum, write_json, write_yaml


class CutReview(unittest.TestCase):
    def setUp(self):
        store = tempfile.TemporaryDirectory()
        self.addCleanup(store.cleanup)
        self.root = Path(store.name)
        self.out = self.root / "Regie.html"
        self.conf = self.root / "Review.yaml"
        self.media = self.root / "Proben & Ton"
        self.media.mkdir()
        self.src = self.media / "reference.json"
        write_yaml(
            self.conf, dict(version=1, stage="plan", views={"16x9": dict(reference=self.media.name)})
        )
        self.stage = dict(
            version=1,
            fps=24,
            frames=4,
            title="</script><script>window.bad = true</script>",
            sets={"test": {"source": "001"}},
            shots=[
                dict(shot="shot", note="a & b", world="test", film=[0, 4], local=[0, 4], target="house")
            ],
        )
        write_json(self.root / "plan/stage.json", self.stage)
        rows = [dict(frame=i, shot="shot", camera=dict(focus_m=5, vertical_fov_deg=54)) for i in range(4)]
        hashed = {}
        rows[0]["image"] = "first.png"
        rows[3]["image"] = "last.png"
        for name in ("proxy.mp4", "first.png", "last.png"):
            (self.media / name).write_bytes(b"fixture")
            hashed[name] = checksum(self.media / name)
        self.doc = dict(
            version=1,
            guides=False,
            fps=24,
            portrait=False,
            scene="001",
            size=[640, 360],
            frames=4,
            objects={"house": 1},
            files=hashed,
            samples=rows,
        )
        write_json(self.src, self.doc)

    def test_self_contained_offline_data_and_relative_paths(self):
        report = compare(self.conf, self.out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["frames"], 4)
        text = self.out.read_text("utf8")
        self.assertNotIn("</script><script>window.bad", text)
        self.assertNotIn(str(self.root), text)
        self.assertNotIn("/*DATA*/", text)
        data = json.loads(text.split('id="data">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["title"], self.stage["title"])
        self.assertEqual(data["views"]["16x9"]["videos"]["proxy"], "Proben%20%26%20Ton/proxy.mp4")
        with self.assertRaisesRegex(ValueError, "new HTML"):
            compare(self.conf, self.out)

    def test_compare_refuses_wrong_orientation_trims_and_modified_movie(self):
        for key, value in (("portrait", True), ("frames", 3), ("fps", 30), ("scene", "bad")):
            write_json(self.src, {**self.doc, key: value})
            with self.assertRaisesRegex(ValueError, "orientation"):
                compare(self.conf, self.out)
        self.doc["samples"][2]["frame"] = 9
        write_json(self.src, self.doc)
        with self.assertRaisesRegex(ValueError, "misaligned"):
            compare(self.conf, self.out)
        self.doc["samples"][2]["frame"] = 2
        write_json(self.src, self.doc)
        (self.media / "proxy.mp4").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "changed review media"):
            compare(self.conf, self.out)
        self.assertFalse(self.out.exists())

    def test_unscored_pcm_waveform_and_exact_delivery(self):
        path = self.root / "plan/audio.wav"
        with wave.open(str(path), "wb") as track:
            track.setparams((2, 2, 48000, 8000, "NONE", "not compressed"))
            track.writeframes(b"\x00\x40\x00\x00" * 8000)
        self.stage["audio_sha256"] = checksum(path)
        write_json(self.root / "plan/stage.json", self.stage)

        def page(target):
            compare(self.conf, target)
            return json.loads(target.read_text("utf8").split('id="data">', 1)[1].split("</script>", 1)[0])

        draft = page(self.out)
        self.assertEqual(draft["audio"], "plan/audio.wav")
        self.assertTrue(draft["hasAudio"])
        self.assertEqual(len(draft["waveform"]), 720)
        self.assertEqual(max(draft["waveform"]), 255)
        folder = self.root / "film"
        folder.mkdir()
        rel = "example-16x9.mp4"
        (folder / rel).write_bytes(b"finished")
        production = dict(
            version=1,
            audio=checksum(path),
            worlds={"test": "001"},
            films=[rel],
            files={rel: checksum(folder / rel)},
            edit=dict(
                fps=24,
                id="example",
                length=4,
                shots=[dict(world="test", original="shot", offset=0, frames=4)],
            ),
        )
        write_json(folder / "production.json", production)
        write_yaml(
            self.conf,
            dict(version=1, stage="plan", film="film", views={"16x9": dict(reference=self.media.name)}),
        )
        final = page(self.root / "final.html")
        self.assertIsNone(final["audio"])
        self.assertTrue(final["hasAudio"])
        self.assertEqual(final["waveform"], draft["waveform"])
        self.assertEqual(final["views"]["16x9"]["videos"]["film"], "film/" + rel)
        with self.assertRaisesRegex(ValueError, "soundtrack changed"):
            write_json(folder / "production.json", {**production, "audio": "wrong"})
            page(self.root / "bad.html")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            write_json(
                self.root / "plan/stage.json", dict(self.stage, music=dict(audio_sha256=checksum(path)))
            )
            page(self.root / "bad.html")

    def test_exact_film_only_and_track_attachment(self):
        folder = self.root / "delivery"
        rel = "16x9/wide.mp4"
        (folder / "16x9").mkdir(parents=True)
        (folder / rel).write_bytes(b"payload")
        cut = dict(world="test", original="shot", offset=0, frames=4)
        doc = dict(
            version=1,
            audio=None,
            edit=dict(id="wide", length=4, fps=24, shots=[cut]),
            worlds={"test": "001"},
            films=[rel],
            files={rel: checksum(folder / rel)},
        )
        spec = dict(
            version=1, stage="plan", film="delivery", views={"16x9": dict(reference=self.media.name)}
        )
        write_yaml(self.conf, spec)
        for key, other in (("offset", 1), ("frames", 3), ("world", "other"), ("original", "cut")):
            doc["edit"]["shots"] = [{**cut, key: other}]
            write_json(folder / "production.json", doc)
            with self.assertRaisesRegex(ValueError, "stage differ"):
                compare(self.conf, self.out)
        doc["edit"]["shots"] = [cut]
        write_json(folder / "production.json", doc)
        self.assertTrue(compare(self.conf, self.out)["ok"])
        self.assertIn("delivery/16x9/wide.mp4", self.out.read_text(encoding="utf-8"))

    def test_intercut_uses_set_local_times_and_film_order(self):
        self.stage["sets"]["other"] = {"source": "002"}
        shots = self.stage["shots"] = []
        self.doc["worlds"] = {"test": "001", "other": "002"}
        for idx, (w, first) in enumerate([("test", 0), ("other", 0), ("test", 2), ("other", 2)]):
            local_first = first // 2
            shots.append(
                dict(
                    shot="x" + str(idx),
                    world=w,
                    film=[idx, idx + 1],
                    local=[local_first, local_first + 1],
                    note="switch",
                    target="body",
                )
            )
            self.doc["samples"][idx].update(
                world=w,
                source_frame=local_first,
                source_shot="x" + str(idx),
                shot=f"shot-{idx + 1:03}",
                image="first.png",
            )
        write_json(self.root / "plan/stage.json", self.stage)
        write_json(self.src, self.doc)
        self.assertEqual(compare(self.conf, self.out)["frames"], 4)
        self.doc["samples"][2]["source_frame"] = 2
        write_json(self.src, self.doc)
        with self.assertRaisesRegex(ValueError, "misaligned"):
            compare(self.conf, self.root / "other.html")

    def test_links_cannot_escape_or_load_unverified_controls(self):
        spec = dict(version=1, stage="plan", views={"16x9": dict(reference=self.media.name)})
        for bad in ["../other.mp4", "https://invalid.invalid/example", "plan"]:
            write_yaml(self.conf, {**spec, "links": {"File": bad}})
            with self.assertRaises(ValueError):
                compare(self.conf, self.out)
        spec["views"]["16x9"]["mask"] = "mask"
        write_yaml(self.conf, spec)
        write_json(self.root / "mask/mask.json", dict(version=1, reference_sha256="wrong"))
        with self.assertRaisesRegex(ValueError, "mask mismatch"):
            compare(self.conf, self.out)
