"""Modular garden hall with actual openings and separately traced glazing."""

from pydantic import Field

from ..geo import *
from ..spec import Color, Pane, Pose, Record
from .atelier import Level, scar
from .finishes import ENAMEL, MASONRY, PAVER, STEELWORK, ZINC
from .landscape import shrubs_at
from .rural import tendril

OPENING = 1.86


class Conservatory(Record):
    width: float = Field(9.1, ge=6, le=36)
    depth: float = Field(15.6, ge=6, le=40)
    height: float = Field(6.2, ge=3.4, le=12)
    frame: Color = "456859"
    wall: Color = "a18d6a"
    leaf: Color = "465a23"
    wear: Level = 0.62
    wet: Level = 0.72
    growth: Level = 0.53


def arch(width, height):
    spring = max(2.57, height * 0.47)
    a = np.linspace(-pi / 2, pi / 2, 15)
    return coord(width / 2 * np.sin(a), spring + (height - spring) * np.cos(a), np.zeros_like(a))


def marks(p):
    z = p.depth / 2
    return dict(
        door=Pose(pos=(0, 1.29, z)),
        inside=Pose(pos=(0, 0.97, 0)),
        threshold=Pose(pos=(0, 0, z)),
        roof=Pose(pos=(0, p.height, 0)),
        sign=Pose(pos=(-1.129, 1.79, z + 0.12)),
    )


def panels(p, name):
    """Same common joints as the metalwork. Gaps are stable across different shots."""
    profile = arch(p.width, p.height)
    count = ceil(p.depth / 2.1)
    pitch = p.depth / count
    options = dict(attach=name, roughness=0.024 + 0.081 * p.wear, residue=p.wear * 0.71, beads=p.wet * 0.72)
    for i in range(count):
        z = -p.depth / 2 + (i + 0.5) * pitch
        for j, (a, b) in enumerate(zip(profile, profile[1:])):
            if (i * 397 + j * 67 + 11) % 31 < p.wear * 7:
                continue
            delta = b - a
            # X is the chord, Y runs along Z. The normal faces out.
            yield Pane(
                **options,
                pos=(a + b) / 2 + z * Z,
                size=(np.linalg.norm(delta) - 0.02, pitch - 0.037),
                rot=(90, 0, degrees(atan2(delta[1], delta[0]))),
            )
        h = profile[0, 1]
        for s in (-1, 1):
            if (i * 83 + s * 73) % 17 < p.wear * 2:
                continue
            yield Pane(
                **options,
                pos=(s * p.width / 2, (h + 0.61) / 2, z),
                rot=(0, 90 * s, 0),
                size=(pitch - 0.04, h - 0.61),
            )
    for s in (-1, 1):
        for j in (-1, 1):
            width = (p.width - OPENING) / 2
            yield Pane(
                **options,
                pos=((OPENING + width) / 2 * j, 1.543, s * p.depth / 2),
                size=(width - 0.074, 1.846),
                rot=(0, 0, 0),
            )
        if s == -1:
            yield Pane(**options, pos=(0, 1.27, -p.depth / 2), size=(OPENING - 0.048, 2.48))


def house(width, depth, height, frame, wall, leaf, wear, wet, growth):
    profile = arch(width, height)
    count = ceil(depth / 2.1)
    w, d = width / 2, depth / 2
    h = profile[0, 1]
    box((0, -0.084, 0), (width + 0.18, 0.164, depth + 0.1), MASONRY, tint(wall, 0.53))
    # A level walkway with variation at the joints and damp margins.
    rows, cols = ceil(depth / 0.61), ceil(width / 0.51)
    for j in range(rows):
        for k in range(cols):
            x = (k + 0.5) * width / cols - w
            z = (j + 0.5) * depth / rows - d
            shade = 0.79 + 0.176 * cos(x * 0.61) - wet * rr(0.01, 0.24)
            box(
                (x, -0.014, z),
                (width / cols - 0.004, 0.028, depth / rows - 0.004),
                PAVER,
                tint(wall, shade),
            )
    for i in range(count + 1):
        z = -d + i * depth / count
        main = i % 2 == 0 or i == count
        span = 0.071 if main else 0.037
        for a, b in zip(profile, profile[1:]):
            beam(a + z * Z, b + z * Z, span, span + 0.067, ENAMEL, colorvar(frame), up=Z)
        for s in (-1, 1):
            x = s * w
            box((x, h / 2, z), (span + 0.048, h, span), ENAMEL, colorvar(frame))
            if main:
                beam(
                    (x, h - 0.51, z),
                    (x - s * 0.402, h + 0.87, z),
                    0.052,
                    0.073,
                    STEELWORK,
                    tint(frame, 0.778),
                )
                box((x, 0.41, z), (0.18, 0.839, 0.171), ENAMEL, frame)
                for _ in range(round(22 * wear)):
                    u = rr(0.14, 0.79)
                    scar(
                        V(x + rr(-0.066, 0.063), u, z + 0.086),
                        X * rr(0.003, 0.017),
                        Y * rr(0.006, 0.057),
                        STEELWORK,
                        pick(("90491f", "724624", "693913")),
                    )
    for q in profile:
        box(q, (0.059, 0.058, depth + 0.068), ENAMEL, frame)
    for s in (-1, 1):
        box((w * s, 0.303, 0), (0.122, 0.606, depth), MASONRY, wall)
        for y in (0.59, 1.568, h - 0.02):
            box((s * w, y, 0), (0.091, 0.056, depth), ENAMEL, frame)
        for i in range(count):
            box((s * w, h / 2, (i + 0.5) * depth / count - d), (0.036, h, 0.032), ENAMEL, frame)
        with tr(Z * d * s):
            for q in profile:
                if abs(q[0]) < 0.7:
                    continue
                box((q[0], (q[1] + 2.46) / 2, 0), (0.056, q[1] - 2.46, 0.051), ENAMEL, frame)
            for xsign in (-1, 1):
                u = OPENING / 2
                box((u * xsign, 1.254, 0), (0.093, 2.508, 0.147), ENAMEL, frame)
                box(((w + u) / 2 * xsign, 0.306, 0), (w - u, 0.612, 0.13), MASONRY, wall)
                for x in np.linspace(u, w, ceil((w - u) / 0.67) + 1)[1:-1]:
                    box((x * xsign, 1.54, 0), (0.05, 1.91, 0.047), ENAMEL, frame)
            box((0, 2.48, 0), (width, 0.088, 0.086), ENAMEL, frame)
    # A tilted, chipped nameplate. It is intentionally blank until the
    # supplied scene asks for lettering.
    with tr(V(-1.129, 1.79, d + 0.111), RZ(0.109)):
        box(O, (0.393, 0.231, 0.015), ENAMEL, "e3d6af")
        for s in (-1, 1):
            rod(V(s * 0.165, 0, 0.007), V(s * 0.165, 0, 0.018), 0.008, ZINC, frame, caps=True)
    for _ in range(round(108 * growth)):
        z = rr(-d, d)
        a = pick(profile)
        if abs(a[0]) > 1.17:
            tendril(a + Z * z, rr(0.43, min(2.48, a[1] - 0.36)), colorvar(leaf), 19)
    if growth > 0.04:
        for s in (-1, 1):
            plants = [V(s * (w + rr(0.48, 1.36)), -0.117, rr(-d - 1.6, d + 2.01)) for _ in range(27)]
            shrubs_at(plants, [rr(0.62, 2.43) * growth + 0.16 for _ in plants], 114, leaf, "554022")
