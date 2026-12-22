"""An integer material pass for rigid shots, independent of GPU context or lighting.

Triangles and poses come from the compiled set. Keep a single homogeneous
clip plane for faces across the eye, then interpolate inverse depth at
pixel centres. The sparse BVH picks in surfaces.py cross-check this path.
"""

import math
from pathlib import Path

import numpy as np
from numba import njit

from .generators import hardware as hw
from .io import checksum, dumps, publish
from .surfaces import SLOTS, instances, label, setup, slot_mesh

NEAR = 0.0001
FAR = 1600.0


@njit(cache=True)
def _triangle(a, b, c, word, depth, out):
    h, w = out.shape
    za, zb, zc = 1 / a[2], 1 / b[2], 1 / c[2]
    ax, ay = a[0] * za - 0.5, a[1] * za - 0.5
    bx, by = b[0] * zb - 0.5, b[1] * zb - 0.5
    cx, cy = c[0] * zc - 0.5, c[1] * zc - 0.5
    x0 = max(0, math.ceil(min(ax, bx, cx)))
    x1 = min(w - 1, math.floor(max(ax, bx, cx)))
    y0 = max(0, math.ceil(min(ay, by, cy)))
    y1 = min(h - 1, math.floor(max(ay, by, cy)))
    if x0 > x1 or y0 > y1:
        return
    bx -= ax
    by -= ay
    cx -= ax
    cy -= ay
    det = bx * cy - cx * by
    if abs(det) < 1.0e-12:
        return
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            u = ((x - ax) * cy - (y - ay) * cx) / det
            v = ((y - ay) * bx - (x - ax) * by) / det
            if u >= 0 and v >= 0 and u + v <= 1.0:
                iz = (1.0 - u - v) * za + u * zb + v * zc
                if iz > depth[y, x]:
                    depth[y, x] = iz
                    out[y, x] = word


@njit(cache=True)
def _draw(screen, faces, words, depth, out):
    poly = np.empty((4, 3))
    for j in range(len(faces)):
        word = words[faces[j, 0]]
        kind = word & 255
        if kind == hw.INK or kind == hw.LABEL:
            continue
        a, b, c = screen[faces[j, 0]], screen[faces[j, 1]], screen[faces[j, 2]]
        if min(a[2], b[2], c[2]) >= NEAR:
            _triangle(a, b, c, word, depth, out)
            continue
        if max(a[2], b[2], c[2]) < NEAR:
            continue
        n = 0
        prev = c
        for k in range(3):
            curr = screen[faces[j, k]]
            if (prev[2] >= NEAR) != (curr[2] >= NEAR):
                t = (NEAR - prev[2]) / (curr[2] - prev[2])
                poly[n, 0] = prev[0] + t * (curr[0] - prev[0])
                poly[n, 1] = prev[1] + t * (curr[1] - prev[1])
                poly[n, 2] = NEAR
                n += 1
            if curr[2] >= NEAR:
                poly[n, :] = curr
                n += 1
            prev = curr
        for i in range(1, n - 1):
            _triangle(poly[0], poly[i], poly[i + 1], word, depth, out)


def surface_map(p, frame, portrait, height):
    w, h, poses, camera = setup(p, frame, portrait, height)
    items = list(instances(p))
    if len(items) > 65535:
        raise ValueError("a surface map supports up to 65535 objects")
    scale = h * (0.5 / math.tan(math.radians(camera.fov) * 0.5))
    projection = np.array(
        [
            scale * camera.right + 0.5 * w * camera.ahead,
            -scale * camera.up + 0.5 * h * camera.ahead,
            camera.ahead,
        ]
    )
    depth = np.full((h, w), 1 / FAR)
    out = np.zeros((h, w), dtype=np.uint32)
    objects = {}
    allowed = np.full(256, 255, dtype=np.uint32)
    for code in SLOTS:
        allowed[code] = code
    kinds = set()
    for i, (name, mesh) in enumerate(items, 1):
        pose = poses[name]
        screen = (mesh.v[:, :3] @ (projection @ pose[:3, :3]).T) + (projection @ (pose[:3, 3] - camera.eye))
        objects[str(i)] = dict(object=name, asset=mesh.name)
        material = mesh.v[:, 11].astype(np.uint32)
        kinds.update(np.unique(material).tolist())
        if screen[:, 2].max() < NEAR or screen[:, 2].min() > FAR:
            continue
        raw = slot_mesh(p, name, mesh)
        slots = allowed[raw.v[:, 11].astype(np.uint8)] if raw else np.uint32(255)
        # One word per vertex. Channels are constant across each triangle.
        words = (np.uint32(i) << np.uint32(16)) | (slots << np.uint32(8)) | material
        _draw(screen, mesh.f, words, depth, out)
    del depth
    obj = (out >> 16).astype("<u2")
    material = out.astype("u1")
    source = (out >> 8).astype("u1")
    source[obj == 0] = 255
    info = dict(
        version=1,
        method="rigid-substrate",
        frame=frame,
        shot=camera.shot,
        size=[w, h],
        portrait=portrait,
        source=p.identity,
        geometry=p.geometry,
        objects=objects,
        materials={str(k): label(k) for k in sorted(kinds)},
        slots={str(k): SLOTS[k] for k in sorted(SLOTS)},
        background=0,
        unbound=255,
    )
    return info, dict(object_id=obj, material_id=material, finish_slot=source)


def export(p, frame, portrait, height, path):
    path = Path(path).resolve()
    if path.suffix.lower() != ".npz" or path.exists():
        raise ValueError("choose a new .npz path for --surface-map")
    info, channels = surface_map(p, frame, portrait, height)
    with publish(path) as tmp, tmp.open("wb") as file:
        np.savez_compressed(file, metadata=dumps(info), **channels)
    return dict(path=path, sha256=checksum(path), **info)
