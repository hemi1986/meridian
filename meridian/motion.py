"""Seekable kinematics. No clock, delta integration, previous camera or simulation cache."""

from dataclasses import dataclass
from math import pi, radians, tan

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

from .catalog import recipe
from .geo import RX, RY, RZ, O, Y, Z, unit
from .spec import Axle, Dock, Oscillate, PathMotion, Roll, Spin


def rigid(pos=O, rotation=None):
    out = np.eye(4)
    if rotation is not None:
        out[:3, :3] = rotation
    out[:3, 3] = pos
    return out


def pose(obj):
    a, b, c = np.radians(obj.rot)
    return rigid(obj.pos, RZ(c) @ RY(b) @ RX(a))


def apply(matrix, p):
    return matrix[:3, :3] @ p + matrix[:3, 3]


def ramp(t):
    x = min(1.0, max(0.0, t))
    return x * x * (3 - 2 * x)


@dataclass
class Sample:
    shot: str
    frame: float
    eye: np.ndarray
    aim: np.ndarray
    right: np.ndarray
    up: np.ndarray
    ahead: np.ndarray
    fov: float
    ev: float
    aperture: float
    focus: float
    sensor_aspect: float | None = None

    def project(self, pt, aspect):
        offset = pt - self.eye
        z = self.ahead @ offset
        aspect = self.sensor_aspect or aspect
        spread = tan(radians(self.fov) * 0.5) * max(z, 0.001)
        return (
            0.5 + 0.5 * (offset @ self.right) / (spread * aspect),
            0.5 - 0.5 * (offset @ self.up) / spread,
            z,
        )


class BehindLens(ValueError):
    """This candidate cannot focus on its subject from the selected position."""


def focus_distance(focus, t, frames, eye, ahead, distance, points=None):
    def depth(key):
        if not key:
            return distance
        point = points[key] if points and key in points else frames[key][:3, 3]
        z = float((point - eye) @ ahead)
        if z <= 0.01:
            raise BehindLens(f"{key} focus plane behind or too close to the camera")
        return z

    if focus.window:
        w = focus.window
        blend = ramp((t - w.start) / (w.end - w.start))
    else:
        blend = ramp(t) if focus.source else 1.0
    if blend == 1:
        return depth(focus.target)
    if blend == 0:
        return depth(focus.source)
    # A thin lens varies circle of confusion linearly with reciprocal distance.
    return 1.0 / ((1.0 - blend) / depth(focus.source) + blend / depth(focus.target))


def compose_axes(rows, point, aspect, fov):
    """Rotate the central ray to the assigned sensor position by the shortest arc.

    The third column of Q must be the negative of the requested unit ray.
    Q has no additional twist about the subject. Its denominator is at
    least one because the target lies in front of this pinhole camera.
    """
    u, v = point
    extent = tan(radians(fov) * 0.5)
    x, y, z = unit(np.array([(2 * u - 1) * extent * aspect, (1 - 2 * v) * extent, 1.0]))
    d = 1 + z
    q = np.array([[1 - x * x / d, -x * y / d, -x], [-x * y / d, 1 - y * y / d, -y], [x, y, z]])
    return q @ rows


class Lens:
    def __init__(self, camera, rig=None, shot=None, *, portrait=False):
        self.data = camera
        self.aspect = 9 / 16 if portrait else 16 / 9
        self.mount = self.look = None
        self.focus_points = {}
        if camera.fixed_mount is not None:
            # Apply the original basis *after* sampling the spline, even at
            # fractional shutter times. Transforming keys first changes rounding.
            fixed = camera.fixed_mount
            self.mount = self.look = np.array([*fixed.rows, (0, 0, 0, 1)], dtype=np.float64)
            self.focus_points = {k: np.array(v) for k, v in fixed.focus_points.items()}
        elif camera.lock_eye_at is not None:
            if rig is None or shot is None:
                raise ValueError("a locked base needs a rig and a shot")
            start, stop = rig.spans[shot]
            frame = start + (stop - start - 1) * camera.lock_eye_at
            self.mount = rig.matrices(frame)[camera.eye_on]
        self.curve = CubicSpline(
            [k.t for k in camera.keys],
            [[*k.eye, *k.aim, k.fov, k.roll, k.ev, k.focus_m or 0] for k in camera.keys],
            bc_type="natural",
        )

    def screen_position(self, t, screen):
        if w := self.data.window:
            t = (t - w.start) / (w.end - w.start)
        return screen.position(ramp(t))

    def sample(self, t, shot, frame, frames):
        phase = t
        if self.data.window:
            w = self.data.window
            t = ramp((t - w.start) / (w.end - w.start))
        p = self.curve(max(0.0, min(t, 1.0)))
        mount = self.mount if self.mount is not None else frames.get(self.data.eye_on)
        eye = apply(mount, p[:3]) if mount is not None else p[:3]
        look = self.look
        if look is None and self.data.aim_on:
            look = frames[self.data.aim_on]
        aim = apply(look, p[3:6]) if look is not None else p[3:6]
        d = aim - eye
        if np.linalg.norm(d) < 0.01:
            raise BehindLens(f"{shot} camera aim coincides with eye at {frame}")
        if not 3 < p[6] < 125:
            raise ValueError(f"{shot} lens spline out of bounds at {frame}")
        ahead = unit(d)
        # World vertical except for a lock-off looking straight down or up.
        right = unit(np.cross(ahead, Y if abs(ahead[1]) < 0.99999 else -Z))
        up = np.cross(right, ahead)
        rows = RZ(-radians(p[7])) @ np.array([right, up, -ahead])
        sharp = float(p[9]) if p[9] > 0.01 else float(np.linalg.norm(d))
        if self.data.screen:
            point = self.screen_position(phase, self.data.screen)
            if point != (0.5, 0.5):
                rows = compose_axes(rows, point, self.aspect, p[6])
                ahead = -rows[2]
                if p[9] <= 0.01:
                    sharp = float(d @ ahead)
                    if sharp <= 0.01:
                        raise BehindLens(f"{shot} off-axis subject too close at {frame}")
        if self.data.focus:
            sharp = focus_distance(self.data.focus, phase, frames, eye, ahead, sharp, self.focus_points)
        return Sample(
            shot,
            float(frame),
            eye,
            aim,
            rows[0],
            rows[1],
            ahead,
            float(p[6]),
            float(p[8]),
            self.data.iris_mm * 0.0005,
            sharp,
            self.aspect if self.data.screen else None,
        )


HOOK_OPEN = 1.90
HOOK_CLOSED = 1.58


class Approach:
    def __init__(self, m):
        self.m = m
        # Monotone cubic prevents crossing the docking plane between integer frames.
        self.distance = PchipInterpolator(
            [m.start, m.align, m.final, m.contact, m.locked], [m.from_m, m.align_m, m.final_m, 0, 0]
        )

    def state(self, t):
        m = self.m
        gap = float(self.distance(max(m.start, min(m.contact, t)))) if t < m.contact else 0.0
        s = ramp((t - m.contact) / (m.locked - m.contact))
        phase = (
            "HOLD"
            if t < m.start
            else "APPROACH"
            if t < m.align
            else "ALIGN"
            if t < m.final
            else "FINAL"
            if t < m.contact
            else "CONTACT"
            if t == m.contact
            else "CAPTURE"
            if t < m.locked
            else "LOCKED"
        )
        return dict(phase=phase, gap_m=max(0.0, gap), capture=s)

    def at(self, t):
        state = self.state(t)
        m = self.m
        f = 1 - ramp((t - m.start) / (m.final - m.start))
        a, b, c = np.radians(m.attitude) * f
        x, y = np.array(m.lateral) * f
        return rigid([x, y, state["gap_m"]], RZ(c) @ RY(b) @ RX(a))


class TimedPath:
    """Closed-form curves per segment, evaluated at fractional shutter time."""

    def __init__(self, keys):
        self.x = np.array([k.frame for k in keys])
        self.poses = np.array([[*k.pos, *k.rot] for k in keys])
        self.shapes = [k.curve for k in keys]
        self.arcs = [np.asarray(k.arc) if k.arc is not None else None for k in keys]
        self.default = PchipInterpolator(self.x, self.poses)

    def __call__(self, t):
        i = min(len(self.x) - 1, max(1, int(self.x.searchsorted(t))))
        shape = self.shapes[i]
        if shape == "pchip":
            return self.default(t)
        a = self.x[i - 1]
        f = (t - a) / (self.x[i] - a)
        if shape == "brake":
            f = f * (2 - f)
        elif shape == "launch":
            f *= f
        elif shape == "ease":
            f = ramp(f)
        result = self.poses[i - 1] * (1.0 - f) + self.poses[i] * f
        if self.arcs[i] is not None:
            result[:3] += (4 * f * (1 - f)) * self.arcs[i]
        return result


def joint(drive, t, fps):
    if isinstance(drive, Approach):
        return drive.at(t)
    if isinstance(drive, Oscillate):
        a = 2 * pi * drive.hz * t / fps + radians(drive.phase)
        b = (np.sin(a) + drive.harmonic * np.sin(2.7 * a)) / (1 + drive.harmonic)
        return rigid(O, dict(x=RX, y=RY, z=RZ)[drive.axis](radians(drive.amplitude) * b))
    if isinstance(drive, Spin):
        return rigid(O, dict(x=RX, y=RY, z=RZ)[drive.axis](radians(drive.degrees_sec * t / fps)))
    if isinstance(drive, (PchipInterpolator, TimedPath)):
        p = drive(min(max(t, drive.x[0]), drive.x[-1]))
        a, b, c = np.radians(p[3:])
        return rigid(p[:3], RZ(c) @ RY(b) @ RX(a))
    return np.eye(4)


def forward(path):
    return not any(any((*k.pos[:2], *k.rot)) or (k.arc and any(k.arc[:2])) for k in path.keys)


class Rig:
    def __init__(self, scene, models=None, *, cache=None):
        self.scene = scene
        self.actors = {}
        self.crowds = {}
        self.cloths = {}
        self.plates = {}
        self.ids = {o.id: o for o in scene.objects}
        self.order = []
        self.params = {}
        self.base = {}
        self.anchors = {}
        self.drives = {}
        self.berths = {}
        self.static = {}
        visited = set()

        def visit(o):
            if o.id in self.base:
                return
            if o.id in visited:
                raise ValueError(f"cyclic mount at {o.id}")
            visited.add(o.id)
            parent = None
            if o.attach:
                parent = o.attach.split(":")[0]
                if parent not in self.ids:
                    raise ValueError(f"{o.id} missing parent {parent}")
                visit(self.ids[parent])
                if ":" in o.attach and o.attach not in self.anchors[parent]:
                    raise ValueError(f"unknown mount {o.attach}")
            item = recipe(o.asset)
            config = item.schema.model_validate(o.params)
            if o.asset == "kit.type@1" and config.font:
                ref = scene.references.get(config.font)
                if not ref or ref.role != "font" or not models or config.font not in models:
                    raise ValueError(f"{o.id}: expected a registered font")
            self.params[o.id] = config.model_dump()
            self.anchors[o.id] = {o.id + ":" + k: pose(p) for k, p in item.anchors(config).items()}
            self.order.append(o)
            self.base[o.id] = pose(o)
            if item.family == "prop":
                from .forge import Prop

                if not models or not isinstance(models.get(config.source), Prop):
                    raise ValueError(f"{o.id}: expected a registered .mprop reference")
                sockets = models[config.source].info.anchors
                self.anchors[o.id] = {o.id + ":" + key: pose(a) for key, a in sockets.items()}
            if item.family in ("glb", "actor", "plate"):
                from .glb import Model
                from .plate import Plate, Playback

                expected = Plate if item.family == "plate" else Model
                if not models or not isinstance(models.get(config.source), expected):
                    raise ValueError(f"{o.id}: expected a registered {expected.__name__} reference")
            if item.family == "plate":
                self.plates[o.id] = Playback(models[config.source], config, scene.fps)
            elif item.family == "actor":
                from .skin import Player

                if not models or config.source not in models or models[config.source].skin is None:
                    raise ValueError(f"{o.id}: expected GLB skin or morph targets")
                if config.performance is not None and o.motion:
                    raise ValueError(
                        f"{o.id}: use performance speed or advances instead of a second motion"
                    )
                if any(c.stride_m is not None for c in config.cues) and (
                    not isinstance(o.motion, PathMotion) or not forward(o.motion)
                ):
                    raise ValueError(f"{o.id}: stride_m needs a path along local Z only")
            elif item.family == "glb" and models and config.source in models and models[config.source].skin:
                raise ValueError(f"{o.id}: use library.actor@1 for skins or morphs")
            self.static[o.id] = (
                item.family not in ("actor", "plate", "cloth", "crowd")
                and o.motion is None
                and (not parent or self.static[parent])
            )
            if isinstance(o.motion, Dock):
                if (
                    item.family != "ship"
                    or not parent
                    or o.attach != parent + ":face"
                    or recipe(self.ids[parent].asset).family != "dock"
                ):
                    raise ValueError(f"{o.id} needs a ship mounted at an active port:face")
                if any((*o.pos, *o.rot)):
                    raise ValueError(f"{o.id} nose must meet port at zero local pose")
                if parent in self.berths:
                    raise ValueError(f"two ships occupy {parent}")
                self.drives[o.id] = self.berths[parent] = Approach(o.motion)
            elif isinstance(o.motion, Roll):
                if item.family != "reel":
                    raise ValueError(f"{o.id} requires a reel for roll")
                if parent and recipe(self.ids[parent].asset).family == "transport":
                    slot = o.attach.partition(":")[2]
                    if (
                        slot not in ("left", "right")
                        or abs(config.pack - self.params[parent][slot]) > 1.0e-6
                    ):
                        raise ValueError(f"{o.id} pack radius must match {o.attach}")
                self.drives[o.id] = Spin(
                    type="spin", axis="z", degrees_sec=np.degrees(o.motion.speed_m_s / config.pack)
                )
            elif isinstance(o.motion, Axle):
                if not parent or not isinstance(self.ids[parent].motion, PathMotion):
                    raise ValueError(f"{o.id}: an axle requires a parent with path motion")
                mount = self.anchors[parent].get(o.attach, np.eye(4)) @ self.base[o.id]
                if not np.allclose(mount[:3, :3], np.eye(3)) or not forward(self.ids[parent].motion):
                    raise ValueError(f"{o.id}: align axle with parent axes and move parent along Z only")
                self.drives[o.id] = o.motion
            elif isinstance(o.motion, PathMotion) and any(k.curve != "pchip" for k in o.motion.keys):
                self.drives[o.id] = TimedPath(o.motion.keys)
            elif isinstance(o.motion, PathMotion):
                self.drives[o.id] = PchipInterpolator(
                    [k.frame for k in o.motion.keys], [[*k.pos, *k.rot] for k in o.motion.keys]
                )
            else:
                self.drives[o.id] = o.motion
            if item.family == "actor":
                self.actors[o.id] = Player(
                    models[config.source].skin, config, scene.fps, drive=self.drives[o.id]
                )
            elif item.family == "crowd":
                from .crowd import Player as CompanyPlayer
                from .io import digest

                if o.motion:
                    raise ValueError(f"{o.id}: use crowd speed_m_s or advances for ground contact")
                seed = o.seed if o.seed is not None else int(digest(scene.seed, o.id)[:8], 16)
                self.crowds[o.id] = CompanyPlayer(config, seed, scene.fps)
            elif item.family == "cloth":
                from .cloth import Cloth

                if config.print:
                    ref = scene.references.get(config.print)
                    if not ref or ref.role != "print":
                        raise ValueError(f"{o.id}: register the fabric graphic with --role print")
                self.cloths[o.id] = Cloth(self, o, config, cache)

        for o in scene.objects:
            visit(o)
        self.deformers = {**self.actors, **self.cloths, **self.crowds}
        for name, player in self.actors.items():
            if player.performer and (reach := player.spec.performance.reach):
                player.performer.target_at = self.grip_track(name, reach.target)
        self.lenses = {}
        self.spans = {}
        anchors = set(self.ids).union(*(a.keys() for a in self.anchors.values()))
        leak = scene.environment.runoff
        if leak and (leak.source not in anchors or not self.static[leak.source.partition(":")[0]]):
            raise ValueError(f"{leak.source}: runoff requires a fixed outlet or anchor")
        self.panes = []
        for obj in self.order:
            item = recipe(obj.asset)
            if item.glazing:
                for pane in item.glazing(item.schema.model_validate(obj.params), obj.id):
                    self.panes.append((pane, pose(pane)))
                    if len(self.panes) > 512:
                        raise ValueError("use at most 512 built-in glass panes per set")
        for pane in scene.environment.panes:
            if pane.attach and pane.attach not in anchors:
                raise ValueError(f"unknown pane mount {pane.attach}")
            self.panes.append((pane, pose(pane)))
        for panel in scene.environment.panels:
            if panel.attach and panel.attach not in anchors:
                raise ValueError(f"unknown panel mount {panel.attach}")
        if rain := scene.environment.rain:
            for wheel in rain.wakes:
                if wheel.attach not in anchors:
                    raise ValueError(f"unknown spray mount {wheel.attach}")
        self.shoes = [
            (o.id, j, f"{o.id}#latch-{j}")
            for o in self.order
            if recipe(o.asset).family == "dock"
            for j in range(8)
        ]
        start = 0
        for s in scene.shots:
            self.spans[s.id] = (start, start + s.frames)
            for portrait, cam in [(False, s.camera), (True, s.portrait)]:
                if cam is None:
                    continue
                references = [cam.eye_on, cam.aim_on, s.subject]
                if cam.focus:
                    references.extend((cam.focus.source, cam.focus.target))
                for a in references:
                    if a and a not in anchors:
                        raise ValueError(f"{s.id} unknown camera reference {a}")
                self.lenses[s.id, portrait] = Lens(cam, self, s.id, portrait=portrait)
            start += s.frames
        self.fx = None
        if scene.effects:
            from .effects import Particles

            self.fx = Particles(self, anchors)

    def grip_track(self, name, target):
        """A single rigid prop timeline can drive two hands without a dependency cycle."""
        key, sep, _ = target.partition(":")
        if key not in self.base or (sep and target not in self.anchors[key]):
            raise ValueError(f"{name}: unknown grip target {target}")
        if key in self.deformers or self.ids[name].attach or self.ids[key].attach:
            raise ValueError(f"{name}: use an unparented actor and independent rigid grip target")
        local = np.linalg.solve(self.base[name], self.base[key])
        mount = self.anchors[key].get(target, np.eye(4))
        drive = self.drives[key]
        return lambda t: local @ joint(drive, t, self.scene.fps) @ mount

    def matrices(self, t):
        m = {}
        distance = {}
        for o in self.order:
            drive = self.drives[o.id]
            if isinstance(drive, Axle):
                motion = rigid(O, RX(distance[o.attach.partition(":")[0]] / drive.radius))
            else:
                motion = joint(drive, t, self.scene.fps)
                if isinstance(o.motion, PathMotion):
                    distance[o.id] = motion[2, 3]
            tr = self.base[o.id] @ motion
            if o.attach:
                tr = m[o.attach] @ tr
            m[o.id] = tr
            if o.id in self.actors:
                for key, local in self.actors[o.id].sample(t)[1].items():
                    m[o.id + ":" + key] = tr @ local
            else:
                for key, local in self.anchors[o.id].items():
                    m[key] = tr @ local
        for name, j, part in self.shoes:
            amt = self.berths[name].state(t)["capture"] if name in self.berths else 0.0
            m[part] = (
                m[name]
                @ rigid(O, RZ(j * pi / 4))
                @ rigid(Y * (HOOK_OPEN + (HOOK_CLOSED - HOOK_OPEN) * amt))
            )
        return m

    def shot(self, t):
        for name, (start, end) in self.spans.items():
            if start <= t < end:
                return name
        raise ValueError(f"frame {t} out of range [0, {self.scene.length})")

    def camera(self, t, portrait=False, shot=None, matrices=None):
        shot = shot or self.shot(t)
        if (shot, portrait) not in self.lenses:
            raise ValueError(f"{shot} needs a separate portrait camera")
        a, b = self.spans[shot]
        return self.lenses[shot, portrait].sample(
            (t - a) / (b - a - 1), shot, t, matrices if matrices is not None else self.matrices(t)
        )

    def inspect(self, frame, portrait=False):
        mats = self.matrices(frame)
        cam = self.camera(frame, portrait, matrices=mats)
        result = dict(
            camera={k: v for k, v in vars(cam).items() if v is not None},
            objects={k: v for k, v in mats.items() if "#" not in k},
            docking={k: d.state(frame) for k, d in self.berths.items()},
            actors={k: p.state(frame) for k, p in self.actors.items()},
            plates={k: p.state(frame) for k, p in self.plates.items()},
            effects=self.fx.inspect(frame) if self.fx else {},
        )
        if self.cloths:
            result["cloth"] = {k: c.state(frame) for k, c in self.cloths.items()}
        if self.crowds:
            result["crowds"] = {k: c.state(frame) for k, c in self.crowds.items()}
        env = self.scene.environment
        if env.rain and env.rain.end:
            fallen, film = env.rain.state(frame / self.scene.fps)
            result["rain"] = dict(
                clock_s=env.rain.offset_s + frame / self.scene.fps,
                mm_per_hour=fallen * env.rain.mm_per_hour,
                wetness=film,
            )
        if env.weather and any(f.bolt for f in env.weather.flashes):
            from .bolts import brief

            result["bolts"] = brief(env, self.scene.seed, frame / self.scene.fps, cam, portrait)
        glass = []
        for i, (pane, local) in enumerate(self.panes):
            if not pane.thickness_mm:
                continue
            from .glass import response

            pose = mats[pane.attach] @ local if pane.attach else local
            view = cam.eye - pose[:3, 3]
            cosine = min(1.0, abs(float(view @ pose[:3, 2])) / max(1e-10, np.linalg.norm(view)))
            if cosine > 1e-5:
                glass.append(
                    dict(index=i, cosine=cosine, thickness_mm=pane.thickness_mm, **response(pane, cosine))
                )
        if glass:
            result["slabs"] = glass
        if self.scene.environment.runoff:
            from .runoff import Runoff

            f = Runoff.from_rig(self)
            f.seek(round(f.time(frame / self.scene.fps)))
            result["runoff"] = dict(
                source_m=f.source, drain_m=f.drain, flight_s=f.flight, cell_m=f.dx, **f.balance()
            )
        return result
