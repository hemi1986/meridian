"""CPU pinhole probes through the staged lenses. Compare isolated and in-set silhouettes."""

import shutil

import numpy as np
from PIL import Image

from .check_plan import ShotGoal
from .geo import unit
from .io import checksum, local
from .studyprint import trace_cutouts
from .surfaces import substrates


def rays(camera, shape):
    h, w = shape
    y, x = np.indices(shape, dtype=float)
    scale = 2 * np.tan(np.deg2rad(camera.fov) * 0.5) / h
    return unit(
        camera.ahead
        + (x.ravel()[:, None] + 0.5 - w / 2) * scale * camera.right
        - (y.ravel()[:, None] + 0.5 - h / 2) * scale * camera.up
    )


def measure(isolated, visible, owners, names, goal, whole):
    y, x = np.nonzero(isolated)
    area = len(x)
    shown = int(visible.sum())
    fraction = shown / max(1, area)
    hidden = owners[isolated & ~visible]
    ids, counts = np.unique(hidden[hidden >= 0], return_counts=True)
    blockers = sorted(((names[i], int(n)) for i, n in zip(ids, counts)), key=lambda p: -p[1])
    bounds = margin = None
    problems = []
    if not area:
        problems.append("outside")
    else:
        h, w = isolated.shape
        bounds = [
            float(x.min() / w),
            float(y.min() / h),
            float((x.max() + 1) / w),
            float((y.max() + 1) / h),
        ]
        margin = min(*bounds[:2], 1 - bounds[2], 1 - bounds[3])
        if not shown or fraction < goal.min_visible:
            problems.append("occluded")
        if area / isolated.size < goal.min_area:
            problems.append("small")
        if whole and margin <= goal.margin:
            problems.append("framing")
    return dict(
        visible=shown,
        isolated=area,
        fraction=fraction,
        share=shown / visible.size,
        bounds=bounds,
        margin=margin,
        blockers=dict(blockers[:3]),
        failures=problems,
    )


class Sensor:
    def __init__(self, view):
        self.view = view
        self.names = list(view.p.nodes)
        self.index = {k: i for i, k in enumerate(self.names)}
        ends = np.cumsum([len(mesh.v) for mesh in view.p.nodes.values()])
        if ends[-1] != len(view.v):
            raise ValueError("self-check needs a rigid staged world")
        self.owners = np.searchsorted(ends, view.faces[:, 0], side="right")
        self.bodies = {}
        self.poses = view.p.rig.matrices(0)

    def capture(self, frame, tall, subjects):
        shape = (192, 108) if tall else (108, 192)
        camera = self.view.p.rig.camera(frame, tall, matrices=self.poses)
        directions = rays(camera, shape)
        info = np.full((len(directions), 3), -1.0)
        depth, _ = self.view.trace(camera.eye[None, :], directions, info)
        seen = (depth < 1600) & (info[:, 0] >= 0)
        owners = np.full(len(depth), -1, dtype=int)
        owners[seen] = self.owners[info[seen, 0].astype(int)]
        needed = set().union(*subjects.values()) - self.bodies.keys()
        if needed:
            for name, _, _, _, nodes, tris, imported in substrates(self.view.p, 0, needed):
                self.bodies[name] = (nodes, tris, imported)
        for label, members in subjects.items():
            alone = np.zeros(len(depth), bool)
            for name in members:
                if name not in self.bodies:
                    continue
                tr = self.poses[name]
                rot = tr[:3, :3]
                eye = (camera.eye - tr[:3, 3]) @ rot
                hit, _ = trace_cutouts(eye[None, :], directions @ rot, *self.bodies[name])
                alone |= hit < 1600
            visible = np.isin(owners, [self.index[k] for k in members])
            # Include grazing hits from the merged single-precision world.
            yield label, (alone | visible).reshape(shape), visible.reshape(shape), owners.reshape(shape)


def preview(root, path, view, shot, frame, tall, existing):
    row = existing.get(shot, {})
    old = row.get("portrait", {}) if tall else row
    suffix = "-portrait" if tall else ""
    relative = f"views/{shot}{suffix}.jpg"
    if row.get("frame") == frame and old.get("file") == relative:
        source = local(root, relative)
        if source.is_file() and checksum(source) == old["sha256"]:
            shutil.copyfile(source, path)
            return
    view.picture(frame, 320 if tall else 180, tall=tall).save(path, quality=94, subsampling=0)


def reframe(code, lens, goal, records, override):
    """Only alter automatic framing for an explicit requirement, never fixed optics."""
    if override and any(getattr(override, k) is not None for k in ("fill", "screen", "span", "portrait")):
        return None
    if any(lens.get(k) for k in ("screen", "span", "portrait")):
        return None
    fill = lens.get("fill", 0.65)
    if code == "framing" and (goal.whole or goal.margin):
        factor = min(0.84, 0.96 - 2 * goal.margin)
    elif code == "small" and goal.min_area > ShotGoal.model_fields["min_area"].default:
        area = min(r["isolated"] for r in records) / (192 * 108)
        if area <= 0:
            return None
        factor = min(1.6, 1.05 * (goal.min_area / area) ** 0.5)
    else:
        return None
    result = round(min(0.98, max(0.1, fill * factor)), 5)
    if abs(result - fill) > 1e-5:
        return dict(path=f"shots.{lens['shot']}.fill", value=result)
    return None


def inspect_views(root, folder, source, view, plan, groups):
    sensor = Sensor(view)
    report = source.report
    existing = {v["shot"]: v for v in report["views"]}
    views = {}
    issues = []
    folder.mkdir()
    shots = {s.id for s in view.p.scene.shots}
    if unknown := plan.shots.keys() - shots:
        raise ValueError(f"unknown shots {sorted(unknown)}")
    for shot in view.p.scene.shots:
        first, stop = view.p.rig.spans[shot.id]
        middle = (first + stop - 1) // 2
        lens = report["lenses"][shot.id]
        goal = plan.shots.get(shot.id, ShotGoal())
        for aspect in plan.formats:
            tall = aspect == "9x16"
            key = f"{shot.id}-{aspect}"
            profile = lens.get("portrait", {}) if tall else {}
            required = [
                lens["target"],
                *lens.get("must_see", []),
                *profile.get("must_see", []),
                *goal.subjects,
            ]
            subjects = {}
            for target in required:
                name = target.partition(":")[0]
                members = [name] if name in sensor.index else groups.get(name, [])
                if not members:
                    issues.append(dict(code="missing_subject", view=key, object=name))
                else:
                    subjects[name] = members
            path = folder / (key + ".jpg")
            preview(root, path, view, shot.id, middle, tall, existing)
            samples = {name: [] for name in subjects}
            shape = (192, 108) if tall else (108, 192)
            mask = np.full((*shape, 3), [18, 25, 32], dtype=np.uint8)
            with Image.open(path) as image:
                gray = np.asarray(image.convert("L").resize(shape[::-1], Image.Resampling.BOX))
            for frame in sorted({first, middle, stop - 1}):
                for name, alone, visible, owners in sensor.capture(frame, tall, subjects):
                    whole = goal.whole if goal.whole is not None else name in report.get("props", {})
                    record = measure(alone, visible, owners, sensor.names, goal, whole or goal.margin > 0)
                    if frame == middle:
                        mask[alone & ~visible] = [244, 143, 69]
                        mask[visible] = [76, 215, 186]
                        if visible.any():
                            record["preview_luma_8bit"] = np.percentile(gray[visible], [5, 50, 95]).tolist()
                    samples[name].append(dict(frame=frame, **record))
            for name, records in samples.items():
                for code in sorted({c for r in records for c in r["failures"]}):
                    bad = [r for r in records if code in r["failures"]]
                    issues.append(
                        dict(
                            code=code,
                            view=key,
                            object=name,
                            frames=[r["frame"] for r in bad],
                            blockers=sorted({b for r in bad for b in r["blockers"]}),
                        )
                    )
                    if not tall and name == lens["target"].partition(":")[0]:
                        fix = reframe(code, lens, goal, records, source.guide.shots.get(shot.id))
                        if fix:
                            issues[-1]["suggestion"] = fix
            stencil = folder / (key + ".png")
            Image.fromarray(mask).save(stencil)
            views[key] = dict(
                shot=shot.id,
                format=aspect,
                frame=middle,
                note=shot.note,
                target=lens["target"],
                preview=path.name,
                sha256=checksum(path),
                mask=stencil.name,
                mask_sha256=checksum(stencil),
                subjects=samples,
            )
    return views, issues
