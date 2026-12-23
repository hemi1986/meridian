"""A metric street viewed from a window.

The near edge of the paving is the local XY plane. All the buildings,
paving and foliage are on its -Z side. The pavement elevation is y=0.
"""

from ..geo import *
from . import civic, grove
from .finishes import CONCRETE, PAVER, ZINC
from .hardware import CABIN, GLASS


def windows(v, bays, floors, night, seed):
    """Treat all four panes of a bay as one apartment. Preserve the actual blinds."""
    if not night:
        return
    rng = random.Random(seed)
    # The window glass of town_bay is in front of its reveal. Leave
    # dormers, awnings, frames, railings and curtains in the same mesh.
    glass = np.flatnonzero((v[:, 11] == GLASS) & (v[:, 2] > 0.1))
    u, y = v[glass, :2].T
    column = np.rint(u / 2.86 + (bays - 1) * 0.5).astype(int)
    row = np.rint((y - 1.723) / 3.352).astype(int)
    for j in range(floors):
        # One temperature per room rather than independent sparkling panes.
        for i in range(bays):
            if (i * 3 + j * 7) % 9 != 4 and rng.random() > 0.235:
                continue
            use = glass[(column == i) & (row == j)]
            v[use, 11] = CABIN
            v[use, 8:11] = tint(rng.choice(("e0b583", "d98e5a", "efc589", "b3bec2")), rng.uniform(0.56, 1))
            v[use, 6:8] = (v[use, :2] - [(i - (bays - 1) * 0.5) * 2.86, 1.723 + j * 3.352]) / [
                1.384,
                2.16,
            ] + 0.5


def court(length, distance, floors, leaf, wall, roof, trim, trees, night):
    # A full row with a varying skyline. Recess adjacent blocks slightly to
    # keep their gutters from cutting each other.
    bays = round((length + 22) / 2.86)
    blocks = 2 if bays <= 14 else 3
    x = -bays * 2.86 * 0.5
    for i in range(blocks):
        n = bays // blocks + int(i < bays % blocks)
        levels = floors - int(i % 2 == 0)
        house = template(civic.block, n, levels, colorvar(wall, 0.16), trim, roof, False)
        windows(house[0], n, levels, night, random.getrandbits(64))
        with tr([x + n * 1.43, 0, -distance - (i % 2) * 0.871]):
            world.reuse(house)
        x += n * 2.86
    span = 2.86 * bays + 0.25
    box([0, -0.084, -distance / 2 - 0.65], [span, 0.168, distance + 1.3], PAVER, "877565", step=1.392)
    for s in (-1, 1):
        z = -distance / 2 + s * 2.041
        box([0, 0.046, z], [span, 0.092, 0.215], CONCRETE, "ad9d8c", step=1.976)
        box([0, 0.006, z - s * 0.195], [span, 0.012, 0.121], ZINC, "565555", step=1.973)
    if trees:
        # Fixed root positions keep the crown away from the shooting wall.
        for x, z, h, r, count in (
            (-3.81, -distance * 0.5 + 2.996, 7.6, 2.5, 1940),
            (2.31, -distance * 0.5 - 2.993, 8.734, 2.794, 2050),
        ):
            with tr([x, 0, z], RY(rr(0, tau))):
                grove.tree(h, r, 2.23, count, leaf, "564536", False)
