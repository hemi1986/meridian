"""Distant discharges traced from each sky and unoccluded specular ray in metres."""

from dataclasses import dataclass

import numpy as np

from .io import digest
from .weather import energy

BINDING = 11


@dataclass(frozen=True)
class Line:
    vertices: np.ndarray
    gain: np.ndarray
    radius: np.ndarray
    parent: int
    junction: int


def centreline(rng, a, b, wander, layers):
    """Recursively displace in 3D without letting a junction slide off its parent."""
    points = np.array([a, b], dtype=float)
    scale = np.linalg.norm(points[1] - points[0])
    for n in range(layers):
        delta = np.diff(points, axis=0)
        axis = delta / np.maximum(np.linalg.norm(delta, axis=1, keepdims=True), 1.0e-6)
        offset = rng.normal(size=delta.shape)
        offset -= (axis * offset).sum(1, keepdims=True) * axis
        offset *= (scale * wander * (0.556**n)) / np.maximum(
            1.0, np.linalg.norm(offset, axis=1, keepdims=True) / 1.58
        )
        path = np.empty((2 * len(points) - 1, 3))
        path[::2] = points
        path[1::2] = points[:-1] + delta * rng.uniform(0.423, 0.577, (len(delta), 1)) + offset
        # The return stroke must terminate at its declared foot. Keep side arcs above it.
        path[1::2, 1] = np.clip(path[1::2, 1], b[1], a[1])
        points = path
    return points


def grow(spec, seed):
    """A primary channel with fine offshoots. Changing brightness never moves a point."""
    top, foot = np.array(spec.cloud_m, float), np.array(spec.ground_m, float)
    rng = np.random.default_rng(np.random.SeedSequence([seed, spec.seed]))
    span = float(np.linalg.norm(top - foot))
    trunk = centreline(rng, top, foot, spec.wander, 8)
    lines = []

    def append(xyz, gain, radius, parent=-1, junction=-1):
        t = np.linspace(0.0, 1.0, len(xyz))
        # Fade the channel into its cloud. Individual branches taper towards free tips.
        if parent < 0:
            level = 0.056 + 0.944 * np.minimum(t * 9.0, 1.0) ** 1.25
            radius = radius * (0.75 + 0.25 * np.minimum(t * 4.0, 1.0))
        else:
            level = (1.0 - t) ** 1.37
            radius = radius * (1.0 - t * 0.72)
        v = np.interp(t, np.linspace(0, 1, 11), rng.uniform(0.82, 1.08, 11))
        lines.append(Line(xyz, gain * level * v, radius, parent, junction))

    append(trunk, 1.0, spec.radius_m)
    if not spec.branches:
        return lines
    indices = rng.choice(np.arange(20, 224), size=spec.branches, replace=False)
    for i, index in enumerate(indices):
        start = trunk[index]
        angle = rng.uniform(-np.pi, np.pi)
        width = rng.uniform(0.069, 0.256) * span
        along = rng.uniform(0.29, 1.06)
        if i % 4 == 0:
            width *= 1.24
            along = rng.uniform(0.75, 1.6)
        end = start + width * np.array([np.cos(angle), -along, np.sin(angle)])
        end[1] = max(foot[1] + 0.17 * (start[1] - foot[1]), end[1])
        strand = centreline(rng, start, end, min(0.226, 1.24 * spec.wander), 6)
        base = float(rng.uniform(0.083, 0.31)) * float(lines[0].gain[index])
        parent = len(lines)
        append(strand, base, spec.radius_m * rng.uniform(0.32, 0.68), 0, int(index))
        for _ in range(int(rng.integers(1, 4))):
            joint = int(rng.integers(8, 51))
            branch = strand[joint]
            phi = angle + rng.uniform(0.27, 1.68) * rng.choice([-1.0, 1.0])
            leaf = branch + width * rng.uniform(0.14, 0.41) * np.array(
                [np.cos(phi), -rng.uniform(0.19, 1.3), np.sin(phi)]
            )
            leaf[1] = max(foot[1] + 0.16 * (branch[1] - foot[1]), leaf[1])
            tip = centreline(rng, branch, leaf, min(0.215, 1.42 * spec.wander), 4)
            append(tip, lines[parent].gain[joint] * 0.44, spec.radius_m * 0.235, parent, joint)
    return lines


def tree(lines):
    """Stackless bounds followed by pairs of (point.xyz, gain) and (point.xyz, radius)."""
    blocks = []
    for line in lines:
        seg = np.empty((len(line.vertices) - 1, 2, 4), dtype=np.float32)
        seg[:, 0, :3] = line.vertices[:-1]
        seg[:, 1, :3] = line.vertices[1:]
        seg[:, 0, 3] = 0.5 * (line.gain[:-1] + line.gain[1:])
        seg[:, 1, 3] = 0.5 * (line.radius[:-1] + line.radius[1:])
        blocks.append(seg)
    channels = np.concatenate(blocks)
    packed = []

    def part(edges):
        size = len(edges)
        pos = len(packed)
        entry = np.zeros((2, 4), np.float32)
        packed.append(entry)
        # Match the cutoff of the wider Gaussian halo in bolts.glsl.
        xyz = edges[:, :, :3]
        pad = 21.0 * edges[:, 1, 3, None]
        entry[0, :3] = np.min(xyz.min(1) - pad, axis=0)
        entry[1, :3] = np.max(xyz.max(1) + pad, axis=0)
        if size <= 6:
            entry[1, 3] = size
            packed.extend(edges)
        else:
            centers = xyz.mean(1)
            axis = np.ptp(centers, axis=0).argmax()
            order = np.argsort(centers[:, axis], kind="stable")
            part(edges[order[: size // 2]])
            part(edges[order[size // 2 :]])
        entry[0, 3] = len(packed) - pos

    part(channels)
    return np.asarray(packed, "f4")


def brief(env, seed, elapsed, cam, portrait=False):
    """Report the declared strike and the projected path before any foreground masking."""
    weather = env.weather
    if not weather or not any(f.bolt for f in weather.flashes):
        return []
    t = elapsed + (env.rain.offset_s if env.rain else 0.0)
    result = []
    aspect = 9 / 16 if portrait else 16 / 9
    for f in weather.flashes:
        if f.bolt is None:
            continue
        level = energy(f, t)
        if level <= 0:
            continue
        lines = grow(f.bolt, seed)
        trunk = lines[0].vertices
        projected = np.array([cam.project(x, aspect) for x in trunk])
        in_view = (projected[:, 2] > 0) & (projected[:, :2] >= 0).all(1) & (projected[:, :2] <= 1).all(1)
        result.append(
            dict(
                at_s=f.at_s,
                clock_s=t,
                level=level,
                cloud_m=f.bolt.cloud_m,
                ground_m=f.bolt.ground_m,
                branches=len(lines) - 1,
                segments=sum(len(l.vertices) - 1 for l in lines),
                trunk_in_frame=float(in_view.mean()),
                cloud_uv=projected[0, :2].tolist() if projected[0, 2] > 0 else None,
                ground_uv=projected[-1, :2].tolist() if projected[-1, 2] > 0 else None,
                path_sha256=digest([l.vertices.round(6).tolist() for l in lines]),
            )
        )
    return result


class Discharges:
    """Upload a tree only while the matching channel is active. The echo reuses its path."""

    def __init__(self, renderer):
        self.events = tuple(f for f in renderer.scene.environment.weather.flashes if f.bolt)
        self.seed = renderer.scene.seed
        self.targets = [p for p in renderer.passes.values() if "boltCount" in p]
        self.buffer = renderer.ctx.buffer(reserve=32)
        renderer.items.append(self.buffer)
        self.active = ()
        self.head = None
        self.trees = {}

    def apply(self, t, eye, pixel_angle):
        gains = {k: s for k, f in enumerate(self.events) if (s := energy(f, t)) > 0}
        active = tuple(gains)
        if active and active != self.active:
            # Headers first, then one independent tree per active discharge.
            head = np.zeros((len(active), 2, 4), dtype="f4")
            offset = len(active)
            body = []
            for i, k in enumerate(active):
                spec = self.events[k].bolt
                if k not in self.trees:
                    self.trees[k] = tree(grow(spec, self.seed))
                a = self.trees[k]
                head[i, 0, :2] = [offset, offset + len(a)]
                head[i, 1, :3] = spec.cloud_m
                head[i, 1, 3] = max(1.0, 0.207 * np.linalg.norm(np.subtract(spec.cloud_m, spec.ground_m)))
                offset += len(a)
                body.append(a)
            if self.buffer.size < 32 * offset:
                self.buffer.orphan(32 * offset)
            self.buffer.write(np.concatenate(body), offset=32 * len(active))
            self.active, self.head = active, head
        if active:
            for i, k in enumerate(active):
                self.head[i, 0, 2:] = [self.events[k].bolt.radiance * gains[k], gains[k]]
            self.buffer.write(self.head)
        self.buffer.bind_to_storage_buffer(BINDING)
        for program in self.targets:
            program["boltCount"].value = len(active)
            program["boltPixel"].value = pixel_angle
            if "boltEye" in program:
                program["boltEye"].value = tuple(eye)
