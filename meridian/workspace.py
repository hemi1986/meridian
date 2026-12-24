"""Portable studio workspaces, reference ingestion and skill export."""

import datetime
import re
from pathlib import Path

from .delivery import atomic_copy
from .io import HOME, checksum, local, read, write, write_json, write_yaml
from .spec import Reference


def create(folder, template):
    folder = Path(folder).expanduser().resolve()
    if folder.exists() and any(folder.iterdir()):
        raise ValueError("init needs an empty destination directory")
    if not re.fullmatch("[a-z0-9][a-z0-9-]*", folder.name):
        raise ValueError("use a lowercase slug with hyphens as project folder")
    from .project import Project

    origin = local(HOME / "projects", template)
    if origin.parent != HOME / "projects":
        raise ValueError("select a built-in template")
    src = Project(origin)
    folder.mkdir(exist_ok=True, parents=True)
    for filename in [
        "project.yaml",
        "references.yaml",
        "storyboard.yaml",
        "timing.json",
        "style.yaml",
        "characters.yaml",
        "studio/scene.yaml",
        "studio/direct.yaml",
        "studio/coverage.yaml",
        "studio/studies.json",
        "studio/cues.json",
        "audio/song.wav",
        "audio/song.json",
    ]:
        if (origin / filename).is_file():
            atomic_copy(origin / filename, folder / filename)
    for r in src.refs.values():
        if r.get("file"):
            atomic_copy(local(origin, r["file"]), local(folder, r["file"]))
    if (folder / "project.yaml").exists():
        config = read(folder / "project.yaml")
        config.update(slug=folder.name, created=datetime.datetime.now(datetime.timezone.utc).isoformat())
        write_yaml(folder / "project.yaml", config)
    project = Project(folder)
    return dict(root=folder, template=template, scene=project.identity)


def skills(dest=None):
    source = HOME / ".agents" / "skills"
    items = sorted(p for p in source.glob("studio-*") if (p / "SKILL.md").is_file())
    if not items:
        raise ValueError("no studio skills found")
    if dest is not None:
        dest = Path(dest).expanduser().resolve()
        pending = []
        for item in items:
            for file in sorted(item.rglob("*")):
                if not file.is_file() or "__pycache__" in file.parts:
                    continue
                out = local(dest, file.relative_to(source))
                text = file.read_text(encoding="utf-8").replace(
                    "<!--STUDIO_ROOT-->", f"Studio root for this installation is `{HOME.as_posix()}`."
                )
                if out.resolve() == file.resolve():
                    continue
                if out.exists() and out.read_text(encoding="utf-8") != text:
                    raise ValueError(f"preserving existing skill {out}")
                pending.append((out, text))
        for out, text in pending:
            if not out.exists():
                write(out, text)
    return dict(directory=dest or source, names=[p.name for p in items])


def ingest(project, args):
    """Can run before the first scene exists. No downloads or changes to authored YAML."""
    from .coreslopper import conform
    from .io import digest
    from .studies import probe

    root = Path(project).resolve()
    if root.is_file():
        root = root.parent.parent if root.parent.name == "studio" else root.parent
    if not root.is_dir():
        raise ValueError("supply an existing project directory")
    source = Path(args.file).resolve() if args.file else None
    if not source and not args.url:
        raise ValueError("provide either a local file or a study URL")
    if args.url and not re.fullmatch(r"https?://[^\s]+", args.url):
        raise ValueError("use an http(s) URL")
    if not source and args.role in ("texture", "print"):
        raise ValueError("textures require a local file")
    if args.role == "font":
        from .generators.lettering import load_font

        if not source or args.window:
            raise ValueError("font requires a local TTF or OTF and no time window")
        meta = dict(kind="font", family=load_font(source).getname()[0])
    elif args.role == "plate":
        from .plate import Plate

        if not source or args.window:
            raise ValueError("plate requires a local .mplate and no time window")
        meta = Plate(source).describe()
    elif args.role == "mesh":
        from .forge import load_mesh

        if not source or args.window:
            raise ValueError("mesh requires a local GLB or .mprop and no time window")
        meta = load_mesh(source).describe()
    else:
        meta = probe(source, args.window, args.role == "texture") if source else dict(kind="link-only")
        if args.role == "print" and meta.get("kind") != "image":
            raise ValueError("fabric prints require a local raster image")
    h = checksum(source) if source else None
    raw = local(root, "references.yaml")
    refs = read(raw) if raw.exists() else dict(version=1, references=[])
    conform(refs, "references")
    key = "r" + (h or digest(args.url))[:12]
    filename = "assets/references/" + key + source.suffix.lower() if source else None
    spec = Reference(
        role=args.role,
        origin=args.origin,
        use=args.use,
        credit=args.credit,
        rights=args.rights,
        model=args.model,
        prompt=args.prompt,
        seed=args.seed,
        sha256=h,
        window=args.window,
    )
    target = None
    for row in refs.get("references", []):
        same_file = source and row.get("file") and checksum(local(root, row["file"])) == h
        same_link = not source and not row.get("file") and row.get("url") == args.url
        if same_file or same_link:
            key = row["id"]
            filename = row.get("file")
            break
    else:
        if any(row["id"] == key for row in refs.get("references", [])):
            raise ValueError(f"ID collision {key}")
        if filename:
            target = local(root, filename)
            if target.exists() and checksum(target) != h:
                raise ValueError("preserving existing asset")
        rec = dict(
            id=key,
            kind="other"
            if args.role in ("mesh", "font")
            else "footage"
            if meta["kind"] in ("video", "plate") or args.window
            else "look",
            title=args.title or (source.stem if source else args.url),
            added=datetime.date.today().isoformat(),
        )
        if filename:
            rec["file"] = filename
        if args.url:
            rec["url"] = args.url
        refs.setdefault("references", []).append(rec)
        conform(refs, "references")
    role = spec.model_dump(mode="json", exclude_none=True)
    bindings = local(root, "studio/studies.json")
    if args.bind:
        roles = read(bindings) if bindings.exists() else {}
        authored = local(root, "studio/scene.yaml")
        listed = read(authored).get("references", {}) if authored.exists() else {}
        old = listed.get(key, roles.get(key))
        if old is not None and Reference.model_validate(old) != spec:
            raise ValueError(f"preserving existing role for {key}, update it explicitly")
        if key not in listed:
            roles[key] = role
    if target and not target.exists():
        atomic_copy(source, target)
    if not raw.exists() or read(raw) != refs:
        write_yaml(raw, refs)
    if args.bind and roles:
        write_json(bindings, roles)
    return dict(
        file=filename,
        media=meta,
        scene_references={key: role},
        bound=args.bind,
        next=(
            "Use this ID in a relevant shot or object refs list."
            if args.bind
            else "Add this entry to studio/scene.yaml under references, then include its ID in the relevant object or shot refs."
        ),
    )


def freeze_props(p, folder):
    """Snapshot ordinary code-built meshes with local mounts, keeping the rig editable.

    Keep special behaviours and externally supplied sources with their
    original adapters and metadata. No renderer extension is loaded from
    the output. Verify the resolved buffers before making it visible.
    """
    import tempfile

    import numpy as np

    from .catalog import recipe
    from .forge import save
    from .project import Project

    folder = Path(folder).expanduser().resolve()
    if folder.exists() or folder == p.root:
        raise ValueError("freeze --props needs a new directory")
    folder.parent.mkdir(parents=True, exist_ok=True)
    p.compile()
    with tempfile.TemporaryDirectory(prefix=".props-", dir=folder.parent) as temp:
        tmp = Path(temp)
        base = tmp / "source"
        freeze(p, base)
        doc = read(base / "studio/scene.yaml")
        index = base / "references.yaml"
        refs = read(index) if index.exists() else dict(version=1, references=[])
        bound = doc.setdefault("references", {})
        objects = {}
        kept = {}
        for obj in doc["objects"]:
            name, asset = obj["id"], obj["asset"]
            spec = recipe(asset)
            if spec.family != "static" or spec.glazing:
                kept[name] = asset
                continue
            mesh = p.nodes[name]
            anchors = spec.anchors(spec.schema.model_validate(obj.get("params", {})))
            target = tmp / (name + ".mprop")
            save(target, mesh.v, mesh.f, title=asset, anchors=anchors)
            sha = checksum(target)
            key = "r" + sha[:16]
            if key not in bound:
                rel = "assets/references/" + key + ".mprop"
                dest = local(base, rel)
                if dest.exists():
                    raise ValueError(f"{name}: packed file collision")
                dest.parent.mkdir(parents=True, exist_ok=True)
                target.rename(dest)
                refs["references"].append(
                    dict(
                        id=key, kind="other", title=asset, added=datetime.date.today().isoformat(), file=rel
                    )
                )
                bound[key] = dict(
                    origin="supplied",
                    credit="Meridian · " + asset,
                    role="mesh",
                    rights="project",
                    sha256=sha,
                    use="Resolved geometry for this project only.",
                )
            elif bound[key].get("sha256") != sha or bound[key].get("role") != "mesh":
                raise ValueError(f"{name}: packed reference collision")
            objects[name] = dict(asset=asset, source=key)
            # The new mesh already contains the resolved material identifiers.
            obj.pop("finish_map", None)
            obj.pop("edge_mm", None)
            obj.update(asset="library.prop@1", params=dict(source=key))

        write_yaml(index, refs)
        write_yaml(base / "studio/scene.yaml", doc)
        frozen = Project(base, tmp / "cache")
        frozen.compile()
        for name in objects:
            old, new = p.nodes[name], frozen.nodes[name]
            if not np.array_equal(old.v, new.v) or not np.array_equal(old.f, new.f):
                raise ValueError(f"{name}: a mesh changed during packing")
            old_mounts, new_mounts = p.rig.anchors[name], frozen.rig.anchors[name]
            if old_mounts.keys() != new_mounts.keys() or any(
                not np.array_equal(a, new_mounts[key]) for key, a in old_mounts.items()
            ):
                raise ValueError(f"{name}: a socket changed during packing")
        summary = freeze(frozen, tmp / "result")
        report = dict(original=p.identity, packed=objects, kept=kept)
        write_json(tmp / "result/props.json", report)
        manifest = tmp / "result/snapshot.json"
        data = read(manifest)
        data["files"]["props.json"] = checksum(manifest.parent / "props.json")
        write_json(manifest, data)
        (tmp / "result").rename(folder)
    summary.update(
        folder=folder, files=len(data["files"]), props=folder / "props.json", packed=len(objects), kept=kept
    )
    return summary


def freeze(p, folder):
    """Write a portable, resolved scene that can be rendered without a CoreSlopper checkout."""
    from .io import write_json, write_yaml
    from .project import Project

    folder = Path(folder).expanduser().resolve()
    if folder == p.root or (folder.exists() and any(folder.iterdir())):
        raise ValueError("freeze needs a new or empty directory")
    if p.refs:
        refs = read(local(p.root, "references.yaml"))
        refs["references"] = [r for r in refs["references"] if r["id"] in p.refs]
        write_yaml(folder / "references.yaml", refs)
        for rec in p.refs.values():
            if "file" in rec:
                atomic_copy(local(p.root, rec["file"]), local(folder, rec["file"]))
    # Canonical frame counts and all camera keys are explicit in this snapshot.
    write_yaml(folder / "studio" / "scene.yaml", p.scene.model_dump(mode="json", exclude_none=True))
    copy = Project(folder)
    if copy.identity != p.identity:
        raise ValueError("frozen scene changed on reload")
    files = {f.relative_to(folder).as_posix(): checksum(f) for f in folder.rglob("*") if f.is_file()}
    write_json(folder / "snapshot.json", dict(version=1, scene=copy.identity, files=files))
    return dict(folder=folder, source=copy.identity, frames=copy.scene.length, files=len(files))
