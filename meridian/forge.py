"""An inert, portable mesh produced by a local authoring tool.

A builder can use Meridian's geometry kit in its own process. Rendering only
reads a checked, fixed-layout triangle stream. No callbacks, external resources,
archives or project Python are loaded by this reader.
"""

import struct
from pathlib import Path

import numpy as np
from pydantic import Field

from . import geo
from .aging import Stamp
from .generators import finishes
from .io import dumps, publish
from .spec import Name, Pose, Record, RefId

HEADER = struct.Struct("<8sIII")
MAGIC = b"MRDPROP1"


class Description(Record):
    title: str = Field(min_length=1, max_length=120)
    anchors: dict[Name, Pose] = Field(default_factory=dict, max_length=192)
    aging: Stamp | None = Field(None, exclude_if=lambda value: value is None)


class Instance(Record):
    source: RefId


def limits(n, v, f):
    if not (1 <= n <= 131072 and 3 <= v <= 2_000_000 and 1 <= f <= 3_000_000):
        raise ValueError("prop exceeds the supported header or mesh counts")
    return HEADER.size + n + 48 * v + 12 * f


def validate(v, f):
    if v.ndim != 2 or v.shape[1] != 12 or f.ndim != 2 or f.shape[1] != 3 or f.dtype.kind not in "ui":
        raise ValueError("expected 12 floats per vertex and 3 integers per triangle")
    limits(1, len(v), len(f))
    if not np.isfinite(v).all() or np.max(np.abs(v[:, :8])) > 100000:
        raise ValueError("prop contains invalid coordinates")
    if v[:, 8:11].min() < 0 or v[:, 8:11].max() > 1.5:
        raise ValueError("prop colours must be between zero and 1.5")
    if f.max() >= len(v) or f.min() < 0:
        raise ValueError("prop triangle index out of bounds")
    kinds = v[:, 11]
    allowed = [*range(28), 29, 30, 31, *range(finishes.START, finishes.START + len(finishes.DIFFUSE))]
    if not np.all(np.isin(kinds, allowed)):
        raise ValueError("only built-in and procedural opaque materials in a prop")
    if not np.any((kinds[f[:, 0]] != 6) & (kinds[f[:, 0]] != 16)):
        raise ValueError("prop needs geometry in addition to printed markings")
    for start in range(0, len(f), 65536):
        tri = f[start : start + 65536]
        if not (kinds[tri] == kinds[tri[:, 0], None]).all():
            raise ValueError("prop material must be constant across each triangle")
        xyz = v[tri, :3]
        normal = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
        if np.any((normal * normal).sum(axis=1) <= 1e-17):
            raise ValueError("prop contains a degenerate triangle")
        if np.any(np.abs(np.linalg.norm(v[tri, 3:6], axis=2) - 1) > 0.001):
            raise ValueError("prop needs unit normals")


def save(path, vertices, triangles, *, title, anchors=None, aging=None):
    """Write an inert copy of an already-built mesh, including named local mounts."""
    path = Path(path).resolve()
    if path.suffix.lower() != ".mprop" or path.exists():
        raise ValueError("choose a new .mprop path")
    doc = Description(title=title, anchors=anchors or {}, aging=aging)
    payload = dumps(doc).encode()
    v = np.ascontiguousarray(vertices, dtype="<f4")
    f = np.asarray(triangles)
    validate(v, f)
    limits(len(payload), len(v), len(f))
    with publish(path) as tmp, tmp.open("wb") as stream:
        stream.write(HEADER.pack(MAGIC, len(payload), len(v), len(f)))
        stream.write(payload)
        stream.write(v.tobytes())
        stream.write(np.ascontiguousarray(f, dtype="<i4").tobytes())
    return path


def make(path, draw, *, title, seed=1, anchors=None, params=None):
    """Run a trusted author function in the author's process, never during a render."""
    vertices, faces = geo.build(draw, seed, **(params or {}))
    return save(path, vertices, faces, title=title, anchors=anchors)


class Prop:
    def __init__(self, path):
        path = Path(path)
        with path.open("rb") as stream:
            raw = stream.read(HEADER.size)
            if len(raw) != HEADER.size or path.suffix.lower() != ".mprop":
                raise ValueError("not a Meridian prop")
            tag, n, v, f = HEADER.unpack(raw)
            if tag != MAGIC or limits(n, v, f) != path.stat().st_size:
                raise ValueError("invalid Meridian prop header or length")
            self.info = Description.model_validate_json(stream.read(n))
            self.v = np.fromfile(stream, dtype="<f4", count=v * 12).reshape(v, 12)
            self.f = np.fromfile(stream, dtype="<i4", count=f * 3).reshape(f, 3)
        validate(self.v, self.f)

    def describe(self):
        return dict(
            kind="prop",
            format="mprop-1",
            vertices=len(self.v),
            triangles=len(self.f),
            lower=self.v[:, :3].min(0),
            upper=self.v[:, :3].max(0),
            anchors=self.info.anchors,
            **({"aging": self.info.aging.model_dump()} if self.info.aging else {}),
            materials=np.unique(self.v[:, 11]).astype(int).tolist(),
            name=self.info.title,
        )


def load_mesh(source):
    if Path(source).suffix.lower() == ".mprop":
        return Prop(source)
    from .glb import Model

    return Model(source)


def build(source, model, sha):
    return model.v.copy(), model.f.copy()
