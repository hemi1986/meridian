"""Verify that an external edit has the same cuts, frame content and sound timing.

For a straight assembly in the same aspect ratio, with re-encoding allowed.
Thresholds only apply to the ORBITAL example. No subtitles or overlays expected.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy import signal
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from meridian.delivery import measure
from meridian.io import checksum, write_json


def decode(video, *args):
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-i", str(video), *args, "-"]
    return subprocess.check_output(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def raw(video):
    b = decode(
        video,
        "-an",
        "-vf",
        "scale=224:126:flags=area",
        "-pix_fmt",
        "rgb24",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
    )
    return np.frombuffer(b, dtype="u1").reshape((-1, 126, 224, 3))


def audio(video, sr):
    b = decode(video, "-vn", "-ar", str(sr), "-ac", "2", "-f", "f32le")
    return np.frombuffer(b, dtype="<f4").reshape(-1, 2)


def compare(delivery, stem, assembly):
    manifest = json.loads(delivery.read_text("utf-8"))
    silent = delivery.parent / manifest["master"]
    if checksum(silent) != manifest["sha256"]:
        raise ValueError("silent master changed")
    tr = measure(assembly)
    if (
        tr["frames"] != manifest["frames"]
        or abs(tr["fps"] - manifest["fps"]) > 0.01
        or [tr["width"], tr["height"]] != manifest["size"]
        or not tr["audio"]
    ):
        raise ValueError(f"format mismatch {tr}")
    notes = []
    a, b = raw(silent), raw(assembly)
    if a.shape != b.shape or len(a) != tr["frames"]:
        raise ValueError("frames dropped or duplicated")
    err = []
    corr = []
    slipped = []
    for i, frame in enumerate(b):
        x, y = a[i].astype(np.float32), frame.astype(np.float32)
        mse = np.mean((x - y) ** 2)
        err.append(mse)
        xc, yc = x - x.mean(), y - y.mean()
        corr.append(float(np.mean(xc * yc) / max(np.sqrt(np.mean(xc * xc) * np.mean(yc * yc)), 1e-8)))
        for j in (i - 1, i + 1):
            if 0 <= j < len(a):
                alt = np.mean((a[j] - y) ** 2)
                if alt < 0.85 * mse:
                    slipped.append([i, j])
    errors = np.asarray(err)

    def psnr(mse):
        return 10 * float(np.log10(255**2 / mse)) if mse > 0 else None

    if min(corr) < 0.97 or slipped:
        notes.append("picture correspondence")
    sr, goal = wavfile.read(stem)
    if goal.dtype.kind != "i" or goal.ndim not in (1, 2):
        raise ValueError("use an integer PCM reference track")
    expected = goal.astype(np.float32).reshape(len(goal), -1) / (2 ** (8 * goal.dtype.itemsize - 1))
    mix = audio(assembly, sr)
    count = min(len(mix), len(goal))
    actual = mix[:count].mean(axis=1)
    target = expected[:count].mean(axis=1)
    cross = signal.correlate(actual, target, method="fft")
    peak = int(np.argmax(cross))
    offset = peak - (count - 1)
    magnitude = np.linalg.norm(actual) * np.linalg.norm(target)
    if magnitude < 1.0e-9:
        raise ValueError("cannot measure offset of a silent edit or reference")
    similarity = float(cross[peak] / magnitude)
    if abs(offset) > sr / manifest["fps"] * 0.2 or similarity < 0.995 or abs(len(mix) - len(goal)) > 1024:
        notes.append("audio correspondence")
    return dict(
        ok=not notes,
        warnings=notes,
        media=tr,
        master=manifest["sha256"],
        mix=checksum(assembly),
        method="All frames, 224x126 RGB area resample. Audio cross-correlation at original sample rate.",
        video=dict(
            compared=len(err),
            identical_frames=int((errors == 0).sum()),
            minimum_psnr_db=psnr(errors.max()),
            aggregate_psnr_db=psnr(errors.mean()),
            worst_frame=int(np.argmax(errors)) if errors.max() > 0 else None,
            minimum_correlation=min(corr),
            better_neighbors=slipped[:32],
            better_neighbor_count=len(slipped),
            cuts={
                name: dict(
                    first=v["range"][0],
                    last=v["range"][1] - 1,
                    min_psnr_db=psnr(errors[slice(*v["range"])].max()),
                )
                for name, v in manifest["clips"].items()
            },
        ),
        audio=dict(
            normalized_correlation=similarity,
            offset_samples=offset,
            sample_rate=sr,
            expected=len(expected),
            decoded=len(mix),
            cue_sha256=checksum(stem),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delivery", type=Path)
    parser.add_argument("wav", type=Path)
    parser.add_argument("edit", type=Path)
    parser.add_argument("--out", type=Path)
    opts = parser.parse_args()
    verdict = compare(opts.delivery, opts.wav, opts.edit)
    if opts.out:
        write_json(opts.out, verdict)
    print(json.dumps(verdict, indent=2))
    raise SystemExit(0 if verdict["ok"] else 3)
