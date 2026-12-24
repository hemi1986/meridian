"""Headless linear-light OpenGL renderer. Every call to frame() can stand alone."""

import math
from dataclasses import asdict, dataclass

import moderngl as gl
import numpy as np
from PIL import Image

from . import __version__, exposure
from .device import backend
from .generators import finishes
from .geo import rgb
from .io import PACKAGE, digest, revision
from .light import Transport, context, shader, uniforms
from .pacing import Paused, acquire, gpu_work
from .spec import RENDER_ROLES
from .textures import resources, wear_map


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
    instances: bool = False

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
            "exposure.py",
            "catalog.py",
            "light.py",
            "irradiance_filter.py",
            "weather.py",
            "lake.py",
            "textures.py",
        ]
        files.extend(("placards.py", "generators/finishes.py"))
        if any("aging" in ref for ref in p.refs.values()):
            files.append("aging.py")
        if p.scene.environment.sample_emitters:
            files.append("mesh_lights.py")
        if self.instances:
            files.append("instances.py")
        if p.materials:
            files.extend(["glb.py", "diffusion.py"])
            if any(o.asset == "library.glb@1" and o.params.get("aging") for o in p.scene.objects):
                files.extend(["glb_aging.py", "aging.py"])
            if any(m.translucency for m in p.materials):
                files.append("translucency.py")
        if p.rig.deformers or p.rig.plates:
            files.append("deformation.py")
        if p.rig.actors:
            files.extend(("skin.py", "acting.py", "crowd.py", "generators/wardrobe.py"))
        if p.rig.plates:
            files.append("plate.py")
        if p.scene.effects:
            files.extend(["effects.py", "particle_pass.py"])
        if p.scene.environment.rain:
            files.append("rain.py")
        files.append("glass.py")
        if p.scene.environment.runoff:
            files.extend(["runoff.py", "water_pass.py"])
        if p.scene.environment.impressions:
            files.extend(["impressions.py", "contact.py"])
        if (weather := p.scene.environment.weather) and any(f.bolt for f in weather.flashes):
            files.append("bolts.py")
        if self.hdr:
            files.append("hdr.py")
        from .catalog import builder_sources, recipe

        parts = {path for o in p.scene.objects for path in builder_sources(recipe(o.asset).build)}
        files += sorted(parts | {"generators/hardware.py"})
        files += sorted(
            x.relative_to(PACKAGE).as_posix()
            for x in (PACKAGE / "shaders").glob("*")
            if x.is_file() and x.name not in {"proxy.vert", "proxy.frag"}
        )
        inputs = {k: r["sha256"] for k, r in p.refs.items() if r["role"] in RENDER_ROLES}
        return digest(
            __version__,
            backend(),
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


def exposure_center(first, stop, frame, width):
    """Keep the entire stratified shutter inside a shot, including on the cut."""
    # Clipping each sample separately freezes half the samples at the
    # boundary. Move the interval as a unit to retain a constant exposure.
    return max(first + width * 0.5, min(stop - 1 - width * 0.5, frame))


def exposure_times(first, stop, frame, profile, grid):
    """Use one shutter schedule for film acquisition and camera comparisons."""
    width = profile.shutter / 360 if profile.samples > 1 else 0.0
    center = exposure_center(first, stop, frame, width)
    return width, tuple(center + dt * width for _, dt, _, _ in grid)


def optics(cam, w, h, jitter, lens, clearance=0.0):
    d = math.tan(math.radians(cam.fov) * 0.5)
    # A rounded delivery such as 302 x 170 still represents the exact sensor.
    # Jitter lives in physical pixels, but the lens shift lives on the sensor.
    sensor = getattr(cam, "sensor_aspect", None)
    width = w if sensor is None or w / h == sensor else h * sensor
    u = cam.right * d * width / h
    v = cam.up * d
    offset = (cam.right * lens[0] + cam.up * lens[1]) * cam.aperture
    eye = cam.eye + offset
    shift = 2 * np.asarray(jitter) / [w, h] - np.array([lens[0] * h / width, lens[1]]) * cam.aperture / (
        cam.focus * d
    )
    view = np.eye(4)
    view[:3, :3] = np.array([cam.right, cam.up, -cam.ahead])
    view[:3, 3] = -view[:3, :3] @ eye
    # Fit all near-plane corners and lens jitter into a conservative empty
    # sphere. The precision gain keeps distant decals from punching through.
    span = math.sqrt(1.0 + d * d * (1.0 + (width / h) ** 2))
    near = max(0.008, 0.66 * (clearance - cam.aperture - 0.025) / span)
    far = 1600.0
    proj = np.zeros((4, 4))
    proj[0, 0] = h / (width * d)
    proj[1, 1] = 1 / d
    proj[0, 2] = shift[0]
    proj[1, 2] = shift[1]
    proj[2, 2] = -(far + near) / (far - near)
    proj[2, 3] = -2 * near * far / (far - near)
    proj[3, 2] = -1.0
    return eye, proj @ view, dict(axisX=u, axisY=v, axisZ=cam.ahead, pixel=shift)


def clip_planes(projection):
    """Inward clip planes including camera jitter and thin-lens offset."""
    sides = np.vstack((projection[:3], -projection[:3]))
    return sides + projection[3]


def pane_clearance(specs, poses, eye, clearance):
    """Limit the camera's empty sphere by glass absent from the opaque BVH.

    Distance is to the *finite* rectangle. Treating every window as an
    infinite plane would sacrifice depth precision in unrelated corridors.
    """
    for pane, local in specs:
        m = poses[pane.attach] @ local if pane.attach else local
        x, y, z = m[:3, :3].T @ (eye - m[:3, 3])
        if abs(z) < clearance:
            dx = max(0.0, abs(x) - pane.size[0] * 0.5)
            dy = max(0.0, abs(y) - pane.size[1] * 0.5)
            clearance = min(clearance, math.hypot(dx, dy, z))
    return clearance


def visible_panes(specs, poses, projection):
    """Reject only a separating plane. A long pane may span the view even
    with all four corners offscreen. Preserve source order for depth ties.
    """
    if len(specs) < 6:
        for item, local in specs:
            yield item, poses[item.attach] @ local if item.attach else local
        return
    transforms = np.array([poses[item.attach] @ local if item.attach else local for item, local in specs])
    extent = np.array([item.size for item, _ in specs]) * 0.5
    # Plane evaluated at the centre, plus the support of the oriented rectangle.
    q = clip_planes(projection) @ transforms
    edge = np.abs(q[:, :, 0]) * extent[:, 0, None] + np.abs(q[:, :, 1]) * extent[:, 1, None]
    visible = np.all(q[:, :, 3] + edge >= -0.001, axis=1)
    for i in np.flatnonzero(visible):
        yield specs[i][0], transforms[i]


class HazePass:
    """A bounded air column. Read depth with only the HDR colour attached."""

    def __init__(self, renderer):
        self.c = c = renderer.ctx
        self.depth = renderer.depth
        self.depth.compare_func = ""
        self.depth.filter = (gl.NEAREST, gl.NEAREST)
        self.target = c.framebuffer([renderer.raw])
        sh = self.program = c.program(
            vertex_shader=shader("quad.vert"), fragment_shader=shader("haze.frag")
        )
        self.vao = c.vertex_array(sh, [])
        renderer.items.extend([self.target, sh, self.vao])
        spec = renderer.scene.environment.haze
        center, radius = np.array(spec.center), np.array(spec.size) * 0.5
        uniforms(
            sh,
            **renderer.transport.illum,
            modelCount=len(renderer.transport.instances),
            cameraDepth=0,
            localLights=spec.local_lights,
            lowAir=center - radius,
            highAir=center + radius,
            albedo=rgb(spec.albedo) ** 2.2,
            anisotropy=spec.anisotropy,
            extinction=spec.extinction,
        )

    def draw(self, eye, axes, projection, sun, stratum):
        from .particle_pass import depth_parameters

        self.target.use()
        self.c.enable_only(gl.BLEND)
        self.c.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
        self.depth.use(0)
        uniforms(
            self.program,
            eye=eye,
            **axes,
            solarSample=sun,
            stratum=stratum,
            zDecode=depth_parameters(projection, eye, axes["axisZ"]),
        )
        self.vao.render(vertices=3)
        self.c.blend_func = gl.ONE, gl.ONE


@dataclass(frozen=True)
class RasterDraw:
    """One draw path for camera depth, rain shelter and colour."""

    commands: gl.Buffer | None = None
    count: int = 0

    def __call__(self, program, name, vao):
        if self.commands is None:
            vao.render()
        elif name == "@world":
            program["useCopies"].value = True
            vao.render_indirect(self.commands, count=self.count)
        else:
            program["useCopies"].value = False
            vao.render()


class Renderer:
    def __init__(self, project, profile=Profile(), ctx=None, *, film_mask=None):
        self.p = project
        self.options = profile
        self.scene = project.scene
        self.own = ctx is None
        prints = []
        if project.scene.environment.impressions:
            from .impressions import bake

            prints = bake(project)
        self.layout = None
        self.instance_report = None
        if profile.instances:
            from .instances import plan

            layout = plan(project)
            self.instance_report = layout.stats
            if layout.stats["enabled"]:
                self.layout = layout
        # A portable prop can contain the very same surface as the built-in generator.
        project.compile()
        import_wear = any(m.import_wear is not None for m in project.nodes.values())
        inserts = any(
            np.any((m.v[:, 11] >= finishes.JOINERY) & (m.v[:, 11] <= finishes.LAST_INSERT))
            for m in project.meshes.values()
        )
        self.waves = project.wave_chop is not None
        self.wave_bound = 0.0
        if self.waves:
            from .lake import LONG, header, spectrum

            wave_table = header()
            self.wave_bound = project.wave_chop * float(spectrum()[:LONG, 3].sum())
        self.ctx = c = ctx or context()
        if self.layout:
            try:
                self.layout.check_limits(c.info)
            except ValueError:
                if self.own:
                    c.release()
                raise
        self.gpu = c.info["GL_RENDERER"]
        self.exposure_keys = {}
        self.grid = samples(profile.samples)
        self.items = []
        self.passes = {}
        self.vaos = {}
        self.medium_shadows = self.scene.environment.medium_shadows and any(
            e.kind in ("steam", "smoke") for e in self.scene.effects
        )
        channels = len(self.scene.environment.circuits)
        self.spectral = any(m.diffusion_mm for m in project.materials)
        weather = self.scene.environment.weather
        channels_in_sky = bool(weather and any(f.bolt for f in weather.flashes))

        haze = self.scene.environment.haze

        def atmosphere(fragment):
            if haze and haze.reflections:
                fragment = fragment.replace("\n", "\n#define REFLECT_AIR\n", 1)
            if channels_in_sky:
                return fragment.replace("\n", "\n#define LIGHTNING\n", 1)
            return fragment

        for name in ["sky", "surface", "depth", "combine", "film"]:
            vertex = shader(
                "surface.vert" if name in ("surface", "depth") else "quad.vert",
                channels=channels if name == "surface" else 0,
            )
            if self.layout and name in ("surface", "depth"):
                vertex = vertex.replace("\n", "\n#define STATIC_COPIES\n", 1)
            fragment = shader(
                name + ".frag",
                medium_shadows=self.medium_shadows and name == "surface",
                rain=bool(name == "surface" and self.scene.environment.rain),
            )
            if name in ("surface", "sky"):
                fragment = atmosphere(fragment)
            if self.waves and name in ("surface", "depth"):
                vertex = vertex.replace("\n", "\n" + wave_table, 1)
                if name == "surface":
                    fragment = fragment.replace("\n", "\n" + wave_table, 1)
            if name == "surface" and inserts:
                fragment = fragment.replace("\n", "\n#define INSERTS\n", 1)
            if name == "surface" and project.rig.cloths:
                fragment = fragment.replace("\n", "\n#define FABRIC\n", 1)
                if project.fabric_prints:
                    fragment = fragment.replace("\n", "\n#define FABRIC_PRINTS\n", 1)
            if name == "surface" and project.optical:
                fragment = fragment.replace("\n", "\n#define GLASS_SHADOWS\n", 1)
            if name == "surface" and import_wear:
                vertex = vertex.replace("\n", "\n#define IMPORT_WEAR\n", 1)
                fragment = fragment.replace("\n", "\n#define IMPORT_WEAR\n", 1)
            if name == "surface" and prints:
                vertex = vertex.replace("\n", "\n#define IMPRESSIONS\n", 1)
                fragment = fragment.replace("\n", "\n#define IMPRESSIONS\n", 1)
            if name == "surface" and self.spectral:
                fragment = fragment.replace("\n", "\n#define SPECTRAL_DIFFUSION\n", 1)
            if name == "surface" and any(m.translucency for m in project.materials):
                fragment = fragment.replace("\n", "\n#define TRANSLUCENCY\n", 1)
            if name == "surface" and any(m.varnish for m in project.materials):
                fragment = fragment.replace("\n", "\n#define GLTF_VARNISH\n", 1)
            if film_mask is not None and name in ("surface", "depth"):
                fragment = fragment.replace("\n", "\n#define FILM_SIGNALS\n", 1)
                if name == "depth":
                    vertex = vertex.replace("\n", "\n#define FILM_SIGNALS\n", 1)
            sh = c.program(vertex_shader=vertex, fragment_shader=fragment)
            self.items.append(sh)
            self.passes[name] = sh
            if name not in ("surface", "depth"):
                self.vaos[name] = c.vertex_array(sh, [])
                self.items.append(self.vaos[name])
        if project.rig.plates:
            sheet = c.program(vertex_shader=shader("plate.vert"), fragment_shader=shader("plate.frag"))
            self.items.append(sheet)
            self.passes["plate"] = sheet
        thick = any(spec.thickness_mm for spec, _ in project.rig.panes)
        if project.optical:
            program = c.program(
                vertex_shader=shader("optical.vert"), fragment_shader=atmosphere(shader("optical.frag"))
            )
            self.items.append(program)
            self.passes["optical"] = program
        if project.rig.panes:
            fragment = atmosphere(shader("pane.frag"))
            if thick:
                fragment = fragment.replace("\n", "\n#define GLASS_SLAB\n", 1)
            pane = c.program(vertex_shader=shader("pane.vert"), fragment_shader=fragment)
            self.passes["pane"] = pane
            self.vaos["pane"] = c.vertex_array(pane, [])
            self.items.extend([pane, self.vaos["pane"]])
        if self.scene.environment.runoff:
            water = c.program(
                vertex_shader=shader("water.vert"), fragment_shader=atmosphere(shader("water.frag"))
            )
            self.passes["water"] = water
            self.items.append(water)
        self.discharges = None
        if channels_in_sky:
            from .bolts import Discharges

            self.discharges = Discharges(self)
        self.transport = transport = Transport(project, c)
        if project.rig.plates:
            uniforms(sheet, **transport.illum, pixels=0, modelCount=len(transport.instances))
        uniforms(self.passes["depth"], hasMasks=transport.illum["hasMasks"])
        self.plate_draws = {}
        try:
            self.light_bake = transport.bake(profile.rays)
        except Paused:
            # __exit__ is not invoked when construction is interrupted.
            self.close()
            raise
        self.rim = None
        if self.waves:
            from .lake import contacts

            rim = contacts(project.draws["@world"])
            self.rim = c.buffer(rim) if len(rim) else c.buffer(reserve=32)
            self.items.append(self.rim)
            uniforms(self.passes["surface"], rimCount=len(rim))
        self.mesh = {}
        self.depth_mesh = {}
        self.deforming_buffers = {}
        self.future_skins = {}
        for key, (owner, mesh) in transport.meshes.items():
            shared = owner == "@world" and self.layout is not None
            attributes = []
            if shared:
                placement = c.buffer(self.layout.placements)
                self.commands = c.buffer(self.layout.commands())
                indices = c.buffer(np.arange(len(self.layout.placements), dtype=np.uint32))
                self.items.extend([placement, self.commands, indices])
                attributes.append((indices, "1u /i", "placementIndex"))
                placement.bind_to_storage_buffer(8)
                verts, faces, secondary = self.layout.arrays(project)
            else:
                verts, faces, secondary = mesh.v, mesh.f, mesh.auxiliary
            vbo = c.buffer(verts, dynamic=owner in transport.dynamic)
            if owner in transport.dynamic:
                self.deforming_buffers[owner] = vbo
            ibo = c.buffer(faces)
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
            if secondary is not None:
                aux = c.buffer(np.ascontiguousarray(secondary, dtype=np.float32))
                self.items.append(aux)
                aux_binding = (aux, "3f", "secondaryCoords")
            else:
                aux_binding = (vbo, "24x 3f 12x", "secondaryCoords")
            coords = (
                (vbo, "3f 3f 2f 12x 1f", "position", "normal", "coords", "material")
                if film_mask is not None
                else (vbo, "3f 12x 2f 12x 1f", "position", "coords", "material")
            )
            future = []
            if film_mask is not None:
                if owner in project.rig.deformers:
                    # Keep normals as scratch for the same skinning implementation.
                    vertices = np.zeros((len(verts), 6), dtype=np.float32)
                    next_vbo = c.buffer(vertices, dynamic=True)
                    self.future_skins[owner] = (vertices, next_vbo)
                    self.items.append(next_vbo)
                    future.append((next_vbo, "3f 12x", "nextPosition"))
                else:
                    future.append((vbo, "3f 36x", "nextPosition"))
            pre = c.vertex_array(
                self.passes["depth"],
                [coords, aux_binding, *attributes, *future],
                ibo,
                index_element_size=4,
            )
            if import_wear:
                from .glb_aging import stream_for_draw

                weathering = c.buffer(stream_for_draw(project, owner, self.layout if shared else None))
                self.items.append(weathering)
                attributes.append((weathering, "4f", "importWear"))
            self.depth_mesh[key] = pre
            self.items.extend([vbo, ibo, pre])
            for artifact in sorted({transport.bakes[n] for n, m in project.draws.items() if m.key == key}):
                raw = transport.lightmaps[artifact]
                if inserts:
                    from .irradiance_filter import resolve

                    raw = resolve(mesh, raw, profile.rays)
                lights = c.buffer(raw)
                if shared:
                    lights.bind_to_storage_buffer(9)
                vao = c.vertex_array(
                    self.passes["surface"],
                    [
                        (vbo, "3f 3f 2f 3f 1f", "position", "normal", "coords", "color", "material"),
                        (
                            lights,
                            " ".join(["4f"] * (1 + channels)),
                            "irradiance",
                            *(f"band{i}" for i in range(channels)),
                        ),
                        aux_binding,
                        *attributes,
                    ],
                    ibo,
                    index_element_size=4,
                )
                # Different surface meshes (e.g. UVs, poses or animation)
                # may share the same irradiance without sharing a VAO.
                self.mesh[key, artifact] = vao
                self.items.extend([lights, vao])
        self.maps = resources(project, c, profile.atlas)
        self.finish_map = None
        if import_wear or any(np.any(m.v[:, 11] >= finishes.START) for m in project.draws.values()):
            self.finish_map = wear_map(project, c)
            self.items.append(self.finish_map)
        self.items.extend(self.maps.values())
        for slot, (name, tex) in enumerate(self.maps.items(), 1):
            tex.use(slot)
            for sh in self.passes.values():
                if name in sh:
                    sh[name].value = slot
        env = self.scene.environment
        planet = env.planet
        if env.boot_trails:
            ends = np.zeros((4, 4), dtype="f4")
            wear = np.zeros((4, 3), dtype="f4")
            for i, trail in enumerate(env.boot_trails):
                ends[i] = (*trail.start, *trail.end)
                wear[i] = (trail.step_m, trail.strength, trail.level)
            sh = self.passes["surface"]
            sh["trailCount"].value = len(env.boot_trails)
            sh["trailEnds"].write(ends)
            sh["trailWear"].write(wear)
        for name in ["sky", "surface", "pane", "water", "optical"]:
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
            if haze and haze.reflections:
                center, radius = np.array(haze.center), np.array(haze.size) * 0.5
                uniforms(
                    self.passes[name],
                    lowAir=center - radius,
                    highAir=center + radius,
                    airTint=rgb(haze.albedo) ** 2.2,
                    extinction=haze.extinction,
                    anisotropy=haze.anisotropy,
                )
        self.raw = c.texture(profile.size, 4, dtype="f2")
        self.depth = (
            c.depth_texture(profile.size)
            if project.rig.fx or env.haze or thick or project.optical
            else c.depth_renderbuffer(profile.size)
        )
        self.pre = c.framebuffer(depth_attachment=self.depth)
        self.target = c.framebuffer([self.raw], self.depth)
        self.target.depth_mask = False
        self.diffusion = any(m.scatter > 0 for m in project.materials)
        self.diffusion_targets = []
        if self.diffusion:
            code = shader("diffuse.frag")
            if self.spectral:
                code = code.replace("\n", "\n#define SPECTRAL_DIFFUSION\n", 1)
            program = c.program(vertex_shader=shader("quad.vert"), fragment_shader=code)
            program["irradiance"].value = 0
            self.diffuser = program
            self.diffuse_vao = c.vertex_array(program, [])
            self.scatter = c.texture(profile.size, 4, dtype="f2")
            self.diffusion_targets.append(self.scatter)
            if self.spectral:
                from .diffusion import texture as profiles

                self.scatter_support = c.texture(profile.size, 4, dtype="f4")
                self.profiles = profiles(c, project.materials)
                self.items.extend([self.scatter_support, self.profiles])
                self.diffusion_targets.append(self.scatter_support)
                uniforms(program, hitSurface=20, kernels=21)
            self.clear_scatter = c.framebuffer(self.diffusion_targets)
            self.scattering = c.framebuffer([self.raw, *self.diffusion_targets], self.depth)
            self.scattering.depth_mask = False
            self.items.extend(
                [program, self.diffuse_vao, self.scatter, self.clear_scatter, self.scattering]
            )
        if self.plate_draws or project.rig.panes or env.runoff or project.optical:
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
            denoise=env.denoise,
            sampleCount=float(profile.samples),
            hdr=0,
            writePQ=profile.hdr,
        )
        uniforms(self.passes["combine"], hdr=0)
        self.draws = [
            (i, n, self.depth_mesh[m.key], self.mesh[m.key, transport.bakes[n]])
            for i, (n, m) in enumerate(self.p.draws.items())
            if n not in self.plate_draws
        ]
        self.indices = {n: i for i, n in enumerate(self.p.draws)}
        self.impressions = None
        if prints:
            from .impressions import Impressions

            self.impressions = Impressions(self, prints)
        self.draw_mesh = RasterDraw(self.commands, len(self.layout.runs)) if self.layout else RasterDraw()
        self.particles = None
        self.water = None
        if env.runoff:
            from .water_pass import WaterPass

            self.water = WaterPass(self)
        if project.rig.fx:
            from .particle_pass import ParticlePass

            self.particles = ParticlePass(self)
        self.rain = None
        if env.rain:
            from .rain import RainPass

            self.rain = RainPass(self)
        self.haze = None
        if env.haze:
            self.haze = HazePass(self)
        self.glass = None
        if thick or project.optical:
            from .glass import Glass

            self.glass = Glass(self)
        self.signals = None
        if film_mask is not None:
            from .film_channels import FilmChannels

            self.signals = FilmChannels(self, film_mask)
        c.blend_func = gl.ONE, gl.ONE
        c.depth_func = "<"

    def sample(self, t, shot, jitter, sun, lens, sample_id, *, exposure=None):
        c = self.ctx
        rig = self.p.rig
        env = self.scene.environment
        signals = self.signals
        if signals:
            signals.future(t, shot, jitter, lens)
        poses = rig.matrices(t)
        cam = rig.camera(t, self.options.portrait, shot, poses)
        w, h = self.options.size
        if self.deforming_buffers:
            self.transport.deform(t, self.deforming_buffers, exposure=exposure)
        levels = env.levels(t, exposure=exposure)
        if levels:
            gains = tuple(levels.values()) + (0.0,) * (4 - len(levels))
            for program in self.passes.values():
                uniforms(program, powerLevels=gains)
        radius = self.transport.update(poses, cam.eye, levels) - self.wave_bound
        if rig.panes:
            radius = pane_clearance(rig.panes, poses, cam.eye, radius)
        eye, projection, axes = optics(cam, w, h, jitter, lens, radius)
        elapsed = t / self.scene.fps
        weather_time = elapsed + env.rain.offset_s if env.rain else elapsed
        if env.weather:
            from .weather import state

            fields = state(env, elapsed)
            for name in ("surface", "depth", "sky", "pane", "water", "optical"):
                if name in self.passes:
                    uniforms(self.passes[name], **fields)
            if self.haze:
                uniforms(self.haze.program, **fields)
        else:
            uniforms(self.passes["surface"], fieldTime=weather_time)
            if self.waves:
                uniforms(self.passes["depth"], fieldTime=weather_time)
        if self.discharges:
            self.discharges.apply(weather_time, eye, 2.0 * math.tan(0.5 * math.radians(cam.fov)) / h)
        planet = env.planet
        lon = (planet.longitude + planet.drift_deg_sec * elapsed) / 360 if planet else 0.0
        # Resolve all opaque and alpha-tested coverage before tracing expensive
        # secondary rays. Vertex projection is invariant across both programs.
        if self.rain:
            self.rain.update(poses, elapsed)
        if signals:
            signals.visibility(self)
        prepass = signals.pre if signals else self.pre
        prepass.use()
        prepass.clear(0, 0, 0, 0, depth=1.0)
        c.enable_only(gl.DEPTH_TEST)
        c.depth_func = "<"
        depth = self.passes["depth"]
        uniforms(depth, viewProjection=projection)
        world = np.eye(4)
        for _, name, pre, _ in self.draws:
            if signals:
                signals.bind(name)
            uniforms(depth, model=poses[name] if name != "@world" else world)
            self.draw_mesh(depth, name, pre)
        self.target.use()
        c.enable_only(0)
        mip = math.log2(self.options.atlas * math.radians(cam.fov) / (h * math.tau))
        uniforms(self.passes["sky"], **axes, longitude=lon, skyMip=mip)
        self.vaos["sky"].render(vertices=3)
        if self.diffusion:
            self.clear_scatter.use()
            self.clear_scatter.clear(0, 0, 0, 0)
            self.scattering.use()
        if signals:
            signals.surface()
        c.enable_only(gl.DEPTH_TEST)
        sh = self.passes["surface"]
        if self.rim is not None:
            # Deformation and GI temporarily use slot 6 between shutter samples.
            self.rim.bind_to_storage_buffer(6)
        # Unit zero is reused by later passes. Keep unit 15 free for glTF cutouts.
        if self.finish_map is not None:
            self.finish_map.use(0)
        if self.impressions:
            self.impressions.apply(t, poses)
        if self.particles:
            self.particles.illuminate(t, halton(sample_id, 5))
        uniforms(
            sh,
            viewProjection=projection,
            eye=eye,
            time=elapsed,
            wetClock=weather_time,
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
            self.draw_mesh(sh, name, vao)
        gain = 2.0 ** (env.exposure + cam.ev) / self.options.samples
        if signals:
            signals.gather(gain=gain, first=sample_id == 1)
            self.target.use()
        if self.diffusion:
            self.target.use()
            c.enable_only(gl.BLEND)
            c.blend_func = gl.ONE, gl.ONE
            self.scatter.use(0)
            if self.spectral:
                self.scatter_support.use(20)
                self.profiles.use(21)
                uniforms(self.diffuser, **axes, viewProjection=projection)
            self.diffuser["angle"].value = math.pi * halton(sample_id, 2)
            self.diffuse_vao.render(vertices=3)
            if signals:
                signals.gather("diffusion")
        xi = ((sample_id - 0.5) / self.options.samples, halton(sample_id, 2))
        if self.water:
            self.water.draw(t, eye, projection, sun, xi, lon)
            if signals:
                signals.gather("runoff")
        if self.particles:
            self.particles.prepare(t, eye, axes, projection, sun, xi)
        if self.rain:
            # Integrate the footprint of a subpixel droplet over the aperture
            # analytically. Sampling one lens point per time slice produces a
            # dashed trail in front of the plane of focus.
            _, central, _ = optics(cam, w, h, (0, 0), (0, 0), radius)
            self.rain.draw(elapsed, cam, central)
            if signals:
                signals.gather("rain")
        if self.plate_draws or rig.panes or self.p.optical:
            # Depth-test against opaque objects. Draw non-intersecting transparent
            # layers from far to near, with premultiplied scene-linear radiance.
            layers = []
            if self.p.optical:
                layers.extend(self.glass.layers(poses, eye, cam.ahead, projection))
                uniforms(
                    self.passes["optical"], viewProjection=projection, eye=eye, stratum=xi, longitude=lon
                )
            if rig.panes:
                uniforms(self.passes["pane"], viewProjection=projection, eye=eye, stratum=xi, longitude=lon)
            for spec, m in visible_panes(rig.panes, poses, projection):
                layers.append((np.dot(m[:3, 3] - eye, cam.ahead), None, spec, m))
            for name in self.plate_draws:
                surface = self.transport.dynamic[name]
                if surface.visible:
                    m = poses[name]
                    center = m[:3, :3] @ surface.player.center + m[:3, 3]
                    layers.append((np.dot(center - eye, cam.ahead), name, surface.player.spec, m))
            last_glass = False
            for distance, name, spec, m in sorted(layers, key=lambda row: row[0], reverse=True):
                if self.particles:
                    self.particles.behind(distance)
                    if signals:
                        signals.gather("particles")
                if name == "@glass":
                    if not last_glass or self.particles:
                        self.glass.background(
                            self.plate_target, self.passes["optical"], projection, eye, axes["axisZ"]
                        )
                    last_glass = True
                    self.plate_target.use()
                    c.enable_only(gl.DEPTH_TEST)
                    c.depth_func = "<"
                    uniforms(self.passes["optical"], model=m)
                    spec.render()
                    if signals:
                        signals.gather("panes")
                    continue
                last_glass = False
                if name is None and self.glass:
                    self.glass.capture(self.plate_target, spec, projection, eye, axes["axisZ"])
                self.plate_target.use()
                c.enable_only(gl.DEPTH_TEST | gl.BLEND)
                c.depth_func = "<"
                c.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
                if name is None:
                    uniforms(
                        self.passes["pane"],
                        model=m,
                        corner=spec.corner,
                        beads=spec.beads,
                        seconds=weather_time,
                        reflectance=spec.reflectance,
                        extent=(spec.size[0] * 0.5, spec.size[1] * 0.5),
                        roughness=spec.roughness,
                        residue=spec.residue,
                        frost=spec.frost,
                        fracture=(None, "cracked", "shattered").index(spec.fracture),
                        impact=spec.impact or (0.38, 0.61),
                        wired=spec.wired or (0, 0),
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
                if signals:
                    signals.gather("panes" if name is None else "plates")
            c.blend_func = gl.ONE, gl.ONE
        if self.particles:
            self.particles.behind()
            if signals:
                signals.gather("particles")
        if self.haze:
            self.haze.draw(eye, axes, projection, sun, xi[0])
            if signals:
                signals.gather("haze")
        c.enable_only(gl.BLEND)
        self.sum.use()
        self.raw.use(0)
        uniforms(self.passes["combine"], gain=gain)
        self.vaos["combine"].render(vertices=3)

    def frame(self, frame, linear=False, *, receipt=None):
        shot = self.p.rig.shot(frame)
        a, b = self.p.rig.spans[shot]
        width, times = exposure_times(a, b, frame, self.options, self.grid)
        self.sum.use()
        self.sum.clear(0, 0, 0, 0)
        if self.signals:
            self.signals.start(frame, a, b, width)
        partial = exposure.for_frame(self, frame, shot, receipt)
        first = partial.load(self.ctx, self.accum) if partial else 0
        for i, (jitter, _, sun, lens) in enumerate(self.grid):
            if i < first:
                continue
            time = times[i]
            try:
                acquire("exposure", shot=shot, frame=frame, sample=i + 1, samples=len(self.grid))
            except Paused:
                if partial and i > first:
                    partial.update(self.ctx, self.accum, i, pausing=True)
                raise
            with gpu_work(self.ctx):
                self.sample(time, shot, jitter, sun, lens, i + 1, exposure=frame)
                if partial:
                    partial.update(self.ctx, self.accum, i + 1)
        w, h = self.options.size
        if linear:
            rgb = np.frombuffer(self.accum.read(), dtype=np.float32).reshape(h, w, 4)[::-1, :, :3].copy()
            if partial:
                if self.ctx.error != "GL_NO_ERROR":
                    raise RuntimeError(f"GPU frame {frame} failed during linear readback")
                if receipt is None:
                    partial.finish()
            return rgb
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
        image = Image.frombytes(
            "RGB", (w, h), self.final.read(components=3, alignment=1), "raw", "RGB", 0, -1
        )
        if partial:
            if self.ctx.error != "GL_NO_ERROR":
                raise RuntimeError(f"GPU frame {frame} failed during display readback")
            if receipt is None:
                partial.finish()
        return image

    def film_channels(self, frame):
        """Return linear RGB and simultaneous passes from the same exposure."""
        if self.signals is None:
            raise ValueError("open the renderer with a film_mask tuple")
        beauty = self.frame(frame, linear=True)
        if self.ctx.error != "GL_NO_ERROR":
            raise RuntimeError(f"GPU signals failed on frame {frame}")
        return self.signals.finish(beauty)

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
