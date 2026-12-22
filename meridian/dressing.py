"""Fit real meshes on finite, possibly moving shelves in a reusable set."""

import numpy as np

from .layout import EPS, Footprint, arrange, from_pixel
from .venue import calibration, extents

# Tolerate tiny seams and stamped face relief, not a missing plank.
TOLERANCE = 0.0015


class Support:
    """Footprint tests in the support frame, with its top plane at y=0."""

    def __init__(self, project, surface):
        host, sep, _ = surface.on.partition(":")
        rig = project.rig
        if host not in project.nodes or host in rig.actors or host in rig.plates:
            raise ValueError(f"{surface.on}: a shelf needs a rigid support")
        mesh = project.nodes[host]
        points = mesh.v[:, :3].astype(float)
        self.mount = np.eye(4)
        if sep:
            self.mount = rig.anchors[host].get(surface.on)
            if self.mount is None:
                raise ValueError(f"{surface.on}: unknown shelf socket")
            points = (points - self.mount[:3, 3]) @ self.mount[:3, :3]
        if surface.origin is not None:
            self.origin = np.array(surface.origin)
        elif sep:
            self.origin = np.zeros(3)
        else:
            lo, hi = points.min(0), points.max(0)
            self.origin = (lo + hi) * 0.5
            self.origin[1] = hi[1]
        points -= self.origin
        keep = ~np.isin(mesh.v[mesh.f[:, 0], 11], [6, 16])
        faces = points[mesh.f[keep]]
        lo, hi = faces.min(axis=1), faces.max(axis=1)
        w, d = surface.size
        relevant = (lo[:, 0] < w / 2) & (hi[:, 0] > -w / 2) & (lo[:, 2] < d / 2) & (hi[:, 2] > -d / 2)
        top = faces[relevant & (lo[:, 1] >= -TOLERANCE) & (hi[:, 1] <= TOLERANCE)][:, :, [0, 2]]
        a = top[:, 0]
        u, v = top[:, 1] - a, top[:, 2] - a
        det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        ok = np.abs(det) > 1.0e-12
        if not ok.any():
            raise ValueError(
                f"{surface.on}: no flat support at {self.origin.tolist()}. Set origin on a horizontal face"
            )
        self.base = a[ok]
        self.inv = np.linalg.inv(np.stack([u[ok], v[ok]], axis=2))
        # Conservative envelopes deliberately leave room around fittings.
        obstruct = relevant & (hi[:, 1] > TOLERANCE) & (lo[:, 1] < surface.height)
        self.low = lo[obstruct]
        self.high = hi[obstruct]

    def accepts(self, item, x, z, height):
        x0, z0, x1, z1 = item.box(x, z)
        if (
            (self.low[:, 0] < x1 - EPS)
            & (self.high[:, 0] > x0 + EPS)
            & (self.low[:, 2] < z1 - EPS)
            & (self.high[:, 2] > z0 + EPS)
            & (self.low[:, 1] < height - EPS)
        ).any():
            return "obstruction above shelf"
        inset = np.asarray(item.size) * 0.46
        probes = np.array([[0, 0], [-1, -1], [1, -1], [1, 1], [-1, 1]]) * inset + [x, z]
        q = np.einsum("fij,pfj->pfi", self.inv, probes[:, None, :] - self.base)
        on = (q[:, :, 0] >= -EPS) & (q[:, :, 1] >= -EPS) & (q.sum(axis=2) <= 1 + EPS)
        if not on.any(axis=1).all():
            return "unsupported footprint"
        return None


def dress(venue, project, objects, groups, carried, *, locked=None):
    selected = [g for g in groups if g.surface]
    if not selected:
        return objects, {}
    project.compile()
    bounds, swept = extents(project, selected, carried)
    result = {o.id: o for o in objects}
    report = {}
    occupied = {}
    for name, shelf in sorted(venue.surfaces.items()):
        survey = calibration(shelf, project)
        support = Support(project, shelf)
        items = [g for g in selected if g.surface == name]
        footprints = []
        sizes = {}
        for g in items:
            a, b = bounds[g.name]
            size = b - a
            heights = swept[g.name]
            if size[1] > shelf.height + EPS:
                raise ValueError(f"{name}/{g.name}: exceeds shelf height")
            if (heights[0] < a - 1e-5).any() or (heights[1] > b + 1e-5).any():
                raise ValueError(f"{name}/{g.name}: moving parts must stay inside the prop envelope")
            item = g.instruction
            at = item.at if item.pixel is None else from_pixel(survey, item.pixel, shelf.size)
            if locked is not None:
                # The fit still goes through support, height, zone, aisle
                # and obstruction checks. Only the XZ pivot is pinned.
                delta = np.subtract(locked[g.name].pos, result[g.name].pos) - support.origin
                at = tuple((delta + (a + b) * 0.5)[[0, 2]])
            sizes[g.name] = float(size[1])
            footprints.append(Footprint(g.name, (float(size[0]), float(size[2])), item.zone, at))

        host = shelf.on.partition(":")[0]

        def box(item, x, z):
            local = np.array([x, sizes[item.name] / 2, z]) + support.origin
            center = support.mount[:3, :3] @ local + support.mount[:3, 3]
            half = (
                np.abs(support.mount[:3, :3])
                @ np.array([item.size[0], sizes[item.name], item.size[1]])
                * 0.5
            )
            return center - half, center + half

        def fits(item, x, z):
            a, b = box(item, x, z)
            for lo, hi, other in occupied.get(host, []):
                if (b > lo + EPS).all() and (hi > a + EPS).all():
                    return f"overlap with {other} on {host}"
            return support.accepts(item, x, z, sizes[item.name])

        centers = arrange(shelf, footprints, venue.seed, fit=fits)
        rows = {}
        for g, item in zip(items, footprints, strict=True):
            x, z = centers[g.name]
            a, b = bounds[g.name]
            shift = np.array([x - (a[0] + b[0]) / 2, -a[1], z - (a[2] + b[2]) / 2])
            obj = result[g.name]
            location = support.origin + shift + obj.pos
            if locked is not None:
                location[[0, 2]] = np.array(locked[g.name].pos)[[0, 2]]
            result[g.name] = obj.model_copy(update={"pos": tuple(map(float, location)), "attach": shelf.on})
            occupied.setdefault(host, []).append((*box(item, x, z), g.name))
            rows[g.name] = dict(
                members=g.ids,
                lower_m=(a + shift).tolist(),
                upper_m=(b + shift).tolist(),
                yaw=g.instruction.yaw,
                center_m=[x, z],
            )
        report[name] = dict(
            on=shelf.on, origin_m=support.origin.tolist(), items=rows, pixel_to_surface=survey
        )
    return list(result.values()), report
