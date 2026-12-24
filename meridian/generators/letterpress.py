"""Raised lettering in metres, cut from the same bundled typeface as decals.

The font is only a construction template. The renderer and shadow bakes see
triangles with solid returns and real open counters, including disjoint dots.
"""

from functools import lru_cache

import mapbox_earcut
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..geo import Z, coord, emit, tr, unit
from .finishes import material


def _reduce(path, tolerance=0.61):
    """Keep corners and bound the perpendicular deviation in source texels."""
    a = path[0]
    d = path[-1] - a
    t = np.clip((path - a) @ d / max(d @ d, 1.0e-12), 0, 1)
    dist = np.linalg.norm(path - a - t[:, None] * d, axis=1)
    i = dist.argmax()
    if dist[i] <= tolerance:
        return path[[0, -1]]
    return np.vstack((_reduce(path[: i + 1], tolerance)[:-1], _reduce(path[i:], tolerance)))


def _paths(coverage):
    """March only cells that cross half coverage. Edges are integer keys,
    avoiding nearly equal floats at each shared intersection.
    """
    inside = coverage > 127
    horizontal = inside[:, 1:] != inside[:, :-1]
    vertical = inside[1:] != inside[:-1]
    crossed = horizontal[:-1] | horizontal[1:] | vertical[:, :-1] | vertical[:, 1:]
    joins = {}
    points = {}
    for y, x in np.argwhere(crossed).tolist():
        edges = []
        if horizontal[y, x]:
            edges.append((x, y, 0))
        if vertical[y, x + 1]:
            edges.append((x + 1, y, 1))
        if horizontal[y + 1, x]:
            edges.append((x, y + 1, 0))
        if vertical[y, x]:
            edges.append((x, y, 1))
        if len(edges) == 4 and inside[y, x]:
            edges = edges[1:] + edges[:1]
        for a, b in zip(edges[::2], edges[1::2]):
            joins.setdefault(a, []).append(b)
            joins.setdefault(b, []).append(a)
    for x, y, axis in joins:
        a = float(coverage[y, x])
        b = float(coverage[y + axis, x + 1 - axis])
        t = (127.5 - a) / (b - a)
        points[x, y, axis] = (x + (1 - axis) * t, y + axis * t)
    while joins:
        start = next(iter(joins))
        node, prev = start, None
        chain = []
        while True:
            chain.append(points[node])
            p, q = joins.pop(node)
            node, prev = (q if prev == p else p), node
            if node == start:
                break
        chain.append(chain[0])
        loop = _reduce(np.asarray(chain))[:-1]
        if len(loop) >= 3:
            yield loop


def _area(v):
    x, y = v.T
    return 0.5 * (x @ np.roll(y, -1) - y @ np.roll(x, -1))


def _contains(ring, point):
    x, y = point
    a, b = ring, np.roll(ring, 1, axis=0)
    use = (a[:, 1] > y) != (b[:, 1] > y)
    a, b = a[use], b[use]
    hit = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return np.count_nonzero(hit > x) % 2 == 1


@lru_cache(maxsize=256)
def outlines(letter, face=None, stroke=2):
    fixed = face is None
    if fixed:
        face = ImageFont.load_default(size=240)
    left, top, right, bottom = face.getbbox(letter, stroke_width=stroke)
    if max(right - left, bottom - top) > 2048:
        raise ValueError(f"oversized glyph {letter!r}")
    canvas = Image.new("L", (right - left + 8, bottom - top + 8))
    ImageDraw.Draw(canvas).text((4 - left, 4 - top), letter, font=face, fill=255, stroke_width=stroke)
    _, upper, _, lower = face.getbbox("H", stroke_width=stroke)
    if lower <= upper:
        raise ValueError("the typeface needs a measurable capital H")
    center = np.array([canvas.width / 2, (upper + lower) / 2 - top + 4]) - 0.5
    lines = [(p - center) * [1, -1] / (lower - upper) for p in _paths(np.asarray(canvas))]
    if not lines:
        raise ValueError(f"no outline for {letter!r}")
    # Monospaced cells, but preserve counter proportions for narrow letters.
    if fixed:
        extent = max(abs(p[:, 0]).max() for p in lines)
        for p in lines:
            p[:, 0] *= min(0.935, 0.469 / max(extent, 1.0e-8))
    # A ring may itself contain a counter containing an island.
    groups = []
    order = sorted(lines, key=lambda p: -abs(_area(p)))
    for i, loop in enumerate(order):
        owners = [j for j in range(i) if _contains(order[j], loop[0])]
        hole = bool(len(owners) % 2)
        if (_area(loop) > 0) == hole:
            loop = loop[::-1]
        if hole:
            groups[owners[-1]].append(loop)
            groups.append([])
        else:
            groups.append([loop])
    return tuple(tuple(g) for g in groups if g)


def _letter(letter, pitch, height, depth, m, c):
    extrude(outlines(letter), pitch, height, depth, m, c)


def extrude(groups, pitch, height, depth, m, c, face=None):
    for group in groups:
        front = []
        for path in group:
            rim = path * [pitch, height]
            direction = unit(np.roll(rim, -1, axis=0) - rim)
            sides = direction[:, ::-1] * [1, -1]
            outward = unit(sides + np.roll(sides, 1, axis=0))
            b = min(
                0.16 * np.linalg.norm(np.diff(rim, axis=0), axis=1).min(),
                0.008 * min(pitch, height),
                depth * 0.359,
                0.16 * np.linalg.norm(rim[0] - rim[-1]),
            )
            inset = rim - b * outward
            front.append(inset)
            # Facet the straight channel walls. Ease the final half millimetre
            # into the front face with a short rolled edge.
            walls = []
            normals = []
            for u, z, t in ((0, 0, 0), (0, depth - b, 0), (0.293, depth - 0.293 * b, 0.707), (1, depth, 1)):
                xy = rim - u * b * outward
                edge = np.stack([xy, np.roll(xy, -1, axis=0)], axis=1)
                xyz = coord(edge[:, :, 0], edge[:, :, 1], z).reshape(-1, 3)
                norm = unit(coord(sides[:, 0] * np.sqrt(1 - t * t), sides[:, 1] * np.sqrt(1 - t * t), t))
                nn = np.repeat(norm, 2, axis=0)
                walls.append(xyz)
                normals.append(nn)
            # Each edge is independent. A duplicated corner must not make
            # a sliver connecting two returns.
            strips = np.array(walls).reshape(4, -1, 2, 3).transpose(1, 0, 2, 3)
            normals = np.array(normals).reshape(4, -1, 2, 3).transpose(1, 0, 2, 3)
            indices = np.array([[0, 1, 2], [2, 1, 3]])[None] + 2 * np.arange(3)[..., None, None]
            faces = (indices[None] + 8 * np.arange(len(rim))[:, None, None, None]).reshape(-1, 3)
            emit(strips, faces, normals, m, c, strips[..., :2])
        ends = np.cumsum([len(x) for x in group], dtype=np.uint32)
        for contours, z in ((group, 0), (front, depth)):
            xy = np.vstack(contours)
            if not z:
                xy = xy * [pitch, height]
            faces = mapbox_earcut.triangulate_float64(xy, ends).reshape(-1, 3)
            cap, ink = face if z and face else (m, c)
            emit(coord(*xy.T, z), faces, Z, cap, ink, xy, flip=z == 0)


def relief(text, height, depth, aspect, surface, color):
    pitch = height * aspect
    for i, ch in enumerate(text.upper()):
        if ch != " ":
            with tr([(i - (len(text) - 1) * 0.5) * pitch, 0, 0]):
                _letter(ch, pitch, height, depth, material(surface), color)
