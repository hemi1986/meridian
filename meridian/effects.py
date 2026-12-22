"""Time-addressable plumes, dust and embers. Each birth owns its own random sequence.

The CPU supplies world-space spheres and radiometry to the lens pass. A moving source
is sampled at birth, so rotating a pipe does not rotate particles already in flight.
"""

import math
from dataclasses import dataclass

import numpy as np

from .geo import rgb
from .io import digest
from .motion import pose


@dataclass(frozen=True)
class Recipe:
    rate: float
    life: float
    radius: float
    color: str
    velocity: tuple
    scatter: tuple
    drag: float
    lift: float
    spread: float
    growth: float
    optical_depth: float
    phase: float
    eddies: float


RECIPES = {
    # rate / s, lifetime s, initial radius m, sRGB, velocity and dispersion m/s,
    # drag / s, buoyancy m/s², eddy displacement m, relative growth, depth, g, texture
    "steam": Recipe(
        64, 1.75, 0.024, "e0ebef", (0, 1.52, 0), (0.19, 0.26, 0.19), 2.3, 0.52, 0.085, 6.8, 0.29, 0.43, 1
    ),
    "smoke": Recipe(
        42, 4.5, 0.054, "898889", (0, 0.48, 0), (0.2, 0.17, 0.2), 1.15, 0.42, 0.18, 6.0, 0.38, 0.2, 1
    ),
    "dust": Recipe(
        160,
        6.5,
        0.00165,
        "f2dbaf",
        (0, -0.025, 0),
        (0.038, 0.032, 0.038),
        0.68,
        -0.016,
        0.031,
        0,
        0.81,
        0.56,
        0,
    ),
    "sparks": Recipe(
        95, 0.9, 0.0026, "ffae54", (0, 2.4, 0), (1.2, 1.65, 1.2), 0.58, -9.81, 0, -0.43, 2.4, 0, 0
    ),
}
MAX_LIVE = 8192
STRIDE = 16


def randoms(ids, seed):
    """Integer counter hash, one column per independent variate, never shared RNG state."""
    x = ids.astype(np.uint32)[:, None] * np.uint32(0x9E3779B9)
    x = x + np.uint32(seed) + np.arange(16, dtype=np.uint32) * np.uint32(0xA511E9B3)
    x ^= x >> 16
    x *= np.uint32(0x7FEB352D)
    x ^= x >> 15
    x *= np.uint32(0x846CA68B)
    x ^= x >> 16
    return (x.astype(float) + 0.5) / 4294967296.0


def integrate(velocity, wind, drag, lift, age):
    """Exact integral of dv/dt = -drag*(v-wind) + (0,lift,0)."""
    terminal = np.asarray(wind) + np.array([0.0, lift / drag, 0.0])
    return age * terminal - np.expm1(-drag * age) / drag * (velocity - terminal)


class Source:
    def __init__(self, rig, spec, first):
        self.spec = spec
        self.rig = rig
        self.local = pose(spec)
        self.fps = rig.scene.fps
        self.recipe = r = RECIPES[spec.kind]
        self.seed = (
            spec.seed if spec.seed is not None else int(digest("births-1", rig.scene.seed, spec.id)[:8], 16)
        )
        self.velocity = np.array(spec.velocity if spec.velocity is not None else r.velocity)
        self.rate = spec.rate or r.rate
        self.life = spec.life or r.life
        self.radius = spec.radius or r.radius
        self.tint = rgb(spec.tint or r.color) ** 2.2
        self.capacity = (
            math.ceil(self.rate * min(self.life, (spec.stop - spec.start) / self.fps + spec.warmup)) + 2
        )
        self.until = spec.stop + self.life * self.fps
        self.moving = spec.attach and not rig.static[spec.attach.partition(":")[0]]
        self.first = first[spec.attach] @ self.local if spec.attach else self.local
        self.history = {}

    def transform(self, t):
        if not self.moving:
            return self.first
        return self.rig.matrices(t)[self.spec.attach] @ self.local

    def packet(self, frame):
        """[xyz,radius], [linear albedo,tau], [noise offset,phase], [curl,age,emission,angle]."""
        spec, r = self.spec, self.recipe
        if not spec.start <= frame < self.until:
            return np.empty((0, STRIDE), np.float32)
        t = (frame - spec.start) / self.fps + spec.warmup
        duration = (spec.stop - spec.start) / self.fps + spec.warmup
        first = max(0, math.floor((t - self.life) * self.rate))
        last = math.ceil(min(t, duration) * self.rate)
        ids = np.arange(first, last, dtype=np.int64)
        u = randoms(ids, self.seed)
        born = (ids + 0.8 * u[:, 0]) / self.rate
        age = t - born
        life = self.life * (0.64 + 0.36 * u[:, 1])
        alive = (born < duration) & (age >= 0) & (age < life)
        u = u[alive]
        age = age[alive, None]
        progress = age / life[alive, None]
        data = np.empty((len(age), STRIDE), np.float32)
        if not len(age):
            return data
        start = (u[:, 2:5] - 0.5) * spec.extent
        velocity = self.velocity + (u[:, 5:8] * 2 - 1) * r.scatter
        if self.moving:
            history = {}
            for i, (index, time) in enumerate(zip(ids[alive].tolist(), born[alive], strict=True)):
                tr = self.history.get(index)
                if tr is None:
                    tr = self.transform(spec.start + max(0, time - spec.warmup) * self.fps)
                history[index] = tr
                start[i] = tr[:3, :3] @ start[i] + tr[:3, 3]
                velocity[i] = tr[:3, :3] @ velocity[i]
            self.history = history
        else:
            start = start @ self.first[:3, :3].T + self.first[:3, 3]
            velocity = velocity @ self.first[:3, :3].T
        displacement = integrate(velocity, spec.wind, r.drag, r.lift, age)
        if r.spread:
            # Eddies move with each parcel. A relative phase keeps the nozzle pinned.
            angles = u[:, 8:11] * math.tau
            wave = np.sin(angles + age * np.array([3.9, 2.6, 3.3])) - 0.32 * np.cos(
                angles * 3.1 + age * 7.7
            )
            displacement += r.spread * progress**0.8 * wave * np.array([1.0, 0.51, 1.0])
        data[:, :3] = start + displacement
        relative = 1.0 + r.growth * progress
        data[:, 3:4] = self.radius * (0.65 + 0.7 * u[:, 11:12]) * relative
        fade_in = np.minimum(1, progress * 24)
        fade_out = np.minimum(1, (1 - progress) * 3.2)
        envelope = fade_in * fade_in * (3 - 2 * fade_in) * fade_out * fade_out * (3 - 2 * fade_out)
        data[:, 4:7] = self.tint
        data[:, 7:8] = (
            spec.density
            * r.optical_depth
            * envelope
            * (0.67 + 0.66 * u[:, 12:13])
            / np.maximum(relative, 1) ** 0.82
        )
        data[:, 8:11] = u[:, 8:11] * 64.0
        data[:, 11] = r.phase
        data[:, 12] = r.eddies
        data[:, 13:14] = progress
        data[:, 14] = 0.0
        if spec.kind == "sparks":
            data[:, 5:7] *= (1.0 - progress) ** np.array([0.6, 1.4])
            data[:, 14:15] = (18 + 52 * u[:, 13:14]) * (1.0 - progress) ** 1.4
        data[:, 15] = u[:, 14] * math.tau
        return data


def transmittance(particles, eye, points, haze=None):
    """Approximate visibility along finite segments before small-scale density variation.

    The shader uses the same compact kernel. Exclude additive sparks. A parcel
    bisected by the target contributes only its near portion. Clip homogeneous
    air to the camera-to-landmark segment, including axis-parallel rays.
    """
    rays = np.atleast_2d(points) - eye
    distance = np.linalg.norm(rays, axis=1)
    air = np.ones(len(rays))
    if haze is not None:
        origin = np.asarray(eye) - haze.center
        half = np.asarray(haze.size) * 0.5
        parallel = np.abs(rays) < 1e-12
        inv = 1.0 / np.where(parallel, 1.0, rays)
        a, b = (-half - origin) * inv, (half - origin) * inv
        entry = np.where(parallel, 0.0, np.minimum(a, b)).max(axis=1).clip(0, 1)
        exit = np.where(parallel, 1.0, np.maximum(a, b)).min(axis=1).clip(0, 1)
        outside = (parallel & (np.abs(origin) > half)).any(axis=1)
        path = distance * np.where(outside, 0, np.maximum(0, exit - entry))
        air = np.exp(-haze.extinction * path)
    if particles is None or not len(particles):
        return air
    data = particles[particles[:, 14] == 0]
    center = data[:, :3] - eye
    radius = data[:, 3]
    along = (rays / np.maximum(distance[:, None], 1e-12)) @ center.T
    h2 = 1.0 - np.maximum(0, (center * center).sum(1) - along**2) / (radius**2)
    i, j = np.where(h2 > 0)
    h = np.sqrt(h2[i, j])
    lo = np.maximum(-h, -along[i, j] / radius[j])
    hi = np.minimum(h, (distance[i] - along[i, j]) / radius[j])
    hit = lo < hi
    h = h[hit]

    def integral(x):
        return x * (h**4 + x * x * (0.2 * x * x - 2 * h * h / 3))

    tau = integral(hi[hit]) - integral(lo[hit])
    sums = np.bincount(i[hit], np.maximum(0.0, tau) * 0.9375 * data[j[hit], 7], minlength=len(rays))
    return air * np.exp(-sums)


LIGHTS = 8


def shadow_field(data):
    """Threaded bounds for the full, camera-independent smoke and steam field."""
    from .bvh import build_bvh

    dense = data[(data[:, 12] > 0) & (data[:, 7] > 0), :8]
    if not len(dense):
        return None
    c, r = dense[:, :3], dense[:, 3:4]
    nodes, order = build_bvh(c - r, c + r)
    return nodes, dense[order]


def spark_energy(data, gain):
    """Projected emission divided by pi. Integrate the particle shader's
    alpha over a unit disc using four samples in squared radius.
    """
    opacity = np.zeros(len(data), dtype=np.float64)
    for r2, w in (
        (0.06943184, 0.17392742),
        (0.33000948, 0.32607258),
        (0.66999052, 0.32607258),
        (0.93056816, 0.17392742),
    ):
        opacity += w * (-np.expm1(-data[:, 7] * (1.0 - r2) ** 2.5))
    return data[:, 4:7] * (gain * data[:, 14] * data[:, 3] ** 2 * opacity)[:, None]


class Particles:
    def __init__(self, rig, anchors):
        self.sources = {}
        changes = []
        initial = rig.matrices(0)
        for e in sorted(rig.scene.effects, key=lambda s: s.id):
            if e.attach and e.attach not in anchors:
                raise ValueError(f"{e.id}: unknown emission anchor {e.attach}")
            source = Source(rig, e, initial)
            self.sources[e.id] = source
            changes.extend(((e.start, source.capacity), (source.until, -source.capacity)))
        self.emitters = [s for s in self.sources.values() if s.spec.light_gain]
        self.capacity = live = 0
        for _, delta in sorted(changes):
            live += delta
            self.capacity = max(self.capacity, live)
        if self.capacity > MAX_LIVE:
            raise ValueError(f"particle budget {self.capacity} exceeds {MAX_LIVE}. Reduce rate or life")

    def lights(self, frame, stratum):
        """Real spark positions, never the camera-clipped packet. Stratified
        importance sampling bounds the number of visibility rays per sample.
        """
        positions, powers = [], []
        for s in self.emitters:
            data = s.packet(frame)
            if len(data):
                positions.append(data[:, :4])
                powers.append(spark_energy(data, s.spec.light_gain))
        if not positions:
            return None
        pos = np.concatenate(positions)
        energy = np.concatenate(powers)
        flux = energy.max(axis=1)
        keep = flux > 1e-14
        if not keep.any():
            return None
        pos, energy, flux = pos[keep], energy[keep], flux[keep]
        if len(pos) > LIGHTS:
            cdf = np.cumsum(flux)
            # One position per equal-power interval. The ratio compensates
            # for the selection probability even for strongly coloured sparks.
            xi = (np.arange(LIGHTS) + stratum) * (cdf[-1] / LIGHTS)
            idx = np.searchsorted(cdf, xi)
            pos = pos[idx]
            energy = energy[idx] * (cdf[-1] / LIGHTS / flux[idx])[:, None]
        return pos, energy.astype("f4")

    def all(self, frame):
        packets = [s.packet(frame) for s in self.sources.values() if s.spec.start <= frame < s.until]
        if not packets:
            return np.empty((0, STRIDE), np.float32)
        data = np.concatenate(packets)
        if len(data) > self.capacity or not np.isfinite(data).all():
            raise ValueError("invalid particle packet")
        return data

    def packet(self, frame, eye, ahead, data=None):
        """Back to front. Stable source IDs break ties independently of the input order."""
        if data is None:
            data = self.all(frame)
        depth = (data[:, :3] - eye) @ ahead
        indices = np.argsort(-depth, kind="stable")
        return data[indices[depth[indices] + data[indices, 3] > 0]]

    def inspect(self, frame):
        result = {}
        for name, source in self.sources.items():
            data = source.packet(frame)
            row = dict(
                kind=source.spec.kind,
                live=len(data),
                emitting=source.spec.start <= frame < source.spec.stop,
                origin_m=source.transform(frame)[:3, 3],
            )
            if len(data):
                if source.spec.light_gain:
                    row["projected_emission"] = spark_energy(data, source.spec.light_gain).sum(0)
                row.update(
                    centroid_m=data[:, :3].mean(axis=0),
                    lower_m=(data[:, :3] - data[:, 3:4]).min(axis=0),
                    upper_m=(data[:, :3] + data[:, 3:4]).max(axis=0),
                )
            result[name] = row
        return result
