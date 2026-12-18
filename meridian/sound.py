"""Add an exact-length PCM stem to a silent render, preserving the encoded video."""

import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg

from .delivery import encode, measure
from .io import checksum, publish


def video_hash(path):
    # Hash elementary packets. Container metadata and interleaving may change.
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-nostdin",
        "-v",
        "error",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-c:v",
        "copy",
        "-f",
        "hash",
        "-hash",
        "sha256",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if res.returncode:
        raise ValueError(f"Cannot verify video packets in {path.name}")
    token = res.stdout.decode("ascii").strip().removeprefix("SHA256=")
    if len(token) != 64:
        raise ValueError("Missing video digest from FFmpeg")
    return token


def mix(video, track, out, title=None, credit=None):
    video, track, out = (Path(p).resolve() for p in (video, track, out))
    if video.suffix.lower() != ".mp4" or out.suffix.lower() != ".mp4" or track.suffix.lower() != ".wav":
        raise ValueError("use a silent .mp4 input, a PCM .wav track and a separate .mp4 output")
    if out in {video, track}:
        raise ValueError("use a separate mix path")
    info = measure(video)
    if info["audio"] or info["codec"] not in {"h264", "hevc"}:
        raise ValueError("expected a silent H.264 or HEVC render")
    try:
        with wave.open(str(track), "rb") as f:
            n, rate, channels = f.getnframes(), f.getframerate(), f.getnchannels()
            if channels not in (1, 2) or not 8000 <= rate <= 192000:
                raise ValueError("use a mono or stereo WAV from 8 to 192 kHz")
            if abs(n - rate * info["frames"] / info["fps"]) > 1:
                raise ValueError(
                    f"WAV length mismatch, expected {round(rate * info['frames'] / info['fps'])} samples and got {n}"
                )
            f.setpos(n - 1)
            if len(f.readframes(1)) != channels * f.getsampwidth():
                raise ValueError("WAV file is truncated")
    except (wave.Error, EOFError) as err:
        raise ValueError("expected an uncompressed PCM WAV") from err
    options = []
    if info["codec"] == "hevc":
        options += ["-tag:v", "hvc1"]
    if title:
        options += ["-metadata", "title=" + title]
    if credit:
        options += ["-metadata", "comment=" + credit]
    digest = video_hash(video)
    with publish(out) as tmp:
        encode(
            [
                "-i",
                video,
                "-i",
                track,
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "320k",
                "-ar",
                "48000",
                *options,
                "-movflags",
                "+faststart",
                tmp,
            ]
        )
        if video_hash(tmp) != digest:
            raise ValueError("picture stream changed during audio mux")
        result = measure(tmp)
        if result["audio"] != "aac" or any(
            info[k] != result[k] for k in ("frames", "width", "height", "fps", "codec", "pix_fmt")
        ):
            raise ValueError(f"mux mismatch {result}")
        if abs(info["seconds"] - result["seconds"]) > 0.043:
            raise ValueError("unexpected change in duration")
    return dict(
        file=out,
        sha256=checksum(out),
        video_packets=digest,
        source=checksum(video),
        stem=checksum(track),
        samples=n,
        rate=rate,
        media=result,
    )
