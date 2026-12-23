"""Measured, local references for inverse modelling. Coordinates refer to upright images."""

from dataclasses import dataclass
from math import dist
from typing import Annotated, Literal

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from pydantic import Field, model_validator
from scipy.spatial.transform import Rotation

from .io import checksum, local
from .kit import Finish, Length
from .resection import solve
from .shapecheck import MAX_PIXELS, load_mask
from .spec import Name, Record

XY = tuple[float, float]
XYZ = tuple[float, float, float]
Pixels = Annotated[float, Field(gt=0, le=100_000)]


class Orthographic(Record):
    """Metric elevation. At zero yaw/pitch the camera looks from +Z at XY."""

    kind: Literal["ortho"]
    origin_px: XY
    ruler: tuple[XY, XY]
    length_m: float = Field(gt=0, le=1000)
    yaw: float = 0
    pitch: float = 0
    roll: float = 0


class Calibrated(Record):
    """Undistorted pinhole. Rows map object metres to camera right, down and forward."""

    kind: Literal["calibrated"]
    rotation: tuple[XYZ, XYZ, XYZ]
    translation_m: XYZ
    focal_px: tuple[Pixels, Pixels]
    center_px: XY

    @model_validator(mode="after")
    def rigid(self):
        r = np.array(self.rotation)
        if np.linalg.det(r) < 0 or not np.allclose(r @ r.T, np.eye(3), atol=1e-4):
            raise ValueError("use an orthonormal, right-handed camera rotation")
        return self


class Mark(Record):
    pos_m: XYZ
    px: XY


class Resection(Record):
    """Fixed survey marks in kit space, independent of any adjustable anchors."""

    kind: Literal["solve"]
    marks: list[Mark] = Field(min_length=4, max_length=128)
    tolerance_px: Pixels = 2
    vertical_fov_deg: float | None = Field(None, gt=1, lt=175)


class Photo(Record):
    id: Name
    purpose: Literal["fit", "holdout"]
    image: str
    credit: str = Field(min_length=3, max_length=600)
    camera: Annotated[Orthographic | Calibrated | Resection, Field(discriminator="kind")]
    mask: str | None = None
    outline: list[XY] | None = Field(None, min_length=3, max_length=2048)
    points: dict[Name, XY] = Field(default_factory=dict, max_length=128)
    min_iou: float = Field(0.8, gt=0, le=1)
    max_contour_px: Pixels = 12
    max_point_px: Pixels = 6

    @property
    def channel(self):
        return "mask" if self.mask else "alpha"

    @model_validator(mode="after")
    def one_mask(self):
        if self.mask is not None and (not self.mask or self.outline is not None):
            raise ValueError("use a mask or a traced outline, not both")
        return self


class Trace(Record):
    """Build a flat, constant-thickness part directly from a measured front silhouette."""

    view: Name
    title: str = Field(min_length=1, max_length=120)
    depth_m: Length
    finish: Finish
    simplify_px: float = Field(0.8, ge=0, le=10)


class PropFit(Record):
    version: Literal[1]
    recipe: str | None = None
    trace: Trace | None = None
    vary: dict[Name, tuple[float, float]] = Field(default_factory=dict, max_length=20)
    views: list[Photo] = Field(min_length=1, max_length=12)
    assumptions: list[Annotated[str, Field(min_length=1, max_length=400)]] = Field(
        default_factory=list, max_length=48
    )
    budget: int = Field(81, ge=3, le=401, strict=True)
    search_side: int = Field(640, ge=128, le=1280, strict=True)

    @model_validator(mode="after")
    def constraints(self):
        if bool(self.recipe) == bool(self.trace):
            raise ValueError("use one recipe or one trace")
        if self.recipe and not self.vary:
            raise ValueError("name at least one continuous kit parameter in vary")
        if self.trace:
            if not any(v.id == self.trace.view and v.purpose == "fit" for v in self.views):
                raise ValueError("trace needs an existing fit view")
            if set(self.vary) - {"depth"}:
                raise ValueError("only depth can vary for a trace")
        if len({v.id for v in self.views}) != len(self.views):
            raise ValueError("use distinct view ids")
        if not any(v.purpose == "fit" for v in self.views):
            raise ValueError("need a fit view")
        if any(not -1e9 <= a < b <= 1e9 for a, b in self.vary.values()):
            raise ValueError("vary requires increasing [lower, upper] bounds in [-1e9, 1e9]")
        if self.budget < 1 + 2 * len(self.vary):
            raise ValueError("budget needs at least one pair of trials per parameter plus the start")
        return self


@dataclass
class Projection:
    rotation: np.ndarray
    translation: np.ndarray
    scale: np.ndarray
    origin: np.ndarray
    perspective: bool

    def project(self, pos):
        p = np.asarray(pos) @ self.rotation.T + self.translation
        xy = p[..., :2]
        if self.perspective:
            if np.any(p[..., 2] <= 1e-6):
                raise ValueError("object or anchor crosses the camera plane")
            xy = xy / p[..., 2:]
        pixels = self.origin + xy * self.scale
        if not np.isfinite(pixels).all() or np.max(np.abs(pixels)) > 1e8:
            raise ValueError("implausible projection, check scale and camera")
        return pixels

    def direction(self, center):
        if not self.perspective:
            return -self.rotation[2]
        ray = -(self.rotation.T @ self.translation) - center
        return ray / np.linalg.norm(ray)


def check_pixels(points, size):
    p = np.asarray(points)
    if p.size and ((p < 0).any() or (p >= size).any()):
        raise ValueError("reference coordinates outside the upright image")


def calibrate(camera, size):
    if isinstance(camera, Orthographic):
        check_pixels(camera.ruler, size)
        span = dist(*camera.ruler)
        if span < 1:
            raise ValueError("the ruler must span at least a pixel")
        basis = Rotation.from_euler("YXZ", [camera.yaw, -camera.pitch, camera.roll], degrees=True)
        return Projection(
            np.diag([1, -1, -1]) @ basis.as_matrix().T,
            np.zeros(3),
            np.repeat(span / camera.length_m, 2),
            np.array(camera.origin_px),
            False,
        )
    if isinstance(camera, Calibrated):
        return Projection(
            np.array(camera.rotation),
            np.array(camera.translation_m),
            np.array(camera.focal_px),
            np.array(camera.center_px),
            True,
        )
    world = np.array([p.pos_m for p in camera.marks])
    pixels = np.array([p.px for p in camera.marks])
    check_pixels(pixels, size)
    result = solve(world, pixels, size, camera.tolerance_px, camera.vertical_fov_deg)
    r = result["rotation"]
    projection = Projection(
        r, -(r @ result["eye"]), np.repeat(result["focal_px"], 2), (np.array(size) - 1) * 0.5, True
    )
    if np.max(np.linalg.norm(projection.project(world) - pixels, axis=1)) > camera.tolerance_px:
        raise ValueError("calibration marks exceed tolerance_px")
    return projection


@dataclass
class Reference:
    photo: Photo
    camera: Projection
    mask: np.ndarray
    pins: dict


def reference(base, photo):
    image = local(base, photo.image)
    with Image.open(image) as raw:
        if (
            raw.format not in ("JPEG", "PNG", "WEBP")
            or raw.width * raw.height > MAX_PIXELS
            or getattr(raw, "n_frames", 1) != 1
        ):
            raise ValueError("use a single PNG, JPEG or WebP up to 4096 x 2160 pixels")
        size = ImageOps.exif_transpose(raw).size
    pins = dict(image=checksum(image))
    check_pixels(list(photo.points.values()), size)
    if photo.outline:
        check_pixels(photo.outline, size)
        canvas = Image.new("L", size)
        ImageDraw.Draw(canvas).polygon(photo.outline, fill=255)
        mask = np.array(canvas) != 0
        if mask.all() or mask.sum() < 3:
            raise ValueError("outline needs foreground and background")
    else:
        path = local(base, photo.mask) if photo.mask else image
        mask = load_mask(path, photo)
        if photo.mask:
            pins["mask"] = checksum(path)
        if mask.shape != size[::-1]:
            raise ValueError("align mask and image at the same native resolution")
    return Reference(photo, calibrate(photo.camera, size), mask, pins)
