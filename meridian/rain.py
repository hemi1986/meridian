"""Directional precipitation in world coordinates with a live shelter depth map."""

import math

import moderngl as gl
import numpy as np

from .light import shader, uniforms


def field(spec):
    """Orthographic view down the trajectory. A falling point keeps its UV.

    Overscan the ground footprint for wind, and look above the cloud volume
    too, so a low ceiling on the weather box doesn't make an attic leak.
    """
    center = np.asarray(spec.center)
    span = np.asarray(spec.size)
    slope = np.array(spec.wind) / spec.speed
    footprint = span[[0, 2]] + np.abs(slope) * span[1]
    low = center[1] - span[1] / 2
    high = center[1] + span[1] / 2 + 256.0
    projection = np.eye(4)
    projection[:3, :3] = [[1, slope[0], 0], [0, slope[1], 1], [0, -1, 0]]
    projection[:2, :3] *= (2 / footprint)[:, None]
    projection[2, 1] *= 2 / (high - low)
    projection[:2, 3] = -projection[:2, :3] @ center
    projection[2, 3] = (high + low) / (high - low)
    # Keep particles well distributed in a narrow alley as well as over a yard.
    size = tuple(max(64, round(spec.resolution * a / max(footprint))) for a in footprint)
    return projection, size, footprint


class ContactSpray:
    """Short, seekable emission history. One row per moving tyre and time bin.

    Only hub positions are required. The GPU distributes droplets within each
    bin and integrates them in world space, even after the vehicle stops.
    """

    hz = 120
    bins = 48
    drops = 47

    def __init__(self, rig, spec):
        self.rig = rig
        self.spec = spec
        self.offset = np.array([[*wheel.pos, 1] for wheel in spec.wakes])
        self.params = np.array(
            [[wheel.radius, wheel.width, wheel.gain * spec.wetness] for wheel in spec.wakes]
        )
        self.samples = {}
        self.capacity = self.bins * len(spec.wakes) * 12 * 4

    def contact(self, tick):
        if tick not in self.samples:
            frames = max(0, tick) * self.rig.scene.fps / self.hz
            pose = self.rig.matrices(frames)
            world = np.array([pose[w.attach][:3] for w in self.spec.wakes])
            p = np.einsum("wij,wj->wi", world, self.offset)
            p[:, 1] -= self.params[:, 0]
            self.samples[tick] = p
        return self.samples[tick]

    def tracks(self, poses, seconds):
        """Two swept contact intervals per tyre. The outer ridge collapses in half a second."""
        world = np.array([poses[w.attach][:3] for w in self.spec.wakes])
        here = np.einsum("wij,wj->wi", world, self.offset)
        here[:, 1] -= self.params[:, 0]

        # Sample at exact fractional shutter time at both ends. Snapping the
        # end of a displaced water stripe to a tick produces visible stutter.
        def then(age):
            tick = max(0.0, (seconds - age) * self.hz)
            n = math.floor(tick)
            return self.contact(n) + (self.contact(n + 1) - self.contact(n)) * (tick - n)

        # Do not let a scattering-free rain pass retain the entire film.
        self.samples = {k: v for k, v in self.samples.items() if abs(k - seconds * self.hz) <= self.hz}
        mid, far = then(0.154), then(0.53)
        a = np.vstack([here, mid])
        b = np.vstack([mid, far])
        strength = np.tile(np.minimum(1, self.params[:, 2]), 2)
        active = (np.sum((a[:, ::2] - b[:, ::2]) ** 2, axis=1) > 0.000016) & (strength > 0)
        ids = np.flatnonzero(active)
        ends = np.zeros((64, 4), "f")
        shape = np.zeros_like(ends)
        count = len(ids)
        if count:
            ends[:count, :2] = a[active, ::2]
            ends[:count, 2:] = b[active, ::2]
            shape[:count, 0] = a[active, 1]
            shape[:count, 1] = self.params[ids % len(here), 1] * 0.5
            shape[:count, 2] = strength[active] * np.where(ids < len(here), 1.0, 0.54)
            shape[:count, 3] = strength[active] * np.where(ids < len(here), 0.54, 0.0)
        return count, ends, shape

    def rows(self, seconds):
        last = math.floor(seconds * self.hz)
        first = max(0, last + 1 - self.bins)
        # Keep the cache local to this take. Scrubbing back cannot retain
        # emissions from a different shot or depend on the order of renders.
        self.samples = {k: v for k, v in self.samples.items() if first <= k <= last + 1}
        ticks = np.arange(first, last + 1)
        p = np.array([self.contact(t) for t in range(first, last + 2)])
        vel = (p[1:] - p[:-1]) * self.hz
        vel[:, :, 1] = 0
        speed = np.linalg.norm(vel, axis=-1)
        active = (speed > 0.13) & (self.params[None, :, 2] > 0)
        active &= (np.abs(p[:-1] - self.spec.center) <= np.multiply(self.spec.size, 0.5)).all(axis=2)
        i, j = np.nonzero(active)
        rows = np.empty((len(i), 12), dtype="f")
        rows[:, :3] = p[i, j]
        rows[:, 3] = seconds - ticks[i] / self.hz
        rows[:, 4:7] = vel[i, j]
        rows[:, 7] = speed[i, j]
        rows[:, 8:11] = self.params[j]
        if self.spec.end and self.spec.wetness:
            # The emissive weight belongs to the tyre at the moment of contact.
            film = np.array([self.spec.state(t / self.hz)[1] for t in ticks])
            rows[:, 10] *= film[i] / self.spec.wetness
        rows[:, 11] = (32 * ticks[i] + j) % (1 << 24)
        return rows


class RainPass:
    """Independent of frame order. No simulation history or screen-space overlay."""

    def __init__(self, r):
        c = self.ctx = r.ctx
        spec = r.scene.environment.rain
        self.spec = spec
        self.proj, size, footprint = field(spec)
        self.roof = c.depth_texture(size)
        self.roof.repeat_x = self.roof.repeat_y = False
        self.roof.compare_func = ""
        self.roof.filter = (gl.NEAREST, gl.NEAREST)
        self.map = c.framebuffer(depth_attachment=self.roof)
        self.program = c.program(vertex_shader=shader("rain.vert"), fragment_shader=shader("rain.frag"))
        self.vao = c.vertex_array(self.program, [])
        self.spray = None
        if spec.wakes and spec.wetness:
            self.spray = ContactSpray(r.p.rig, spec)
            self.rows = c.buffer(reserve=self.spray.capacity, dynamic=True)
            self.wakes = c.vertex_array(
                self.program, [(self.rows, "4f 4f 4f /i", "contactAge", "motionSpeed", "tyre")]
            )
            r.items.extend((self.rows, self.wakes))
            uniforms(self.program, contactHz=float(self.spray.hz))
        r.items.extend([self.roof, self.map, self.program, self.vao])
        self.draws = [(n, v) for _, n, v, _ in r.draws]
        self.draw_mesh = r.draw_mesh
        self.target = r.target
        self.surface = r.passes["surface"]
        self.depth = r.passes["depth"]
        self.panes = r.p.rig.panes
        if self.panes:
            self.glass = c.program(
                vertex_shader=shader("pane.vert"), fragment_shader=shader("shelter.frag")
            )
            uniforms(self.glass, viewProjection=self.proj)
            self.glass_vao = c.vertex_array(self.glass, [])
            r.items.extend([self.glass, self.glass_vao])
        self.animated = bool(r.deforming_buffers) or r.waves
        self.last = None
        self.unit = 14 if len(r.maps) < 14 else 16
        if self.unit >= c.info["GL_MAX_TEXTURE_IMAGE_UNITS"]:
            raise ValueError("rain with a mapped planet needs at least 17 fragment texture units")
        volume = np.prod(footprint) * spec.size[1]
        # Draw representatives of the largest reflecting drops, not every
        # millilitre of rainfall. Budget bounds vertex work for broad sets.
        self.count = max(1, min(320000, math.ceil(volume * spec.mm_per_hour * 0.23)))
        self.active = self.count
        uniforms(self.surface, fallRatio=1.0)
        exposure = r.options.shutter / (360 * r.scene.fps * r.options.samples)
        uniforms(
            self.program,
            **r.transport.illum,
            modelCount=len(r.transport.instances),
            dropSeed=r.scene.seed,
            rainSpan=footprint,
            screen=r.options.size,
            fallSpeed=spec.speed,
            wind=spec.wind,
            dropGain=spec.scattering,
            seconds=exposure,
        )
        for program in (r.passes["surface"], self.program):
            uniforms(
                program,
                shelter=self.unit,
                rainView=self.proj,
                volumeCenter=spec.center,
                volumeSize=spec.size,
                rainfall=spec.mm_per_hour,
                wetness=spec.wetness,
            )

    def update(self, poses, seconds):
        if self.spec.end:
            ratio, film = self.spec.state(seconds)
            self.active = round(self.count * ratio)
            # Do not slow down the existing rain or move each drop to a
            # different phase when thinning out its population.
            uniforms(self.surface, fallRatio=ratio, wetness=film)
        count = 0
        if self.spray:
            count, ends, shape = self.spray.tracks(poses, seconds)
            if count:
                self.surface["wheelPath"].write(ends)
                self.surface["wheelRidge"].write(shape)
        uniforms(self.surface, wheelCount=count)
        parts = [poses[n] if n != "@world" else np.eye(4) for n, _ in self.draws]
        for pane, local in self.panes:
            parts.append(poses[pane.attach] @ local if pane.attach else local)
        key = np.asarray(parts, dtype="f").tobytes()
        if self.animated or self.last != key:
            self.map.use()
            self.map.clear(depth=1.0)
            self.ctx.enable_only(gl.DEPTH_TEST)
            self.ctx.depth_func = "<"
            uniforms(self.depth, viewProjection=self.proj)
            for (name, v), matrix in zip(self.draws, parts):
                uniforms(self.depth, model=matrix)
                self.draw_mesh(self.depth, name, v)
            for (pane, _), matrix in zip(self.panes, parts[len(self.draws) :], strict=True):
                uniforms(
                    self.glass, model=matrix, extent=tuple(a * 0.5 for a in pane.size), corner=pane.corner
                )
                self.glass_vao.render(vertices=6)
            self.last = key
        self.roof.use(self.unit)

    def draw(self, t, camera, projection):
        if self.spec.scattering == 0:
            return
        self.target.use()
        c = self.ctx
        c.enable_only(gl.DEPTH_TEST | gl.BLEND)
        c.depth_func = "<"
        c.blend_func = gl.ONE, gl.ONE
        uniforms(
            self.program,
            viewProjection=projection,
            time=t + self.spec.offset_s,
            eye=camera.eye,
            spray=False,
            optics=(camera.aperture, 1.0 / camera.focus),
        )
        if self.active:
            self.vao.render(mode=gl.TRIANGLE_STRIP, vertices=4, instances=self.active)
        if self.spray:
            # Wheel contact follows the *local* pose history, not the cloud clock.
            data = self.spray.rows(t)
            if data.size:
                self.rows.write(data)
                uniforms(self.program, spray=True)
                self.wakes.render(mode=gl.TRIANGLES, vertices=self.spray.drops * 6, instances=len(data))
