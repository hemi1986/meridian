"""Make a self-contained CoreSlopper cut in a new directory, without changing user workspaces."""

import datetime
import math
import re
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from .coreslopper import Board, board_for, conform, stage
from .delivery import atomic_copy
from .io import HOME, checksum, local, read, write_json, write_yaml
from .spec import RENDER_ROLES

INTEGRATION = HOME / "integrations/coreslopper"


def audio_map(p, project, track):
    fps = p.scene.fps
    duration = p.scene.length / fps
    sr = 48000
    energy = np.zeros(math.ceil(duration * 10))
    if track:
        # Keep the new edit exactly as long as the composed footage.
        audio = Path(track).resolve()
        sr, samples = wavfile.read(audio)
        if (
            samples.dtype.kind != "i"
            or samples.dtype.itemsize not in (2, 4)
            or samples.ndim > 2
            or samples.ndim == 2
            and samples.shape[1] > 2
        ):
            raise ValueError("use a 16-bit, 24-bit or 32-bit mono or stereo PCM WAV")
        if not 8000 <= sr <= 192000 or abs(len(samples) - duration * sr) > 1:
            raise ValueError("audio must cover the exact assembled timeline at 8 to 192 kHz")
        hop = round(sr / 10)
        values = samples.astype(np.float32).reshape(len(samples), -1)
        power = np.mean(values**2, axis=1)
        starts = np.arange(0, len(samples), hop)
        energy = np.sqrt(np.add.reduceat(power, starts) / np.minimum(hop, len(samples) - starts))
        energy = energy / max(1.0, energy.max())
        atomic_copy(audio, project / "audio/song.wav")
    sections = [
        dict(
            id="camera-" + shot.id[-3:],
            label=shot.note,
            start=p.rig.spans[shot.id][0] / fps,
            end=p.rig.spans[shot.id][1] / fps,
            confidence=1,
            sources=["camera"],
        )
        for shot in p.scene.shots
    ]
    return dict(
        version=1,
        audio=dict(path="audio/song.wav", duration=duration, sampleRate=sr),
        sections=sections,
        beats=[],
        lines=[],
        downbeats=[],
        energy=dict(fps=sr / round(sr / 10), hop=round(sr / 10), values=energy.round(5).tolist()),
    )


def handoff(p, folder, output, vertical=None, track=None):
    """Export a new, linear camera edit. Use stage() for existing projects with their own edit."""
    output = Path(output).expanduser().resolve()
    slug = p.scene.id
    if output.exists():
        raise ValueError("handoff requires a new output directory")
    if not re.fullmatch("[a-z0-9][a-z0-9-]*", slug):
        raise ValueError("use a lowercase scene ID with hyphens for CoreSlopper")
    if any(s.layer is not None for s in p.scene.shots):
        raise ValueError("use publish for an edit with mixed layers")
    if not all(re.fullmatch(r"shot-\d{3}", s.id) for s in p.scene.shots):
        raise ValueError("the CoreSlopper schema requires shot-001 style shot IDs")
    output.parent.mkdir(exist_ok=True, parents=True)
    master = read(local(Path(folder), "manifest.json"))
    if master["settings"]["portrait"]:
        raise ValueError("the primary handoff needs a landscape master")
    w, h = master["size"]
    variants = []
    if vertical:
        alt = read(local(Path(vertical), "manifest.json"))
        if not alt["settings"]["portrait"] or alt["size"] != [h, w]:
            raise ValueError("supply the matching portrait delivery")
        variants.append(dict(aspect="9:16", width=h, height=w, fps=p.scene.fps))
    cfg = dict(
        version=1,
        slug=slug,
        title=p.scene.title,
        created=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        workflow={"version": "0.24.0"},
        # A local edit is not a request to release or generate Short cut-downs.
        distribution="internal",
        budget_usd=1,
        formats=dict(master=dict(aspect="16:9", width=w, height=h, fps=p.scene.fps), derivatives=variants),
        providers=dict(image="mock", video="mock", song="import"),
        models={},
    )
    board = board_for(p, plates=True, vertical=bool(vertical))
    for row in board["shots"]:
        section = "camera-" + row["id"][-3:]
        row["section"] = section
        for edge in ("start", "end"):
            row[edge] = dict(type="section", id=section, edge=edge)
    conform(board, "storyboard")
    with tempfile.TemporaryDirectory(prefix=".meridian-export-", dir=output.parent) as tmp:
        package = Path(tmp) / "handoff"
        project = package / "projects" / slug
        for file in sorted((INTEGRATION / "local/motion").glob("*.ts*")):
            atomic_copy(file, package / "local/motion" / file.name)
        if not (package / "local/motion/MeridianPlate.tsx").is_file():
            raise ValueError("MeridianPlate kit is missing")
        atomic_copy(INTEGRATION / "style.yaml", project / "style.yaml")
        write_yaml(project / "project.yaml", conform(cfg, "project"))
        write_yaml(project / "characters.yaml", dict(version=1, characters=[]))
        write_yaml(project / "storyboard.yaml", board)
        timing = audio_map(p, project, track)
        write_json(project / "timing.json", conform(timing, "timing"))
        Board(project).plan(p.scene, master["size"])
        stage(p, folder, project)
        if vertical:
            stage(p, vertical, project)
        # Include public attribution for production assets, never private files, prompts or studies.
        attribution = [
            {key: ref[key] for key in ("id", "role", "credit", "sha256", "rights")}
            for ref in p.refs.values()
            if ref["role"] in RENDER_ROLES
        ]
        if attribution:
            write_json(package / "credits.json", dict(version=1, title=p.scene.title, assets=attribution))
        files = {
            f.relative_to(package).as_posix(): checksum(f)
            for f in sorted(package.rglob("*"))
            if f.is_file()
        }
        write_json(package / "handoff.json", dict(version=1, scene=p.identity, files=files))
        package.rename(output)
    return dict(
        directory=output,
        project=output / "projects" / slug,
        kit=output / "local/motion",
        shots=len(board["shots"]),
        frames=p.scene.length,
        fps=p.scene.fps,
        portrait=bool(vertical),
        soundtrack=bool(track),
        note="Local workspace files. Merge registrations if local/motion is already in use.",
    )
