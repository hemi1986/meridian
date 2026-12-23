"""Fit one observable length by moving the camera. Never rescale the set."""

import math

from scipy.optimize import brentq

from .director import compose
from .motion import BehindLens, Lens

# Deliberately tighter than the precision of a hand annotation. This is the
# numerical residual of the projection, not an estimate of measurement error.
EPS = 1e-8


def length(points, aspect):
    """Euclidean pixel length divided by image width, even on a diagonal."""
    (u, v), (x, y) = points
    return math.hypot(u - x, (v - y) / aspect)


def project(camera, poses, span, aspect):
    points = []
    for key in span.anchors:
        u, v, z = camera.project(poses[key][:3, 3], aspect)
        if z <= 0.079:
            raise BehindLens(f"{key} span point behind the near plane")
        points.append([float(u), float(v)])
    return length(points, aspect), points


def angles(requested, portrait):
    """Offer progressively larger changes in projected field, not linear FOV steps."""
    yield requested
    # Compose scales portrait angles before the cap. Use actual optical
    # angles for the search, then return to the stored move convention.
    ratio = 1.35 if portrait else 1.0
    upper = 82.0 if portrait else 91.0
    original = min(upper, requested * ratio)
    spread = math.tan(math.radians(original) / 2)
    seen = {original}
    for scale in (math.sqrt(0.5), math.sqrt(2), 0.5, 2.0, 0.25, 4.0):
        angle = min(upper, max(8.0 * ratio, math.degrees(2 * math.atan(spread * scale))))
        if all(abs(angle - v) > 1e-8 for v in seen):
            seen.add(angle)
            yield max(8.0, min(91.0, angle / ratio))


def fitter(search, portrait, span, frame):
    """Find a working distance on the far branch for each camera direction.

    Solve on the actual orbit spline, after screen placement, focus and mount.
    One scalar scales the whole move. Nothing is re-solved per rendered frame.
    Near-plane and roll singularities can break continuity, so validate the
    final residual independently of the root finder's convergence flag.
    """
    aspect = 9 / 16 if portrait else 16 / 9

    def fit(move):
        def error(radius):
            candidate = move.model_copy(update={"radius": radius})
            lens = Lens(compose(candidate, portrait), search.p.rig, search.shot, portrait=portrait)
            try:
                camera = search.camera(lens, frame)
                actual, _ = project(camera, search.pose[frame], span, aspect)
                return actual - span.width
            except BehindLens:
                return None

        def residual(radius):
            value = error(radius)
            # When stepping inwards from a distant view we may overstep the
            # near plane. Continue bracketing from the valid outer sample.
            return 10.0 if value is None else value

        low = math.nextafter(0.001, math.inf)
        if span.width > math.hypot(1, 1 / aspect):
            return None
        radius = 280.0
        outer = None
        while True:
            value = error(radius)
            if value is not None and abs(value) < 1e-12:
                return move.model_copy(update={"radius": radius})
            if outer is not None and (value is None or value > 0):
                result = brentq(residual, radius, outer, xtol=1e-14)
                real = error(result)
                if real is not None and abs(real) <= EPS:
                    return move.model_copy(update={"radius": result})
            if radius == low:
                return None
            outer = radius if value is not None and value < 0 else None
            radius = max(low, radius * 0.625)

    return fit


def verify(rig, row, tall, span):
    """Read back the winning lens after both formats and the cut are fixed."""
    start, stop = row["local"]
    frame = start + span.index(stop - start)
    aspect = 9 / 16 if tall else 16 / 9
    poses = rig.matrices(frame)
    camera = rig.camera(frame, tall, matrices=poses)
    actual, points = project(camera, poses, span, aspect)
    error = abs(actual - span.width)
    if not error <= EPS:
        raise ValueError(f"{row['shot']} at {frame}: selected lens missed the requested image span")
    return dict(
        frame=frame,
        local_frame=frame - start,
        anchors=list(span.anchors),
        expected=span.width,
        actual=actual,
        uv=points,
        error=error,
    )
