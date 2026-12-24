"""Deterministic shot scouting. Ray-test the actual staged meshes before proposing a lens."""

import math
from collections import Counter

import numpy as np
from numba import njit

from .director import Move, compose
from .light import accel
from .motion import BehindLens, Lens
from .quality import clearance


@njit(cache=True)
def intersect(origins, rays, nodes, tris, hit=None):
    """Two-sided rigid BVH hits. Optionally store the sorted triangle index and barycentrics."""
    result = np.full(len(rays), 1e20)
    normals = np.zeros((len(rays), 3))
    for r in range(len(rays)):
        eye = origins[0 if len(origins) == 1 else r]
        dx, dy, dz = rays[r, 0], rays[r, 1], rays[r, 2]
        inv = np.empty(3)
        for k in range(3):
            inv[k] = 1.0 / (rays[r, k] if abs(rays[r, k]) > 1.0e-12 else 1.0e-12)
        i = 0
        near = 1e20
        while i < len(nodes):
            bound = nodes[i]
            enter = 0.0
            leave = near
            for k in range(3):
                lo = (bound[k] - eye[k]) * inv[k]
                hi = (bound[k + 4] - eye[k]) * inv[k]
                enter = max(enter, min(lo, hi))
                leave = min(leave, max(lo, hi))
            end = int(bound[7])
            if leave < enter:
                i = end if end > 0 else i + 1
                continue
            i += 1
            if end > 0:
                continue
            for t in range(int(bound[3]), int(bound[3]) - end):
                tri = tris[t]
                ex, ey, ez = tri[1, 0], tri[1, 1], tri[1, 2]
                fx, fy, fz = tri[2, 0], tri[2, 1], tri[2, 2]
                px, py, pz = dy * fz - dz * fy, dz * fx - dx * fz, dx * fy - dy * fx
                det = ex * px + ey * py + ez * pz
                if abs(det) < 1.0e-11:
                    continue
                ax, ay, az = eye[0] - tri[0, 0], eye[1] - tri[0, 1], eye[2] - tri[0, 2]
                u = (ax * px + ay * py + az * pz) / det
                if u < 0 or u > 1:
                    continue
                qx, qy, qz = ay * ez - az * ey, az * ex - ax * ez, ax * ey - ay * ex
                v = (dx * qx + dy * qy + dz * qz) / det
                if v < 0 or u + v > 1:
                    continue
                distance = (fx * qx + fy * qy + fz * qz) / det
                if 0.0001 < distance < near:
                    near = distance
                    if hit is not None:
                        hit[r, 0], hit[r, 1], hit[r, 2] = t, u, v
                    nx = ey * fz - ez * fy
                    ny = ez * fx - ex * fz
                    nz = ex * fy - ey * fx
                    mul = math.copysign(1.0 / math.sqrt(nx * nx + ny * ny + nz * nz), det)
                    normals[r, 0] = nx * mul
                    normals[r, 1] = ny * mul
                    normals[r, 2] = nz * mul
        result[r] = near
    return result, normals


def distances(eye, rays, nodes, tris):
    return intersect(np.asarray(eye).reshape(-1, 3), rays, nodes, tris)[0]


def trace(tree, pose, eye, rays, normals=False):
    if pose is not None:
        rot = pose[:3, :3]
        eye = (eye - pose[:3, 3]) @ rot
        rays = rays @ rot
    nearest, n = intersect(np.asarray(eye).reshape(-1, 3), rays, *tree)
    if normals:
        return nearest, n @ rot.T if pose is not None else n
    return nearest


class Scout:
    def __init__(self, p, shot, subject, include, *, trees=None):
        p.compile()
        self.start, self.stop = p.rig.spans[shot]
        self.subject = subject
        self.shot = shot
        key = subject.partition(":")[0]
        self.targets = list(dict.fromkeys([key, *include]))
        self.frames = sorted(set(np.rint(np.linspace(self.start, self.stop - 1, 7)).astype(int).tolist()))
        self.pose = {i: p.rig.matrices(i) for i in self.frames}
        if subject not in self.pose[self.start] or not all(k in p.nodes for k in self.targets):
            raise ValueError(f"unknown subject {self.targets} / {subject}")
        self.p = p
        self.accels = {} if trees is None else trees
        self.subjects = {name: self.tree(p.nodes[name]) for name in self.targets}
        self.blockers = {name: self.tree(mesh) for name, mesh in p.draws.items()}
        from .deformation import Deformed

        self.actors = {name: Deformed.from_project(p, name) for name in p.rig.deformers}
        from .plate import Surface

        self.actors.update({name: Surface.from_project(p, name) for name in p.rig.plates})
        self.actor_frames = {}
        self.actor_bytes = 0
        self.sun = np.array(p.scene.environment.sun)
        self.sun /= np.linalg.norm(self.sun)

    def pose_trees(self, i):
        for name, body in self.actors.items():
            key = (i, name)
            if key not in self.actor_frames:
                body.update(i)
                tree = (body.nodes.copy(), body.triangles[:, :, :3].astype(np.float64))
                size = sum(x.nbytes for x in tree)
                if self.actor_bytes + size <= 160 * 1024**2:
                    self.actor_bytes += size
                    self.actor_frames[key] = tree
            else:
                tree = self.actor_frames[key]
            if name in self.subjects:
                self.subjects[name] = tree
            self.blockers[name] = tree

    def estimate(self):
        # The support of the subject group over the sampled trajectory.
        bounds = []
        for i in self.frames:
            poses = self.pose[i]
            dest = poses[self.subject]
            for name in self.targets:
                src = poses[name]
                mesh = self.p.nodes[name]
                v = mesh.v[:, :3]
                if name in self.actors:
                    self.actors[name].update(i)
                    v = self.actors[name].v[:, :3]
                if name != self.subject:
                    v = v @ (src[:3, :3].T @ dest[:3, :3]) + (src[:3, 3] - dest[:3, 3]) @ dest[:3, :3]
                bounds.extend([v.min(0), v.max(0)])
        low = np.min(bounds, axis=0)
        high = np.max(bounds, axis=0)
        center = (high + low) * 0.5
        return float(np.linalg.norm(high - center)), center.tolist()

    def tree(self, mesh):
        if mesh.key not in self.accels:
            nodes, tris = accel(mesh, self.p.cache, self.p.materials)
            self.accels[mesh.key] = (nodes, tris[:, :, :3].astype(np.float64))
        return self.accels[mesh.key]

    def occluder(self, name, frame, eye, ray, distance):
        """Recover the source object for a failed landmark ray, only on demand."""
        if name != "@world":
            return name
        poses = self.pose[frame]
        point = eye + ray * distance
        for key, mesh in self.p.nodes.items():
            if key in self.p.draws:
                continue
            transform = poses[key]
            local = (point - transform[:3, 3]) @ transform[:3, :3]
            coords = mesh.v[:, :3]
            if np.any(local < coords.min(axis=0) - 0.001) or np.any(local > coords.max(axis=0) + 0.001):
                continue
            hit = trace(self.tree(mesh), transform, eye, ray[None])[0]
            if abs(hit - distance) < 0.001:
                return key
        return name

    def camera(self, lens, i):
        if i not in self.pose:
            self.pose[i] = self.p.rig.matrices(i)
        return lens.sample((i - self.start) / (self.stop - self.start - 1), self.shot, i, self.pose[i])

    def path(self, lens, portrait=False):
        # Uses every frame and every segment joining two frames, even if the ray probe is sparse.
        local = {key: [] for key in self.blockers}
        last = None
        for i in range(self.start, self.stop):
            cam = self.camera(lens, i)
            if last is not None:
                if np.linalg.norm(cam.up - last.up) > 0.4 or np.linalg.norm(cam.eye - last.eye) > 20:
                    return False
            last = cam
            for k in self.blockers:
                m = self.pose[i].get(k)
                local[k].append(cam.eye if m is None else (cam.eye - m[:3, 3]) @ m[:3, :3])
                plate = self.p.rig.plates.get(k)
                if (
                    plate
                    and plate.index(i) is not None
                    and plate.in_frame(cam, m, 9 / 16 if portrait else 16 / 9)
                    and plate.view_angle(local[k][-1]) > plate.spec.max_view_deg
                ):
                    return False
        for k, tree in self.blockers.items():
            if k in self.actors:
                from .quality import actor_clearance

                _, hit = actor_clearance(self.actors[k], np.asarray(local[k]), self.start)
            else:
                _, hit = clearance(np.asarray(local[k]), *tree, 0.129)
            if hit >= 0:
                return False
        return True

    def lit(self, points, normals, poses):
        # A low-rate direct lighting estimate. Test each lamp at its centre.
        points = points + 0.00038 * normals
        env = self.p.scene.environment
        incident = np.zeros(len(points))

        def add(directions, max_dist, weight):
            potential = np.maximum(np.sum(normals * directions, axis=1), 0) * weight
            active = np.where(potential > 1.0e-5)[0]
            if not len(active):
                return
            rays = directions[active]
            start = points[active]
            clear = np.ones(len(active), dtype=bool)
            for name, tree in self.blockers.items():
                hit = trace(tree, poses.get(name), start, rays)
                clear &= hit >= max_dist[active]
                if not clear.any():
                    return
            incident[active] += potential[active] * clear

        add(np.tile(self.sun, (len(points), 1)), np.full(len(points), 1.0e9), np.mean(env.sun_rgb))
        for panel in env.panels:
            center = np.asarray(panel.pos)
            light_axis = center - np.asarray(panel.aim)
            if panel.attach:
                m = poses[panel.attach]
                center = m[:3, :3] @ center + m[:3, 3]
                light_axis = m[:3, :3] @ light_axis
            v = center - points
            d = np.maximum(np.linalg.norm(v, axis=1), 1.0e-6)
            directions = v / d[:, None]
            emission = np.clip(directions @ (light_axis / np.linalg.norm(light_axis)), 0.0, 1.0)
            solid_angle = np.minimum(1.0, np.prod(panel.size) / d**2 / math.pi)
            add(directions, d, emission * solid_angle * np.mean(panel.radiance))
        return float(np.mean(np.sqrt(np.clip(incident, 0.0, 1.4) / 1.4)))

    def probe(self, move, portrait):
        """Separate the target's unoccluded silhouette from its visible sensor coverage."""
        lens = Lens(compose(move, portrait), self.p.rig, self.shot, portrait=portrait)
        aspect = 9 / 16 if portrait else 16 / 9
        nx, ny = (17, 31) if portrait else (31, 17)
        views, lighting = [], []
        grids = {}
        refined = 0
        for i in self.frames:
            self.pose_trees(i)
            c = self.camera(lens, i)
            matrices = self.pose[i]
            # A narrow detail can fall between probe rows, especially after
            # reframing for portrait. Retest its *unoccluded* footprint first.
            # Occlusion, clearance and the visible fraction still use the same
            # geometry and limits. Never zoom a subject to make it pass.
            for scale in (1, 3):
                if scale not in grids:
                    x, y = np.meshgrid(
                        np.linspace(-0.97, 0.97, nx * scale), np.linspace(-0.97, 0.97, ny * scale)
                    )
                    grids[scale] = x.reshape(-1, 1) * aspect, y.reshape(-1, 1)
                x, y = grids[scale]
                rays = c.ahead + (x * c.right + y * c.up) * math.tan(math.radians(c.fov) / 2)
                rays /= np.linalg.norm(rays, axis=1, keepdims=True)
                surface = np.full(len(rays), 1e20)
                normals = np.zeros_like(rays)
                for k, tree in self.subjects.items():
                    z, n = trace(tree, matrices[k], c.eye, rays, True)
                    closer = z < surface
                    normals[closer] = n[closer]
                    surface[closer] = z[closer]
                possible = surface < 1.0e18
                if possible.sum() >= 3:
                    refined += int(scale > 1)
                    break
            else:
                return None
            expected = surface[possible]
            aimed = rays[possible]
            visible = np.ones(len(aimed), dtype=bool)
            for name, tree in self.blockers.items():
                if name in self.subjects:
                    continue
                nearest = trace(tree, matrices.get(name), c.eye, aimed)
                visible &= nearest + 0.0003 + expected * 2.0e-6 >= expected
                if visible.sum() < 3:
                    return None
            hits = np.where(possible)[0][visible]
            hits = hits[:: max(1, len(hits) // 64)]
            lighting.append(self.lit(c.eye + rays[hits] * surface[hits, None], normals[hits], matrices))
            views.append((visible.mean(), visible.sum() / len(rays)))
        reach, area = np.transpose(views)
        score = (
            0.28 * reach.min()
            + 0.14 * reach.mean()
            + 0.26 * min(1.0, math.sqrt(area.mean() / 0.39))
            + 0.32 * (0.74 * np.mean(lighting) + 0.26 * min(lighting))
        )
        return dict(
            score=score,
            visible_min=reach.min(),
            visible_mean=reach.mean(),
            screen_mean=area.mean(),
            light_score=np.mean(lighting),
            refined_frames=refined,
        )

    def search(self, base, arc, portrait, *, limit=3, accepts=None, pitch_arc=17, fit=None):
        rejected = Counter()
        options = []
        probes = 0
        delta = (
            [0.0]
            if arc == 0
            else [0, -arc * 0.25, arc * 0.25, -arc * 0.5, arc * 0.5, -arc * 0.75, arc * 0.75, -arc, arc]
        )
        for offset in dict.fromkeys(delta):
            for pitch in dict.fromkeys((0, -pitch_arc, pitch_arc)):
                values = base.model_dump()
                values.update(pitch=base.pitch + pitch, yaw=base.yaw + offset)
                if abs(values["pitch"]) > 86:
                    continue
                move = Move.model_validate(values)
                probes += 1
                if fit is not None:
                    move = fit(move)
                    if move is None:
                        rejected["span_width"] += 1
                        continue
                try:
                    result = self.probe(move, portrait)
                except BehindLens:
                    rejected["focus_behind_camera"] += 1
                    continue
                if result is None or result["visible_min"] < 0.18:
                    rejected["obscured_or_small"] += 1
                    continue
                result["score"] -= 0.062 * abs(offset) / max(1.0, arc) + 0.024 * abs(pitch) / 17.0
                options.append((result, move))
        ranked = []
        for result, move in sorted(options, key=lambda pair: -pair[0]["score"]):
            lens = Lens(compose(move, portrait), self.p.rig, self.shot, portrait=portrait)
            try:
                if accepts is not None and not accepts(lens):
                    rejected["framing_or_screen_order"] += 1
                    continue
                if not self.path(lens, portrait):
                    rejected["travel_or_clearance"] += 1
                    continue
            except BehindLens:
                rejected["focus_behind_camera"] += 1
                continue
            ranked.append(
                dict(
                    auto=move.model_dump(exclude_defaults=True),
                    **{k: round(float(v), 5) for k, v in result.items()},
                )
            )
            if len(ranked) == limit:
                break
        return dict(probed=probes, rejected=dict(rejected), ranked=ranked)


def scout(
    project,
    shot,
    subject,
    *,
    mode="orbit",
    radius=None,
    bias=None,
    include=(),
    arc=100,
    pitch_arc=17,
    **options,
):
    if shot not in project.rig.spans:
        raise ValueError("unknown shot")
    if not 0 <= pitch_arc <= 86:
        raise ValueError("use a vertical search arc of 0 to 86 degrees")
    if not (0 <= arc <= 180) or not all(math.isfinite(v) for v in options.values()):
        raise ValueError("use a search arc of 0 to 180 degrees and finite camera values")
    search = Scout(project, shot, subject, include)
    size, center = search.estimate()
    move = Move(
        target=subject,
        mode=mode,
        radius=size if radius is None else radius,
        bias=bias if bias is not None else ([0, 0, 0] if radius is not None else center),
        **options,
    )
    wide = search.search(move, arc, False, pitch_arc=pitch_arc)
    tall = search.search(move, arc, True, pitch_arc=pitch_arc)
    result = dict(
        ok=bool(wide["ranked"] and tall["ranked"]),
        shot=shot,
        subject=subject,
        targets=search.targets,
        rays_per_view=527,
        extra_rays_if_small=4743,
        sampled_frames=search.frames,
        landscape=wide,
        portrait=tall,
    )
    if result["ok"]:
        result["take"] = dict(shot=shot, auto=wide["ranked"][0]["auto"], portrait=tall["ranked"][0]["auto"])
    else:
        result["message"] = "No clear pair of camera paths. Widen the search or re-stage the subject."
    return result


def save_variant(project, take, directory):
    """Apply a suggestion to an independent, resolved snapshot. Leave the input alone."""
    from copy import copy

    from .io import digest
    from .motion import Rig
    from .spec import Scene
    from .workspace import freeze

    candidate = copy(project)
    note = project.scene.model_dump()
    shot = next(s for s in note["shots"] if s["id"] == take["shot"])
    move = Move.model_validate(take["auto"])
    vertical = Move.model_validate(take["portrait"])
    shot.update(
        camera=compose(move).model_dump(),
        portrait=compose(vertical, True).model_dump(),
        subject=move.target,
    )
    candidate.scene = Scene.model_validate(note)
    candidate.rig = Rig(candidate.scene, candidate.models)
    candidate.identity = digest(candidate.scene, candidate.refs)
    return freeze(candidate, directory)
