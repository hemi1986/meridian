"""Directional wind waves. One metric spectrum for mesh, fragment shading and probes."""

import math

import numpy as np

# Wavelength (m), heading relative to horizontal wind (deg), peak slope.
# The first bands also move the rasterized surface. Short bands perturb
# the normal only. The analytic slope is never applied twice.
BANDS = (
    (4.27, 4, 0.0115),
    (2.919, 31, 0.0146),
    (2.053, -24, 0.0168),
    (1.468, 9, 0.0191),
    (1.127, 57, 0.0105),
    (0.879, -45, 0.0157),
    (0.713, -9, 0.0206),
    (0.592, 23, 0.0164),
    (0.472, 82, 0.0097),
    (0.381, -28, 0.0198),
    (0.306, 27, 0.0217),
    (0.243, -19, 0.0230),
    (0.188, 47, 0.0144),
    (0.158, -67, 0.0169),
    (0.126, 8, 0.0232),
    (0.097, 28, 0.0196),
    (0.082, -39, 0.0184),
    (0.063, 17, 0.0161),
    (0.046, -54, 0.0128),
    (0.037, 28, 0.0141),
    (0.026, -4, 0.0135),
    (0.019, 67, 0.0126),
)
LONG = 8


def spectrum():
    data = []
    for length, degrees, slope in BANDS:
        k = math.tau / length
        theta = math.radians(degrees)
        # Fresh water. Deep-water gravity plus capillary dispersion.
        omega = math.sqrt(k * (9.81 + 7.3e-5 * k * k))
        data.append((k * math.cos(theta), k * math.sin(theta), omega, slope / k))
    return np.array(data)


def header():
    """Only specialize the two surface stages and the matching depth stage."""
    rows = ",\n".join("vec4(" + ",".join(f"{n:.10e}" for n in band) + ")" for band in spectrum())
    return (
        "#define LAKE_WATER\n"
        f"const int waveCount={len(BANDS)}, longCount={LONG};\n"
        f"const vec4 waves[waveCount]=vec4[waveCount](\n{rows});\n"
    )


def evaluate(xz, t, chop=1.0, phase=0.0, wind=(0.0, 0.0), long=False):
    """Unfiltered displacement and derivatives in metres for orientation/scale checks."""
    band = spectrum()[: LONG if long else len(BANDS)]
    axis = np.array(wind, dtype=float)
    length = np.linalg.norm(axis)
    axis = axis / length if length > 0.001 else np.array([1.0, 0.0])
    k = band[:, :2] @ np.array([axis, [-axis[1], axis[0]]])
    i = np.arange(len(band), dtype=float) + 1.0
    phi = (
        np.asarray(xz) @ k.T
        - np.asarray(t)[..., None] * band[:, 2]
        + np.asarray(phase)[..., None] * (1.0 + i * 0.379)
        + i * i * 2.137
    )
    a = np.asarray(chop)[..., None] * band[:, 3]
    height = (np.sin(phi) * a).sum(axis=-1)
    grad = (np.cos(phi) * a) @ k
    return height, grad


def waterline(triangles, level):
    """Half-open horizontal slice. Tangency at a single point creates no edge."""
    p = np.asarray(triangles, dtype=np.float64)
    below = p[:, :, 1] <= level
    cuts = below != np.roll(below, -1, axis=1)
    i, j = np.nonzero(cuts)
    a = p[i, j]
    b = p[i, (j + 1) % 3]
    t = (level - a[:, 1]) / (b[:, 1] - a[:, 1])
    q = a + t[:, None] * (b - a)
    q[:, 1] = level
    segments = q.reshape(-1, 2, 3)
    return segments[np.linalg.norm(segments[:, 1] - segments[:, 0], axis=1) > 1.0e-6]


def contour_tree(segments):
    """Stackless bounds over the fixed waterline contours, packed as two vec4 per record."""
    output = []

    def visit(s):
        start = len(output)
        node = np.zeros((2, 4), dtype="f")
        output.append(node)
        node[0, :3] = np.min(s, axis=(0, 1))
        node[1, :3] = np.max(s, axis=(0, 1))
        if len(s) <= 7:
            node[1, 3] = len(s)
            for q in s:
                pair = np.zeros_like(node)
                pair[:, :3] = q
                output.append(pair)
        else:
            centers = s.mean(1)
            order = np.argsort(centers[:, np.ptp(centers, axis=0).argmax()], kind="stable")
            m = len(s) // 2
            visit(s[order[:m]])
            visit(s[order[m:]])
        node[0, 3] = len(output) - start

    if len(segments):
        visit(np.asarray(segments))
    return np.asarray(output, dtype="f").reshape(-1, 2, 4)


def contacts(world):
    """Slice the batched solid geometry once per rest plane. Moving figures are excluded."""
    from .generators.finishes import LAKE

    lake = world.v[:, 11] == LAKE
    if not lake.any():
        return contour_tree([])
    wet = world.v[lake, :3]
    levels = np.unique(wet[:, 1])
    low = wet.min(0)
    high = wet.max(0)
    segments = []
    # Restrict the expensive edge intersections to faces meeting a rest level.
    for block in range(0, len(world.f), 65536):
        f = world.f[block : block + 65536]
        f = f[~lake[f[:, 0]]]
        if len(f) == 0:
            continue
        p = world.v[f, :3]
        lo = p.min(1)
        hi = p.max(1)
        possible = (lo <= high + 0.25).all(1) & (hi >= low - 0.25).all(1)
        if not possible.any():
            continue
        for y in levels[(levels >= lo[:, 1].min()) & (levels < hi[:, 1].max())]:
            crossing = possible & (lo[:, 1] <= y) & (hi[:, 1] > y)
            if crossing.any():
                segments.append(waterline(p[crossing], float(y)))
    return contour_tree(np.concatenate(segments) if segments else [])
