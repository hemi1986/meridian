"""Write a self-contained review UI. Films and downloadable files stay next to it."""

import base64
import re
import subprocess
from urllib.parse import quote

import imageio_ffmpeg as ff
from pydantic import Field

from .delivery import measure
from .io import PACKAGE, checksum, dumps, local, read, write
from .project import Project
from .spec import Record


class Format(Record):
    label: str
    file: str
    delivery: str | None = None
    project: str | None = None
    notes: list[str] = Field(default_factory=list)


class Programme(Record):
    project: str
    delivery: str
    label: str
    title: str
    note: str = ""
    shots: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    covers: list[int] = Field(default_factory=list)
    vehicles: dict[str, str] = Field(default_factory=dict)
    formats: list[Format] = Field(min_length=1, max_length=8)
    links: dict[str, str] = Field(default_factory=dict)


class ListOfFilms(Record):
    version: int = Field(ge=1, le=1)
    films: list[Programme] = Field(min_length=1, max_length=50)
    links: dict[str, str] = Field(default_factory=dict)


def url(root, rel):
    path = local(root, rel)
    if not path.is_file():
        raise ValueError(f"missing review file {path.name}")
    return quote(path.relative_to(root).as_posix(), safe="/-._")


def first_timestamp(path):
    """First presented picture, even in a fragmented MP4 with decoder delay."""
    cmd = [
        ff.get_ffmpeg_exe(),
        "-nostdin",
        "-hide_banner",
        "-copyts",
        "-i",
        str(path),
        "-an",
        "-vf",
        "showinfo",
        "-frames:v",
        "2",
        "-f",
        "null",
        "-",
    ]
    log = subprocess.run(
        cmd, capture_output=True, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ).stderr.decode("utf-8", "replace")
    first = re.search(r"pts_time:\s*([-.\de+]+)", log)
    if first is None:
        raise ValueError(f"no presentation timestamps in {path.name}")
    return max(0.0, float(first[1]))


def thumbnail(path, frame, fps, width=352):
    cmd = [
        ff.get_ffmpeg_exe(),
        "-nostdin",
        "-v",
        "error",
        "-ss",
        str(frame / fps),
        "-i",
        str(path),
        "-an",
        "-frames:v",
        "1",
        "-vf",
        f"scale={width}:-2:flags=lanczos",
        "-q:v",
        "2",
        "-f",
        "image2pipe",
        "-c:v",
        "mjpeg",
        "-",
    ]
    out = subprocess.check_output(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not out.startswith(b"\xff\xd8"):
        raise ValueError(f"missing frame {frame}")
    return "data:image/jpeg;base64," + base64.b64encode(out).decode("ascii")


def inspect_delivery(folder, p):
    doc = read(local(folder, "manifest.json"))
    source = local(folder, doc["master"])
    if (
        doc["source"] != p.identity
        or doc["frames"] != p.scene.length
        or doc["fps"] != p.scene.fps
        or checksum(source) != doc["sha256"]
    ):
        raise ValueError(f"stale master or scene {source.name}")
    return doc


def describe(film, p, root, spec_dir=None):
    """Keep clip files, thumbnails, notes and lens telemetry tied to the selected take."""
    fps, frames = p.scene.fps, p.scene.length
    views, cuts, optics, previews, checked = [], [], {}, {}, {}
    projects = {film.project: p}
    for seq in (film.covers, film.shots, film.notes):
        if seq and len(seq) != len(p.scene.shots):
            raise ValueError(f"expected {len(p.scene.shots)} items per list for {film.label}")
    for j, s in enumerate(p.scene.shots):
        a, b = p.rig.spans[s.id]
        idx = film.covers[j] if film.covers else (a + b - 1) // 2
        if not a <= idx < b:
            raise ValueError(f"cover for {s.id} must be in [{a},{b})")
        cuts.append(
            dict(
                name=s.id,
                title=film.shots[j] if film.shots else s.id,
                note=film.notes[j] if film.notes else s.note,
                a=a,
                b=b,
                cover=idx,
            )
        )
    for fmt in film.formats:
        folder = local(root, fmt.delivery or film.delivery)
        ref = fmt.project or film.project
        if ref not in projects:
            variant = Project(spec_dir / ref)
            if (
                variant.rig.spans != p.rig.spans
                or variant.scene.model_dump(exclude={"shots"}) != p.scene.model_dump(exclude={"shots"})
                or variant.refs != p.refs
            ):
                raise ValueError("a camera variant must preserve the world, actors and cut times")
            projects[ref] = variant
        shotlist = projects[ref]
        if fmt.notes and len(fmt.notes) != len(cuts):
            raise ValueError("provide a note for each camera shot")
        if folder not in checked:
            doc = inspect_delivery(folder, shotlist)
            clips = []
            for cut in cuts:
                clip = doc["clips"][cut["name"]]
                if clip["range"] != [cut["a"], cut["b"]]:
                    raise ValueError(f"cut mismatch {cut['name']}")
                plate = local(folder, clip["file"])
                if checksum(plate) != clip["sha256"]:
                    raise ValueError(f"clip checksum failed {plate.name}")
                clips.append(url(root, plate.relative_to(root)))
            checked[folder] = (doc, clips)
        desc, clips = checked[folder]
        if desc["source"] != shotlist.identity:
            raise ValueError("delivery does not match the selected camera variant")
        src = url(root, fmt.file)
        info = measure(local(root, fmt.file))
        if (
            info["frames"] != frames
            or abs(info["fps"] - fps) > 0.01
            or [info["width"], info["height"]] != desc["size"]
            or info["codec"] != "h264"
        ):
            raise ValueError(f"format or duration mismatch {fmt.file}")
        port = desc["settings"]["portrait"]
        track = shotlist.identity[:16] + ("-v" if port else "-h")
        if track not in optics:
            keys = []
            for f in range(frames):
                cam = shotlist.rig.camera(f, port)
                keys.append([round(cam.fov, 1), round(cam.focus, 3), round(cam.aperture * 2000, 2)])
            optics[track] = keys
            previews[track] = [
                thumbnail(local(folder, desc["master"]), cut["cover"], fps, 176 if port else 352)
                for cut in cuts
            ]
        views.append(
            dict(
                src=src,
                start=first_timestamp(local(root, fmt.file)),
                label=fmt.label,
                size=desc["size"],
                audio=bool(info["audio"]),
                portrait=port,
                samples=desc["settings"]["samples"],
                rays=desc["settings"]["rays"],
                gi=desc["settings"]["gi"],
                key=desc["key"][:12],
                track=track,
                clips=clips,
                notes=fmt.notes,
            )
        )
    docks = []
    for k, obj in p.rig.berths.items():
        name = p.rig.params[k]["code"]
        values = []
        for i in range(frames):
            state = obj.state(i)
            values.append([state["phase"], round(state["gap_m"], 4), round(state["capture"] * 100)])
        docks.append(
            dict(
                code=name,
                name=film.vehicles.get(k, k),
                values=values,
                contact=obj.m.contact,
                locked=obj.m.locked,
            )
        )
    return dict(
        id=p.scene.id,
        label=film.label,
        title=film.title,
        note=film.note,
        shots=cuts,
        fps=fps,
        frames=frames,
        docks=docks,
        formats=views,
        optics=optics,
        previews=previews,
        links={k: url(root, v) for k, v in film.links.items()},
    )


def screen(spec, out):
    config = ListOfFilms.model_validate(read(spec))
    root = out.resolve().parent
    if out.suffix.lower() != ".html":
        raise ValueError("review UI expects an .html path")
    page = dict(
        films=[describe(f, Project(spec.parent / f.project), root, spec.parent) for f in config.films],
        links={k: url(root, v) for k, v in config.links.items()},
    )
    write(out, page_html(page))
    return dict(file=out.resolve(), films=[f["id"] for f in page["films"]], bytes=out.stat().st_size)


def page_html(page):
    src = PACKAGE / "viewer"
    doc = (src / "screen.html").read_text("utf-8")
    data = dumps(page).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return (
        doc.replace("/*CSS*/", (src / "screen.css").read_text("utf-8"))
        .replace("/*JS*/", (src / "screen.js").read_text("utf-8"))
        .replace("/*DATA*/", data)
    )
