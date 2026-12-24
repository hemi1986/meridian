"""Inventory an external GLB, or prepare a separate copy with explicit material choices."""

import json
import struct
from pathlib import Path

from .glb import MAX_MATERIALS, Model, chunks, require, take
from .io import checksum, publish

# Retain the base PBR maps and any supported clear coat. Only the named slots
# may opt out of these optional extensions. A required feature remains required.
OPTIONAL = {"KHR_materials_" + s for s in ("transmission", "volume", "ior", "anisotropy")}


def prepare(file, out=None, *, mask=(), fallback=(), scatter=(), fiber=()):
    src = Path(file).resolve()
    doc, binary = chunks(src)
    slots = doc.get("materials", [])
    require(
        isinstance(slots, list)
        and len(slots) <= MAX_MATERIALS
        and all(isinstance(m, dict) and isinstance(m.get("extensions", {}), dict) for m in slots),
        "invalid material list",
    )
    changes = []
    if not (mask or fallback or scatter or fiber):
        require(out is None, "select material edits before writing a copy")
        return dict(
            file=src.name,
            inventory=True,
            required=doc.get("extensionsRequired", []),
            slots=[
                dict(
                    index=i,
                    name=m.get("name"),
                    alpha=m.get("alphaMode", "OPAQUE"),
                    extensions=sorted(m.get("extensions", {})),
                )
                for i, m in enumerate(slots)
            ],
        )
    require(out is not None, "material edits require --out")
    target = Path(out).absolute()
    require(
        target.suffix.lower() == ".glb" and not target.exists() and not target.is_symlink(),
        "choose a new .glb destination",
    )
    seen = set()

    def change(slot, kind):
        i = int(slot)
        require((i, kind) not in seen, f"duplicate {kind} for material {i}")
        seen.add((i, kind))
        mat = take(slots, i)
        changes.append(dict(index=i, name=mat.get("name"), edit=kind))
        return mat

    for index, value in mask:
        mat = change(index, "mask")
        cutoff = float(value)
        require(0 < cutoff <= 1, "alpha cutoff must be above 0 and at most 1")
        require(mat.get("alphaMode") == "BLEND", f"material {index} is not BLEND")
        mat.update(alphaMode="MASK", alphaCutoff=cutoff)
        changes[-1].update(cutoff=cutoff)
    removed = set()
    for index in fallback:
        mat = change(index, "fallback")
        ext = mat.get("extensions", {})
        names = OPTIONAL.intersection(ext)
        require(names, f"no supported fallback for material {index}")
        require(
            not names.intersection(doc.get("extensionsRequired", [])), "cannot drop a required extension"
        )
        for key in names:
            del ext[key]
        if not ext:
            del mat["extensions"]
        changes[-1].update(removed=sorted(names))
        removed.update(names)
    if removed and "extensionsUsed" in doc:
        for mat in slots:
            removed.difference_update(mat.get("extensions", {}))
        used = [k for k in doc["extensionsUsed"] if k not in removed]
        if used:
            doc["extensionsUsed"] = used
        else:
            del doc["extensionsUsed"]
    for field, items in (("scatter_mm", scatter), ("fiber", fiber)):
        for index, *values in items:
            mat = change(index, field)
            extra = mat.setdefault("extras", {})
            require(
                isinstance(extra, dict) and isinstance(extra.get("meridian", {}), dict),
                "expected material extras object",
            )
            value = [float(v) for v in values] if field == "scatter_mm" else float(values[0])
            extra.setdefault("meridian", {})[field] = value
            changes[-1][field] = value
    header = json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    with publish(target) as tmp:
        with tmp.open("wb") as stream:
            stream.write(
                struct.pack("<4sIIII", b"glTF", 2, 20 + len(header) + len(binary), len(header), 0x4E4F534A)
            )
            stream.write(header)
            stream.write(binary)
        info = Model(tmp).describe()
    return dict(
        file=target, sha256=checksum(target), source_sha256=checksum(src), converted=changes, **info
    )
