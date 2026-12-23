"""Convert measured cutouts to an editable, constant-depth kit, with no arbitrary fill of holes."""

import numpy as np

from .fit_views import Orthographic
from .kit import simple_outline


def boundary(mask):
    """Walk directed pixel edges at half-pixels. Reject islands, touching corners and inner loops."""
    if mask[[0, -1], :].any() or mask[:, [0, -1]].any():
        raise ValueError("trace needs an uncropped outline with a background margin")
    edges = {}
    for vertical in (False, True):
        plane = mask.T if vertical else mask
        changes = plane[1:] != plane[:-1]
        if len(edges) + np.count_nonzero(changes) > 100_000:
            raise ValueError("reduce mask noise or trace a simpler outline")
        for y, x in zip(*np.nonzero(changes)):
            x, y = int(x), int(y) + 1
            a, b = (x, y), (x + 1, y)
            if vertical:
                a, b = (y, x + 1), (y, x)
            if not plane[y, x]:
                a, b = b, a
            if a in edges:
                raise ValueError("trace has a corner contact, mark a simple closed outline")
            edges[a] = b
    point = min(edges)
    path = []
    while point in edges:
        path.append(point)
        point = edges.pop(point)
    if edges or point != path[0]:
        raise ValueError("trace needs one outline without holes or separate islands")
    return np.array(path, dtype=float) - 0.5


def simplify(path, tolerance):
    """Douglas-Peucker on both arcs of a closed ring, bounded by the kit corner limit."""
    opposite = int(np.argmax(np.sum((path - path[0]) ** 2, axis=1)))
    keep = {0, opposite}
    pending = [(0, opposite), (opposite, len(path))]
    path = np.vstack([path, path[0]])
    while pending:
        start, end = pending.pop()
        if end - start <= 1:
            continue
        segment = path[end] - path[start]
        offsets = path[start + 1 : end] - path[start]
        t = np.clip(offsets @ segment / (segment @ segment), 0, 1)
        distances = np.sum((offsets - t[:, None] * segment) ** 2, axis=1)
        index = int(np.argmax(distances))
        if distances[index] > max(1e-12, tolerance**2):
            pivot = start + 1 + index
            keep.add(pivot)
            if len(keep) > 256:
                raise ValueError("trace exceeds 256 corners, increase simplify_px or mark an outline")
            pending.extend([(start, pivot), (pivot, end)])
    if len(keep) < 3:
        raise ValueError("trace collapsed, decrease simplify_px")
    return path[sorted(keep)]


def trace_recipe(trace, fit):
    ref = next(r for r in fit if r.photo.id == trace.view)
    c = ref.photo.camera
    if not isinstance(c, Orthographic) or any((c.yaw, c.pitch, c.roll)):
        raise ValueError("trace requires a straight, orthographic +Z front view")
    if ref.photo.outline:
        path = np.array(simple_outline(ref.photo.outline))
        if len(path) > 256:
            raise ValueError("use at most 256 marked corners for a trace")
    else:
        path = simplify(boundary(ref.mask), trace.simplify_px)
    xy = ((path - ref.camera.origin) / ref.camera.scale) * [1, -1]
    center = (xy.min(0) + xy.max(0)) / 2
    return dict(
        version=1,
        title=trace.title,
        parameters=dict(depth=trace.depth_m),
        finishes=dict(face=trace.finish.model_dump(exclude_none=True)),
        parts=dict(
            profile=dict(finish="face", shape=dict(kind="extrude", outline=xy.tolist(), depth="$depth"))
        ),
        anchors=dict(
            center=dict(pos=[*center, 0]), front=dict(pos=[*center, dict(param="depth", factor=0.5)])
        ),
    )
