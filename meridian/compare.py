"""Local synchronized stage, proxy and delivery review for an unmodified staged edit."""

import json
import os
import tempfile
import wave
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote

import numpy as np
from pydantic import Field

from .guides import require
from .io import PACKAGE, checksum, dumps, local, log, read, write
from .rhythm import pcm
from .spec import Name, Record

Label = Annotated[str, Field(min_length=1, max_length=96)]
Folder = Annotated[str, Field(min_length=1, max_length=512)]


class Track(Record):
    reference: Folder
    mask: Folder | None = None
    anchors: Folder | None = None


class Comparison(Record):
    version: Literal[1]
    stage: Folder
    film: Folder | None = None
    views: dict[Literal["16x9", "9x16"], Track] = Field(min_length=1, max_length=2)
    marks: dict[Name, Label] = Field(default_factory=dict, max_length=512)
    links: dict[Label, Folder] = Field(default_factory=dict, max_length=24)


def pcm_peaks(path, columns=720):
    """Fixed time bins for the offline edit strip. Read PCM in bounded pieces."""
    peaks = np.zeros(columns, dtype=np.float64)
    with wave.open(str(path), "rb") as sound:
        n = sound.getnframes()
        while sound.tell() < n:
            first = sound.tell()
            amps = np.abs(pcm(sound, min(65536, n - first))).max(axis=1)
            bins = np.arange(first, first + len(amps), dtype="i8") * columns // n
            np.maximum.at(peaks, bins, amps)
    return (peaks / max(1e-8, peaks.max()) * 255).round().astype("u1").tolist()


def document(source):
    require(source.stat().st_size <= 96 * 1024**2, "oversize review input")
    doc = json.loads(source.read_text("utf-8-sig"))
    require(doc["version"] == 1, f"unsupported {source.name}")
    return doc


def soundtrack(stage):
    """Both an authored score and a plain storyboard can have a PCM track."""
    score = (stage.get("music") or {}).get("audio_sha256")
    plain = stage.get("audio_sha256")
    require(not (score and plain), "ambiguous soundtrack in stage")
    return ("music.wav", score) if score else ("audio.wav", plain)


def align(stage, production):
    """Do not put a loop, reordered cut, insert, or a differently timed take on top of motion vectors."""
    worlds = {key: info["source"] for key, info in stage["sets"].items()}
    pointers = dict.fromkeys(worlds, 0)
    timeline = []
    order = []
    for idx, shot in enumerate(stage["shots"], 1):
        a, b = shot["film"]
        first, stop = shot["local"]
        world = shot["world"]
        require(
            world in worlds
            and a == len(timeline)
            and a < b
            and first == pointers[world]
            and stop - first == b - a,
            "non-contiguous stage",
        )
        pointers[world] = stop
        timeline.extend((f"shot-{idx:03}", world, shot["shot"], tick) for tick in range(first, stop))
        order.append((world, shot["shot"], first, stop - first))
    require(len(timeline) == stage["frames"], "length mismatch")
    if production:
        edit = production["edit"]
        cuts = [(s["world"], s["original"], s["offset"], s["frames"]) for s in edit["shots"]]
        require(
            production["worlds"] == worlds
            and cuts == order
            and edit["length"] == len(timeline)
            and edit["fps"] == stage["fps"],
            "production and stage differ",
        )
        require(production["audio"] == soundtrack(stage)[1], "soundtrack changed")
    return worlds, timeline


class Review:
    def __init__(self, path, out):
        self.base = path.parent
        self.out = out
        self.references = {}
        self.doc = Comparison.model_validate(read(path))
        self.stage_dir = local(self.base, self.doc.stage)
        self.stage = document(local(self.stage_dir, "stage.json"))
        self.film = None
        if self.doc.film:
            self.dest = local(self.base, self.doc.film)
            self.film = document(local(self.dest, "production.json"))
        self.worlds, self.shots = align(self.stage, self.film)

    def url(self, path, sha=None):
        require(path.is_relative_to(self.base) and path.is_file(), f"missing review media {path.name}")
        require(
            path.suffix.lower()
            in {".mp4", ".wav", ".jpg", ".png", ".html", ".json", ".yaml", ".md", ".zip"},
            "unsupported local review link",
        )
        if sha is not None:
            require(sha == checksum(path), f"changed review media {path.name}")
        return quote(Path(os.path.relpath(path, self.out.parent)).as_posix(), safe="/-._~")

    def track(self, name, spec):
        folder = local(self.base, spec.reference)
        src = local(folder, "reference.json")
        data = document(src)
        sha = checksum(src)
        self.references[name] = (src, sha)
        is_edit = "worlds" in data
        scene_ok = (
            data["worlds"] == self.worlds
            if is_edit
            else (len(self.worlds) == 1 and data["scene"] in self.worlds.values())
        )
        require(
            scene_ok
            and data["portrait"] == (name == "9x16")
            and data["fps"] == self.stage["fps"]
            and data["frames"] == len(self.shots)
            and len(data["samples"]) == len(self.shots),
            "wrong scene, length or orientation",
        )
        videos = {}
        if self.film:
            edit = self.film["edit"]["id"]
            rel = edit + "-" + name + ".mp4" if self.film["audio"] else name + "/" + edit + ".mp4"
            require(rel in self.film["films"], f"missing {name} film")
            videos["film"] = self.url(local(self.dest, rel), self.film["files"][rel])
        for kind in ["proxy", "depth", "flow"] if data["guides"] else ["proxy"]:
            key = kind + ".mp4"
            videos[kind] = self.url(local(folder, key), data["files"][key])
        links = {"Kameradaten": self.url(src)}
        if spec.mask:
            masks = local(self.base, spec.mask)
            png = document(local(masks, "mask.json"))
            require(
                png["reference_sha256"] == sha and len(png["samples"]) == len(self.shots), "mask mismatch"
            )
            videos["mask"] = self.url(local(masks, png["preview"]), png["preview_sha256"])
            links["Maske"] = self.url(local(masks, "mask.json"))
        stills = {}
        if spec.anchors:
            root = local(self.base, spec.anchors)
            keys = document(local(root, "anchors.json"))
            require(keys["reference_sha256"] == sha, "keyframe mismatch")
            links["Einzelbilder"] = self.url(local(root, "anchors.json"))
            for entry in keys["samples"]:
                i = entry["frame"]
                require(
                    0 <= i < len(self.shots) and self.shots[i][0 if is_edit else 2] == entry["shot"],
                    "anchor order",
                )
                stills[i] = self.url(local(root, entry["file"]), entry["sha256"])
        cameras = []
        for i, row in enumerate(data["samples"]):
            source = (row["shot"], row.get("world"), row.get("source_shot"), row.get("source_frame"))
            correct = source == self.shots[i] if is_edit else row["shot"] == self.shots[i][2]
            require(row["frame"] == i and correct, "incomplete or misaligned preview")
            cam = row["camera"]
            cameras.append([round(cam["focus_m"], 3), round(cam["vertical_fov_deg"], 2)])
            if "image" in row and i not in stills:
                key = row["image"]
                stills[i] = self.url(local(folder, key), data["files"][key])
        for shot in self.stage["shots"]:
            a, b = shot["film"]
            require(a in stills and b - 1 in stills, "missing endpoints")
        return dict(
            videos=videos,
            images=stills,
            cameras=cameras,
            links=links,
            objects=len(data["objects"]),
            size=data["size"],
        )

    def payload(self):
        song = self.stage.get("music") or {}
        frames = self.stage["frames"]
        audio = None
        waveform = []
        track, fingerprint = soundtrack(self.stage)
        if fingerprint:
            sound = local(self.stage_dir, track)
            audio = self.url(sound, fingerprint)
            waveform = pcm_peaks(sound)
        markers = song.get("marks", {})
        require(self.doc.marks.keys() <= markers.keys(), "unknown music marker")
        cues = [
            dict(name=self.doc.marks.get(k, k), frame=x["frame"], beat=x["beat"])
            for k, x in sorted(markers.items(), key=lambda p: p[1]["frame"])
            if x["frame"] < frames
        ]
        shots = [
            dict(
                id=s["shot"],
                label=s.get("label") or s["shot"],
                note=s["note"],
                first=s["film"][0],
                last=s["film"][1] - 1,
                target=s["target"],
            )
            for s in self.stage["shots"]
        ]
        links = {k: self.url(local(self.base, v)) for k, v in self.doc.links.items()}
        return dict(
            title=self.stage["title"],
            fps=self.stage["fps"],
            frames=frames,
            views={name: self.track(name, spec) for name, spec in self.doc.views.items()},
            shots=shots,
            marks=cues,
            links=links,
            bpm=song.get("bpm"),
            audio=audio if not self.film else None,
            hasAudio=bool(audio),
            waveform=waveform,
        )


def page(payload):
    ui = PACKAGE / "viewer"
    data = dumps(payload).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return (
        (ui / "compare.html")
        .read_text("utf8")
        .replace("/*CSS*/", (ui / "compare.css").read_text("utf8"))
        .replace(
            "/*JS*/",
            (ui / "compare.measure.js").read_text("utf8") + "\n" + (ui / "compare.js").read_text("utf8"),
        )
        .replace("/*DATA*/", data)
    )


def compare(path, out, *, measure=False):
    out = Path(out).resolve()
    require(out.suffix.lower() == ".html" and not out.exists(), "use a new HTML destination")
    review = Review(Path(path).resolve(), out)
    payload = review.payload()
    report = dict(
        ok=True,
        viewer=out,
        formats=list(payload["views"]),
        frames=payload["frames"],
        markers=len(payload["marks"]),
        shots=len(payload["shots"]),
    )
    if not measure:
        write(out, page(payload))
        return report

    from .measure import measures

    folder = out.with_suffix(".Messung")
    require(not folder.exists(), "use a new measurement destination")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".compare-") as work:
        tmp = Path(work)
        for name, view in payload["views"].items():
            src, sha = review.references[name]
            log(f"{name} · checking guide pixels and building depth scale")
            values = measures(src, sha, tmp / "data" / name)
            prefix = quote(folder.name, safe="-._~") + "/" + name + "/"
            view["measure"] = dict(**values, prefix=prefix)
            view["videos"]["depth"] = prefix + "depth.mp4"
            view["videos"]["flow"] = prefix + "flow.mp4"
        write(tmp / "review.html", page(payload))
        require(not out.exists() and not folder.exists(), "measurement destination now exists")
        (tmp / "data").rename(folder)
        try:
            (tmp / "review.html").rename(out)
        except OSError:
            folder.rename(tmp / "data")
            raise
    return dict(**report, measurements=folder)
