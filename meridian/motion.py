"""Seekable kinematics. No clock, delta integration, previous camera or simulation cache."""

from dataclasses import dataclass
from math import pi, radians, tan

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

from .catalog import recipe
from .geo import RX, RY, RZ, O, Y, Z, unit
from .spec import Dock, Oscillate, PathMotion, Roll, Spin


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

    def project(self, pt, aspect):
        offset = pt - self.eye
        z = self.ahead @ offset
        spread = tan(radians(self.fov) * 0.5) * max(z, 0.001)
        return (
            0.5 + 0.5 * (offset @ self.right) / (spread * aspect),
            0.5 - 0.5 * (offset @ self.up) / spread,
            z,
        )


class Lens:
    def __init__(self, camera):
        self.data = camera
        self.curve = CubicSpline(
            [k.t for k in camera.keys],
            [[*k.eye, *k.aim, k.fov, k.roll, k.ev, k.focus_m or 0] for k in camera.keys],
            bc_type="natural",
        )

    def sample(self, t, shot, frame, frames):
        p = self.curve(max(0.0, min(t, 1.0)))
        eye = apply(frames[self.data.eye_on], p[:3]) if self.data.eye_on else p[:3]
        aim = apply(frames[self.data.aim_on], p[3:6]) if self.data.aim_on else p[3:6]
        d = aim - eye
        if np.linalg.norm(d) < 0.01:
            raise ValueError(f"{shot} camera aim coincides with eye at {frame}")
        if not 3 < p[6] < 125:
            raise ValueError(f"{shot} lens spline out of bounds at {frame}")
        ahead = unit(d)
        # World vertical except for a lock-off looking straight down or up.
        right = unit(np.cross(ahead, Y if abs(ahead[1]) < 0.99999 else -Z))
        up = np.cross(right, ahead)
        rows = RZ(-radians(p[7])) @ np.array([right, up, -ahead])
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
            float(p[9]) if p[9] > 0.01 else float(np.linalg.norm(d)),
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


def joint(drive, t, fps):
    if isinstance(drive, Approach):
        return drive.at(t)
    if isinstance(drive, Oscillate):
        a = 2 * pi * drive.hz * t / fps + radians(drive.phase)
        b = (np.sin(a) + drive.harmonic * np.sin(2.7 * a)) / (1 + drive.harmonic)
        return rigid(O, dict(x=RX, y=RY, z=RZ)[drive.axis](radians(drive.amplitude) * b))
    if isinstance(drive, Spin):
        return rigid(O, dict(x=RX, y=RY, z=RZ)[drive.axis](radians(drive.degrees_sec * t / fps)))
    if isinstance(drive, PchipInterpolator):
        p = drive(min(max(t, drive.x[0]), drive.x[-1]))
        a, b, c = np.radians(p[3:])
        return rigid(p[:3], RZ(c) @ RY(b) @ RX(a))
    return np.eye(4)


class Rig:
    def __init__(self, scene, models=None):
        self.scene = scene
        self.actors = {}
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
            self.params[o.id] = config.model_dump()
            self.anchors[o.id] = {o.id + ":" + k: pose(p) for k, p in item.anchors(config).items()}
            self.order.append(o)
            self.base[o.id] = pose(o)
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
                self.actors[o.id] = Player(models[config.source].skin, config, scene.fps)
            elif item.family == "glb" and models and config.source in models and models[config.source].skin:
                raise ValueError(f"{o.id}: use library.actor@1 for skins or morphs")
            self.static[o.id] = (
                item.family not in ("actor", "plate")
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
            elif isinstance(o.motion, PathMotion):
                self.drives[o.id] = PchipInterpolator(
                    [k.frame for k in o.motion.keys], [[*k.pos, *k.rot] for k in o.motion.keys]
                )
            else:
                self.drives[o.id] = o.motion

        for o in scene.objects:
            visit(o)
        self.lenses = {}
        self.spans = {}
        anchors = set(self.ids).union(*(a.keys() for a in self.anchors.values()))
        self.panes = []
        for pane in scene.environment.panes:
            if pane.attach and pane.attach not in anchors:
                raise ValueError(f"unknown pane mount {pane.attach}")
            self.panes.append((pane, pose(pane)))
        start = 0
        for s in scene.shots:
            for portrait, cam in [(False, s.camera), (True, s.portrait)]:
                if cam is None:
                    continue
                for a in [cam.eye_on, cam.aim_on, s.subject]:
                    if a and a not in anchors:
                        raise ValueError(f"{s.id} unknown camera reference {a}")
                self.lenses[s.id, portrait] = Lens(cam)
            self.spans[s.id] = (start, start + s.frames)
            start += s.frames
        self.shoes = [
            (o.id, j, f"{o.id}#latch-{j}")
            for o in self.order
            if recipe(o.asset).family == "dock"
            for j in range(8)
        ]
        self.fx = None
        if scene.effects:
            from .effects import Particles

            self.fx = Particles(self, anchors)

    def matrices(self, t):
        m = {}
        for o in self.order:
            tr = self.base[o.id] @ joint(self.drives[o.id], t, self.scene.fps)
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
        return dict(
            camera=vars(cam),
            objects={k: v for k, v in mats.items() if "#" not in k},
            docking={k: d.state(frame) for k, d in self.berths.items()},
            actors={k: p.state(frame) for k, p in self.actors.items()},
            plates={k: p.state(frame) for k, p in self.plates.items()},
            effects=self.fx.inspect(frame) if self.fx else {},
        )
