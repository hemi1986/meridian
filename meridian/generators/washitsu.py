"""Interior finish of a timber bay. Dimensions in metres, floor plane at Y=0.

The top cloth and reed panels meet edge to edge. At the rear of the room a
layered cut in the plaster exposes a second, deeper break in the earth coat.
"""

from functools import lru_cache
from math import ceil, pi
from typing import NamedTuple

import numpy as np

from ..geo import RX, RY, RZ, V, Z, box, colorvar, coord, emit, grid, poly, rgb, rr, tint, tr, unit
from .finishes import CEDAR, EARTH, HERI, IGUSA, REED, SHIKKUI


class Piece(NamedTuple):
    x: int
    z: int
    width: int
    depth: int


@lru_cache(maxsize=32)
def layout(width, depth):
    """Cover a half-mat grid. A T joint is legal. Four corners are not.

    On starting a new mat, the grid vertex to its upper left must already
    belong to a continuous edge of the mat above or to the left. Only the
    incoming vertical halves and the previous horizontal starts are needed
    to test that. Solve along the shorter axis to limit the number of rows.
    """
    if any(type(n) is not int or n % 2 or not 2 <= n <= 14 for n in (width, depth)):
        raise ValueError("the room requires even counts of 2 to 14 half mats")
    if depth < width:
        return tuple(Piece(m.z, m.x, m.depth, m.width) for m in layout(depth, width))

    @lru_cache(maxsize=None)
    def rows(z, incoming, prior, left):
        if z == depth:
            return () if not left else None

        def fill(x, down, across, remaining):
            if x == width:
                return rows(z + 1, down, across, remaining)
            bit = 1 << x
            if incoming & bit:
                return fill(x + 1, down, across, remaining)
            if x and z and not ((prior | incoming) & (bit >> 1)):
                return None
            vertical = (x % 3 + z) % 2 == 0
            for turn in (vertical, not vertical):
                if turn and z + 1 < depth:
                    suffix = fill(x + 1, down | bit, across, remaining)
                    if suffix is not None:
                        return (Piece(x, z, 1, 2),) + suffix
                elif not turn and x + 1 < width and not (incoming & (bit << 1)):
                    suffix = fill(x + 2, down, across | bit, remaining)
                    if suffix is not None:
                        return (Piece(x, z, 2, 1),) + suffix
            if remaining:
                suffix = fill(x + 1, down, across, remaining - 1)
                if suffix is not None:
                    return (Piece(x, z, 1, 1),) + suffix
            return None

        return fill(0, 0, 0, left)

    # Some proportions, including the seven by five bay room, need two
    # square pieces. Do not scatter half mats just because a first trial fails.
    try:
        for squares in (0, 2):
            result = rows(0, 0, 0, squares)
            if result is not None:
                return result
    finally:
        rows.cache_clear()
    raise ValueError("no tatami layout for this room")


def top(length, near, far, material, base, phase, border):
    """Keep the contact plane flat until the last two millimetres."""
    radius = 0.0016
    half = length / 2
    x = np.r_[-half, np.linspace(-half + radius, half - radius, ceil(length / 0.14) + 1), half]
    z = np.linspace(near, far, ceil((near - far) / 0.118) + 1)
    if border == 1:
        z = np.insert(z, 1, z[0] - radius)
    if border == -1:
        z = np.insert(z, -1, z[-1] + radius)
    along, across = np.meshgrid(x, z)
    height = np.zeros_like(along)
    height[:, [0, -1]] = -radius
    if border:
        height[0 if border == 1 else -1, :] = -radius
    pos = coord(along, height, across)
    uv = np.stack((along + phase[0], across + phase[1]), axis=-1)
    # A light, tight bevel rolls over the straw core with a hard seam to the side.
    slope = np.zeros_like(pos)
    slope[..., 1] = 1.0
    slope[:, 0, 0] = -0.81
    slope[:, -1, 0] = 0.81
    if border:
        slope[0 if border == 1 else -1, :, 2] = border * 0.81
    grid(pos, material, base, uv, unit(slope))


def finish(base, variation):
    return colorvar(base, variation), (rr(0, 1), rr(0, 1))


def floor(bays, depth, bay):
    # Draw the same colour and phase samples as the original floor, in the
    # same order. No change to a mat should move a shutter or a vine.
    palettes = [
        (finish("b3a072", 0.109), finish("43463d", 0.12), finish("43463d", 0.12))
        for _ in range(bays * depth * 2)
    ]
    cell = bay * 0.5
    gap = 0.002
    border = 0.0285
    for i, part in enumerate(layout(2 * bays, 2 * depth)):
        center = V((part.x + part.width * 0.5 - bays) * cell, 0, -(part.z + part.depth * 0.5) * cell)
        reed, low, high = palettes[i % len(palettes)]
        length = max(part.width, part.depth) * cell - gap
        half = (cell - gap) * 0.5
        with tr(center, RY(pi * 0.5 if part.depth > part.width else 0.0)):
            box(
                (0.0, -0.0233, 0.0),
                (length, 0.0434, half * 2),
                IGUSA,
                tint(reed[0], 0.57),
                uv0=reed[1],
                step=0.25,
                skip="Y",
            )
            top(length, half - border, -half + border, IGUSA, *reed, 0)
            top(length, half, half - border, HERI, *high, 1)
            top(length, -half + border, -half, HERI, *low, -1)


FACE = 0.023
BACK = -0.032
HALF = 0.869
BOTTOM, TOP = -0.0055, 2.3335


class Wall:
    """Reshape the original bay's marks without moving anything in adjacent bays.

    Stains sample the original ten-lobed scar. Fissures inherit both offsets
    of the original cylindrical UVs. These and the batten colours advance
    the existing texture stream identically even if this bay is mostly sound.
    """

    def __init__(self, origin, colour, wear):
        self.origin = origin
        self.colour = rgb(colour)
        self.wear = wear
        self.stains = []
        self.splits = []
        self.hole = None
        self.battens = []

    def stain(self, center, a, b, c):
        weights = np.random.uniform(0.54, 1, 10)
        x, y, _ = center - self.origin
        self.stains.append((x, y, 0.04 + 2 * a[0], 0.07 + 1.81 * b[1], weights.mean(), np.mean(c)))

    def split(self, a, b):
        self.splits.append(((a - self.origin)[:2], (b - self.origin)[:2], rr(0, 1), rr(0, 1)))

    def broken(self, center, rim):
        self.hole = ((center - self.origin)[:2], np.asarray(rim))

    def batten(self, wood):
        self.battens.append((wood, (rr(0, 1), rr(0, 1))))

    def stain_field(self, x, y):
        # Darken pores underneath a leak, with a much softer boundary than
        # at the post. Integrate several small flakes into a single damp area.
        discolor = np.zeros_like(x)
        for u, v, dx, dy, w, luma in self.stains:
            dx2 = ((x - u) / dx) ** 2
            dy2 = ((y - v) / dy) ** 2
            discolor += np.maximum(0.0, 1.0 - dx2 - dy2) ** 2 * w * (1.0 - luma * 0.84)
        edges = np.clip((np.abs(x) - 0.694) / 0.166, 0.0, 1.0) ** 1.8
        edges += (
            np.clip((0.951 - y) / 0.211, 0.0, 1.0) ** 2 * 0.56
            + np.clip((y - 2.003) / 0.237, 0.0, 1.0) ** 2 * 0.28
        )
        return 1.0 - 0.39 * (1.0 - np.exp(-0.60 * discolor)) - 0.238 * self.wear * edges

    def surface(self, pos):
        x, y = pos[..., 0], pos[..., 1]
        grade = self.stain_field(x, y)
        tone = self.colour * grade[..., None]
        grid(pos, SHIKKUI, tone, pos[..., :2], Z)

    def field(self, left, right, bottom, top):
        if right - left <= 1.0e-6 or top - bottom <= 1.0e-6:
            return
        x, y = np.meshgrid(
            np.linspace(left, right, 1 + ceil((right - left) / 0.073)),
            np.linspace(bottom, top, 1 + ceil((top - bottom) / 0.078)),
        )
        self.surface(coord(x, y, FACE))

    def cracks(self, cut):
        if not self.splits:
            return
        # Tapered fissures in the skin. End before the open cut.
        for a, b, t, u in self.splits:
            if cut is not None:
                center, extent = cut
                if np.all(np.maximum(a, b) >= center - extent - 0.003) and np.all(
                    np.minimum(a, b) <= center + extent + 0.003
                ):
                    continue
            d = b - a
            n = unit(V(-d[1], d[0]))
            root = a + d * (0.28 + 0.4 * u) + n * (0.0032 * (t - 0.5))
            mid = np.array([a, root, b])
            r = (0.0005 + 0.00131 * u) * min(1.0, np.linalg.norm(d) * 70)
            branch = (
                mid[None, :, :]
                + np.array([[-1.0], [1.0]])[:, :, None]
                * n[None, None, :]
                * np.array([r, r * 0.67, r * 0.78])[None, :, None]
            )
            grid(coord(branch[..., 0], branch[..., 1], FACE + 0.00029), EARTH, "574539", branch, Z)
            if t > 0.79 and 0.87 < b[1] < 2.1:
                end = b + n * (0.016 + 0.028 * u) + d * (1.15 + t)
                if abs(end[0]) < 0.84 and (cut is None or np.any(abs(b - center) > extent + 0.127)):
                    coords = np.array([b, b + n * r * 1.3, end])
                    if np.linalg.det(np.stack([coords[1] - coords[0], coords[2] - coords[0]])) < 0:
                        coords = coords[[0, 2, 1]]
                    emit(np.c_[coords, [FACE + 0.00031] * 3], [(0, 1, 2)], Z, EARTH, "59473d", coords)

    def draw(self):
        # The backing is continuous. Its exterior plane and width are unchanged.
        with tr(self.origin):
            if self.hole is None:
                self.field(-HALF, HALF, BOTTOM, TOP)
                self.cracks(None)
                return
            at, rim = self.hole
            # Fit the missing plaster between timber and the lower dados.
            extent = np.maximum(np.max(abs(rim), axis=0) * np.array([1.51, 1.69]), (0.15, 0.16))
            extent = np.minimum(extent, [0.399, 0.451])
            at = np.clip(at, [-0.823, 0.807] + extent, [0.823, 2.185] - extent)
            l, b = at - extent
            r, t = at + extent
            self.field(-HALF, l, BOTTOM, TOP)
            self.field(r, HALF, BOTTOM, TOP)
            self.field(l, r, BOTTOM, b)
            self.field(l, r, t, TOP)
            self.cracks((at, extent))
            self.wound(at, extent, rim)

    def wound(self, at, extent, rim):
        # Clockwise contours, all sampled on the same rays. Even a deep
        # undercut cannot straddle its neighbour or flip a triangle.
        seed = int.from_bytes(np.asarray(rim[:2, 0], "<f4").tobytes(), "little")
        rng = np.random.default_rng(seed)
        count = 58
        corners = np.array([(1, 1), (1, -1), (-1, -1), (-1, 1), (1, 1)])
        square = np.concatenate(
            [np.linspace(a, b, count, endpoint=False) for a, b in zip(corners, corners[1:])]
        )
        direction = unit(square)
        angle = np.arctan2(direction[:, 1], direction[:, 0])
        radius = np.linalg.norm(rim, axis=1)
        shape = np.interp(angle, np.arctan2(rim[:, 1], rim[:, 0]), radius, period=2 * pi)

        def strata(nodes):
            samples = rng.uniform(-1.0, 1.0, nodes)
            t = np.arange(len(angle)) * (nodes / len(angle))
            p = np.floor(t).astype(int)
            return samples[p] + (t - p) * (samples[(p + 1) % nodes] - samples[p])

        # The field is continuous round the cut. Broad flakes overlap,
        # with fine breakage limited to a few millimetres at the edge.
        fault = strata(7)
        offset = strata(31)
        size = np.clip(
            0.745
            + 0.324 * (shape / radius.mean() - 1.0)
            + 0.119 * fault
            + 0.037 * offset
            + 0.016 * strata(113)
            + 0.009 * strata(221),
            0.536,
            0.953,
        )
        line = direction * extent

        def loop(xy, z):
            points = np.column_stack((at + xy, np.broadcast_to(z, (len(xy),))))
            return np.vstack((points, points[0]))

        outside = loop(square * extent, FACE)
        lip = loop(line * size[:, None], FACE)
        wall = np.linspace(lip, outside, 7, axis=0)
        self.surface(wall)
        # Recessed, irregular earthen shoulder below the lime. Split bamboo
        # remains behind the break, with a second stratum visible in the gaps.
        # The clay shows through off centre. The two breaks came away
        # on different contours rather than through all coats at once.
        opening = (
            0.374
            + 0.132 * np.cos(angle - 0.44)
            + 0.079 * np.cos(3 * angle + 1.21)
            + 0.129 * strata(7)
            + 0.081 * strata(14)
            + 0.041 * strata(39)
            + 0.012 * strata(118)
        )
        core = np.clip(opening + fault * 0.054, 0.191, size - 0.104)
        edge = loop(line * (size - 0.018 - 0.006 * offset)[:, None], 0.015 + 0.00171 * offset)
        crust = loop(line * (size - 0.045 + 0.013 * strata(37))[:, None], 0.0)
        shoulder = loop(line * core[:, None], 0.0)
        deep = loop(line * (core - 0.072 + 0.029 * strata(28))[:, None], -0.013)
        band(edge, lip, SHIKKUI, self.colour * 0.73)
        coat = self.roughcast(shoulder, crust, rng)
        band(coat[-1], edge, EARTH, "b29d7e")
        band(deep, coat[0], EARTH, "74604b")
        self.spalls(lip[:-1, :2], line, rng)
        # A continuous inner coat closes the mesh at the back of the opening.
        w, h = extent
        box((at[0], at[1], -0.031), (2 * w, 2 * h, 0.002), EARTH, "493627", step=0.054, uv0=(0.63, 0.43))
        self.komai(at, extent, rng)
        self.fragments(at, extent, rng)

    @staticmethod
    def roughcast(shoulder, crust, rng):
        """Continuous relief in the plane of the wall, also at the cut seam."""
        clay = np.linspace(shoulder, crust, 16)
        # Independent wavefronts leave no crease or radial highlights tied to
        # the tessellation. Keep their combined slope below 1 in every direction.
        angle = rng.random(12) * 2 * pi
        phase = rng.random(12) * 2 * pi
        wave = np.geomspace(0.137, 0.014, 12)
        scale = np.geomspace(0.118, 0.041, 12)
        freq = (2 * pi / wave)[:, None] * np.stack((np.cos(angle), np.sin(angle)), axis=-1)
        amp = scale * wave / (2 * pi)
        t = clay[..., :2] @ freq.T + phase
        clay[..., 2] = 0.0087 + np.sin(t) @ amp
        gradient = np.cos(t) @ (amp[:, None] * freq)
        normal = unit(coord(-gradient[..., 0], -gradient[..., 1], 1))
        grid(clay, EARTH, "967d5f", clay[..., :2], normal)

        # Short tips of chopped straw. Each starts in the actual clay and
        # emerges a little on the way out. Buried tips are occluded naturally.
        for _ in range(167):
            i = rng.integers(2, len(clay) - 2)
            j = rng.integers(len(crust) - 1)
            start = clay[i, j, :2]
            phi = rng.uniform(-pi, pi)
            d = V(np.cos(phi), np.sin(phi))
            n = V(-d[1], d[0])
            half = rng.uniform(0.00027, 0.00069)
            length = min(rng.uniform(0.007, 0.039), 0.38 * np.linalg.norm(shoulder[j] - crust[j]))
            bend = rng.uniform(-0.174, 0.174)
            u = np.linspace(0.0, 1.0, 5)
            v = np.array([[-1], [1]]) * (1.0 - 0.782 * u)
            xy = start + length * u[:, None] * d + (half * v + bend * length * u**2)[..., None] * n
            z = 0.0075 + np.sin(xy @ freq.T + phase) @ amp + u * rng.uniform(0.001, 0.0043)
            grid(coord(xy[..., 0], xy[..., 1], z), REED, tint("c9ac71", rng.uniform(0.51, 1.0)), xy)
        return clay

    @staticmethod
    def spalls(lip, line, rng):
        """Failure lines start precisely at the detached edges."""
        edges = np.arange(6) * (len(lip) // 6) + rng.integers(1, len(lip) // 6, 6)
        for j in edges:
            d = unit(line[j])
            n = V(-d[1], d[0])
            span = rng.uniform(0.073, 0.351)
            u = np.linspace(0, 1, 21)
            drift = np.cumsum(rng.normal(0.0, 0.023, len(u)))
            path = lip[j] + span * (
                u[:, None] * d + ((drift - drift[0]) + rng.uniform(-0.56, 0.56) * u**2)[:, None] * n
            )
            valid = (abs(path[:, 0]) < HALF - 0.017) & (path[:, 1] > 0.786) & (path[:, 1] < 2.273)
            count = np.logical_and.accumulate(valid).sum()
            if count < 2:
                continue
            r = rng.uniform(0.00052, 0.00129) * np.linspace(1.0, 0.065, count)
            coords = path[:count] + np.array([[-1], [1]])[:, :, None] * r[None, :, None] * n
            grid(coord(coords[..., 0], coords[..., 1], FACE + 0.00021), EARTH, "615143", coords, Z)

    def komai(self, at, extent, rng):
        # Split canes occupy separate 4 mm strata. Store each centre line
        # and solve for the actual intersections before winding the ties.
        tones = self.battens or [(rgb("734d27"), (0.221, 0.17))]
        spacing = 0.039
        sticks = ([], [])
        for direction in (0, 1):
            pitch = spacing * rng.uniform(0.93, 1.21)
            n = int((extent[1 - direction] - 0.011) / pitch)
            skew = rng.uniform(-0.063, 0.063)
            for i in range(-n, n + 1):
                width = rng.uniform(0.0097, 0.0182)
                offset = i * pitch + rng.uniform(-0.0051, 0.0051)
                location = V(*at, -0.0168 if direction == 0 else -0.023)
                location[1 - direction] += offset
                axis = RZ(skew + rng.uniform(-0.023, 0.023))
                sticks[direction].append((location[:2], axis[:2, direction], width))
                dims = V(width, width, 0.0041)
                dims[direction] = extent[direction] * 1.982
                c, uv = tones[(i + n + direction) % len(tones)]
                colour = rgb(c) * np.array([1.13, 1.27, 1.31]) * rng.uniform(0.79, 1.29)
                with tr(location, axis):
                    box((0, 0, 0), dims, CEDAR, colour, step=0.045, axis=direction, uv0=uv)

        for i, (p, a, height) in enumerate(sticks[0]):
            for j, (q, b, width) in enumerate(sticks[1]):
                t = np.linalg.solve(np.stack((a, -b), axis=1), q - p)[0]
                center = p + a * t
                if np.linalg.norm((center - at) / extent) > 0.698:
                    continue
                if (i - j) % 2 == 0 or rng.random() < 0.15:
                    sign = (-1) ** i
                    half = a * (width * 0.5 + 0.0026) + sign * b * (height * 0.5 + 0.0026)
                    binding(center, half, rng)
                    if rng.random() < 0.19:
                        binding(center + a * 0.0007, half * 1.138, rng)

    def fragments(self, at, extent, rng):
        # Stay inside the unused strip at the rear wall, 0.27 m from
        # the edge of the room support. Never invade a furniture slot.
        occupied = []
        for i in range(round(42 * self.wear)):
            radius = rng.uniform(0.004, 0.029) * (1.0 if i < 10 else 0.498)
            delta = np.clip(rng.normal(0.0, extent[0]), -extent[0] * 2, extent[0] * 2)
            center = np.array([at[0] + delta, rng.uniform(0.079 + radius, 0.247 - radius)])
            if abs(center[0]) + radius > 0.824:
                continue
            if any(np.linalg.norm(center - p) < radius + r for p, r in occupied):
                continue
            occupied.append((center, radius))
            n = int(rng.integers(5, 10))
            a = np.arange(n) * 2 * pi / n
            outline = radius * np.stack((np.cos(a), np.sin(a)), axis=1) * rng.uniform(0.41, 1.0, (n, 2))
            height = rng.uniform(0.0028, 0.0066)
            shade = tint(self.colour, 0.51 + rng.random() * 0.41)
            with tr(V(center[0], 0.0, center[1]), RX(-pi / 2)):
                poly(outline, height, height, SHIKKUI, shade, side=EARTH)


def binding(center, half, rng):
    """One loop around front and rear laths, rounded at all four corners."""
    # The long sides touch the faces at -14.75 and -25.05 mm.
    u = np.linspace(0, 2 * pi, 25)
    x, y = np.cos(u), np.sin(u)
    scale = (x**8 + y**8) ** (-0.125)
    radius = rng.uniform(0.00053, 0.00083)
    axis = V(*half, 0.0)
    pts = V(*center, -0.0199) + (x * scale)[:, None] * axis + ((0.00515 + radius) * y * scale)[:, None] * Z
    across = unit(np.cross(Z, axis))
    tangent = unit(np.roll(pts[:-1], -1, axis=0) - np.roll(pts[:-1], 1, axis=0))
    around = np.cross(np.vstack((tangent, tangent[0])), across)
    angle = np.linspace(0, 2 * pi, 7)[None, :, None]
    normals = np.cos(angle) * across + np.sin(angle) * around[:, None, :]
    fibre = pts[:, None, :] + radius * normals
    grid(fibre, REED, tint("ba995d", rng.uniform(0.63, 1.29)), fibre[..., :2], normals)


def band(a, b, material, tone):
    # Explicit face normals at crumbled lips prevent smoothing into the skim.
    pos = np.stack((a, b), axis=0)
    v = pos.transpose(1, 0, 2)
    q = np.stack((v[:-1, 0], v[1:, 0], v[1:, 1], v[:-1, 1]), axis=1)
    triangles = q[:, [(0, 1, 2), (0, 2, 3)]].reshape(-1, 3, 3)
    normals = unit(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]))
    emit(
        triangles,
        np.arange(len(triangles) * 3).reshape(-1, 3),
        normals.repeat(3, axis=0),
        material,
        tone,
        triangles[:, :, :2],
    )
