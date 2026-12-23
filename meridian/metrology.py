"""Measurements on one physical plane in an upright, undistorted study.

The fit uses only four marks and the two dimensions. Never adjust it using
a control, a requested object dimension or the desired framing of a shot.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .artdirection import Guide, PlaneMeasure
from .io import checksum, read

SQUARE = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
DIRECTIONS = np.array([[1.0, 0.0], [-1.0, 0.0], [0.0, 1.0], [0.0, -1.0]])


def length_px(size, line, name):
    a, b = np.asarray(line, dtype=float) * size
    length = float(np.linalg.norm(b - a))
    if length < 3.0 - 1e-10:
        raise ValueError(f"{name}: segments must span at least three pixels")
    return length


def baseline(size, gauge):
    name = f"{gauge.object}.{gauge.field}"
    span = length_px(size, gauge.span, name)
    ruler = length_px(size, gauge.baseline, name)
    return dict(
        **gauge.model_dump(),
        span_px=round(span, 3),
        baseline_px=round(ruler, 3),
        value_m=round(span / ruler * gauge.baseline_m, 4),
    )


def transform(matrix, points, name):
    """Apply one or a batch of homographies, rejecting points beyond the horizon."""
    q = np.asarray(points, dtype=np.float64)
    xyw = np.concatenate((q, np.ones_like(q[..., :1])), axis=-1) @ np.swapaxes(matrix, -2, -1)
    if np.any(xyw[..., 2] <= 1e-9) or not np.isfinite(xyw).all():
        raise ValueError(f"{name}: marks cross or approach the plane horizon. Choose a nearer reference")
    return xyw[..., :2] / xyw[..., 2:3]


def calibration(size, corners, name):
    """Forward unit rectangle → upright UV. First axis follows labelled width.

    Test convexity, winding and skinny corners at the original pixel scale.
    Solve with normalized image coordinates and h33=1, fixed at visible
    corner 0. No inverse intrinsics or camera pose are needed.
    """
    p = np.asarray(corners, dtype=np.float64)
    d = (np.roll(p, -1, axis=-2) - p) * size
    e = np.roll(d, -1, axis=-2)
    cross = d[..., 0] * e[..., 1] - d[..., 1] * e[..., 0]
    if np.any(cross <= 0):
        raise ValueError(f"{name}: four distinct corners must be convex and clockwise in the upright image")
    # Perpendicular distance from each vertex to the opposite adjacent edge.
    altitude = cross / np.maximum(np.linalg.norm(d, axis=-1), np.linalg.norm(e, axis=-1))
    if np.any(altitude < 3.0 - 1e-9):
        raise ValueError(f"{name}: calibration corners need at least three pixels of clearance")
    paired = np.repeat(p[None, :, :], 17, axis=0)
    for i in range(4):
        paired[1 + 4 * i : 5 + 4 * i, i, :] += DIRECTIONS / size
    # Row [u, v, 1, 0, 0, 0, -x*u, -x*v] and the corresponding row for y.
    a = np.zeros((len(paired), 8, 8))
    a[:, ::2, :2] = SQUARE
    a[:, ::2, 2] = 1.0
    a[:, 1::2, 3:5] = SQUARE
    a[:, 1::2, 5] = 1.0
    a[:, :, 6:] = -(paired[..., None] * SQUARE[:, None, :]).reshape(-1, 8, 2)
    try:
        # Keep a trailing singleton for the stacked solve in NumPy 1 and 2.
        sol = np.linalg.solve(a, paired.reshape(-1, 8, 1))
        forward = np.concatenate((sol[..., 0], np.ones((len(a), 1))), axis=1).reshape(-1, 3, 3)
        back = np.linalg.inv(forward)
    except np.linalg.LinAlgError as error:
        raise ValueError(f"{name}: unstable calibration, choose a larger rectangle") from error
    if not np.allclose(transform(forward, SQUARE, name), paired, atol=2e-10, rtol=0.0):
        raise ValueError(f"{name}: unstable projection of the corners")
    return forward[0], back


class Rectifier:
    """One exact fit plus images of all one-pixel, single-coordinate perturbations."""

    def __init__(self, size, name, plane):
        self.size = np.asarray(size, dtype=float)
        self.dim = np.array([plane.width_m, plane.height_m])
        self.forward, self.back = calibration(self.size, plane.corners, name)
        self.name = name
        self.plane = plane

    def variations(self, uv, name):
        """One pixel in either direction at each corner and then at each feature."""
        points = np.asarray(uv, dtype=np.float64)
        moved = np.repeat(points[None], 4 * len(points), axis=0)
        for i in range(len(points)):
            moved[4 * i : 4 * i + 4, i] += DIRECTIONS / self.size
        unchanged = transform(self.back, points, name)
        outside = bool(np.any((unchanged[0] < -1e-8) | (unchanged[0] > 1 + 1e-8)))
        return np.concatenate((unchanged, transform(self.back[0], moved, name))) * self.dim, outside

    def segment(self, line, label):
        name = f"{self.name}/{label}"
        pixels = length_px(self.size, line.span, name)
        trials, outside = self.variations(line.span, name)
        distances = np.linalg.norm(trials[:, 1] - trials[:, 0], axis=1)
        value = float(distances[0])
        shift = float(np.max(np.abs(distances - value)))
        errors = []
        if outside and not line.allow_extrapolation:
            errors.append(
                f"{name}: outside the rectangle. Check coplanarity before enabling allow_extrapolation"
            )
        if line.max_shift_m is not None and shift > line.max_shift_m + 1e-10:
            errors.append(f"{name}: one-pixel shift {shift:.6g} m exceeds {line.max_shift_m:g} m")
        if round(value, 4) <= 0:
            errors.append(f"{name}: feature smaller than studio measurement resolution")
        if isinstance(line, PlaneMeasure):
            extra = dict(assumption=self.plane.assumption, basis=self.plane.basis)
        else:
            delta = value - line.expected_m
            if abs(delta) > line.tolerance_m + 1e-10:
                errors.append(
                    f"{name}: independent check differs by {delta:+.6g} m, tolerance {line.tolerance_m:g} m"
                )
            extra = dict(delta_m=round(delta, 8))
        return dict(
            **line.model_dump(exclude_none=True),
            **extra,
            span_px=round(pixels, 3),
            endpoints_m=np.round(trials[0], 8).tolist(),
            value_m=round(value, 4),
            raw_m=round(value, 8),
            shift_m=round(shift, 8),
            extrapolated=outside,
            ok=not errors,
            errors=errors,
        )

    def contact(self, mark, layout, key):
        """Recover the contact in its support frame, separately from any validation image."""
        name = f"{self.name}/{key}"
        uv = [mark.center, *(mark.axis or ())]
        trials, outside = self.variations(uv, name)
        angle = np.radians(layout.yaw_deg)
        c, s = np.cos(angle), np.sin(angle)
        # Row vectors, projected XZ block of the engine's positive Y rotation.
        coords = (trials - self.dim * 0.5) @ [[c, -s], [s, c]] + layout.origin_m
        delta = np.linalg.norm(coords[:, 0] - coords[0, 0], axis=1)
        shift = float(delta.max())
        errors = []
        if outside:
            errors.append(f"{name}: mark outside the measured support rectangle")
        if mark.max_shift_m is not None and shift > mark.max_shift_m + 1e-10:
            errors.append(f"{name}: one-pixel shift {shift:.6g} m exceeds {mark.max_shift_m:g} m")
        result = dict(
            **mark.model_dump(exclude_none=True),
            at_m=np.round(coords[0, 0], 8).tolist(),
            shift_m=round(shift, 8),
            perturbations=len(trials) - 1,
        )
        if mark.axis is not None:
            length_px(self.size, mark.axis, name)
            along = coords[:, 2] - coords[:, 1]
            yaw = np.degrees(np.arctan2(-along[:, 1], along[:, 0]))
            swing = float(np.max(np.abs((yaw - yaw[0] + 180) % 360 - 180)))
            if mark.max_turn_deg is not None and swing > mark.max_turn_deg + 1e-10:
                errors.append(f"{name}: one-pixel turn {swing:.6g} degrees exceeds {mark.max_turn_deg:g}")
            result.update(
                yaw_deg=round(float((yaw[0] + 180) % 360 - 180), 7),
                turn_deg=round(swing, 7),
                axis_m=np.round(coords[0, 1:], 8).tolist(),
            )
        return dict(**result, errors=errors, ok=not errors)

    def layout(self, layout):
        spec = layout.model_dump(exclude={"pin", "verify"})
        for mode, marks in (("pin", layout.pin), ("verify", layout.verify)):
            spec[mode] = {key: self.contact(m, layout, key) for key, m in marks.items()}
        return spec

    def report(self):
        a, b = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 5))
        grid = transform(self.forward, np.stack((a, b), axis=-1), self.name)
        lines = [list(pair) for u in (grid, grid.transpose(1, 0, 2)) for pair in zip(u[:, 0], u[:, -1])]
        checks = [self.segment(c, c.id) for c in self.plane.checks]
        layout = self.layout(self.plane.layout) if self.plane.layout else None
        contacts = [r for mode in ("pin", "verify") for r in layout[mode].values()] if layout else []
        return dict(
            **self.plane.model_dump(exclude={"checks", "layout"}),
            **({"layout": layout} if layout else {}),
            checks=checks,
            unit_to_image=np.round(self.forward, 14).tolist(),
            image_to_unit=np.round(self.back[0], 14).tolist(),
            grid=np.round(lines, 9).tolist(),
            ok=all(c["ok"] for c in checks + contacts),
        )


def observe(size, obs):
    """Same quantities and acceptance bounds for the CLI and the actual build."""
    planes = {key: Rectifier(size, key, plane) for key, plane in obs.planes.items()}
    notes = {key: p.report() for key, p in planes.items()}
    gauges = [
        planes[m.plane].segment(m, f"{m.object}.{m.field}")
        if isinstance(m, PlaneMeasure)
        else baseline(size, m)
        for m in obs.measurements
    ]
    failed = [e for p in notes.values() for c in p["checks"] for e in c["errors"]]
    failed.extend(
        e
        for p in notes.values()
        if "layout" in p
        for mode in ("pin", "verify")
        for mark in p["layout"][mode].values()
        for e in mark["errors"]
    )
    failed.extend(e for m in gauges for e in m.get("errors", []))
    return dict(planes=notes, measurements=gauges, errors=failed, ok=not failed)


def upright_size(src):
    """Match the orientation of ImageOps.exif_transpose without an extra full frame.

    Pillow's TIFF loader can already expose upright sizes when opened and
    rewrites the orientation when loaded. Delegate that path to the loader.
    """
    if src.format not in ("JPEG", "PNG", "WEBP"):
        src.load()
    return src.size[::-1] if src.getexif().get(274) in (5, 6, 7, 8) else src.size


def measure_study(image, guide, source=None, out=None, credits=None):
    """Check only the selected photograph. Other guide assets need not exist yet."""
    from .studies import IMAGE

    path = Path(image)
    if path.suffix.casefold() not in IMAGE:
        raise ValueError("measure requires a local still image")
    claimed = source if source is not None else path.name
    plan = Guide.model_validate(read(Path(guide)))
    labels = [o for o in plan.observations if o.source == claimed and (o.measurements or o.planes)]
    if not labels:
        raise ValueError(f"{claimed}: no length observations. Use the original filename or pass --source")
    digest = checksum(path)
    role = None
    if credits:
        from .briefing import Credit

        sources = read(Path(credits))
        if not isinstance(sources, dict) or claimed not in sources:
            raise ValueError(f"{claimed}: missing credit")
        role = Credit.model_validate(sources[claimed])
        if role.sha256 and role.sha256 != digest:
            raise ValueError(f"{claimed}: credit pins another image")
        if role.role not in ("geometry", "scale", "mood"):
            raise ValueError(f"{claimed}: use a geometry, scale or mood study")
    targets = set()
    for o in labels:
        if o.sha256 and o.sha256 != digest:
            raise ValueError(f"{claimed}: observation pins another image")
        for m in o.measurements:
            key = m.object, m.field
            request = plan.objects.get(m.object)
            if key in targets or (request and m.field in request.params):
                raise ValueError(f"{m.object}.{m.field}: specify a single measurement or override")
            targets.add(key)
    with Image.open(path) as src:
        size = upright_size(src)
        studies = [observe(size, o) for o in labels]
        report = dict(
            version=1,
            ok=all(study["ok"] for study in studies),
            source=claimed,
            file=path.name,
            sha256=digest,
            upright_size=list(size),
            observations=studies,
        )
        if role:
            report["attribution"] = role.model_dump(exclude_none=True)
        if out is not None:
            # Frame and pixel perturbations always use the full resolution.
            # Only the optional offline viewing copy needs decoded pixels.
            src.draft(None, (2560, 2560))
            ImageOps.exif_transpose(src, in_place=True)
            if checksum(path) != digest:
                raise ValueError("the supplied image changed during inspection")
            measurement_page(Path(out), report, src)
            report["report"] = str(out)
    return report


def measurement_page(path, report, upright):
    """Self-contained review copy. Preserve the measurement frame, strip camera metadata."""
    from base64 import b64encode
    from io import BytesIO

    from .io import PACKAGE, dumps

    if path.suffix.casefold() != ".html" or path.exists() or path.is_symlink():
        raise ValueError("--out needs a new .html file")
    assets = PACKAGE / "viewer"

    def resource(ext):
        return (assets / ("measure." + ext)).read_text(encoding="utf-8")

    page = resource("html").replace("/*STYLES*/", resource("css")).replace("/*APP*/", resource("js"))
    upright.thumbnail((2560, 2560), Image.Resampling.LANCZOS)
    copy = upright.convert("RGB")
    copy.info.clear()
    payload = BytesIO()
    copy.save(payload, format="PNG")
    page = page.replace("/*IMAGE*/", b64encode(payload.getvalue()).decode("ascii"))
    safe = dumps(report).replace("<", r"\u003c")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(page.replace("/*DATA*/", safe))
