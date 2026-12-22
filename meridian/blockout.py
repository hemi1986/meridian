"""A metric first set from one annotated study. This is a geometric sketch, not a reconstruction."""

import tempfile
from math import atan, atan2, degrees
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from PIL import Image
from pydantic import Field, model_validator

from .alignment import framing, relative_photo
from .briefing import Credit, load_brief
from .catalog import Dimension, Solid
from .geo import Y, unit
from .io import PACKAGE, checksum, dumps, local, read, write, write_json, write_yaml
from .ruler import Ruler, orient, pixels
from .spec import Color, Name, Record, RefId
from .staging import Storyboard
from .venue import Venue

Pixel = tuple[float, float]
Segment = tuple[float, float, float, float]
Level = Annotated[float, Field(ge=-10000, le=10000)] | Name


class Gauge(Record):
    base: Pixel
    top: Pixel
    height_m: Dimension
    basis: Literal["measured", "assumed"]


class Pin(Record):
    pixel: Pixel
    plane: Level | None = None
    x: Level | None = None
    z: Level | None = None
    above: Name | None = None

    @model_validator(mode="after")
    def axis(self):
        if sum(v is not None for v in (self.plane, self.x, self.z, self.above)) > 1:
            raise ValueError("use one plane (x, z or horizontal) or a vertical above a known point")
        return self


class Box(Record):
    at: Name
    opposite: Name | None = None
    span: tuple[Dimension, Dimension] | None = None
    base: Level = 0
    top: Level
    color: Color = "b6c4ca"

    @model_validator(mode="after")
    def bounds(self):
        if bool(self.opposite) == bool(self.span):
            raise ValueError("use opposite corners or a centred span")
        return self


class Control(Record):
    x: Name
    z: Name
    level: Level = 0
    pixel: Pixel


class Blockout(Record):
    version: Literal[1]
    source: RefId
    x_lines: list[Segment] = Field(min_length=2, max_length=64)
    z_lines: list[Segment] = Field(min_length=2, max_length=64)
    y_lines: list[Segment] = Field(default_factory=list, max_length=64)
    fov: float | None = Field(None, ge=2, le=145)
    scale: Gauge
    pins: dict[Name, Pin] = Field(default_factory=dict, max_length=512)
    blocks: dict[Name, Box] = Field(min_length=1, max_length=256)
    checks: dict[Name, Control] = Field(default_factory=dict, max_length=256)
    max_error_px: float = Field(6, ge=0.01, le=300)
    target: Name
    format: Literal["16x9", "9x16"] = "16x9"

    @model_validator(mode="after")
    def references(self):
        if self.target not in self.blocks:
            raise ValueError("target must name one of the proposed boxes")
        if {"origin", "datum", "scale"} & self.pins.keys():
            raise ValueError("origin, datum and scale are reserved for the vertical reference")
        used = {self.scale.base, self.scale.top, *(p.pixel for p in self.pins.values())}
        for a, b, c, d in self.x_lines + self.y_lines + self.z_lines:
            used.update([(a, b), (c, d)])
        for name, c in self.checks.items():
            if c.pixel in used:
                raise ValueError(f"{name}: reserve distinct image points for controls")
            used.add(c.pixel)
        return self


def locate(spec, ruler):
    """Solve labelled points independent of YAML key order. No depth is inferred without a plane."""
    points = {"origin": np.zeros(3), "datum": np.array([0, spec.scale.height_m, 0.0])}
    errors = {"scale": ruler.deviation}
    sensitivity = {}

    def height(level, axis=1):
        if isinstance(level, str):
            if level not in points:
                raise ValueError(f"unknown level {level}")
            return float(points[level][axis])
        return level or 0.0

    todo = dict(spec.pins)
    while todo:
        progress = False
        for key, p in list(todo.items()):
            axis = 0 if p.x is not None else (2 if p.z is not None else 1)
            parent = p.above or (p.x, p.plane, p.z)[axis]
            if isinstance(parent, str) and parent not in points:
                continue
            if p.above:
                loc, e = ruler.vertical(points[p.above], p.pixel)
                errors[key] = e
            else:
                offset = height(parent, axis)
                loc = ruler.plane(p.pixel, axis, offset)
                # Largest local sensitivity along either pixel axis, keeping lens and scale fixed.
                v = ruler.ray(p.pixel)
                dv = ruler.lens["rotation"][:2] / ruler.lens["focal_px"]
                jac = (dv - dv[:, axis : axis + 1] * v[None, :] / v[axis]) * (
                    (offset - ruler.eye[axis]) / v[axis]
                )
                sensitivity[key] = float(np.linalg.norm(jac, axis=1).max())
            points[key] = loc
            del todo[key]
            progress = True
        if not progress:
            raise ValueError(f"unknown or circular pin references: {sorted(todo)}")

    def get(name):
        if name not in points:
            raise ValueError(f"unknown pin {name}")
        return points[name]

    boxes = []
    for name, b in spec.blocks.items():
        p = get(b.at)[[0, 2]]
        if b.opposite:
            q = get(b.opposite)[[0, 2]]
            x, z = (p + q) * 0.5
            width, depth = np.abs(p - q)
        else:
            x, z = p
            width, depth = b.span
        base, top = height(b.base), height(b.top)
        if top - base <= 0.001 or min(width, depth) <= 0.001:
            raise ValueError(f"{name}: inverted or empty box")
        params = Solid(size=(width, top - base, depth), color=b.color).model_dump()
        boxes.append(dict(id=name, asset="kit.solid@1", pos=[x, (base + top) / 2, z], params=params))

    checks = {}
    for name, c in spec.checks.items():
        xyz = [get(c.x)[0], height(c.level), get(c.z)[2]]
        prediction = ruler.pixel(xyz)
        error = float(np.linalg.norm(prediction - pixels(c.pixel, ruler.size)))
        checks[name] = dict(
            world=xyz, pixel=c.pixel, projected=prediction, error_px=error, ok=error <= spec.max_error_px
        )
    # A likely modelling error when hidden feet are located on the wrong plane.
    # Record interpenetration, but allow intentional combinations of boxes.
    sizes = np.array([b["params"]["size"] for b in boxes])
    centre = np.array([b["pos"] for b in boxes])
    lo, hi = centre - sizes * 0.5, centre + sizes * 0.5
    pairs = []
    for i, box in enumerate(boxes):
        span = np.minimum(hi[i], hi[:i]) - np.maximum(lo[i], lo[:i])
        for j in np.nonzero((span > 0.001).all(1))[0]:
            pairs.append(dict(a=boxes[j]["id"], b=box["id"], depth_m=span[j]))
    return dict(
        overlaps=pairs,
        pins=points,
        boxes=boxes,
        vertical_error_px=errors,
        plane_m_per_px=sensitivity,
        controls=checks,
    )


def measure(spec, size):
    camera = orient((spec.x_lines, spec.y_lines, spec.z_lines), size, spec.fov)
    ruler = Ruler(camera, size, spec.scale.base, spec.scale.top, spec.scale.height_m)
    result = locate(spec, ruler)
    issues = []
    if max(camera["line_error_px"]) > spec.max_error_px:
        issues.append("edge directions exceed tolerance")
    if camera["lens_sensitivity_deg_per_px"] > 5 or camera["pose_sensitivity_deg_per_px"] > 6:
        issues.append("unstable camera. Use more widely separated edges, longer marks or a known lens")
    if max(result["vertical_error_px"].values()) > spec.max_error_px:
        issues.append("vertical registration exceeds tolerance")
    for name, c in result["controls"].items():
        if not c["ok"]:
            issues.append(f"{name}: withheld control exceeds tolerance")
    return dict(
        ok=not issues,
        issues=issues,
        size=size,
        camera=camera,
        eye=ruler.eye,
        assumed=spec.scale.basis == "assumed",
        geometry=spec.model_dump(exclude_none=True),
        **result,
    )


def build(spec, doc, fps):
    """Write a separate short camera survey. Never replace the author's timed board."""
    target = next(b for b in doc["boxes"] if b["id"] == spec.target)
    eye = doc["eye"]
    c = doc["camera"]
    forward = c["rotation"][2]
    right = unit(np.cross(forward, Y))
    up = np.cross(right, forward)
    roll = degrees(atan2(c["rotation"][0] @ up, c["rotation"][0] @ right))
    tr = np.eye(4)
    tr[:3, 3] = target["pos"]
    distance = (tr[:3, 3] - eye) @ forward
    if distance <= 0.02:
        raise ValueError("pick a visible target in front of the lens")
    aspect = 16 / 9 if spec.format == "16x9" else 9 / 16
    w, h = doc["size"]
    fov = degrees(2 * atan(min(h, w / aspect) / (2 * c["focal_px"])))
    patch = framing(eye, eye + forward * distance, roll, fov, tr, spec)
    if not patch:
        raise ValueError("camera outside studio framing range")
    venue = dict(
        version=1,
        seed=int(doc["sha256"][:8], 16),
        environment=dict(sun=[0.25, 0.84, 0.42]),
        objects=doc["boxes"],
    )
    board = dict(
        version=1,
        id="blockout",
        title="Blockout",
        fps=fps,
        sets=dict(site="venue.yaml"),
        deliver_portrait=spec.format == "9x16",
        shots=[
            dict(
                shot="study",
                world="site",
                frames=2 * fps,
                note="Single-view geometry check. Compare the centred crop.",
                **patch,
            )
        ],
    )
    Venue.model_validate(venue)
    Storyboard.model_validate(board)
    return board, venue


def page(doc, photo):
    files = PACKAGE / "viewer"
    html = (files / "blockout.html").read_text("utf8")
    payload = dumps(dict(**doc, photo=photo)).replace("<", "\\u003c")
    return (
        html.replace("@@CSS@@", (files / "blockout.css").read_text("utf8"))
        .replace("@@JS@@", (files / "blockout.js").read_text("utf8"))
        .replace("@@DATA@@", payload)
    )


def blockout(brief, spec_path, out):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("use a new folder for the measured set")
    spec = Blockout.model_validate(read(Path(spec_path)))
    entrance = load_brief(brief)
    study = next((r for r in entrance.studies if r.id == spec.source), None)
    if study is None:
        raise ValueError("select one of the verified photos in the brief")
    src = Path(brief).resolve().parent
    photo = local(src, study.file)
    roles = local(src, "studio/studies.json")
    credit = None
    if roles.is_file():
        provenance = read(roles)
        if not isinstance(provenance, dict):
            raise ValueError("expected study metadata by reference id")
        if study.id in provenance:
            cr = Credit.model_validate(provenance[study.id])
            if cr.sha256 != study.sha256:
                raise ValueError("unverified credit for the selected photograph")
            credit = cr.credit
    with Image.open(photo) as img:
        size = img.size
        if img.getexif().get(274) in (5, 6, 7, 8):
            size = size[::-1]
    doc = measure(spec, size)
    doc.update(
        version=1, sha256=study.sha256, request=checksum(Path(spec_path)), source=study.id, credit=credit
    )
    result = dict(
        ok=doc["ok"],
        issues=doc["issues"],
        assumed=doc["assumed"],
        check_count=len(doc["controls"]),
        worst_check_px=max((c["error_px"] for c in doc["controls"].values()), default=None),
        fov=doc["camera"]["fov"],
        blocks=len(doc["boxes"]),
        overlaps=len(doc["overlaps"]),
    )
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".blockout-") as work:
        root = Path(work) / "result"
        root.mkdir()
        write_json(root / "blockout.json", doc)
        write(root / "Blockout.html", page(doc, relative_photo(photo, out)))
        if doc["ok"]:
            board, venue = build(spec, doc, entrance.fps)
            for name, data in {"board": board, "venue": venue}.items():
                write_yaml(root / (name + ".yaml"), data)
                result[name] = out / (name + ".yaml")
        root.rename(out)
    return dict(**result, viewer=out / "Blockout.html", report=out / "blockout.json")
