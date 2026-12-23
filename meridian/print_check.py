"""Measure a printed insert against the actual staged camera and ink triangles.

Units of screen distance refer to a 1080 pixel short edge. The test samples
static opaque visibility at frame centres, independent of the preview size.
It cannot check spelling, lighting, shutter blur, contrast, or comprehension.
"""

from math import radians, tan

import numpy as np

from .generators import archive

SIZES = {"landscape": (1920, 1080), "portrait": (1080, 1920)}


def label_mesh(mesh, title):
    """Probe one centroid per triangle and weigh by physical ink area."""
    v = mesh.v
    printed = (v[:, 11] == archive.DIAL) & (np.abs(v[:, 1] - archive.TITLE[2]) < 1e-6)
    faces = mesh.f[printed[mesh.f].all(axis=1)]
    if not len(faces):
        raise ValueError("the dossier has a title but no ink geometry")
    triangles = v[faces, :3].astype(float)
    lo = triangles.min(axis=(0, 1))
    hi = triangles.max(axis=(0, 1))
    a, b, c = triangles.transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    bounds = np.array([[x, lo[1], z] for x in (lo[0], hi[0]) for z in (hi[2], lo[2])])
    _, _, h = archive.title_box(title)
    # Ends of two capital-height gauges in the baseline plane.
    gauge = np.array(
        [[x, lo[1], -archive.TITLE[1] + offset * h] for x in (lo[0], hi[0]) for offset in (0.5, -0.5)]
    )
    return np.vstack((bounds, gauge, triangles.mean(axis=1))), area / area.sum()


def measure(view, cam, pose, size, ink):
    points, weights = ink
    width, height = size
    world = points @ pose[:3, :3].T + pose[:3, 3]
    projected = np.array([cam.project(x, width / height) for x in world[:8]])
    z = projected[:4, 2]
    frame = projected[:4, :2]
    margin = float(min(frame.min(), 1.0 - frame.max()))
    gauge = projected[4:, :2] * size
    base = gauge[2] - gauge[0]
    axis = base / max(1e-12, float(np.linalg.norm(base)))
    # Orthogonal height, even for an oblique line of type.
    cap = float(np.min((gauge[1::2] - gauge[::2]) @ np.array([axis[1], -axis[0]])))
    front = bool((cam.eye - world[0]) @ pose[:3, 1] > 0 and base[0] > 0)
    if z.min() <= 0:
        return dict(margin=-1.0, cap_px=0.0, obscured=1.0, blur_px=None, front=False)
    diff = world[8:] - cam.eye
    dist = np.linalg.norm(diff, axis=1)
    hit, _ = view.trace(cam.eye[None, :], diff / np.maximum(dist[:, None], 1e-9))
    obscured = float(weights[hit + 0.0001 < dist].sum())
    # Thin lens diameter, using axial depth just as the film optics do.
    blur = float(np.max(abs(1 / z - 1 / cam.focus)) * height * cam.aperture / tan(radians(cam.fov) * 0.5))
    return dict(margin=margin, cap_px=cap, obscured=obscured, blur_px=blur, front=front)


def warnings(row):
    if not row["front"]:
        yield "orientation"
    if row["margin"] < 0.025:
        yield "cropped"
    if row["obscured"] > 0.01:
        yield "occluded"
    if row["cap_px"] < 18:
        yield "small_print"
    if row["blur_px"] is not None and row["blur_px"] > row["cap_px"] * 0.12:
        yield "defocus"


def inspect_shot(view, shot, name, value):
    rig = view.p.rig
    first, stop = rig.spans[shot]
    ink = label_mesh(view.p.nodes[name], value)
    result = dict(object=name, inscription=value, probes=len(ink[1]))
    for format, size in SIZES.items():
        worst = {}
        failures = {}
        for i in range(first, stop):
            poses = rig.matrices(i)
            cam = rig.camera(i, format == "portrait", matrices=poses)
            row = measure(view, cam, poses[name], size, ink)
            for reason in warnings(row):
                failures.setdefault(reason, i)
            for key, fn in [("margin", min), ("cap_px", min), ("obscured", max), ("blur_px", max)]:
                if (v := row[key]) is not None:
                    worst[key] = fn(v, worst.get(key, v))
        result[format] = dict(size_px=list(size), frames=stop - first, first_failures=failures, **worst)
    return result


def inspect(root, work, report):
    """Reuse the preview BVH only if at least one take targets printed type."""
    from .project import Project
    from .studyview import View

    view = None
    checks = {}
    for shot, target in report["targets"].items():
        name, _, socket = target.partition(":")
        if socket != "label":
            continue
        row = report["objects"].get(name)
        if not row and name.rpartition("-")[2].isdigit():
            row = report["objects"].get(name.rpartition("-")[0])
        if not row or row.get("asset") != "set.dossier@1":
            continue
        if not (value := row["params"].get("inscription")):
            continue
        if view is None:
            view = View(Project(root / "shoot/sets/set", work))
        info = checks[shot] = inspect_shot(view, shot, name, value)
        for fmt in SIZES:
            issues = info[fmt]["first_failures"]
            if issues:
                report["analysis"]["review"].append(
                    dict(
                        shot=shot,
                        object=name,
                        issue="print_visibility",
                        format=fmt,
                        first_failures=issues,
                        frame=min(issues.values()),
                    )
                )
    return checks, view
