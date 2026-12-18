"""Portable time-indexed RGBA + optional linear relief. No inference or external paths."""

import io
import math
import re
from pathlib import Path
from typing import Annotated, Literal
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo

import numpy as np
from PIL import Image
from pydantic import Field, model_validator

from . import geo
from .io import checksum, publish
from .spec import Frame, Pose, Record, RefId

KIND = 28
MAX_BYTES = 64 * 1024**2
MAX_FRAMES = 20000
MAX_FILE = 32 * 1024**3
Fraction = Annotated[float, Field(ge=0, le=1)]
Rate = Annotated[float, Field(gt=0, le=240)]
Count = Annotated[int, Field(ge=1, le=MAX_FRAMES, strict=True)]


class Header(Record):
    version: Literal[1]
    frames: Count
    fps: Rate
    width: int = Field(ge=2, le=8192, strict=True)
    height: int = Field(ge=2, le=8192, strict=True)
    depth: bool = Field(strict=True)

    @model_validator(mode="after")
    def area(self):
        if (
            self.width * self.height > 16777216
            or max(self.width / self.height, self.height / self.width) > 8
        ):
            raise ValueError("use at most 16 MP and an aspect ratio between 1:8 and 8:1")
        return self


def entries(header):
    for i in range(header.frames):
        yield f"color/{i:06d}.png"
        if header.depth:
            yield f"depth/{i:06d}.png"


def sequence(folder):
    folder = Path(folder).resolve(strict=True)
    if not folder.is_dir():
        raise ValueError(f"{folder} is not a sequence folder")
    files = {}
    for path in folder.iterdir():
        if path.suffix.lower() != ".png":
            continue
        number = re.search(r"(?<![0-9])([0-9]{1,9})$", path.stem)
        if not number or path.resolve().parent != folder or not path.is_file():
            raise ValueError(f"use local, numbered PNGs, got {path.name}")
        i = int(number[1])
        if i in files:
            raise ValueError(f"duplicate frame number {i}")
        files[i] = path
    if not files or len(files) > MAX_FRAMES or max(files) - min(files) + 1 != len(files):
        raise ValueError(f"need 1–{MAX_FRAMES} consecutive numbered PNGs in {folder}")
    return files


def picture(data, depth=False, expected=None):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("invalid plate image size")
    with Image.open(io.BytesIO(data), formats=["PNG"]) as im:
        if max(im.size) > 8192 or im.width * im.height > 16777216 or im.n_frames != 1:
            raise ValueError("expected a single PNG frame up to 16 MP")
        if expected and im.size != tuple(expected):
            raise ValueError("inconsistent plate dimensions")
        if depth:
            if im.mode not in ("L", "I;16"):
                raise ValueError("supply grayscale depth PNG, 8 or 16 bits, white toward +Z")
        elif im.mode != "RGBA" or data[24] != 8:
            raise ValueError("supply an 8-bit straight-alpha RGBA PNG sequence")
        return np.asarray(im).copy()


def pack(folder, dest, fps, depth=None):
    """Archive already prepared source files verbatim in a deterministic order."""
    dest = Path(dest).resolve()
    if dest.suffix.lower() != ".mplate":
        raise ValueError("expected an .mplate output")
    color = sequence(folder)
    z = sequence(depth) if depth else None
    if z is not None and color.keys() != z.keys():
        raise ValueError("match the depth and color frame numbers")
    keys = sorted(color)

    def load(f):
        if f.stat().st_size > MAX_BYTES:
            raise ValueError(f"{f.name} exceeds 64 MiB")
        return f.read_bytes()

    h, w, _ = picture(load(color[keys[0]])).shape
    header = Header(version=1, width=w, height=h, fps=fps, frames=len(keys), depth=z is not None)
    if sum(f.stat().st_size for f in [*color.values(), *(z or {}).values()]) >= MAX_FILE:
        raise ValueError("split plates over 32 GiB into separate clips")
    with publish(dest) as tmp:
        with ZipFile(tmp, "w", compression=ZIP_STORED) as archive:

            def store(name, data):
                info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 0
                info.external_attr = 0x20
                archive.writestr(info, data)

            store("plate.json", header.model_dump_json().encode())
            for i, k in enumerate(keys):
                for kind, files in [("color", color), ("depth", z)]:
                    if files is None:
                        continue
                    data = load(files[k])
                    try:
                        picture(data, kind == "depth", (w, h))
                    except (ValueError, OSError) as exc:
                        raise ValueError(f"{files[k].name}: {exc}") from exc
                    store(f"{kind}/{i:06d}.png", data)
        Plate(tmp)
    return dict(file=str(dest), sha256=checksum(dest), start_number=keys[0], **header.model_dump())


class Plate:
    """Never extract a ZIP. Retain the checked index to avoid O(n²) playback."""

    def __init__(self, path):
        self.path = Path(path)
        if self.path.stat().st_size > MAX_FILE:
            raise ValueError("plate exceeds 32 GiB")
        try:
            with ZipFile(self.path) as archive:
                files = archive.infolist()
                if not files or len(files) > 2 * MAX_FRAMES + 1 or len(files) != len(archive.NameToInfo):
                    raise ValueError("empty, duplicate or excessive plate entries")
                for f in files:
                    if (
                        f.compress_type != ZIP_STORED
                        or f.flag_bits & 1
                        or not 0 < f.file_size <= MAX_BYTES
                        or f.file_size != f.compress_size
                    ):
                        raise ValueError("plate entries must be stored PNGs without encryption")
                if "plate.json" not in archive.NameToInfo or archive.getinfo("plate.json").file_size > 4096:
                    raise ValueError("invalid plate.json")
                self.header = h = Header.model_validate_json(archive.read("plate.json"))
                if set(archive.NameToInfo) != {"plate.json", *entries(h)}:
                    raise ValueError("unexpected or missing plate entries")
                self.size = (h.width, h.height)
                self.index = {}
                # Parse and verify local ZIP headers through zipfile. Subsequent reads
                # can seek directly to each stored PNG without rescanning the directory.
                for k in entries(h):
                    f = archive.getinfo(k)
                    with archive.open(f) as stream:
                        offset = archive.fp.tell()
                        raw = stream.read(29)
                    is_depth = k.startswith("depth/")
                    if (
                        len(raw) != 29
                        or raw[:8] != b"\x89PNG\r\n\x1a\n"
                        or raw[12:16] != b"IHDR"
                        or int.from_bytes(raw[16:20], "big") != h.width
                        or int.from_bytes(raw[20:24], "big") != h.height
                        or (
                            raw[24:26] not in (b"\x08\x00", b"\x10\x00")
                            if is_depth
                            else raw[24:26] != b"\x08\x06"
                        )
                    ):
                        raise ValueError(
                            f"{k} is not a correctly sized {'depth' if is_depth else 'color'} frame"
                        )
                    self.index[k] = (offset, f.file_size, f.CRC)
        except BadZipFile as ex:
            raise ValueError("invalid .mplate package") from ex

    def frame(self, i):
        from zlib import crc32

        if type(i) is not int or not 0 <= i < self.header.frames:
            raise ValueError("plate index out of bounds")
        with self.path.open("rb") as f:

            def get(kind):
                offset, n, crc = self.index[f"{kind}/{i:06d}.png"]
                f.seek(offset)
                data = f.read(n)
                if len(data) != n or crc32(data) != crc:
                    raise ValueError(f"damaged {kind} frame {i}")
                return picture(data, kind == "depth", self.size)

            return get("color"), get("depth") if self.header.depth else None

    def describe(self):
        return dict(kind="plate", **self.header.model_dump(), seconds=self.header.frames / self.header.fps)


class PlateSpec(Record):
    source: RefId
    height_m: float = Field(gt=0.01, le=1000)
    width_m: float | None = Field(None, gt=0.01, le=1000)
    pivot: tuple[Fraction, Fraction] = (0.5, 1.0)
    relief_m: float = Field(0, ge=0, le=20)
    camera_m: float | None = Field(None, gt=0.01, le=20000)
    rows: int = Field(128, ge=4, le=512, strict=True)
    start: Frame = 0
    in_frame: Frame = 0
    speed: float = Field(1.0, ge=-24, le=24)
    outside: Literal["hide", "hold", "loop"] = "hide"
    exposure: float = Field(0, ge=-10, le=10)
    balance: tuple[float, float, float] = (1.0, 1.0, 1.0)
    shadow: Fraction = 0.65
    relight: Fraction = 0.0
    edge_light: Fraction = 0.0
    cast: bool = True
    transfer: Literal["display", "srgb", "linear"] = "display"
    max_view_deg: float = Field(20.0, gt=0, le=89)

    @model_validator(mode="after")
    def sizes(self):
        if self.camera_m and self.camera_m <= self.relief_m * 0.5:
            raise ValueError("source camera intersects the relief")
        if min(self.balance) < 0 or max(self.balance) > 16:
            raise ValueError("use positive RGB gains up to 16")
        return self


def anchors(s):
    return {
        k: Pose(pos=(0.0, (s.pivot[1] - v) * s.height_m, 0.0))
        for k, v in (("top", 0.0), ("middle", 0.5), ("bottom", 1.0))
    }


def layout(s, source):
    width = s.width_m or s.height_m * source.header.width / source.header.height
    cols = max(4, min(768, round(s.rows * width / s.height_m)))
    return width, cols, s.rows


def build(model, **kwargs):
    s = PlateSpec.model_validate({k: v for k, v in kwargs.items() if k in PlateSpec.model_fields})
    width, cols, rows = layout(s, model)
    v, u = np.mgrid[0 : 1 : complex(rows + 1), 0 : 1 : complex(cols + 1)]
    p = np.stack([(u - s.pivot[0]) * width, (s.pivot[1] - v) * s.height_m, np.zeros_like(u)], -1)
    i = np.arange(u.size).reshape(u.shape)[:-1, :-1].ravel()
    step = cols + 1
    f = (i[:, None] + np.array([0, step, 1, 1, step, step + 1])).reshape(-1, 3)
    geo.emit(p, f, (0.0, 0.0, 1.0), KIND, (1.0, 1.0, 1.0), np.stack([u, v], -1))


def response(transfer):
    s = np.linspace(0, 1, 256)
    if transfer == "linear":
        return s.astype("f")
    q = np.where(s < 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)
    if transfer == "srgb":
        return q.astype("f")
    # Invert the channel shoulder in film.frag to place already graded footage in
    # scene-linear light. Limit recovered highlights since the source was SDR.
    y = np.minimum(q + 0.00052, 0.82)
    a = 2.43 - 2.472 * y
    b = 0.106 - 0.806 * y
    light = (np.sqrt(b * b + 4 * a * 0.274 * y) - b) / (2 * a)
    return np.where(s == 0, 0, light + np.maximum(0, q - 0.82) * 9).astype("f")


class Playback:
    """Absolute frame selection, decoupled from subframe shutter and camera samples."""

    def __init__(self, source, spec, fps):
        self.source = source
        self.spec = spec
        self.fps = fps
        if spec.in_frame >= source.header.frames:
            raise ValueError("plate in_frame outside the supplied sequence")
        if spec.relief_m and not source.header.depth:
            raise ValueError("relief_m requires a depth sequence")
        self.width, self.cols, self.rows = layout(spec, source)
        self.shape = (self.rows + 1, self.cols + 1)
        self.lut = response(spec.transfer)
        self.gain = np.array(spec.balance, "f") * (2.0**spec.exposure)
        self.last = None
        self.loaded = None

    def index(self, t):
        s = self.spec
        dt = int(math.floor(t + 0.5)) - s.start
        n = self.source.header.frames
        move = math.floor(dt * abs(s.speed) * self.source.header.fps / self.fps + 1e-8)
        frame = s.in_frame + (move if s.speed >= 0 else -move)
        if dt < 0:
            return s.in_frame if s.outside == "hold" else None
        if 0 <= frame < n:
            return frame
        if s.outside == "loop":
            return frame % n
        if s.outside == "hold":
            return min(n - 1, max(0, frame))
        return None

    def state(self, t):
        i = self.index(t)
        return dict(visible=i is not None, source_frame=i, depth=bool(self.spec.relief_m))

    def load(self, i):
        if self.last != i or self.loaded is None:
            rgba, depth = self.source.frame(i)
            alpha = rgba[:, :, 3].astype("f") / 255.0
            pixels = np.empty(rgba.shape, "f")
            pixels[:, :, :3] = self.lut[rgba[:, :, :3]] * self.gain
            pixels[:, :, 3] = alpha
            self.loaded = (pixels, depth)
            self.last = i
        return self.loaded

    def bounds(self, t):
        s = self.spec
        delta = s.relief_m * 0.5
        factor = 1 + delta / s.camera_m if s.camera_m else 1
        radius = np.array([self.width * 0.5, s.height_m * 0.5, 0])
        center = radius * np.array([1 - 2 * s.pivot[0], 2 * s.pivot[1] - 1, 0])
        radius[:2] *= factor
        radius[2] = delta + 0.0001
        return center - radius, center + radius

    def in_frame(self, cam, matrix, aspect):
        """Conservative OBB/frustum test. It deliberately ignores foreground blockers."""
        low, high = self.bounds(cam.frame)
        center = matrix[:3, :3] @ ((high + low) * 0.5) + matrix[:3, 3] - cam.eye
        radius = (high - low) * 0.5
        limit = math.tan(math.radians(cam.fov) * 0.5)
        vertical = cam.ahead * limit
        horizontal = vertical * aspect
        planes = np.array(
            [
                cam.ahead,
                horizontal + cam.right,
                horizontal - cam.right,
                vertical + cam.up,
                vertical - cam.up,
            ]
        )
        return bool(np.all((planes @ center) + np.abs(planes @ matrix[:3, :3]) @ radius >= -cam.aperture))

    def view_angle(self, local_eye):
        v = np.asarray(local_eye) - self.center
        return math.degrees(math.atan2(float(np.linalg.norm(v[:2])), float(v[2])))

    @property
    def center(self):
        return np.array(
            [(0.5 - self.spec.pivot[0]) * self.width, (self.spec.pivot[1] - 0.5) * self.spec.height_m, 0.0]
        )

    def vertices(self, frame, dst):
        i = self.index(frame)
        if i is None or not self.spec.relief_m:
            return
        depth = self.load(i)[1]
        z = np.asarray(
            Image.fromarray(depth).resize(self.shape[::-1], Image.Resampling.BILINEAR), dtype="f"
        )
        z = (z / np.iinfo(depth.dtype).max - 0.5) * self.spec.relief_m
        if self.spec.camera_m:
            dst[:, :2] -= (dst[:, :2] - self.center[:2]) * (z.reshape(-1, 1) / self.spec.camera_m)
        dst[:, 2] = z.ravel()
        p = dst[:, :3].reshape(*self.shape, 3)
        down, right = np.gradient(p, axis=(0, 1))
        normal = np.cross(down, right)
        normal /= np.maximum(1e-15, np.linalg.norm(normal, axis=-1, keepdims=True))
        dst[:, 3:6] = normal.reshape(-1, 3)


class Surface:
    """Grid for lens rays, coverage-aware proxy of exactly the same relief for secondary rays."""

    def __init__(self, player, mesh, order, nodes, triangles, first=0, base=0):
        self.player = player
        self.bind = mesh.v
        self.v = mesh.v.copy()
        self.f = np.ascontiguousarray(mesh.f[order], dtype=np.int32)
        self.nodes = nodes
        self.triangles = triangles
        self.first = first
        self.base = base
        self.current = -1
        self.visible = False
        self.texture = None
        if len(self.f) != len(mesh.f) or len(self.v) != math.prod(player.shape):
            raise ValueError("plate grid cache mismatch")
        w, h = player.source.size
        uv = mesh.v[self.f, 6:8].mean(1)
        self.x = np.minimum((uv[:, 0] * w).astype("i"), w - 1)
        self.y = np.minimum((uv[:, 1] * h).astype("i"), h - 1)

    @classmethod
    def from_project(cls, p, name):
        from .light import accel

        mesh = p.draws[name]
        nd, tri, order = accel(mesh, p.cache, p.materials, ordered=True)
        return cls(p.rig.plates[name], mesh, order, nd, tri)

    def update(self, t):
        from .deformation import refit

        i = self.player.index(t)
        if i == self.current:
            return False
        self.current = i
        self.visible = i is not None
        if not self.visible:
            self.triangles[:, 1:, :3] = 0
            return True
        self.v[:] = self.bind
        self.player.vertices(t, self.v)
        refit(self.v, self.f, self.nodes, self.triangles, self.first, self.base)
        pixels, _ = self.player.load(i)
        values = pixels[self.y, self.x]
        coverage = values[:, 3] > 0.48
        if not self.player.spec.cast and self.texture is not None:
            coverage[:] = False
        # The ray shader skips zero-area triangles. A negative coating is a
        # pre-lit source. Reflection and bounce see the current frame as well.
        self.triangles[~coverage, 1:, :3] = 0
        self.triangles[:, :, 3] = -np.maximum(0.00001, values[:, :3] / 1.6)
        if self.texture is not None:
            rgba = pixels.copy()
            rgba[:, :, :3] *= rgba[:, :, 3, None]
            self.texture.write(rgba.astype("f2"))
            self.texture.build_mipmaps()
        return True

    def bounds(self):
        lo, hi = self.nodes[0, :3], self.nodes[0, 4:7]
        return (lo + hi) * 0.5, (hi - lo) * 0.5


def inspect_plate(path):
    """Read every member. Report crop and coverage as measured evidence for a shot brief."""
    plate = Plate(path)
    w, h = plate.size
    edges = dict.fromkeys(("top", "bottom", "left", "right"), 0)
    visible_counts = []
    empty = []
    opaque = 0
    covered = 0
    union = [w, h, 0, 0]
    dmin, dmax = 1.0, 0.0
    bits = set()
    for i in range(plate.header.frames):
        rgba, depth = plate.frame(i)
        alpha = rgba[:, :, 3]
        opaque += int(alpha.min() == 255)
        silhouette = alpha >= 128
        count = int(np.count_nonzero(silhouette))
        visible_counts.append(count)
        if depth is not None:
            bits.add(int(depth.dtype.itemsize * 8))
        if not count:
            empty.append(i)
            continue
        covered += 1
        x = np.flatnonzero(silhouette.any(axis=0))
        y = np.flatnonzero(silhouette.any(axis=1))
        x0, x1 = int(x[0]), int(x[-1]) + 1
        y0, y1 = int(y[0]), int(y[-1]) + 1
        union = [min(x0, union[0]), min(y0, union[1]), max(x1, union[2]), max(y1, union[3])]
        for k, touch in zip(edges, (y0 == 0, y1 == h, x0 == 0, x1 == w)):
            edges[k] += int(touch)
        if depth is not None:
            values = depth[silhouette]
            scale = np.iinfo(depth.dtype).max
            dmin = min(dmin, float(values.min()) / scale)
            dmax = max(dmax, float(values.max()) / scale)
    warnings = []
    if empty:
        warnings.append(f"{len(empty)} frames have no alpha >= 128")
    if opaque:
        warnings.append(f"{opaque} frames are opaque across the entire rectangle")
    if covered and bits and dmax - dmin < 1.0 / 65535:
        warnings.append("constant foreground depth")
    if len(bits) > 1:
        warnings.append("depth bit depth changes within the sequence")
    return dict(
        **plate.describe(),
        sha256=checksum(path),
        checked=plate.header.frames,
        alpha_threshold=128,
        bounds_px_xyxy=union if covered else None,
        empty_frames=empty,
        opaque_frames=opaque,
        touches_border=edges,
        coverage=[min(visible_counts) / (w * h), max(visible_counts) / (w * h)],
        depth_range=[dmin, dmax] if covered and bits else None,
        depth_bits=sorted(bits),
        warnings=warnings,
    )
