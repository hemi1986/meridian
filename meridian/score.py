"""Compile musical cues into an ordinary, seekable Meridian timeline. No audio inference."""

from fractions import Fraction
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .coverage import Intent
from .io import local, read
from .mirror import Reflector
from .passage import PassageSpec
from .production import _audio
from .spec import Emitter, Gain, Name, Pose, Record, RefId, Travel
from .staging import Cue, FilmAction, Storyboard, Take, schedule_actions

Beat = Annotated[float, Field(ge=0, le=5000000, strict=True)]


def exact(number):
    # Decimal authoring values, including 119.88 BPM, must not accumulate float error.
    return Fraction(str(number))


class Gesture(Pose):
    """Absolute musical interval. The requested pose is an offset from the object's rest pose."""

    world: Name
    object: Name
    start: Beat
    end: Beat
    curve: Literal["ease", "linear", "brake", "launch"] = "ease"
    passage: PassageSpec | None = None


class Music(Record):
    bpm: float | None = Field(None, ge=10, le=600, strict=True)
    offset_s: float = Field(0, ge=0, le=86400)
    times_s: list[Beat] | None = Field(None, min_length=2, max_length=100001)
    audio: str | None = Field(None, min_length=1, max_length=260)
    marks: dict[Name, Beat] = Field(default_factory=dict, max_length=1024)
    actions: list[Gesture] = Field(default_factory=list, max_length=1024)

    @model_validator(mode="after")
    def source(self):
        if (self.bpm is None) == (self.times_s is None):
            raise ValueError("use bpm or measured times_s, exclusively")
        if self.times_s:
            if self.offset_s or any(a >= b for a, b in zip(self.times_s, self.times_s[1:])):
                raise ValueError("times_s must increase strictly and already includes the offset")
        return self

    def time(self, position):
        if self.bpm:
            return exact(self.offset_s) + 60 * position / exact(self.bpm)
        i = int(position)
        if position > len(self.times_s) - 1:
            raise ValueError("times_s must include a final boundary after the last shot")
        a = exact(self.times_s[i])
        if i == position:
            return a
        return a + (position - i) * (exact(self.times_s[i + 1]) - a)


class BeatEmitter(Emitter):
    """Start and exclusive stop in beats relative to the shot."""

    start: Beat = 0
    stop: Beat


class BeatCue(Record):
    circuit: Name
    beat: Beat
    level: Gain
    curve: Literal["step", "linear"] = "step"


class BeatTake(Intent):
    world: Name
    label: str | None = Field(None, min_length=1, max_length=80)
    frames: None = None
    beats: Beat
    move_beats: tuple[Beat, Beat] | None = None
    focus_beats: tuple[Beat, Beat] | None = None
    window: None = None
    note: str = Field(min_length=3, max_length=600)
    refs: list[RefId] = Field(default_factory=list)
    effects: list[BeatEmitter] = Field(default_factory=list, max_length=128)
    reflector: Reflector | None = None
    switches: list[BeatCue] = Field(default_factory=list, max_length=1024)
    layer: None = None


class Score(Storyboard):
    actions: None = None  # Cross-cut moves are specified in beats under music.actions.
    audio: None = None  # Beat-based scores specify the track under music.audio.
    music: Music
    shots: list[BeatTake] = Field(min_length=1, max_length=999)

    def resolve(self, root):
        music = self.music

        def point(position):
            t = music.time(position)
            frame = int(t * self.fps + Fraction(1, 2))
            if frame > 5_000_000:
                raise ValueError("music timeline exceeds 5000000 frames")
            return dict(
                beat=float(position),
                seconds=float(t),
                frame=frame,
                error_ms=round(float(Fraction(frame, self.fps) - t) * 1000, 6),
            )

        def frame(position):
            return point(position)["frame"]

        beat = Fraction(0)
        first = 0
        shots, cuts = [], []
        for shot in self.shots:
            until = beat + exact(shot.beats)
            stop = frame(until)
            if shot.beats <= 0 or stop - first < 2:
                raise ValueError(f"{shot.shot}: fewer than two pictures after quantization")
            cut = dict(
                shot=shot.shot, beats=[float(beat), float(until)], film=[first, stop], boundary=point(until)
            )

            def interval(bounds, key):
                a, b = bounds
                if not 0 <= a < b <= shot.beats:
                    raise ValueError(f"{shot.shot}: {key} timing outside shot")
                x, y = frame(beat + exact(a)), frame(beat + exact(b))
                # At an exclusive cut, land on the last exposed image.
                y = min(y, stop - 1)
                if x >= y:
                    raise ValueError(f"{shot.shot}: {key} has no duration after quantization")
                cut[key + "_film"] = [x, y]
                return Travel(start=(x - first) / (stop - first - 1), end=(y - first) / (stop - first - 1))

            window = None
            if shot.move_beats is not None:
                if shot.mode == "hold":
                    raise ValueError(f"{shot.shot}: use move_beats inside a travelling shot")
                window = interval(shot.move_beats, "camera")
            focus = shot.focus
            if shot.focus_beats is not None:
                if focus is None or focus.window is not None:
                    raise ValueError(f"{shot.shot}: focus_beats needs focus.target and no focus.window")
                focus = focus.model_copy(update={"window": interval(shot.focus_beats, "focus")})
            effects = []
            for fx in shot.effects:
                if fx.stop > shot.beats:
                    raise ValueError(f"{fx.id}: emission exceeds shot")
                effect = fx.model_dump()
                effect.update(
                    start=frame(beat + exact(fx.start)) - first, stop=frame(beat + exact(fx.stop)) - first
                )
                effects.append(Emitter.model_validate(effect))
            switches = [
                Cue(
                    circuit=s.circuit,
                    frame=frame(beat + exact(s.beat)) - first,
                    level=s.level,
                    curve=s.curve,
                )
                for s in shot.switches
            ]
            params = shot.model_dump(
                exclude={
                    "beats",
                    "frames",
                    "window",
                    "move_beats",
                    "effects",
                    "switches",
                    "focus",
                    "focus_beats",
                }
            )
            shots.append(
                Take(
                    **params,
                    frames=stop - first,
                    window=window,
                    effects=effects,
                    switches=switches,
                    focus=focus,
                )
            )
            cuts.append(cut)
            first, beat = stop, until

        board = Storyboard(**self.model_dump(exclude={"shots", "music", "actions"}), shots=shots)
        timeline = board.timeline()
        info = dict(
            fps=self.fps,
            frames=first,
            beats=float(beat),
            cuts=cuts,
            marks={},
            actions=[],
            beat_zero=point(Fraction(0)),
            bpm=music.bpm,
        )
        for tag, at in music.marks.items():
            moment = point(exact(at))
            if moment["frame"] >= first or exact(at) >= beat:
                raise ValueError(f"{tag}: mark is outside the visible edit")
            info["marks"][tag] = moment

        gestures = sorted(music.actions, key=lambda g: g.start)
        moves = [
            FilmAction(
                **g.model_dump(exclude={"start", "end"}),
                start=frame(exact(g.start)),
                end=frame(exact(g.end)),
            )
            for g in gestures
        ]
        for g, event in zip(gestures, schedule_actions(timeline, moves), strict=True):
            info["actions"].append(dict(beats=[g.start, g.end], **event))

        track = None
        if music.audio:
            track = local(root, music.audio)
            if track.suffix.lower() != ".wav":
                raise ValueError("music.audio must be a local PCM WAV")
            info["audio_sha256"] = _audio(track, board)
        return board, timeline, info, track


def cues(path):
    """Report the exact cut and cue frames without compiling 3D geometry."""
    return Score.model_validate(read(path)).resolve(path.resolve().parent)[2]
