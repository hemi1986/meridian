"""Motion checks against selected real triangles, including contacts between exposures.

A moving mesh is fixed in its own frame. For pure translations the obstacle
then moves on a line. Cull on both meshes and rotate just the candidate triangles
into the +Y convention of the docking solver. Moving spokes and rotating parts
can instead be tested at named subdivisions of each frame.
"""

from typing import Literal

import numpy as np
from numba import njit
from pydantic import Field, model_validator

from .bvh import build_bvh
from .clearance import physical, triangle_interval
from .spec import Name, PathMotion, Record


class PassageSpec(Record):
    """A movement to test against actual obstacle surfaces."""

    against: list[Name] = Field(min_length=1, max_length=128)
    mode: Literal["sweep", "samples"] = "sweep"
    substeps: int = Field(1, ge=1, le=8, strict=True)
    section_m: float | None = Field(
        None, ge=-1e5, le=1e5, description="Height of the top-down plan, in world metres"
    )

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.against)) < len(self.against):
            raise ValueError("use distinct obstacles")
        return self


def straight(a, b, c, d):
    """Certify the image of a cubic translation lies on the finite chord a–d.

    Rigid path keys have integer times. With fixed angles and only path drives,
    relative translations on a frame interval are cubic or simpler. Reconstruct
    their two inner Bezier coefficients from samples at a third and two thirds.
    The control polygon bounds the path. Time within the chord need not be linear.
    """
    u = 27.0 * b - 8.0 * a - d
    v = 27.0 * c - a - 8.0 * d
    delta = d - a
    scale = delta @ delta
    for inner in ((2 * u - v) / 18, (2 * v - u) / 18):
        at = np.clip((inner - a) @ delta / scale, 0.0, 1.0) if scale > 1e-22 else 0
        if np.linalg.norm(inner - (a + at * delta)) > 1e-8:
            return False
    return True


def time_fraction(a, b, c, d, along):
    """Locate a witness on a certified cubic. Displacement need not be linear in time."""
    delta = d - a
    scale = delta @ delta
    if scale < 1e-22 or along <= 0:
        return 0.0
    if along >= 1:
        return 1.0
    # Cubic Bezier ordinates along the normalized chord.
    u = 27.0 * ((b - a) @ delta) / scale - 1
    v = 27.0 * ((c - a) @ delta) / scale - 8
    s, t = (2 * u - v) / 18, (2 * v - u) / 18
    lo, hi = 0.0, 1.0
    for _ in range(44):
        f = (lo + hi) * 0.5
        location = 3 * (1 - f) * f * ((1 - f) * s + f * t) + f**3
        if location < along:
            lo = f
        else:
            hi = f
    return (lo + hi) * 0.5


@njit(cache=True)
def _hit(nodes, vertices, faces, order, other, other_faces, lo, hi, rotate, offset, delta, axes, length):
    """First witness in stable traversal order, not necessarily first contact in time."""
    tri = np.empty((3, 3))
    low = np.empty(3)
    high = np.empty(3)
    for k in range(len(other_faces)):
        face = other_faces[k]
        # Obstacle-local cull before transforming a potentially distant fence.
        visible = True
        for j in range(3):
            a, b, c = other[face[0], j], other[face[1], j], other[face[2], j]
            if min(a, b, c) > hi[j] or max(a, b, c) < lo[j]:
                visible = False
                break
        if not visible:
            continue
        for i in range(3):
            for j in range(3):
                x = offset[j]
                for d in range(3):
                    x += rotate[j, d] * other[face[i], d]
                tri[i, j] = x
        for j in range(3):
            low[j] = min(tri[0, j], tri[1, j], tri[2, j]) + min(0.0, delta[j]) - 4e-6
            high[j] = max(tri[0, j], tri[1, j], tri[2, j]) + max(0.0, delta[j]) + 4e-6
        ix = 0
        while ix < len(nodes):
            node = nodes[ix]
            end = int(node[7])
            inside = True
            for j in range(3):
                if node[j] > high[j] or node[j + 4] < low[j]:
                    inside = False
                    break
            if not inside:
                ix = end if end > 0 else ix + 1
                continue
            ix += 1
            if end > 0:
                continue
            for m in range(int(node[3]), int(node[3]) - end):
                n = order[m]
                test = vertices[faces[n]]
                # Both triangles are now in target space. Only the obstacle
                # moves. The narrow phase includes coplanar edge separation.
                a, b = triangle_interval(tri @ axes, test @ axes, 0.0, length)
                if a <= b:
                    return n, k, a
    return -1, -1, 0.0


class Body:
    def __init__(self, mesh):
        self.ids = np.flatnonzero(physical(mesh))
        if not len(self.ids):
            raise ValueError(f"{mesh.name} has no physical triangles")
        self.v = np.ascontiguousarray(mesh.v[:, :3], float)
        self.f = np.ascontiguousarray(mesh.f[self.ids], np.int32)
        self.lo = self.v.min(axis=0)
        self.hi = self.v.max(axis=0)
        self.bvh = None

    def tree(self):
        if self.bvh is None:
            v = self.v[self.f]
            a = v.min(axis=1).astype("f4")
            b = v.max(axis=1).astype("f4")
            self.bvh = build_bvh(np.nextafter(a, -np.inf, dtype="f4"), np.nextafter(b, np.inf, dtype="f4"))
        return self.bvh


def touches(a, b, start, end):
    """b-to-a rigid transforms. The rotation is constant over the tested chord."""
    r, p = start[:3, :3], start[:3, 3]
    q = end[:3, 3]
    # Swept box of the target in the coordinates of the obstacle.
    extents = (a.hi - a.lo) * 0.5 @ np.abs(r) + 4e-6
    centre = (a.hi + a.lo) * 0.5
    corners = np.stack((centre - p, centre - q)) @ r
    lo = corners.min(axis=0) - extents
    hi = corners.max(axis=0) + extents
    if np.any(b.lo > hi) or np.any(b.hi < lo):
        return None
    d = q - p
    length = float(np.linalg.norm(d))
    axes = np.eye(3)
    if length > 1e-12:
        y = d / length
        x = np.cross(y, axes[np.argmin(np.abs(y))])
        x /= np.linalg.norm(x)
        axes = np.stack((x, y, np.cross(x, y)), axis=1)
    nodes, order = a.tree()
    i, j, travel = _hit(nodes, a.v, a.f, order, b.v, b.f, lo, hi, r, p, d, axes, length)
    if i < 0:
        return None
    fraction = travel / length if length > 1e-12 else 0
    return dict(face=int(a.ids[i]), obstacle_face=int(b.ids[j]), chord_fraction=float(fraction))


def _fixed_angles(rig, name):
    while name:
        if name in rig.deformers or name in rig.plates:
            return False
        item = rig.ids[name]
        motion = item.motion
        if motion is not None and (
            not isinstance(motion, PathMotion)
            or any(k.rot != motion.keys[0].rot for k in motion.keys[1:])
            or any(k.arc and any(k.arc) for k in motion.keys)
        ):
            return False
        name = item.attach.partition(":")[0] if item.attach else None
    return True


def _relative(poses, target, against):
    a = poses[target]
    r = a[:3, :3].T
    return {
        name: np.column_stack((r @ poses[name][:3, :3], r @ (poses[name][:3, 3] - a[:3, 3])))
        for name in against
    }


class Passage:
    """One named rigid body against explicit obstacles. No implicit descendants."""

    def __init__(self, project, rule, cache):
        project.compile()
        self.rig = rig = project.rig
        self.rule = rule
        self.parts = {}
        self.previous = self.t = None
        self.hits = []
        self.evaluations = 0
        self.blocked = 0
        self.track = []
        self.snapshot = None
        for name in [rule.target, *rule.against]:
            if name not in project.nodes:
                raise ValueError(f"{rule.id}: no object {name}")
            if name in rig.deformers or name in rig.plates:
                raise ValueError(f"{rule.id}: {name} has no rigid mesh")
            if rule.mode == "sweep" and not _fixed_angles(rig, name):
                raise ValueError(
                    f"{rule.id}: {name} rotates, follows an arc or has a non-path drive. Use mode: samples"
                )
            mesh = project.nodes[name]
            if mesh.key not in cache:
                cache[mesh.key] = Body(mesh)
            self.parts[name] = cache[mesh.key]

    def capture(self, frame, poses):
        self.snapshot = frame, {k: poses[k] for k in self.parts}

    def measure(self, frame, t, poses):
        rule = self.rule
        if self.t is not None and t != self.t + 1:
            raise ValueError(f"{rule.id}: split a passage at discontinuous source time")
        steps = rule.substeps if self.t is not None else 1
        self.t = t
        if not self.track:
            self.capture(frame, poses)
        if (frame - rule.start) % (1 + (rule.stop - rule.start) // 800) == 0 or frame == rule.stop - 1:
            body = self.parts[rule.target]
            tr = poses[rule.target]
            centre = tr[:3, :3] @ ((body.lo + body.hi) * 0.5) + tr[:3, 3]
            self.track.append(centre[[0, 2]])
        blocked = set()
        for step in range(1, steps + 1):
            at = t - 1 + step / steps
            now = poses if step == steps else self.rig.matrices(at)
            parts = _relative(now, rule.target, rule.against)
            previous = self.previous if rule.mode == "sweep" and self.previous else parts
            if previous is not parts:
                mids = [
                    _relative(self.rig.matrices(at - f / steps), rule.target, rule.against)
                    for f in (2 / 3, 1 / 3)
                ]
                for name in rule.against:
                    if not straight(*(p[name][:, 3] for p in (previous, *mids, parts))):
                        raise ValueError(
                            f"{rule.id}: curved or reversing path against {name} up to frame {frame}. Use mode: samples"
                        )
            self.previous = parts
            self.evaluations += 1
            for name in rule.against:
                if name in blocked:
                    continue
                hit = touches(self.parts[rule.target], self.parts[name], previous[name], parts[name])
                if hit:
                    blocked.add(name)
                    if len(self.hits) < 32:
                        stop = frame - 1 + step / steps
                        sample = stop
                        if parts is not previous:
                            f = time_fraction(
                                *(p[name][:, 3] for p in (previous, *mids, parts)), hit["chord_fraction"]
                            )
                            sample -= (1 - f) / steps
                        if not self.hits:
                            self.capture(
                                sample, now if parts is previous else self.rig.matrices(t + sample - frame)
                            )
                        hit.update(
                            contact_frame=sample,
                            obstacle=name,
                            frame=frame,
                            source_frame=t,
                            step=step,
                            from_frame=stop if parts is previous else stop - 1 / steps,
                            to_frame=stop,
                        )
                        self.hits.append(hit)
        self.blocked += bool(blocked)
        return len(blocked)

    def report(self):
        return dict(evaluations=self.evaluations, blocked=self.blocked, witnesses=self.hits)
