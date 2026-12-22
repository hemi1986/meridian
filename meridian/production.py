"""Deterministic multi-set edits. Frames belong to their worlds, cut positions to the film."""

import bisect
import tempfile
import wave
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from .coverage import coverage
from .delivery import RenderJob, review_frames
from .handoff import handoff
from .io import checksum, digest, local, log, read, revision, safe_name, write, write_json
from .project import Project
from .quality import photometry, spatial
from .screen import Programme, describe, page_html
from .sound import mix
from .spec import RENDER_ROLES, Name, Record


class Set(Record):
    project: str = Field(min_length=1)
    coverage: str | None = None


class Cut(Record):
    world: Name
    shot: Name
    label: str | None = Field(default=None, min_length=1, max_length=80)
    note: str | None = Field(default=None, min_length=3, max_length=600)


class Production(Record):
    version: Literal[1]
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,47}$")
    title: str = Field(min_length=1, max_length=120)
    sets: dict[Name, Set] = Field(min_length=1, max_length=128)
    edit: list[Cut] = Field(default_factory=list, max_length=999)
    audio: str | None = None
    credit: str | None = Field(default=None, max_length=1600)
    portrait: bool = False
    coreslopper: bool = True

    @model_validator(mode="after")
    def check_worlds(self):
        safe_name(self.id)
        for key in self.sets:
            safe_name(key)
        if self.edit and set(self.sets) != {s.world for s in self.edit}:
            raise ValueError("the edit must use the declared sets and no others")
        if not self.edit and len(self.sets) != 1:
            raise ValueError("list the shot order in edit when intercutting worlds")
        return self


@dataclass(frozen=True)
class Segment:
    id: str
    world: str
    original: str
    offset: int
    frames: int
    label: str
    note: str
    layer: None = None


@dataclass(frozen=True)
class Film:
    id: str
    title: str
    fps: int
    shots: list[Segment]
    length: int


class Edit:
    """Map new shot IDs and absolute time back to whole source shots. Never retime by accident."""

    def __init__(self, config, projects, cache):
        self.cache = cache
        self.projects = projects
        self.rig = self
        self.spans = {}
        self.starts = []
        self.by_id = {}
        reference = next(iter(projects.values()))
        fps = reference.scene.fps
        if any(p.scene.fps != fps for p in projects.values()):
            raise ValueError("all worlds in an edit need the same frame rate")
        alias = next(iter(projects))
        order = config.edit or [Cut(world=alias, shot=k) for k in reference.rig.spans]
        if len(order) > 999:
            raise ValueError("the edit supports shot-001 through shot-999")
        shots = []
        cursor = 0
        for idx, take in enumerate(order):
            name = f"shot-{idx + 1:03}"
            p = projects[take.world]
            if take.shot not in p.rig.spans:
                raise ValueError(f"{take.world}: unknown source shot {take.shot}")
            shot = next(s for s in p.scene.shots if s.id == take.shot)
            if shot.layer is not None:
                raise ValueError("use publish for mixed CoreSlopper layers")
            if config.portrait and shot.portrait is None:
                raise ValueError(f"{take.world}/{take.shot} needs a portrait lens")
            start, stop = p.rig.spans[shot.id]
            cut = Segment(
                name,
                take.world,
                shot.id,
                start,
                stop - start,
                take.label or shot.id,
                take.note or shot.note,
            )
            self.spans[name] = (cursor, cursor + cut.frames)
            self.starts.append(cursor)
            self.by_id[name] = cut
            shots.append(cut)
            cursor += cut.frames
        self.scene = Film(config.id, config.title, fps, shots, cursor)
        self.refs = {}
        for p in projects.values():
            for record in p.refs.values():
                if record["role"] in RENDER_ROLES:
                    self.refs.setdefault(digest(record), record)
        originals = [(s.original, s.offset, s.frames) for s in shots]
        complete = [(key, a, b - a) for key, (a, b) in reference.rig.spans.items()]
        self.params = reference.rig.params
        self.berths = reference.rig.berths if len(projects) == 1 and originals == complete else {}
        self.identity = digest(asdict(self.scene), {k: p.identity for k, p in projects.items()})

    def shot(self, i):
        if not 0 <= i < self.scene.length:
            raise ValueError("frame outside the cut")
        return self.scene.shots[bisect.bisect_right(self.starts, i) - 1].id

    def locate(self, i):
        cut = self.by_id[self.shot(i)]
        return cut.world, cut.offset + (i - self.spans[cut.id][0])

    def camera(self, i, port):
        world, k = self.locate(i)
        return self.projects[world].rig.camera(k, port)

    @property
    def geometry(self):
        return digest({k: p.geometry for k, p in self.projects.items()})

    def render_job(self, profile):
        return SequenceJob(self, profile)


class SequenceJob(RenderJob):
    """Reuse the original sample caches even if the global edit positions change."""

    def __init__(self, edit, profile):
        self.p = edit
        self.profile = profile
        self.fps = edit.scene.fps
        self.sources = {k: RenderJob(p, profile) for k, p in edit.projects.items()}
        self.keys = {s.id: self.sources[s.world].keys[s.original] for s in edit.scene.shots}
        self.key = digest("edit-v1", self.keys)
        self.delivery = edit.cache / "renders" / self.key
        self.receipts = {}

    def file(self, i):
        world, k = self.p.locate(i)
        return self.sources[world].file(k)

    def render(self, ids, force=False):
        selected = {world: set() for world in self.sources}
        for frame in ids:
            world, local_frame = self.p.locate(frame)
            selected[world].add(local_frame)
        summary = {}
        for key, source in self.sources.items():
            ordered = sorted(selected[key])
            if not ordered:
                continue
            log(f"{key} · {len(ordered)} unique source frames")
            summary[key] = source.render(ordered, force)
        return summary


def _audio(path, scene):
    try:
        with wave.open(str(path), "rb") as wav:
            samples = wav.getnframes()
            rate = wav.getframerate()
            if (
                wav.getnchannels() not in (1, 2)
                or not 8000 <= rate <= 192000
                or wav.getsampwidth() not in (2, 3, 4)
            ):
                raise ValueError("use mono or stereo 16/24/32-bit PCM at 8 to 192 kHz")
            if abs(samples * scene.fps - scene.length * rate) > scene.fps:
                raise ValueError(f"audio must cover {scene.length} frames at {scene.fps} fps")
            wav.setpos(samples - 1)
            if len(wav.readframes(1)) != wav.getsampwidth() * wav.getnchannels():
                raise ValueError("truncated WAV")
    except (wave.Error, EOFError) as err:
        raise ValueError("use an uncompressed PCM WAV") from err
    return checksum(path)


def _resume(out, key):
    if not out.is_dir() or not (out / "production.json").is_file():
        raise ValueError("use a new output directory")
    record = read(local(out, "production.json"))
    if record.get("key") != key or not record.get("files"):
        raise ValueError("a different production exists here, choose a new output")
    for rel, sha in record["files"].items():
        if checksum(local(out, rel)) != sha:
            raise ValueError(f"preserving modified production file {rel}")
    return dict(
        directory=out,
        complete=True,
        reused=True,
        key=key,
        films=record["films"],
        player=out / "Studio.html",
        manifest=out / "production.json",
    )


def _films(folder, edit, config, track, profiles, checks, crf, strict):
    titles = []
    views = []
    files = []
    jobs = {}
    links = {}
    for s in edit.scene.shots:
        titles.append(s.label)
    for name, preset in profiles.items():
        dest = folder / name
        job = edit.render_job(preset)
        ids = range(edit.scene.length)
        stats = job.render(ids)
        jobs[name] = stats
        qc = photometry(job, ids)
        if not qc["ok"] or (strict and qc["warnings"]):
            return dict(ok=False, stage="review", format=name, report=qc)
        write_json(dest / "qa.json", dict(photometry=qc, worlds=checks[name]))
        job.sheets(review_frames(edit), dest / "review.jpg")
        exported = job.export(dest, crf)
        for field in ("master", "hdr"):
            if field not in exported:
                continue
            video = exported[field]
            if track:
                mixed = folder / (config.id + "-" + name + ("-hdr" if field == "hdr" else "") + ".mp4")
                mix(video, track, mixed, config.title, config.credit)
                video = mixed
            rel = video.relative_to(folder).as_posix()
            files.append(rel)
            if field == "hdr":
                links["HDR " + name] = rel
            else:
                views.append(dict(label="9:16" if preset.portrait else "16:9", file=rel, delivery=name))
        links["Prüfung " + name] = f"{name}/qa.json"
        links["Übersicht " + name] = f"{name}/review.jpg"
    if config.coreslopper:
        handoff(
            edit,
            folder / "16x9",
            folder / "CoreSlopper",
            folder / "9x16" if config.portrait else None,
            track,
        )
        links["Schnittprojekt"] = "CoreSlopper/handoff.json"
    if edit.refs or config.credit:
        credits = [
            {name: r.get(name) for name in ("id", "title", "role", "rights", "credit", "sha256")}
            for r in edit.refs.values()
        ]
        write_json(folder / "credits.json", dict(version=1, credit=config.credit, assets=credits))
        links["Quellen"] = "credits.json"
    program = Programme(
        project=".",
        delivery="16x9",
        title=config.title,
        label=config.id.upper(),
        shots=titles,
        formats=views,
        links=links,
        note=config.credit or "",
    )
    page = describe(program, edit, folder)
    write(folder / "Studio.html", page_html(dict(films=[page], links={})))
    return dict(ok=True, films=files, renders=jobs)


def produce(path, out, profile, crf=15, *, cache=None, plan_only=False, strict=False):
    """Resolve all worlds before acquisition. A completed directory only appears after verification."""
    path = Path(path).resolve()
    root = path.parent
    config = Production.model_validate(read(path))
    if not 0 <= crf <= 30:
        raise ValueError("use a CRF between 0 and 30")
    if profile.portrait:
        raise ValueError("use portrait: true in the recipe for a second canvas")
    if not plan_only and not out:
        raise ValueError("provide --out or use --plan-only")
    out = Path(out).resolve() if out else None
    home = Path(cache).resolve() if cache else local(root, ".meridian")
    if not plan_only and home.is_relative_to(out):
        raise ValueError("keep the cache outside the delivery directory")
    if not plan_only:
        out.parent.mkdir(parents=True, exist_ok=True)
    profiles = {"16x9": profile}
    if config.portrait:
        profiles["9x16"] = replace(profile, portrait=True, hdr=False)
    track = local(root, config.audio) if config.audio else None
    with tempfile.TemporaryDirectory(prefix=".produce-", dir=None if plan_only else out.parent) as tmp:
        tmp = Path(tmp).resolve()
        target = tmp / "result"
        projects = {}
        decisions = {}
        for name, setting in config.sets.items():
            src = local(root, setting.project)
            src_root = (
                src.parent.parent
                if src.is_file() and src.parent.name == "studio"
                else (src.parent if src.is_file() else src)
            )
            store = Path(cache).resolve() if cache else local(src_root, ".meridian")
            if not plan_only and store.is_relative_to(out):
                raise ValueError("a set cannot be contained in the output directory")
            if setting.coverage:
                plan = coverage(src, local(root, setting.coverage), tmp / name / "set", store)
                if not plan["ok"]:
                    return dict(stage="coverage", world=name, **plan)
                src = plan["folder"]
                decisions[name] = read(src / "coverage.json")
            projects[name] = Project(src, store)
        edit = Edit(config, projects, home)
        if track and track.suffix.lower() != ".wav":
            raise ValueError("a production audio track must be a PCM .wav file")
        audio_hash = _audio(track, edit.scene) if track else None
        keys = {name: edit.render_job(opt).key for name, opt in profiles.items()}
        from imageio_ffmpeg import get_ffmpeg_version

        from .handoff import INTEGRATION

        # Exporter revisions should refresh the cut without invalidating geometry or frames.
        tools = revision(
            "delivery.py",
            "handoff.py",
            "coreslopper.py",
            "sound.py",
            "quality.py",
            "production.py",
            "screen.py",
            "viewer/screen.html",
            "viewer/screen.css",
            "viewer/screen.js",
        )
        kit = (
            [
                (item.relative_to(INTEGRATION).as_posix(), checksum(item))
                for item in sorted(INTEGRATION.rglob("*"))
                if item.is_file() and item.suffix in (".tsx", ".ts", ".yaml")
            ]
            if config.coreslopper
            else []
        )
        key = digest(
            "production-1",
            config,
            keys,
            crf,
            edit.identity,
            audio_hash,
            strict,
            tools,
            kit,
            get_ffmpeg_version(),
        )
        if not plan_only and out.exists():
            return _resume(out, key)
        checks = {}
        for fmt, opts in profiles.items():
            checks[fmt] = {}
            for world, p in projects.items():
                qc = spatial(p, opts.portrait)
                if not qc["ok"] or (strict and qc["warnings"]):
                    return dict(ok=False, stage="check", format=fmt, world=world, report=qc)
                checks[fmt][world] = qc
        summary = dict(
            version=1,
            key=key,
            source=edit.identity,
            geometry=edit.geometry,
            edit=asdict(edit.scene),
            profiles={k: asdict(v) for k, v in profiles.items()},
            crf=crf,
            worlds={k: p.identity for k, p in projects.items()},
            audio=audio_hash,
            coreslopper=config.coreslopper,
        )
        if plan_only:
            return dict(plan=summary, checks=checks, complete=False)
        for name, report in decisions.items():
            write_json(target / "cameras" / (name + ".json"), report)
        data = _films(target, edit, config, track, profiles, checks, crf, strict)
        if not data["ok"]:
            return data
        files = {
            file.relative_to(target).as_posix(): checksum(file)
            for file in sorted(target.rglob("*"))
            if file.is_file()
        }
        write_json(target / "production.json", dict(**summary, films=data["films"], files=files))
        if out.exists():
            raise ValueError("another production appeared in the output directory")
        target.rename(out)
    return dict(
        directory=out,
        complete=True,
        reused=False,
        key=key,
        player=out / "Studio.html",
        manifest=out / "production.json",
        films=data["films"],
        renders=data["renders"],
    )
