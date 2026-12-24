"""Proportional, two-material type. The placement and mesh use identical ink bounds."""

from functools import lru_cache
from io import BytesIO
from typing import Literal

import numpy as np
from PIL import ImageFont
from pydantic import Field, field_validator

from ..geo import tr
from ..spec import Color, DryFinish, Record, RefId
from .archive import diaeresis, sharp_s
from .finishes import material
from .letterpress import extrude, outlines


class Type(Record):
    text: str = Field("Meridian", min_length=1, max_length=128)
    font: RefId | None = Field(None, exclude_if=lambda x: x is None)
    height: float = Field(0.32, ge=0.005, le=50, description="Capital height in metres.")
    depth: float = Field(0.055, ge=0.001, le=5)
    width_scale: float = Field(0.84, ge=0.28, le=2.5)
    tracking: float = Field(0.105, ge=0, le=1, description="Ink gap in capital heights.")
    leading: float = Field(1.38, ge=1, le=4, description="Baseline spacing in capital heights.")
    align: Literal["left", "center", "right"] = "center"
    weight: int = Field(3, ge=0, le=11, strict=True, description="Additional stroke at a 240 px em.")
    slant: float = Field(0, ge=-25, le=25, description="Right lean in degrees.")
    face: DryFinish | Literal["light"] = "porcelain"
    color: Color = "f7eacc"
    sides: DryFinish = "brass"
    side_color: Color = "b47a3e"

    @field_validator("text")
    @classmethod
    def clean(cls, text):
        lines = text.split("\n")
        if len(lines) > 8 or any(
            not s or s != s.strip() or "  " in s or not s.isprintable() for s in lines
        ):
            raise ValueError("use 1–8 nonempty lines with single interior spaces")
        return text


@lru_cache(maxsize=3)
def _load(data):
    try:
        return ImageFont.truetype(BytesIO(data), 240, layout_engine=ImageFont.Layout.BASIC)
    except OSError as exc:
        raise ValueError("expected a readable TTF or OTF typeface") from exc


def load_font(path):
    if path.suffix.lower() not in (".ttf", ".otf") or path.stat().st_size > 16 * 1024**2:
        raise ValueError("use a local .ttf or .otf up to 16 MiB")
    return _load(path.read_bytes())


@lru_cache(maxsize=1)
def _default():
    return ImageFont.load_default(size=240)


def _mask(face, ch):
    a, b, x, y = face.getbbox(ch)
    if max(x - a, y - b) > 2048:
        raise ValueError(f"oversized glyph {ch!r}")
    return bytes(face.getmask(ch))


@lru_cache(maxsize=384)
def _glyph(ch, font, weight, stretch, slant):
    if font is None and ch in "ÄÖÜäöü":
        groups = diaeresis(ch, _default(), weight)
    elif font is None and ch == "ß":
        groups = sharp_s()
    else:
        face = font or _default()
        if _mask(face, ch) == _mask(face, "\u0378"):
            raise ValueError(f"typeface lacks {ch!r}, supply a font covering the text")
        groups = outlines(ch, face, weight)
    transform = np.array([[stretch, 0], [np.tan(np.radians(slant)), 1.0]])
    shapes = tuple(tuple(p @ transform for p in group) for group in groups)
    x = np.concatenate([p[:, 0] for group in shapes for p in group])
    return shapes, float(x.min()), float(x.max())


def layout(style, font=None):
    """Return characters, their origins and ink extents in units of one capital H."""
    if bool(style.font) != (font is not None):
        raise ValueError("text needs its registered font")
    lines = []
    for line in style.text.split("\n"):
        chars = []
        x = 0.0
        for ch in line:
            if ch == " ":
                x += 0.36 * style.width_scale
                continue
            shapes, left, right = _glyph(ch, font, style.weight, style.width_scale, style.slant)
            chars.append((ch, shapes, x - left, x, x + right - left))
            x += right - left + style.tracking
        lines.append((chars, chars[-1][-1]))
    width = max(w for _, w in lines)
    bias = {"left": -0.5, "center": 0.0, "right": 0.5}[style.align]
    result = []
    for i, (chars, w) in enumerate(lines):
        x = -w * 0.5 + (width - w) * bias
        y = ((len(lines) - 1) * 0.5 - i) * style.leading
        for ch, shapes, x0, left, right in chars:
            result.append((ch, shapes, x + x0, y, x + left, x + right))
    return result, width


def build(*, typeface=None, sha=None, **params):
    p = Type.model_validate(params)
    chars, _ = layout(p, typeface)
    face = material(p.face), p.color
    for _, groups, x, y, _, _ in chars:
        with tr([x * p.height, y * p.height, 0]):
            extrude(groups, p.height, p.height, p.depth, material(p.sides), p.side_color, face)
