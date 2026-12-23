"""Locally supplied rigid props for design. No project code or remote lookup.

The editable Guide owns the vocabulary. A mesh is resolved only after a prop
has been selected, or when the caller explicitly requests a library inventory.
Installed projects refer to the normal checksum-pinned reference registry.
"""

import re
import shutil
import tempfile
from pathlib import Path, PureWindowsPath
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator

from .forge import load_mesh
from .io import checksum, local, publish, read, safe_name, write_json, write_yaml
from .spec import FinishMap, Name, Record, Reference


class MeshFile(Record):
    file: str = Field(min_length=1, max_length=400)
    origin: Literal["real", "local-model", "cloud-model", "authored", "supplied"]
    use: str = Field(min_length=8, max_length=1500)
    credit: str = Field(min_length=1, max_length=1200)
    rights: Literal["licensed", "own", "project"]
    model: str | None = None
    prompt: str | None = None
    seed: int | None = None
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None = None

    @model_validator(mode="after")
    def check_file(self):
        path = PureWindowsPath(self.file)
        if (
            path.anchor
            or ".." in path.parts
            or not self.file.lower().endswith((".mprop", ".glb", ".kit.yaml"))
            or re.search(r'[\x00-\x1f:*?"<>|]', self.file)
            or any(t.endswith((" ", ".")) for t in path.parts)
        ):
            raise ValueError("use a relative .mprop, .kit.yaml or .glb path below the guide folder")
        for part in path.parts:
            safe_name(part)
        if self.rights == "project" and self.origin != "supplied":
            raise ValueError("project-specific permission is for supplied material only")
        if self.origin in ("local-model", "cloud-model") and (not self.model or not self.prompt):
            raise ValueError("generated props require model and prompt")
        if not self.credit.strip() or len(self.use.strip()) < 8:
            raise ValueError("supply a credit and describe the use")
        return self

    def reference(self, sha):
        if self.sha256 and self.sha256 != sha:
            raise ValueError("sha256 no longer matches the supplied mesh")
        return Reference(**self.model_dump(exclude={"sha256", "file"}), role="mesh", sha256=sha)


class PropEntry(Record):
    words: list[Annotated[str, Field(min_length=1, max_length=96)]] = Field(
        default_factory=list, max_length=32
    )
    # A vocabulary-only record can retain a negated cue in a portable guide.
    mesh: MeshFile | None = None
    on: Literal["floor", "table", "drawers", "room"] = "floor"
    anchor: Name | None = None
    finish_map: FinishMap = Field(default_factory=dict)
    scale: float = Field(1.0, gt=0.00001, le=500)
    pivot: Literal["authored", "base", "center"] = "base"

    @model_validator(mode="after")
    def compatible(self):
        if self.mesh is None:
            return self
        if self.mesh.file.lower().endswith((".mprop", ".kit.yaml")):
            if self.scale != 1 or "pivot" in self.model_fields_set:
                raise ValueError("a .mprop already uses metres and its authored origin")
        elif self.finish_map or self.anchor:
            raise ValueError("a named anchor or finish_map needs a .mprop")
        return self


def measured_scale(name, entry, dimensions, bounds):
    if not dimensions:
        return entry.scale
    if not entry.mesh.file.lower().endswith(".glb"):
        raise ValueError(f"{name}: measurements cannot rescale a native .mprop")
    if "scale" in entry.model_fields_set:
        raise ValueError(f"{name}: supply a single GLB scale or an image measurement")
    axes = {"width": 0, "height": 1, "depth": 2}
    if len(dimensions) != 1 or not dimensions.keys() <= axes.keys():
        raise ValueError(f"{name}: use one of width, height or depth to scale a rigid GLB")
    axis, metres = next(iter(dimensions.items()))
    length = float(bounds[axes[axis]])
    if length <= 0 or not 0.00001 < metres / length <= 500:
        raise ValueError(f"{name}: invalid GLB scale from {axis} measurement")
    return metres / length


def inspect_prop(name, entry, folder, root=None, dimensions=None):
    """Import one file into a fresh design, or inspect it without writing."""
    spec = entry.mesh
    if spec is None:
        raise ValueError(f"{name}: selected prop needs a mesh in guide.props")
    src = local(folder, spec.file.replace("\\", "/"))
    ext = Path(spec.file).suffix.lower()
    if not src.is_file() or src.suffix.lower() != ext:
        raise ValueError(f"{name}: missing local {ext} file")
    if spec.file.lower().endswith(".kit.yaml"):
        from .kit import build_prop

        # The portable reference and its optional pin describe the compiled prop.
        with tempfile.TemporaryDirectory(prefix="meridian-kit-") as tmp:
            dest = Path(tmp) / "compiled.mprop"
            build_prop(src, dest)
            mesh = spec.model_copy(update={"file": dest.name})
            return inspect_prop(
                name, entry.model_copy(update={"mesh": mesh}), dest.parent, root, dimensions
            )
    if src.stat().st_size > 256 * 1024**2:
        raise ValueError(f"{name}: mesh exceeds the 256 MiB import limit")
    sha = checksum(src)
    ref = spec.reference(sha)
    key = "r" + sha[:12]
    relative = f"assets/references/{key}{ext}"
    dest = src if root is None else local(root, relative)
    if root is not None:
        if not dest.exists():
            with publish(dest) as tmp:
                shutil.copyfile(src, tmp)
                if checksum(tmp) != sha:
                    raise ValueError(f"{name}: mesh changed during copy")
        elif checksum(dest) != sha:
            raise ValueError(f"{name}: conflicting mesh for {key}")
    model = load_mesh(dest)
    if getattr(model, "skin", None) is not None:
        raise ValueError(f"{name}: use a rigid GLB. Stage an actor separately")
    details = model.describe()
    anchors = sorted(details.get("anchors", {}))
    if entry.anchor and entry.anchor not in anchors:
        raise ValueError(f"{name}: missing anchor {entry.anchor}")
    if entry.finish_map:
        from .generators import finishes

        finishes.substitute(model.v, entry.finish_map)
    bounds = np.asarray(details["upper"], dtype=float) - details["lower"]
    scale = measured_scale(name, entry, dimensions, bounds)
    size = bounds * scale
    params = dict(source=key)
    if ext == ".glb":
        params.update(origin=entry.pivot, scale=scale)
    info = dict(
        id=key,
        sha256=sha,
        file=relative,
        asset="library.glb@1" if ext == ".glb" else "library.prop@1",
        params=params,
        anchors=anchors,
        size_m=size.tolist(),
        triangles=details["triangles"],
        vertices=details["vertices"],
    )
    if dimensions:
        info.update(unscaled_m=bounds.tolist(), measured_m=dimensions)
    return info, ref


def library_props(guide, folder):
    """Explicit CPU inventory, including unused models. Never copy or mutate inputs."""
    rows = {}
    seen = {}
    for key, prop in guide.props.items():
        row = dict(words=prop.words, support=prop.on, anchor=prop.anchor, available=prop.mesh is not None)
        if prop.mesh is not None:
            data, role = inspect_prop(key, prop, folder)
            if seen.setdefault(data["id"], role) != role:
                raise ValueError(f"{key}: conflicting credits or file for {data['id']}")
            row.update(data)
            row.update(file=prop.mesh.file, rights=role.rights, credit=role.credit)
        rows[key] = row
    return rows


def bind_props(guide, selected, analysis, folder, root, roles, dimensions):
    """Return the resolved meshes and a portable subset of the input vocabulary."""
    if not guide.props:
        return {}, guide
    kept, models = {}, {}
    index = read(root / "references.yaml")
    for key, prop in guide.props.items():
        if key not in selected:
            # Keep only aliases needed to reproduce an exclusion. Never leak
            # private paths, rights records or geometry for unused entries.
            if key in guide.exclude or key in analysis["negatives"] or key in analysis["observations"]:
                kept[key] = PropEntry(words=prop.words)
            continue
        data, role = inspect_prop(key, prop, folder, root, dimensions.get(key))
        uid = data["id"]
        if uid in roles:
            if Reference.model_validate(roles[uid]) != role:
                raise ValueError(f"{key}: conflicting credits or file for {uid}")
        else:
            roles[uid] = role.model_dump(mode="json", exclude_none=True)
            index["references"].append(dict(id=uid, kind="other", title=key, file=data["file"]))
        models[key] = data
        mesh = prop.mesh.model_copy(update=dict(file=data["file"], sha256=data["sha256"]))
        kept[key] = prop.model_copy(update=dict(mesh=mesh))
    if models:
        write_yaml(root / "references.yaml", index)
        write_json(root / "studio/studies.json", roles)
    portable = guide.model_copy(update={"props": kept})
    return models, portable
