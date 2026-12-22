"""An original 20-beat score and Foley for the Nordkai example.

Run `python -m tools.nordkai --out .work/nordkai` from the studio root.
This is an offline sample authoring tool. The engine only consumes the
resulting ordinary score YAML, set YAML and one PCM file.
"""

import argparse
import shutil
import tempfile
import wave
from pathlib import Path

import numpy as np
from scipy import signal

from meridian.io import HOME, read, write_yaml
from meridian.score import Score

RATE = 48000
TAU = 2 * np.pi
SOURCE = HOME / "fixtures/nordkai"


def note(n):
    return 440 * 2 ** ((n - 69) / 12)


def sine(cycles):
    return np.sin(TAU * cycles)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def envelope(t, attack, decay):
    return smooth(t / attack) * np.exp(-t / decay)


class Tape:
    def __init__(self, length, seed):
        self.rng = np.random.Generator(np.random.PCG64(seed))
        self.mix = np.zeros((length, 2), dtype=np.float64)

    def cut(self, seconds):
        return np.arange(round(seconds * RATE)) / RATE

    def noise(self, t, lo, hi):
        filt = signal.butter(3, [lo, hi], "bandpass", fs=RATE, output="sos")
        x = signal.sosfilt(filt, self.rng.standard_normal(len(t)))
        return x / max(1e-8, np.sqrt(np.mean(x * x)))

    def put(self, at, x, pan=0):
        i = round(at * RATE)
        amp = np.sqrt(0.5 * np.array([1 - pan, 1 + pan]))
        if i < 0:
            x = x[-i:]
            i = 0
        n = min(len(x), len(self.mix) - i)
        if n > 0:
            self.mix[i : i + n] += x[:n, None] * amp

    def room(self, tail, early, send):
        # Sparse early reflections and an independent diffuse tail per ear.
        t = self.cut(tail)
        source = self.mix.copy()
        for chan in (0, 1):
            ir = self.noise(t, 125, 4800) * smooth((t - 0.026) / 0.037) * np.exp(-t * 6.0 / tail)
            ir *= send / max(0.0001, np.linalg.norm(ir))
            for i, delay in enumerate(early):
                ir[round((delay + 0.0019 * (i % 2 + 1) * chan) * RATE)] += (0.58 - 0.077 * i) * send
            src = 0.65 * source[:, chan] + 0.35 * source[:, 1 - chan]
            self.mix[:, chan] += signal.fftconvolve(src, ir)[: len(src)]

    def bus(self, fade):
        t = np.arange(len(self.mix)) / RATE
        tail = len(t) / RATE
        level = smooth(t / 0.032) * smooth((tail - t) / fade)
        highpass = signal.butter(2, 31, "highpass", fs=RATE, output="sos")
        return signal.sosfilt(highpass, self.mix, axis=0) * level[:, None]


def piano(tape, at, key, level, pan, bright=1):
    """Felt, paired strings and key noise. Fixed phases per note."""
    t = tape.cut(4.5)
    freq = note(key)
    y = np.zeros_like(t)
    for i, amp in enumerate([1.0, 0.51, 0.233, 0.14, 0.091, 0.042, 0.019], 1):
        harmonic = i * freq * (1.0 + 0.000069 * i * i)
        sustain = 1.09 * (240.0 / freq) ** 0.36 / (1 + 0.24 * (i - 1))
        phase = tape.rng.uniform(-0.041, 0.041)
        part = 0.58 * sine(harmonic * t + phase) + 0.42 * sine(harmonic * 1.00162 * t + phase)
        y += part * amp * envelope(t, 0.006, sustain) * bright ** (i - 1)
    y += tape.noise(t, 442, 2790) * 0.042 * envelope(t, 0.002, 0.023)
    tape.put(at, level * y, pan)


def harmony(length, beat):
    a = Tape(length, 1774)
    # Dm(add9), Bbmaj7, F/A, G6, Dm(add9). Voice leading in the top two notes.
    changes = [
        (38, [53, 57, 62, 64]),
        (34, [53, 57, 62, 65]),
        (33, [53, 57, 60, 64]),
        (31, [50, 55, 59, 64]),
        (38, [53, 57, 62, 64]),
    ]
    for bar, (root, keys) in enumerate(changes):
        at = beat * 4 * bar
        t = a.cut(beat * 4 + 1.6)
        swell = smooth(t / 0.48) * smooth((4 * beat + 1.37 - t) / 1.62)
        sub = note(root)
        for side in (-1, 1):
            bass = sine(sub * t + 0.008 * side) + 0.219 * sine(2 * sub * t) + 0.061 * sine(3 * sub * t)
            a.put(at - 0.12, 0.142 * bass * swell, side * 0.1)
            for i, k in enumerate(keys):
                freq = note(k)
                phase = a.rng.random()
                wander = 0.025 * sine(t * 0.41 + phase) + 0.009 * sine(t * 4.31 + phase)
                v = t * (freq + side * (0.21 + 0.047 * i)) + wander + phase
                chord = sine(v) + 0.269 * sine(2 * v) + 0.127 * sine(3 * v) + 0.061 * sine(4 * v)
                a.put(at - 0.22, 0.047 * chord * swell, side * (0.52 + i * 0.104))
        piano(a, at, root + 12, 0.153, -0.26, 0.68)
        for i, k in enumerate(keys[:-1]):
            piano(a, at + 0.019 * (i + 1), k, 0.082 + 0.011 * i, 0.4 * (i - 1), 0.749)

    # A two-note motif follows the clock into the quarter-note train rhythm.
    phrase = [
        (0, 81, 0.156),
        (1.5, 76, 0.113),
        (2, 74, 0.221),
        (3.5, 72, 0.136),
        (4, 69, 0.207),
        (5.5, 65, 0.112),
        (6, 69, 0.181),
        (7, 72, 0.148),
        (8, 76, 0.196),
        (9.5, 74, 0.084),
        (11, 69, 0.148),
        (11.5, 72, 0.12),
        (12, 71, 0.153),
        (13.5, 67, 0.139),
        (14, 62, 0.176),
        (15.5, 64, 0.119),
        (16, 65, 0.186),
        (17, 69, 0.216),
        (18.5, 64, 0.111),
    ]
    for j, (step, k, gain) in enumerate(phrase):
        piano(a, beat * step, k, gain, 0.27 * sine(j * 0.271), 0.81)

    t = a.cut(1.34)
    for i in [2, 4, 6, 8, 10, 12, 14, 16, 17]:
        drum = sine(48 * t + 2.56 * (1.0 - np.exp(-t * 25))) * envelope(t, 0.006, 0.173)
        a.put(i * beat, drum * (0.23 if i in (2, 8, 12, 17) else 0.142))
    for j in (3, 5, 7, 11, 13, 15):
        tick = a.noise(t, 650, 3126) * envelope(t, 0.003, 0.045)
        a.put(j * beat, tick * 0.038, 0.35)
    a.room(3.41, (0.027, 0.049, 0.079, 0.102, 0.136), 0.396)
    return a.bus(0.815)


def foley(length, marks):
    a = Tape(length, 1927)
    t = np.arange(length) / RATE
    hit = marks["halt"]
    # Indoor air and ballast rumble. The pitch follows a linear speed ramp.
    progress = np.clip(t / hit, 0.0, 1.0)
    speed = 1.0 - progress
    load = (0.31 + 0.69 * smooth(t / 2.63)) * smooth((hit + 0.05 - t) / 0.52)
    phase = hit * progress * (1.0 - 0.5 * progress)
    for s in (-1, 1):
        atmosphere = 0.0082 * a.noise(t, 135, 963) + 0.0023 * a.noise(t, 1790, 3982)
        a.put(0, atmosphere * (0.86 + 0.14 * sine(0.084 * t + 0.073 * s)), 0.797 * s)
        iron = 0.063 * a.noise(t, 42, 160) + 0.029 * a.noise(t, 241, 970)
        iron += 0.019 * a.noise(t, 1243, 3123) * speed
        motor = 0.059 * sine(62 * t + 89 * phase) + 0.022 * sine((137 + 0.41 * s) * t + 172 * phase)
        a.put(0, load * (iron + motor), 0.336 * s - 0.13)
    # A joint rolling beneath the axles, spaced in metres. Invert the
    # braking curve to find the crossing time of a given wheel.
    for offset in (0.3, 2.8, 12.1, 14.6):
        at = hit * (1.0 - np.sqrt(1.0 - offset / 15.0))
        x = a.cut(0.32)
        clank = 0.4 * a.noise(x, 365, 2934) * envelope(x, 0.0009, 0.019)
        clank += sine(94 * x + 1.23 * (1 - np.exp(-53 * x))) * envelope(x, 0.001, 0.052)
        for k in (0, 1):
            a.put(at + k * 0.046, clank * (0.148 - 0.057 * k), -0.22 + k * 0.182)
    # Clock, a narrow flange tone, and the final short pneumatic release.
    for index in range(5):
        x = a.cut(0.17)
        click = (sine(x * 1317) + 0.46 * sine(x * 2481) + 0.52 * a.noise(x, 800, 4000)) * envelope(
            x, 0.0004, 0.0124
        )
        a.put(index + 0.003, click * (0.147 if index < 2 else 0.037), 0.254)
    x = a.cut(2.086)
    tone = 821 + 19 * sine(x * 0.428) + 2 * sine(7 * x) + a.noise(x, 11, 138) * 2.65
    bend = np.cumsum(tone) / RATE
    drag = sine(bend) + 0.381 * sine(bend * 1.892) + 0.212 * sine(bend * 2.997)
    drag += 0.67 * a.noise(x, 1011, 3319)
    a.put(
        hit - 2.021,
        0.028 * drag * smooth(x / 0.723) * smooth((2.02 - x) / 0.202) * (0.82 + 0.18 * sine(x * 4.62)),
        -0.12,
    )
    x = a.cut(1.43)
    air = 0.68 * a.noise(x, 803, 8404) + 0.48 * a.noise(x, 140, 859)
    a.put(hit - 0.125, 0.089 * air * envelope(x, 0.058, 0.277), 0.197)
    x = a.cut(0.891)
    jolt = (sine(x * 72) + 0.36 * sine(x * 120) + 0.48 * a.noise(x, 32, 590)) * envelope(x, 0.004, 0.126)
    a.put(hit, 0.158 * jolt)
    # Bell and the two sliding door leaves.
    for k, key in enumerate((81, 77)):
        x = a.cut(2.01)
        ding = sum(
            sine(x * note(key) * freq) * vol * envelope(x, 0.003, tau)
            for freq, vol, tau in [(1, 0.98, 0.281), (2.012, 0.328, 0.147), (2.882, 0.134, 0.09)]
        )
        a.put(marks["chime"] + 0.258 * k, ding * 0.161, 0.17 - k * 0.311)
    duration = marks["open"] - marks["release"]
    for s in (-1, 1):
        x = a.cut(duration)
        u = x / duration
        slide = 4 * u * (1 - u)
        rail = a.noise(x, 411, 1023) * 0.016 + a.noise(x, 120, 352) * 0.028
        belt = sine(197 * x + np.cumsum(slide * 106) / RATE) * 0.019
        a.put(marks["release"], (rail + belt) * slide, s * 0.47)
        a.put(marks["release"] - 0.017, 0.042 * air * envelope(a.cut(1.43), 0.029, 0.187), s * 0.27)
        for at, amp in [(marks["release"], 0.11), (marks["open"], 0.142)]:
            x = a.cut(0.633)
            latch = 0.6 * a.noise(x, 326, 2717) * envelope(x, 0.001, 0.029)
            latch += sine((186 + 7 * s) * x) * envelope(x, 0.001, 0.074)
            latch += 0.54 * sine(661 * x) * envelope(x, 0.002, 0.084)
            a.put(at + 0.012 * s, amp * latch, 0.441 * s)
    a.room(2.17, (0.019, 0.042, 0.053, 0.071, 0.093), 0.369)
    return a.bus(0.657)


def score(plan):
    n = round(plan["frames"] * RATE / plan["fps"])
    marks = {key: point["frame"] / plan["fps"] for key, point in plan["marks"].items()}
    keys = harmony(n, 60 / plan["bpm"])
    rails = foley(n, marks)
    # Keep a linear sum. The two delivered stems reconstruct the mix within one PCM step.
    gain = 0.733 / np.max(np.abs(keys + rails))
    return dict(music=keys * gain, foley=rails * gain, nordkai=(keys + rails) * gain)


def pcm(path, track):
    if np.max(np.abs(track)) > 1 or not np.isfinite(track).all():
        raise ValueError("unexpected headroom in stem")
    with wave.open(str(path), "wb") as w:
        w.setparams((2, 2, RATE, len(track), "NONE", ""))
        w.writeframes(np.rint(track * 32767).astype("<i2").tobytes())


def early_score(plan):
    """Match the switch, the compressed-air release and the bicycle bell to a nonuniform grid."""
    n = round(plan["frames"] * RATE / plan["fps"])
    m = {k: v["frame"] / plan["fps"] for k, v in plan["marks"].items()}
    mix = Tape(n, 85215)
    t = np.arange(n) / RATE
    pickup = smooth((t - 0.391) / 0.287) * smooth((m["dawn"] + 0.11 - t) / 0.52)
    # Depot transformer, two parts of the switch and a brief arc.
    mix.put(0, 0.034 * (sine(t * 50) + 0.27 * sine(t * 100) + 0.19 * sine(t * 198.93)) * (0.45 + pickup))
    mix.put(0, 0.018 * mix.noise(t, 69, 250) * (0.21 + pickup), -0.4)
    for k, s in enumerate((-1, 1)):
        x = mix.cut(0.465)
        catch = (sine(x * 172) + 0.36 * sine(x * 682) + 0.6 * mix.noise(x, 181, 2961)) * envelope(
            x, 0.0008, 0.042
        )
        mix.put(m["power"] - 0.083 + 0.083 * k, (0.105 + 0.083 * k) * catch, -0.15)
        mix.put(m["power"] + 0.006, 0.062 * mix.noise(x, 621, 8111) * envelope(x, 0.003, 0.071), 0.23 * s)
        for _ in range(8):
            i = mix.rng.uniform(0, 0.164)
            crackle = mix.noise(x, 2078, 11579) * envelope(x, 0.0005, 0.0076)
            mix.put(m["power"] - 0.023 + i, 0.082 * crackle, 0.27 * s)
    x = mix.cut(1.946)
    horn = sine(103.84 * x + 0.084 * sine(x * 2.7)) + 0.67 * sine(155.52 * x) + 0.33 * sine(207.27 * x)
    mix.put(m["smoke"], 0.071 * horn * envelope(x, 0.291, 0.646), 0.411)
    air = 0.52 * mix.noise(x, 270, 1695) + 0.46 * mix.noise(x, 1989, 5910)
    mix.put(m["smoke"], 0.06 * air * envelope(x, 0.087, 0.764), 0.136)
    mix.room(1.637, (0.021, 0.038, 0.045, 0.059), 0.402)
    # Open square, ringing brass and two short distant chirps.
    for sign in (-1, 1):
        wind = 0.012 * mix.noise(t, 55, 425) + 0.003 * mix.noise(t, 419, 4900)
        mix.put(0, wind * smooth((t - m["dawn"] + 0.21) / 0.39), sign)
    for drop, gain in ((0.043, 0.093), (0.164, 0.065)):
        x = mix.cut(2.2)
        ring = sum(
            sine(x * f) * a * envelope(x, 0.0015, d)
            for f, a, d in [
                (1244.1, 0.63, 0.413),
                (1252.7, 0.37, 0.283),
                (2811, 0.323, 0.199),
                (4198, 0.27, 0.15),
            ]
        )
        mix.put(m["dawn"] + drop, gain * ring, -0.236)
    for dt, frequency in ((-0.08, 1841), (0.029, 2247), (0.196, 1998)):
        x = mix.cut(0.34)
        bird = sine(x * frequency + 277 * x * x + 5.73 * sine(4.5 * x))
        mix.put(m["press"] + dt, 0.017 * bird * envelope(x, 0.026, 0.089), 0.512)
    # Three chords keep the bell separated from the high keys.
    music = Tape(n, 21370)
    for mark, notes in (
        ("power", [36, 43, 50, 55]),
        ("smoke", [34, 41, 50, 57, 62]),
        ("dawn", [39, 46, 53, 55, 63]),
        ("press", [41, 48, 55, 60, 65]),
    ):
        for j, key in enumerate(notes):
            piano(music, m[mark] + 0.012 * j, key, 0.123 * (0.923**j), -0.324 + 0.147 * j, 0.761)
    piano(music, 2.52, 58, 0.103, 0.293, 0.8)
    piano(music, 5.191, 67, 0.12, 0.19, 0.82)
    music.room(2.216, (0.034, 0.043, 0.071, 0.089), 0.323)
    keys = music.bus(0.72)
    street = mix.bus(0.51)
    gain = 0.81 / max(np.abs(keys + street).max(), np.abs(keys).max(), np.abs(street).max())
    return dict(music=keys * gain, foley=street * gain, fruehschicht=(keys + street) * gain)


def create(out, early=False):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("choose a new Nordkai destination")
    out.parent.mkdir(parents=True, exist_ok=True)
    book = "early.yaml" if early else "arrival.yaml"
    data = read(SOURCE / book)
    _, _, plan, _ = Score.model_validate(data).resolve(SOURCE)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".nordkai-") as work:
        root = Path(work) / "source"
        root.mkdir()
        tracks = early_score(plan) if early else score(plan)
        for name, track in tracks.items():
            pcm(root / f"{name}.wav", track)
        # A local user might keep unrelated projects beside the examples.
        files = (
            ("depot.yaml", "market.yaml", "studio/prefabs/district.yaml", "studio/prefabs/postrad.yaml")
            if early
            else ("hall.yaml",)
        )
        for filename in files:
            dest = root / filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / filename, dest)
        data["music"]["audio"] = "fruehschicht.wav" if early else "nordkai.wav"
        write_yaml(root / book, data)
        Score.model_validate(read(root / book)).resolve(root)
        root.rename(out)
    return out / book


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--early", action="store_true", help="build the shorter two-set piece instead")
    args = parser.parse_args()
    print(create(args.out, args.early))
