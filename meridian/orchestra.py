"""Play a written score with local instrument recordings, on the frames of the picture. No audio inference.

The recordings are measured first, so entries, tuning and balance do not depend on file names or on listening.
"""

import json
import re
import warnings
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator
from scipy import ndimage, signal
from scipy.io import wavfile

from .io import checksum, local, publish, read
from .spec import Name, Record

RATE = 48000
LEVEL = 0.1  # Every recording is brought to this RMS level before the written dynamics apply.
STEPS = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
NOTE = re.compile(r"([A-G])([#b]?)(-?\d)")
TOKEN = re.compile(
    r"(?P<pitch>r|x|[A-G][#b]?-?\d(?:\+[A-G][#b]?-?\d)*)(?P<force>[!?]?)/(?P<beats>\d*\.?\d+)"
)

Decibel = Annotated[float, Field(ge=-60, le=24)]
Frame = Annotated[int, Field(ge=0, le=5000000, strict=True)]
Pan = Annotated[float, Field(ge=-1, le=1)]


class Instrument(Record):
    """Which recordings belong to an instrument. `files` is a regular expression on the path in the library."""

    files: str = Field(min_length=1, max_length=260)
    held: bool = False
    pan: Pan = 0
    room: float = Field(0.35, ge=0, le=1.5)
    pitches: dict[str, float] = Field(default_factory=dict, max_length=128)  # Part of the path: MIDI pitch.


def _i(files, held=False, pan=0.0, room=0.35, **more):
    return Instrument(files=files, held=held, pan=pan, room=room, **more)


# The five drums carry numbers only. Principal tones measured from the ratio 2:3:4 of their partials.
DRUMS = dict(Timpani1=41.45, Timpani2=46.8, Timpani3=49.5, Timpani4=52.45, Timpani5=54.6)

# Seats and folders for the CC0 library VSCO 2 Community Edition. A score may replace or add instruments.
VSCO = {
    "horns": _i(r"Brass/F Horn/sus/", True, -0.25, 0.5),
    "horns-short": _i(r"Brass/F Horn/stac/", False, -0.25, 0.5),
    "trumpets": _i(r"Brass/Trumpet/sus/", True, 0.2, 0.4),
    "trumpets-short": _i(r"Brass/Trumpet/stac/", False, 0.2, 0.4),
    "trombones": _i(r"Brass/Tenor Trombone/sus/", True, 0.35),
    "trombones-short": _i(r"Brass/Tenor Trombone/stac/", False, 0.35),
    "trombone-fall": _i(r"Brass/OldTrombone/Fall/", True, 0.1, 0.25),
    "tuba": _i(r"Brass/Tuba/sus/", True, 0.3),
    "tuba-short": _i(r"Brass/Tuba/stac/", False, 0.3),
    "violins": _i(r"Strings/Violin Section/susVib/", True, -0.45),
    "violins-short": _i(r"Strings/Violin Section/Spic/", False, -0.45),
    "violins-tremolo": _i(r"Strings/Violin Section/Trem/", True, -0.45),
    "violins-plucked": _i(r"Strings/Violin Section/Pizz/", False, -0.45, 0.25),
    "violas": _i(r"Strings/Viola Section/susvib/", True, 0.15),
    "violas-short": _i(r"Strings/Viola Section/spic/", False, 0.15),
    "violas-tremolo": _i(r"Strings/Viola Section/trem/", True, 0.15),
    "cellos": _i(r"Strings/Cello Section/susvib/", True, 0.4),
    "cellos-short": _i(r"Strings/Cello Section/spic/", False, 0.4),
    "cellos-tremolo": _i(r"Strings/Cello Section/trem/", True, 0.4),
    "cellos-plucked": _i(r"Strings/Cello Section/pizzT/", False, 0.4, 0.25),
    "basses": _i(r"Strings/Solo Contrabass/SusVib/", True, 0.5, 0.25),
    "basses-short": _i(r"Strings/Solo Contrabass/Spic/", False, 0.5, 0.25),
    "basses-plucked": _i(r"Strings/Solo Contrabass/Pizz/", False, 0.5, 0.2),
    "harp": _i(r"Strings/Harp/", False, -0.55, 0.45),
    "bassoon": _i(r"Woodwinds/Bassoon/stac/", False, 0.1, 0.25),
    "clarinet": _i(r"Woodwinds/Clarinet/stac/", False, -0.1, 0.25),
    "glockenspiel": _i(r"Percussion/Glock/", False, -0.35, 0.45),
    "xylophone": _i(r"Percussion/Xylo/", False, 0.25, 0.25),
    "timpani": _i(r"Percussion/Timpani/Timpani\d_Hit_v[34]", False, 0.1, 0.45, pitches=DRUMS),
    "timpani-roll": _i(r"Percussion/Timpani/Rolls/", True, 0.1, 0.45, pitches=DRUMS),
    "bass-drum": _i(r"drums/bass/bdrum_f+_\d", False, 0, 0.5),
    "tenor-drum": _i(r"drums/tenor/.*_f+_\d", False, -0.15, 0.45),
    "gong": _i(r"Gong/gong_hit_f+\b", False, 0.2, 0.4),
    "crash": _i(r"clash/crash_hit_f+_", False, -0.2, 0.35),
    "cymbal-roll": _i(r"susp/susp_hit_softmall_roll3", True, -0.2, 0.35),
    "anvil": _i(r"Percussion/Anvil", False, 0.3, 0.45),
}


class Voice(Record):
    """A phrase like `D3/1 F3+A3/0.5 r/1 D4!/2`. Lengths are beats, `!` is an accent, `?` is soft, `x` has no pitch."""

    instrument: Name
    at: float = Field(ge=0, le=100000)
    play: str = Field(min_length=3, max_length=8000)
    repeat: int = Field(1, ge=1, le=512, strict=True)
    gain_db: Decibel = 0
    swell_db: tuple[Decibel, Decibel] | None = None  # From the first to the last beat of the whole voice.
    pan: Pan | None = None

    def notes(self):
        written = self.play.split()
        tokens = [TOKEN.fullmatch(word) for word in written]
        if None in tokens:
            raise ValueError(f"{self.instrument}: cannot read {written[tokens.index(None)]!r}")
        length = sum(float(t["beats"]) for t in tokens)
        if length <= 0:
            raise ValueError(f"{self.instrument}: phrase without duration")
        beat = 0.0
        for _ in range(self.repeat):
            for t in tokens:
                beats = float(t["beats"])
                if t["pitch"] != "r":
                    gain = self.gain_db + {"!": 4, "?": -6, "": 0}[t["force"]]
                    a, b = self.swell_db or (0, 0)
                    slope = (b - a) / (length * self.repeat)
                    first, last = (gain + a + slope * at for at in (beat, beat + beats))
                    for p in t["pitch"].split("+"):
                        yield self.at + beat, beats, None if p == "x" else midi(p), (first, last)
                beat += beats


class Sound(Record):
    """One recording on a frame, such as a roar, a crack or a footstep."""

    file: str = Field(min_length=1, max_length=260)
    frame: Frame
    gain_db: Decibel = 0  # Relative to the loudest 0.4 s of the excerpt.
    pan: Pan = 0
    speed: float = Field(1, gt=0.1, le=8)
    from_s: float = Field(0, ge=0, le=86400)
    seconds: float | None = Field(None, gt=0, le=3600)
    fade_s: tuple[float, float] = (0.004, 0.06)
    room: float = Field(0.25, ge=0, le=1.5)
    loop: bool = False


class Hush(Record):
    """Stop the orchestra dead, including its room, until the next entry. Sounds go on."""

    frame: Frame
    until: Frame
    fade_s: float = Field(0.06, ge=0.002, le=5)


class Orchestra(Record):
    version: Literal[1]
    id: Name
    fps: int = Field(24, ge=1, le=240, strict=True)
    frames: int = Field(ge=2, le=5000000, strict=True)
    beats: list[float] = Field(min_length=2, max_length=100000)  # The film frame of every beat.
    seed: int = Field(1, ge=0, le=2**31, strict=True)
    room_s: float = Field(2.4, ge=0.2, le=12)
    loudness: float = Field(-15, ge=-40, le=-8)  # LUFS
    instruments: dict[Name, Instrument] = Field(default_factory=dict, max_length=256)
    voices: list[Voice] = Field(default_factory=list, max_length=4096)
    sounds: list[Sound] = Field(default_factory=list, max_length=4096)
    hushes: list[Hush] = Field(default_factory=list, max_length=128)

    @model_validator(mode="after")
    def order(self):
        if any(a >= b for a, b in zip(self.beats, self.beats[1:])):
            raise ValueError("beats must increase strictly")
        if any(not h.frame < h.until <= self.frames for h in self.hushes):
            raise ValueError("a hush needs frame < until inside the film")
        if any(s.frame >= self.frames for s in self.sounds):
            raise ValueError("a sound starts after the film")
        for voice in self.voices:
            end = max((b + n for b, n, *_ in voice.notes()), default=0)
            if end > len(self.beats) - 1 + 1e-6:
                raise ValueError(
                    f"{voice.instrument}: ends on beat {end:g}, the film has {len(self.beats) - 1}"
                )
        return self

    def seconds(self, beat):
        return float(np.interp(beat, np.arange(len(self.beats)), self.beats)) / self.fps


def midi(name):
    letter, sign, octave = NOTE.fullmatch(name).groups()
    return 12 * (int(octave) + 1) + STEPS[letter] + {"#": 1, "b": -1, "": 0}[sign]


def load(path):
    """Stereo samples between -1 and 1 at the working rate."""
    with warnings.catch_warnings():
        # A broken download still opens. Its missing end must not go unnoticed.
        warnings.filterwarnings("error", message="Reached EOF prematurely", category=wavfile.WavFileWarning)
        warnings.filterwarnings("ignore", message="Chunk", category=wavfile.WavFileWarning)
        try:
            rate, data = wavfile.read(path)
        except wavfile.WavFileWarning as err:
            raise ValueError(f"{path.name}: file is truncated") from err
    if data.dtype == np.uint8:
        x = data.astype(np.float32) / 128 - 1
    elif np.issubdtype(data.dtype, np.integer):
        x = data.astype(np.float32) / -float(np.iinfo(data.dtype).min)
    else:
        x = data.astype(np.float32)
    x = x[:, None] if x.ndim == 1 else x
    x = np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]
    if not len(x):
        raise ValueError(f"{path.name}: no sound")
    if rate != RATE:
        factor = np.gcd(rate, RATE)
        x = signal.resample_poly(x, RATE // factor, rate // factor, axis=0).astype(np.float32)
    return x


def pitch(x):
    """MIDI pitch from the normalised autocorrelation, or None for noise."""
    y = signal.resample_poly(x, 1, 4)
    hz, n = RATE / 4, 1600
    y = y[: 2 * n]
    if len(y) < 2 * n:
        return None
    lags = np.arange(5, int(hz / 28))
    y = y - y.mean()
    energy = np.concatenate([[0], np.cumsum(y.astype(np.float64) ** 2)])
    dots = np.array([np.dot(y[:n], y[k : k + n]) for k in lags])
    r = dots / np.sqrt((energy[n] + 1e-12) * (energy[lags + n] - energy[lags] + 1e-12))
    if r.max() <= 0.5:
        return None
    peaks = np.flatnonzero((r[1:-1] > r.max() * 0.93) & (r[1:-1] >= r[:-2]) & (r[1:-1] >= r[2:])) + 1
    if not len(peaks):
        return None
    a, b, c = r[peaks[0] - 1 : peaks[0] + 2]
    shift = (a - c) / (2 * (a - 2 * b + c)) if a - 2 * b + c else 0
    return float(69 + 12 * np.log2(hz / (lags[peaks[0]] + shift) / 440))


def index(library, out):
    """Measure every WAV: where it speaks, how loud and how high it is."""
    library = Path(library).resolve()
    paths = sorted(p for p in library.rglob("*") if p.suffix.lower() == ".wav")
    if not paths:
        raise ValueError(f"no WAV recordings in {library.name}")
    items, unreadable = [], []
    for path in paths:
        name = path.relative_to(library).as_posix()
        try:
            x = load(path)
        except (ValueError, EOFError) as err:
            unreadable.append(dict(file=name, reason=str(err)))
            continue
        mono = x.mean(axis=1)
        top = float(np.abs(mono).max())
        if top < 1e-4:
            unreadable.append(dict(file=name, reason="silent"))
            continue
        start = int(np.argmax(np.abs(mono) >= top * 0.06))
        block = min(len(mono), int(RATE * 0.4))
        power = np.concatenate([[0], np.cumsum(mono.astype(np.float64) ** 2)])
        found = re.search(r"_([A-G]#?\d)(?=[_.])", path.name)
        layer = re.search(r"_v(\d)", path.name)
        items.append(
            dict(
                file=name,
                start=max(0, start - 200),
                samples=len(x),
                level=float(np.sqrt((power[block:] - power[:-block]).max() / block)),
                layer=int(layer[1]) if layer else 0,
                named=midi(found[1]) if found else None,
                heard=pitch(mono[start + int(RATE * 0.09) :]),
                note=None,
            )
        )
    # Libraries count octaves differently. A whole folder moves by what most of its recordings say.
    folders = defaultdict(list)
    for item in items:
        folders[item["file"].rpartition("/")[0]].append(item)
    tuning = {}
    for folder, group in folders.items():
        both = [i for i in group if i["named"] is not None and i["heard"] is not None]
        if not both:
            continue
        votes = [round((i["heard"] - i["named"]) / 12) for i in both]
        octave = max(set(votes), key=votes.count)
        for i in group:
            if i["named"] is not None:
                i["note"] = i["named"] + 12 * octave
                if i["heard"] is not None and abs(i["heard"] - i["note"]) < 0.6:
                    i["note"] = i["heard"]
        tuning[folder] = dict(
            octaves=octave, agree=votes.count(octave), measured=len(both), files=len(group)
        )
    doc = dict(version=1, rate=RATE, recordings=items, tuning=tuning)
    with publish(Path(out).resolve()) as tmp:
        tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return dict(file=Path(out).resolve(), recordings=len(items), unreadable=unreadable, tuning=tuning)


def loudness(x):
    """Integrated loudness in LUFS after ITU-R BS.1770, at 48 kHz."""
    y = signal.lfilter(
        [1.53512485958697, -2.69169618940638, 1.19839281085285],
        [1, -1.69065929318241, 0.73248077421585],
        x,
        axis=0,
    )
    y = signal.lfilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621], y, axis=0)
    block, hop = int(RATE * 0.4), int(RATE * 0.1)
    if len(y) < block:
        y = np.pad(y, ((0, block - len(y)), (0, 0)))
    total = np.concatenate([[0], np.cumsum((y**2).sum(axis=1))])
    starts = np.arange(0, len(y) - block + 1, hop)
    power = (total[starts + block] - total[starts]) / block
    level = -0.691 + 10 * np.log10(power + 1e-12)
    kept = power[level > -70]
    if not len(kept):
        return -np.inf
    gate = -0.691 + 10 * np.log10(kept.mean()) - 10
    return float(-0.691 + 10 * np.log10(power[(level > -70) & (level > gate)].mean()))


def limit(x, ceiling=0.88):
    """Turn down around peaks, 5 ms ahead. The result never exceeds the ceiling."""
    size = int(RATE * 0.005) | 1
    need = np.minimum(1, ceiling / np.maximum(np.abs(x).max(axis=1), 1e-9))
    held = ndimage.minimum_filter1d(need, size * 2 - 1, mode="nearest")
    return x * ndimage.uniform_filter1d(held, size, mode="nearest")[:, None]


def room(x, seconds, seed):
    """A concert hall as decaying noise. High notes die sooner, both sides differ."""
    rng = np.random.default_rng(seed)
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    noise = rng.standard_normal((n, 2))
    low = signal.sosfilt(signal.butter(2, [120, 1800], "bandpass", fs=RATE, output="sos"), noise, axis=0)
    high = signal.sosfilt(signal.butter(2, [1800, 7000], "bandpass", fs=RATE, output="sos"), noise, axis=0)
    ir = (
        low * (10 ** (-3 * t / seconds))[:, None]
        + 0.6 * high * (10 ** (-3 * t / (seconds * 0.55)))[:, None]
    )
    ir *= np.minimum(1, t / 0.012)[:, None]
    ir /= np.sqrt((ir**2).sum(axis=0))
    ir = np.pad(ir, ((int(RATE * 0.022), 0), (0, 0)))
    return signal.fftconvolve(x, ir, axes=0)[: len(x)]


def spread(x, pan):
    """Balance with constant power, the recorded stereo image stays."""
    angle = (pan + 1) * np.pi / 4
    return x * np.array([np.cos(angle), np.sin(angle)], dtype=np.float32) * np.sqrt(2)


def perform(score_path, library, index_path, out):
    """Write the exact-length stereo track of a film and a report that can be checked without listening."""
    score_path, library = Path(score_path).resolve(), Path(library).resolve()
    score = Orchestra.model_validate(read(score_path))
    measured = json.loads(Path(index_path).read_text(encoding="utf-8"))
    if measured.get("rate") != RATE:
        raise ValueError("run orchestra-index again, the index belongs to another version")
    total = round(score.frames * RATE / score.fps)
    rng = np.random.default_rng(score.seed)
    cast = VSCO | score.instruments
    dry, wet = np.zeros((total, 2), np.float32), np.zeros((total, 2), np.float32)
    fx, fx_wet = np.zeros_like(dry), np.zeros_like(dry)
    recording = lru_cache(maxsize=512)(lambda file: load(local(library, file)))
    turns, used, review, count = defaultdict(int), set(), [], 0

    def pool(name):
        if name not in cast:
            raise ValueError(f"unknown instrument {name}")
        found = [i for i in measured["recordings"] if re.search(cast[name].files, i["file"])]
        if not found:
            raise ValueError(f"{name}: no recordings match {cast[name].files!r}")
        for part, note in cast[name].pitches.items():
            found = [i | dict(note=note) if part in i["file"] else i for i in found]
        return found

    pools = {name: pool(name) for name in {v.instrument for v in score.voices}}

    def add(bus, room_bus, x, at, amount):
        a, b = max(0, at), min(total, at + len(x))
        if a < b:
            bus[a:b] += x[a - at : b - at]
            room_bus[a:b] += x[a - at : b - at] * amount

    for voice in score.voices:
        instrument = cast[voice.instrument]
        for beat, beats, note, (gain, last) in voice.notes():
            choice = pools[voice.instrument]
            shift = 0.0
            if note is not None:
                tuned = [i for i in choice if i["note"] is not None]
                if not tuned:
                    raise ValueError(f"{voice.instrument}: no tuned recordings, write x instead of a pitch")
                near = min(abs(i["note"] - note) for i in tuned)
                choice = [i for i in tuned if abs(i["note"] - note) < near + 0.5]
                if near > 4:
                    review.append(
                        f"{voice.instrument}: beat {beat:g} is {near:.1f} semitones from a recording"
                    )
            layers = sorted({i["layer"] for i in choice})
            layer = layers[0] if max(gain, last) < -9 else layers[-1]
            choice = [i for i in choice if i["layer"] == layer]
            key = (voice.instrument, note)
            item = choice[turns[key] % len(choice)]
            turns[key] += 1
            if note is not None:
                shift = note - item["note"]
            speed = 2 ** (shift / 12)
            begin, end = score.seconds(beat), score.seconds(beat + beats)
            seconds = end - begin
            available = (item["samples"] - item["start"]) / speed / RATE
            tail = 0.25 if instrument.held else max(0.35, min(2.8, available - seconds))
            if instrument.held and available < seconds - 0.15:
                review.append(
                    f"{voice.instrument}: beat {beat:g} lasts {seconds:.1f} s, recorded {available:.1f} s"
                )
            n = int(min(available, seconds + tail) * RATE)
            source = recording(item["file"])
            where = item["start"] + np.arange(n) * speed
            x = np.stack(
                [
                    ndimage.map_coordinates(
                        source[:, c], [where], order=1 if speed == 1 else 3, mode="nearest"
                    )
                    for c in (0, 1)
                ],
                axis=1,
            )
            fade = np.ones(n, np.float32)
            release = min(n, int(tail * RATE))
            fade[n - release :] = np.cos(np.linspace(0, np.pi / 2, release)) ** 2
            x *= fade[:, None] * (LEVEL / max(item["level"], 1e-5))
            level = np.interp(np.arange(n), [0, max(1, seconds * RATE)], [gain, last])
            x *= (10 ** (level / 20))[:, None]
            x = spread(x, instrument.pan if voice.pan is None else voice.pan)
            late = rng.uniform(0, 0.008) if note is not None else 0
            add(dry, wet, x, round((begin + late) * RATE), instrument.room)
            used.add(item["file"])
            count += 1

    orchestra = dry + 0.9 * room(wet, score.room_s, score.seed)
    for hush in score.hushes:
        a, b = (round(f * RATE / score.fps) for f in (hush.frame, hush.until))
        gate = np.zeros(b - a, np.float32)
        ramp = min(len(gate), int(hush.fade_s * RATE))
        gate[:ramp] = np.cos(np.linspace(0, np.pi / 2, ramp)) ** 2
        orchestra[a:b] *= gate[:, None]

    base = score_path.parent
    effects = lru_cache(maxsize=128)(lambda file: load(local(base, file)))
    for sound in score.sounds:
        x = effects(sound.file)[int(sound.from_s * RATE) :]
        if sound.loop and sound.seconds:
            x = np.tile(x, (int(np.ceil(sound.seconds * sound.speed * RATE / len(x))), 1))
        n = int(min(len(x) / sound.speed, (sound.seconds or 3600) * RATE))
        if n < 2:
            raise ValueError(f"{sound.file}: nothing left after from_s")
        x = np.stack(
            [np.interp(np.arange(n) * sound.speed, np.arange(len(x)), x[:, c]) for c in (0, 1)], axis=1
        )
        block = min(n, int(RATE * 0.4))
        power = np.concatenate([[0], np.cumsum((x**2).mean(axis=1))])
        x *= (
            LEVEL
            / max(np.sqrt((power[block:] - power[:-block]).max() / block), 1e-5)
            * 10 ** (sound.gain_db / 20)
        )
        for size, window in ((sound.fade_s[0], slice(None)), (sound.fade_s[1], slice(None, None, -1))):
            ramp = min(n, int(size * RATE))
            x[window][:ramp] *= np.linspace(0, 1, ramp)[:, None]
        add(fx, fx_wet, spread(x, sound.pan), round(sound.frame * RATE / score.fps), sound.room)
    track = orchestra + fx + 0.9 * room(fx_wet, score.room_s, score.seed + 1)

    if not np.abs(track).max() > 0:
        raise ValueError("the score is silent")
    track = signal.sosfilt(signal.butter(2, 28, "highpass", fs=RATE, output="sos"), track, axis=0)
    if not np.isfinite(loudness(track)):
        raise ValueError("the score is too quiet to be measured, raise gain_db")
    # The limiter takes loudness away, so the gain needs a few rounds.
    boost = 10 ** ((score.loudness - loudness(track)) / 20)
    for _ in range(4):
        done = limit(track * boost)
        boost *= 10 ** ((score.loudness - loudness(done)) / 20)
    done = limit(track * boost)
    end = min(total, int(RATE * 0.05))
    done[-end:] *= np.linspace(1, 0, end)[:, None]

    out = Path(out).resolve()
    if out.suffix.lower() != ".wav":
        raise ValueError("write the track to a .wav file")
    with publish(out) as tmp:
        wavfile.write(tmp, RATE, np.round(done * 32767).astype(np.int16))
    half = RATE // 2
    curve = [
        round(float(20 * np.log10(np.sqrt(np.mean(done[i : i + half] ** 2)) + 1e-6)), 1)
        for i in range(0, total - half + 1, half)
    ]
    return dict(
        file=out,
        sha256=checksum(out),
        seconds=total / RATE,
        samples=total,
        rate=RATE,
        notes=count,
        sounds=len(score.sounds),
        recordings=len(used),
        loudness_lufs=round(loudness(done), 2),
        peak_db=round(float(20 * np.log10(np.abs(done).max())), 2),
        level_db_half_seconds=curve,
        review=review,
    )
