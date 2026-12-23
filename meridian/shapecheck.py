"""Evaluate supplied silhouettes and surface correspondences without fitting to them."""

import tempfile
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from PIL import Image, ImageOps
from pydantic import Field, model_validator
from scipy.ndimage import binary_erosion, distance_transform_edt

from .contact import Pin, Surfaces
from .geo import unit
from .io import PACKAGE, checksum, dumps, local, read, write, write_json
from .project import Project
from .render import Profile
from .spec import RENDER_ROLES, Frame, Name, Record, RefId
from .studyprint import trace_cutouts
from .surfaces import material_name, substrates

Coordinate = Annotated[int, Field(ge=0, le=7680, strict=True)]
Tolerance = Annotated[float, Field(ge=0, le=9000)]
MAX_PIXELS = 4096 * 2160


class Window(Record):
    """Unscaled crop in the original film camera raster."""

    height: int = Field(strict=True, ge=144, le=4320, multiple_of=2)
    origin: tuple[Coordinate, Coordinate]


class View(Record):
    id: Name
    reference: RefId
    frame: Frame
    portrait: bool = False
    window: Window | None = None
    purpose: Literal["fit", "holdout"]
    channel: Literal["alpha", "mask"]
    scope: Literal["isolated", "visible"]
    min_iou: float = Field(gt=0, le=1)
    max_contour_px: Tolerance
    points: dict[Name, tuple[float, float]] = Field(default_factory=dict, max_length=128)
    max_point_px: Tolerance | None = None

    @model_validator(mode="after")
    def points_limit(self):
        if bool(self.points) != (self.max_point_px is not None):
            raise ValueError(f"{self.id}: provide max_point_px exactly when measuring landmarks")
        return self


class ShapeCheck(Record):
    version: Literal[1]
    subjects: list[Name] = Field(min_length=1, max_length=256)
    marks: dict[Name, Pin] = Field(default_factory=dict, max_length=128)
    views: list[View] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def correspondence(self):
        if len(set(self.subjects)) != len(self.subjects):
            raise ValueError("list every subject once")
        if len({v.id for v in self.views}) != len(self.views):
            raise ValueError("use distinct shape-check view IDs")
        if any(pin.object not in self.subjects for pin in self.marks.values()):
            raise ValueError("a landmark must be on one of the selected subjects")
        used = {name for v in self.views for name in v.points}
        if set(self.marks) != used:
            raise ValueError("provide a surface pin for every named point and use all marks")
        return self


def load_mask(path, view):
    with Image.open(path) as raw:
        if raw.format != "PNG" or getattr(raw, "n_frames", 1) != 1 or raw.width * raw.height > MAX_PIXELS:
            raise ValueError(f"{view.id}: use one still PNG up to {MAX_PIXELS} pixels")
        image = ImageOps.exif_transpose(raw)
        if view.channel == "alpha":
            if "A" not in image.getbands() and "transparency" not in image.info:
                raise ValueError(f"{view.id}: no alpha channel in reference")
            values = np.asarray(image.convert("RGBA").getchannel("A"))
        elif image.mode in ("1", "L") and "transparency" not in image.info:
            values = np.asarray(image.convert("L"))
        else:
            raise ValueError(f"{view.id}: use a 1-bit or 8-bit grayscale PNG for mask")
        mask = values >= 128
    if not mask.any() or mask.all():
        raise ValueError(f"{view.id}: reference needs foreground and background")
    return mask


def framing(view, size):
    edge = view.window.height if view.window else min(size)
    full = Profile(height=edge, portrait=view.portrait).size
    offset = view.window.origin if view.window else (0, 0)
    if (not view.window and size != full) or any(
        o + n > m for o, n, m in zip(offset, size, full, strict=True)
    ):
        raise ValueError(f"{view.id}: mask size {size} does not match the camera raster {full} and window")
    for name, pos in view.points.items():
        if not all(0 <= v <= n - 1 for v, n in zip(pos, size, strict=True)):
            raise ValueError(f"{view.id}: landmark {name} lies outside the supplied image")
    return full, offset


def metrics(reference, measured):
    """Measure errors both ways. A missing limb should not disappear in a pooled percentile."""
    matched = int(np.count_nonzero(reference & measured))
    supplied, rendered = int(reference.sum()), int(measured.sum())
    counts = dict(
        expected=supplied,
        actual=rendered,
        missing=supplied - matched,
        extra=rendered - matched,
        intersection=matched,
        iou=matched / (supplied + rendered - matched),
    )
    if not rendered:
        return dict(**counts, contour_p95_px=None, max_px=None, edges=None)
    shape = np.ones((3, 3), bool)
    a = reference & ~binary_erosion(reference, structure=shape)
    b = measured & ~binary_erosion(measured, structure=shape)

    def distances(start, end):
        d = distance_transform_edt(~end)[start]
        return dict(
            samples=len(d), p95_px=float(np.percentile(d, 95, method="higher")), max_px=float(np.max(d))
        )

    sides = dict(reference=distances(a, b), model=distances(b, a))
    return dict(
        **counts,
        contour_p95_px=max(r["p95_px"] for r in sides.values()),
        max_px=max(r["max_px"] for r in sides.values()),
        edges=sides,
    )


def bounds(node, pose, cam, size, full, offset):
    """Conservative projected rectangle. If the box crosses the lens plane, keep the full frame."""
    xyz = np.array([[node[x], node[1 + y], node[2 + z]] for x in (0, 4) for y in (0, 4) for z in (0, 4)])
    corners = xyz @ pose[:3, :3].T + pose[:3, 3] - cam.eye
    depth = corners @ cam.ahead
    if depth.max() <= 0 or depth.min() > 1600:
        return 0, 0, 0, 0
    if depth.min() <= 0.001:
        return 0, 0, *size
    f = full[1] * 0.5 / np.tan(np.deg2rad(cam.fov) * 0.5)
    uv = np.column_stack((corners @ cam.right, -corners @ cam.up)) * (f / depth[:, None])
    uv += np.subtract(np.multiply(full, 0.5), offset)
    low = np.maximum(0, np.floor(uv.min(0)) - 1)
    high = np.minimum(size, np.ceil(uv.max(0)) + 1)
    return tuple(map(int, (*low, *high)))


def projected(pins, marks, view, poses, camera, size, full, offset):
    rows = []
    directions = []
    for name, xy in view.points.items():
        pin = marks[name]
        point, _ = pins.sample(pin, view.frame, poses)
        mesh = pins.project.nodes[pin.object]
        slot = int(mesh.v[mesh.f[pin.triangle, 0], 11])
        u, v, z = camera.project(point, full[0] / full[1])
        pixel = np.array([u, v]) * full - 0.5 - offset
        angle = point - camera.eye
        distance = float(np.linalg.norm(angle))
        on_screen = bool(
            0.001 < z <= 1600 and np.all(pixel >= -0.5) and np.all(pixel < np.array(size) - 0.5)
        )
        rows.append(
            dict(
                id=name,
                object=pin.object,
                material_name=material_name(pins.project, slot),
                hit_material=None,
                expected=xy,
                world_m=point.tolist(),
                pixel=pixel.tolist() if z > 0.001 else None,
                in_frame=on_screen,
                distance_m=distance,
                hit=None,
                hit_m=None,
                error_px=float(np.linalg.norm(pixel - xy)) if z > 0.001 else None,
            )
        )
        directions.append(angle / distance if on_screen else camera.ahead)
    return rows, np.asarray(directions)


def measure_view(p, subjects, pins, marks, view, size):
    """Trace short strips so each high-resolution view has bounded working memory."""
    full, offset = framing(view, size)
    poses = p.rig.matrices(view.frame)
    cam = p.rig.camera(view.frame, view.portrait, matrices=poses)
    rows, directions = projected(pins, marks, view, poses, cam, size, full, offset)
    w, h = size
    depth = np.full((h, w), np.inf)
    measured = np.zeros((h, w), bool)
    selected = subjects if view.scope == "isolated" else None
    scale = 2 * np.tan(np.deg2rad(cam.fov) * 0.5) / full[1]
    dx = (np.arange(w, dtype=float) + offset[0] + 0.5 - full[0] * 0.5) * scale
    dy = (np.arange(h, dtype=float) + offset[1] + 0.5 - full[1] * 0.5) * scale
    for name, mesh, _, faces, nodes, tris, imported in substrates(p, view.frame, selected):
        pose = poses[name]
        x0, y0, x1, y1 = bounds(nodes[0], pose, cam, size, full, offset)
        if x1 <= x0 or y1 <= y0:
            continue
        rot = pose[:3, :3]
        eye = ((cam.eye - pose[:3, 3]) @ rot).reshape(1, 3)
        if rows:
            info = np.full((len(rows), 3), -1.0)
            dist = trace_cutouts(eye, directions @ rot, nodes, tris, imported, info)[0]
            for row, d, hit in zip(rows, dist, info, strict=True):
                if row["in_frame"] and hit[0] >= 0 and (row["hit_m"] is None or d < row["hit_m"]):
                    face = faces[int(hit[0])]
                    kind = int(mesh.v[mesh.f[face, 0], 11])
                    row.update(hit=name, hit_m=float(d), hit_material=material_name(p, kind))
        cols = cam.ahead + dx[x0:x1, None] * cam.right
        for start in range(y0, y1, 32):
            stop = min(start + 32, y1)
            rays = unit((cols[None, :, :] - dy[start:stop, None, None] * cam.up).reshape(-1, 3))
            at = trace_cutouts(eye, rays @ rot, nodes, tris, imported)[0]
            z = (at * (rays @ cam.ahead)).reshape(stop - start, x1 - x0)
            best = depth[start:stop, x0:x1]
            closer = (z < best) & (z <= 1600)
            best[closer] = z[closer]
            measured[start:stop, x0:x1][closer] = name in subjects
    for row in rows:
        # The ray must actually reach the selected surface, not another part
        # of this actor or a foreground prop at the same image coordinates.
        eps = max(0.00025, 2e-6 * row["distance_m"])
        visible = row["hit"] == row["object"] and abs(row["hit_m"] - row["distance_m"]) <= eps
        row.update(visible=visible, ok=visible and row["error_px"] <= view.max_point_px)
    return (
        measured,
        rows,
        dict(
            shot=cam.shot,
            size=size,
            full_size=full,
            origin=offset,
            eye_m=cam.eye.tolist(),
            ahead=cam.ahead.tolist(),
            up=cam.up.tolist(),
            fov_deg=cam.fov,
        ),
    )


def compare_one(p, surfaces, spec, view, ref, root, index, remaining):
    if view.frame >= p.scene.length:
        raise ValueError(f"{view.id}: frame beyond end of set")
    if view.scope == "visible" and p.rig.plates:
        raise ValueError(f"{view.id}: visible shape checks need a set without plates")
    path = local(p.root, ref["file"])
    reference = load_mask(path, view)
    if reference.size > remaining:
        raise ValueError("split shape checks into batches of at most 96 million pixels")
    model, points, camera = measure_view(
        p, set(spec.subjects), surfaces, spec.marks, view, reference.shape[::-1]
    )
    numbers = metrics(reference, model)
    fail = []
    if numbers["iou"] < view.min_iou:
        fail.append("iou")
    if numbers["contour_p95_px"] is None or numbers["contour_p95_px"] > view.max_contour_px:
        fail.append("contour")
    fail.extend("point/" + x["id"] for x in points if not x["ok"])
    label = f"{index:03d}-{view.id}"
    images = {}
    overlay = Image.fromarray(reference.astype(np.uint8) + model.astype(np.uint8) * 2)
    overlay.putpalette([13, 18, 23, 91, 185, 233, 255, 128, 85, 211, 218, 206])
    for kind, image in (
        ("reference", Image.fromarray(reference)),
        ("model", Image.fromarray(model)),
        ("overlay", overlay),
    ):
        target = root / f"{label}-{kind}.png"
        image.save(target)
        images[kind] = dict(file=target.name, sha256=checksum(target))
    return dict(
        id=view.id,
        ok=not fail,
        failed=fail,
        source_sha256=ref["sha256"],
        view=view.model_dump(exclude_none=True),
        camera=camera,
        metrics=numbers,
        points=points,
        images=images,
    ), reference.size


def shape_check(project, plan, out, cache=None):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("choose a new output folder for shape-check")
    spec = ShapeCheck.model_validate(read(Path(plan)))
    p = Project(project, cache)
    for name in spec.subjects:
        if name not in p.rig.ids or name in p.rig.plates:
            raise ValueError(f"{name}: select a rigid scene mesh or skinned actor")
    roles = {}
    for v in spec.views:
        ref = p.refs.get(v.reference)
        if not ref or ref.get("kind") != "image" or ref["role"] in RENDER_ROLES or not ref.get("file"):
            raise ValueError(f"{v.id}: use a registered local study image")
        if roles.setdefault(ref["sha256"], v.purpose) != v.purpose:
            raise ValueError("the same input cannot count as a fitting view and a holdout")
    surfaces = Surfaces(p)
    for pin in spec.marks.values():
        surfaces.check(pin)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".shape-") as work:
        root = Path(work) / "proof"
        root.mkdir()
        views = []
        remaining = 96_000_000
        for i, v in enumerate(spec.views):
            row, n = compare_one(p, surfaces, spec, v, p.refs[v.reference], root, i, remaining)
            views.append(row)
            remaining -= n
        groups = {}
        for purpose in ("holdout", "fit"):
            subset = [r for r in views if r["view"]["purpose"] == purpose]
            groups[purpose] = dict(
                views=len(subset),
                distinct_sources=len({r["source_sha256"] for r in subset}),
                passed=sum(r["ok"] for r in subset),
                min_iou=min((r["metrics"]["iou"] for r in subset), default=None),
            )
        failed = [r["id"] for r in views if not r["ok"]]
        summary = dict(ok=not failed, failed=failed, groups=groups)
        doc = dict(
            version=1,
            scene=p.identity,
            title=p.scene.title,
            request=checksum(Path(plan)),
            subjects=spec.subjects,
            marks=spec.marks,
            views=views,
            **summary,
        )
        write_json(root / "shape.json", doc)
        source = (PACKAGE / "viewer/shape.html").read_text(encoding="utf-8")
        write(root / "Shape.html", source.replace("__REPORT__", dumps(doc).replace("<", r"\u003c")))
        root.rename(out)
    return dict(**summary, report=out / "shape.json", viewer=out / "Shape.html")
