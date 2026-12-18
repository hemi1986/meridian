"""High-contrast service labels, typeset at atlas resolution for mipmapped closeups."""

import random
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont


@lru_cache(None)
def face(size):
    return ImageFont.load_default(size=size)


def legend(index):
    w, h = 768, 288
    fg = "#d5dad6"
    ink = "#191e21"
    amber = "#e7a839"
    red = "#b03020"
    rng = random.Random(631615 + index)
    page = Image.new("RGB", (w, h), fg)
    g = ImageDraw.Draw(page)

    def rect(x, y, r, b, c):
        g.rectangle((x, y, r, b), fill=c)

    def line(x, y, r, b, c, n=3):
        g.line((x, y, r, b), fill=c, width=n)

    def words(p, s, size=32, c=ink, bold=0):
        g.text(p, s, font=face(size), fill=c, stroke_width=bold, stroke_fill=c)

    def warning(x, y, r, c):
        g.polygon([(x, y - r), (x - r, y + r * 0.73), (x + r, y + r * 0.73)], fill=c)
        g.polygon(
            [(x, y - r * 0.72), (x - r * 0.76, y + r * 0.61), (x + r * 0.76, y + r * 0.61)], fill=amber
        )
        rect(x - 0.048 * r, y - 0.322 * r, x + 0.048 * r, y + 0.169 * r, c)
        rect(x - 0.056 * r, y + 0.30 * r, x + 0.056 * r, y + 0.414 * r, c)

    def barcode(x, y, w, h, fg=ink):
        start = x
        while x < start + w - 10:
            b = rng.choice([2, 4, 6, 9, 13])
            rect(x, y, x + b, y + h, fg)
            x += b + rng.choice([3, 5, 8, 2])

    def ticks(x, y, n=13):
        for j in range(n):
            line(x + j * 24, y, x + j * 24, y + (15 if j % 5 else 27), ink, 4)

    if index in (0, 1, 2, 3):
        data = [
            ("DANGER", "CAPTURE   ARM", "KEEP CLEAR OF GUIDE RAIL", "ISOLATE POWER BEFORE SERVICE"),
            ("CAUTION", "PINCH   POINT", "KEEP HANDS CLEAR", "RETRACT TO SERVICE POSITION"),
            ("WARNING", "NO   STEP", "THERMAL CONTROL BLANKET", "DO NOT PUNCTURE OR REMOVE"),
            ("NOTICE", "HELIUM    /    02", "FLIGHT PURGE VALVE", "REMOVE COVER BEFORE SERVICE"),
        ][index]
        band = red if index == 0 else amber if index < 3 else "#40505b"
        rect(0, 0, w, 78, band)
        words((15, 5), data[0], 60, fg if index in [0, 3] else ink, 2)
        words((531, 25), f"GSE   -  {index + 8:02}  /   R", 28, fg if index in [0, 3] else ink)
        warning(85, 184, 66, ink)
        words((165, 84), data[1], 54, ink, 1)
        line(165, 153, 738, 153, ink, 5)
        words((166, 165), data[2], 28)
        words((166, 209), data[3], 28)
        rect(0, 267, 768, 287, ink)
    elif index in (4, 5, 6):
        rect(0, 0, w, h, "#252b2f")
        if index == 4:
            for i in range(-2, 10):
                a = i * 147
                g.polygon([(a - 116, 278), (a + 24, 10), (a + 94, 10), (a - 43, 278)], fill=amber)
        elif index == 5:
            words((24, 26), "SR / 36", 89, fg, 2)
            words((25, 154), "MOTOR  CONTROL  UNIT", 26, fg)
            words((25, 212), "64 V       18 A      M-81294", 24, fg)
            rect(418, 26, 747, 252, fg)
            barcode(439, 41, 284, 140)
            words((442, 193), "*  22   108   9844   *", 29)
        else:
            words((15, 17), "L O C K", 76, fg, 1)
            words((18, 166), "M01    /   SAFE", 38, fg)
            ticks(20, 239)
            g.polygon(
                [(349, 117), (576, 117), (576, 37), (744, 145), (576, 251), (576, 170), (349, 170)], fill=fg
            )
    elif index in (7, 8):
        rect(0, 0, w, h, "#d1c5a5" if index == 7 else "#ebece8")
        words((15, 8), "AP-2    5 0 1   6 A" if index == 7 else "HRP    0 3   8 7 C", 74, ink, 1)
        barcode(20, 109, 490, 86)
        words((20, 206), "RS 12   /   SR  014747  /   MKS", 34)
        for i in range(19):
            for j in range(19):
                if rng.randrange(2):
                    rect(540 + i * 10, 66 + j * 10, 550 + i * 10, 76 + j * 10, ink)
    elif index in (9, 10):
        rect(0, 0, w, h, ink)
        cols = [(56, "EV"), (282, "STOW"), (513, "ARM")]
        for k, (x, s) in enumerate(cols):
            col = amber if k == index - 8 else fg
            words((x, 33), s, 51, col)
            for i in range(5):
                rect(x + i * 26, 154, x + i * 26 + 14, 171, col)
            words((x, 189), str((k + 1) * 128) + "  M", 23, fg)
        for x in (216, 469):
            line(x, 0, x, 288, fg, 4)
    elif index in (11, 12):
        rect(0, 0, w, 77, ink)
        words((19, 10), "MERIDIAN     /     TRANSFER     SYSTEMS", 35, fg)
        words((18, 88), "ORBITAL    LOGISTICS" if index == 11 else "CREW    TRANSPORT", 57, ink, 2)
        line(18, 166, 750, 166, red, 9)
        words((18, 183), "CARRIER    SYS     B-08    REV 4", 29)
        words((18, 230), "STATION ASSET     /     SERVICE ACCESS", 23)
        barcode(534, 196, 211, 60)
    elif index == 13:
        rect(0, 0, w, h, "#b13c26")
        words((36, 38), "RESCUE", 95, fg, 2)
        words((42, 187), "MANUAL  RELEASE", 31, fg)
        g.polygon(
            [(493, 118), (628, 118), (628, 63), (723, 142), (628, 220), (628, 166), (493, 166)], fill=fg
        )
    else:
        rect(0, 0, w, h, ink if index == 14 else fg)
        col = fg if index == 14 else ink
        for i in range(29):
            x = 22 + 26 * i
            line(x, 4, x, 161 if i % 7 == 0 else 113 if i % 2 == 0 else 74, col, 5)
            if not i % 7:
                words((max(2, min(x - 24, 693)), 176), str(10 + i // 7), 47, col)
        rect(248, 5, 273, 158, red)
    return page


def atlas():
    image = Image.new("RGB", (4 * 768, 4 * 288))
    for k in range(16):
        image.paste(legend(k), ((k % 4) * 768, (k // 4) * 288))
    return image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
