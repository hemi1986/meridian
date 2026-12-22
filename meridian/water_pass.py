"""Interpolate full hydraulic states before each shutter sample."""

import math

import moderngl as gl
import numpy as np

from .geo import quads
from .light import uniforms
from .runoff import Runoff


class WaterPass:
    def __init__(self, renderer):
        c = renderer.ctx
        self.shader = renderer.passes["water"]
        self.flow = f = Runoff.from_rig(renderer.p.rig)
        self.field = c.texture((f.nx, 2 * f.ny), 4, dtype="f4")
        self.field.filter = (gl.NEAREST, gl.NEAREST)
        renderer.items.append(self.field)
        self.last = -1
        self.fps = renderer.scene.fps
        self.ctx = c
        self.target = renderer.plate_target
        uniforms(
            renderer.passes["surface"],
            wetPatch=(*f.source[[0, 2]], f.spec.width, f.span),
            wetAxis=f.course,
            wetFloor=f.drain[1],
        )
        self.meshes = []
        # One film, one jet and a small set of instanced ballistic droplets.
        rows = f.ny + (10 if f.spec.fall_m else 0)
        for w, h in ((f.nx, rows), (15, 77), (9, 6), (49, 9)):
            index = c.buffer(quads(w, h))
            vao = c.vertex_array(self.shader, [], index)
            self.meshes.append(vao)
            renderer.items.extend([index, vao])
        uniforms(
            self.shader,
            waterGrid=0,
            source=f.source,
            bottom=f.drain[1],
            downhill=f.axis,
            originUV=f.start,
            pitch=f.dx,
            speed=f.velocity,
            flight=f.flight,
            flow=f.rate,
            duration=f.spec.duration_s,
            fall=f.spec.fall_m,
        )

    def draw(self, t, eye, projection, sun, xi, longitude):
        f = self.flow
        age = t / self.fps - f.spec.start_s
        if age <= 0:
            return
        tick = f.time(t / self.fps)
        step = math.floor(tick)
        if self.last != step:
            if self.last + 1 == step and self.last >= 0:
                a = self.next
            else:
                f.seek(step)
                a = f.surface()
            f.seek(step + 1)
            self.next = f.surface()
            self.field.write(np.concatenate([a, self.next]))
            self.last = step
        self.field.use(0)
        self.target.use()
        self.ctx.enable_only(gl.DEPTH_TEST | gl.BLEND)
        self.ctx.depth_func = "<"
        self.ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
        uniforms(
            self.shader,
            viewProjection=projection,
            eye=eye,
            age=age,
            phase=tick - step,
            solarSample=sun,
            stratum=xi,
            longitude=longitude,
        )
        for part, vao in enumerate(self.meshes):
            if part and age > f.spec.duration_s + f.flight + 0.38:
                break
            self.shader["part"].value = part
            vao.render(instances=114 if part == 2 else 1)
        self.ctx.blend_func = gl.ONE, gl.ONE
