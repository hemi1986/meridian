"""An anchored leak and a shallow film on a sloping floor, in SI units.

The surface is sampled on the world's clock. Staggered discharges are shared
by adjacent cells. One open edge drains the patch. All other edges are closed.
The bed is hydraulic relief within the floor's finish, like the expansion
joints. Its millimetre-scale height never displaces the solid collision mesh.
"""

import math
from collections import OrderedDict

import numpy as np

GRAVITY = 9.81
HZ = 96
DT = 1.0 / HZ


def ramp(t):
    x = max(0.0, min(1.0, t))
    return x * x * (3 - 2 * x)


def discharge(t, duration):
    """Fraction of the nominal stream crossing the nozzle at source age t."""
    gate = ramp(t / 0.043) * ramp((duration - t) / 0.127)
    return gate * (1 + 0.17 * math.sin(t * 11) + 0.09 * math.sin(t * 28) + 0.045 * math.sin(t * 53))


class Runoff:
    """Finite-volume local inertial flow with a donor limiter at drying fronts."""

    @classmethod
    def from_rig(cls, rig):
        config = rig.scene.environment.runoff
        source = rig.matrices(0)[config.source][:3, 3]
        return cls(config, source, rig.scene.seed)

    def __init__(self, spec, source, seed):
        self.spec = spec
        self.source = np.asarray(source, dtype=float)
        self.drain = np.asarray(spec.drain, dtype=float)
        delta = (self.drain - self.source)[[0, 2]]
        length = self.distance = float(np.linalg.norm(delta))
        drop = self.drop = self.source[1] - self.drain[1]
        if not (0.04 <= drop <= 8 and 0.18 <= length <= 8):
            raise ValueError(f"{spec.source}: use a drop of 0.04–8 m and a drain 0.18–8 m away in XZ")
        self.course = delta / length
        self.span = length
        self.axis = self.course
        self.offset = 0.0
        if spec.drain_normal is not None:
            # Keep the whole open edge parallel to the lip. The bed can then
            # guide the water diagonally across the grid, without shearing it.
            self.axis = np.array(spec.drain_normal) / math.hypot(*spec.drain_normal)
            length = self.distance = float(delta @ self.axis)
            self.offset = float(delta @ (self.axis[::-1] * [1, -1]))
            if length < 0.18 or abs(self.offset) > 0.48 * spec.width:
                raise ValueError(
                    f"{spec.source}: point drain_normal downstream with at least 0.18 m "
                    "normal spacing and lateral shift up to 48% of width"
                )
        self.side = self.axis[::-1] * [1, -1]
        self.rate = spec.flow_l_s * 0.001
        self.velocity = self.rate / (math.pi * (spec.bore_mm * 0.0005) ** 2)
        self.flight = 2 * drop / (math.sqrt(self.velocity**2 + 2 * GRAVITY * drop) + self.velocity)
        dx = self.dx = max(0.0085, spec.width / 180, length / 185)
        self.nx = 2 * math.ceil(spec.width * 0.5 / dx) + 1
        self.ny = math.ceil((length + 0.4 * spec.width) / dx) + 1
        self.start = np.array([0.5 * (self.offset - (self.nx - 1) * dx), length - (self.ny - 1) * dx])
        x, y = np.meshgrid(self.start[0] + np.arange(self.nx) * dx, self.start[1] + np.arange(self.ny) * dx)
        self.bed = self.terrain(seed, x, y)
        # Integrate the inlet over a few cells. Normalize after sampling, so
        # reducing the resolution cannot add or take away a litre of water.
        r2 = x * x + y * y
        footprint = np.exp(-r2 / max(1.8 * dx, 0.020) ** 2)
        self.inlet = footprint / (footprint.sum() * dx**2)
        self.impact = np.exp(-r2 / max(2.4 * dx, 0.032) ** 2)
        self.checkpoints = OrderedDict()
        self.reset()

    def terrain(self, seed, x, y):
        """A low runnel in a rough slab. Positive y heads towards the grate."""
        rng = np.random.default_rng([seed, 62031])
        phase = rng.uniform(-np.pi, np.pi, 13)
        width = self.spec.width
        s = y / self.distance
        center = width * (0.061 * np.sin(6.7 * s) - 0.021 * np.sin(12 * s)) * np.sin(s * np.pi)
        center += self.offset * np.clip(s, 0.0, 1.0)
        width_factor = 0.207 + 0.042 * np.cos(s * 9.5 + phase[0]) + 0.053 * np.sin(16 * s + phase[1])
        erosion = (x - center) / (width * width_factor)
        channel = 0.004 * erosion**2 + 0.0013 * erosion**4
        bed = -self.spec.slope * y + channel + 0.036 * np.maximum(0, -y) ** 2 / width
        for i, size in enumerate((0.63, 0.43, 0.27, 0.198, 0.134, 0.093, 0.077, 0.056, 0.043, 0.028)):
            angle = 0.62 + i * 2.4
            argument = x * math.cos(angle) + y * math.sin(angle)
            bed += (0.00088 * 0.814**i) * np.sin(argument * (2 * math.pi / size) + phase[i + 2])
        # Prevent a straight artificial dam at the back and the sides.
        bed += 0.033 * np.clip((np.abs(x - 0.5 * self.offset) / width - 0.365) / 0.135, 0, 1) ** 2
        bed += 0.026 * np.clip((-y / width - 0.22) / 0.17, 0, 1) ** 2
        return bed

    def reset(self):
        self.step = 0
        self.depth = np.zeros_like(self.bed)
        self.damp = np.zeros_like(self.bed)
        self.qx = np.zeros((self.ny, self.nx - 1))
        self.qy = np.zeros((self.ny - 1, self.nx))
        self.fed = self.drained = 0.0

    def state(self):
        # The integrator never mutates old arrays. Checkpoints may share them.
        return (self.step, self.depth, self.damp, self.qx, self.qy, self.fed, self.drained)

    def restore(self, snapshot):
        self.step, self.depth, self.damp, self.qx, self.qy, self.fed, self.drained = snapshot

    def flux(self, old, a, b, sa, sb, drop):
        # Water cannot cross a high dry sill. Semi-implicit drag damps the
        # thinnest films more strongly, while leaving inertia in deeper pools.
        h = np.maximum(0.0, np.maximum(sa, sb) - np.maximum(a, b))
        drag = 1 + DT * (1.15 + 0.000006 / (h + 0.00055) ** 2)
        q = (old + (GRAVITY * DT / self.dx) * h * drop) / drag
        cap = h * min(0.65, 0.46 * self.dx / DT)
        return np.clip(q, -cap, cap)

    def advance(self):
        age = (self.step + 0.5) * DT - self.flight
        q = self.rate * discharge(age, self.spec.duration_s)
        volume = q * DT
        h = self.depth + self.inlet * volume
        level = self.bed + h
        pressure = level + self.impact * (0.0037 * q / self.rate)
        qx = self.flux(
            self.qx,
            self.bed[:, :-1],
            self.bed[:, 1:],
            level[:, :-1],
            level[:, 1:],
            pressure[:, :-1] - pressure[:, 1:],
        )
        qy = self.flux(
            self.qy, self.bed[:-1], self.bed[1:], level[:-1], level[1:], pressure[:-1] - pressure[1:]
        )
        out = h[-1] * np.sqrt(GRAVITY * h[-1])
        outgoing = np.zeros_like(h)
        outgoing[:, :-1] += np.maximum(0.0, qx)
        outgoing[:, 1:] -= np.minimum(0.0, qx)
        outgoing[:-1] += np.maximum(0.0, qy)
        outgoing[1:] -= np.minimum(0.0, qy)
        outgoing[-1] += out
        # Limit the sum of ALL outgoing edges at once. Each face keeps a
        # single conservative flux, including at the wet/dry interface.
        share = np.minimum(1.0, (self.dx / DT) * h / np.maximum(1e-22, outgoing))
        qx *= np.where(qx >= 0.0, share[:, :-1], share[:, 1:])
        qy *= np.where(qy >= 0.0, share[:-1], share[1:])
        out *= share[-1]
        scale = DT / self.dx
        h[:, :-1] -= qx * scale
        h[:, 1:] += qx * scale
        h[:-1] -= qy * scale
        h[1:] += qy * scale
        h[-1] -= out * scale
        self.depth = np.maximum(0.0, h)
        self.damp = np.maximum(self.damp * math.exp(-DT / 17), np.minimum(1.0, h / 0.00042))
        self.qx, self.qy = qx, qy
        self.fed += volume
        self.drained += out.sum() * DT * self.dx
        self.step += 1

    def seek(self, step):
        if self.step > step:
            candidates = [s for s in self.checkpoints if s <= step]
            if candidates:
                self.restore(self.checkpoints[max(candidates)])
            else:
                self.reset()
        while self.step < step:
            self.advance()
            if self.step % HZ == 0:
                self.checkpoints[self.step] = self.state()
                while len(self.checkpoints) > 8:
                    self.checkpoints.popitem(last=False)

    def time(self, seconds):
        # A stopped outlet leaves a damp imprint. Limit work for long edits.
        age = seconds - self.spec.start_s
        return max(0.0, min(age, self.spec.duration_s + self.flight + 30.0)) * HZ

    def surface(self):
        level = self.bed + self.depth
        sy, sx = np.gradient(level, self.dx)
        return np.stack((self.depth, sx, sy, self.damp), axis=2).astype("f4")

    def balance(self):
        return dict(
            inlet_l=float(self.fed * 1000),
            drain_l=float(self.drained * 1000),
            retained_l=float(self.depth.sum() * self.dx**2 * 1000),
        )
