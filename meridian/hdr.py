"""Dual-output film pipeline. Transfer is computed from linear light in film.frag."""

import math
import subprocess
import tempfile
import zlib

import imageio_ffmpeg as ff
import numpy as np
from numba import njit

from .io import checksum, digest, log, publish

# Virtual grading target. HDR10 coordinates in units of .00002 and .0001 nits.
DISPLAY = "G(8500,39850)B(6550,2300)R(35400,14600)WP(15635,16450)L(10000000,1)"


def eotf(code):
    """SMPTE ST 2084. Normalized PQ -> absolute cd/m²."""
    m1, m2 = 2610 / 16384, 2523 / 32
    c1, c2, c3 = 3424 / 4096, 2413 / 128, 2392 / 128
    p = np.asarray(code, dtype=np.float64) ** (1 / m2)
    return 10000 * (np.maximum(0, p - c1) / (c2 - c3 * p)) ** (1 / m1)


LUT = eotf(np.arange(65536) / 65535)


@njit(cache=True, nogil=True)
def planar(rgba, lut):
    """BT.2020 non-constant luminance, legal range. Centered 2x2 chroma.

    Input is normalized nonlinear RGB stored as three uint16 components in
    bottom-up RGBA. Return the entire Y plane followed by Cb and Cr, in host
    order, and content light statistics before chroma subsampling.
    """
    h, w, _ = rgba.shape
    pixels = h * w
    data = np.empty(pixels * 3 // 2, np.uint16)
    peak = 0
    integral = 0.0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            blue = 0.0
            red = 0.0
            for j in range(2):
                for i in range(2):
                    row = h - 1 - y - j
                    col = x + i
                    a = rgba[row, col, 0]
                    b = rgba[row, col, 1]
                    c = rgba[row, col, 2]
                    code = max(a, b, c)
                    peak = max(peak, code)
                    integral += lut[code]
                    r = a / 65535.0
                    g = b / 65535.0
                    v = c / 65535.0
                    luma = r * 0.2627 + g * 0.6780 + v * 0.0593
                    data[(y + j) * w + col] = round(64 + 876 * luma)
                    blue += v - luma
                    red += r - luma
            k = pixels + (y // 2) * (w // 2) + x // 2
            data[k] = round(512 + 224 * blue / 1.8814)
            data[k + pixels // 4] = round(512 + 224 * red / 1.4746)
    return data, lut[peak], integral / pixels


def cache(name, rgba):
    if rgba.shape[0] % 2 or rgba.shape[1] % 2:
        raise ValueError("HDR requires even dimensions")
    data, cll, fall = planar(rgba, LUT)
    if not 0 <= fall <= cll + 0.01 or cll > 1001.0:
        raise ValueError("invalid PQ image")
    path = name.with_suffix(".pqz")
    block = zlib.compress(data.astype("<u2", copy=False), level=1)
    with publish(path) as tmp:
        tmp.write_bytes(block)
    return dict(bytes=len(block), sha256=checksum(path), cll=round(cll, 5), fall=round(fall, 5))


def verify(path, size, fps, frames):
    from .delivery import measure

    v = measure(path)
    if (
        v["frames"] != frames
        or (v["width"], v["height"]) != tuple(size)
        or abs(v["fps"] - fps) > 0.01
        or v["audio"]
        or abs(v["seconds"] - frames / fps) > 0.061
        or v["codec"] != "hevc"
        or not v["pix_fmt"].startswith("yuv420p10le")
    ):
        raise ValueError(f"HDR export mismatch {v}")
    res = subprocess.run(
        [
            ff.get_ffmpeg_exe(),
            "-nostdin",
            "-hide_banner",
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    probe = res.stderr.decode("utf-8", "replace")
    if res.returncode or "bt2020nc/bt2020/smpte2084" not in probe or "Main 10" not in probe:
        raise ValueError("HEVC file does not signal BT.2020, Main 10 and PQ")
    return v


def movie(job, crf):
    """Pipe the cached 10-bit frames without writing a large uncompressed file."""
    width, height = job.profile.size
    ids = range(job.p.scene.length)
    info = [job.receipts[i]["pq"] for i in ids]
    cll = math.ceil(max(r["cll"] for r in info))
    fall = math.ceil(max(r["fall"] for r in info))
    dst = job.delivery / f"hevc-{crf}" / "_hdr.mp4"
    params = (
        f"log-level=error:pools=6:frame-threads=3:keyint={2 * job.fps}:hdr10=1:hdr10-opt=1:repeat-headers=1:"
        f"colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:chromaloc=1:range=limited:"
        f"master-display={DISPLAY}:max-cll={cll},{fall}"
    )
    options = [
        "-f",
        "rawvideo",
        "-pix_fmt",
        "yuv420p10le",
        "-s",
        f"{width}x{height}",
        "-framerate",
        str(job.fps),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx265",
        "-preset",
        "fast",
        "-crf",
        str(crf),
        "-x265-params",
        params,
        "-pix_fmt",
        "yuv420p10le",
        "-tag:v",
        "hvc1",
        "-color_range",
        "tv",
        "-colorspace",
        "bt2020nc",
        "-color_primaries",
        "bt2020",
        "-color_trc",
        "smpte2084",
        "-chroma_sample_location",
        "center",
        "-video_track_timescale",
        str(job.fps * 1000),
        "-movflags",
        "+faststart",
    ]
    key = digest(info, options, job.key)
    if not job.encoded(dst, key):
        log(f"encoding 10-bit BT.2100 PQ · {width}×{height} · MaxCLL {cll} · MaxFALL {fall} cd/m²")
        with publish(dst) as tmp, tempfile.TemporaryFile() as err:
            cmd = [ff.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error", "-y", *options, str(tmp)]
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=err,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            try:
                with process.stdin as pipe:
                    for i in ids:
                        block = job.file(i).with_suffix(".pqz").read_bytes()
                        frame = zlib.decompress(block)
                        if len(frame) != width * height * 3:
                            raise ValueError(f"damaged PQ frame {i}")
                        pipe.write(frame)
                        if (i + 1) % 96 == 0:
                            log(f"PQ {i + 1}/{len(ids)}")
                process.wait()
            except BrokenPipeError:
                process.wait()
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
            if process.returncode:
                err.seek(0)
                raise ValueError("HDR encode failed " + err.read().decode("utf-8", "replace")[-1300:])
            meta = verify(tmp, job.profile.size, job.fps, len(ids))
        job.receipt(dst, key, meta)
    return dst, dict(
        max_cll=cll,
        max_fall=fall,
        peak_nits=1000,
        diffuse_white_nits=203,
        primaries="BT.2020",
        transfer="SMPTE ST 2084",
        codec="HEVC Main 10",
        range="limited",
        chroma="420 centered",
    )
