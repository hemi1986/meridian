"""Known timing and ambiguity cases for the optional PCM beat proposal."""

import math
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from meridian.compare import pcm_peaks
from meridian.io import read
from meridian.rhythm import analyse
from meridian.score import Music, Score


class Pulse(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.path = self.root / "mix.wav"

    def pcm(self, rate, data, width=2):
        with wave.open(str(self.path), "wb") as track:
            track.setframerate(rate)
            track.setnchannels(1 if data.ndim == 1 else data.shape[1])
            track.setsampwidth(width)
            values = (data * ((1 << (width * 8 - 1)) - 1)).astype("<i4")
            raw = values.reshape(-1, 1).view("u1")[:, :width]
            track.writeframes(raw.tobytes())

    def taps(self, bpm, offset=0.13, sr=16000, width=2, n=0):
        clip = np.zeros(sr * 10 + n)
        t = np.arange(int(sr * 0.03)) / sr
        for i, start in enumerate(np.arange(offset, 9.96, 60 / bpm)):
            j = round(sr * start)
            clip[j : j + len(t)] = (
                np.sin(2 * math.pi * 857 * t) * np.exp(-220 * t) * (0.93 if i % 2 == 0 else 0.655)
            )
        self.pcm(sr, np.column_stack([clip, -clip]), width)

    def test_accents_stereo_cancellation_and_sample_formats(self):
        for rate, bpm, w in [(16000, 120, 2), (44100, 87, 3), (22050, 172, 4)]:
            with self.subTest(sr=rate):
                self.taps(bpm, sr=rate, width=w)
                result = analyse(self.path)
                self.assertTrue(result["detected"])
                self.assertTrue(result["audio_fits"])
                self.assertAlmostEqual(result["bpm"], bpm, delta=0.13)
                self.assertGreater(result["onset_support"], 0.93)
                music = Music.model_validate(result["music"])
                self.assertAlmostEqual(music.times_s[0], 0.13, delta=0.01)
                self.assertEqual(music.times_s[-1], 10.0)
                self.assertEqual(max(pcm_peaks(self.path)), 255)

    def test_pcm_score_roundtrip_and_read_only_directories(self):
        self.taps(120)
        out = self.root / "pulse"
        report = analyse(self.path, bpm=120, fps=24, out=out)
        self.assertEqual(report["matches"][0]["frame"], 3)
        data = read(out / "music.yaml")
        s = Score.model_validate(
            dict(
                version=1,
                id="test",
                title="Test",
                fps=24,
                sets={"s": "hall.yaml"},
                shots=[
                    dict(
                        shot="cut",
                        world="s",
                        beats=report["beats"],
                        note="Piano test",
                        target="body",
                        mode="hold",
                        radius=0.3,
                    )
                ],
                **data,
            )
        )
        scene, _, timing, track = s.resolve(self.root)
        self.assertEqual(scene.shots[0].frames, 240)
        self.assertEqual(timing["audio_sha256"], report["sha256"])
        self.assertEqual(track, self.path.resolve())
        with self.assertRaisesRegex(ValueError, "new rhythm"):
            analyse(self.path, out=out)
        self.taps(120, n=15)
        result = analyse(self.path)
        self.assertTrue(result["detected"])
        self.assertFalse(result["audio_fits"])
        self.assertNotIn("audio", result["music"])

    def test_steady_noise_and_silence_do_not_invent_a_pulse(self):
        sr = 16000
        t = np.arange(sr * 10) / sr
        for i, chunk in enumerate(
            [t * 0, np.sin(2 * np.pi * 364 * t), np.random.default_rng(42).normal(0, 0.154, len(t))]
        ):
            self.pcm(sr, chunk)
            out = self.root / f"r{i}"
            result = analyse(self.path, out=out)
            self.assertFalse(result["detected"])
            self.assertTrue((out / "rhythm.json").is_file())
            self.assertFalse((out / "music.yaml").exists())
            self.assertNotIn("music", result)

    def test_invalid_args(self):
        self.taps(120)
        for kwargs in (dict(fps=0), dict(fps=121), dict(bpm=5), dict(bpm=math.nan)):
            with self.assertRaises(ValueError):
                analyse(self.path, **kwargs)
        with self.assertRaises(ValueError):
            analyse(self.root / "x.mp3")
