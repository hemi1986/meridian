"""Deterministic spatial and photometric checks. Semantic review remains an explicit step."""

import hashlib
import math
import struct

import numpy as np
from numba import njit

from .clearance import sweep
from .light import accel
from .motion import HOOK_CLOSED, HOOK_OPEN


@njit(cache=True)
def triangle_dist2(p, a, e, f):
    """Squared distance to a triangle using its Voronoi regions."""
    ap = p - a
    d1, d2 = e @ ap, f @ ap
    if d1 <= 0 and d2 <= 0:
        return ap @ ap
    bp = ap - e
    d3, d4 = e @ bp, f @ bp
    if d3 >= 0 and d4 <= d3:
        return bp @ bp
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        q = ap - e * (d1 / max(d1 - d3, 1e-20))
        return q @ q
    cp = ap - f
    d5, d6 = e @ cp, f @ cp
    if d6 >= 0 and d5 <= d6:
        return cp @ cp
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        q = ap - f * (d2 / max(d2 - d6, 1e-20))
        return q @ q
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 >= d3 and d5 >= d6:
        q = bp - (f - e) * ((d4 - d3) / max((d4 - d3) + (d5 - d6), 1e-20))
        return q @ q
    q = ap - (e * vb + f * vc) / max(va + vb + vc, 1e-20)
    return q @ q


@njit(cache=True)
def clearance(points, nodes, tris, radius):
    """Follow a moving camera in object space. Sample each chord at <= half a radius."""
    minimum = radius * radius
    hit = -1
    for i in range(len(points)):
        start = points[max(i - 1, 0)]
        delta = points[i] - start
        steps = max(1, int(math.ceil(math.sqrt(delta @ delta) * 2 / radius)))
        for j in range(1, steps + 1):
            p = start + delta * (j / steps)
            index = 0
            while index < len(nodes):
                node = nodes[index]
                d = 0.0
                for k in range(3):
                    a = max(0.0, max(node[k] - p[k], p[k] - node[4 + k]))
                    d += a * a
                end = int(node[7])
                if d >= minimum:
                    index = end if end > 0 else index + 1
                    continue
                index += 1
                if end > 0:
                    continue
                for it in range(int(node[3]), int(node[3]) - end):
                    t = tris[it]
                    if t[1, 0] == 0 and t[1, 1] == 0 and t[1, 2] == 0:
                        continue  # masked-out coverage in a moving plate
                    sq = triangle_dist2(p, t[0], t[1], t[2])
                    if sq < minimum:
                        minimum = sq
                        hit = i
    return math.sqrt(minimum), hit


def actor_clearance(body, points, first, radius=0.129):
    """Sample each camera chord at its own animation time, using joint bounds for culling."""
    for i, point in enumerate(points):
        start = points[max(0, i - 1)]
        delta = point - start
        steps = max(1, int(math.ceil(np.linalg.norm(delta) * 2 / radius)))
        for j in range(1, steps + 1):
            t = first + i - (1 - j / steps)
            eye = start + delta * (j / steps)
            low, high = body.player.bounds(t)
            diff = np.maximum(0, np.maximum(low - eye, eye - high))
            if diff @ diff > radius * radius:
                continue
            body.update(t)
            dist, hit = clearance(
                eye[None, :], body.nodes, body.triangles[:, :, :3].astype(np.float64), radius
            )
            if hit >= 0:
                return dist, i
    return radius, -1


def camera_bytes(c):
    """Stable frame record, including the resolved target, focus, aperture and exposure."""
    return struct.pack("<16d", *c.eye, *c.aim, *c.ahead, *c.up, c.fov, c.focus, c.aperture, c.ev)


def spatial(project, portrait=False, proximity=True):
    """Test every actual frame. Bounds are declared so a passing check is interpretable."""
    p = project
    p.compile()
    rig = p.rig
    errors = []
    warnings = []
    shots = []
    events = []
    aspects = 9 / 16 if portrait else 16 / 9
    if p.scene.environment.runoff:
        from .runoff import Runoff

        try:
            Runoff.from_rig(rig)
        except ValueError as exc:
            errors.append(str(exc))
    topology = {}
    moving = {}
    if proximity:
        from .deformation import Deformed
        from .plate import Surface

        for name, mesh in p.draws.items():
            if name in rig.plates:
                moving[name] = Surface.from_project(p, name)
                continue
            if name in rig.deformers:
                moving[name] = Deformed.from_project(p, name)
                continue
            if mesh.key not in topology:
                nodes, tris = accel(mesh, p.cache, p.materials)
                topology[mesh.key] = (nodes, tris[:, :, :3].astype(np.float64))
    for name, obj in rig.ids.items():
        if not obj.attach or obj.attach.split(":")[0] not in rig.berths:
            continue
        parent = obj.attach.split(":")[0]
        if rig.drives[name] is not rig.berths[parent]:
            continue
        approach = rig.berths[parent]
        m = approach.m
        distances = [approach.state(t)["gap_m"] for t in range(m.start, min(m.locked + 1, p.scene.length))]
        if any(np.diff(distances) > 1e-7):
            errors.append(f"{name} moves away during approach")
        if m.locked >= p.scene.length:
            warnings.append(f"{name} locks beyond the edit")
        front = float(p.nodes[name].v[:, 2].min())
        face = float(p.nodes[parent].v[:, 2].max())
        if abs(front) > 0.0001 or abs(face) > 0.0001:
            errors.append(f"{name} mating geometry misses its origin")
        worst = 0.0
        for t in range(m.start, min(m.final + 1, p.scene.length)):
            pos = approach.at(t)
            # Conservative hull support test before exact alignment.
            if pos[2, 3] > 12:
                continue
            worst = min(worst, float((p.nodes[name].v[:, :3] @ pos[2, :3]).min() + pos[2, 3]))
        if worst < -0.0001:
            errors.append(f"{name} tips into port before contact")
        a = rig.matrices(m.contact)
        if not np.allclose(a[name], a[parent + ":face"], rtol=0.0, atol=0.000001):
            errors.append(f"{name} mating faces are not aligned")
        residual = 0.0
        for t in range(m.contact, p.scene.length):
            q = approach.at(t)
            residual = max(residual, float(np.abs(q - np.eye(4)).max()))
        if residual > 1e-6:
            errors.append(f"{name} drifts after capture")
        shoe = p.draws[parent + "#latch-0"].v[:, :3]
        gap = float(shoe[:, 1].min() + HOOK_OPEN)
        closed = float(shoe[:, 1].min() + HOOK_CLOSED)
        nose = p.nodes[name].v[:, :3]
        lip = nose[(nose[:, 2] >= 0.0) & (nose[:, 2] < 0.19)]
        radius = float(np.linalg.norm(lip[:, :2], axis=1).max())
        if gap <= radius or closed >= radius:
            errors.append(f"{name} capture reach wrong")
        # Clearance between hook and flange in the closed position.
        inner = shoe[shoe[:, 1] + HOOK_CLOSED < radius]
        if len(inner) and inner[:, 2].min() < lip[:, 2].max() - 0.0001:
            errors.append(f"{name} hook intersects flange")
        # In a closed pair the ship and port are co-located by construction.
        # Test each moving unit against both bodies over its entire stroke.
        gaps = []
        if proximity:
            for part in (p.nodes[parent], p.nodes[name]):
                for slot in range(8):
                    defects = sweep(p.draws[parent + "#latch-0"], part, slot)
                    if defects:
                        where = defects[0]
                        errors.append(
                            f"{name}, shoe {slot} intersects {part.name} at {where['from_m']:.5f}m"
                        )
                    gaps.append(not bool(defects))
        events.append(
            dict(
                port=parent,
                ship=name,
                contact=m.contact,
                locked=m.locked,
                plane_error=max(abs(front), abs(face)),
                sweep_pairs=len(gaps),
                clear_pairs=sum(gaps),
                penetration_m=abs(worst),
                drift=residual,
                radial_margin_open_m=gap - radius,
                grip_m=radius - closed,
            )
        )
    for shot in p.scene.shots:
        first, last = rig.spans[shot.id]
        local = {name: [] for name in p.draws}
        media = {k: [] for k in rig.plates}
        active = dict.fromkeys(rig.plates, 0)
        screen = []
        roll = []
        eye = []
        directions = []
        track = hashlib.sha256()
        for frame in range(first, last):
            matrices = rig.matrices(frame)
            c = rig.camera(frame, portrait, matrices=matrices)
            track.update(camera_bytes(c))
            for name, pl in rig.plates.items():
                index = pl.index(frame)
                if index is not None:
                    active[name] += 1
                    m = matrices[name]
                    if not pl.in_frame(c, m, aspects):
                        continue
                    eye_local = m[:3, :3].T @ (c.eye - m[:3, 3])
                    media[name].append((frame, index, pl.view_angle(eye_local)))
            eye.append(c.eye)
            directions.append(c.ahead)
            roll.append(c.up)
            if shot.subject:
                screen.append(c.project(matrices[shot.subject][:3, 3], aspects))
            if proximity:
                for n in p.draws:
                    if n == "@world":
                        pos = c.eye
                    else:
                        m = matrices[n]
                        pos = m[:3, :3].T @ (c.eye - m[:3, 3])
                    local[n].append(pos)
        if proximity:
            for n, pts in local.items():
                if n in moving:
                    lo, idx = actor_clearance(moving[n], np.asarray(pts), first)
                else:
                    lo, idx = clearance(np.asarray(pts), *topology[p.draws[n].key], 0.129)
                if idx >= 0:
                    errors.append(f"{shot.id} camera within {lo:.3f}m of {n} near frame {first + idx}")
        footage = {}
        for name, samples in media.items():
            player = rig.plates[name]
            if shot.subject and shot.subject.partition(":")[0] == name:
                if not active[name]:
                    errors.append(f"{shot.id} plate subject {name} is outside its playback range")
                elif active[name] < shot.frames:
                    warnings.append(
                        f"{shot.id} plate subject {name} missing for {shot.frames - active[name]} frames"
                    )
            if not samples:
                footage[name] = dict(visible_frames=0, active_frames=active[name])
                continue
            peak = max(samples, key=lambda item: item[2])
            footage[name] = dict(
                active_frames=active[name],
                visible_frames=len(samples),
                first_source=samples[0][1],
                last_source=samples[-1][1],
                unique_source_frames=len({r[1] for r in samples}),
                max_angle_deg=round(peak[2], 3),
            )
            if peak[2] >= 90:
                errors.append(f"{shot.id} camera behind plate {name} at frame {peak[0]}")
            elif peak[2] > player.spec.max_view_deg:
                warnings.append(
                    f"{shot.id} exceeds the requested {player.spec.max_view_deg:g} degree view of {name} ({peak[2]:.1f} at {peak[0]})"
                )
        distance = np.linalg.norm(np.diff(eye, axis=0), axis=1)
        if np.max(distance) > 20:
            errors.append(f"{shot.id} excessive interframe jump")
        if np.linalg.norm(np.diff(roll, axis=0), axis=1).max() > 0.4:
            errors.append(f"{shot.id} discontinuous roll")
        outside = 0
        if screen:
            xx, yy, z = np.array(screen).T
            outside = int(((z <= 0.079) | (xx < 0.01) | (xx > 0.99) | (yy < 0.01) | (yy > 0.99)).sum())
            if outside > warn_limit(shot.frames):
                warnings.append(f"{shot.id} subject exits frame for {outside} frames")
            if outside == shot.frames:
                errors.append(f"{shot.id} subject never projects into frame")
        shots.append(
            dict(
                shot=shot.id,
                frames=shot.frames,
                outside=outside,
                plates=footage,
                camera_m=round(float(distance.sum()), 3),
                camera_sha256=track.hexdigest(),
                max_m_per_frame=round(float(distance.max()), 3),
            )
        )
    return dict(
        ok=not errors,
        source=p.identity,
        frames=p.scene.length,
        portrait=portrait,
        camera_clearance_test_m=0.129 if proximity else None,
        shots=shots,
        docking=events,
        errors=errors,
        warnings=warnings,
    )


def warn_limit(frames):
    return int(0.02 * frames)


def photometry(job, ids):
    missing = job.pending(ids)
    errors = []
    warnings = []
    if missing:
        errors.append(f"{len(missing)} missing or corrupt frames")
    samples = []
    previous = None
    last = None
    for i in ids:
        if i not in job.receipts or i in missing:
            continue
        r = job.receipts[i]
        name = job.p.rig.shot(i)
        if r["deviation"] < 0.009:
            errors.append(f"flat frame {i}")
        if r["bright"] > 0.17:
            warnings.append(f"many near-white pixels at {i}")
        if previous is not None and last == i - 1 and name == job.p.rig.shot(last):
            if abs(r["mean"] - previous["mean"]) > 0.093:
                warnings.append(f"luminance jump at {i}")
            if r["sha256"] == previous["sha256"]:
                warnings.append(f"held image at {i}")
        samples.append(dict(frame=i, **r))
        previous = r
        last = i
    return dict(
        ok=not errors,
        checked=len(samples),
        missing=missing,
        errors=errors[:30],
        warnings=warnings[:30],
        means=[i["mean"] for i in samples],
        key=job.key,
    )
