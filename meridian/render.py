"""Headless linear-light OpenGL renderer. Every call to frame() can stand alone."""

import math
from dataclasses import asdict, dataclass

import moderngl as gl
import numpy as np
from PIL import Image

from . import __version__
from .geo import rgb
from .io import PACKAGE, digest, revision
from .light import Transport, context, shader, uniforms
from .spec import RENDER_ROLES
from .textures import resources


@dataclass(frozen=True)
class Profile:
    height: int = 720
    samples: int = 4
    rays: int = 64
    atlas: int = 4096
    shutter: float = 144.0
    portrait: bool = False
    reflect: bool = True
    gi: str = "hybrid"
    hdr: bool = False

    def __post_init__(self):
        if self.gi not in ("baked", "hybrid", "path"):
            raise ValueError("unknown GI mode")
        if not (144 <= self.height <= 4320 and self.height % 2 == 0):
            raise ValueError("short edge must be even, 144–4320")
        if not (1 <= self.samples <= 256):
            raise ValueError("samples must be in [1,256]")
        if self.atlas not in [1024, 2048, 4096, 8192]:
            raise ValueError("use 1024, 2048, 4096 or 8192 for planet resolution")
        if not 0 <= self.shutter <= 360:
            raise ValueError("shutter in degrees [0,360]")
        if not 64 <= self.rays <= 4096 or self.rays % 64:
            raise ValueError("GI rays must be a multiple of 64 in [64,4096]")

    @property
    def size(self):
        landscape = (2 * round(self.height * 8 / 9), self.height)
        return landscape[::-1] if self.portrait else landscape

    def key(self, p, shot):
        # A camera revision invalidates only this shot. Shot lengths and offsets
        # matter because object motions and illumination run on a global clock.
        s = next(s for s in p.scene.shots if s.id == shot)
        camera = s.portrait if self.portrait else s.camera
        if camera is None:
            raise ValueError(f"{shot} has no portrait camera")
        files = [
            "__init__.py",
            "spec.py",
            "geo.py",
            "bvh.py",
            "project.py",
            "motion.py",
            "render.py",
            "catalog.py",
            "light.py",
            "textures.py",
        ]
        files.append("placards.py")
        if p.materials:
            files.append("glb.py")
        if p.rig.actors or p.rig.plates:
            files.append("deformation.py")
        if p.rig.actors:
            files.append("skin.py")
        if p.rig.plates:
            files.append("plate.py")
        if p.scene.effects:
            files.extend(["effects.py", "particle_pass.py"])
        if self.hdr:
            files.append("hdr.py")
        from .catalog import recipe

        parts = {
            recipe(o.asset).build.__module__.partition(".")[2].replace(".", "/") + ".py"
            for o in p.scene.objects
        }
        files += sorted(parts | {"generators/hardware.py"})
        files += sorted(
            x.relative_to(PACKAGE).as_posix() for x in (PACKAGE / "shaders").glob("*") if x.is_file()
        )
        inputs = {k: r["sha256"] for k, r in p.refs.items() if r["role"] in RENDER_ROLES}
        return digest(
            __version__,
            revision(*files),
            asdict(self),
            p.scene.seed,
            p.scene.environment,
            p.scene.effects,
            p.scene.fps,
            inputs,
            [o.model_dump(exclude={"refs"}) for o in p.scene.objects],
            p.scene.length,
            p.rig.spans[shot],
            camera,
        )


def halton(i, base):
    value = 0.0
    factor = 1.0
    while i:
        i, j = divmod(i, base)
        factor /= base
        value += factor * j
    return value


def disc(a, b):
    angle = a * math.tau
    radius = math.sqrt(b)
    return np.array([math.cos(angle), math.sin(angle)]) * radius


def samples(count):
    # Stratify shutter time. Center the subpixel quadrature to remove frame drift.
    if count == 1:
        return [((0.0, 0.0), 0.0, (0.0, 0.0), (0.0, 0.0))]
    aa = np.array([(halton(i, 2), halton(i, 3)) for i in range(1, count + 1)])
    aa -= aa.mean(0)
    return [
        (
            aa[i],
            (i + 0.5) / count - 0.5,
            disc(halton(i + 1, 5), (i + 0.5) / count) * 0.00465,
            disc(halton(i + 1, 7), halton(i + 1, 11)),
        )
        for i in range(count)
    ]


def optics(cam, w, h, jitter, lens, clearance=0.0):
    d = math.tan(math.radians(cam.fov) * 0.5)
    u = cam.right * d * w / h
    v = cam.up * d
    offset = (cam.right * lens[0] + cam.up * lens[1]) * cam.aperture
    eye = cam.eye + offset
    shift = 2 * np.asarray(jitter) / [w, h] - np.array([lens[0] * h / w, lens[1]]) * cam.aperture / (
        cam.focus * d
    )
    view = np.eye(4)
    view[:3, :3] = np.array([cam.right, cam.up, -cam.ahead])
    view[:3, 3] = -view[:3, :3] @ eye
    # Fit all near-plane corners and lens jitter into a conservative empty
    # sphere. The precision gain keeps distant decals from punching through.
    span = math.sqrt(1.0 + d * d * (1.0 + (w / h) ** 2))
    near = max(0.008, 0.66 * (clearance - cam.aperture - 0.025) / span)
    far = 1600.0
    proj = np.zeros((4, 4))
    proj[0, 0] = h / (w * d)
    proj[1, 1] = 1 / d
    proj[0, 2] = shift[0]
    proj[1, 2] = shift[1]
    proj[2, 2] = -(far + near) / (far - near)
    proj[2, 3] = -2 * near * far / (far - near)
    proj[3, 2] = -1.0
    return eye, proj @ view, dict(axisX=u, axisY=v, axisZ=cam.ahead, pixel=shift)


class Renderer:
    def __init__(self, project, profile=Profile(), ctx=None):
        self.p = project
        self.options = profile
        self.scene = project.scene
        self.own = ctx is None
        self.ctx = c = ctx or context()
        self.gpu = c.info["GL_RENDERER"]
        self.grid = samples(profile.samples)
        self.items = []
        self.passes = {}
        self.vaos = {}
        for name in ["sky", "surface", "depth", "combine", "film"]:
            sh = c.program(
                vertex_shader=shader("surface.vert" if name in ("surface", "depth") else "quad.vert"),
                fragment_shader=shader(name + ".frag"),
            )
            self.items.append(sh)
            self.passes[name] = sh
            if name not in ("surface", "depth"):
                self.vaos[name] = c.vertex_array(sh, [])
                self.items.append(self.vaos[name])
        if project.rig.plates:
            sheet = c.program(vertex_shader=shader("plate.vert"), fragment_shader=shader("plate.frag"))
            self.items.append(sheet)
            self.passes["plate"] = sheet
        if project.rig.panes:
            pane = c.program(vertex_shader=shader("pane.vert"), fragment_shader=shader("pane.frag"))
            self.passes["pane"] = pane
            self.vaos["pane"] = c.vertex_array(pane, [])
            self.items.extend([pane, self.vaos["pane"]])
        self.transport = transport = Transport(project, c)
        if project.rig.plates:
            uniforms(sheet, **transport.illum, pixels=0, modelCount=len(transport.instances))
        uniforms(self.passes["depth"], hasMasks=transport.illum["hasMasks"])
        self.plate_draws = {}
        self.light_bake = transport.bake(profile.rays)
        self.mesh = {}
        self.depth_mesh = {}
        self.deforming_buffers = {}
        for key, (owner, mesh) in transport.meshes.items():
            vbo = c.buffer(mesh.v, dynamic=owner in transport.dynamic)
            if owner in transport.dynamic:
                self.deforming_buffers[owner] = vbo
            ibo = c.buffer(mesh.f)
            if owner in project.rig.plates:
                skin = transport.dynamic[owner]
                skin.texture = c.texture(skin.player.source.size, 4, dtype="f2")
                skin.texture.repeat_x = skin.texture.repeat_y = False
                skin.texture.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
                skin.texture.anisotropy = min(4.0, c.max_anisotropy)
                vao = c.vertex_array(
                    sheet,
                    [(vbo, "3f 3f 2f 16x", "position", "normal", "coords")],
                    ibo,
                    index_element_size=4,
                )
                self.items.extend([vbo, ibo, skin.texture, vao])
                self.plate_draws[owner] = vao
                continue
            if mesh.auxiliary is not None:
                aux = c.buffer(np.ascontiguousarray(mesh.auxiliary, dtype=np.float32))
                self.items.append(aux)
                aux_binding = (aux, "3f", "secondaryCoords")
            else:
                aux_binding = (vbo, "24x 3f 12x", "secondaryCoords")
            pre = c.vertex_array(
                self.passes["depth"],
                [(vbo, "3f 12x 2f 12x 1f", "position", "coords", "material"), aux_binding],
                ibo,
                index_element_size=4,
            )
            self.depth_mesh[key] = pre
            self.items.extend([vbo, ibo, pre])
            for artifact in sorted({transport.bakes[n] for n, m in project.draws.items() if m.key == key}):
                lights = c.buffer(transport.lightmaps[artifact])
                vao = c.vertex_array(
                    self.passes["surface"],
                    [
                        (vbo, "3f 3f 2f 3f 1f", "position", "normal", "coords", "color", "material"),
                        (lights, "4f", "irradiance"),
                        aux_binding,
                    ],
                    ibo,
                    index_element_size=4,
                )
                self.mesh[artifact] = vao
                self.items.extend([lights, vao])
        self.maps = resources(project, c, profile.atlas)
        self.items.extend(self.maps.values())
        for slot, (name, tex) in enumerate(self.maps.items(), 1):
            tex.use(slot)
            for sh in self.passes.values():
                if name in sh:
                    sh[name].value = slot
        env = self.scene.environment
        planet = env.planet
        for name in ["sky", "surface", "pane"]:
            if name not in self.passes:
                continue
            uniforms(
                self.passes[name],
                **transport.illum,
                skyColor=rgb(env.sky) ** 2.2,
                hasPlanet=bool(planet),
                observer=1.0 + planet.altitude_km / planet.radius_km if planet else 1.0,
                axial=math.radians(planet.axial_tilt) if planet else 0.0,
                cloudBias=planet.cloud_bias if planet else 0.0,
                gradient=env.fill if not planet else (0.0, 0.0, 0.0),
                modelCount=len(transport.instances),
                reflectMode=int(profile.reflect),
                giMode=("baked", "hybrid", "path").index(profile.gi),
            )
        self.raw = c.texture(profile.size, 4, dtype="f2")
        self.depth = c.depth_texture(profile.size) if project.rig.fx else c.depth_renderbuffer(profile.size)
        self.pre = c.framebuffer(depth_attachment=self.depth)
        self.target = c.framebuffer([self.raw], self.depth)
        self.target.depth_mask = False
        self.diffusion = any(m.scatter > 0 for m in project.materials)
        if self.diffusion:
            program = c.program(vertex_shader=shader("quad.vert"), fragment_shader=shader("diffuse.frag"))
            program["irradiance"].value = 0
            self.diffuser = program
            self.diffuse_vao = c.vertex_array(program, [])
            self.scatter = c.texture(profile.size, 4, dtype="f2")
            self.clear_scatter = c.framebuffer([self.scatter])
            self.scattering = c.framebuffer([self.raw, self.scatter], self.depth)
            self.scattering.depth_mask = False
            self.items.extend(
                [program, self.diffuse_vao, self.scatter, self.clear_scatter, self.scattering]
            )
        if self.plate_draws or project.rig.panes:
            self.plate_target = c.framebuffer([self.raw], self.depth)
            self.plate_target.depth_mask = True
            self.items.append(self.plate_target)
        # A long shutter may combine hundreds of subframes. Keep the sum in
        # float32, including highlights. The per-sample target is float16.
        self.accum = c.texture(profile.size, 4, dtype="f4")
        self.accum.repeat_x = self.accum.repeat_y = False
        self.sum = c.framebuffer([self.accum])
        self.output = c.texture(profile.size, 4, dtype="f1")
        self.pq = c.texture(profile.size, 4, dtype="u2") if profile.hdr else None
        if profile.hdr:
            self.items.append(self.pq)
        self.final = c.framebuffer([self.output, self.pq] if profile.hdr else [self.output])
        self.items.extend(
            [self.raw, self.depth, self.pre, self.target, self.accum, self.sum, self.output, self.final]
        )
        uniforms(
            self.passes["film"],
            size=profile.size,
            bloom=env.bloom,
            grain=env.grain,
            hdr=0,
            writePQ=profile.hdr,
        )
        uniforms(self.passes["combine"], hdr=0)
        self.draws = [
            (i, n, self.depth_mesh[m.key], self.mesh[transport.bakes[n]])
            for i, (n, m) in enumerate(self.p.draws.items())
            if n not in self.plate_draws
        ]
        self.indices = {n: i for i, n in enumerate(self.p.draws)}
        self.particles = None
        if project.rig.fx:
            from .particle_pass import ParticlePass

            self.particles = ParticlePass(self)
        c.blend_func = gl.ONE, gl.ONE
        c.depth_func = "<"

    def sample(self, t, shot, jitter, sun, lens, sample_id):
        c = self.ctx
        rig = self.p.rig
        env = self.scene.environment
        poses = rig.matrices(t)
        cam = rig.camera(t, self.options.portrait, shot, poses)
        w, h = self.options.size
        if self.deforming_buffers:
            self.transport.deform(t, self.deforming_buffers)
        radius = self.transport.update(poses, cam.eye)
        eye, projection, axes = optics(cam, w, h, jitter, lens, radius)
        elapsed = t / self.scene.fps
        planet = env.planet
        lon = (planet.longitude + planet.drift_deg_sec * elapsed) / 360 if planet else 0.0
        # Resolve all opaque and alpha-tested coverage before tracing expensive
        # secondary rays. Vertex projection is invariant across both programs.
        self.pre.use()
        self.pre.clear(depth=1.0)
        c.enable_only(gl.DEPTH_TEST)
        c.depth_func = "<"
        depth = self.passes["depth"]
        uniforms(depth, viewProjection=projection)
        world = np.eye(4)
        for _, name, pre, _ in self.draws:
            uniforms(depth, model=poses[name] if name != "@world" else world)
            pre.render()
        self.target.use()
        c.enable_only(0)
        mip = math.log2(self.options.atlas * math.radians(cam.fov) / (h * math.tau))
        uniforms(self.passes["sky"], **axes, longitude=lon, skyMip=mip)
        self.vaos["sky"].render(vertices=3)
        if self.diffusion:
            self.clear_scatter.use()
            self.clear_scatter.clear(0, 0, 0, 0)
            self.scattering.use()
        c.enable_only(gl.DEPTH_TEST)
        sh = self.passes["surface"]
        uniforms(
            sh,
            viewProjection=projection,
            eye=eye,
            time=elapsed,
            longitude=lon,
            solarSample=sun,
            sampleSeed=sample_id * 179267,
            pixelsPerMm=h * 0.0005 / math.tan(math.radians(cam.fov) * 0.5),
            stratum=((sample_id - 0.5) / self.options.samples, halton(sample_id, 2)),
        )
        c.depth_func = "=="
        for index, name, _, vao in self.draws:
            drive = rig.berths.get(name.partition("#")[0]) if "#" in name else None
            uniforms(
                sh,
                model=poses[name] if name != "@world" else world,
                selfIndex=index,
                capture=drive.state(t)["capture"] if drive else 0.0,
            )
            vao.render()
        if self.diffusion:
            self.target.use()
            c.enable_only(gl.BLEND)
            c.blend_func = gl.ONE, gl.ONE
            self.scatter.use(0)
            self.diffuser["angle"].value = math.pi * halton(sample_id, 2)
            self.diffuse_vao.render(vertices=3)
        xi = ((sample_id - 0.5) / self.options.samples, halton(sample_id, 2))
        if self.particles:
            self.particles.prepare(t, eye, axes, projection, sun, xi)
        if self.plate_draws or rig.panes:
            # Depth-test against opaque objects. Draw non-intersecting transparent
            # layers from far to near, with premultiplied scene-linear radiance.
            layers = []
            for spec, local in rig.panes:
                m = poses[spec.attach] @ local if spec.attach else local
                layers.append((np.dot(m[:3, 3] - eye, cam.ahead), None, spec, m))
            for name in self.plate_draws:
                surface = self.transport.dynamic[name]
                if surface.visible:
                    m = poses[name]
                    center = m[:3, :3] @ surface.player.center + m[:3, 3]
                    layers.append((np.dot(center - eye, cam.ahead), name, surface.player.spec, m))
            for distance, name, spec, m in sorted(layers, key=lambda row: row[0], reverse=True):
                if self.particles:
                    self.particles.behind(distance)
                self.plate_target.use()
                c.enable_only(gl.DEPTH_TEST | gl.BLEND)
                c.depth_func = "<"
                c.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
                if name is None:
                    uniforms(
                        self.passes["pane"],
                        viewProjection=projection,
                        model=m,
                        eye=eye,
                        corner=spec.corner,
                        reflectance=spec.reflectance,
                        stratum=xi,
                        extent=(spec.size[0] * 0.5, spec.size[1] * 0.5),
                        roughness=spec.roughness,
                        residue=spec.residue,
                        longitude=lon,
                    )
                    self.vaos["pane"].render(vertices=6)
                else:
                    uniforms(
                        self.passes["plate"],
                        viewProjection=projection,
                        model=m,
                        eye=eye,
                        solarSample=sun,
                        sampleSeed=sample_id * 179267,
                        stratum=xi,
                        selfIndex=self.indices[name],
                        relight=spec.relight,
                        shadow=spec.shadow,
                        edgeLight=spec.edge_light,
                    )
                    self.transport.dynamic[name].texture.use(0)
                    self.plate_draws[name].render()
            c.blend_func = gl.ONE, gl.ONE
        if self.particles:
            self.particles.behind()
        c.enable_only(gl.BLEND)
        self.sum.use()
        self.raw.use(0)
        uniforms(self.passes["combine"], gain=2.0 ** (env.exposure + cam.ev) / self.options.samples)
        self.vaos["combine"].render(vertices=3)

    def frame(self, frame, linear=False):
        shot = self.p.rig.shot(frame)
        a, b = self.p.rig.spans[shot]
        self.sum.use()
        self.sum.clear(0, 0, 0, 0)
        for i, (jitter, dt, sun, lens) in enumerate(self.grid):
            time = max(a, min(b - 1, frame + dt * self.options.shutter / 360))
            self.sample(time, shot, jitter, sun, lens, i + 1)
        w, h = self.options.size
        if linear:
            return np.frombuffer(self.accum.read(), dtype=np.float32).reshape(h, w, 4)[::-1, :, :3].copy()
        self.accum.build_mipmaps()
        self.accum.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
        self.accum.use(0)
        self.final.use()
        self.ctx.enable_only(0)
        self.passes["film"]["frame"].value = int(frame)
        self.vaos["film"].render(vertices=3)
        error = self.ctx.error
        if error != "GL_NO_ERROR":
            raise RuntimeError(f"GPU frame {frame} failed with {error}")
        return Image.frombytes(
            "RGB", (w, h), self.final.read(components=3, alignment=1), "raw", "RGB", 0, -1
        )

    def pq_readback(self):
        """Read the second attachment after frame(). Row zero is the bottom row."""
        if self.pq is None:
            raise ValueError("enable HDR delivery for PQ readback")
        w, h = self.options.size
        return np.frombuffer(self.pq.read(), dtype=np.uint16).reshape(h, w, 4)

    def close(self):
        for item in reversed(self.items):
            item.release()
        self.transport.release()
        if self.own:
            self.ctx.release()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
