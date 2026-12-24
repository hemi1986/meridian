"""Lossless sharing of static raster buffers for the film renderer.

The ray scene, camera clearance tests and irradiance bake use the original
expanded world. Each draw refers to that world's light samples by *absolute*
vertex number. Keep the original primitive order, even for interleaved mesh
keys and coincident surfaces. No sorting by material or distance.
"""

from collections import Counter
from dataclasses import dataclass

import numpy as np


@dataclass
class Run:
    first: int  # index buffer offset, in elements
    count: int
    placement: int
    copies: int = 1


@dataclass(frozen=True)
class Slice:
    owner: str
    local: bool
    vertex: int
    triangle: int
    start: int
    offset: int


@dataclass
class Layout:
    parts: list[Slice]
    placements: np.ndarray
    runs: list[Run]
    vertices: int
    triangles: int
    stats: dict

    def arrays(self, project):
        """Create one compact copy of vertices, elements and secondary coordinates."""
        source = project.draws["@world"]
        v = np.empty((self.vertices, source.v.shape[1]), source.v.dtype)
        f = np.empty((self.triangles, 3), source.f.dtype)
        aux = None
        if source.auxiliary is not None:
            aux = np.empty((self.vertices, 3), np.float32)
        for part in self.parts:
            mesh = project.nodes[part.owner]
            dest = slice(part.start, part.start + len(mesh.v))
            origin = slice(part.vertex, part.vertex + len(mesh.v))
            # Retain exact CPU-transformed data on singleton runs. Repeated
            # meshes use their original local coordinates, transformed on GPU.
            v[dest] = mesh.v if part.local else source.v[origin]
            if aux is not None:
                aux[dest] = source.auxiliary[origin]
            count = len(mesh.f)
            indices = slice(part.offset, part.offset + count)
            if part.local:
                f[indices] = mesh.f + part.start
            else:
                f[indices] = source.f[part.triangle : part.triangle + count] + (part.start - part.vertex)
        return v, f, aux

    def commands(self):
        """DrawElementsIndirectCommand in original primitive order.

        BaseInstance advances a divisor-one attribute, so this also works
        on OpenGL 4.3 without a shader draw-parameters extension.
        """
        return np.asarray(
            [(run.count, run.copies, run.first, 0, run.placement) for run in self.runs], np.uint32
        ).reshape(-1, 5)

    def check_limits(self, info):
        if not self.stats["enabled"]:
            return
        max_size = info.get("GL_MAX_SHADER_STORAGE_BLOCK_SIZE", 128 * 1024**2)
        if max(self.placements.nbytes, self.stats["light_bytes"]) > max_size:
            raise ValueError("the irradiance or transform buffer is too large for --instances on this GPU")
        if (
            info.get("GL_MAX_SHADER_STORAGE_BUFFER_BINDINGS", 10) < 10
            or info.get("GL_MAX_VERTEX_SHADER_STORAGE_BLOCKS", 2) < 2
        ):
            raise ValueError("--instances requires 10 storage buffer bindings and 2 vertex storage blocks")


def plan(project):
    project.compile()
    world = project.draws.get("@world")
    names = [obj.id for obj in project.rig.order if project.rig.static[obj.id]]
    keys = Counter(project.nodes[name].key for name in names)
    full_v = len(world.v) if world is not None else 0
    full_f = len(world.f) if world is not None else 0
    vertex_bytes = 48 + (12 if world is not None and world.auxiliary is not None else 0)
    if world is not None and any(m.import_wear is not None for m in project.nodes.values()):
        vertex_bytes += 16
    full_bytes = full_v * vertex_bytes + 12 * full_f
    light_bytes = full_v * 16 * (1 + len(project.scene.environment.circuits))
    stats = dict(
        enabled=False,
        objects=len(names),
        meshes=len(keys),
        shared_meshes=sum(n > 1 for n in keys.values()),
        raster_bytes=full_bytes,
        packed_bytes=full_bytes,
        saved_bytes=0,
        light_bytes=light_bytes,
        commands_per_pass=int(world is not None),
        submissions_per_pass=int(world is not None),
        placements=0,
        instanced_draws=0,
    )
    if len(keys) == len(names):
        return Layout([], np.empty((0, 4, 4)), [], full_v, full_f, stats)
    matrices = project.rig.matrices(0)
    starts = {}
    parts, rows, runs = [], [], []
    source_vertex = source_face = packed_vertex = packed_face = 0
    previous = None
    for name in names:
        mesh = project.nodes[name]
        key = mesh.key
        local = keys[key] > 1
        if key not in starts:
            starts[key] = (packed_vertex, packed_face)
            parts.append(Slice(name, local, source_vertex, source_face, packed_vertex, packed_face))
            packed_vertex += len(mesh.v)
            packed_face += len(mesh.f)
        start, face = starts[key]
        if not local and previous is False:
            # Consecutive singletons are contiguous in both spaces and share a constant offset.
            runs[-1].count += 3 * len(mesh.f)
        else:
            if local and previous == key:
                runs[-1].copies += 1
            else:
                runs.append(Run(3 * face, 3 * len(mesh.f), len(rows)))
            tr = matrices[name].copy() if local else np.eye(4)
            # Shaders use only xyz of the affine product. The last double is
            # an exact integer offset into the original irradiance array.
            tr[3, 3] = source_vertex - start
            rows.append(tr.T)
        previous = key if local else False
        source_vertex += len(mesh.v)
        source_face += len(mesh.f)
    if source_vertex != full_v or source_face != full_f:
        raise ValueError("static mesh ranges no longer match the film world")
    placements = np.ascontiguousarray(rows, dtype=np.float64)
    size = (
        packed_vertex * vertex_bytes + 12 * packed_face + placements.nbytes + 4 * len(rows) + 20 * len(runs)
    )
    if size < full_bytes:
        stats.update(
            enabled=True,
            packed_bytes=size,
            saved_bytes=full_bytes - size,
            placements=len(rows),
            commands_per_pass=len(runs),
            instanced_draws=sum(r.copies > 1 for r in runs),
        )
    return Layout(parts, placements, runs, packed_vertex, packed_face, stats)
