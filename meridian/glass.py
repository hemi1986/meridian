"""Planar slabs and dielectric meshes share a scene-linear background buffer."""

import moderngl as gl
import numpy as np

from .generators import finishes
from .light import uniforms
from .particle_pass import depth_parameters


def response(pane, cosine):
    """Independent double precision check of Snell, absorption and all incoherent returns."""
    if not pane.thickness_mm or not 0 < cosine <= 1:
        raise ValueError("use a positive thickness and incident cosine")
    r = np.sqrt(pane.reflectance)
    eta = (1 - r) / (1 + r)
    inside = np.sqrt(1 - eta**2 * (1 - cosine**2))
    distance = pane.thickness_mm * 0.001 / inside
    offset = pane.thickness_mm * 0.001 * np.sqrt(1 - cosine**2) * (1 - eta * cosine / inside)
    a = np.exp(-np.asarray(pane.absorption_m) * distance)
    r_s = ((eta * cosine - inside) / (eta * cosine + inside)) ** 2
    r_p = ((cosine - eta * inside) / (cosine + eta * inside)) ** 2
    through = np.zeros(3)
    reflected = np.zeros(3)
    for f in (r_s, r_p):
        t = a * (1 - f) ** 2 / np.maximum(1e-15, 1 - (a * f) ** 2)
        through += 0.5 * t
        reflected += 0.5 * f * (1 + t * a)
    return dict(transmission=through, reflectance=reflected, distance_m=distance, lateral_m=offset)


class Glass:
    def __init__(self, renderer):
        self.ctx = c = renderer.ctx
        self.program = renderer.passes.get("pane")
        self.meshes = {}
        if "optical" in renderer.passes:
            self.prepare(renderer)
        self.color = c.texture(renderer.options.size, 4, dtype="f2")
        self.z = c.depth_texture(renderer.options.size)
        self.z.compare_func = ""
        for t in (self.color, self.z):
            t.filter = (gl.NEAREST, gl.NEAREST)
            t.repeat_x = t.repeat_y = False
        self.copy = c.framebuffer([self.color], self.z)
        renderer.items.extend([self.color, self.z, self.copy])
        for key in ("pane", "optical"):
            if key in renderer.passes:
                uniforms(renderer.passes[key], underColor=17, underDepth=18)
        self.color.use(17)
        self.z.use(18)

    def prepare(self, renderer):
        # Source from object-space nodes even for merged scenery. The scene
        # BVH already contains the matching interfaces in world coordinates.
        assets = {}
        for name, mesh in renderer.p.nodes.items():
            if mesh.key not in assets:
                kinds = mesh.v[mesh.f[:, 0], 11]
                selected = (kinds == finishes.OPTICAL_GLASS) | (kinds == finishes.MENISCUS)
                assets[mesh.key] = None
                if selected.any():
                    used, indices = np.unique(mesh.f[selected].ravel(), return_inverse=True)
                    verts = mesh.v[used]
                    pos = verts[:, :3]
                    lo, hi = pos.min(0), pos.max(0)
                    vbo = self.ctx.buffer(verts)
                    ibo = self.ctx.buffer(indices.astype(np.uint32))
                    vao = self.ctx.vertex_array(
                        renderer.passes["optical"],
                        [(vbo, "3f 3f 2f 3f 1f", "position", "normal", "coords", "color", "material")],
                        ibo,
                    )
                    renderer.items.extend([vbo, ibo, vao])
                    assets[mesh.key] = (vao, (lo + hi) * 0.5, (hi - lo) * 0.5)
            if assets[mesh.key]:
                self.meshes[name] = assets[mesh.key]

    def layers(self, poses, eye, ahead, projection):
        planes = np.vstack((projection[:3], -projection[:3])) + projection[3]
        for name, (vao, center, extent) in self.meshes.items():
            m = poses[name]
            local = planes @ m
            if np.any(local[:, :3] @ center + local[:, 3] + np.abs(local[:, :3]) @ extent < 0):
                continue
            origin = m[:3, :3] @ center + m[:3, 3]
            yield (np.dot(origin - eye, ahead), "@glass", vao, m)

    def background(self, target, program, projection, eye, ahead):
        uniforms(program, glassZ=depth_parameters(projection, eye, ahead))
        self.ctx.copy_framebuffer(self.copy, target)
        self.color.use(17)
        self.z.use(18)

    def capture(self, target, pane, projection, eye, ahead):
        uniforms(self.program, thickness=pane.thickness_mm * 0.001)
        if pane.thickness_mm:
            uniforms(self.program, absorption=pane.absorption_m)
            self.background(target, self.program, projection, eye, ahead)
