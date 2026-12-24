"""Material numbers shared with industrial.glsl.

32..159 belong to the imported glTF table, including scenes that mix a
procedural set with an actor. The dry diffuse fractions below are averages
for secondary rays. Close-up wear is evaluated in object space per sample.
"""

from ..glb import FIRST, MAX_MATERIALS

START = FIRST + MAX_MATERIALS
(
    CAST,
    ENAMEL,
    STEELWORK,
    BRASS,
    COPPER,
    PHENOLIC,
    CONCRETE,
    MASONRY,
    CERAMIC,
    PRISM,
    FASCIA,
    DIAL,
    GUM,
    ZINC,
    PLINTH,
    TEXTILE,
    SCREED,
    PAVER,
    QUAY,
    LEATHER,
    LIVERY,
    ASPHALT,
    PUDDLE,
    CARPAINT,
    LACQUER,
    PORCELAIN,
    BRIGHTWORK,
    VULCANIZED,
    CARDSTOCK,
    TINPLATE,
    HARDWOOD,
    PRESSED,
    SEALER,
    CEDAR,
    SLATE,
    LOAM,
    MOSS,
    REED,
    WASHI,
    TILE_ROOF,
    CURRENT,
    CANOPY,
    STONEWARE,
    LIME,
    LAKE,
    DISTANT,
    PIGMENT,
    HEMP,
    SPUN,
    IGUSA,
    HERI,
    SHIKKUI,
    EARTH,
    LINING,
    JOINERY,
    GLAZE,
    BISCUIT,
    DRINK,
    LEAVES_EDGE,
    BOOKCLOTH,
    FIBRE_PAPER,
    PENCIL_PAINT,
    SHAVED_WOOD,
    OPTICAL_GLASS,
    WET_GLASS,
    MENISCUS,
    BUNTING,
    SKIN,
    SUITING,
    HAIR,
) = range(START, START + 70)

LAST_INSERT = SHAVED_WOOD

DIFFUSE = (
    0.74,
    0.78,
    0.32,
    0.29,
    0.34,
    0.77,
    0.80,
    0.85,
    0.78,
    1.0,
    0.70,
    0.83,
    0.74,
    0.24,
    0.75,
    0.79,
    0.73,
    0.75,
    0.58,
    0.72,
    0.76,
    0.48,
    0.19,
    0.73,
    0.76,
    0.75,
    0.125,
    0.71,
    0.87,
    0.66,
    0.69,
    0.71,
    0.65,
    0.74,  # sawn timber
    0.71,  # rock
    0.78,  # soil
    0.79,  # moss
    0.84,  # woven mat
    0.83,  # paper
    0.67,  # roof tile
    0.16,  # free surface
    0.77,  # flexible leaf
    0.71,  # hand glazed clay
    0.8,  # lime plaster
    0.095,  # still lake, majority of the outgoing light is specular
    0.71,  # far terrain and canopy
    0.61,  # painted timber, exposed to spray
    0.73,  # weathered strands and whipping
    0.73,  # close view with resolved yarn and broken surface fibres
    0.76,  # woven rush
    0.72,  # cloth edging
    0.81,  # interior lime finish
    0.66,  # broken earth and straw
    0.74,  # interior sawn boards
    0.71,  # planed wood, rings and abrasions
    0.74,  # glazed tableware
    0.81,  # exposed ceramic body
    0.44,  # opaque return from a liquid, before tint
    0.81,  # trimmed sheets
    0.69,  # book binding
    0.82,  # pressed paper
    0.63,  # lacquer on a wood-cased pencil
    0.77,  # freshly cut wood
    0.0,  # air / glass, tint stores transmission
    0.0,  # glass / liquid, tint stores liquid transmission
    0.0,  # free liquid surface
    0.74,  # deformable printed cloth
    0.69,  # exposed skin on extras
    0.76,  # tailored wool and cotton
    0.53,  # hair
)

SURFACES = {
    "cast": CAST,
    "enamel": ENAMEL,
    "steelwork": STEELWORK,
    "brass": BRASS,
    "copper": COPPER,
    "phenolic": PHENOLIC,
    "concrete": CONCRETE,
    "masonry": MASONRY,
    "ceramic": CERAMIC,
    "fascia": FASCIA,
    "gum": GUM,
    "zinc": ZINC,
    "plinth": PLINTH,
    "textile": TEXTILE,
    "paver": PAVER,
    "quay": QUAY,
    "leather": LEATHER,
    "livery": LIVERY,
    "asphalt": ASPHALT,
    "puddle": PUDDLE,
    "carpaint": CARPAINT,
    "lacquer": LACQUER,
    "porcelain": PORCELAIN,
    "brightwork": BRIGHTWORK,
    "vulcanized": VULCANIZED,
    "cardstock": CARDSTOCK,
    "tinplate": TINPLATE,
    "hardwood": HARDWOOD,
    "pressed": PRESSED,
    "cedar": CEDAR,
    "slate": SLATE,
    "loam": LOAM,
    "moss": MOSS,
    "reed": REED,
    "washi": WASHI,
    "roof_tile": TILE_ROOF,
    "stoneware": STONEWARE,
    "lime": LIME,
}


# Dedicated slots with a physical successor. Do not recolour unclassified
# paints, brushed metals, masonry, printed text, water or any emissive mesh.
RECOAT = {
    "chrome": "brightwork",
    "gum": "vulcanized",
    "carpaint": "lacquer",
    "enamel": "porcelain",
    "livery": "pressed",
    "walnut": "hardwood",
}


def defaults(slots):
    return {k: v for k, v in RECOAT.items() if k in slots}


# Analytic box fillets are only applicable to opaque solid stock. Keep
# emissive cards, glass, lettering and calibrated floor patches unmodified.
def edge_surfaces():
    from . import hardware as hw

    return frozenset(
        (
            hw.PAINT,
            hw.STEEL,
            hw.ALLOY,
            hw.BRUSH,
            hw.CHROME,
            hw.WALNUT,
            hw.COAT,
            CAST,
            ENAMEL,
            STEELWORK,
            BRASS,
            COPPER,
            PHENOLIC,
            FASCIA,
            GUM,
            ZINC,
            LEATHER,
            LIVERY,
            CARPAINT,
            LACQUER,
            PORCELAIN,
            BRIGHTWORK,
            VULCANIZED,
            CARDSTOCK,
            TINPLATE,
            HARDWOOD,
            PRESSED,
        )
    )


def curvature(vertices, triangles):
    """Signed normal curvature at rest, saturated for rolled metal edges.

    Estimate dn/ds along each edge. Ignore mismatches across unwelded sheets
    and tiny angles below float32 precision. Splitting a bevel into more steps
    preserves the measured radius. A saddle can have both signs. Long, flat
    triangles contribute zero, even when the object is very small.
    """
    import numpy as np

    positive = np.zeros(len(vertices), np.float32)
    negative = np.zeros_like(positive)
    for first in range(0, len(triangles), 32768):
        faces = triangles[first : first + 32768]
        stock = vertices[faces[:, 0], 11]
        use = (stock >= LACQUER) & (stock <= PRESSED)
        if not np.any(use):
            continue
        i = faces[use]
        j = i[:, [1, 2, 0]]
        dp = vertices[j, :3] - vertices[i, :3]
        dn = vertices[j, 3:6] - vertices[i, 3:6]
        ds2 = np.einsum("...i,...i->...", dp, dp)
        scalar = np.einsum("...i,...i->...", dp, dn)
        k = scalar / np.maximum(ds2, 4.0e-11)
        # 50% response at 18 mm radius. Millimetre lips approach one.
        bend = k / (55.55556 + np.abs(k))
        for end in (i, j):
            np.maximum.at(positive, end, bend)
            np.minimum.at(negative, end, bend)
    return positive + negative


def slots(kinds):
    """Discover usable inputs from the actual generated variant."""
    from typing import get_args

    from ..spec import SourceFinish

    lookup = {material(k): k for base in get_args(SourceFinish) for k in get_args(base)}
    return {lookup[n]: int(n) for n in kinds if n in lookup}


def substitute(v, mapping):
    """Map all sources simultaneously so swapping two materials also works."""
    import numpy as np

    original = v[:, 11].copy()
    available = slots(np.unique(original))
    for name, target in mapping.items():
        if name not in available:
            raise ValueError(
                f"finish_map: no {name} on this part. Available: {', '.join(available) or 'none'}"
            )
        v[original == available[name], 11] = SURFACES[target]


def material(name):
    if name in SURFACES:
        return SURFACES[name]
    from . import hardware

    return getattr(hardware, name.upper())
