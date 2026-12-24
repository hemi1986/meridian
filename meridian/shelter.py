"""Geometric rain exposure at named parts of a set, in film order.

Cast towards the sky from the centres of the same inclined texels as the
renderer. Static blockers can be shared across the full duration of a rule.
"""

import numpy as np

from .geo import unit
from .light import accel
from .rain import field
from .scout import trace


def samples(rule, spec):
    projection, shape, footprint = field(spec)
    nx, nz = rule.grid
    center = np.asarray(rule.center)
    span = np.array([rule.size[0], 0, rule.size[1]])
    if np.any(np.abs(center - spec.center) + span / 2 > np.asarray(spec.size) * 0.5 + 1e-8):
        raise ValueError(f"{rule.id}: measure inside the rain volume. Outside does not prove shelter")
    cells = np.array(np.meshgrid((np.arange(nx) + 0.5) / nx, (np.arange(nz) + 0.5) / nz)).reshape(2, -1).T
    sites = np.tile(center, (len(cells), 1))
    sites[:, ::2] += (cells - 0.5) * span[::2]
    uv = (sites @ projection[:2, :3].T + projection[:2, 3]) * 0.5 + 0.5
    pixels = np.minimum(np.maximum(np.floor(uv * shape), 0), np.subtract(shape, 1)).astype(int)
    starts = sites.copy()
    starts[:, ::2] += ((pixels + 0.5) / shape - uv) * footprint
    direction = unit(np.array([-spec.wind[0], spec.speed, -spec.wind[1]]))
    return starts, direction, pixels, shape


def glass_cover(samples, direction, transform, pane, limit):
    """Intersection with a rigid rounded rectangle. Its local normal is +Z."""
    local = transform[:3, :3]
    d = direction @ local
    if abs(d[2]) < 1e-9:
        return np.zeros(len(samples), bool)
    start = (samples - transform[:3, 3]) @ local
    t = -start[:, 2] / d[2]
    hit = start[:, :2] + t[:, None] * d[:2]
    excess = np.maximum(0, np.abs(hit) - np.asarray(pane.size) * 0.5 + pane.corner)
    return (t > 1e-4) & (t <= limit) & (np.sum(excess**2, axis=1) <= pane.corner**2 + 1.0e-12)


class Coverage:
    def __init__(self, p, rule, cache):
        e = p.scene.environment
        if not e.rain:
            raise ValueError(f"{rule.id}: set needs a rain volume")
        if p.rig.plates or p.rig.deformers or any(m.masked for m in p.materials):
            raise ValueError(f"{rule.id}: use rigid geometry without imported cutouts for rain tests")
        p.compile()
        self.rule = rule
        self.spec = e.rain
        self.starts, self.sky, self.pixels, self.resolution = samples(rule, self.spec)
        self.rays = np.broadcast_to(self.sky, self.starts.shape).copy()
        self.limit = (self.spec.center[1] + self.spec.size[1] * 0.5 + 256 - rule.center[1]) / self.sky[1]
        self.static = np.ones(len(self.starts), bool)
        self.moving = []
        for name, mesh in p.draws.items():
            entry = (mesh.key, id(p))
            if entry not in cache:
                cache[entry] = accel(mesh, p.cache, p.materials)
            tree = cache[entry]
            if name == "@world":
                self.static &= trace(tree, None, self.starts, self.rays) > self.limit
            else:
                self.moving.append((name, tree))
        self.panes = p.rig.panes
        self.count = np.zeros(len(self.static), np.int32)
        self.frames = 0

    def measure(self, poses):
        exposed = self.static.copy()
        for name, tree in self.moving:
            if not exposed.any():
                break
            exposed[exposed] = (
                trace(tree, poses[name], self.starts[exposed], self.rays[exposed]) > self.limit
            )
        for pane, local in self.panes:
            m = poses[pane.attach] @ local if pane.attach else local
            exposed &= ~glass_cover(self.starts, self.sky, m, pane, self.limit)
        self.count += exposed
        self.frames += 1
        return float(exposed.mean())

    def report(self):
        nx, nz = self.rule.grid
        return dict(
            wind=self.spec.wind,
            speed=self.spec.speed,
            shape=self.resolution,
            cells=nx * nz,
            texels=len(np.unique(self.pixels, axis=0)),
            frames=self.frames,
            always_open=int(np.count_nonzero(self.count == self.frames)),
            always_dry=int(np.count_nonzero(self.count == 0)),
            open_frames=self.count.reshape(nz, nx).tolist(),
        )


def chart(test):
    """In plan, X increases to the right, and Z down the page."""
    data = test["rain"]
    nx, nz = test["rule"]["grid"]
    w, h = test["rule"]["size"]
    x, y, z = test["rule"]["center"]
    pitch = min(718 / w, 325 / h)
    width, height = w * pitch, h * pitch
    left = (800 - width) * 0.5
    top = 31
    cells = []
    for j, row in enumerate(data["open_frames"]):
        for i, count in enumerate(row):
            fraction = count / data["frames"]
            color = "#293439" if not count else "#61c5e1" if fraction == 1 else "#e6ac64"
            cx = x + w * ((i + 0.5) / nx - 0.5)
            cz = z + h * ((j + 0.5) / nz - 0.5)
            cells.append(
                f'<rect x="{left + width * i / nx:.3f}" y="{top + height * j / nz:.3f}" '
                f'width="{width / nx:.3f}" height="{height / nz:.3f}" fill="{color}" stroke="#0d141a" stroke-width=".7">'
                f"<title>X {cx:.3f} · Z {cz:.3f} · {count} / {data['frames']} offen</title></rect>"
            )
    return (
        f'<svg class="map" viewBox="0 0 800 {height + 81:.2f}" role="img" aria-label="Regenschutz im Grundriss">'
        f'<g font-family="monospace" font-size="13" fill="#b9c9d4">'
        f'<text x="20" y="21">X → &nbsp; Z ↓ &nbsp; Y = {y:g} m</text>'
        f'<text x="780" y="21" text-anchor="end">{w:g} × {h:g} m &nbsp; Wind X/Z {data["wind"][0]:g} / {data["wind"][1]:g} m/s</text>'
        + "".join(cells)
        + f'<text x="20" y="{height + 60:.2f}"><tspan fill="#7e9199">■</tspan> Geschützt</text>'
        + f'<text x="250" y="{height + 60:.2f}"><tspan fill="#e6ac64">■</tspan> Zeitweise offen</text>'
        + f'<text x="590" y="{height + 60:.2f}"><tspan fill="#61c5e1">■</tspan> Immer offen</text></g></svg>'
    )
