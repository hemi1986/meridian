"""Seeded adult extras. Absolute frame sampling, including planted feet and delayed starts."""

import math
import random
from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from . import geo
from .generators import wardrobe as clothes
from .geo import RX, RY, RZ, V, Y, unit
from .spec import Color, Frame, Record


class Extra(Record):
    """Optional casting notes for the corresponding place in the formation."""

    seed: int | None = Field(None, ge=0, le=4294967295, strict=True)
    height_m: float | None = Field(None, ge=1.42, le=2.12)
    outfit: Literal["suit", "coat", "dress", "jacket", "sweater"] | None = None
    hat: Literal["none", "fedora", "pillbox", "cap"] | None = None
    carry: Literal["none", "ticket", "bag", "case", "umbrella"] | None = None
    color: Color | None = None
    skin: Color | None = None
    hair: Color | None = None
    gaze_deg: float = Field(0, ge=-65, le=65, description="Resting head turn. Positive looks to local +X.")


class Advance(Record):
    frame: Frame
    duration: int = Field(22, ge=4, le=10000, strict=True, description="Frames per person, two steps.")
    distance_m: float = Field(0.46, gt=0, le=1)
    stagger: int = Field(5, ge=0, le=1000, strict=True, description="Reaction delay per row, in frames.")


class Walk(Record):
    """A stop on the local XZ floor, in metres relative to the original placement."""

    frame: Frame
    duration: int = Field(ge=4, le=10000, strict=True)
    to: tuple[float, float]
    yaw_deg: float = Field(0, ge=-360, le=360)


class Company(Record):
    count: int = Field(1, ge=1, le=48, strict=True)
    formation: Literal["queue", "rows", "circle"] = "queue"
    columns: int = Field(1, ge=1, le=48, strict=True)
    spacing_m: float = Field(0.97, ge=0.71, le=12)
    jitter_m: float = Field(0.055, ge=0, le=0.25)
    wardrobe: Literal["everyday", "classic"] = "everyday"
    palette: list[Color] = Field(default_factory=list, max_length=32)
    cast: list[Extra] = Field(default_factory=list, max_length=48)
    reserved: list[int] = Field(
        default_factory=list,
        max_length=47,
        exclude_if=lambda v: not v,
        description="Zero-based positions occupied by separately staged actors.",
    )
    speed_m_s: float = Field(0, ge=0, le=2.1, description="Continuous walking speed along local +Z.")
    advances: list[Advance] = Field(default_factory=list, max_length=64)
    walks: list[Walk] = Field(default_factory=list, max_length=64, exclude_if=lambda v: not v)
    energy: float = Field(1, ge=0, le=1.5, description="Idle gestures, breathing and glances.")

    @model_validator(mode="after")
    def layout(self):
        if self.walks:
            if self.speed_m_s or self.advances or self.count != 1:
                raise ValueError("walks drive a single person without speed_m_s or advances")
            for a, b in zip(self.walks, self.walks[1:]):
                if b.frame < a.frame + a.duration:
                    raise ValueError("walks must be ordered and cannot overlap")
        if (
            len(set(self.reserved)) != len(self.reserved)
            or len(self.reserved) >= self.count
            or any(i < 0 or i >= self.count for i in self.reserved)
        ):
            raise ValueError("reserve unique positions and keep at least one extra")
        if len(self.cast) > self.count:
            raise ValueError("cast exceeds count")
        if self.columns > self.count or (self.formation != "rows" and self.columns != 1):
            raise ValueError("multiple columns require rows and cannot exceed count")
        if self.formation == "circle" and (self.count < 2 or self.speed_m_s or self.advances):
            raise ValueError("a conversation circle needs at least two stationary people")
        if self.speed_m_s and self.advances:
            raise ValueError("use continuous speed or staged advances")
        if self.count > 1 and self.spacing_m - 2 * self.jitter_m < 0.60 - 1e-6:
            raise ValueError("leave at least 60 cm between centres after jitter")
        for a, b in zip(self.advances, self.advances[1:]):
            if (
                b.frame < a.frame + a.duration
                or self.start(b, self.count - 1) < self.start(a, self.count - 1) + a.duration
            ):
                raise ValueError("advances must be ordered and cannot overlap in any row")
        return self

    def start(self, cue, i):
        return cue.frame if isinstance(cue, Walk) else cue.frame + i // self.columns * cue.stagger

    def place(self, i, seed):
        rng = random.Random(f"floor:{seed}:{i}")
        turn = 0.0
        if self.formation == "circle":
            angle = math.tau * i / self.count
            radius = 0.5 * self.spacing_m / math.sin(math.pi / self.count)
            x, z = radius * math.sin(angle), radius * math.cos(angle)
            turn = angle + math.pi
        else:
            row, col = divmod(i, self.columns)
            width = min(self.columns, self.count - row * self.columns)
            x, z = (col - (width - 1) * 0.5) * self.spacing_m, -row * self.spacing_m
        if self.count > 1:
            # A bounded disk preserves the guaranteed centre separation.
            phi = rng.random() * math.tau
            r = rng.random() * self.jitter_m
            x += r * math.cos(phi)
            z += r * math.sin(phi)
        return V(x, 0, z), RY(turn)


def ease(x):
    return x * x * (3 - 2 * x)


@dataclass
class Stride:
    travel: float
    feet: list
    swing: float
    weight: float
    pace: float
    center: np.ndarray | None = None
    yaw: float = 0.0
    footprints: list | None = None

    def ankle(self, k, rest, size):
        z, h, _ = self.feet[k]
        if self.footprints is not None:
            x, yaw = self.footprints[k]
            return RY(yaw) @ rest + size * V(x, h, z)
        return rest + size * V(0, h, z)


def walk(stops, body, frame):
    """Alternate planted footprints. The torso brakes over the last step, then waits."""
    origin, heading, distance = V(0, 0, 0), 0.0, 0.0
    scale = body.scale
    for j, cue in enumerate(stops):
        if frame <= cue.frame:
            break
        dest = V(cue.to[0], 0, cue.to[1])
        delta = dest - origin
        length = float(np.linalg.norm(delta))
        angle = math.remainder(math.radians(cue.yaw_deg) - heading, math.tau)
        if frame >= cue.frame + cue.duration:
            origin, heading = dest, heading + angle
            distance += length
            continue
        count = max(2, 1 + math.ceil(length / (0.445 * body.stride * scale)), math.ceil(abs(angle) / 0.62))
        u = count * (frame - cue.frame) / cue.duration
        step_id = min(count - 1, int(u))
        fraction = u - step_id
        lead = (body.lead + j) % 2
        moving = (lead + step_id) % 2
        n = count - 1
        progress = (u - 0.5) / n
        if u < 1:
            progress = 0.5 * u**2 / n
        elif u > n:
            progress = 1 - 0.5 * (count - u) ** 2 / n
        yaw = heading + angle * ease(progress)
        center = origin + delta * progress
        pace = min(1.0, (length / n / scale + 0.17 * abs(angle)) / 0.59)
        envelope = ease(min(1.0, u, count - u))
        feet, footprints = [], []
        for k in range(2):
            plant = step_id / n
            lift = pitch = 0.0
            if moving == k:
                a, b = max(0, step_id - 1) / n, min(n, step_id + 1) / n
                phase = min(1.0, max(0.0, (fraction - 0.055) / 0.89))
                plant = a + (b - a) * ease(phase)
                lift = (0.036 + 0.053 * pace) * math.sin(math.pi * phase) ** 2
                pitch = 0.25 * math.sin(math.tau * phase) * pace
            turn = heading + angle * ease(plant) - yaw
            offset = RY(-yaw) @ (delta * (plant - progress)) / scale
            offset += RY(turn) @ V(0, 0, (1 - 2 * k) * body.stance)
            feet.append((offset[2], lift, pitch))
            footprints.append((offset[0], turn))
        phase = math.pi * (u + lead)
        return Stride(
            distance + progress * length,
            feet,
            -math.cos(phase),
            math.sin(phase),
            pace * envelope,
            center,
            yaw,
            footprints,
        )
    feet = [(body.stance, 0.0, 0.0), (-body.stance, 0.0, 0.0)]
    return Stride(distance, feet, 0.0, 0.0, 0.0, origin, heading)


def step(spec, body, i, frame, fps):
    """Targets are measured in metres in a 1.75 m rest rig, travel in set metres."""
    if spec.walks:
        return walk(spec.walks, body, frame)
    scale = body.scale
    if spec.speed_m_s:
        travel = spec.speed_m_s * frame / fps
        length = body.stride * min(1.09, math.sqrt(spec.speed_m_s / 1.36))
        phase = (travel / (scale * length) + body.phase) % 1
        feet = []
        for q in (phase, (phase + 0.5) % 1):
            # For 56% of the cycle the shoe advances by exactly -travel in
            # root space. The swing catches up with C1 contact at both ends.
            u = max(0.0, (q - 0.56) / 0.44)
            z = (0.28 - q + ease(u)) * length
            lift = math.sin(math.pi * u) ** 2
            feet.append((z, 0.105 * lift, 0.34 * math.sin(math.tau * u) * lift))
        a = math.tau * phase
        return Stride(travel, feet, math.cos(a), -math.sin(a), min(1.0, length / 1.35))
    travel = 0.0
    feet = [(body.stance, 0.0, 0.0), (-body.stance, 0.0, 0.0)]
    for j, cue in enumerate(spec.advances):
        t = (frame - spec.start(cue, i)) / cue.duration
        if t <= 0:
            break
        if t >= 1:
            travel += cue.distance_m
            continue
        lead = (body.lead + j) % 2
        dz = cue.distance_m / scale
        for k in range(2):
            u = min(1.0, max(0.0, (t - (0.44 if k != lead else 0.0)) / 0.56))
            z = feet[k][0] + dz * (ease(u) - ease(t))
            feet[k] = (z, 0.065 * math.sin(math.pi * u) ** 2, 0.0)
        gain = math.sin(math.pi * t)
        swing = (1 - 2 * lead) * gain
        return Stride(
            travel + cue.distance_m * ease(t), feet, swing, swing * math.cos(math.pi * t), gain * 0.62
        )
    return Stride(travel, feet, 0.0, 0.0, 0.0)


def leg_basis(up, side):
    y = unit(up)
    x = unit(np.cross(y, V(side * 0.108, 0.0, 1.0)))
    return np.stack((x, y, np.cross(x, y)), axis=1)


def pose(body, spec, gait, t, transform, origin, palette):
    """Joint palette in bind space. Knee pole vectors point forward and slightly out."""
    p = body.phase * math.tau
    slow = body.tempo * t + p
    sway = math.sin(slow * 1.41)
    still = (1.0 - gait.pace) * spec.energy
    step_swing = gait.swing * gait.pace
    lateral = 0.032 * gait.weight * gait.pace + still * (0.024 * sway + 0.013 * math.sin(p))
    twist = 0.102 * step_swing + 0.068 * still * math.sin(slow * 0.87)
    belt = RY(twist) @ RZ(0.034 * lateral / 0.04)
    root = V(lateral, 0.938 - 0.022 * gait.pace, 0.0)
    hips = []
    ankles = []
    for k, s in enumerate((-1, 1)):
        ankle = gait.ankle(k, V(s * body.track, 0.08, 0), 1.0)
        hip = belt @ V(s * 0.096, 0, 0)
        # Lower the pelvis at double support instead of stretching the shins.
        horizontal = (ankle[0] - hip[0] - lateral) ** 2 + (ankle[2] - hip[2]) ** 2
        root[1] = min(root[1], ankle[1] - hip[1] + math.sqrt(max(0.01, 0.862**2 - horizontal)))
        hips.append(hip)
        ankles.append(ankle)
    root[1] -= 0.003 * still * (1 + math.sin(2.1 * slow))
    travel = origin + transform[:, 2] * gait.travel
    basis = transform * body.scale

    def bone(index, pivot, at, rotation):
        palette[index, :, :3] = basis @ rotation
        palette[index, :, 3] = travel + basis @ (at - rotation @ pivot)

    pelvis = V(0, 0.925, 0)
    bone(clothes.PELVIS, pelvis, root, belt)
    turn = spec.energy * (0.5 + 0.5 * math.sin(slow * 1.35)) ** 3
    nod = math.sin(5.2 * slow) * turn
    talk = spec.formation == "circle"
    reading = turn if body.carry == "ticket" else 0.0
    chest = (
        RY(-0.156 * step_swing + still * 0.137 * math.sin(0.88 * slow + 0.9))
        @ RX(0.031 + 0.036 * gait.pace + 0.065 * reading)
        @ RZ(-0.62 * lateral)
    )
    shoulder = root + V(0, 0.004 * spec.energy * math.sin(1.92 * slow), 0)
    bone(clothes.CHEST, pelvis, shoulder, chest)
    neck = V(0, 1.49, 0.018)
    look = body.gaze + spec.energy * (0.142 * math.sin(slow * 1.17) + 0.31 * math.sin(2.77 * slow) * turn)
    tilt = body.tilt + 0.32 * reading + 0.037 * nod + (0.042 * nod if talk else 0.0)
    head = chest @ RY(look) @ RX(tilt) @ RZ(0.05 * math.cos(slow) * spec.energy)
    bone(clothes.HEAD, neck, shoulder + chest @ (neck - pelvis), head)

    for k, s in enumerate((-1, 1)):
        a = clothes.side(k)
        hip = root + hips[k]
        ankle = ankles[k]
        down = ankle - hip
        length = np.linalg.norm(down)
        axis = down / length
        pole = V(0.108 * s, 0.0, 1.0)
        bend = unit(pole - axis * (axis @ pole))
        along = (0.436**2 - 0.428**2 + length**2) / (2 * length)
        knee = hip + axis * along + bend * math.sqrt(max(0.0, 0.436**2 - along**2))
        pivot = V(0.096 * s, 0.925, 0)
        thigh = leg_basis(hip - knee, s)
        bone(a, pivot, hip, thigh)
        bone(a + 1, V(0.096 * s, 0.489, 0), knee, leg_basis(knee - ankle, s))
        turn = gait.footprints[k][1] if gait.footprints is not None else 0
        shoe = RY(s * body.toe + turn) @ RX(gait.feet[k][2])
        bone(a + 2, V(0.096 * s, 0.08, 0), ankle, shoe)
        hem = RY(twist * 0.55) @ RX(
            0.79 * math.atan2(thigh[2, 1], thigh[1, 1]) + 0.053 * math.sin(3 * slow + s) * gait.pace
        )
        bone(a + 3, pivot, hip, hem)

        held = s == 1 and body.carry != "none"
        ticket = held and body.carry == "ticket"
        umbrella = held and body.carry == "umbrella"
        chatting = talk and not held and s == body.hand
        gest = (0.53 * turn if chatting else 0.0) + 0.055 * still * math.sin(1.8 * slow + s)
        swing = -s * step_swing * (0.118 if held else 0.39)
        rotation = 0.14 + swing - gest - (0.41 if ticket else 0.25 if umbrella else 0.0)
        spread = body.spread + (0.11 if held else 0.0) + 0.037 * abs(swing)
        shoulder_bind = V(body.shoulder * s, 1.397, 0.006)
        mount = shoulder + chest @ (shoulder_bind - pelvis)
        upper = chest @ RZ(s * spread) @ RX(rotation)
        elbow = mount - upper[:, 1] * 0.314
        bone(a + 4, shoulder_bind, mount, upper)
        bend_angle = (
            1.74 + 0.4 * reading
            if ticket
            else 1.86
            if umbrella
            else 0.195
            if held
            else body.elbow + 0.095 * math.cos(p + s) + 0.49 * gest
        )
        fore = (
            RY(-s * (0.47 if ticket or chatting else 0.08))
            @ upper
            @ RZ(-s * (0.16 if held else 0.21))
            @ RX(-bend_angle)
        )
        wrist = elbow - fore[:, 1] * 0.259
        bone(a + 5, shoulder_bind - 0.314 * Y, elbow, fore)
        hand = np.eye(3) if held and not ticket else fore
        bone(a + 6, shoulder_bind - 0.573 * Y, wrist, hand)
    return travel, transform @ head[:, 2]


def build(*, player=None, **params):
    """A plain recipe build gives a layout model. A player also collects skin weights."""
    layout = player or Player(Company.model_validate(params), random.getrandbits(32), 24)
    for i, body in enumerate(layout.people):
        if i in layout.spec.reserved:
            continue
        if player is None:
            pos, turn = layout.places[i]
            with geo.tr(pos, turn, body.scale):
                clothes.draw(body)
        else:
            clothes.draw(body, player.binding, i * clothes.JOINTS)


class Player:
    def __init__(self, spec, seed, fps):
        self.spec = spec
        self.seed = seed
        self.fps = fps
        self.places = [spec.place(i, seed) for i in range(spec.count)]
        self.people = []
        for i in range(spec.count):
            note = spec.cast[i] if i < len(spec.cast) else Extra()
            individual = (
                note.seed if note.seed is not None else random.Random(f"extra:{seed}:{i}").getrandbits(32)
            )
            self.people.append(clothes.cast(individual, spec, note))
        self.palette = np.empty((spec.count, clothes.JOINTS, 3, 4), np.float32)
        self.time = None
        self.bind = None

    def prepare(self):
        if self.bind is None:
            self.binding = []
            self.bind, self.faces = geo.build(build, self.seed, player=self)
            index, weight = zip(*self.binding)
            self.index = np.vstack(index)
            self.weight = np.vstack(weight)
            del self.binding
            if len(self.index) != len(self.bind):
                raise ValueError("incomplete crowd binding")

    def sample(self, frame):
        if self.time != frame:
            self.current = []
            for i, body in enumerate(self.people):
                origin, turn = self.places[i]
                gait = step(self.spec, body, i, frame, self.fps)
                if gait.center is not None:
                    origin = origin + turn @ gait.center
                    turn = turn @ RY(gait.yaw)
                    origin -= turn[:, 2] * gait.travel
                travel, head = pose(body, self.spec, gait, frame / self.fps, turn, origin, self.palette[i])
                self.current.append((travel, head, gait))
            self.time = frame
        return self.palette.reshape(-1, 3, 4)

    def vertices(self, frame, dst):
        from .skin import deform

        self.prepare()
        deform(self.bind, self.index, self.weight, self.sample(frame), dst)

    @property
    def vertex_count(self):
        self.prepare()
        return len(self.bind)

    def mesh(self, frame=0):
        self.prepare()
        dst = self.bind.copy()
        self.vertices(frame, dst)
        return dst, self.faces

    def points(self, frame):
        return self.mesh(frame)[0][:, :3]

    def bounds(self, frame):
        p = self.points(frame)
        return p.min(0) - 0.0002, p.max(0) + 0.0002

    def state(self, frame):
        self.sample(frame)
        return [
            dict(
                index=i,
                seed=b.seed,
                height_m=b.scale * 1.75,
                outfit=b.outfit,
                color=b.color,
                hat=b.hat,
                carry=b.carry,
                local_m=pos,
                look=direction,
                travel_m=gait.travel,
                planted=[foot[1] < 1e-6 for foot in gait.feet],
            )
            for i, (b, (pos, direction, gait)) in enumerate(zip(self.people, self.current))
            if i not in self.spec.reserved
        ]
