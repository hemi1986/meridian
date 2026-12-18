"""Compose the 24 s ORBITAL score and a 10 Hz RMS envelope, offline.

This score is deliberately independent of the renderer. The delivered picture
is silent. Only the edit uses the music, so a client can replace it.
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
N = SR * 24
TAU = np.pi * 2
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "projects/orbital"


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def sine(phase):
    return np.sin(TAU * phase)


def smooth(t, start, end):
    f = np.clip((t - start) / (end - start), 0, 1)
    return f * f * (3 - 2 * f)


def filter_wave(x, lo=0, hi=0, order=3):
    if lo and hi:
        btype, w = "bandpass", (lo, hi)
    elif lo:
        btype, w = "highpass", lo
    else:
        btype, w = "lowpass", hi
    return signal.sosfilt(signal.butter(order, w, fs=SR, btype=btype, output="sos"), x, axis=0)


class Score:
    def __init__(self):
        self.rng = np.random.default_rng(780403)
        self.dry = np.zeros((N, 2))
        self.send = self.dry.copy()
        self.t = np.arange(N) / SR

    def add(self, start, wave, gain, pan=0, wet=0.36):
        i = round(start * SR)
        count = min(len(wave), N - i)
        p = TAU * (1 + pan) / 16
        end = self.dry[i : i + count]
        stem = gain * wave[:count, None] * [np.cos(p), np.sin(p)]
        end += stem
        self.send[i : i + count] += wet * stem

    def hiss(self, d, lo, hi):
        raw = filter_wave(self.rng.normal(size=round(d * SR)), lo, hi)
        return raw / np.std(raw)

    def bow(self, start, d, note, gain, pan):
        t = self.t[: round(SR * d)]
        f = hz(note)
        ar = self.rng.uniform(0.65, 1.3)
        env = smooth(t, 0, ar) * (1 - smooth(t, d * 0.59, d))
        # Two independent players, very small changes of pressure and intonation.
        for j in [-1, 1]:
            phase = f * (t * (1 + j * self.rng.uniform(0.0006, 0.0021)) + 0.00026 * sine(t * 0.38 + pan))
            phase += self.rng.random() + 0.008 * sine(4.99 * t + pan)
            w = sine(phase)
            press = 0.68 + 0.21 * sine(0.28 * t + pan) + 0.1 * sine(0.74 * t)
            for k, amp in enumerate([0.33, 0.16, 0.12, 0.07, 0.058, 0.031, 0.02], 2):
                w += amp * press * sine(k * phase + self.rng.random())
            self.add(start, w * env * (0.76 + 0.24 * press), gain * 0.62, pan + j * 0.25, 0.87)

    def key(self, start, note, gain, pan):
        t = self.t[: SR * 6]
        f = hz(note)
        w = np.zeros(len(t))
        for ratio, a, decay in [
            (1, 0.95, 1.33),
            (2.005, 0.46, 0.91),
            (3.001, 0.13, 0.42),
            (4.13, 0.098, 0.19),
            (6.9, 0.05, 0.06),
        ]:
            w += a * sine(f * ratio * t + 0.035 * sine(t * 4.3)) * np.exp(-t / decay)
        w += 0.065 * self.hiss(6, 250, 3300) * np.exp(-t * 92)
        self.add(start, w * smooth(t, 0, 0.009) * (1 - smooth(t, 4.4, 6)), gain, pan, 1.0)

    def bass(self, start, d, note, gain):
        t = self.t[: round(SR * d)]
        env = smooth(t, 0, 0.08) * (1 - smooth(t, d - 0.6, d))
        f = hz(note)
        w = sine(f * t) + 0.39 * sine(f * t * 2) + 0.16 * sine(f * t * 3.007) + 0.08 * sine(f * t * 4.005)
        self.add(start, w * env * gain, 0.35, 0, 0.091)

    def impact(self, start, gain, pan):
        t = self.t[: SR * 3]
        w = sine(44 * t - 2.25 * np.exp(-42 * t)) * np.exp(-t * 4.8)
        w += 0.21 * sine(114 * t - 0.24 * np.exp(-55 * t)) * np.exp(-t * 8.2)
        w += 0.072 * self.hiss(3, 78, 450) * np.exp(-t * 10)
        self.add(start, w * smooth(t, 0, 0.003), gain, pan, 0.35)

    def catch(self, start, end, pan):
        self.impact(start, 0.66, pan)
        t = self.t[:SR]
        # Hull and latch resonances are musical foley, not sound through space.
        for when, g, s in [
            (start, 0.38, 1.0),
            (start + 0.09, 0.12, 1.13),
            (end - 0.068, 0.18, 1.4),
            (end, 0.38, 0.84),
            (end + 0.155, 0.09, 1.06),
        ]:
            w = 0.59 * self.hiss(1, 930, 7120) * np.exp(-t * 69)
            for freq, amp, decay in [
                (166, 0.62, 0.094),
                (420, 0.32, 0.052),
                (925, 0.21, 0.128),
                (1903, 0.08, 0.23),
                (2950, 0.046, 0.09),
            ]:
                w += amp * sine(t * freq * s) * np.exp(-t / decay)
            self.add(when, w * smooth(t, 0, 0.0006) * (1 - smooth(t, 0.72, 1)), g, pan, 0.7)
        d = end - start - 0.12
        u = self.t[: round(d * SR)]
        env = smooth(u, 0, 0.18) * (1 - smooth(u, d - 0.12, d))
        whine = 0.63 * sine(205 * u + 32 * u**2 - 0.15 * sine(u * 12)) + 0.33 * sine(410 * u + 64 * u**2)
        self.add(start + 0.12, (whine + self.hiss(d, 400, 2400)) * env, 0.029, pan, 0.29)
        self.impact(end, 0.31, pan)

    def arc(self, start, end, gain, pan):
        d = end - start + 1.5
        t = self.t[: round(SR * d)]
        w = self.hiss(d, 280, 2900) + 0.57 * self.hiss(d, 75, 285)
        w += 0.19 * self.hiss(d, 2600, 9270) * smooth(t, 0, d - 1.42)
        w *= smooth(t, 0, d - 1.5) ** 2 * (1 - smooth(t, d - 1.5, d)) ** 3
        self.add(start, w, gain, pan, 0.45)

    def compose(self):
        for start, d, root, chord, g in [
            (0.0, 6.5, 26, [50, 57, 60, 64, 65], 0.108),
            (4.0, 6.0, 22, [46, 53, 57, 60, 65], 0.122),
            (8.0, 4.5, 29, [48, 53, 57, 60, 67], 0.105),
            (11.4, 4.5, 24, [48, 55, 62, 64], 0.074),
            (14.0, 6.0, 22, [46, 53, 57, 60, 67], 0.132),
            (18.0, 4.0, 24, [48, 55, 57, 62, 65], 0.12),
            (20.0, 4.5, 26, [50, 57, 62, 64, 65, 69], 0.149),
        ]:
            for j, note in enumerate(chord):
                self.bow(
                    start + 0.072 * j,
                    d - 0.08 * j,
                    note,
                    g * (1 - 0.051 * j),
                    [-0.17, 0.23, -0.52, 0.47, -0.28, 0.27][j],
                )
            self.bass(start + 0.13, d - 0.89, root, 1.05 if start != 11.4 else 0.61)
        for i, (start, note, g) in enumerate(
            [
                (0.32, 69, 0.19),
                (1.49, 76, 0.17),
                (2.02, 77, 0.144),
                (3.48, 72, 0.172),
                (4.99, 69, 0.22),
                (6.0, 64, 0.14),
                (6.51, 65, 0.154),
                (7.498, 72, 0.17),
                (8.42, 74, 0.11),
                (9.02, 79, 0.156),
                (9.73, 76, 0.119),
                (10.02, 77, 0.18),
                (11.03, 69, 0.098),
                (13.71, 67, 0.149),
                (14.54, 69, 0.112),
                (15.02, 74, 0.2),
                (16.0, 77, 0.128),
                (16.46, 81, 0.136),
                (17.51, 76, 0.109),
                (18.0, 72, 0.121),
                (18.54, 67, 0.078),
                (19.72, 74, 0.125),
                (20.49, 76, 0.105),
                (21.0, 77, 0.21),
                (21.02, 62, 0.137),
                (21.5, 69, 0.136),
                (22.0, 76, 0.103),
                (22.58, 74, 0.079),
            ]
        ):
            self.key(start, note, g, 0.26 * sine(i * 0.27))
        for i in [0, 2, 4, 5, 6, 7, 8, 9, 10, 15, 16, 17, 18, 21]:
            self.impact(i, 0.35 if i in (0, 5, 10, 15, 21) else 0.19, 0)
        for start, end, g, p in [
            (0, 1.5, 0.02, -0.52),
            (2.8, 5, 0.052, 0.28),
            (7.8, 10, 0.042, -0.32),
            (10.03, 11.86, 0.027, 0.41),
            (13.9, 15, 0.041, 0.19),
            (17.0, 18.75, 0.023, -0.63),
            (19.9, 21, 0.037, 0.5),
        ]:
            self.arc(start, end, g, p)
        self.catch(288 / 24, 324 / 24, -0.24)
        self.catch(456 / 24, 494 / 24, 0.27)
        # Diffuse convolution with a deterministic 2.6 s tail.
        t = self.t[: round(2.6 * SR)]
        mix = self.dry.copy()
        send = filter_wave(self.send, 130, 5700)
        for side in range(2):
            ir = self.hiss(2.6, 100, 8000) * np.exp(-2.66 * t) * smooth(t, 0.026, 0.067)
            ir /= np.linalg.norm(ir) * 3.2
            space = signal.oaconvolve(0.74 * send[:, side] + 0.26 * send[:, 1 - side], ir)
            mix[:, side] += space[:N]
        env = smooth(self.t, 0, 0.063) * (1 - smooth(self.t, 22.17, 23.99))
        return filter_wave(mix, 25, 19100) * env[:, None]


def measure(x):
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-hide_banner",
        "-nostats",
        "-f",
        "f32le",
        "-ar",
        str(SR),
        "-ac",
        "2",
        "-i",
        "-",
        "-af",
        "ebur128=peak=true:framelog=verbose",
        "-f",
        "null",
        "-",
    ]
    log = subprocess.run(
        cmd, input=x.astype("<f4").tobytes(), capture_output=True, check=True
    ).stderr.decode()
    loudness = float(re.findall(r"I:\s+([-\d.]+) LUFS", log)[-1])
    peak = float(re.findall(r"Peak:\s+([-\d.]+) dBFS", log)[-1])
    return loudness, peak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=OUT)
    options = parser.parse_args()
    folder = options.project
    timing_path = folder / "timing.json"
    timing = json.loads(timing_path.read_text("utf-8"))
    assert timing["audio"] == dict(path="audio/song.wav", duration=24, sampleRate=SR)
    x = Score().compose()
    x /= np.max(np.abs(x))
    for _ in range(3):
        loudness, _ = measure(x)
        x *= 10 ** ((-17 - loudness) / 20)
        ceiling = 0.84
        y = np.maximum(np.abs(x) - 0.67, 0)
        x = np.sign(x) * (np.minimum(np.abs(x), 0.67) + (ceiling - 0.67) * np.tanh(y / (ceiling - 0.67)))
    loudness, peak = measure(x)
    print(f"{len(x)} samples, {loudness:.1f} LUFS, {peak:.1f} dBTP")
    assert abs(loudness + 17) < 0.7 and peak < -1
    rms = np.sqrt((x.reshape(-1, 4800, 2) ** 2).mean(axis=(1, 2)))
    timing["energy"] = dict(fps=10, hop=4800, values=(rms / rms.max()).round(5).tolist())
    out = folder / "audio/song.wav"
    out.parent.mkdir(exist_ok=True)
    rng = np.random.default_rng(23)
    wavfile.write(out, SR, np.rint(x * 32767 + rng.random(x.shape) - rng.random(x.shape)).astype("<i2"))
    timing_path.write_text(
        json.dumps(timing, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
