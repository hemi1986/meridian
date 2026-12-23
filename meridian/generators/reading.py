"""Reading room with a clear floor, full-depth book presses and real wall openings.

A bank of records hangs outside the placement rectangle. The front of a
local elevation is +Z. One set of dimensions drives geometry and cameras.
"""

from dataclasses import dataclass

from ..geo import *
from .archive import glyph, typeset
from .finishes import BRASS, CARDSTOCK, DIAL, ENAMEL, LEATHER, LINING, PHENOLIC, SHIKKUI, TEXTILE
from .fittings import torus
from .hardware import LIGHT, WALNUT, drum


@dataclass(frozen=True)
class Plan:
    width: float
    depth: float
    height: float

    @property
    def stacks(self):
        # Allow plaster returns on both sides. Bound the number of cases in
        # a large hall without changing the size of the bound documents.
        return min(13, max(5, round((self.width - 0.23) / 1.021)))

    @property
    def span(self):
        return min(self.width - 0.23, self.stacks * 1.12)

    @property
    def bay(self):
        return self.span / self.stacks

    @property
    def top(self):
        return min(3.43, self.height - 0.491)

    @property
    def levels(self):
        return max(4, round((self.top - 1.026) / 0.369))

    @property
    def step(self):
        return (self.top - 1.026) / self.levels

    @property
    def windows(self):
        return max(3, round(self.depth / 2.716))

    @property
    def lintel(self):
        return min(4.151, self.height - 0.49)

    def center(self, index):
        return (index + 0.5) * self.bay - self.span / 2

    def window(self, index):
        return (index + 0.5) * self.depth / self.windows - self.depth / 2

    def fixtures(self):
        """Centres of individual opal shades on a rail clear of the playable floor."""
        n = max(2, round(self.span / 2.98))
        for i in range(n):
            x = ((i + 0.5) / n - 0.5) * self.span
            yield x, self.height - 0.362, 0.986 - self.depth * 0.5

    def glass(self, age, rain):
        # The mullions stand in front of one continuous outer glazing layer.
        # The 24 cm reveals and posts occlude the hidden part of each pane.
        for sign in (-1, 1):
            yield dict(
                pos=[sign * (self.width / 2 + 0.41), (0.955 + self.lintel) / 2, 0],
                rot=[0, -90 * sign, 0],
                size=[self.depth - 0.332, self.lintel - 0.955],
                thickness_mm=4.2,
                absorption_m=[1.72, 0.35, 1.0],
                reflectance=0.031,
                roughness=0.013 + 0.021 * age,
                residue=0.073 + 0.24 * age,
                beads=0.69 if rain else 0,
            )

    def landmarks(self, windows=True):
        """Positions in world metres and yaw in degrees, facing into the room."""
        mid = self.center((self.stacks - 1) // 2)
        result = dict(
            center=((0, 1.34, 0), 0),
            entrance=((0, 1.31, self.depth / 2 + 0.24), 180),
            shelves=((mid, 0.903 + min(2, self.levels - 1) * self.step + 0.16, -self.depth / 2 - 0.078), 0),
            index=((mid - self.bay * 0.236, 0.502, -self.depth / 2 - 0.073), 0),
        )
        if windows:
            index = self.windows // 2
            for sign, side in ((-1, "left"), (1, "right")):
                result[side + "_window"] = (
                    (
                        sign * (self.width / 2 + 0.094),
                        0.5 * (self.lintel + 0.91),
                        sign * self.window(index),
                    ),
                    -90 * sign,
                )
        return result


@contextlib.contextmanager
def separate_stock(serial):
    """Changing the number of books may not change floorboards or casework."""
    state = random.getstate()
    try:
        random.seed(random.getrandbits(64) ^ serial)
        yield
    finally:
        random.setstate(state)


GILT = "b29254"
RECORDS = ("4b352a", "363531", "30403b", "764932", "66433d", "484348", "394b4f", "625140", "58322b")


def practical(lamps):
    """Opal tube and reflector. Local origin is the lowest face of the diffuser."""
    box([0, 0.349, 0], [1.451, 0.025, 0.132], WALNUT, "493224")
    for s in (-1, 1):
        p = X * (0.478 * s)
        rod(p + Y * 0.07, p + Y * 0.347, 0.013, BRASS, "826335", 12)
        for y in (0.084, 0.326):
            rod(p + Y * y, p + Y * (y + 0.016), 0.036, BRASS, GILT, 14, caps=True)
        with tr([0, 0.052, s * 0.076], RX(s * -0.317)):
            box(O, [1.331, 0.051, 0.006], ENAMEL, "405347")
        box([0.655 * s, 0.055, 0], [0.024, 0.067, 0.151], BRASS, GILT)
        rod([0.64 * s, 0.026, 0], [0.684 * s, 0.026, 0], 0.033, BRASS, GILT, 12, caps=True)
    box([0, 0.078, 0], [1.383, 0.026, 0.147], ENAMEL, "364636")
    rod([-0.64, 0.026, 0], [0.64, 0.026, 0], 0.026, LIGHT if lamps else CARDSTOCK, "dfcaa3", 12)


def serial_card(center, text):
    glyphs, width = typeset(text)
    cap = min(0.012, 0.096 / width)
    xy0 = center - 0.5 * cap * width * X
    for ch, start in glyphs:
        for path, face in glyph(ch):
            xy = path * [0.87 * cap, cap]
            emit(xy0 + X * (start * cap) + coord(*xy.T, 0), face, Z, DIAL, "302823", xy)


def ticket(x, y, z, width, height, paper, label=None):
    """Folded label holder on the face of a box or a drawer."""
    box([x, y, z + 0.0017], [width, height, 0.0034], BRASS, "977448")
    sheet([x, y, z + 0.00356], width - 0.007, height - 0.006, CARDSTOCK, paper)
    if label:
        serial_card(V(x, y, z + 0.00385), label)
        for side in (-1, 1):
            box(
                [x + side * (width * 0.5 - 0.004), y, z + 0.004],
                [0.007, height + 0.001, 0.002],
                BRASS,
                GILT,
            )
            box(
                [x, y + side * (height * 0.5 - 0.0015), z + 0.004],
                [width - 0.014, 0.003, 0.002],
                BRASS,
                GILT,
            )
        return
    sheet([x, y + 0.002, z + 0.00374], width * 0.56, 0.00134, DIAL, "594c3e")
    sheet([x - width * 0.103, y - 0.0037, z + 0.00374], width * 0.354, 0.00121, DIAL, "665749")


def file_box(width, depth, height, color, paper):
    # The extra 4 mm per side has already been deducted from neighbouring slots.
    box([0, (height - 0.025) * 0.5, -depth * 0.5], [width - 0.008, height - 0.025, depth], CARDSTOCK, color)
    box([0, height - 0.014, -depth * 0.5], [width, 0.028, depth + 0.005], CARDSTOCK, tint(color, 0.89))
    ticket(0, height * 0.56, 0.0002, min(0.109, width * 0.67), 0.038, paper)
    sheet([0, height * 0.23, 0.00058], width * 0.414, 0.013, PHENOLIC, "28241f")


def folio(w, d, h, colour, paper, old):
    # The book block and two thin boards give real silhouettes at a glancing angle.
    body = tint(colour, rr(0.84, 1.16))
    box([0, h * 0.5, -d * 0.5], [w - 0.006, h - 0.011, d - 0.015], CARDSTOCK, tint(paper, rr(0.66, 0.93)))
    for s in (-1, 1):
        box([s * (w * 0.5 - 0.0015), h * 0.5, -d * 0.5 - 0.004], [0.003, h, d - 0.008], TEXTILE, body)
    # Rounded outer spine, tangents on the edges of the boards.
    theta = np.linspace(-pi / 2, pi / 2, 6)
    x = w * 0.5 * np.sin(theta)
    z = 0.009 * np.cos(theta) - 0.008
    a = coord(x, 0, z)
    grid(np.stack((a, a + h * Y)), LEATHER, body)
    for y in (0, h):
        with tr(Y * y, RX(-pi / 2 if y else pi / 2)):
            poly(np.stack((x, -z if y else z), axis=1), 0, 0, LEATHER, body)
    slip = random.random() < 0.54
    for level in (0.088, 0.801, 0.893):
        lo = level * h
        thick = 0.002 if level == 0.893 else 0.0037
        colour = tint(GILT, rr(0.62, 0.95) * (1.0 - old * 0.28))
        grid(np.stack((a + Y * lo, a + Y * (lo + thick))) + Z * 0.00029, BRASS, colour)
    if slip:
        lo = 0.155 * h
        b = a[1:-1] + Z * 0.00061
        grid(np.stack((b + Y * lo, b + Y * (lo + 0.034))), CARDSTOCK, tint(paper, rr(0.61, 0.915)))
        sheet([0, lo + 0.021, 0.00141], w * 0.396, 0.0021, DIAL, "3c3427")


def contents(left, right, shelf, head, paper, age, fill, serial):
    """Slot progression bounds the spines and the depth of every record."""
    if fill <= 0:
        return
    with separate_stock(serial):
        palette = pick(RECORDS)
        width = right - left
        boxes = serial % 5 in (0, 3)
        count = max(1, int(width / rr(0.196, 0.245))) if boxes else max(3, int(width / rr(0.053, 0.081)))
        weights = np.array([rr(0.87, 1.13) if boxes else rr(0.61, 1.33) for _ in range(count)])
        widths = weights * (width / weights.sum())
        cursor = left
        selected = [random.random() <= fill for _ in range(count)]
        for w, show in zip(widths, selected, strict=True):
            x = cursor + w / 2
            cursor += w
            if not show:
                continue
            depth = rr(0.251, 0.314) if boxes else rr(0.194, 0.307)
            height = (head - shelf) * rr(0.71, 0.97)
            front = rr(0.351, 0.407)
            with tr([x, shelf, front]):
                if boxes:
                    tone = tint(paper, rr(0.596, 0.837)) * V(1.0, 0.945, 0.862)
                    file_box(w - 0.006, depth, height, tone, paper)
                else:
                    folio(
                        w - 0.0019,
                        depth,
                        height,
                        pick(RECORDS) if random.random() < 0.286 else palette,
                        paper,
                        age,
                    )


def drawers(pitch, wood, paper, bay):
    box([0, 0.497, 0.204], [pitch - 0.041, 0.782, 0.343], WALNUT, tint(wood, 0.63))
    for col in (-1, 1):
        x = col * (pitch - 0.056) / 4
        for row in range(3):
            y = 0.247 + 0.25 * row
            width = 0.5 * (pitch - 0.068)
            tone = colorvar(wood, 0.144)
            box([x, y, 0.387], [width, 0.244, 0.034], WALNUT, tone)
            box([x, y, 0.406], [width - 0.037, 0.205, 0.008], WALNUT, tint(tone, 1.06))
            number = (2 - row) * 2 + int(col > 0)
            code = f"{chr(65 + bay)}  {number * 12 + 1:03} - {number * 12 + 12:03}"
            ticket(x, y + 0.048, 0.4103, 0.136, 0.039, tint(paper, rr(0.78, 0.932)), code)
            for sign in (-1, 1):
                at = V(x + sign * 0.057, y - 0.038, 0.41)
                rod(at, at + 0.0024 * Z, 0.015, BRASS, "916c3f", 18, caps=True)
                for k in (-1, 1):
                    screw = at + k * 0.0111 * Y + 0.0024 * Z
                    rod(screw, screw + 0.0015 * Z, 0.0023, BRASS, "b98f54", 9, caps=True)
                    with tr(screw + 0.00158 * Z, RZ(sign * k * 0.925)):
                        sheet(O, 0.0036, 0.00055, DIAL, "463728")
                rod(at, at + 0.022 * Z, 0.0071, BRASS, GILT, 14, caps=True)
                ball(at + 0.022 * Z, 0.0097, BRASS, GILT, 14, 7)
            rod(
                [x - 0.063, y - 0.038, 0.432],
                [x + 0.063, y - 0.038, 0.432],
                0.0061,
                BRASS,
                GILT,
                18,
                caps=True,
            )


def press(plan, wood, paper, age, fill):
    """From rear lining to handle the press is 44 cm deep."""
    pitch = plan.bay
    box([0, plan.top * 0.5, 0.014], [plan.span, plan.top, 0.028], WALNUT, tint(wood, 0.359), step=0.535)
    for i in range(plan.stacks + 1):
        x = -plan.span * 0.5 + pitch * i
        box([x, plan.top * 0.5, 0.219], [0.042, plan.top, 0.377], WALNUT, colorvar(wood), step=0.341)
        box([x, plan.top * 0.5, 0.412], [0.054, plan.top, 0.019], WALNUT, tint(wood, 0.863))
        for y in (0.072, 0.925, plan.top - 0.066):
            box([x, y, 0.425], [0.076, 0.086, 0.036], WALNUT, tint(wood, 1.12))
    for i in range(plan.stacks):
        with tr(X * plan.center(i)):
            drawers(pitch, wood, paper, i)
            for k in range(plan.levels + 1):
                y = 0.898 + k * plan.step
                box([0, y, 0.213], [pitch - 0.042, 0.031, 0.376], WALNUT, colorvar(wood), step=0.267)
                box([0, y, 0.406], [pitch - 0.053, 0.038, 0.019], WALNUT, tint(wood, 1.16))
                if k < plan.levels:
                    contents(
                        -pitch / 2 + 0.029,
                        pitch / 2 - 0.029,
                        y + 0.0155,
                        y + plan.step - 0.02,
                        paper,
                        age,
                        fill,
                        plan.levels * i + k,
                    )
    for y, h, front in (
        (0.05, 0.10, 0.422),
        (plan.top - 0.08, 0.122, 0.416),
        (plan.top - 0.002, 0.036, 0.448),
        (plan.top + 0.024, 0.016, 0.461),
    ):
        box([0, y, front * 0.5], [plan.span + 0.092, h, front], WALNUT, wood, step=0.547)


def moulding(x, y, z, w, h, gauge, color):
    for side in (-1, 1):
        box([x, y + side * (h - gauge) * 0.5, z], [w, gauge, gauge], WALNUT, color)
        box([x + side * (w - gauge) * 0.5, y, z], [gauge, h - 2 * gauge, gauge], WALNUT, color)


def index_board(wood, paper):
    """Framed schedules with ruled sheets, pins and a small key rail."""
    box([0, 0, 0.026], [0.933, 0.758, 0.052], WALNUT, tint(wood, 0.91))
    sheet([0, 0, 0.0525], 0.887, 0.711, TEXTILE, "51483b")
    moulding(0, 0, 0.058, 0.94, 0.768, 0.037, wood)
    moulding(0, 0, 0.070, 0.872, 0.701, 0.009, GILT)
    for j in range(3):
        with tr([(j - 1) * 0.271, 0.107 + (0.027 if j == 2 else 0), 0.0531], RZ((0.031, -0.017, 0.064)[j])):
            sheet(O, 0.21, 0.297, CARDSTOCK, tint(paper, (0.89, 1.036, 0.93)[j]))
            sheet([0, 0.111, 0.00035], 0.178, 0.023, DIAL, "385550" if j < 2 else "963c29")
            for n in range(17):
                y = 0.082 - n * 0.0121
                sheet([0, y, 0.00032], 0.18, 0.00081, DIAL, "746b63")
                if n == 16 or j == 2 and n > 10:
                    continue
                for x in (-0.085, 0.008):
                    w = rr(0.031, 0.080)
                    sheet([x + w * 0.5, y - 0.0061, 0.0004], w, 0.0026, DIAL, "615754")
            for x in (-0.09, 0, 0.09):
                sheet([x, -0.0148, 0.00054], 0.00093, 0.1936, DIAL, "8d4a3c")
            rod([0, 0.138, 0], [0, 0.138, 0.006], 0.0058, BRASS, GILT, 10, caps=True)
    box([0, -0.163, 0.067], [0.759, 0.108, 0.029], WALNUT, wood)
    for n in range(5):
        x = 0.146 * (n - 2)
        ticket(x, -0.151, 0.0815, 0.079, 0.036, paper, str(n + 1))
        rod([x, -0.194, 0.078], [x, -0.182, 0.128], 0.005, BRASS, GILT, 8, caps=True)
        if n in (1, 3):
            with tr([x, -0.217, 0.101]):
                torus(0.026, 0, 0.0021, BRASS, GILT, 19, 6)
                box([0, -0.060, 0], [0.006, 0.071, 0.006], BRASS, GILT)
                box([0.009, -0.09, 0], [0.017, 0.011, 0.006], BRASS, GILT)


def switch_bank(height):
    # Rigid conduit inside the wall rail, three rotary porcelain switches.
    rod([0, 1.347, 0.018], [0, height - 0.192, 0.018], 0.013, ENAMEL, "5f5c50", 10)
    for y in np.arange(1.47, height - 0.243, 0.584):
        box([0, y, 0.018], [0.079, 0.018, 0.037], BRASS, "735534")
    box([0, 1.297, 0.022], [0.328, 0.151, 0.044], WALNUT, "453325")
    for x in (-0.101, 0, 0.101):
        with tr([x, 1.297, 0.044]):
            drum(0.041, 0, 0.029, ENAMEL, "cdbd99", 22, caps=True)
            drum(0.028, 0.029, 0.041, PHENOLIC, "271e1d", 18, caps=True)
            box([0, 0, 0.053], [0.017, 0.047, 0.026], PHENOLIC, "382e26")


def door(wood, frame):
    box([0, 1.179, 0.092], [1.946, 2.358, 0.179], PHENOLIC, "221c19", step=0.416)
    for s in (-1, 1):
        x = 0.468 * s
        box([x, 1.156, 0.20], [0.93, 2.312, 0.041], WALNUT, tint(wood, 0.863), step=0.317)
        for y, h in ((0.501, 0.651), (1.524, 1.174)):
            box([x, y, 0.228], [0.699, h, 0.014], WALNUT, wood, step=0.227)
            moulding(x, y, 0.234, 0.75, h + 0.05, 0.027, tint(wood, 1.128))
            moulding(x, y, 0.236, 0.689, h - 0.012, 0.0095, tint(wood, 0.771))
        box([x, 0.075, 0.224], [0.876, 0.105, 0.007], BRASS, "906943")
        box([s * 0.09, 1.112, 0.227], [0.054, 0.219, 0.014], BRASS, GILT)
        rod([s * 0.09, 1.123, 0.228], [s * 0.09, 1.123, 0.279], 0.015, BRASS, GILT, 12)
        ball([s * 0.09, 1.123, 0.274], 0.034, BRASS, "a68951", n=14)
        box([s * 1.017, 1.224, 0.139], [0.165, 2.448, 0.278], WALNUT, wood, step=0.356)
        for k in (0.961, 1.071):
            box([k * s, 1.228, 0.283], [0.021, 2.456, 0.029], WALNUT, tint(wood, 1.187))
    box([0, 2.39, 0.133], [2.242, 0.168, 0.266], WALNUT, wood, step=0.473)
    box([0, 2.498, 0.159], [2.322, 0.051, 0.318], WALNUT, tint(wood, 1.18))
    box([0, 2.62, 0.052], [2.095, 0.182, 0.104], WALNUT, tint(frame, 0.673))
    for i in range(-5, 6):
        box([i * 0.186, 2.615, 0.118], [0.023, 0.181, 0.036], BRASS, "81623f")


def wall_panels(length, wood, stripe):
    n = ceil(length / 0.714)
    pitch = length / n
    box([0, 0.427, 0.022], [length, 0.854, 0.044], WALNUT, tint(stripe, 0.696), step=0.411)
    for i in range(n):
        x = (i + 0.5) * pitch - length / 2
        box([x, 0.43, 0.048], [pitch - 0.056, 0.675, 0.018], WALNUT, tint(stripe, rr(0.819, 1.04)))
        moulding(x, 0.43, 0.058, pitch - 0.085, 0.641, 0.013, tint(stripe, 1.111))
    for y, h, d in (
        (0.055, 0.11, 0.092),
        (0.125, 0.029, 0.072),
        (0.811, 0.048, 0.077),
        (0.849, 0.022, 0.097),
    ):
        box([0, y, d * 0.5], [length, h, d], WALNUT, wood, step=0.41)


def sash(pitch, sill, lintel, wood, frame):
    """Continuous daylight gaps. On each plane the rails stop at the stiles."""
    mid = (lintel + sill) / 2
    h = lintel - sill
    w = pitch - 0.332
    post = 0.087
    n = max(3, round(w / 0.44))
    lanes = max(3, round(h / 0.524))
    for s in (-1, 1):
        at = s * (w - post) * 0.5
        box([at, mid, -0.037], [post, h, 0.157], WALNUT, wood, step=0.348)
        box([at, mid, 0.05], [post + 0.031, h, 0.022], WALNUT, tint(wood, 1.17))
        box([at + s * 0.063, mid, 0.039], [0.021, h, 0.084], WALNUT, tint(wood, 0.813))
    for i in range(lanes + 1):
        y = sill + 0.032 + (h - 0.064) * i / lanes
        box([0, y, -0.066], [w - 2 * post, 0.064 if i in (0, lanes) else 0.036, 0.097], WALNUT, frame)
    for j in range(1, n):
        x = (j / n - 0.5) * (w - 2 * post)
        size = 0.061 if j * 2 == n else 0.033
        box([x, mid, 0.004], [size, h - 0.005, 0.048], WALNUT, frame)
        if j * 2 == n:
            x0 = V(x, sill + 0.432, 0.027)
            box(x0, [0.037, 0.123, 0.013], BRASS, GILT)
            rod(x0, x0 + Z * 0.054, 0.008, BRASS, GILT, 10)
            rod(x0 + Z * 0.054, x0 + Z * 0.054 - 0.081 * Y, 0.009, BRASS, GILT, 10, caps=True)
    box([0, sill - 0.022, 0.04], [w + 0.213, 0.048, 0.351], WALNUT, wood, step=0.35)
    box([0, sill - 0.053, 0.082], [w + 0.101, 0.024, 0.161], WALNUT, tint(wood, 0.69))
    box([0, lintel + 0.023, 0.037], [w + 0.227, 0.059, 0.139], WALNUT, tint(wood, 1.174))


def sidewall(plan, wood, wall, stripe, frame, windows):
    length = plan.depth + 1.106
    pitch = plan.depth / plan.windows
    sill = 0.955
    lintel = plan.lintel
    wall_panels(length, wood, stripe)
    if not windows:
        box([0, plan.height / 2, -0.12], [length, plan.height, 0.24], SHIKKUI, wall, step=0.478)
        return
    for low, high in ((0, sill), (lintel, plan.height)):
        box([0, (low + high) * 0.5, -0.12], [length, high - low, 0.24], SHIKKUI, wall, step=0.421)
    for i in range(plan.windows + 1):
        at = -plan.depth / 2 + i * pitch
        extra = 0.387 if i == 0 or i == plan.windows else 0
        box(
            [at + (-1 if i == 0 else 1) * extra * 0.5, (sill + lintel) * 0.5, -0.12],
            [0.332 + extra, lintel - sill, 0.24],
            SHIKKUI,
            wall,
            step=0.38,
        )
        if i < plan.windows:
            with tr(X * plan.window(i)):
                sash(pitch, sill, lintel, wood, frame)


def boards(width, depth, timber, wear):
    # A recessed dark subfloor closes the expansion joints.
    box([0, -0.074, 0], [width, 0.139, depth], WALNUT, "241d18")
    rows = min(250, round(depth / 0.169))
    pitch = depth / rows
    for i in range(rows):
        z = -depth / 2 + (i + 0.5) * pitch
        x = -width / 2
        while x < width / 2 - 0.0001:
            stop = min(width / 2, x + (rr(0.541, 2.476) if x == -width / 2 else rr(1.691, 2.995)))
            if width / 2 - stop < 0.33:
                stop = width / 2
            value = rr(0.711, 0.954) * (1.0 - wear * rr(0.0, 0.157))
            # The first UV component is across the grain.
            panel(
                [(x + stop) * 0.5, 0, z],
                -(pitch - 0.00132) * Z,
                -(stop - x - 0.00142) * X,
                LINING,
                tint(timber, value),
                uv=(rr(0.11, 1.0), rr(0.21, 1.0), pitch, stop - x),
                step=0.531,
            )
            x = stop


def hall(width, depth, height, wall, frame, stripe, windows, timber, paper, wear, fill, lamps=True):
    plan = Plan(width, depth, height)
    w = width / 2 + 0.282
    d = depth / 2 + 0.553
    boards(w * 2 + 0.054, d * 2 + 0.067, timber, wear)
    wood = tint(timber, 1.046 - 0.116 * wear)
    # Each press and reveal is entirely outside the floor reservation.
    with tr([0, 0, -d]):
        box([0, height / 2, -0.126], [2 * w + 0.504, height, 0.252], SHIKKUI, wall, step=0.424)
        press(plan, wood, paper, wear, fill)
    with tr([0, 0, d], RY(pi)):
        box([0, height / 2, -0.126], [2 * w + 0.504, height, 0.252], SHIKKUI, wall, step=0.423)
        door(wood, frame)
        with separate_stock(518):
            with tr([-1.381, 0, 0]):
                switch_bank(height)
            with tr([1.98, 1.538, 0]):
                index_board(wood, paper)
        for s in (-1, 1):
            with tr(X * s * (w + 1.134) * 0.5):
                wall_panels(w - 1.134, wood, stripe)
    for side in (-1, 1):
        with tr([side * w, 0, 0], RY(-side * pi / 2)):
            sidewall(plan, wood, wall, stripe, frame, windows)
    box([0, height + 0.071, 0], [2 * w + 0.53, 0.142, 2 * d + 0.51], SHIKKUI, tint(wall, 1.073), step=0.549)
    for s in (-1, 1):
        for y, b, r in (
            (height - 0.07, 0.14, 0.118),
            (height - 0.16, 0.053, 0.077),
            (height - 0.201, 0.024, 0.039),
        ):
            box([s * (w - r * 0.5), y, 0], [r, b, 2 * d], WALNUT, wood, step=0.553)
            box([0, y, s * (d - r * 0.5)], [2 * w - 2 * r, b, r], WALNUT, wood, step=0.553)
    for i in range(plan.windows + 1):
        z = -depth / 2 + i * depth / plan.windows
        box([0, height - 0.091, z], [2 * w - 0.236, 0.182, 0.14], WALNUT, tint(wood, 0.848), step=0.47)
        box([0, height - 0.186, z], [2 * w - 0.236, 0.022, 0.181], WALNUT, tint(wood, 1.055), step=0.53)
    for pos in plan.fixtures():
        with tr(pos):
            practical(lamps)
