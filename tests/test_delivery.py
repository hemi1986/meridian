"""Signal tests and an opt-in real OpenGL + FFmpeg export from a blank cache."""

import os
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from meridian.coreslopper import Board, stage
from meridian.delivery import RenderJob, frame_list, linear_exr, measure, sheet_heading
from meridian.handoff import handoff
from meridian.hdr import LUT, eotf, planar
from meridian.io import HOME, checksum, read, write, write_yaml
from meridian.project import Project
from meridian.quality import photometry, spatial
from meridian.render import Profile, Renderer
from meridian.sound import mix, video_hash


class Signal(unittest.TestCase):
    def test_contact_sheet_avoids_missing_glyphs(self):
        title = "Gewitter über dem Prüfspiegel"
        shown, font = sheet_heading(title, "sky")
        self.assertIn(shown, (title, "sky"))
        for c in set(shown):
            if not c.isspace():
                self.assertNotEqual(bytes(font.getmask(c)), bytes(font.getmask("\u0378")))
        self.assertEqual(sheet_heading("A\nB", "sky")[0], "A B")
        self.assertEqual(sheet_heading(" \u0378", "sky")[0], "sky")
        self.assertEqual(sheet_heading("   ", "sky")[0], "sky")

    def test_pq_neutral_steps(self):
        self.assertAlmostEqual(float(eotf(0.5080784215)), 100.0, places=4)
        self.assertAlmostEqual(float(eotf(0.7518270962)), 1000.0, places=3)
        rgba = np.zeros((4, 4, 4), dtype=np.uint16)
        rgba[0:2, :, :3] = round(0.7518270962 * 65535)
        data, cll, fall = planar(rgba, LUT)
        self.assertAlmostEqual(cll, 1000, delta=0.1)
        self.assertAlmostEqual(fall, 500, delta=0.1)
        self.assertTrue(np.all(data[:8] == 64))
        self.assertTrue(np.all(data[8:16] == 723))
        self.assertTrue(np.all(data[16:] == 512))

    def test_openexr_without_clamping(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "linear.exr"
            chart = np.full((7, 13, 3), [0.25, 2.0, 64.0], dtype=np.float32)
            chart[0, 0] = [12.0, 4.0, 0.123]
            linear_exr(path, chart)
            b = path.read_bytes()
            self.assertEqual(struct.unpack_from("<II", b), (20000630, 2))
            cursor = 8
            while b[cursor]:
                cursor = b.index(0, b.index(0, cursor) + 1) + 1
                cursor += 4 + struct.unpack_from("<I", b, cursor)[0]
            offsets = struct.unpack_from("<7Q", b, cursor + 1)
            for y, offset in enumerate(offsets):
                self.assertEqual(struct.unpack_from("<ii", b, offset), (y, 78))
                pixels = np.frombuffer(b, dtype="<f2", count=39, offset=offset + 8)
                np.testing.assert_array_equal(pixels.reshape(3, 13)[::-1].T, chart[y].astype("f2"))
            with self.assertRaises(ValueError):
                linear_exr(path, chart + np.inf)


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "set MERIDIAN_GPU_TESTS=1 for OpenGL 4.3")
class EndToEnd(unittest.TestCase):
    def test_real_render_and_handoff(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            scene = read(HOME / "fixtures/gauge.yaml")
            write_yaml(root / "studio/scene.yaml", scene)
            p = Project(root)
            self.assertTrue(spatial(p)["ok"])
            profile = Profile(144, 2, 64, 1024, hdr=True)
            job = RenderJob(p, profile)
            indices = frame_list(p)
            a = job.render([0, 5, 13, 14, 23])
            self.assertEqual(a["created"], 5)
            self.assertEqual(len(job.pending(indices)), 19)
            result = job.render(indices)
            self.assertEqual(result["reused"], 5)
            self.assertEqual(job.render(indices)["created"], 0)
            images = {i: checksum(job.file(i)) for i in indices}
            old_pq = checksum(job.file(5).with_suffix(".pqz"))
            job.file(5).with_suffix(".pqz").write_bytes(b"damaged")
            job.file(14).write_bytes(b"damaged")
            write(job.file(13).with_suffix(".json"), "{}")
            self.assertEqual(job.pending(indices), [5, 13, 14])
            self.assertFalse(photometry(job, indices)["ok"])
            self.assertEqual(job.render(indices)["created"], 3)
            self.assertEqual(old_pq, checksum(job.file(5).with_suffix(".pqz")))
            self.assertEqual(images, {i: checksum(job.file(i)) for i in indices})
            self.assertTrue(photometry(job, indices)["ok"])
            landscape = root / "wide"
            job.export(landscape)
            pq = landscape / "gauge-hdr.mp4"
            self.assertEqual(measure(pq)["codec"], "hevc")
            self.assertEqual(measure(pq)["frames"], 24)
            job.sheet([0, 5, 14, 23], landscape / "contact.jpg")
            with Renderer(p, Profile(144, 1, 64, 1024, gi="path")) as renderer:
                film = renderer.frame(5, linear=True)
                self.assertTrue(np.isfinite(film).all())
                self.assertGreater(float(film.max()), 1.0)
                self.assertEqual(film.shape, (144, 256, 3))
            portrait = root / "vertical"
            alt = RenderJob(p, Profile(144, 1, 64, 1024, portrait=True))
            alt.render(indices[::-1])
            alt.export(portrait)
            music = root / "song.wav"
            wave = np.sin(np.arange(48000) * 2 * np.pi * 440 / 48000) * 6000
            wavfile.write(music, 48000, wave.astype("i2"))
            mixed = root / "movie.mp4"
            report = mix(pq, music, mixed)
            self.assertEqual(report["media"]["audio"], "aac")
            self.assertEqual(video_hash(mixed), video_hash(pq))
            bundle = root / "deliver"
            exported = handoff(p, landscape, bundle, portrait, music)
            target = exported["project"]
            self.assertEqual(Board(target).span("shot-002"), (14, 24))
            self.assertEqual(read(target / "project.yaml")["distribution"], "internal")
            from meridian.screen import Programme, describe, screen

            data = dict(
                project=".",
                delivery="wide",
                label="Probe",
                title="Review",
                formats=[
                    dict(label="Standard", file="wide/gauge.mp4"),
                    dict(label="Vertikal", file="vertical/gauge.mp4", delivery="vertical"),
                ],
            )
            details = describe(Programme.model_validate(data), p, root)
            self.assertNotEqual(details["formats"][0]["track"], details["formats"][1]["track"])
            self.assertEqual(details["formats"][1]["clips"][0], "vertical/clips/shot-001.mp4")
            self.assertEqual(len(details["optics"][details["formats"][0]["track"]]), 24)
            write_yaml(root / "testpage.yaml", dict(version=1, films=[data]))
            page = screen(root / "testpage.yaml", root / "Meridian.html")
            self.assertEqual(page["films"], ["gauge"])
            self.assertNotIn(str(root), (root / "Meridian.html").read_text(encoding="utf-8"))

            self.assertTrue((bundle / "local/motion/MeridianPlate.tsx").is_file())
            self.assertEqual(len(list((target / "assets/footage").glob("*.mp4"))), 4)
            self.assertEqual(len(list((target / "studio/receipts").glob("*.json"))), 2)
            with self.assertRaises(ValueError):
                handoff(p, landscape, bundle)
            stage(p, landscape, target)
            stage(p, portrait, target)
            external = target / "assets/footage/gauge-shot-002.mp4"
            external.write_bytes(b"user edit")
            with self.assertRaisesRegex(ValueError, "preserving"):
                stage(p, landscape, target)
            self.assertEqual(external.read_bytes(), b"user edit")
            wavfile.write(music, 48000, np.zeros(15000, dtype="i2"))
            with self.assertRaisesRegex(ValueError, "length"):
                mix(pq, music, mixed)
            with self.assertRaises(ValueError):
                handoff(p, landscape, root / "bad", track=music)
            self.assertFalse((root / "bad").exists())
            clip = landscape / "clips/shot-001.mp4"
            clip.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "clip checksum"):
                describe(Programme.model_validate(data), p, root)
            with self.assertRaisesRegex(ValueError, "checksum"):
                stage(p, landscape, target)
            scene["seed"] += 2
            write_yaml(root / "studio/scene.yaml", scene)
            with self.assertRaisesRegex(ValueError, "stale"):
                stage(Project(root), landscape, target)
