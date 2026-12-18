"""Independent acceptance check for the pilot outputs. Run from studio/ via python -m tools.verify_delivery."""

import argparse
import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile

import imageio_ffmpeg as ff
import numpy as np

from meridian.delivery import measure
from meridian.io import HOME, checksum, local, read, write_json
from meridian.sound import video_hash
from tools.compare_edits import audio

SIZES = {
    "Master": ("orbital", 576, (1920, 1080)),
    "Portrait": ("orbital", 576, (1080, 1920)),
    "UHD": ("orbital", 576, (3840, 2160)),
    "Kamera": ("orbital", 576, (1920, 1080)),
    "Stereo": ("bandmaschine", 288, (1920, 1080)),
    "Relay": ("console", 144, (1920, 1080)),
    "Relay-9x16": ("console", 144, (1080, 1920)),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def timestamps(path, size, count, fps):
    cmd = [
        ff.get_ffmpeg_exe(),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-i",
        str(path),
        "-an",
        "-map",
        "0:v:0",
        "-c:v",
        "copy",
        "-f",
        "framecrc",
        "-",
    ]
    log = subprocess.check_output(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).decode(
        "ascii"
    )
    base = Fraction(re.search(r"#tb 0: (\d+/\d+)", log)[1])
    require(f"#dimensions 0: {size[0]}x{size[1]}" in log, f"resolution: {path.name}")
    points = sorted(tuple(map(int, l.split(",")[2:4])) for l in log.splitlines() if l.startswith("0,"))
    require(len(points) == count, f"packet count: {path.name}")
    for i, (pts, dur) in enumerate(points):
        require(base * pts * fps == i and base * dur * fps == 1, f"frame time: {path.name} {i}")
    return dict(frames=count, fps=fps, pts_start=0, constant_step=str(Fraction(1, fps)), size=size)


def material(root, name):
    folder = root / name
    scene, count, size = SIZES[name]
    spec = read(folder / "manifest.json")
    qa = read(folder / "qa.json")
    require(
        spec["id"] == scene
        and spec["frames"] == count
        and tuple(spec["size"]) == size
        and spec["fps"] == 24,
        name,
    )
    photo, space = qa["photometry"], qa["spatial"]
    require(
        space["source"] == spec["source"] and photo["key"] == spec["key"] and photo["checked"] == count,
        f"wrong QA {name}",
    )
    for part in (photo, space):
        require(part["ok"] and not part["errors"] and not part["warnings"], f"QA {name}")
    master = local(folder, spec["master"])
    require(checksum(master) == spec["sha256"], f"master {name}")
    stats = timestamps(master, size, count, 24)
    cursor = 0
    cuts = []
    for shot, clip in sorted(spec["clips"].items(), key=lambda item: item[1]["range"]):
        start, end = clip["range"]
        require(start == cursor and end > start, f"duration {shot}")
        file = local(folder, clip["file"])
        require(checksum(file) == clip["sha256"], f"unverified {file.name}")
        timestamps(file, size, end - start, 24)
        cuts.append([shot, start, end])
        cursor = end
    require(cursor == count, f"coverage {name}")
    return dict(
        **stats,
        source=spec["source"],
        settings=spec["settings"],
        sha256=spec["sha256"],
        cuts=cuts,
        docking=space["docking"],
        checked=photo["checked"],
    )


def check_hdr(root):
    base = root / "UHD"
    desc = read(base / "manifest.json")["hdr"]
    video = root / "ORBITAL-HDR.mp4"
    raw = local(base, desc["file"])
    require(checksum(raw) == desc["sha256"], "PQ master")
    require(video_hash(raw) == video_hash(video), "HDR packet mutation")
    timed = timestamps(video, [3840, 2160], 576, 24)
    info = measure(video)
    require(
        info["codec"] == "hevc"
        and info["audio"] == "aac"
        and info["frames"] == 576
        and "yuv420p10le" in info["pix_fmt"]
        and "bt2020nc/bt2020/smpte2084" in info["pix_fmt"],
        "HDR encoding",
    )
    run = subprocess.run(
        [
            ff.get_ffmpeg_exe(),
            "-hide_banner",
            "-nostdin",
            "-xerror",
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    log = run.stderr.decode("utf-8", "replace")
    metadata = f"MaxCLL={desc['max_cll']}, MaxFALL={desc['max_fall']}"
    require("hevc (Main 10) (hvc1" in log and metadata in log, "HDR static metadata")
    samples = audio(video, 48000)
    require(np.array_equal(samples, audio(root / "ORBITAL.mp4", 48000)), "HDR audio")
    return dict(
        **timed,
        media=info,
        metadata=metadata,
        video_packets=video_hash(video),
        sha256=checksum(video),
        same_audio_as="ORBITAL.mp4",
        audio_samples=len(samples),
    )


def check_exr(file):
    w, h = 3840, 2160
    raw = file.read_bytes()
    require(raw[:4] == b"\x76\x2f\x31\x01", "EXR magic")
    rows = np.frombuffer(
        raw,
        dtype=[("row", "<u4"), ("count", "<u4"), ("pix", "<f2", (3, w))],
        offset=len(raw) - (8 + w * 6) * h,
    )
    require((rows["row"] == np.arange(h)).all() and (rows["count"] == w * 6).all(), "EXR layout")
    # Keep HALF. A forced conversion with swscale can clip values beyond 1.0.
    buf = subprocess.check_output(
        [
            ff.get_ffmpeg_exe(),
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            "-i",
            str(file),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gbrpf16le",
            "-",
        ],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    x = np.frombuffer(buf, dtype="<f2").reshape(3, h, w)
    require(
        np.isfinite(x).all()
        and float(x.max()) > 1
        and np.array_equal(rows["pix"][:, [1, 0, 2]].transpose(1, 0, 2), x),
        "linear EXR",
    )
    return dict(
        sha256=checksum(file), size=[w, h], maximum=float(x.max()), over_one=int((x > 1).any(axis=0).sum())
    )


def check_package(root):
    bundle = root / "CoreSlopper-Projekt"
    files = read(bundle / "handoff.json")["files"]
    require(sum(k.endswith(".mp4") for k in files) == 10, "handoff")
    for rel, fingerprint in files.items():
        require(checksum(local(bundle, rel)) == fingerprint, f"handoff input changed {rel}")
    result = {}
    for name in ["Meridian-Studio.zip", "CoreSlopper-Projekt.zip"]:
        file = root / name
        with ZipFile(file) as z:
            require(z.testzip() is None, name)
            result[name] = dict(entries=len(z.namelist()), bytes=file.stat().st_size, sha256=checksum(file))
    return result


def verify(root):
    deliveries = {}
    for item in SIZES:
        print("Checking", item, flush=True)
        deliveries[item] = material(root, item)
    editions = {}
    for file, name in (
        ("ORBITAL", "UHD"),
        ("ORBITAL-HD", "Master"),
        ("ORBITAL-9x16", "Portrait"),
        ("ORBITAL-Kamera-B", "Kamera"),
        ("CoreSlopper", "Master"),
        ("CoreSlopper-9x16", "Portrait"),
    ):
        print("Checking", file, flush=True)
        mix = root / (file + ".mp4")
        report = read(root / (file + ".qa.json"))
        data = deliveries[name]
        require(
            report["master"] == data["sha256"] and checksum(mix) == report["mix"] and report["ok"], file
        )
        require(
            not report["video"]["better_neighbors"] and report["video"]["compared"] == data["frames"], file
        )
        require(
            report["audio"]["offset_samples"] == 0
            and report["audio"]["decoded"] == 1152000
            and report["audio"]["cue_sha256"] == checksum(HOME / "projects/orbital/audio/song.wav"),
            file,
        )
        record = timestamps(mix, data["size"], data["frames"], data["fps"])
        if file.startswith("ORBITAL"):
            require(video_hash(mix) == video_hash(root / name / "orbital.mp4"), "changed pictures " + file)
        editions[file] = dict(
            **record,
            sha256=report["mix"],
            min_frame_correlation=report["video"]["minimum_correlation"],
            offset_samples=report["audio"]["offset_samples"],
            audio_samples=report["audio"]["decoded"],
        )
    print("Checking PQ, EXR and archives", flush=True)
    editions["ORBITAL-HDR"] = check_hdr(root)
    return dict(
        ok=True,
        version=1,
        masters=deliveries,
        films=editions,
        linear=check_exr(root / "Kontakt.exr"),
        archives=check_package(root),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    path = args.folder.resolve()
    data = verify(path)
    write_json(path / "Pruefung.json", data)
    print(json.dumps({"ok": True, "films": len(data["films"]), "masters": len(data["masters"])}))
