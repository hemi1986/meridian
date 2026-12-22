"""Opt-in transmission of a parallel glass slab through earlier film passes."""

import moderngl as gl
import numpy as np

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
        self.program = renderer.passes["pane"]
        self.color = c.texture(renderer.options.size, 4, dtype="f2")
        self.z = c.depth_texture(renderer.options.size)
        self.z.compare_func = ""
        for t in (self.color, self.z):
            t.filter = (gl.NEAREST, gl.NEAREST)
            t.repeat_x = t.repeat_y = False
        self.copy = c.framebuffer([self.color], self.z)
        renderer.items.extend([self.color, self.z, self.copy])
        uniforms(self.program, underColor=17, underDepth=18)
        self.color.use(17)
        self.z.use(18)

    def capture(self, target, pane, projection, eye, ahead):
        uniforms(self.program, thickness=pane.thickness_mm * 0.001)
        if pane.thickness_mm:
            uniforms(
                self.program, absorption=pane.absorption_m, glassZ=depth_parameters(projection, eye, ahead)
            )
            # The input includes previously drawn panes and foreground props.
            # Never sample from the colour attachment currently being drawn.
            self.ctx.copy_framebuffer(self.copy, target)
            self.color.use(17)
            self.z.use(18)
