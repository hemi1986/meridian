"""An optional timing scout. Suggest an editable beat grid from local PCM, never edit the mix."""

import math
import tempfile
import wave
from pathlib import Path

import numpy as np
from scipy import ndimage, signal

from .io import checksum, write_json, write_yaml

RATE = 200  # onset samples per second


def pcm(sound, length):
    """Read mono or stereo little-endian PCM. Keep channels separate, including inverted stereo."""
    width, channels = sound.getsampwidth(), sound.getnchannels()
    if channels not in (1, 2) or width not in (2, 3, 4):
        raise ValueError("use mono or stereo 16/24/32-bit PCM")
    data = sound.readframes(length)
    if len(data) != length * channels * width:
        raise ValueError("incomplete PCM")
    if width == 3:
        raw = np.frombuffer(data, "u1").reshape(-1, 3).astype(np.int32)
        values = ((raw[:, 0] << 8) | (raw[:, 1] << 16) | (raw[:, 2] << 24)) >> 8
    else:
        values = np.frombuffer(data, "<i" + str(width))
    return values.astype("f").reshape(-1, channels) / 2 ** (8 * width - 1)


def flux(sound):
    """Positive spectral change on a fixed clock. Process overlapping windows in short blocks."""
    n = sound.getnframes()
    sr = sound.getframerate()
    if not 8000 <= sr <= 192000:
        raise ValueError("use a rate between 8 and 192 kHz")
    if n > 3600 * sr:
        raise ValueError("analyse at most an hour of music at a time")
    width = round(sr * 0.035)
    window = np.hanning(width).astype("f")
    times = np.rint(np.arange((n * RATE + sr - 1) // sr) * sr / RATE).astype("i8")
    top = min(width // 2 + 1, 1 + round(width * 7600 / sr))
    previous = np.zeros((1, top), "f")
    novelty = []
    for first in range(0, len(times), 128):
        offsets = times[first : first + 128] - width // 2
        a, b = int(offsets[0]), int(offsets[-1]) + width
        sound.setpos(max(0, a))
        chunk = pcm(sound, min(b, n) - max(a, 0))
        chunk = np.pad(chunk, ((max(0, -a), max(0, b - n)), (0, 0)))
        pieces = np.lib.stride_tricks.sliding_window_view(chunk, width, axis=0)[offsets - a]
        power = np.abs(np.fft.rfft(pieces * window, axis=-1)[:, :, :top]).mean(axis=1)
        log = np.log1p(power * (450 / width))
        change = np.maximum(np.diff(log, axis=0, prepend=previous), 0)
        novelty.extend((change.mean(axis=1) + 0.26 * change[:, :9].mean(axis=1)).tolist())
        previous = log[-1:]
    if not novelty:
        return np.zeros(0)
    # Discount slow, sustained changes but preserve off-beat transients.
    rise = ndimage.gaussian_filter1d(novelty, 1.3, mode="constant")
    attack = np.maximum(0, rise - ndimage.median_filter(rise, size=29, mode="nearest"))
    return attack / max(1e-8, attack.max())


def period(energy, bpm=None):
    """Test the fundamental and repeats. Give similar pulses at half/double time an explicit runner-up."""
    n = len(energy)
    pulse = energy - energy.mean()
    ac = signal.correlate(pulse, pulse, method="fft")[n - 1 :]
    ac = ac / max(ac[0], 1e-9) * np.minimum(1.45, n / (n - np.arange(n)))
    lags = np.arange(n)
    trials = np.arange(60, 180.001, 0.05)
    if bpm:
        trials = np.array([bpm])
    scores = np.zeros(len(trials))
    for k, weight in enumerate([1, 0.57, 0.37, 0.22], 1):
        scores += weight * np.interp(60 * RATE * k / trials, lags, ac, right=0)
    scores /= 2.16
    best = int(scores.argmax())
    if not bpm and trials[best] < 91:
        # Accents on alternate beats can give the half-time peak an advantage.
        # Prefer the shorter pulse only when both periodicities are strong.
        double = np.where(np.abs(trials - 2 * trials[best]) < 1.6, scores, -1).argmax()
        if scores[double] >= max(0.16, 0.87 * scores[best]):
            best = int(double)
    other = np.where(np.abs(trials - trials[best]) > 3, scores, -1).argmax()
    return float(60 / trials[best]), float(scores[best]), (None if bpm else round(float(trials[other]), 3))


def match(energy, gap, duration, locked):
    # Circular cross-correlation with an impulse train gives the beat phase.
    peaks = signal.find_peaks(np.pad(energy, (1, 1)), height=0.035, distance=11, prominence=0.023)[0] - 1
    if len(peaks) < 4:
        return None
    t = peaks / RATE + 0.0075
    strength = energy[peaks]
    bins = max(9, round(gap * RATE))
    slots = np.rint(t / gap * bins).astype(int) % bins
    mass = np.bincount(slots, weights=strength, minlength=bins)
    offset = float(ndimage.gaussian_filter1d(mass, 3.8, mode="wrap").argmax()) * gap / bins
    width = min(0.070, gap * 0.16)
    for _ in range(4):
        ids = np.rint((t - offset) / gap)
        diff = t - (ids * gap + offset)
        weights = np.maximum(0, 1 - (diff / width) ** 2) ** 2 * strength
        if weights.sum() < 0.1:
            return None
        if not locked and np.ptp(ids[weights > 0]) >= 3:
            d, x = np.polyfit(ids, t, 1, w=weights**0.5)
            if abs(d - gap) < gap * 0.025:
                gap, offset = float(d), float(x)
                continue
        offset += float(np.average(diff, weights=weights))
    offset %= gap
    if offset < 0.022 or offset > gap - 0.022:
        offset = 0.0
    # An almost empty interval just before the tail belongs to the preceding beat.
    grid = np.arange(offset, duration - min(0.083, gap * 0.21), gap)
    if len(grid) < 4:
        return None
    beats = []
    for pos in grid:
        a, b = np.searchsorted(t, [pos - width, pos + width])
        if b > a:
            best = a + np.argmax(strength[a:b] * np.exp(-0.5 * ((t[a:b] - pos) / 0.032) ** 2))
            beats.append((float(pos), float(t[best]), float(strength[best])))
        else:
            beats.append((float(pos), None, 0.0))
    return beats, 60 / gap


def analyse(path, *, fps=24, bpm=None, out=None):
    """Emit a suggested times_s list, including a final boundary at the end of the WAV."""
    path = Path(path).resolve()
    if type(fps) is not int or not 1 <= fps <= 120:
        raise ValueError("use 1–120 fps")
    if bpm is not None and not 40 <= bpm <= 240:
        raise ValueError("use a tempo between 40 and 240 bpm")
    if path.suffix.lower() != ".wav":
        raise ValueError("expected a local PCM WAV")
    if out is not None:
        out = Path(out).resolve()
        if out.exists():
            raise ValueError("use a new rhythm directory")
    with wave.open(str(path), "rb") as sound:
        sr = sound.getframerate()
        samples = sound.getnframes()
        energy = flux(sound)
    duration = samples / sr
    frames = math.floor(duration * fps + 0.5)
    result = dict(
        ok=True,
        sha256=checksum(path),
        fps=fps,
        frames=frames,
        duration_s=duration,
        audio_fits=abs(frames * sr - fps * samples) <= fps,
        bpm_hint=bpm,
        detected=False,
        recommendation="Supply beats manually or try a tempo hint.",
    )
    if duration >= 2 and energy.max(initial=0) > 0:  # no inference for very short or silent clips
        gap, score, alt = period(energy, bpm)
        match_result = match(energy, gap, duration, bpm is not None)
        if match_result is not None:
            grid, tempo = match_result
            support = sum(t is not None for _, t, _ in grid) / len(grid)
            result.update(
                bpm=round(tempo, 4),
                alternative_bpm=alt,
                pulse_score=round(score, 4),
                onset_support=round(support, 4),
            )
            if support >= 0.43 and score >= 0.135:
                times = [round(x, 7) for x, t, v in grid] + [round(duration, 7)]
                result.update(
                    detected=True,
                    music=dict(times_s=times),
                    beats=len(grid),
                    recommendation="Check the pulse, beat zero and half/double time before staging.",
                    matches=[
                        dict(
                            beat=i,
                            frame=math.floor(round(x, 7) * fps + 0.5),
                            observed_s=None if t is None else round(t, 6),
                            strength=round(v, 5),
                        )
                        for i, (x, t, v) in enumerate(grid)
                    ],
                )
                if result["audio_fits"]:
                    result["music"]["audio"] = path.name
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".rhythm-") as work:
            folder = Path(work) / "output"
            folder.mkdir()
            write_json(folder / "rhythm.json", result)
            if result["detected"]:
                write_yaml(folder / "music.yaml", dict(music=result["music"]))
            if out.exists():
                raise ValueError("rhythm destination now exists")
            folder.rename(out)
        result["report"] = out / "rhythm.json"
    return result
