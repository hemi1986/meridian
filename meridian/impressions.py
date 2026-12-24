"""Contact histories in a rigid receiving plane, baked once and read at arbitrary shutter times."""

from dataclasses import dataclass

import numpy as np
from numba import njit

from .contact import Surfaces
from .generators import hardware
from .glb import FIRST
from .io import digest, intact, intermediate, revision

# Bits represent discrete instants of contact, not a pre-composited decal.
# A later step on the same spot renews moisture only after it happens.
COUNT = 8
BINDING = 10
PLANE = 0.00055


@njit(cache=True)
def stamp(xyz, faces, reach, size, field, tick):
    """Project in both winding directions and evaluate the depth slab at texel centres."""
    n = field.shape[0]
    scale = n / size
    center = (n - 1) * 0.5
    bit = np.uint32(1 << (tick & 31))
    index = tick >> 5
    for tri in faces:
        a, b, c = xyz[tri[0]], xyz[tri[1]], xyz[tri[2]]
        if min(a[2], b[2], c[2]) > reach or max(a[2], b[2], c[2]) < -reach:
            continue
        x = a[0] * scale + center
        y = a[1] * scale + center
        bx = b[0] * scale + center
        by = b[1] * scale + center
        cx = c[0] * scale + center
        cy = c[1] * scale + center
        x0 = int(np.ceil(max(0.0, min(x, bx, cx))))
        x1 = int(np.floor(min(float(n - 1), max(x, bx, cx))))
        y0 = int(np.ceil(max(0.0, min(y, by, cy))))
        y1 = int(np.floor(min(float(n - 1), max(y, by, cy))))
        if x1 < x0 or y1 < y0:
            continue
        u1, v1 = bx - x, by - y
        u2, v2 = cx - x, cy - y
        det = u1 * v2 - u2 * v1
        if abs(det) < 1e-10:
            continue
        for row in range(y0, y1 + 1):
            for col in range(x0, x1 + 1):
                u = ((col - x) * v2 - (row - y) * u2) / det
                v = ((row - y) * u1 - (col - x) * v1) / det
                if u >= -1e-9 and v >= -1e-9 and u + v <= 1.000000001:
                    z = (1 - u - v) * a[2] + u * b[2] + v * c[2]
                    if abs(z) <= reach:
                        field[row, col, index] |= bit


@njit(cache=True)
def lowest_vertex(xyz, indices, support, size):
    """Signed height at actual vertices over occupied cells of the receiver."""
    scale = support.shape[0] / size
    center = support.shape[0] * 0.5
    best, height = -1, np.inf
    for i in indices:
        if xyz[i, 2] >= height:
            continue
        x = int(np.floor(xyz[i, 0] * scale + center))
        y = int(np.floor(xyz[i, 1] * scale + center))
        if 0 <= x < support.shape[1] and 0 <= y < support.shape[0] and support[y, x, 0] != 0:
            best, height = i, xyz[i, 2]
    return best, 0.0 if best == -1 else height


def opaque(p, mesh):
    kind = mesh.v[mesh.f[:, 0], 11].astype(int)
    excluded = [hardware.INK, hardware.LABEL]
    excluded.extend(FIRST + i for i, m in enumerate(p.materials) if m.masked)
    return ~np.isin(kind, excluded)


@dataclass
class Print:
    spec: object
    fps: int
    center: np.ndarray
    basis: np.ndarray
    history: np.ndarray
    trace: np.ndarray

    def clock(self, frame):
        samples = self.spec.substeps
        return float((frame - self.spec.start) * samples), 1.0 / (
            samples * self.fps * self.spec.half_life_s
        )

    def moisture(self, frame):
        """Independent CPU readback for diagnostics. The GLSL uses findMSB per word."""
        now, rate = self.clock(frame)
        last = np.full(self.history.shape[:2], -1, dtype=np.int32)
        count = (self.spec.stop - self.spec.start) * self.spec.substeps
        for i in range(min(count, int(np.floor(now)) + 1)):
            last[(self.history[:, :, i // 32] & np.uint32(1 << (i % 32))) != 0] = i
        return np.where(
            last >= 0, self.spec.strength * np.exp2(-np.maximum(0.0, now - last - 1) * rate), 0.0
        )

    def describe(self, frame=None):
        occupied = self.history.any(-1)
        used = np.bitwise_or.reduce(self.history.reshape(-1, self.history.shape[-1]), axis=0)
        ticks = [i for i in range(len(used) * 32) if (int(used[i // 32]) >> (i % 32)) & 1]
        area = (100 * self.spec.size_m / self.spec.resolution) ** 2
        report = dict(
            id=self.spec.id,
            source=self.spec.source,
            support=self.spec.support.object,
            size_m=self.spec.size_m,
            resolution=self.spec.resolution,
            texel_mm=self.spec.size_m * 1000 / self.spec.resolution,
            printed_cm2=float(occupied.sum() * area),
            contact_frames=[self.spec.start + i / self.spec.substeps for i in ticks],
            at_border=bool(occupied[[0, -1]].any() or occupied[:, [0, -1]].any()),
            bytes=self.history.nbytes,
        )
        low = []
        for tick, (vertex, height, count) in enumerate(self.trace):
            low.append(
                dict(
                    frame=self.spec.start + tick / self.spec.substeps,
                    vertex=int(vertex) if vertex != -1 else None,
                    height_mm=1000 * float(height) if vertex != -1 else None,
                    touching_cm2=float(count * area),
                )
            )
        report["sampled"] = low
        report["lowest_vertex"] = min(
            (v for v in low if v["vertex"] is not None), key=lambda v: v["height_mm"], default=None
        )
        if frame is not None:
            v = self.moisture(frame)
            report.update(frame=frame, peak=float(v.max()), equivalent_cm2=float(v.sum() * area))
        return report


def transfer(p, spec, center, basis, shape):
    """Use actual posed triangles. Restrict deposits to the receiver mesh and selected slab."""
    receiver = spec.support.object
    support = p.nodes[receiver]
    footprint = np.zeros((*shape[:2], 1), dtype=np.uint32)
    local = (support.v[:, :3] - center) @ basis.T
    solid = opaque(p, support)
    if not solid[spec.support.triangle]:
        raise ValueError(f"{spec.id}: pick an opaque triangle on {receiver}")
    stamp(local, support.f[solid], PLANE, spec.size_m, footprint, 0)
    if not footprint.any():
        raise ValueError(f"{spec.id}: support misses the sampled plane. Choose an opaque flat region")
    source = p.nodes[spec.source]
    faces = source.f[opaque(p, source)]
    if not len(faces):
        raise ValueError(f"{spec.id}: {spec.source} has no opaque triangles for contact")
    vertices = np.unique(faces)
    trace = np.empty(((spec.stop - spec.start) * spec.substeps, 3), dtype=np.float64)
    history = np.zeros(shape, dtype=np.uint32)
    player = p.rig.deformers.get(spec.source)
    v = source.v.copy() if player else source.v
    for tick in range(len(trace)):
        frame = spec.start + tick / spec.substeps
        poses = p.rig.matrices(frame)
        if player:
            player.vertices(frame, v)
        carrier, pose = poses[receiver], poses[spec.source]
        axes = basis @ carrier[:3, :3].T
        origin = carrier[:3, :3] @ center + carrier[:3, 3]
        coords = v[:, :3] @ (axes @ pose[:3, :3]).T + axes @ (pose[:3, 3] - origin)
        stamp(coords, faces, spec.reach_mm * 0.001, spec.size_m, history, tick)
        vertex, z = lowest_vertex(coords, vertices, footprint, spec.size_m)
        trace[tick, :2] = vertex, z
    history[~footprint[:, :, 0].astype(bool)] = 0
    for tick in range(len(trace)):
        trace[tick, 2] = np.count_nonzero(history[:, :, tick // 32] & np.uint32(1 << (tick % 32)))
    return history, trace


def bake(p):
    """Immutable histories shared between preview, film, masks and both film formats."""
    if not p.scene.environment.impressions:
        return []
    surfaces = Surfaces(p)
    result = []
    for spec in p.scene.environment.impressions:
        surfaces.check(spec.support)
        receiver = spec.support.object
        center, basis = surfaces.sample(spec.support, 0, {receiver: np.eye(4)})
        key = digest(
            "impressions-v2",
            p.geometry,
            spec,
            p.scene.objects,
            p.scene.fps,
            p.scene.length,
            revision(
                "impressions.py",
                "motion.py",
                "skin.py",
                "contact.py",
                "acting.py",
                "crowd.py",
                "generators/wardrobe.py",
            ),
        )
        file = p.cache / "impressions" / (key + ".npz")
        ticks = (spec.stop - spec.start) * spec.substeps
        shape = (spec.resolution, spec.resolution, (ticks + 31) // 32)
        data = None
        if intact(file):
            with np.load(file, allow_pickle=False) as archive:
                cells, trace = archive["history"], archive["trace"]
                if (
                    cells.shape == shape
                    and cells.dtype == np.uint32
                    and trace.shape == (ticks, 3)
                    and trace.dtype == np.float64
                ):
                    data = cells
        if data is None:
            data, trace = transfer(p, spec, center, basis, shape)
            with intermediate(file) as tmp:
                np.savez(tmp, history=data, trace=trace)
        result.append(Print(spec, p.scene.fps, center, basis, data, trace))
    return result


def vertex_ranges(p, indices):
    """Use the original expanded vertex IDs, including on shared raster meshes."""
    ranges = {}
    first = 0
    for node in p.rig.order:
        name = node.id
        n = len(p.nodes[name].v)
        if p.rig.static[name]:
            ranges[name] = (indices["@world"], first, first + n)
            first += n
        else:
            ranges[name] = (indices[name], 0, n)
    return ranges


class Impressions:
    def __init__(self, renderer, prints):
        self.prints = prints
        self.shader = shader = renderer.passes["surface"]
        objects = vertex_ranges(renderer.p, renderer.indices)
        targets = np.zeros((COUNT, 3), np.int32)
        grids = np.zeros((COUNT, 3), np.int32)
        raw = []
        offset = 0
        for i, mark in enumerate(prints):
            spec = mark.spec
            targets[i] = objects[spec.support.object]
            grids[i] = (offset, spec.resolution, mark.history.shape[-1])
            offset += mark.history.size
            raw.append(mark.history.tobytes())
        shader["pressCount"].value = len(prints)
        shader["pressTarget"].write(targets)
        shader["pressGrid"].write(grids)
        shader["pressPlane"].value = PLANE
        self.buffer = renderer.ctx.buffer(b"".join(raw))
        renderer.items.append(self.buffer)
        self.centers = np.zeros((COUNT, 4), "f4")
        self.axis = np.zeros((COUNT, 4), "f4")
        self.normals = np.zeros((COUNT, 4), "f4")
        self.clock = np.zeros((COUNT, 2), "f4")

    def apply(self, frame, poses):
        for i, mark in enumerate(self.prints):
            spec = mark.spec
            pose = poses[spec.support.object]
            rotation = pose[:3, :3]
            self.centers[i] = (*(rotation @ mark.center + pose[:3, 3]), 1 / spec.size_m)
            self.axis[i] = (*(rotation @ mark.basis[0]), spec.strength)
            self.normals[i] = (*(rotation @ mark.basis[2]), 0.0)
            self.clock[i] = mark.clock(frame)
        self.buffer.bind_to_storage_buffer(BINDING)
        self.shader["pressOrigin"].write(self.centers)
        self.shader["pressAxis"].write(self.axis)
        self.shader["pressNormal"].write(self.normals)
        self.shader["pressTime"].write(self.clock)
