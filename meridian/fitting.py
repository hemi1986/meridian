"""Deterministic, bounded, multi-view fitting of actual studio geometry on the CPU."""

from dataclasses import dataclass
from math import ceil, floor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from numba import njit
from PIL import Image

from . import forge
from .fit_views import PropFit, Reference, reference
from .io import checksum, local, read, write_json, write_yaml
from .kit import Kit


@njit(cache=True)
def silhouette(uv, faces, height, width):
    """Union of both windings at integer pixel centres, including triangle boundaries."""
    mask = np.zeros((height, width), np.bool_)
    for i, j, k in faces:
        ax, ay = uv[i]
        bx, by = uv[j]
        cx, cy = uv[k]
        det = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(det) < 1e-10:
            continue
        x0 = max(0, ceil(min(ax, bx, cx) - 1e-7))
        x1 = min(width - 1, floor(max(ax, bx, cx) + 1e-7))
        y0 = max(0, ceil(min(ay, by, cy) - 1e-7))
        y1 = min(height - 1, floor(max(ay, by, cy) + 1e-7))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if mask[y, x]:
                    continue
                u = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / det
                v = ((y - ay) * (bx - ax) - (x - ax) * (by - ay)) / det
                if u >= -1e-7 and v >= -1e-7 and u + v <= 1.0000001:
                    mask[y, x] = True
    return mask


@dataclass
class Mesh:
    vertices: np.ndarray
    faces: np.ndarray
    anchors: dict

    def project(self, ref, shape):
        camera = ref.camera
        scale = np.array(shape[::-1]) / ref.mask.shape[::-1]
        uv = (camera.project(self.vertices[:, :3]) + 0.5) * scale - 0.5
        errors = {}
        for name, xy in ref.photo.points.items():
            if name not in self.anchors:
                raise ValueError(f"{ref.photo.id}: missing kit anchor {name}")
            pos = camera.project(self.anchors[name].pos)
            errors[name] = dict(expected=xy, measured=pos, distance_px=float(np.linalg.norm(pos - xy)))
        return silhouette(uv, self.faces, *shape), errors


def recipe(raw, values):
    return {**raw, "parameters": {**raw.get("parameters", {}), **values}}


def construct(raw, values):
    kit = Kit.model_validate(recipe(raw, values))
    v, f, anchors, _ = kit.assemble()
    if not len(f):
        raise ValueError("kit has no visible geometry")
    return Mesh(np.ascontiguousarray(v, dtype="<f4"), f, anchors)


class Target:
    """Only optimisation views enter this objective. Point errors are in original pixels."""

    def __init__(self, ref: Reference, side):
        self.ref = ref
        self.mask = ref.mask
        if max(self.mask.shape) > side:
            scale = side / max(self.mask.shape)
            size = tuple(max(1, round(d * scale)) for d in self.mask.shape[::-1])
            self.mask = np.asarray(Image.fromarray(self.mask).resize(size, Image.Resampling.NEAREST))
        if not self.mask.any() or self.mask.all():
            raise ValueError(f"{ref.photo.id}: increase search_side or crop and recalibrate")
        self.count = int(np.count_nonzero(self.mask))
        self.diagonal = float(np.hypot(*(np.ptp(a) + 1 for a in np.nonzero(ref.mask))))

    def loss(self, mesh):
        mask, errors = mesh.project(self.ref, self.mask.shape)
        overlap = int(np.count_nonzero(mask & self.mask))
        union = self.count + np.count_nonzero(mask) - overlap
        loss = 1 - overlap / union
        if errors:
            loss += sum(p["distance_px"] for p in errors.values()) / (len(errors) * self.diagonal)
        return loss


def search(raw, vary, targets, budget):
    """One bounded axial pair per step. No random initialisation, no render or file per trial."""

    def evaluate(values):
        mesh = construct(raw, values)
        return sum(t.loss(mesh) for t in targets) / len(targets)

    start = raw.get("parameters", {})
    for key, (a, b) in vary.items():
        if key not in start or not a <= start[key] <= b:
            raise ValueError(f"{key}: need a declared parameter with its initial value inside vary")
    values = {key: start[key] for key in sorted(vary)}
    best = initial = evaluate(values)
    trials = 1
    rejected = 0
    effects = set()
    history = []
    failures = {}
    for level in range(8):
        if trials >= budget:
            break
        for key in values:
            if trials >= budget:
                break
            a, b = vary[key]
            step = (b - a) / (4 * 2**level)
            current = chosen = values[key]
            baseline = best
            proposals = [max(a, current - step), min(b, current + step)]
            # Halving alone can only travel half the interval. Keep a long step available
            # while the optimum is moving away from a start near one end.
            stride = (b - a) / 4
            if abs(current - start[key]) >= 1.5 * stride:
                farther = current + (stride if current > start[key] else -stride)
                if a <= farther <= b:
                    proposals.append(farther)
            for candidate in proposals:
                if candidate == current or trials >= budget:
                    continue
                trials += 1
                try:
                    score = evaluate({**values, key: candidate})
                except ValueError as exc:
                    rejected += 1
                    failures.setdefault(key, str(exc)[:240])
                    continue
                if abs(score - baseline) > 1e-12:
                    effects.add(key)
                if score < best - 1e-12:
                    chosen, best = candidate, score
            if chosen != current:
                values[key] = chosen
                history.append(dict(parameter=key, value=chosen, loss=best))
    if rejected and rejected == trials - 1:
        raise ValueError(f"all variations invalid, check continuous parameters and limits: {failures}")
    return values, dict(
        trials=trials,
        rejected=rejected,
        first_errors=failures,
        initial_loss=initial,
        final_loss=best,
        improvements=history,
        no_observed_effect=sorted(set(values) - effects),
        at_bound=[k for k, v in values.items() if v in vary[k]],
    )


def load_views(base, plan, purpose):
    result = []
    for view in plan.views:
        if view.purpose == purpose:
            try:
                result.append(reference(base, view))
            except ValueError as exc:
                raise ValueError(f"{view.id}: {exc}") from exc
    return result


def fit_prop(plan, out):
    from .fit_review import review

    path, out = Path(plan).resolve(), Path(out).resolve()
    if out.exists():
        raise ValueError("choose a new output directory")
    spec = PropFit.model_validate(read(path))
    inputs = dict(plan=checksum(path))
    fit = load_views(path.parent, spec, "fit")
    if spec.trace:
        from .fit_trace import trace_recipe

        raw = trace_recipe(spec.trace, fit)
    else:
        source = local(path.parent, spec.recipe)
        raw = read(source)
        inputs["recipe"] = checksum(source)
    kit = Kit.model_validate(raw)
    targets = [Target(ref, spec.search_side) for ref in fit]
    values, progress = search(raw, spec.vary, targets, spec.budget)
    before, after = construct(raw, {}), construct(raw, values)
    # No holdout image, calibration solve, metric or threshold is used by search.
    withheld = load_views(path.parent, spec, "holdout")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix=".fit-") as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        fitted = stage / "Fitted.kit.yaml"
        write_yaml(fitted, recipe(raw, values))
        prop = forge.save(
            stage / "Fitted.mprop",
            after.vertices,
            after.faces,
            title=kit.title,
            anchors=after.anchors,
            aging=kit.stamp(),
        )
        report = review(stage, fit, withheld, before, after, kit, spec, values, progress, path.parent, out)
        write_json(
            stage / "fit.json",
            dict(
                version=1,
                **report,
                inputs=inputs,
                search=progress,
                files={p.name: checksum(p) for p in (fitted, prop)},
            ),
        )
        stage.rename(out)
    return dict(
        ok=report["ok"],
        verified=report["verified"],
        depth_estimated=report["depth_estimated"],
        parameters=values,
        trials=progress["trials"],
        before=report["before"],
        after=report["after"],
        prop=out / prop.name,
        recipe=out / fitted.name,
        report=out / "fit.json",
        review=out / "Fit.html",
    )
