"""Scene-linear particle layer with geometry clipping and premultiplied scatter."""

import moderngl as gl
import numpy as np

from .effects import STRIDE
from .light import shader, uniforms


def depth_parameters(view_projection, eye, ahead):
    """Recover projection A,B so forward camera depth is B / (2 * depth - 1 + A)."""
    row = view_projection[2]
    return -float(row[:3] @ ahead), float(row[:3] @ eye + row[3])


class ParticlePass:
    def __init__(self, renderer):
        self.fx = renderer.p.rig.fx
        self.ctx = c = renderer.ctx
        self.depth = renderer.depth
        self.depth.compare_func = ""
        self.depth.filter = (gl.NEAREST, gl.NEAREST)
        # No depth attachment on this target. Reading the depth of the active
        # draw framebuffer would create an undefined OpenGL feedback loop.
        self.target = c.framebuffer([renderer.raw])
        self.program = c.program(
            vertex_shader=shader("particles.vert"), fragment_shader=shader("particles.frag")
        )
        self.stream = c.buffer(reserve=self.fx.capacity * 4 * STRIDE, dynamic=True)
        self.vao = c.vertex_array(
            self.program, [(self.stream, "4f 4f 4f 4f /i", "sphere", "pigment", "turbulence", "behavior")]
        )
        renderer.items.extend([self.target, self.program, self.stream, self.vao])
        uniforms(
            self.program,
            **renderer.transport.illum,
            modelCount=len(renderer.transport.instances),
            opaqueDepth=0,
        )

    def prepare(self, t, eye, axes, projection, sun, stratum):
        ahead = axes["axisZ"]
        self.particles = self.fx.packet(t, eye, ahead)
        self.index = 0
        self.distances = -(self.particles[:, :3] - eye) @ ahead
        if not len(self.particles):
            return
        uniforms(
            self.program,
            eye=eye,
            **axes,
            zDecode=depth_parameters(projection, eye, ahead),
            solarSample=sun,
            stratum=stratum,
            pixelWidth=2 * np.linalg.norm(axes["axisY"]) / self.depth.height,
        )

    def behind(self, depth=-np.inf):
        """Draw complete parcels between successive translucent surfaces, then consume them."""
        end = int(np.searchsorted(self.distances, -depth, side="left"))
        if self.index >= end:
            return
        self.target.use()
        self.ctx.enable_only(gl.BLEND)
        self.ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
        self.depth.use(0)
        self.stream.write(self.particles[self.index : end])
        self.vao.render(vertices=6, instances=end - self.index)
        self.ctx.blend_func = gl.ONE, gl.ONE
        self.index = end
