"""Light transport. One shared GPU acceleration structure for GI, shadows and reflections."""

import math
import time

import moderngl as gl
import numpy as np

from .bvh import clear_sphere
from .generators import hardware as mat
from .geo import Y, Z, unit
from .io import PACKAGE, digest, intact, intermediate, log, revision


def shader(name):
    parts = []
    for line in (PACKAGE / "shaders" / name).read_text(encoding="utf-8").splitlines():
        if line.startswith("#include "):
            parts.append(shader(line.split('"')[1]))
        else:
            parts.append(line)
    return "\n".join(parts) + "\n"


def context():
    import sys

    try:
        return gl.create_standalone_context(require=430)
    except Exception:
        if sys.platform == "linux":
            return gl.create_standalone_context(require=430, backend="egl")
        raise


def uniforms(program, **kw):
    for k, v in kw.items():
        if k not in program:
            continue
        if isinstance(v, np.ndarray):
            if v.ndim == 2:
                program[k].write(v.T.astype("f").tobytes())
                continue
            v = tuple(v)
        program[k].value = v


def lights(e):
    planet = e.planet
    direction = unit(np.array(planet.direction)) if planet else -Y
    edge = (
        math.sqrt(1 - (planet.radius_km / (planet.radius_km + planet.altitude_km)) ** 2) if planet else -2.0
    )
    return dict(
        sun=unit(np.array(e.sun)),
        sunlight=e.sun_rgb,
        ambient=e.ambient,
        fillDir=direction,
        fill=e.fill,
        edge=edge,
    )


def card_data(panels, pose):
    """Transform the same world-space luminaire into a receiver's bake space."""
    records = np.zeros((max(1, len(panels)), 4, 4), np.float32)
    R = pose[:3, :3].T
    for row, s in zip(records, panels):
        d = unit(np.subtract(s.aim, s.pos))
        right = unit(np.cross(d, Y if abs(d[1]) < 0.995 else Z))
        up = np.cross(right, d)
        r = math.radians(s.roll)
        row[0, :3] = R @ (s.pos - pose[:3, 3])
        row[0, 3] = s.size[0] * s.size[1] / math.pi
        row[1, :3] = R @ (right * math.cos(r) + up * math.sin(r)) * s.size[0]
        row[2, :3] = R @ (up * math.cos(r) - right * math.sin(r)) * s.size[1]
        row[3, :3] = s.radiance
    return records


def accel(mesh, cache, materials=(), ordered=False):
    from .bvh import build_bvh

    key = digest(mesh.key, revision("bvh.py", "light.py"))
    path = cache / "bvh" / (key + ".npz")
    if intact(path):
        with np.load(path, allow_pickle=False) as data:
            if ordered:
                return data["nodes"], data["tris"], data["order"]
            return data["nodes"], data["tris"]
    v, f = mesh.v, mesh.f
    kind = v[f[:, 0], 11].astype(int)
    use = (kind != mat.INK) & (kind != mat.LABEL)
    f, kind = f[use], kind[use]
    pts = v[f, :3]
    lo = pts.min(axis=1) - 0.000045
    hi = pts.max(axis=1) + 0.000045
    pts[:, 1:] -= pts[:, :1]
    albedo = np.clip(v[f, 8:11].mean(axis=1), 0.012, 0.98) ** 2.2
    # Diffuse fraction of the material for secondary bounces.
    coeff = np.array(
        [
            0.865,
            0.275,
            0.266,
            0.32,
            0.187,
            1.0,
            1.0,
            0.452,
            0.89,
            0.377,
            0.75,
            0.66,
            0.45,
            1.0,
            1.0,
            0.851,
            0.73,
            0.68,
            0.78,
            0.27,
            0.12,
            0.17,
            0.63,
            0.87,
            0.29,
            0.12,
            0.8,
            0.86,
            1.0,  # plate grid, overwritten with each frame
        ]
    )
    builtin = kind < 32
    albedo[builtin] *= coeff[kind[builtin], None]
    hot = np.isin(kind, [mat.LIGHT, mat.CABIN, mat.HOT, mat.METER])
    for k in np.unique(kind[~builtin]):
        # A low-resolution color sample at the triangle centroid is sufficient
        # for secondary transport. The primary ray samples the full map.
        idx = kind == k
        uv = v[f[idx], 6:8].mean(1)
        m = materials[k - 32]
        base, orm, _, emission = m.maps_at(128)
        for j, mode in enumerate(m.wrap):
            x = uv[:, j]
            uv[:, j] = (
                x % 1.0 if mode == 0 else np.clip(x, 0, 1) if mode == 1 else 1.0 - np.abs(x % 2.0 - 1.0)
            )
        s, t = np.minimum((uv * 128).astype(int), 127).T
        refl = (base[t, s] / 255.0) ** 2.2 * (0.9 - 0.717 * orm[t, s, 2:3] / 255.0)
        glow = (emission[t, s] / 255.0) ** 2.2 * m.strength
        lit = glow.max(1) > 0.0001
        hot[idx] = lit
        albedo[idx] = np.where(lit[:, None], np.maximum(glow / 1.38, 0.000001), albedo[idx] * refl)
    albedo[hot] *= -1.38
    tris = np.empty((len(f), 3, 4), dtype="f")
    tris[:, :, :3] = pts
    tris[:, :, 3] = albedo
    nodes, index = build_bvh(lo, hi)
    tris = tris[index]
    if len(tris) != -nodes[nodes[:, 7] < 0, 7].sum():
        raise ValueError("incomplete BVH")
    with intermediate(path) as tmp:
        np.savez(tmp, nodes=nodes, tris=tris, order=index)
    return (nodes, tris, index) if ordered else (nodes, tris)


class Cutouts:
    """Store material coverage once and address only masked triangles in BVH order."""

    def __init__(self, materials):
        self.materials = materials
        self.masks = [(i, m) for i, m in enumerate(materials) if m.masked]
        self.entries = []
        self.indirect = []
        self.offset = 0

    def index(self, mesh, order):
        selected = np.full(len(order), -1, np.int32)
        self.indirect.append(selected)
        if mesh.auxiliary is None:
            return
        kinds = mesh.v[mesh.f[:, 0], 11].astype(np.int32)
        use = (kinds != mat.INK) & (kinds != mat.LABEL)
        faces = mesh.f[use][order]
        layers = kinds[use][order] - 32
        rows = np.flatnonzero(np.isin(layers, [i for i, m in self.masks]))
        if not len(rows):
            return
        tri = faces[rows]
        out = np.empty((len(rows), 3, 4), dtype=np.float32)
        out[:, :, :2] = mesh.v[tri, 6:8]
        out[:, :, 2] = mesh.auxiliary[tri, 2]
        out[:, :, 3] = layers[rows, None]
        selected[rows] = self.offset + np.arange(len(rows), dtype=np.int32) * 3
        self.offset += len(rows) * 3
        self.entries.append(out)

    def upload(self, ctx):
        if not self.entries:
            return []
        layers = len(self.masks)
        n = max([4] + [max(m.model.image_sizes[m.maps["base"]]) for _, m in self.masks if "base" in m.maps])
        n = min(4096, n)
        while n * n * layers > 32 * 1024**2:
            n //= 2
        metadata = np.full((128, 4), -1, np.float32)
        atlas = ctx.texture_array((n, n, layers), 1, dtype="f1", alignment=1)
        atlas.filter = (gl.LINEAR, gl.LINEAR)
        for k, (i, material) in enumerate(self.masks):
            metadata[i] = [k, material.cutoff, *material.wrap]
            atlas.write(material.coverage(n), viewport=(0, 0, k, n, n, 1), alignment=1)
        indices = ctx.buffer(metadata.tobytes() + np.concatenate(self.indirect).tobytes())
        corners = ctx.buffer(np.concatenate(self.entries))
        indices.bind_to_storage_buffer(6)
        corners.bind_to_storage_buffer(7)
        atlas.use(15)
        return [atlas, indices, corners]


class Transport:
    def __init__(self, project, ctx):
        project.compile()
        self.project, self.ctx = project, ctx
        self.meshes = {}
        self.ranges = {}
        self.instances = []
        self.dynamic = {}
        first = base = 0
        bounds = []
        faces = []
        cutouts = Cutouts(project.materials)
        for name, mesh in project.draws.items():
            if mesh.key not in self.ranges:
                if name in project.rig.plates:
                    from .plate import Surface

                    nodes, tris, order = accel(mesh, project.cache, project.materials, ordered=True)
                    self.dynamic[name] = Surface(
                        project.rig.plates[name], mesh, order, nodes, tris, first, base
                    )
                elif name in project.rig.actors:
                    from .deformation import Deformed

                    nodes, tris, order = accel(mesh, project.cache, project.materials, ordered=True)
                    self.dynamic[name] = Deformed(
                        project.rig.actors[name], mesh, order, nodes, tris, first, base
                    )
                elif cutouts.masks:
                    nodes, tris, order = accel(mesh, project.cache, project.materials, ordered=True)
                else:
                    nodes, tris = accel(mesh, project.cache, project.materials)
                if cutouts.masks:
                    cutouts.index(mesh, order)
                if first + len(nodes) >= 2**24 or base + len(tris) >= 2**24:
                    raise ValueError("scene is too large for exact float indices, reduce tessellation")
                branches = nodes[:, 7] > 0
                nodes[branches, 7] += first
                nodes[~branches, 3] += base
                bounds.append(nodes)
                faces.append(tris)
                self.ranges[mesh.key] = (first, first + len(nodes))
                self.meshes[mesh.key] = (name, mesh)
                base += len(tris)
                first += len(nodes)
            a, b = self.ranges[mesh.key]
            lo, hi = mesh.v[:, :3].min(0), mesh.v[:, :3].max(0)
            self.instances.append((name, (lo + hi) * 0.5, (hi - lo) * 0.5, a, b))
        self.bounds = np.concatenate(bounds)
        self.buffers = [ctx.buffer(self.bounds), ctx.buffer(np.concatenate(faces))]
        self.models = ctx.buffer(reserve=96 * len(self.instances))
        for i, b in enumerate(self.buffers):
            b.bind_to_storage_buffer(i)
        self.models.bind_to_storage_buffer(4)
        self.panels = project.scene.environment.panels
        self.world_cards = card_data(self.panels, np.eye(4))
        self.emitters = ctx.buffer(self.world_cards)
        self.emitters.bind_to_storage_buffer(5)
        self.mask_data = cutouts.upload(ctx)
        self.illum = lights(project.scene.environment)
        self.illum["hasMasks"] = bool(self.mask_data)
        self.illum["cardCount"] = len(self.panels)
        self.key = digest(
            self.illum,
            self.panels,
            revision(
                "light.py",
                "motion.py",
                "bvh.py",
                "shaders/bake.comp",
                "shaders/rays.glsl",
                "shaders/cutouts.glsl",
                "shaders/panels.glsl",
            ),
        )
        self.lightmaps = {}

    def deform(self, t, vertex_buffers):
        for name, skin in self.dynamic.items():
            if not skin.update(t):
                continue
            # The depth prepass, visible surface and both ray buffers see the same geometry.
            vertex_buffers[name].write(skin.v)
            self.bounds[skin.first : skin.first + len(skin.nodes)] = skin.nodes
            self.buffers[0].write(skin.nodes, offset=skin.first * 32)
            self.buffers[1].write(skin.triangles, offset=skin.base * 48)

    def update(self, poses, eye=None):
        data = np.zeros((len(self.instances), 24), np.float32)
        for out, (name, local, radius, a, b) in zip(data, self.instances):
            if name in self.dynamic:
                local, radius = self.dynamic[name].bounds()
            tr = poses[name] if name != "@world" else np.eye(4)
            R = tr[:3, :3]
            center = R @ local + tr[:3, 3]
            span = np.abs(R) @ radius + 0.0001
            out[:16].reshape(4, 4)[:3, :3] = R
            out[12:15] = -R.T @ tr[:3, 3]
            out[15] = 1
            out[16:19] = center - span
            out[19] = a
            out[20:23] = center + span
            out[23] = b
        self.models.write(data)
        if eye is not None:
            return clear_sphere(self.bounds, data, eye)

    def bake(self, rays=64):
        if rays % 64 or not 64 <= rays <= 4096:
            raise ValueError("GI rays must be a multiple of 64 between 64 and 4096")
        program = self.ctx.compute_shader(shader("bake.comp"))
        # Ships move in free space. Approximate their indirect lighting in the
        # final orientation. Per-frame visibility and gloss use exact transforms.
        m = self.project.rig.matrices(self.project.scene.length - 1)
        self.bakes = {}
        for name, mesh in self.project.draws.items():
            if name in self.project.rig.plates:
                continue  # supplied radiance, projected and shadowed during the camera pass
            key = mesh.key
            pose = m[name] if name != "@world" else np.eye(4)
            R = pose[:3, :3]
            artifact = digest(self.key, key, pose if self.panels else R, rays)
            self.bakes[name] = artifact
            if artifact in self.lightmaps:
                continue
            path = self.project.cache / "light" / (artifact + ".npy")
            if intact(path):
                self.lightmaps[artifact] = np.load(path, allow_pickle=False)
                continue
            t0 = time.perf_counter()
            first, end = self.ranges[key]
            if self.panels:
                self.emitters.write(card_data(self.panels, pose))
            env = self.illum.copy()
            for field in ("sun", "fillDir"):
                env[field] = R.T @ env[field]
            uniforms(program, **env, first=first, endNode=end, samples=rays)
            batch = 8192
            count = len(mesh.v)
            pts = np.zeros((count, 8), np.float32)
            pts[:, :3] = mesh.v[:, :3]
            pts[:, 4:7] = mesh.v[:, 3:6]
            receivers = self.ctx.buffer(pts)
            receivers.bind_to_storage_buffer(2)
            result = self.ctx.buffer(reserve=batch * 16)
            result.bind_to_storage_buffer(3)
            lightmap = np.zeros((count, 4), np.float32)
            try:
                for i in range(rays // 64):
                    program["pass"].value = i
                    for start in range(0, count, batch):
                        n = min(batch, count - start)
                        program["start"].value = start
                        program.run(n)
                        self.ctx.memory_barrier()
                        lightmap[start : start + n] += np.frombuffer(result.read(n * 16), "f").reshape(n, 4)
            finally:
                receivers.release()
                result.release()
            lightmap *= 64 / rays
            if not np.isfinite(lightmap).all():
                raise ValueError(f"nonfinite irradiance for {name}")
            with intermediate(path) as tmp:
                np.save(tmp, lightmap)
            self.lightmaps[artifact] = lightmap
            log(f"bake {name} · {count:,} vertices × {rays} paths · {time.perf_counter() - t0:.2f}s")
        program.release()
        if self.panels:
            self.emitters.write(self.world_cards)
        return dict(
            rays=rays,
            depth=2,
            meshes=len(self.lightmaps),
            receivers=sum(map(len, self.lightmaps.values())),
            key=digest(self.key, self.project.geometry, self.bakes, rays),
        )

    def release(self):
        for buf in [*self.buffers, *self.mask_data, self.models, self.emitters]:
            buf.release()
