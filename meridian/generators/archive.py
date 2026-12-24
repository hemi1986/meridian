"""A bound case file and a sharpened writing pencil. Dimensions are in metres.

The lettering belongs to the cover. The same outlines are seen by the
preview, primary camera, ray tracer and shadow pass, even in a reflection.
"""

from functools import lru_cache

from pydantic import Field, field_validator

from ..geo import *
from ..spec import Color, Record
from .finishes import (
    BOOKCLOTH,
    BRASS,
    BRIGHTWORK,
    CARDSTOCK,
    DIAL,
    FIBRE_PAPER,
    GUM,
    HARDWOOD,
    LACQUER,
    PENCIL_PAINT,
    PHENOLIC,
    SHAVED_WOOD,
    TINPLATE,
)
from .hardware import stamp
from .letterpress import outlines


class Dossier(Record):
    inscription: str = Field("", max_length=22, pattern=r"^[a-zA-Z0-9ÄÖÜäöüß &'#()+./-]*$")
    wear: float = Field(0.42, ge=0, le=1)
    color: Color = "ae864f"
    paper: Color = "e9dfc2"
    cloth: Color = "304f4a"
    ink: Color = "292527"
    clip: bool = Field(True, strict=True)
    close_detail: bool = Field(False, strict=True, exclude_if=lambda v: not v)

    @field_validator("inscription")
    @classmethod
    def clean_label(cls, value):
        if value.strip() != value or "  " in value:
            raise ValueError("use single spaces inside the printed title")
        return value


class Pencil(Record):
    color: Color = "d29a25"
    wear: float = Field(0.38, ge=0, le=1)
    close_detail: bool = Field(False, strict=True, exclude_if=lambda v: not v)


# Cover faces +Z until the finished folder is laid down on the table.
COVER = 0.01438
TITLE = V(0.009, 0.048, COVER + 0.00052)


@lru_cache(maxsize=128)
def typeset(text):
    """Use physical ink bounds and metal type side bearings, including dots."""
    width = 0.0
    layout = []
    for ch in text:
        if ch == " ":
            width += 0.369
            continue
        coords = np.concatenate([p[:, 0] for p, _ in glyph(ch)]) * 0.87
        layout.append((ch, width + 0.055 - coords.min()))
        width += 0.11 + np.ptp(coords)
    return tuple(layout), float(width)


def title_box(text):
    """Centre, width and cap height for printing and camera checks."""
    _, width = typeset(text)
    height = min(0.014, 0.144 / max(1.0, width))
    return TITLE.copy(), width * height, height


def label_anchors(text):
    center, width, _ = title_box(text)
    return {
        label: (center[0] + x, center[2], -center[1])
        for label, x in (("label", 0), ("label_left", -width * 0.5), ("label_right", width * 0.5))
    }


def diaeresis(ch, face=None, stroke=2):
    basic = "AOUaou"["ÄÖÜäöü".index(ch)]
    letters = outlines(basic, face, stroke) if face is not None else outlines(basic)
    top = max(np.max(path[:, 1]) for g in letters for path in g)
    angle = np.linspace(0, 2 * pi, 13)[:-1]
    dots = tuple(
        (np.stack((x + 0.071 * np.cos(angle), top + 0.189 + 0.068 * np.sin(angle)), axis=1),)
        for x in (-0.183, 0.183)
    )
    return letters + dots


def sharp_s():
    """The small bundled construction font lacks a German sharp s."""
    path = [[-0.41, -0.63], [-0.41, 0.147]]

    def curve(a, b, c):
        t = np.linspace(0, 1, 9)[1:, None]
        path.extend((1 - t) ** 3 * path[-1] + 3 * t * (1 - t) ** 2 * a + 3 * t * t * (1 - t) * b + t**3 * c)

    curve([-0.41, 0.64], [0.337, 0.636], [0.347, 0.229])
    curve([0.35, 0.067], [0.269, 0.014], [0.18, -0.034])
    curve([0.559, -0.157], [0.441, -0.589], [-0.062, -0.486])
    path.append([-0.062, -0.356])
    curve([0.298, -0.411], [0.306, -0.129], [-0.025, -0.103])
    path.append([-0.025, 0.024])
    curve([0.333, 0.074], [0.204, 0.457], [-0.094, 0.354])
    curve([-0.18, 0.33], [-0.226, 0.257], [-0.226, 0.122])
    path.append([-0.226, -0.63])
    return ((np.asarray(path)[::-1],),)


@lru_cache(maxsize=128)
def glyph(ch):
    """Flat ink contours. Preserve counters, dots, case and accents."""
    if ch in "ÄÖÜäöü":
        groups = diaeresis(ch)
    elif ch == "ß":
        groups = sharp_s()
    else:
        groups = outlines(ch)
    shapes = []
    for group in groups:
        points = np.vstack(group)
        ends = np.cumsum([len(x) for x in group], dtype=np.uint32)
        faces = mapbox_earcut.triangulate_float64(points, ends).reshape(-1, 3)
        if not len(faces):
            raise ValueError(f"empty printed outline for {ch!r}")
        shapes.append((points, faces))
    return tuple(shapes)


def imprint(text, ink, wear):
    center, width, h = title_box(text)
    for letter, origin in typeset(text)[0]:
        pos = center + X * (-width * 0.5 + origin * h)
        # Registration varies less than one tenth of a millimetre.
        pos += Y * (h * wear * rr(-0.007, 0.007))
        toner = tint(ink, rr(0.95, 1.02) + 0.08 * wear)
        for pts, f in glyph(letter):
            xy = pts * [h * 0.87, h]
            emit(pos + coord(*xy.T, 0), f, Z, DIAL, toner, xy)


def curl(color, wear, detail, clip):
    """A pressed cover with a sprung corner and a scored hinge."""
    w, h = 0.114, 0.158
    x = np.unique(
        np.r_[np.linspace(-w, w, 38 if detail else 19), [-0.088, -0.0868, -0.0861, -0.085, -0.082]]
    )
    y = np.linspace(-h, h, 47 if detail else 25)
    u, v = np.meshgrid(x, y)
    corner = np.clip((u - 0.063 - v - 0.116) / 0.093, 0, 1)
    edge = (u / w) ** 12 + (v / h) ** 18
    crease = np.exp(-(((u + 0.0861) / 0.00078) ** 2))
    height = (
        COVER
        + wear * (0.009 * corner**2 + 0.00028 * edge * (0.5 + 0.5 * np.sin(107 * u + 37 * v)))
        - 0.00031 * crease
    )
    x_pos = u - 0.00091 * corner**2 * wear
    y_pos = v + 0.0011 * corner**2 * wear
    pos = coord(x_pos, y_pos, height)
    tone = rgb(color) * (1.0 - 0.139 * crease[:, :, None])
    abrasion = wear * np.clip(edge * (0.38 + 0.23 * np.sin(625 * u - 192 * v)), 0, 1)[:, :, None]
    tone += abrasion * (rgb("d1b785") - tone)
    if detail:
        grid(pos, FIBRE_PAPER, tone, uv=(0.0 if clip else 0.375, wear))
    else:
        grid(pos, CARDSTOCK, tone, uv=pos[:, :, :2])
    back = pos - Z * 0.00068
    grid(back, CARDSTOCK, tint(color, 0.82), uv=pos[:, :, :2], flip=True)
    for border in (pos[0], pos[:, -1], pos[-1, ::-1], pos[::-1, 0]):
        edge_strip = np.stack((border - Z * 0.00068, border))
        grid(edge_strip, CARDSTOCK, "baa379")


def printed_slip(paper, wear):
    """Gummed paper, flat over the letters and released at two outer corners."""
    u = np.r_[-0.081, -0.0801, -0.0782, np.linspace(-0.076, 0.076, 27), 0.0782, 0.0801, 0.081]
    v = np.r_[-0.0295, -0.0289, -0.027, np.linspace(-0.026, 0.026, 10), 0.027, 0.0289, 0.0295]
    x, y = np.meshgrid(u, v)
    rim = (np.abs(x) / 0.081) ** 38 + (np.abs(y) / 0.0295) ** 34
    lifted = np.clip((x - 0.078 - 0.72 * (0.0295 - y)) / 0.003, 0, 1)
    fray = np.clip((0.7 * (-0.078 - x) - (0.0295 + y)) / 0.0021, 0, 1)
    z = COVER + 0.00043 + wear * (0.0013 * lifted**2 + 0.00081 * fray**2)
    pos = coord(
        0.009 + x + wear * 0.000076 * rim * np.sin(y * 1311),
        0.048 + y + wear * 0.000098 * rim * np.sin(x * 1722),
        z,
    )
    age = np.clip(rim * wear, 0, 1)
    tone = rgb(paper) * (1.0 - age[:, :, None] * V(0.094, 0.151, 0.22))
    grid(pos, FIBRE_PAPER, tone, uv=(1.0, wear))
    back = pos - Z * 0.00041
    grid(back, CARDSTOCK, tint(paper, 0.72), flip=True)
    for border in (pos[0], pos[:, -1], pos[-1, ::-1], pos[::-1, 0]):
        grid(np.stack((border - Z * 0.00041, border)), CARDSTOCK, tint(paper, 0.82))


def wire_clip(detail):
    """One continuous 0.82 mm wire passes around the top of the cover."""
    pts = []

    def arc(x, y, r, start, stop, z0, z1):
        for t in np.linspace(0, 1, 17 if detail else 8):
            a = start + (stop - start) * t
            pts.append([x + r * cos(a), y + r * sin(a), z0 + (z1 - z0) * t])

    hi = COVER + 0.00069
    lo = COVER - 0.00122
    pts.append([0.005, 0.139, hi])
    arc(0, 0.161, 0.005, 0, pi, hi, lo)
    arc(-0.00085, 0.132, 0.00415, pi, 2 * pi, lo, lo)
    arc(0.00015, 0.16, 0.00315, 0, pi, lo, hi)
    pts.append([-0.003, 0.142, hi])
    with tr(X * 0.066):
        tube(pts, 0.00041, BRIGHTWORK, "b7af95", sides=9 if detail else 6, caps=True, up=Z)


def dossier(inscription, wear, color, paper, cloth, ink, clip, close_detail=False):
    with tr(O, RX(-pi / 2)):
        box([0, 0, 0.00036], [0.228, 0.316, 0.00072], CARDSTOCK, tint(color, 0.86), step=0.039)
        # Offset signatures expose a fan of real edges and tab shadows.
        count = 17 if close_detail else 7
        dz = (COVER - 0.0014) / count
        for i in range(count):
            z = 0.00072 + (i + 0.5) * dz
            x = rr(-0.0005, 0.0029) * wear
            y = rr(-0.0021, 0.0021) * wear
            with tr([x, y, z], RZ(rr(-0.018, 0.018) * wear)):
                leaf = tint(paper, rr(0.81, 1.02))
                box(O, [0.219, 0.301, dz], CARDSTOCK, leaf, step=0.059)
                if i in (count // 3, 2 * count // 3):
                    tab = 0.046 if i == count // 3 else -0.058
                    box([0.115, tab, 0], [0.011, 0.036, dz * 0.59], CARDSTOCK, color if tab > 0 else cloth)
        curl(color, wear, close_detail, clip)
        # The cloth turns around the edge. Brass posts go through both boards.
        box([-0.1144, 0, COVER / 2], [0.0014, 0.3166, COVER], CARDSTOCK, tint(cloth, 0.79), step=0.028)
        if close_detail:
            box(
                [-0.103, 0, COVER + 0.00028],
                [0.024, 0.3166, 0.00056],
                BOOKCLOTH,
                cloth,
                step=0.012,
                uv0=(1.0, wear),
                scale=1.0e5,
            )
        else:
            box([-0.103, 0, COVER + 0.00028], [0.024, 0.3166, 0.00056], CARDSTOCK, cloth, step=0.012)
        for y in (-0.105, 0.105):
            pin = V(-0.101, y, COVER + 0.00056)
            rod(pin, pin + Z * 0.00049, 0.0041, BRASS, "b39a67", 20, caps=True)
            rod(pin + Z * 0.00049, pin + Z * 0.00063, 0.00162, PHENOLIC, "382e23", 16, caps=True)
        for x in (-0.108, -0.093):
            for y in np.linspace(-0.152, 0.152, 57 if close_detail else 28):
                box([x, y, COVER + 0.00069], [0.00043, 0.0036, 0.0003], CARDSTOCK, "968666")
        # Flat pasted slip, frame and ledger ruling are geometry. A shadow
        # ray sees the paper under the imprint instead of a floating card.
        if close_detail:
            h = COVER + 0.00043
            printed_slip(paper, wear)
        else:
            h = COVER + 0.00032
            box([0.009, 0.048, COVER + 0.00016], [0.162, 0.059, 0.00032], CARDSTOCK, paper, step=0.012)
        for y in (0.022, 0.074):
            sheet([0.009, y, h + 0.000071], 0.154, 0.00056, DIAL, cloth)
        for x in (-0.068, 0.086):
            sheet([x, 0.048, h + 0.000071], 0.00054, 0.052, DIAL, cloth)
        imprint(inscription, ink, wear)
        for y in (-0.012, -0.032, -0.052, -0.072):
            sheet([0.009, y, COVER + 0.000095], 0.155, 0.00048, DIAL, tint(ink, 1.65))
        sheet([-0.03, -0.042, COVER + 0.000095], 0.00047, 0.060, DIAL, tint(ink, 1.65))
        if close_detail:
            for i, y in enumerate((-0.022, -0.042, -0.062)):
                stamp([-0.049, y, COVER + 0.00015], ("NR.", "REF.", "ID")[i], 0.0042, ink)
        if clip:
            wire_clip(close_detail)


def pencil(color, wear, close_detail=False):
    """Hexagonal lacquer barrel rests on a flat. The point faces the reader."""
    with tr([0, 0.0036, 0], RX(-pi / 2)):
        r = 0.0036 / cos(pi / 6)
        for face in range(6):
            a = pi / 3 * face
            b = a + pi / 3
            theta = np.linspace(a, b, 13 if close_detail else 5)
            # Straight facets, meeting the scalloped wooden cut left by
            # the conical sharpener. The end of the paint is not a circle.
            radius = 0.0036 / np.cos(theta - (a + b) * 0.5)
            direction = coord(np.cos(theta), 0, np.sin(theta))
            end = direction * radius[:, None]
            top = end + Y * 0.065
            cut = end + Y * (-0.0685 + (radius - r) * 3.6 + wear * 0.00018 * np.sin(theta * 52))[:, None]
            back = direction * 0.00091 - Y * 0.0823
            normals = V(cos((a + b) * 0.5), 0, sin((a + b) * 0.5))
            if close_detail:
                u = np.linspace(0, 1, 18)[:, None, None]
                v = np.linspace(0, 1, 8)[:, None, None]
                coating = top * (1 - u) + cut * u
                taper = cut * (1 - v) + back * v
                uv = np.broadcast_to(
                    np.stack((radius, np.full_like(theta, wear)), axis=-1), coating.shape[:-1] + (2,)
                )
                grid(coating, PENCIL_PAINT, tint(color, rr(0.94, 1.0)), uv=uv, n=normals)
                grain = unit(direction - Y * ((radius - 0.00091) / (cut[:, 1] - back[:, 1]))[:, None])
                grid(
                    taper,
                    SHAVED_WOOD,
                    tint("e4b984", rr(0.95, 1.02)),
                    uv=(0.0, wear),
                    n=np.broadcast_to(grain, taper.shape),
                )
            else:
                grid(np.stack((top, cut)), LACQUER, tint(color, rr(0.91, 1.0)), n=normals)
                grid(np.stack((cut, back)), HARDWOOD, tint("d8b27d", rr(0.92, 1.02)))
        n = 24 if close_detail else 12
        rod(-Y * 0.0856, -Y * 0.0823, (0.00015, 0.00091), PHENOLIC, "312f2c", n, caps=True)
        with tr(Y * 0.065, RX(-pi / 2)):
            angles = np.arange(6) * pi / 3
            poly(np.stack([np.cos(angles), np.sin(angles)], axis=-1) * r, 0, 0, HARDWOOD, "b99462")
        rod(Y * 0.06496, Y * 0.077, 0.00351, TINPLATE, "af9367", n, caps=True)
        for a in (0.066, 0.067, 0.074, 0.075, 0.076):
            rod(Y * a, Y * (a + 0.00046), 0.0036, BRASS, "907747", n, caps=True)
        rod(Y * 0.077, Y * 0.084, 0.00342, GUM, "b16550", n, caps=True)
        if close_detail:
            stamp([0, 0.048, 0.00365], "HB", 0.0022, "d6b66a", angle=pi / 2)
