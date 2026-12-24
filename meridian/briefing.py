"""Turn a timed Markdown table and local photographic studies into a portable agent workspace.

The table carries prose, never executable instructions. Models, image search and the
interpretation of a subject remain outside the compiler.
"""

import datetime
import re
import shutil
import tempfile
from fractions import Fraction
from html import escape
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from PIL import Image, ImageOps
from pydantic import Field, model_validator

from .io import checksum, digest, local, read, safe_name, write, write_json, write_yaml
from .spec import RENDER_ROLES, Color, Frame, Name, Record, Reference, RefId
from .studies import IMAGE, probe

Hash = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
STAMP = r"(?:[0-9]{1,3}:)?[0-9]{1,6}(?:[.,][0-9]{1,6})?"
RANGE = re.compile(rf"({STAMP})\s*(?:s\s*)?[-–—]\s*({STAMP})\s*s?")

_CREDITS = re.compile(
    r"(?:bildnachweise?|bildquellen?|fotonachweise?|quellen(?: und lizenzen)?|literatur|"
    r"(?:photo|image|picture) (?:credits?|sources|attribution)|credits|sources(?: and licenses)?)"
    r"(?:\s*(?:[·(–—-]|und |& ).*)?\s*:?",
    re.I,
)


def story_lines(text):
    """Keep Markdown source positions intact while excluding credit sections from scene cues."""
    hidden = None
    for line in text.splitlines():
        heading = re.match(r"^ {0,3}(#{1,6})\s+(.+)$", line)
        if heading and (hidden is None or len(heading[1]) <= hidden):
            hidden = len(heading[1]) if _CREDITS.fullmatch(heading[2].rstrip(" #\t")) else None
        if not heading and not hidden and _CREDITS.fullmatch(line.strip(" *\t")):
            hidden = 7
        if hidden == 7 and re.match(r"^\s*\|\s*(?:sekunden|seconds|zeit|time)\b", line, re.I):
            hidden = None
        # A standalone Markdown attribution or image should never populate a set.
        citation = re.match(
            r"^\s*(?:[-*]\s*)?!?\[[^]]*\]\((?:https?://|[^)]*\.(?:png|jpe?g|webp)\))", line, re.I
        )
        yield "" if hidden or citation else line


class Beat(Record):
    frames: tuple[Frame, Frame]
    text: str = Field(min_length=3, max_length=600)
    line: int = Field(ge=1, strict=True)


class Photograph(Record):
    id: RefId
    file: str
    original: str
    sha256: Hash
    size: tuple[int, int]
    colors: list[Color] = Field(min_length=1, max_length=6)
    luma: tuple[float, float, float]
    highlights: Color


class Briefing(Record):
    version: Literal[1]
    id: Name
    title: str = Field(min_length=1, max_length=120)
    fps: int = Field(ge=1, le=120, strict=True)
    source_sha256: Hash
    shots: list[Beat] = Field(min_length=1, max_length=999)
    studies: list[Photograph] = Field(max_length=128)

    @model_validator(mode="after")
    def consistent(self):
        safe_name(self.id)
        start = 0
        for b in self.shots:
            i, j = b.frames
            if i != start or not 2 <= j - i <= 100000:
                raise ValueError(
                    f"line {b.line}: need consecutive shots of 2–100000 frames, starting at frame {start}"
                )
            start = j
        keys = set()
        for img in self.studies:
            if img.id in keys or img.id != "r" + img.sha256[:12]:
                raise ValueError(f"{img.id}: duplicate or incorrect study ID")
            keys.add(img.id)
            suffix = Path(img.file).suffix
            if suffix not in IMAGE or img.file != f"assets/references/{img.id}{suffix}":
                raise ValueError(f"{img.id}: invalid image path")
        return self

    def sync(self, fps, spans):
        if fps != self.fps or len(spans) != len(self.shots):
            raise ValueError(f"brief requires {len(self.shots)} shots at {self.fps} fps")
        for i, (beat, actual) in enumerate(zip(self.shots, spans, strict=True), 1):
            if tuple(actual) != beat.frames:
                raise ValueError(
                    f"shot {i}: expected [{beat.frames[0]}, {beat.frames[1]}) from line {beat.line}, got {tuple(actual)}"
                )

    def assignments(self, used, omitted):
        expected = {im.id: im.sha256 for im in self.studies}
        known = expected.keys() & used.keys()
        if omitted.keys() - expected.keys() or known & omitted.keys():
            raise ValueError("omit_studies must refer only to unused images in the brief")
        missing = expected.keys() - known - omitted.keys()
        if missing:
            raise ValueError(
                f"assign these studies to a shot or object, or explain in omit_studies: {sorted(missing)}"
            )
        for k in sorted(known):
            if used[k] != expected[k]:
                raise ValueError(f"{k}: different bytes from the brief")
        return dict(storyboard=self.source_sha256, assigned=sorted(known), omitted=omitted)


class Credit(Reference):
    """Optional photographic provenance by input filename. Imported for study only."""

    url: str | None = Field(None, pattern=r"^https?://[^\s]+$")

    @model_validator(mode="after")
    def photo(self):
        if self.role in RENDER_ROLES or self.rights != "study" or self.window:
            raise ValueError("brief only accepts still photographs for study")
        return self


def source_file(path):
    if path.stat().st_size > 2 * 1024**2:
        raise ValueError("storyboard exceeds 2 MiB")
    return path.read_text("utf-8-sig")


def parse(text, fps):
    """One two-column table. Round absolute boundaries once with rational arithmetic."""

    def seconds(token):
        mins, colon, part = token.partition(":")
        value = Fraction((part if colon else mins).replace(",", "."))
        if colon and value >= 60:
            raise ValueError(f"invalid minute timestamp {token}")
        return value + (int(mins) * 60 if colon else 0)

    def cells(line):
        line = line.strip()
        if not (line.startswith("|") and line.endswith("|")):
            return []
        return [s.strip().replace(r"\|", "|") for s in re.split(r"(?<!\\)\|", line[1:-1])]

    lines = list(story_lines(text))
    title = next((x.strip()[2:].strip() for x in lines if x.strip().startswith("# ")), "")
    rows = []
    stop = Fraction(0)
    active = False
    for line_no, line in enumerate(lines, 1):
        columns = cells(line)
        if not columns:
            active = False
            continue
        if not active:
            if len(columns) == 2 and all(re.fullmatch(r":?-{3,}:?", x) for x in columns):
                if rows or line_no == 1 or len(cells(lines[line_no - 2])) != 2:
                    raise ValueError("expected exactly one table with two columns and a header")
                active = True
            elif columns and RANGE.fullmatch(columns[0]):
                raise ValueError(f"line {line_no}: timed rows must belong to one table")
            continue
        valid = RANGE.fullmatch(columns[0]) if len(columns) == 2 else None
        if not valid:
            raise ValueError(f"line {line_no}: expected | start–end | description |")
        left, right = map(seconds, valid.groups())
        if left != stop or right <= left:
            raise ValueError(
                f"line {line_no}: shots need to be contiguous from 0 s, expected {float(stop):g} s"
            )
        frames = tuple(int(t * fps + Fraction(1, 2)) for t in (left, right))
        rows.append(Beat(frames=frames, text=columns[1], line=line_no))
        stop = right
    if not rows:
        raise ValueError(
            "no timed storyboard table. Use | seconds | picture |, | --- | --- | and | 0–2 | ... |"
        )
    return title, rows


def chart(path):
    """Robust sRGB appearance statistics of non-transparent pixels, not inferred reflectance."""
    with Image.open(path) as src:
        image = ImageOps.exif_transpose(src).convert("RGBA")
        image.thumbnail((512, 512), Image.Resampling.LANCZOS)
        rgba = np.asarray(image)
    pixels = rgba[rgba[:, :, 3] >= 192, :3]
    if not len(pixels):
        raise ValueError(f"{path.name}: no opaque reference pixels")
    luma = pixels @ np.array([0.2126, 0.7152, 0.0722])
    q = np.percentile(luma, [5, 50, 95])
    highlights = np.rint(np.median(pixels[luma >= np.percentile(luma, 99)], axis=0)).astype("u1")
    packed = Image.fromarray(pixels[None, :, :]).quantize(
        colors=6, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE
    )
    table = packed.getpalette()
    colors = [
        bytes(table[3 * k : 3 * k + 3]).hex()
        for n, k in sorted(packed.getcolors(), key=lambda x: (-x[0], x[1]))
        if n
    ]
    return dict(colors=colors, highlights=highlights.tobytes().hex(), luma=(q / 255).round(4).tolist())


def load_brief(path):
    path = Path(path).resolve()
    doc = Briefing.model_validate(read(path))
    script = local(path.parent, "Storyboard.md")
    if checksum(script) != doc.source_sha256 or parse(source_file(script), doc.fps)[1] != doc.shots:
        raise ValueError("storyboard has changed since brief")
    for image in doc.studies:
        if checksum(local(path.parent, image.file)) != image.sha256:
            raise ValueError(f"{image.original} has changed since brief")
    return doc


def page(doc, text):
    shots = "".join(
        f"<tr><th>{i:02}</th><td>{b.frames[0]:04} – {b.frames[1] - 1:04}</td><td>{escape(b.text)}</td></tr>"
        for i, b in enumerate(doc.shots, 1)
    )
    cards = []
    for im in doc.studies:
        chips = "".join(f'<i style="background:#{color}" title="#{color}"></i>' for color in im.colors)
        luma = " / ".join(f"{round(x * 100):02}%" for x in im.luma)
        cards.append(f"""<article><a href="{im.file}"><img src="{im.file}" alt="{escape(im.original)}" loading="lazy"></a>
        <div><h3>{escape(im.original)}</h3><span>{im.size[0]} × {im.size[1]} · {im.id}</span>
        <aside>{chips}<i style="background:#{im.highlights}" title="Lichter #{im.highlights}"></i></aside>
        <span>P05 / 50 / 95 &nbsp; {luma}</span></div></article>""")
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'">
    <title>{escape(doc.title)} · Meridian</title>
    <style>
    *{{box-sizing:border-box}}body{{margin:0 auto;max-width:1220px;padding:4vw;background:#12181e;color:#eef1f1;font:16px/1.53 system-ui}}
    header,th,b{{color:#f4ae6e}}header{{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;font:600 14px/1.6 monospace;letter-spacing:1px}}
    h1{{font-size:clamp(28px,4.2vw,56px);line-height:1.04;margin:36px 0}}h2{{margin:32px 0 10px}}table{{border-collapse:collapse;width:100%}}td,th{{border-top:1px solid #405057;text-align:left;padding:14px 0;vertical-align:top}}
    td:nth-child(2){{font:14px/1.8 monospace;white-space:nowrap;color:#9ccbc7;padding:14px 20px}}
    section{{display:grid;gap:13px;grid-template-columns:repeat(auto-fit,minmax(min(290px,100%),1fr))}}
    article{{min-width:0;background:#212a31;border-radius:6px;overflow:hidden}}
    img{{display:block;width:100%;height:230px;object-fit:contain;background:#090e13}}
    div{{padding:14px 18px}}h3{{margin:0;font-size:16px;overflow-wrap:anywhere}}span{{font:13px/1.5 monospace;color:#bcc9d0}}
    aside{{display:flex;height:24px;gap:2px;margin:12px 0}}i{{flex:1;border-radius:2px}}i:last-child{{margin-left:8px;outline:1px solid #607c82}}
    p,details{{color:#bcc9d0;max-width:78ch}}summary{{cursor:pointer;color:#9ccbc7}}pre{{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}}
    @media(max-width:550px){{body{{font-size:14px}}td:nth-child(2){{padding:14px 10px;font-size:11px;white-space:normal}}}}
    </style></head>
    <body><header><strong>MERIDIAN &nbsp; / &nbsp; DREHBUCH</strong><strong>{len(doc.shots)} EINSTELLUNGEN · {doc.shots[-1].frames[1]} BILDER · {doc.fps} FPS</strong></header>
    <h1>{escape(doc.title)}</h1>
    <table>{shots}</table><details><summary>Vollständige Vorlage als Text</summary><pre>{escape(text)}</pre></details>
    <h2>Bildstudien</h2><p>Die Farbflächen zeigen häufige Bildfarben und rechts den Median der hellsten 1 %. Die drei Werte beschreiben die Helligkeitsverteilung im Bild. Für Materialfarben ist eine ausgewählte Stelle nötig.</p>
    <section>{"".join(cards)}</section></body></html>"""


def prepare(script, out, *, fps=24, images=None, credits=None, name="production"):
    script = Path(script).resolve()
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("use a new folder for the briefing")
    directory = Path(images).resolve() if images else script.parent
    if not directory.is_dir():
        raise ValueError("images must be a local directory")
    if type(fps) is not int or not 1 <= fps <= 120:
        raise ValueError("fps must be 1–120")
    sources = read(Path(credits)) if credits else {}
    if not isinstance(sources, dict):
        raise ValueError("credits must map image names to reference records")
    photos = sorted(
        (f for f in directory.iterdir() if f.suffix.lower() in IMAGE and f.is_file()), key=lambda f: f.name
    )
    if len(photos) > 128 or sources.keys() - {p.name for p in photos}:
        raise ValueError("check the image count (up to 128) and exact filenames in credits")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".brief-") as work:
        root = Path(work) / "draft"
        (root / "assets/references").mkdir(parents=True)
        if script.stat().st_size > 2 * 1024**2:
            raise ValueError("storyboard exceeds 2 MiB")
        src = root / "Storyboard.md"
        shutil.copyfile(script, src)
        text = source_file(src)
        title, beats = parse(text, fps)
        studies, rows, roles = [], [], {}
        for photo in photos:
            file = local(directory, photo.name)
            sha = checksum(file)
            key = "r" + sha[:12]
            rel = f"assets/references/{key}{photo.suffix.lower()}"
            dest = local(root, rel)
            if dest.exists():
                raise ValueError(f"{photo.name}: duplicate photograph for {key}")
            shutil.copyfile(file, dest)
            if checksum(dest) != sha:
                raise ValueError(f"{photo.name} changed during import")
            meta = probe(dest)
            studies.append(
                Photograph(
                    id=key, file=rel, original=photo.name, sha256=sha, size=meta["size"], **chart(dest)
                )
            )
            row = dict(
                id=key, kind="look", file=rel, title=photo.stem, added=datetime.date.today().isoformat()
            )
            if photo.name in sources:
                spec = Credit.model_validate(sources[photo.name])
                if spec.sha256 and spec.sha256 != sha:
                    raise ValueError(f"{photo.name}: unexpected sha256")
                if spec.url:
                    row["url"] = spec.url
                roles[key] = dict(
                    **spec.model_dump(exclude={"url", "sha256"}, exclude_none=True), sha256=sha
                )
            rows.append(row)
        doc = Briefing(
            version=1,
            id=name,
            title=title or name,
            source_sha256=checksum(src),
            fps=fps,
            shots=beats,
            studies=studies,
        )
        shots = [
            dict(
                shot=f"shot-{i:03}",
                world="set",
                frames=b.frames[1] - b.frames[0],
                note=b.text,
                target=f"subject-{i:03}",
                mode="hold",
                refs=[],
            )
            for i, b in enumerate(beats, 1)
        ]
        write_json(root / "brief.json", doc)
        write_yaml(root / "references.yaml", dict(version=1, references=rows))
        write_json(root / "studio/studies.json", roles)
        write_yaml(
            root / "board.yaml",
            dict(
                version=1,
                id=name,
                title=doc.title,
                fps=fps,
                brief="brief.json",
                sets=dict(set="venue.yaml"),
                shots=shots,
            ),
        )
        write_yaml(
            root / "venue.yaml",
            dict(
                version=1,
                seed=int(digest(name, doc.source_sha256)[:8], 16),
                environment=dict(sun=[0.32, 0.74, 0.5]),
                objects=[],
            ),
        )
        write(root / "Brief.html", page(doc, text))
        root.rename(out)
    return dict(
        brief=out / "brief.json",
        viewer=out / "Brief.html",
        board=out / "board.yaml",
        venue=out / "venue.yaml",
        shots=len(beats),
        frames=beats[-1].frames[1],
        studies=len(studies),
        unassigned=[i.id for i in studies if i.id not in roles],
        ready=False,
        next="Inspect Brief.html. Bind study roles and subjects, author venue.yaml and board.yaml, then run stage.",
    )
