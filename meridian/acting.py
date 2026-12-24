"""Drive a supplied upright humanoid from the same clock and foot targets as the extras."""

import math
from dataclasses import replace
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from . import crowd
from .generators import wardrobe
from .geo import RX, V, Y, unit
from .spec import Record


class Performance(Record):
    """Metres per second, absolute frame numbers. Model in metres, Y up, facing +Z."""

    seed: int = Field(0, ge=0, le=4294967295, strict=True)
    speed_m_s: float = Field(0, ge=0, le=2.1)
    advances: list[crowd.Advance] = Field(default_factory=list, max_length=64)
    energy: float = Field(1, ge=0, le=1.5)
    gaze_deg: float = Field(0, ge=-65, le=65)
    gesture: Literal["natural", "talk", "ticket"] = "natural"
    blink: bool = True

    @model_validator(mode="after")
    def check_steps(self):
        crowd.Company(speed_m_s=self.speed_m_s, advances=self.advances)
        return self

    @property
    def formation(self):
        return "circle" if self.gesture == "talk" else "queue"

    def start(self, cue, i):
        return cue.frame


def aim(before, after):
    """Shortest rotation between bone axes, leaving twist from the bind pose."""
    a, b = unit(before), unit(after)
    dot = float(a @ b)
    if dot < -0.999999:
        n = unit(np.cross(a, np.eye(3)[np.argmin(np.abs(a))]))
        return 2 * np.outer(n, n) - np.eye(3)
    x, y, z = np.cross(a, b)
    skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + skew + skew @ skew / (1 + dot)


SIDES = ("Right", "Left")
LEGS = ("UpLeg", "Leg", "Foot")
ARMS = ("Arm", "ForeArm", "Hand")
REQUIRED = ("Hips", "Spine", "Head", *(s + n for s in SIDES for n in LEGS + ARMS))


def resolve(skin):
    """Only accept a complete, unambiguous chain. Ignore helper and finger joints."""
    for prefix in ("mixamorig", "mixamorig:", ""):
        if all(len(skin.names.get(prefix + n, ())) == 1 and prefix + n in skin.bones for n in REQUIRED):
            bones = {name: skin.names[prefix + name][0] for name in REQUIRED}
            for chain in [
                ("Hips", "Spine", "Head"),
                *(("Hips", *(s + n for n in LEGS)) for s in SIDES),
                *(("Spine", *(s + n for n in ARMS)) for s in SIDES),
            ]:
                for a, b in zip(chain, chain[1:]):
                    i = bones[b]
                    while i >= 0 and i != bones[a]:
                        i = skin.parents[i]
                    if i < 0:
                        raise ValueError(f"expected {b} below {a} in humanoid hierarchy")
            return bones
    raise ValueError("performance needs a complete Mixamo skeleton including hands and feet")


class Performer:
    def __init__(self, skin, spec, fps, scale):
        self.skin, self.spec, self.fps, self.scale = skin, spec, fps, scale
        self.ids = resolve(skin)
        self.rest = rest = skin.world(skin.base)
        self.local = rest.copy()
        for i in skin.order:
            p = skin.parents[i]
            if p >= 0:
                self.local[i] = np.linalg.solve(rest[p], rest[i])
        self.pos = pos = {n: rest[i, :3, 3] for n, i in self.ids.items()}
        if not (
            pos["LeftArm"][0] > pos["RightArm"][0]
            and pos["Head"][1] > pos["Hips"][1]
            and all(pos[s + "UpLeg"][1] > pos[s + "Leg"][1] > pos[s + "Foot"][1] for s in SIDES)
        ):
            raise ValueError("expected an upright +Y A/T pose facing +Z")
        from .skin import deform

        vertices = np.empty_like(skin.bind)
        deform(
            skin.bind,
            skin.index,
            skin.weight,
            np.ascontiguousarray((rest[skin.joints] @ skin.inverse)[:, :3], dtype="f"),
            vertices,
        )
        self.floor = float(vertices[:, 1].min())
        self.size = (pos["Hips"][1] - self.floor) / 0.925
        if not 0.5 < self.size < 1.6:
            raise ValueError("performance requires an adult rig in metres, with soles at the bottom")
        self.chains = []
        for side in SIDES:
            hip, knee, ankle, arm, elbow, wrist = (pos[side + n] for n in LEGS + ARMS)
            links = (knee - hip, ankle - knee, elbow - arm, wrist - elbow)
            if min(np.linalg.norm(d) for d in links) < 0.025:
                raise ValueError("degenerate bone length")
            self.chains.append((hip, ankle, *links))
        body = wardrobe.cast(
            spec.seed,
            crowd.Company(),
            crowd.Extra(gaze_deg=spec.gaze_deg, carry="ticket" if spec.gesture == "ticket" else "none"),
        )
        self.body = replace(body, scale=scale * self.size)
        self.lids = [
            int(slot)
            for i, targets in skin.targets.items()
            for slot, name in zip(targets, skin.labels[i])
            if name in ("eyeBlinkLeft", "eyeBlinkRight")
        ]
        self.palette = np.empty((wardrobe.JOINTS, 3, 4), float)

    def blink(self, frame, weights):
        if not self.spec.blink or not self.lids:
            return
        # The same gate drives the eyes, skin, brow and lash shapes, including across cuts.
        phase = (frame / self.fps + self.body.phase * 3.17) % (3.1 + self.body.tempo * 0.73)
        closing = max(0.0, math.sin(math.pi * min(1.0, phase / 0.182))) ** 1.5
        weights[self.lids] = np.maximum(weights[self.lids], closing)

    def world(self, frame):
        gait = crowd.step(self.spec, self.body, 0, frame, self.fps)
        # Reuse the joint angles, but fit the two legs to this person's own bones.
        crowd.pose(
            self.body, self.spec, gait, frame / self.fps, np.eye(3), V(0, 0, -gait.travel), self.palette
        )
        rot = self.palette[:, :, :3] / self.body.scale
        hips = self.pos["Hips"]
        rest_hip = V(0, 0.925, 0)
        delta = (rot[0] @ rest_hip + self.palette[0, :, 3] / self.body.scale - rest_hip) * self.size
        travel = V(0, -self.floor, gait.travel / self.scale)
        root = hips + travel + delta
        goal = {"Hips": rot[0], "Spine": rot[1], "Head": rot[2]}
        targets = []
        for i, (hip, ankle, thigh, shin, *_) in enumerate(self.chains):
            z, h, pitch = gait.feet[i]
            target = ankle + travel + self.size * V(0, h, z)
            offset = rot[0] @ (hip - hips)
            a, b = np.linalg.norm(thigh), np.linalg.norm(shin)
            dist = target - root - offset
            limit = (a + b - 0.001 * self.size) ** 2 - dist[0] ** 2 - dist[2] ** 2
            if limit <= 0:
                raise ValueError("step exceeds leg reach. Reduce distance_m")
            root[1] = min(root[1], target[1] - offset[1] + math.sqrt(limit))
            targets.append((target, offset, pitch, a, b))

        for i, side in enumerate(SIDES):
            target, offset, pitch, a, b = targets[i]
            _, _, thigh, shin, upper, lower = self.chains[i]
            down = target - root - offset
            d = np.linalg.norm(down)
            axis = down / d
            pole = V((2 * i - 1) * 0.09, 0, 1)
            bend = unit(pole - axis * (axis @ pole))
            along = (a * a - b * b + d * d) / (2 * d)
            knee = along * axis + math.sqrt(max(0, a * a - along * along)) * bend
            goal[side + "UpLeg"] = aim(thigh, knee)
            goal[side + "Leg"] = aim(shin, down - knee)
            goal[side + "Foot"] = RX(pitch)
            shoulder = wardrobe.side(i) + 4
            for j, (limb, original) in enumerate((("Arm", upper), ("ForeArm", lower))):
                direction = rot[shoulder + j] @ (-Y)
                direction[0] += (2 * i - 1) * 0.066
                goal[side + limb] = aim(original, direction)

        orientations = {self.ids[k]: r @ self.rest[self.ids[k], :3, :3] for k, r in goal.items()}
        world = self.local.copy()
        for i in self.skin.order:
            p = self.skin.parents[i]
            if p >= 0:
                world[i] = world[p] @ self.local[i]
            if i in orientations:
                world[i, :3, :3] = orientations[i]
            # Shift the entire Hips subtree. Other scene roots retain their bind transforms.
            if i == self.ids["Hips"]:
                world[i, :3, 3] = root
        self.state = dict(
            seed=self.spec.seed,
            travel_m=gait.travel,
            planted=[f[1] < 1e-6 for f in gait.feet],
            gesture=self.spec.gesture,
        )
        return world
