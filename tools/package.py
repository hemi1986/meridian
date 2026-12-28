"""Build the portable source release. Run with python -m tools.package --out .work/release."""

import argparse
import hashlib
import json
import posixpath
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from meridian.io import HOME, checksum, local, publish, read
from meridian.project import Project

# Pin only the public sample media. A newly supplied file with the same name is
# still a different asset and must never silently become part of a release.
PUBLIC_MEDIA = {
    "meridian/generators/head.json": "4553579805d08cfc5c4737554c5897712d4a7e21763f4753bbed58aba19a803b",
    "fixtures/wind/assets/references/rei.jpg": "3b9637089f507be1cc905f955545f70fac6134a58eca4e7c20d18b27fac65978",
    "fixtures/wind/assets/references/hana.jpg": "604e0c00781904300281eb529c771afdfdcb098dc5f5bb27c307147c80f96454",
    "fixtures/parade/assets/references/portier.glb": "85460f8480179f9fd25e8705d725709986e43ccba411b681cb40280454227ffe",
    "docs/lark.png": "cc5e7d959bcf784165a13d8825db5b35b094cb380b339501be70af7c173e1c88",
    "docs/orbital.jpg": "c3093425e35ada503d3cac1c6cd0357b67d6940f44312bfa52555cd445dc2704",
    "projects/orbital/audio/song.wav": "d73b0bb68df271ee8c84ef7004071eb6b9bfa7c0a183ae0059dad6eefceeb7a8",
    "projects/orbital/assets/references/earth.jpg": "40a42c4511ccfbcdc6928d026a50da190e718772c7e6141ebd4ee9dbe946eda8",
    "projects/orbital/assets/references/scope-clouds.jpg": "c792eca228989d36ebb45d3ea6ff1198be5e21a25d70d2fbcb2124ffd14ba7f5",
    "projects/bandmaschine/assets/references/rc11ef59d0154.glb": "c11ef59d0154d2ba33edaeca50b9b5ec6ad0c49421d01261faacbcad8560eae6",
}

BASE = (
    "LICENSE",
    ".gitattributes",
    "docs/orbital.jpg",
    "docs/lark.png",
    "AGENTS.md",
    "README.md",
    "CHANGELOG.md",
    "orbital.yaml",
    "archive.yaml",
    "studio.py",
    "studio.cmd",
    "setup.cmd",
    "requirements.txt",
    "pyproject.toml",
    ".gitignore",
    "Dockerfile",
    ".dockerignore",
)
CODE = (
    "meridian/*.py",
    "meridian/generators/*.py",
    "meridian/generators/head.json",
    "meridian/viewer/screen.*",
    "meridian/viewer/stage.*",
    "meridian/viewer/timing.html",
    "meridian/viewer/compare.*",
    "meridian/viewer/shape.html",
    "meridian/viewer/blockout.*",
    "meridian/viewer/tour.*",
    "meridian/viewer/indexer.*",
    "meridian/viewer/design.*",
    "meridian/viewer/measure.*",
    "meridian/viewer/light.*",
    "meridian/viewer/mixer.*",
    "meridian/shaders/*",
    "schemas/coreslopper/*",
    "docs/*.md",
    "docs/*.patch",
    ".agents/skills/studio-*/SKILL.md",
    ".agents/skills/studio-*/agents/openai.yaml",
    "tests/*.py",
    "tests/*.mjs",
    "tools/*.py",
    "tools/*.yaml",
    "integrations/coreslopper/*.yaml",
    "integrations/coreslopper/*.md",
    "integrations/coreslopper/local/motion/*.ts*",
    "fixtures/*.yaml",
    "fixtures/nordkai/*.yaml",
    "fixtures/laststop/*.yaml",
    "fixtures/laststop/*.md",
    "fixtures/valley/*.yaml",
    "fixtures/valley/*.md",
    "fixtures/shore/Storyboard.md",
    "fixtures/shore/Beobachtungen.json",
    "fixtures/shore/Credits.json",
    "fixtures/fundus/Regie.yaml",
    "fixtures/fundus/Storyboard.md",
    "projects/bandmaschine/Kartons.md",
    "projects/bandmaschine/Kartons.yaml",
    "fixtures/workshop/Storyboard.md",
    "fixtures/workshop/Regie.yaml",
    "fixtures/workshop/Ventilator.kit.yaml",
    "fixtures/workshop/Lochwand.kit.yaml",
    "fixtures/hardware/Wagen.kit.yaml",
    "fixtures/hardware/Liege.kit.yaml",
    "fixtures/hardware/Leuchte.kit.yaml",
    "fixtures/hardware/Storyboard.md",
    "fixtures/hardware/Regie.yaml",
    "fixtures/hardware/Katalog.yaml",
    "fixtures/rooms/Storyboard.md",
    "fixtures/rooms/Regie.yaml",
    "fixtures/glass/studio/scene.yaml",
    "fixtures/nova/studio/scene.yaml",
    "fixtures/parade/studio/scene.yaml",
    "fixtures/parade/references.yaml",
    "fixtures/parade/Seite.yaml",
    "fixtures/parade/README.md",
    "fixtures/crowd/studio/scene.yaml",
    "fixtures/parade/assets/references/portier.glb",
    "fixtures/wind/studio/scene.yaml",
    "fixtures/wind/references.yaml",
    "fixtures/wind/README.md",
    "fixtures/wind/assets/references/rei.jpg",
    "fixtures/wind/assets/references/hana.jpg",
    "fixtures/sourcing/Storyboard.md",
    "fixtures/sourcing/Regie.yaml",
    "fixtures/sourcing/Katalog.yaml",
    "fixtures/fitting/Akkuschrauber.kit.yaml",
    "fixtures/fitting/Fit.yaml",
    "fixtures/fitting/Pruefplan.yaml",
    "fixtures/fitting/Storyboard.md",
    "fixtures/fitting/Regie.yaml",
    "fixtures/nah/Regie.yaml",
    "fixtures/nah/Storyboard.md",
    "fixtures/nah/Automatik.md",
    "fixtures/nah/Akte.md",
    "fixtures/nah/Lesesaal.md",
    "fixtures/nah/Bildaufteilung.md",
    "fixtures/nah/Anschluss.md",
    "fixtures/nah/Wiedervorlage.md",
    "fixtures/nah/Leuchtflaechen.yaml",
    "fixtures/nordkai/studio/prefabs/*.yaml",
    "fixtures/studio/prefabs/*.yaml",
)
SAMPLE = (
    "project.yaml",
    "style.yaml",
    "storyboard.yaml",
    "timing.json",
    "characters.yaml",
    "references.yaml",
    "studio/direct.yaml",
    "studio/scene.yaml",
    "studio/coverage.yaml",
    "studio/kamera-b.yaml",
    "studio/studies.json",
    "audio/song.wav",
)


def add(items, root, file):
    key = file.relative_to(root).as_posix()
    if (
        not file.is_file()
        or file.is_symlink()
        or file.resolve() != local(root, key)
        or file.absolute() != file.resolve()
    ):
        raise ValueError(f"unexpected file: {key}")
    items[key] = file


BINARY_MEDIA = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".tif",
    ".tiff",
    ".glb",
    ".wav",
    ".mplate",
    ".mprop",
    ".mp4",
    ".mov",
    ".exr",
}


def check_media(items):
    media = {k: v for k, v in items.items() if k in PUBLIC_MEDIA or v.suffix.lower() in BINARY_MEDIA}
    if media.keys() != PUBLIC_MEDIA.keys():
        raise ValueError("unexpected release media list")
    for key, path in media.items():
        if checksum(path) != PUBLIC_MEDIA[key]:
            raise ValueError(f"unverified sample asset: {key}")


def check_links(items):
    """Check simple local links in the guide, manuals and skills against the pack list."""
    for key, path in items.items():
        if key not in ("README.md", "AGENTS.md") and not key.startswith(("docs/", ".agents/skills/")):
            continue
        if key.endswith(".md"):
            for link in re.findall(r"\]\(([^\s()]+)\)", path.read_text("utf-8-sig")):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path:
                    continue
                target = posixpath.normpath(posixpath.join(posixpath.dirname(key), unquote(url.path)))
                if target not in items and not any(p.startswith(target + "/") for p in items):
                    raise ValueError(f"{key} links to missing file in studio package: {target}")


def studio_files():
    items = {}
    for name in BASE:
        add(items, HOME, HOME / name)
    for pattern in CODE:
        for path in HOME.glob(pattern):
            add(items, HOME, path)
    for name in ("orbital", "bandmaschine"):
        folder = HOME / "projects" / name
        p = Project(folder)
        for file in SAMPLE:
            if (folder / file).is_file():
                add(items, HOME, folder / file)
        for ref in p.refs.values():
            if ref.get("file"):
                if not ref["file"].lower().endswith((".jpg", ".glb")):
                    raise ValueError("unexpected pilot reference")
                add(items, HOME, local(folder, ref["file"]))
    check_media(items)
    check_links(items)
    return items


def cs_files(folder, slug="orbital"):
    """Bundle a verified two-camera pilot without sweeping arbitrary files into the zip."""
    if slug != "orbital":
        raise ValueError("unknown pilot")
    spec = read(folder / "handoff.json")
    items = {}
    add(items, folder, folder / "handoff.json")
    prefix = f"projects/{slug}/"
    project = folder / prefix
    allowed = {
        "credits.json",
        "local/motion/MeridianPlate.tsx",
        "local/motion/index.ts",
        "local/motion/manifest.ts",
    }
    allowed.update(
        prefix + rel
        for rel in (
            "audio/song.wav",
            "project.yaml",
            "storyboard.yaml",
            "characters.yaml",
            "style.yaml",
            "timing.json",
            f"studio/receipts/{slug}.json",
            f"studio/receipts/{slug}-9x16.json",
        )
    )
    if read(project / "project.yaml")["slug"] != slug:
        raise ValueError("wrong editing project")
    shots = read(project / "storyboard.yaml")["shots"]
    if not shots:
        raise ValueError("no shots")
    for index, shot in enumerate(shots, 1):
        name = f"shot-{index:03d}"
        take = f"assets/footage/{slug}-{name}"
        clips = {"clip": take + ".mp4", "portrait": take + "-9x16.mp4"}
        if (
            shot["id"] != name
            or shot["source"] != "motion"
            or shot["motion"]["component"] != "MeridianPlate"
            or shot["motion"]["local"] != clips
        ):
            raise ValueError(f"expected both camera directions for {name}")
        for rel in clips.values():
            allowed.add(prefix + rel)
            allowed.add(prefix + rel.removesuffix(".mp4") + ".source.md")
    if set(spec["files"]) != allowed:
        raise ValueError("incomplete or unexpected handoff paths")
    for rel, digest in spec["files"].items():
        src = local(folder, rel)
        if checksum(src) != digest:
            raise ValueError(f"handoff changed: {rel}")
        add(items, folder, src)
    items["README.md"] = HOME / "integrations/coreslopper" / "START.md"
    items["Quellen.md"] = HOME / "docs/Quellen.md"
    items["coreslopper-windows.patch"] = HOME / "docs/coreslopper-windows.patch"
    items["CoreSlopper-LICENSE"] = HOME / "schemas/coreslopper/LICENSE"
    return items


def pack(files, root, output, index_name="SHA256SUMS.txt"):
    if index_name in files:
        raise ValueError("archive index path collision")
    if output.suffix.lower() != ".zip":
        raise ValueError("pass a .zip output")
    with publish(output) as temp:
        expected = {}

        def store(z, key, data):
            info = ZipInfo(root + "/" + key, date_time=(2026, 12, 17, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            codec = (
                ZIP_STORED if key.endswith((".jpg", ".png", ".mp4", ".mplate", ".mprop")) else ZIP_DEFLATED
            )
            z.writestr(info, data, compress_type=codec, compresslevel=6)

        with ZipFile(temp, "w") as archive:
            for k, src in sorted(files.items()):
                data = src.read_bytes()
                if any(part in Path(k).parts for part in (".venv", ".work", ".meridian", "__pycache__")):
                    raise ValueError(f"unwanted cache: {k}")
                if Path(k).suffix.lower() not in BINARY_MEDIA:
                    text = data.decode("utf-8")
                    if (
                        str(Path.home()).lower() in text.lower()
                        or Path.home().as_posix().lower() in text.lower()
                    ):
                        raise ValueError(f"machine-specific path: {k}")
                expected[k] = hashlib.sha256(data).hexdigest()
                store(archive, k, data)
            index = "".join(f"{h}  {k}\n" for k, h in expected.items())
            store(archive, index_name, index.encode("utf-8"))
        with ZipFile(temp) as archive:
            if len(archive.namelist()) != len(expected) + 1:
                raise ValueError("incorrect archive length")
            for key, sha in expected.items():
                with archive.open(root + "/" + key) as inp:
                    if hashlib.file_digest(inp, "sha256").hexdigest() != sha:
                        raise ValueError(f"round-trip mismatch: {key}")
    return dict(
        name=output.name, entries=len(expected) + 1, sha256=checksum(output), bytes=output.stat().st_size
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True, help="output directory")
    cli.add_argument(
        "--with-cut", action="store_true", help="also package the verified two-format editing project"
    )
    args = cli.parse_args()
    base = args.out.resolve()
    from meridian import __version__

    result = [pack(studio_files(), "studio", base / f"Meridian-Studio-{__version__}.zip")]
    if args.with_cut:
        root = "CoreSlopper-Projekt"
        result.append(pack(cs_files(base / root), root, base / f"{root}.zip"))
    print(json.dumps(result, indent=2))
