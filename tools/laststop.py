"""An original sound design for the 12-second LAST STOP example.

Run python -m tools.laststop --out .work/last-stop. This optional, external
authoring step writes an ordinary storyboard and PCM stems. No audio model,
network, plug-in or sample library is used.
"""

import argparse
import shutil
import tempfile
from pathlib import Path

import numpy as np
from scipy import signal

from meridian.io import HOME, read, write_json, write_yaml
from meridian.motion import TimedPath, joint
from meridian.staging import Storyboard, animate
from meridian.venue import Venue
from tools.nordkai import RATE, TAU, Tape, pcm, sine, smooth

SOURCE = HOME / "fixtures/laststop"


def cut(t, at, width=0.075):
    return smooth(0.5 + (t - at) / width)


def window(t, start, end):
    return cut(t, start) - cut(t, end)


def put(tape, wave, pan, level):
    tape.mix[:, 0] += wave * level * np.sqrt((1 - pan) * 0.5)
    tape.mix[:, 1] += wave * level * np.sqrt((1 + pan) * 0.5)


def resonance(x, freq, q):
    a, b = signal.iirpeak(freq, q, fs=RATE)
    y = signal.lfilter(a, b, x)
    return y / max(1e-8, np.sqrt(np.mean(y * y)))


def impulses(tape, t, rate):
    """Marked Poisson process with many small drops and a few large ones."""
    n = tape.rng.poisson(rate * len(t) / RATE)
    ix = tape.rng.integers(0, len(t), size=n)
    amp = (0.13 + tape.rng.random(n) ** 3.2) * tape.rng.choice([-1, 1], size=n)
    return np.bincount(ix, weights=amp, minlength=len(t))


def storm(t):
    tape = Tape(len(t), 416)
    rng = tape.rng
    inside = cut(t, 9.0, 0.23)
    near = window(t, 3, 5)
    curb = 1 - cut(t, 3, 0.21) + cut(t, 7, 0.19) - cut(t, 9, 0.26)
    gust = 0.92 + 0.085 * sine(0.317 * t) + 0.087 * sine(0.129 * t + 0.53)
    put(tape, tape.noise(t, 42, 189), -0.42, 0.010 * gust)
    # At the road the hiss is lateral. Under the canopy we hear the sheet
    # metal. The door cuts treble as we move behind the workbench.
    for sign in (-1, 1):
        for lo, hi, level, gain in (
            (182, 638, 0.013, 1 - 0.17 * inside),
            (495, 2330, 0.0145, 1 + 0.19 * curb - 0.33 * inside),
            (1700, 6150, 0.011, 0.84 + 0.49 * curb - 0.48 * inside),
            (5100, 12220, 0.0065, 0.69 + 0.66 * curb - 0.53 * inside),
        ):
            grain = 1 + 0.108 * tape.noise(t, 3.4, 17)
            put(tape, tape.noise(t, lo, hi), sign * 0.85, grain * gust * level * gain)
        # A dense stochastic bed on asphalt, then low-Q resonant steel above.
        for density, pitches, gain, q in (
            (2400, (1210, 2791, 5516), 0.011 * (1 + 0.51 * curb + near * 0.34 - inside * 0.72), 5),
            (1400, (363, 574, 1047, 1921), 0.0105 * (1.45 - 0.86 * curb), 11),
        ):
            drops = impulses(tape, t, density)
            y = sum(resonance(drops, f * rng.uniform(0.97, 1.03), q) for f in pitches)
            put(tape, np.tanh(y * 0.72), sign * 0.64, gain * gust)
    # The long water threads breaking at the edge of the roof are heard
    # as short, pitched air cavities over a broadband double impact.
    u = tape.cut(0.074)
    for at in rng.uniform(-0.064, 12, size=640):
        f = rng.uniform(842, 4510)
        burst = rng.standard_normal(len(u)) * np.exp(-u * rng.uniform(450, 1540))
        cavity = sine(f * u * (1 + rng.uniform(2, 19) * u)) * np.exp(-u * rng.uniform(125, 530))
        snap = burst * 0.59 + cavity
        level = (0.005 + 0.084 * rng.random() ** 3) * (0.44 if at > 9 else 1)
        tape.put(at, snap * level, rng.uniform(-0.98, 0.98))
    # Close drops on the drip rail. Groups of impacts have the same location.
    for at, side in [
        (0.56, -0.56),
        (1.72, 0.38),
        (2.28, -0.85),
        (5.73, -0.28),
        (7.13, -0.78),
        (8.418, 0.76),
        (10.273, -0.46),
    ]:
        for i in range(9):
            level = rng.uniform(0.025, 0.083)
            u = tape.cut(0.102)
            strike = rng.standard_normal(len(u)) * np.exp(-u * 836)
            ring = sine(rng.uniform(1070, 1440) * u) * np.exp(-u * 151)
            impact = tape.noise(u, 414, 2600) * np.exp(-u * 187.0)
            tape.put(
                at + rng.random() ** 2 * 0.23, level * (0.43 * strike + 0.23 * ring + 0.55 * impact), side
            )
    # Slow runoff in the shop, close enough to hear over the diffuse yard.
    for i, at in enumerate([5.29, 5.385, 6.377, 9.224, 9.288, 9.398, 10.688, 11.517]):
        f = rng.uniform(660, 1560)
        plip = sine(f * u * (1 + 16 * u)) * np.exp(-u * 123)
        impact = rng.standard_normal(len(u)) * np.exp(-u * 515)
        tape.put(at, 0.074 * (plip + 0.48 * impact), 0.56 - (i % 3) * 0.12)
    tape.room(0.411, [0.013, 0.023, 0.034, 0.059], 0.20)
    return tape.bus(0.31)


def cylinders(tape, t, rpm):
    rng = tape.rng
    # Uneven banks of an idling V8. A 720 degree cycle has eight pressure
    # pulses. The room excites lower modes than the close wheel microphone.
    crank = np.cumsum(rpm / (60 * RATE))
    step = crank * 4
    fires = np.flatnonzero(np.diff(np.floor(step)) > 0) + 1
    bank = np.resize([1.13, 0.52, 0.87, 0.64, 0.48, 1.04, 0.63, 1.02], len(fires))
    train = np.zeros(len(t))
    train[fires] = bank * rng.uniform(0.78, 1.23, len(fires))
    exhaust = (
        resonance(train, 58, 2.8) * 0.72
        + resonance(train, 103, 2.1) * 0.55
        + resonance(train, 161, 3.1) * 0.31
        + resonance(train, 367, 1.6) * 0.12
    )
    baffle = 0.58 + 0.32 * sine(step) + 0.1 * sine(step * 0.5)
    intake = tape.noise(t, 84, 450) * 0.42 + tape.noise(t, 431, 1184) * 0.24
    pulse = np.tanh(exhaust * 1.08 + intake * baffle)
    whirr = resonance(train, 803, 8) * 0.36 + tape.noise(t, 814, 1820) * baffle
    return pulse, whirr


def motor(t, distance, speed, stop):
    tape = Tape(len(t), 181)
    near = window(t, 3, 5)
    roadside = window(t, 7, 9)
    garage = cut(t, 9)
    approach = smooth(distance / 10.6)
    throttle = 1 - cut(t, 2.67, 0.69)
    rpm = 628 + speed * 77 + 287 * throttle + 30 * sine(0.40 * t) + 11 * sine(3.21 * t)
    rpm += 27 * tape.noise(t, 0.67, 9.1) - 109 * np.exp(-(((t - stop) / 0.193) ** 2))
    pulse, whirr = cylinders(tape, t, rpm)
    loud = 0.028 + 0.073 * approach + 0.029 * near - 0.041 * roadside - 0.044 * garage
    pan = np.interp(
        t,
        [0, 2.9, 3.04, 4.90, 5.08, 6.94, 7.035, 8.95, 9.1],
        [-0.77, -0.29, -0.40, 0.44, -0.45, -0.31, -0.32, -0.28, 0.10],
    )
    put(tape, pulse, pan, loud * (1 + 0.28 * throttle))
    put(tape, np.tanh(whirr), pan * 0.61, (0.0026 + 0.009 * near + 0.0104 * throttle) * approach)
    # Water displaced by the blocks, modulated by distance along the track.
    tread = 1 + 0.177 * sine(distance / (0.37 * TAU) * 46) + 0.117 * tape.noise(t, 3, 30)
    moving = smooth(speed / 2.6)
    tyres = tape.noise(t, 130, 921) * 0.78 + tape.noise(t, 1300, 4146) * 0.39
    put(tape, tyres, pan, (0.005 + 0.015 * approach + 0.029 * near) * tread * moving)
    for m in [2.4, 6.48, 9.27, 11.52]:
        hit = np.interp(m, distance, t)
        u = tape.cut(0.59)
        slap = 0.58 * tape.noise(u, 1300, 5520) + tape.noise(u, 187, 800)
        tape.put(
            hit,
            slap * smooth(u / 0.033) * np.exp(-u / 0.117) * (0.013 if m < 8.9 else 0.047),
            np.interp(hit, t, pan),
        )
    # Dry suspension shudder and drum brake at walking speed, no engine cut.
    u = tape.cut(0.65)
    rub = 0.31 * sine(780 * u + 2.86 * sine(u * 3)) + tape.noise(u, 760, 1500) * 0.29
    tape.put(stop - 0.47, rub * smooth(u / 0.19) * (1 - smooth((u - 0.34) / 0.13)) * 0.036, 0.17)
    for delay, size in [(-0.042, 0.21), (0.042, 0.089), (0.171, 0.047)]:
        hit = 0.74 * sine(84 * u + 0.1) + 0.7 * sine(163 * u) + 0.46 * tape.noise(u, 250, 1400)
        tape.put(stop + delay, hit * size * smooth(u / 0.0017) * np.exp(-u / 0.032), 0.29)
    tape.room(0.33, [0.017, 0.032, 0.054], 0.23)
    return tape.bus(0.37)


def electric(t, switches):
    tape = Tape(len(t), 1803)
    level = np.ones_like(t)
    hum = 1 + 0.21 * sine(119.865 * t) + 0.09 * sine(60.23 * t)
    close = window(t, 7, 9)
    volts = 1
    for frame, value, fps in switches:
        at = frame / fps
        level += (value - volts) * smooth((t - at) / 0.003)
        volts = value
        u = tape.cut(0.138)
        # A double relay movement and a tiny arc. Hard onset on the edit sample.
        high = tape.noise(u, 1900, 9240) * np.exp(-u / 0.0048)
        tick = (sine(622 * u) * 0.85 + sine(1740 * u) + 0.37 * sine(2821 * u)) * np.exp(-u / 0.0084)
        weight = 0.146 if frame == switches[-1][0] else (0.084 if value else 0.118)
        pan = 0.25
        tape.put(at, weight * (tick + 0.71 * high), pan)
        tape.put(at + 0.0121, weight * 0.34 * (tick - 0.82 * high), pan)
        if value:
            tape.put(
                at + 0.001, 0.053 * smooth(u / 0.0019) * np.exp(-u / 0.016) * tape.noise(u, 640, 9700), pan
            )
    buzzer = 0.73 * sine(120 * t) + 0.18 * sine(240 * t) + 0.147 * sine(600 * t) + 0.056 * sine(1440 * t)
    ozone = tape.noise(t, 981, 5225) * 0.24 * hum
    put(tape, buzzer + ozone, 0.37, (0.0022 + 0.022 * close) * level)
    # A quiet, steady fluorescent ballast in the workshop survives the outage.
    put(
        tape,
        0.66 * sine(119.98 * t) + 0.26 * sine(359.87 * t) + 0.18 * tape.noise(t, 423, 671),
        -0.34,
        0.002 + 0.009 * cut(t, 9),
    )
    for j in range(3):
        u = tape.cut(0.104)
        tap = sine((1500 - 85 * (j % 2)) * u) * np.exp(-u / 0.009) + tape.noise(u, 730, 4210) * np.exp(
            -u / 0.004
        )
        tape.put(9.43 + j, 0.035 * tap, -0.76)
    tape.room(0.317, [0.009, 0.022, 0.031, 0.069], 0.255)
    return tape.bus(0.31)


def cues(board, venue):
    """Use authored frame positions for both the rain track and the relay."""
    if board.fps != 24 or [s.frames for s in board.shots] != [72, 48, 48, 48, 72]:
        raise ValueError("this Foley edit needs the 12 s LAST STOP board at 24 fps")
    animated, _ = animate(venue.objects, board.timeline(), [], board.initial["lark"])
    drive = TimedPath(next(o for o in animated if o.id == "pickup").motion.keys)
    distance = np.array([joint(drive, f, board.fps)[2, 3] for f in range(board.length)])
    distance -= distance[0]
    stop = int(np.flatnonzero(distance == distance[-1])[0])
    switches = [
        (s["film"], s["level"], board.fps)
        for row in board.timeline()
        for s in row["switches"]
        if s["circuit"] == "sign"
    ]
    return distance, stop, switches


def score(board, venue):
    dist, stop, switches = cues(board, venue)
    t = np.arange(round(board.length * RATE / board.fps)) / RATE
    travel = np.interp(t * board.fps, np.arange(len(dist)), dist)
    slope = np.gradient(dist) * board.fps
    slope[stop:] = 0
    speed = np.interp(t * board.fps, np.arange(len(dist)), slope)
    tracks = dict(
        regen=storm(t), pickup=motor(t, travel, speed, stop / board.fps), relais=electric(t, switches)
    )
    mix = sum(tracks.values())
    gain = 0.709 / np.max(np.abs(mix))
    tracks["last-stop"] = mix
    return {k: x * gain for k, x in tracks.items()}


def cashier(board):
    """Same idling engine behind glass, a ticking sill and a steadily lit shop."""
    if board.length != 72 or board.fps != 24:
        raise ValueError("the counter perspective needs the 3 s LAST STOP return board at 24 fps")
    tape = Tape(round(board.length * RATE / board.fps), 1609)
    t = np.arange(len(tape.mix)) / RATE
    # The window damps short wavelengths and holds the outdoor sound near centre.
    # This separate take has no new ignition, relay or brake cue.
    rpm = 628 + 30 * sine(0.40 * (12 + t)) + 11 * sine(3.21 * (12 + t))
    rpm += 27 * tape.noise(t, 0.67, 9.1)
    idle, _ = cylinders(tape, t, rpm)
    pane = signal.butter(2, 383, fs=RATE, output="sos")
    put(tape, signal.sosfilt(pane, idle), -0.19, 0.033)
    put(tape, tape.noise(t, 65, 212), -0.15, 0.006)
    gust = 0.91 + 0.15 * sine(0.33 * t + 0.51)
    for side in (-1, 1):
        for lo, hi, gain in [(159, 569, 0.012), (574, 1640, 0.009), (1680, 5200, 0.0025)]:
            flutter = 1 + 0.085 * tape.noise(t, 4.7, 18)
            put(tape, tape.noise(t, lo, hi), 0.59 * side, gain * gust * flutter)
        drops = impulses(tape, t, 530)
        steel = sum(resonance(drops, f, 14) for f in (364, 574, 1026))
        put(tape, np.tanh(steel * 0.47), 0.75 * side, 0.0105 * gust)
    # A thin bead of water rhythmically breaks on the metal window rail.
    u = tape.cut(0.178)
    for at, level in [(0.442, 0.076), (0.517, 0.035), (1.592, 0.101), (2.477, 0.083)]:
        impulse = tape.noise(u, 920, 4260) * np.exp(-u * 635)
        bubble = sine(tape.rng.uniform(687, 1190) * u * (1 + 13 * u)) * np.exp(-u * 162)
        tail = (0.38 * sine(699 * u) + 0.21 * sine(1479 * u)) * np.exp(-u * 60)
        tape.put(at, level * (0.49 * impulse + 0.74 * bubble + tail), 0.42)
    tube = 0.64 * sine(119.99 * t) + 0.24 * sine(359.87 * t) + 0.10 * tape.noise(t, 423, 671)
    put(tape, tube, -0.61, 0.0095)
    tape.room(0.26, [0.0042, 0.011, 0.018, 0.024], 0.19)
    mix = tape.bus(0.25)
    return mix * min(2.75, 0.66 / np.max(np.abs(mix)))


def create(out):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("choose a new output directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    data = read(SOURCE / "board.yaml")
    board = Storyboard.model_validate(data)
    venue = Venue.model_validate(read(SOURCE / "lark.yaml"))
    _, stop, switches = cues(board, venue)
    with tempfile.TemporaryDirectory(prefix=".last-stop-", dir=out.parent) as temp:
        root = Path(temp) / "studio"
        root.mkdir()
        for name in (
            "references.yaml",
            "lark.yaml",
            "proof.yaml",
            "passage.yaml",
            "shelter.yaml",
            "focus.yaml",
            "cashier.yaml",
        ):
            shutil.copyfile(SOURCE / name, root / name)
        for name, audio in score(board, venue).items():
            pcm(root / f"{name}.wav", audio)
        returning = read(SOURCE / "return.yaml")
        pcm(root / "kasse.wav", cashier(Storyboard.model_validate(returning)))
        returning["audio"] = "kasse.wav"
        write_yaml(root / "return.yaml", returning)
        write_json(
            root / "sound.json",
            dict(
                frames=board.length,
                fps=board.fps,
                rate=RATE,
                stop=stop,
                sign=[
                    dict(frame=frame, level=v, sample=round(frame * RATE / fps))
                    for frame, v, fps in switches
                ],
            ),
        )
        data["audio"] = "last-stop.wav"
        write_yaml(root / "board.yaml", data)
        root.rename(out)
    return out / "board.yaml"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    print(create(parser.parse_args().out))
