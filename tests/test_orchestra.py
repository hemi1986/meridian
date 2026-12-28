import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from pydantic import ValidationError
from scipy.io import wavfile

from meridian.io import write_yaml
from meridian.orchestra import RATE, Orchestra, Voice, index, limit, loudness, midi, perform, pitch


def tone(path, hz, seconds=1.5, silence=0.0, rate=RATE, gain=0.3):
    t = np.arange(int(seconds * rate)) / rate
    y = gain * (np.sin(2 * np.pi * hz * t) + 0.5 * np.sin(4 * np.pi * hz * t)) * np.exp(-t)
    y = np.concatenate([np.zeros(int(silence * rate)), y])
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, rate, (y * 32767).astype(np.int16))


def film(**more):
    return (
        dict(
            version=1,
            id="probe",
            frames=48,
            beats=[0, 12, 24, 36, 48],
            instruments={"organ": {"files": "Organ/", "held": True, "room": 0}},
            voices=[{"instrument": "organ", "at": 1, "play": "A4/1"}],
        )
        | more
    )


class OrchestraTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.library = self.root / "library"
        # This player counts octaves one lower and starts late.
        for name, hz in (("A3", 440.0), ("D4", 587.33), ("A2", 220.0)):
            tone(self.library / f"Organ/organ_{name}_v1.wav", hz, silence=0.2)
        self.index = self.root / "index.json"
        self.report = index(self.library, self.index)

    def play(self, doc):
        path = self.root / "score.yaml"
        write_yaml(path, doc)
        out = self.root / "track.wav"
        result = perform(path, self.library, self.index, out)
        return result, wavfile.read(out)[1].astype(np.float64) / 32767

    def test_index_measures_entry_and_octave(self):
        self.assertEqual(self.report["tuning"]["Organ"]["octaves"], 1)
        for item in json.loads(self.index.read_text())["recordings"]:
            self.assertAlmostEqual(item["note"], item["named"] + 12, delta=0.05)
            self.assertAlmostEqual(item["start"] / RATE, 0.2, delta=0.01)

    def test_truncated_recording_is_reported(self):
        broken = self.library / "Organ/organ_E4_v1.wav"
        tone(broken, 659.26)
        broken.write_bytes(broken.read_bytes()[:40000])
        self.assertIn("truncated", index(self.library, self.index)["unreadable"][0]["reason"])

    def test_note_sounds_on_its_frame_at_the_written_pitch(self):
        for written in ("A4", "C5"):
            result, track = self.play(
                film(voices=[{"instrument": "organ", "at": 1, "play": f"{written}/1"}])
            )
            self.assertEqual(result["samples"], 2 * RATE)
            first = np.argmax(np.abs(track[:, 0]) > 0.02) / RATE
            self.assertAlmostEqual(first, 0.5, delta=0.02)
            self.assertAlmostEqual(pitch(track[int(0.6 * RATE) :, 0]), midi(written), delta=0.1)
            self.assertAlmostEqual(result["loudness_lufs"], -15, delta=0.5)

    def test_hush_stops_the_room(self):
        doc = film(hushes=[{"frame": 24, "until": 36}])
        doc["instruments"]["organ"]["room"] = 1
        _, track = self.play(doc)
        self.assertLess(np.abs(track[int(1.1 * RATE) : int(1.49 * RATE)]).max(), 1e-4)

    def test_swell_grows_inside_one_note(self):
        voice = {"instrument": "organ", "at": 0, "play": "A4/2", "swell_db": [-30, 0]}
        _, track = self.play(film(voices=[voice]))
        early, late = (np.abs(track[int(a * RATE) : int((a + 0.1) * RATE)]).max() for a in (0.1, 0.85))
        self.assertGreater(late, 4 * early)

    def test_sound_stays_inside_the_project(self):
        tone(self.root / "crack.wav", 300, 0.2)
        result, _ = self.play(film(sounds=[{"file": "crack.wav", "frame": 40, "gain_db": 6}]))
        self.assertEqual(result["sounds"], 1)
        with self.assertRaises(ValueError):
            self.play(film(sounds=[{"file": "../crack.wav", "frame": 4}]))

    def test_far_notes_are_reported(self):
        result, _ = self.play(film(voices=[{"instrument": "organ", "at": 0, "play": "A5/1"}]))
        self.assertIn("semitones", result["review"][0])

    def test_score_too_quiet_to_measure_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "too quiet"):
            self.play(film(voices=[{"instrument": "organ", "at": 0, "play": "A4/1", "gain_db": -60}]))

    def test_same_score_same_track(self):
        self.assertEqual(self.play(film())[0]["sha256"], self.play(film())[0]["sha256"])

    def test_phrase_and_length_are_checked(self):
        notes = list(Voice(instrument="organ", at=2, play="D3+A3!/1 r/.5 Bb3?/0.5", repeat=2).notes())
        self.assertEqual([(n[0], n[2]) for n in notes[:3]], [(2, 50), (2, 57), (3.5, 58)])
        self.assertEqual(notes[3][0], 4)
        for broken in ("H3/1", "A4", "A4/0"):
            with self.assertRaises(ValidationError):
                Orchestra.model_validate(film(voices=[{"instrument": "organ", "at": 0, "play": broken}]))
        with self.assertRaises(ValidationError):
            Orchestra.model_validate(film(voices=[{"instrument": "organ", "at": 3, "play": "A4/2"}]))

    def test_limiter_and_loudness(self):
        t = np.arange(RATE * 2) / RATE
        sine = np.repeat(np.sin(2 * np.pi * 997 * t)[:, None], 2, axis=1)
        self.assertAlmostEqual(loudness(sine * 0.1), -20, delta=0.2)
        self.assertLessEqual(np.abs(limit(sine * 5)).max(), 0.88 + 1e-9)


if __name__ == "__main__":
    unittest.main()
