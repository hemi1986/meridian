"""Opt-in signals from the actual film shutter. Independent of proxy geometry or a post effect."""

from dataclasses import dataclass

import numpy as np

from .guides import subject
from .light import shader, uniforms

LIGHT = ("sky", "direct", "bounce", "reflection", "emission")
SIGNALS = (
    "depth.Z",
    "coverage.Y",
    "mask.Y",
    "normal.X",
    "normal.Y",
    "normal.Z",
    "motion.X",
    "motion.Y",
    "motion.valid",
    "motion.visible",
)


def layers(project):
    env = project.scene.environment
    active = dict(
        diffusion=any(m.scatter > 0 for m in project.materials),
        runoff=env.runoff,
        rain=env.rain,
        particles=project.rig.fx,
        panes=project.rig.panes,
        plates=project.rig.plates,
        haze=env.haze,
    )
    return LIGHT + tuple(name for name, enabled in active.items() if enabled)


def select(project, mask, children=True):
    ids = {o.id: i + 1 for i, o in enumerate(project.rig.order)}
    parents = {o.id: o.attach.partition(":")[0] for o in project.rig.order if o.attach}
    chosen = subject(ids, parents, mask, children)
    if chosen.keys() & project.rig.plates.keys():
        raise ValueError("the opaque matte excludes video plates, use their source alpha")
    return tuple(chosen)


def mask_texture(project, chosen):
    """The index refers to the expanded vertex stream, even on a compact occurrence."""
    project.compile()
    mesh = project.draws.get("@world")
    n = 0 if mesh is None else len(mesh.v)
    marks = np.zeros((max(1, (n + 1023) // 1024), 1024), np.uint8)
    base = 0
    for o in project.rig.order:
        if project.rig.static[o.id]:
            end = base + len(project.nodes[o.id].v)
            if o.id in chosen:
                marks.ravel()[base:end] = 255
            base = end
    if base != n:
        raise ValueError("static draw order disagrees with matte")
    return marks


@dataclass
class Signals:
    beauty: np.ndarray
    fields: dict
    peak_error: float


def unpack(beauty, array, names, samples):
    """Unpremultiply depth and motion only where supported, in top-down image order."""
    shape = beauty.shape[:2]
    if (
        beauty.shape != (*shape, 3)
        or array.shape != (len(names) + 2, *shape, 4)
        or not np.isfinite(array).all()
    ):
        raise ValueError("damaged film channels")
    if not np.isfinite(beauty).all() or samples < 1:
        raise ValueError("invalid film data")
    light = {k: src[:, :, :3] for k, src in zip(names, array[2:], strict=True)}
    # Different summation orders in the colour buffer and in the individual
    # components can give round-off differences. Never conceal a missing pass.
    summed = np.zeros_like(beauty)
    for rgb in light.values():
        summed += rgb
    delta = np.abs(beauty - summed)
    peak_error = float(np.max(delta))
    if (delta > 2e-5 * np.maximum(1.0, np.abs(beauty)) + 1e-4).any():
        raise ValueError(f"incomplete light sum, maximum absolute error {peak_error:g}")
    metric, selection = array[:2]
    coverage = array[2, :, :, 3]
    valid = metric[:, :, 3]
    visible = array[3, :, :, 3]
    if np.any((visible < 0) | (visible > valid)):
        raise ValueError("invalid forward visibility")
    matte = selection[:, :, 3]
    if ((valid < 0) | (matte < 0) | (coverage < valid) | (coverage < matte) | (coverage > samples)).any():
        raise ValueError("invalid shutter coverage")
    depth = metric[:, :, 0] / np.maximum(coverage, 1.0)
    velocity = metric[:, :, 1:3] / np.maximum(valid, 1.0)[:, :, None]
    normals = selection[:, :, :3]
    normals = normals / np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1e-9)
    parts = (
        depth,
        coverage / samples,
        matte / samples,
        *np.moveaxis(normals, 2, 0),
        *np.moveaxis(velocity, 2, 0),
        valid / samples,
        visible / samples,
    )
    fields = dict(zip(SIGNALS, parts, strict=True))
    for k, data in light.items():
        fields.update({k + "." + c: data[:, :, j] for j, c in enumerate("RGB")})
    return Signals(beauty, fields, peak_error)


class FilmChannels:
    """Attach extra targets only for an explicitly requested film-channel render."""

    def __init__(self, renderer, chosen):
        self.p = p = renderer.p
        self.options = options = renderer.options
        c = self.ctx = renderer.ctx
        self.names = layers(p)
        self.chosen = set(chosen)
        self.depth = renderer.passes["depth"]
        self.size = options.size
        self.samples = options.samples
        self.zero = np.eye(4)
        self.groups = tuple((d + 7) // 8 for d in self.size)

        def keep(item):
            renderer.items.append(item)
            return item

        self.metric = keep(c.texture(self.size, 4, dtype="f4"))
        self.normal = keep(c.texture(self.size, 4, dtype="f4"))
        self.pre = keep(c.framebuffer([self.metric, self.normal], renderer.depth))
        self.next_z = keep(c.texture(self.size, 1, dtype="f4"))
        self.lookahead = keep(c.framebuffer([self.next_z], keep(c.depth_renderbuffer(self.size))))
        self.skins = renderer.future_skins
        self.illum = [keep(c.texture(self.size, 4, dtype="f2")) for _ in range(3)]
        self.reset = keep(c.framebuffer(self.illum))
        other = renderer.diffusion_targets
        self.target = keep(c.framebuffer([renderer.raw, *self.illum, *other], renderer.depth))
        self.target.depth_mask = False
        self.prev = keep(c.texture(self.size, 4, dtype="f2"))
        self.total = keep(c.texture_array((*self.size, len(self.names) + 2), 4, dtype="f4"))
        self.comp = keep(c.compute_shader(shader("film_channels.comp")))
        mask = mask_texture(p, chosen)
        self.labels = keep(c.texture((mask.shape[1], mask.shape[0]), 1, mask.tobytes(), dtype="f1"))
        uniforms(self.depth, pickMask=16, filmSize=self.size)
        self.labels.use(16)
        self.bindings = (renderer.raw, *self.illum, self.metric, self.normal, self.prev, self.total)

    def start(self, frame, first, stop, width):
        from .render import exposure_center

        self.valid = frame + 1 < stop
        self.step = (
            exposure_center(first, stop, frame + 1, width) - exposure_center(first, stop, frame, width)
            if self.valid
            else 0
        )
        self.labels.use(16)
        for i, texture in enumerate(self.bindings):
            texture.bind_to_image(i, read=True, write=i >= 6)

    def future(self, t, shot, jitter, lens):
        from .render import optics

        other = t + self.step
        self.poses = self.p.rig.matrices(other)
        if self.valid:
            for name, (scratch, buffer) in self.skins.items():
                self.p.rig.deformers[name].vertices(other, scratch)
                buffer.write(scratch)
        cam = self.p.rig.camera(other, self.options.portrait, shot, self.poses)
        _, projection, _ = optics(cam, *self.size, jitter, lens)
        env = self.p.scene.environment
        offset = env.rain.offset_s if env.rain else 0
        uniforms(self.depth, nextProjection=projection, futureTime=other / self.p.scene.fps + offset)

    def bind(self, name):
        fixed = name == "@world"
        source = name.partition("#")[0]
        uniforms(
            self.depth,
            staticDraw=fixed,
            nextModel=self.zero if fixed else self.poses[name],
            selectedObject=source in self.chosen,
            validMotion=self.valid,
        )

    def visibility(self, renderer):
        """Draw future opaque depth only. Do not advance the beauty or its ray scene."""
        if self.valid:
            import moderngl as gl

            self.lookahead.use()
            self.lookahead.clear(0, 0, 0, 0, depth=1.0)
            self.ctx.enable_only(gl.DEPTH_TEST)
            self.ctx.depth_func = "<"
            # Temporarily point the sampler at the existing mask to prevent
            # any framebuffer feedback, even on a speculative texture fetch.
            uniforms(self.depth, futureOnly=True, futureInv=16)
            for _, name, pre, _ in renderer.draws:
                self.bind(name)
                uniforms(self.depth, model=self.zero)
                renderer.draw_mesh(self.depth, name, pre)
        self.next_z.use(19)
        uniforms(self.depth, futureOnly=False, futureInv=19)

    def surface(self):
        self.reset.use()
        self.reset.clear(0, 0, 0, 0)
        self.target.use()

    def gather(self, part=None, *, gain=None, first=False):
        if part is None:
            self.comp["gain"].value = gain
        uniforms(self.comp, target=self.names.index(part) + 2 if part is not None else 0, first=first)
        self.ctx.memory_barrier()
        self.comp.run(*self.groups)
        self.ctx.memory_barrier()

    def finish(self, beauty):
        w, h = self.size
        data = np.frombuffer(self.total.read(), np.float32).reshape(len(self.names) + 2, h, w, 4)[:, ::-1]
        return unpack(beauty, data, self.names, self.samples)
