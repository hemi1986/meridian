"""Pinned cloth for authored sets. World-space dynamics, local-space shutter samples."""

import math
from collections import OrderedDict
from hashlib import sha256
from typing import Annotated, Literal

import numpy as np
from numba import njit
from pydantic import Field, model_validator

from . import geo
from .generators import finishes
from .io import digest, intact, intermediate, revision
from .spec import Color, Frame, Record, RefId

Measure = Annotated[float, Field(gt=0.025, le=40)]
# Dry mass per area (kg/m²), bending relaxation and damping per second.
STOCK = {"silk": (0.068, 0.045, 0.77), "linen": (0.154, 0.18, 1.15), "canvas": (0.335, 0.41, 1.68)}


class GustShape(Record):
    duration: int = Field(ge=2, le=5000000, strict=True, description="Duration in frames, exclusive end.")
    factor: float = Field(1.7, ge=0, le=3, description="Wind speed multiplier at the midpoint.")


class Gust(GustShape):
    frame: Frame


class Fabric(Record):
    """Metres from the upper left corner. Local +X across and -Y down, printed face toward +Z."""

    size: tuple[Measure, Measure] = (1.8, 1.1)
    fabric: Literal["silk", "linen", "canvas"] = "linen"
    pin: Literal["left", "top", "corners"] = "left"
    span: float = Field(1, ge=0.5, le=1, description="Fraction of flat width between two upper pins.")
    fly_ratio: float = Field(1, ge=0.06, le=1, description="Free edge height divided by hoist height.")
    notch: float = Field(0, ge=0, le=0.46, description="Fraction of width cut out of the free edge.")
    resolution: int = Field(34, ge=8, le=80, strict=True, description="Cells on the longer edge.")
    color: Color = "faf6e9"
    print: RefId | None = Field(None, description="Registered RGB texture covering the cut panel.")
    wind_scale: float = Field(1, ge=0, le=2, description="Local exposure to the global wind.")
    gusts: list[Gust] = Field(default_factory=list, max_length=128, exclude_if=lambda x: not x)
    floor_y: float | None = Field(
        None, ge=-10000, le=10000, description="Optional horizontal floor, world metres."
    )
    settle_s: float = Field(1.5, ge=0, le=8)

    @model_validator(mode="after")
    def check_cut(self):
        if self.pin != "left" and (self.notch or self.fly_ratio != 1):
            raise ValueError("use a left hoist for a swallowtail or tapered panel")
        if self.pin != "corners" and self.span != 1:
            raise ValueError("a shortened span requires two corner pins")
        if max(self.size) > min(self.size) * 12:
            raise ValueError("panel aspect ratio exceeds 12:1")
        for a, b in zip(self.gusts, self.gusts[1:]):
            if a.frame + a.duration > b.frame:
                raise ValueError("cloth gusts must be ordered and cannot overlap")
        return self


def panel(s):
    w, h = s.size
    scale = s.resolution / max(w, h)
    nx, ny = max(4, round(w * scale)), max(4, round(h * scale))
    if s.notch:
        ny += ny % 2
    uv = geo.griduv(nx + 1, ny + 1)
    u, v = uv.transpose(2, 0, 1)
    x = u * (1 - 2 * s.notch * np.minimum(v, 1 - v))
    y = 0.5 + (v - 0.5) * (1 - (1 - s.fly_ratio) * x)
    return geo.coord(x * w, -y * h, 0.0), np.stack([x, y], axis=2)


def build(**params):
    s = Fabric.model_validate(params)
    rest, uv = panel(s)
    geo.grid(rest, finishes.BUNTING, s.color, uv=uv, flip=True)


def topology(rest, mode):
    ny, nx = rest.shape[:2]
    grid = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
    free = np.ones(grid.size, dtype=np.float64)
    pins = {"left": grid[:, 0], "top": grid[0], "corners": grid[0, [0, -1]]}[mode]
    free[pins] = 0.0
    # Structural and shear links, then softer long links to resist folding.
    links = []
    for a, b, k in (
        (grid[:, :-1], grid[:, 1:], 0),
        (grid[:-1], grid[1:], 0),
        (grid[1:, :-1], grid[:-1, 1:], 1),
        (grid[:-1, :-1], grid[1:, 1:], 1),
        (grid[:, :-2], grid[:, 2:], 2),
        (grid[:-2], grid[2:], 2),
    ):
        links.append(np.stack([a.ravel(), b.ravel(), np.full(a.size, k, dtype=np.int32)], axis=1))
    edges = np.vstack(links)
    edges = edges[free[edges[:, 0]] + free[edges[:, 1]] > 0]
    # Unilateral distances to the support keep tension from accumulating at the
    # first row. A point may swing on, or fall inside, this sphere.
    anchors = [np.full(grid.shape, pins[0]), np.full(grid.shape, pins[-1])]
    if mode != "corners":
        anchors.append(np.broadcast_to(pins[:, None] if mode == "left" else pins, grid.shape))
    for anchor in anchors:
        moving = free > 0
        links = np.column_stack((grid.ravel(), anchor.ravel(), np.full(grid.size, 3, np.int32)))
        edges = np.vstack((edges, links[moving]))
    p = rest.reshape(-1, 3)
    lengths = np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1)
    return free, edges, lengths


@njit(cache=True)
def advance(p, velocity, pins, free, edges, lengths, nx, dt, clock, wind, gain, gust, phase, stock, floor):
    """Semi-implicit air drag and gravity, followed by mass-weighted position constraints."""
    mass, bend, damp = stock
    n = len(p)
    # Calculate pressure from the surface at the beginning of the step, on both sides.
    for i in range(n):
        if not free[i]:
            continue
        l = i - 1 if i % nx else i
        r = i + 1 if (i + 1) % nx else i
        a = i - nx if i >= nx else i
        b = i + nx if i + nx < n else i
        ux, uy, uz = p[r, 0] - p[l, 0], p[r, 1] - p[l, 1], p[r, 2] - p[l, 2]
        vx, vy, vz = p[b, 0] - p[a, 0], p[b, 1] - p[a, 1], p[b, 2] - p[a, 2]
        x, y, z = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        norm = 1.0 / math.sqrt(x * x + y * y + z * z + 1.0e-24)
        x, y, z = x * norm, y * norm, z * norm
        wx, wz = wind[0], wind[1]
        speed = math.sqrt(wx * wx + wz * wz)
        # Shared advecting gusts, plus a small seeded wake. No vertex follows a prescribed wave.
        dx, dz = p[i, 0] - wx * clock, p[i, 2] - wz * clock
        field = math.sin(0.73 * dx + 0.41 * dz + 0.53 * math.sin(0.35 * dx - 0.28 * dz))
        d = (p[i, 0] * wx + p[i, 2] * wz) / max(0.01, speed)
        wave = 3.8 * d - 2.6 * speed * clock + phase + 0.77 * field
        cross = gust * (
            0.235 * math.sin(wave + 1.53 * p[i, 1])
            + 0.085 * math.sin(wave * 1.83 - 3.1 * p[i, 1])
            + 0.29 * field
        )
        lift = gust * speed * (0.105 * math.cos(0.85 * wave + 1.2 * p[i, 1]) + 0.065 * field)
        pulse = 1.0 + gust * 0.38 * field
        rx = (pulse * wx - cross * wz) * gain - velocity[i, 0]
        ry = lift * gain - velocity[i, 1]
        rz = (pulse * wz + cross * wx) * gain - velocity[i, 2]
        vn = rx * x + ry * y + rz * z
        # Implicit velocity response keeps very light fabric stable in strong gusts.
        q = dt * 0.6125 / mass
        drag = q * 0.057 * math.sqrt(rx * rx + ry * ry + rz * rz)
        drag = drag / (1.0 + drag)
        pressure = q * 1.23 * abs(vn)
        pressure = (pressure / (1.0 + pressure) - drag) * vn
        loss = 1.0 / (1.0 + damp * dt)
        velocity[i, 0] = (velocity[i, 0] + rx * drag + x * pressure) * loss
        velocity[i, 1] = (velocity[i, 1] + ry * drag + y * pressure - 9.81 * dt) * loss
        velocity[i, 2] = (velocity[i, 2] + rz * drag + z * pressure) * loss
    old = p.copy()
    for i in range(n):
        for k in range(3):
            p[i, k] = p[i, k] + dt * velocity[i, k] if free[i] else pins[i, k]
    for sweep in range(6):
        for j in range(len(edges)):
            e = j if sweep % 2 == 0 else len(edges) - 1 - j
            i, h, kind = edges[e, 0], edges[e, 1], edges[e, 2]
            if kind == 3 and sweep % 2:
                continue
            x, y, z = p[h, 0] - p[i, 0], p[h, 1] - p[i, 1], p[h, 2] - p[i, 2]
            dist = math.sqrt(x * x + y * y + z * z + 1.0e-24)
            if kind == 3 and dist <= lengths[e]:
                continue
            strength = 1.0 if kind == 0 or kind == 3 else (0.73 if kind == 1 else bend)
            f = (1.0 - lengths[e] / dist) * strength / (free[i] + free[h])
            for k in range(3):
                delta = (p[h, k] - p[i, k]) * f
                p[i, k] += free[i] * delta
                p[h, k] -= free[h] * delta
        if floor > -1.0e20:
            for i in range(n):
                if free[i] and p[i, 1] < floor:
                    p[i, 1] = floor
    for i in range(n):
        for k in range(3):
            velocity[i, k] = (p[i, k] - old[i, k]) / dt
        if p[i, 1] <= floor and free[i]:
            velocity[i, 0] *= 0.81
            velocity[i, 2] *= 0.81
            velocity[i, 1] = max(0.0, velocity[i, 1])


class Cloth:
    """Lazy seekable simulation. Each block contains half-frame samples in mount space."""

    def __init__(self, rig, obj, config, cache=None):
        self.rig, self.obj, self.spec, self.cache = rig, obj, config, cache
        self.fps = rig.scene.fps
        self.block = min(48, 2 * self.fps)
        if config.gusts and config.gusts[-1].frame + config.gusts[-1].duration > rig.scene.length:
            raise ValueError(f"{obj.id}: gust extends beyond set")
        self.substeps = math.ceil(96 / self.fps)
        self.dt = 1 / (2 * self.fps * self.substeps)
        self.rest, self.uv = panel(config)
        self.free, self.edges, self.lengths = topology(self.rest, config.pin)
        self.flat = self.rest.reshape(-1, 3)
        self.start = self.flat.copy()
        if config.span < 1:
            # Release a loosely folded panel from the requested rail width.
            self.start[:, 0] *= config.span
            self.start[:, 1] -= math.sqrt(1 - config.span**2) * np.minimum(
                self.flat[:, 0], config.size[0] - self.flat[:, 0]
            )
        seed = obj.seed if obj.seed is not None else int(digest(rig.scene.seed, obj.id)[:8], 16)
        self.phase = np.random.default_rng(seed).uniform(-math.pi, math.pi)
        self.start[:, 2] = (
            self.free
            * 0.008
            * min(config.size)
            * np.sin(5.3 * self.flat[:, 0] + 4.2 * self.flat[:, 1] + self.phase)
        )
        env = rig.scene.environment
        w = env.weather
        raw = w.wind if w else env.rain.wind if env.rain else (0.0, 0.0)
        self.wind = np.array(raw, dtype=float)
        self.gust = w.gust if w else 0.56
        self.offset = env.rain.offset_s if env.rain else 0.0
        parent = obj.attach.partition(":")[0] if obj.attach else None
        self.moving = obj.motion is not None or (parent and not rig.static[parent])
        self.frames = OrderedDict()
        self.endpoints = {}
        self.base_key = digest(
            revision("cloth.py"),
            self.fps,
            seed,
            self.wind,
            self.gust,
            self.offset,
            config.model_dump(exclude={"color", "print"}),
        )

    def scale(self, frame):
        # Modulate exposure, never the advection clock. No phase jump at a cue.
        for cue in self.spec.gusts:
            if frame < cue.frame:
                break
            if frame < cue.frame + cue.duration:
                x = (frame - cue.frame) / cue.duration
                return self.spec.wind_scale * (1 + (cue.factor - 1) * math.sin(math.pi * x) ** 2)
        return self.spec.wind_scale

    def solve(self, index):
        start = index * self.block
        count = min(self.block, self.rig.scene.length - start)
        mount = self.rig.matrices(start)[self.obj.id]
        poses = np.repeat(mount[None], 2 * count + 1, axis=0)
        if self.moving:
            for k in range(1, len(poses)):
                poses[k] = self.rig.matrices(min(self.rig.scene.length - 1, start + k * 0.5))[self.obj.id]
        if index:
            pos, vel = (x.copy() for x in self.endpoints[index - 1])
        else:
            pos = self.start @ mount[:3, :3].T + mount[:3, 3]
            vel = np.zeros_like(pos)
        key = digest(
            self.base_key,
            start,
            sha256(poses).hexdigest(),
            sha256(pos).hexdigest(),
            sha256(vel).hexdigest(),
        )
        path = self.cache / "cloth" / (key + ".npz") if self.cache else None
        if path and intact(path):
            with np.load(path, allow_pickle=False) as data:
                self.endpoints[index] = (data["pos"], data["vel"])
                return data["frames"]
        steps = self.substeps
        nx = self.rest.shape[1]
        floor = self.spec.floor_y if self.spec.floor_y is not None else -1.0e30
        data = np.empty((len(poses), len(pos), 3), np.float32)
        warmup = round(self.spec.settle_s / self.dt) if not index else 0
        stock = STOCK[self.spec.fabric]
        previous = self.start @ mount[:3, :3].T + mount[:3, 3]
        for k, m in enumerate(poses):
            pins = self.start @ m[:3, :3].T + m[:3, 3] if self.moving else previous
            iterations = steps if k else warmup
            t = (start + k * 0.5) / self.fps + self.offset
            for j in range(iterations):
                support = (
                    previous + (pins - previous) * ((j + 1) / steps) if self.moving and k else previous
                )
                clock = t - (iterations - j) * self.dt
                advance(
                    pos,
                    vel,
                    support,
                    self.free,
                    self.edges,
                    self.lengths,
                    nx,
                    self.dt,
                    clock,
                    self.wind,
                    self.scale((clock - self.offset) * self.fps),
                    self.gust,
                    self.phase,
                    stock,
                    floor,
                )
            data[k] = (pos - m[:3, 3]) @ m[:3, :3]
            previous = pins
        if not np.isfinite(data).all():
            raise ValueError(f"{self.obj.id}: cloth solve failed at frame {start}")
        self.endpoints[index] = (pos, vel)
        if path:
            with intermediate(path) as tmp:
                np.savez(tmp, frames=data, pos=pos, vel=vel)
        return data

    def points(self, frame):
        t = min(max(0.0, frame), self.rig.scene.length - 1)
        index = int(t) // self.block
        if index not in self.frames:
            for i in range(len(self.endpoints), index):
                self.solve(i)
            self.frames[index] = self.solve(index)
            if len(self.frames) > 2:
                self.frames.popitem(last=False)
        self.frames.move_to_end(index)
        u = 2 * (t - index * self.block)
        i = int(u)
        a = self.frames[index]
        return a[i] + (a[i + 1] - a[i]) * (u - i)

    def vertices(self, frame, dst):
        pos = self.points(frame)
        dst[:, :3] = pos
        dst[:, 3:6] = -geo.gridsurface(pos.reshape(self.rest.shape)).reshape(-1, 3)

    def bounds(self, frame):
        points = self.points(frame)
        return points.min(0) - 0.0002, points.max(0) + 0.0002

    def register(self, project, vertices):
        """Metric panel coordinates and a stable print layer survive every refit."""
        layer = 0
        if self.spec.print:
            from .textures import fabric_map

            key = (self.spec.print, self.spec.color)
            layer = 1 + project.fabric_prints.index(key)
            # The proxy and secondary rays use a filtered approximation per vertex.
            grid = fabric_map(project, key, 2 * self.spec.resolution)
            x, y = np.rint(vertices[:, 6:8] * (grid.shape[0] - 1)).astype(int).T
            vertices[:, 8:11] = grid[y, x] / 255.0
        # Interpolate distances to both pairs of hems, including tapered or notched cuts.
        x, y = self.uv.transpose(2, 0, 1)
        edge = np.minimum(x, x[:, -1:] - x) * self.spec.size[0]
        vertical = np.minimum(y, 1 - y) - 0.5 * (1 - self.spec.fly_ratio) * x
        code = layer + 32 * list(STOCK).index(self.spec.fabric)
        return geo.coord(edge, vertical * self.spec.size[1], code).reshape(-1, 3).astype(np.float32)

    def state(self, frame):
        p = self.points(frame)
        edges = self.edges[self.edges[:, 2] == 0]
        lengths = np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1)
        return dict(
            fabric=self.spec.fabric,
            pin=self.spec.pin,
            grid=list(self.rest.shape[1::-1]),
            wind_m_s=self.wind * self.scale(frame),
            tip=p[len(p) // 2 // self.rest.shape[1] * self.rest.shape[1] + self.rest.shape[1] - 1],
            max_stretch=float(np.max(lengths / self.lengths[self.edges[:, 2] == 0]) - 1),
        )
