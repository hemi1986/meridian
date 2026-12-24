"""Light transport. One shared GPU acceleration structure for GI, shadows and reflections."""

import hashlib
import math
import time

import moderngl as gl
import numpy as np

from .bvh import clear_sphere
from .device import backend, software_context
from .generators import finishes
from .generators import hardware as mat
from .geo import Y, Z, unit
from .io import PACKAGE, digest, intact, intermediate, log, revision
from .irradiance_cache import Blocks
from .mesh_lights import distribution, proposals
from .pacing import Paused, before_context, gpu_work


def shader(name, *, medium_shadows=False, channels=0, rain=False):
    parts = []
    for line in (PACKAGE / "shaders" / name).read_text(encoding="utf-8").splitlines():
        if line.startswith("#include "):
            parts.append(shader(line.split('"')[1]))
        else:
            parts.append(line)
    if rain:
        parts.insert(1, "#define RAIN")
    if channels:
        parts.insert(1, f"#define CIRCUITS {channels}")
    if medium_shadows:
        parts.insert(1, "#define MEDIUM_SHADOWS")
    return "\n".join(parts) + "\n"


def context():
    import sys

    before_context()
    if backend() == "llvmpipe":
        return software_context(gl.create_standalone_context)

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


def bake_cards(panels, rig, receiver):
    """Do not bake a moving lamp into the scenery it passes.

    A rigid fixture always has the same local transform on its own host.
    Dynamic attachments on an animated skeleton only enter the camera pass.
    """
    for lamp in panels:
        if lamp.attach is None:
            yield lamp
            continue
        owner = lamp.attach.partition(":")[0]
        if rig.static[owner] or (
            receiver == owner and owner not in rig.deformers and owner not in rig.plates
        ):
            yield lamp


def card_data(panels, pose, mounts=None, *, levels=None, slots=None):
    """Transform the position and both edges from the mount into the receiver.

    The basis is made in local space so a roll about the light axis does
    not disappear when the lamp is attached to a rotating object.
    """
    records = np.zeros((max(1, len(panels)), 4, 4), np.float32)
    R = pose[:3, :3].T
    for row, s in zip(records, panels):
        d = unit(np.subtract(s.aim, s.pos))
        right = unit(np.cross(d, Y if abs(d[1]) < 0.995 else Z))
        up = np.cross(right, d)
        r = math.radians(s.roll)
        origin = np.asarray(s.pos)
        if s.attach is not None:
            if mounts is None or s.attach not in mounts:
                raise ValueError(f"unresolved panel mount {s.attach}")
            m = mounts[s.attach]
            origin = m[:3, :3] @ origin + m[:3, 3]
            right = m[:3, :3] @ right
            up = m[:3, :3] @ up
        row[0, :3] = R @ (origin - pose[:3, 3])
        row[0, 3] = s.size[0] * s.size[1] / math.pi
        row[1, :3] = R @ (right * math.cos(r) + up * math.sin(r)) * s.size[0]
        row[2, :3] = R @ (up * math.cos(r) - right * math.sin(r)) * s.size[1]
        row[3, :3] = s.radiance
        # The bake stores positive circuit slots here. A camera pass has
        # already applied power and reuses the lane for a signed correction.
        if slots is None:
            row[3, 3] = float(s.specular) - 1.0
        if s.cone_deg:
            row[1:3, 3] = 1.0 / np.tan(np.deg2rad(s.cone_deg) * 0.5)
        if s.circuit is not None:
            if slots is not None:
                row[3, 3] = slots[s.circuit]
            if levels is not None:
                row[3, :3] *= levels[s.circuit]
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
            0.76,  # folded leaves
            0.84,  # bark
            1.0,  # glass discharge tube
        ]
    )
    builtin = kind < 32
    industrial = kind >= finishes.START
    albedo[builtin] *= coeff[kind[builtin], None]
    albedo[industrial] *= np.asarray(finishes.DIFFUSE)[kind[industrial] - finishes.START, None]
    hot = np.isin(kind, [mat.LIGHT, mat.CABIN, mat.HOT, mat.METER, mat.NEON, finishes.PRISM])
    for k in np.unique(kind[~(builtin | industrial)]):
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
    # Optical faces store linear transmission at a reference path length.
    # They are skipped for diffuse rays. A perfectly clear medium stays white.
    optical = (kind >= finishes.OPTICAL_GLASS) & (kind <= finishes.MENISCUS)
    if optical.any():
        albedo[optical] = np.clip(v[f[optical], 8:11].mean(axis=1), 0.0001, 1.0) ** 2.2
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


def packed_directions(n):
    """Octahedral unit vectors. Each 12+12 bit pair fits exactly in float32."""
    uv = n[:, :, :2] / np.maximum(np.abs(n).sum(2, keepdims=True), 1.0e-12)
    fold = (1.0 - np.abs(uv[:, :, ::-1])) * np.where(uv < 0, -1.0, 1.0)
    uv = np.where(n[:, :, 2:] < 0, fold, uv)
    xy = np.rint((np.clip(uv, -1.0, 1.0) + 1.0) * 2047)
    return xy[:, :, 0] + 4096 * xy[:, :, 1]


def optical_codes(kinds, coords):
    tagged = (coords[:, 0] >= 1.1) & (coords[:, 0] <= 2.0) & (coords[:, 1] >= 0) & (coords[:, 1] <= 0.5)
    index = np.rint((np.where(tagged, coords[:, 0], 1.52) - 1) * 1000).astype(np.int32)
    rough = np.rint(np.where(tagged, coords[:, 1], 0.018) * 500).astype(np.int32)
    return ((kinds - finishes.OPTICAL_GLASS + 1) << 18) | (index << 8) | rough


def payload_id(*arrays):
    """Fingerprint typed light inputs, including their shape and row order.

    The large strided view is the receiver list. Bound temporary storage even
    when a set has millions of vertices. Nothing is read back from OpenGL.
    """
    fingerprint = hashlib.sha256()
    for a in arrays:
        if a is None:
            fingerprint.update(b"none;")
            continue
        a = np.asarray(a)
        fingerprint.update(f"{a.dtype.str}:{a.shape};".encode("ascii"))
        if a.flags.c_contiguous:
            fingerprint.update(a)
        else:
            for start in range(0, len(a), 65536):
                fingerprint.update(np.ascontiguousarray(a[start : start + 65536]))
    return fingerprint.hexdigest()


class Cutouts:
    """Keep alpha and optional secondary-hit data in the same BVH order."""

    def __init__(self, materials, circuits=False):
        self.materials = materials
        self.channels = [] if circuits else None
        self.masks = [(i, m) for i, m in enumerate(materials) if m.masked]
        self.entries = []
        self.indirect = []
        self.offset = 0
        self.smooth = False
        self.masked = False
        self.optical = False
        self.atlas_id = None

    def index(self, mesh, order):
        # -1 is an ordinary opaque face. A positive/zero index holds mask
        # corners. Values <= -2 address three packed normals in one vec4.
        selected = np.full(len(order), -1, np.int32)
        self.indirect.append(selected)
        vertex = mesh.f[:, 0]
        kinds = mesh.v[vertex, 11].astype(np.int32)
        keep = (kinds != mat.INK) & (kinds != mat.LABEL)
        idx = np.flatnonzero(keep)[order]
        layers = kinds[idx]
        if self.channels is not None:
            tags = layers << 3
            if mesh.circuits is not None:
                tags |= mesh.circuits[vertex[idx]]
            self.channels.append(tags)
        optical = (layers >= finishes.OPTICAL_GLASS) & (layers <= finishes.MENISCUS)
        smooth = np.flatnonzero((layers == finishes.GLAZE) | optical)
        if len(smooth):
            out = np.zeros((len(smooth), 4), np.float32)
            for start in range(0, len(smooth), 32768):
                batch = slice(start, start + 32768)
                tri = mesh.f[idx[smooth[batch]]]
                out[batch, :3] = packed_directions(mesh.v[tri, 3:6])
            if optical.any():
                # The fourth lane is zero for opaque glazed ceramics. Negative
                # values identify transmissive boundaries in every BVH traversal.
                coords = mesh.v[vertex[idx[optical]], 6:8]
                code = optical_codes(layers[optical], coords)
                out[optical[smooth], 3] = -code
                self.optical = True
            selected[smooth] = -2 - self.offset - np.arange(len(smooth), dtype=np.int32)
            self.offset += len(smooth)
            self.entries.append(out)
            self.smooth = True
        if mesh.auxiliary is None or not self.masks:
            return
        layers -= 32
        rows = np.flatnonzero(np.isin(layers, [i for i, m in self.masks]))
        if not len(rows):
            return
        tri = mesh.f[idx[rows]]
        out = np.empty((len(rows), 3, 4), dtype=np.float32)
        out[:, :, :2] = mesh.v[tri, 6:8]
        out[:, :, 2] = mesh.auxiliary[tri, 2]
        out[:, :, 3] = layers[rows, None]
        selected[rows] = self.offset + np.arange(len(rows), dtype=np.int32) * 3
        self.offset += len(rows) * 3
        self.entries.append(out.reshape(-1, 4))
        self.masked = True

    def upload(self, ctx):
        self.channel_offset = sum(map(len, self.indirect)) if self.channels else 0
        if not self.entries and not self.channels:
            return []
        metadata = np.full((128, 4), -1, np.float32)
        # One optional int per primitive in the same BVH order as the alpha
        # table. Keeping both here fits the minimum of eight GL 4.3 SSBO slots.
        addresses = np.concatenate(self.indirect + (self.channels or [])).tobytes()
        if not self.masked:
            indices = ctx.buffer(metadata.tobytes() + addresses)
            indices.bind_to_storage_buffer(6)
            if not self.entries:
                return [indices]
            corners = ctx.buffer(np.concatenate(self.entries))
            corners.bind_to_storage_buffer(7)
            return [indices, corners]
        layers = len(self.masks)
        n = max([4] + [max(m.model.image_sizes[m.maps["base"]]) for _, m in self.masks if "base" in m.maps])
        n = min(4096, n)
        while n * n * layers > 32 * 1024**2:
            n //= 2
        atlas = ctx.texture_array((n, n, layers), 1, dtype="f1", alignment=1)
        atlas.filter = (gl.LINEAR, gl.LINEAR)
        alpha = []
        for k, (i, material) in enumerate(self.masks):
            metadata[i] = [k, material.cutoff, *material.wrap]
            coverage = material.coverage(n)
            alpha.append(hashlib.sha256(coverage).hexdigest())
            atlas.write(coverage, viewport=(0, 0, k, n, n, 1), alignment=1)
        self.atlas_id = digest(n, metadata, alpha)
        indices = ctx.buffer(metadata.tobytes() + addresses)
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
        env = project.scene.environment
        self.channels = {c.id: i for i, c in enumerate(env.circuits, 1)}
        surface_tags = (
            bool(env.light_slots) or env.reflected_lights or any(m.translucency for m in project.materials)
        )
        self.mesh_lights = {}
        self.bake_inputs = {}
        cutouts = Cutouts(project.materials, surface_tags)
        need_order = (
            bool(cutouts.masks)
            or surface_tags
            or project.optical
            or any(np.any(mesh.v[:, 11] == finishes.GLAZE) for mesh in project.meshes.values())
        )
        for name, mesh in project.draws.items():
            if mesh.key not in self.ranges:
                if name in project.rig.plates:
                    from .plate import Surface

                    nodes, tris, order = accel(mesh, project.cache, project.materials, ordered=True)
                    self.dynamic[name] = Surface(
                        project.rig.plates[name], mesh, order, nodes, tris, first, base
                    )
                elif name in project.rig.deformers:
                    from .deformation import Deformed

                    nodes, tris, order = accel(mesh, project.cache, project.materials, ordered=True)
                    self.dynamic[name] = Deformed(
                        project.rig.deformers[name], mesh, order, nodes, tris, first, base
                    )
                elif need_order:
                    nodes, tris, order = accel(mesh, project.cache, project.materials, ordered=True)
                else:
                    nodes, tris = accel(mesh, project.cache, project.materials)
                lookup = ()
                if need_order:
                    offset = len(cutouts.entries)
                    cutouts.index(mesh, order)
                    lookup = (
                        cutouts.indirect[-1],
                        cutouts.channels[-1] if cutouts.channels else None,
                        *cutouts.entries[offset:],
                    )
                if first + len(nodes) >= 2**24 or base + len(tris) >= 2**24:
                    raise ValueError("scene is too large for exact float indices, reduce tessellation")
                branches = nodes[:, 7] > 0
                nodes[branches, 7] += first
                nodes[~branches, 3] += base
                if env.sample_emitters and name not in project.rig.plates:
                    table = distribution(tris, base)
                    if len(table):
                        self.mesh_lights[mesh.key] = table
                if name not in project.rig.plates:
                    # Cache the actual local ray data. Source edits can change
                    # mesh.key without changing a single light path. The range
                    # includes global BVH and primitive offsets in these arrays.
                    self.bake_inputs[mesh.key] = payload_id(
                        mesh.v[:, :6], mesh.circuits, nodes, tris, self.mesh_lights.get(mesh.key), *lookup
                    )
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
        self.moving_lights = any(
            p.attach and not project.rig.static[p.attach.partition(":")[0]] for p in self.panels
        )
        mounts = project.rig.matrices(0) if any(p.attach for p in self.panels) else None
        self.world_cards = card_data(self.panels, np.eye(4), mounts)
        self.emitters = ctx.buffer(self.world_cards)
        self.emitters.bind_to_storage_buffer(5)
        self.mask_data = cutouts.upload(ctx)
        self.illum = lights(project.scene.environment)
        self.illum["hasMasks"] = cutouts.masked or cutouts.optical
        if cutouts.smooth:
            self.illum["smoothHits"] = True
        self.illum["channelOffset"] = cutouts.channel_offset
        self.illum["reflectedLights"] = env.reflected_lights
        self.illum["cardCount"] = len(self.panels)
        self.key = digest(
            backend(),
            self.illum,
            self.panels,
            self.channels,
            env.sample_emitters,
            cutouts.atlas_id,
            revision(
                "light.py",
                "motion.py",
                "bvh.py",
                "shaders/bake.comp",
                "mesh_lights.py",
                "shaders/mesh_lights.glsl",
                "shaders/rays.glsl",
                "shaders/cutouts.glsl",
                "shaders/panels.glsl",
            ),
        )
        self.lightmaps = {}

    def deform(self, t, vertex_buffers, *, exposure=None):
        for name, skin in self.dynamic.items():
            # A decoded plate already contains the source shutter. Rounding
            # each subframe can mix two discrete images on the edge of a shot.
            # Only articulated geometry advances during the exposure.
            clock = exposure if exposure is not None and name in self.project.rig.plates else t
            if not skin.update(clock):
                continue
            # The depth prepass, visible surface and both ray buffers see the same geometry.
            vertex_buffers[name].write(skin.v)
            self.bounds[skin.first : skin.first + len(skin.nodes)] = skin.nodes
            self.buffers[0].write(skin.nodes, offset=skin.first * 32)
            self.buffers[1].write(skin.triangles, offset=skin.base * 48)

    def update(self, poses, eye=None, levels=None):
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
        if self.moving_lights or (levels and self.panels):
            self.emitters.write(card_data(self.panels, np.eye(4), poses, levels=levels))
        if eye is not None:
            return clear_sphere(self.bounds, data, eye)

    def bake(self, rays=64):
        if rays % 64 or not 64 <= rays <= 4096:
            raise ValueError("GI rays must be a multiple of 64 between 64 and 4096")
        bands = 1 + len(self.channels)
        source = shader("bake.comp", channels=bands - 1)
        if self.mesh_lights:
            source = source.replace("#version 430\n", "#version 430\n#define MESH_SAMPLING\n", 1)
        program = self.ctx.compute_shader(source)
        driver = tuple(self.ctx.info.get(k) for k in ("GL_VENDOR", "GL_RENDERER", "GL_VERSION"))
        device = digest(backend(), driver, source)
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
            fixed = list(bake_cards(self.panels, self.project.rig, name))
            emitters = card_data(fixed, pose, m, slots=self.channels)
            artifact = digest(self.key, device, self.bake_inputs[key], R, emitters if fixed else None, rays)
            self.bakes[name] = artifact
            if artifact in self.lightmaps:
                continue
            path = self.project.cache / "light" / (artifact + ".npy")
            if intact(path):
                self.lightmaps[artifact] = np.load(path, allow_pickle=False)
                continue
            t0 = time.perf_counter()
            first, end = self.ranges[key]
            if fixed:
                self.emitters.write(emitters)
            env = self.illum.copy()
            env["cardCount"] = len(fixed)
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
            result = self.ctx.buffer(reserve=batch * 16 * bands)
            result.bind_to_storage_buffer(3)
            lightmap = np.zeros((count, 4 * bands), np.float32)
            progress = Blocks(path, device, lightmap.shape, batch, rays // 64)

            def sample(start, n, i):
                program["pass"].value = i
                program["start"].value = start
                with gpu_work():
                    program.run(n)
                    self.ctx.memory_barrier()
                    return np.frombuffer(result.read(n * 16 * bands), "f").reshape(n, 4 * bands)

            try:
                with proposals(self.ctx, program, self.models, self.mesh_lights.get(key)):
                    progress.accumulate(lightmap, sample, name)
            except Paused:
                program.release()
                if self.panels:
                    self.emitters.write(self.world_cards)
                raise
            finally:
                receivers.release()
                result.release()
            lightmap *= 64 / rays
            if mesh.circuits is not None:
                lightmap[:, 7] = mesh.circuits
            if not np.isfinite(lightmap).all():
                raise ValueError(f"nonfinite irradiance for {name}")
            with intermediate(path) as tmp:
                np.save(tmp, lightmap)
            progress.discard()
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
            **(
                {"emissive_triangles": sum(map(len, self.mesh_lights.values()))}
                if self.project.scene.environment.sample_emitters
                else {}
            ),
            key=digest(self.key, self.project.geometry, self.bakes, rays),
        )

    def release(self):
        for buf in [*self.buffers, *self.mask_data, self.models, self.emitters]:
            buf.release()
