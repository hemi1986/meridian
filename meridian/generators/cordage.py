"""A three-strand rail with a crossed hitch on the end post. Lengths in metres."""

from math import ceil, cos, pi, sin, tau

import numpy as np

from ..geo import V, X, Y, Z, grid, rgb, rr, tint, tr, tube, unit
from .finishes import HEMP, REED

PILE = 0.099
LAY = 0.102
OFFSET = 0.00736
STRAND = 0.00594
RAD = OFFSET + STRAND
REST = PILE + RAD + 0.00031
FRONT = 0.251


def ramp(t):
    x = np.clip(t, 0.0, 1.0)
    return (3.0 - 2.0 * x) * x * x


def distance(p):
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]


def hitch(span, sag):
    """From the next eye to a hanging end, in a single arclength parameterisation.

    The first and last turns pass below the crossing. Height is continuous in the
    unwrapped cylinder. The intervening turn leaves the cylinder at the crossover.
    """
    t = np.linspace(0.0, 1.0, 1 + ceil(span / 0.008))[:, None]
    # The taut approach stays tangent until clear of the lower turn.
    feed = np.minimum(1.0, t * span / (span - 0.061))
    lead = REST * X * feed * (2 - feed) + Z * span * (1 - t) - Y * sag * (4 * feed * (1 - feed)) ** 2
    # Keep the twist below a quarter radian per edge even on a steep lead.
    dist = distance(lead)
    at = np.linspace(0, dist[-1], 1 + ceil(dist[-1] / 0.004))
    lead = np.stack([np.interp(at, dist, x) for x in lead.T], axis=-1)
    start = FRONT - 0.5 * pi
    stop = tau * 2 + 1.23
    theta = np.linspace(start, stop, 433)[:, None]
    width = 0.56
    high = 0.0319
    level = high * (
        ramp((theta + width) / (2 * width))
        - 2 * ramp((theta - tau + width) / (2 * width))
        + ramp((theta - 2 * tau + width) / (2 * width))
    )
    lift = 0.0281 * ramp((0.839 - np.abs(theta - tau)) / 0.492)
    radius = REST + lift
    a = theta - FRONT
    turns = -radius * (np.sin(a) * X + np.cos(a) * Z) + Y * level
    # Gravity bends the bitter end away from the pole. Its horizontal tangent
    # agrees with the last point on the lower turn.
    d = stop - FRONT
    tangent = -cos(d) * X + sin(d) * Z
    s = np.linspace(0.0, 0.301, 76)[:, None]
    r = 0.031
    bend = np.maximum(0.0, s - 0.063)
    tail = turns[-1] + tangent * (s - bend + r * np.arcsinh(bend / r)) - Y * (np.hypot(bend, r) - r)
    tail += V(-0.005, 0, -0.013) * ramp(s / 0.27) * np.sin(29.0 * s)
    return np.vstack([lead[:-1], turns[:-1], tail])


def transported(path):
    """Rotation-minimising frame with no preferred-axis switch in a bend."""
    tangent = unit(np.gradient(path, axis=0))
    u = np.empty_like(tangent)
    u[0] = unit(np.cross(tangent[0], Y if abs(tangent[0, 1]) < 0.9 else X))
    for j in range(1, len(path)):
        b = tangent[j - 1] + tangent[j]
        u[j] = unit(u[j - 1] - b * (2 * np.dot(u[j - 1], b) / max(1e-12, b @ b)))
    return u, unit(np.cross(tangent, u)), tangent


def three_strands(path):
    u, v, _ = transported(path)
    s = distance(path)[:, None]
    # Spread the last fibres beyond the whipping.
    r = OFFSET * (1.0 + 0.67 * ramp((s - s[-1] + 0.026) / 0.026))
    a = tau * s / LAY + 0.115 * np.sin(s * 9.39) + 0.051 * np.sin(s * 24.1)
    return [path + r * (u * np.cos(a + tau * i / 3) + v * np.sin(a + tau * i / 3)) for i in range(3)]


def fibres(ply, path, c, wear, rng):
    """Some lifted fibres break the silhouette without alpha cards."""
    normal = unit(ply - path)
    tangent = unit(np.gradient(ply, axis=0))
    across = unit(np.cross(normal, tangent))
    t = np.linspace(0, 1, 6)[:, None]
    for j in rng.integers(len(path) // 4, len(path) - 7, size=round(30 + 64 * wear)):
        a = rng.uniform(-1.28, 1.28)
        a0 = cos(a) * normal[j] + sin(a) * across[j]
        b0 = -sin(a) * normal[j] + cos(a) * across[j]
        reach = rng.uniform(0.005, 0.023)
        lift = rng.uniform(0.0008, 0.0057)
        shed = rng.uniform(0.0003, 0.0075)
        bend = rng.uniform(-0.005, 0.005)
        track = (
            ply[j]
            + a0 * (0.00532 + lift * np.sin(t * pi) + shed * t * t)
            + b0 * bend * t
            + tangent[j] * reach * t
        )
        tube(
            track,
            (0.13 + 0.87 * (1 - t[:, 0])) * rng.uniform(0.00014, 0.00038),
            REED,
            tint(c, rng.uniform(0.63, 1.22)),
            3,
            up=b0,
        )
    # The fibres fan out below the last turn of twine.
    t = np.linspace(0, 1, 8)[:, None]
    for _ in range(18):
        d = rng.uniform(0, tau)
        out = normal[-1] * cos(d) + across[-1] * sin(d)
        spread = out * (rng.uniform(0.003, 0.019) * t + 0.004)
        ds = t * rng.uniform(0.009, 0.051)
        q = ply[-1] + spread + ds * tangent[-1] + normal[-1] * rng.uniform(-0.004, 0.003) * np.sin(t * 5.0)
        tube(
            q,
            (1 - 0.85 * t[:, 0]) * rng.uniform(0.00027, 0.00147),
            REED,
            tint(c, rng.uniform(0.46, 1.29)),
            4,
            up=out,
        )


def laid(ply, path, c, wear, phase, rng):
    u, v, _ = transported(ply)
    s = distance(ply)[:, None]
    angle = np.linspace(0.0, tau, 13)[None, :]
    radial = u[:, None] * np.cos(angle)[:, :, None] + v[:, None] * np.sin(angle)[:, :, None]
    # The angle of each yarn follows its own ply, even around the crossing.
    # Slight radial modulation is cut into the cord, never added over its envelope.
    ribs = 5 * angle - tau * s / 0.028 + phase
    r = STRAND * (0.989 + 0.006 * np.sin(203 * s + phase) - 0.024 * (0.5 + 0.5 * np.cos(ribs)))
    pos = ply[:, None] + radial * r[:, :, None]
    normal = unit(
        radial
        + 0.042 * np.sin(ribs)[:, :, None] * np.cross(radial, unit(np.gradient(ply, axis=0))[:, None])
    )
    uv = np.stack(np.broadcast_arrays(angle / tau, s + phase * 0.011), axis=-1)
    # Contact in the gaps, darker against the timber, lighter on exposed fibres.
    exposed = (radial * unit(ply - path)[:, None]).sum(axis=2)
    outer = np.linalg.norm(pos[:, :, [0, 2]], axis=2) - PILE
    surface = (0.72 + 0.28 * ramp((exposed + 0.83) / 1.07)) * (0.66 + 0.34 * ramp(outer / 0.006))
    stain = ramp((np.sin(s * 22 + phase) * 0.72 + np.sin(8.13 * s) * 0.56 - 0.27) / 0.84) * wear
    tones = rgb(c) * surface[:, :, None] * (1.0 - stain[:, :, None] * V(0.29, 0.21, 0.23))
    grid(pos, HEMP, tones, uv, normal)
    fibres(ply, path, c, wear, rng)


def binding(path, cord):
    """Short, dark serving just above the splayed fibres."""
    end = path[-1]
    d = unit(end - path[-2])
    u = unit(np.cross(d, X))
    v = np.cross(d, u)
    a = np.linspace(0.0, tau * 9, 217)[:, None]
    axis = end + (0.00213 * a / tau - 0.051) * d
    spiral = axis + (0.01442 + np.sin(a * 1.77) * 0.00008) * (np.cos(a) * u + np.sin(a) * v)
    tube(spiral, 0.001067, REED, tint(cord, 0.364), 5, up=d, caps=True)


def tie(origin, span, sag, c, wear):
    path = hitch(span, sag)
    rng = np.random.default_rng(int(rr(1, 2**30)))
    with tr(origin):
        for k, ply in enumerate(three_strands(path)):
            laid(ply, path, tint(c, 0.835 + 0.094 * k), wear, k, rng)
        binding(path, c)
