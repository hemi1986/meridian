"""Drive a supplied upright humanoid from the same clock and foot targets as the extras."""

import math
from dataclasses import replace
from typing import Literal

import numpy as np
from pydantic import Field, model_validator
from scipy.spatial.transform import Rotation

from . import crowd
from .generators import wardrobe
from .geo import RX, RY, V, Y, unit
from .spec import Anchor, Frame, Record


class Reach(Record):
    """Grip an independently driven prop. Its handle's +Z points into the grip, +Y faces the thumb."""

    hand: Literal["left", "right"]
    target: Anchor
    start: Frame
    grip: Frame
    release: Frame | None = None
    end: Frame | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.grip <= self.start or (self.end is None) != (self.release is None):
            raise ValueError("use start < grip, optionally followed by release and end")
        if self.release is not None and not self.grip <= self.release < self.end:
            raise ValueError("expected grip <= release < end")
        return self

    def weight(self, frame):
        f = (frame - self.start) / (self.grip - self.start)
        if self.release is not None and frame > self.release:
            f = (self.end - frame) / (self.end - self.release)
        return crowd.ease(min(1.0, max(0.0, f)))


class Performance(Record):
    """Metres per second, absolute frame numbers. Model in metres, Y up, facing +Z."""

    seed: int = Field(0, ge=0, le=4294967295, strict=True)
    speed_m_s: float = Field(0, ge=0, le=2.1)
    advances: list[crowd.Advance] = Field(default_factory=list, max_length=64)
    walks: list[crowd.Walk] = Field(default_factory=list, max_length=64, exclude_if=lambda v: not v)
    reach: Reach | None = Field(None, exclude_if=lambda v: v is None)
    energy: float = Field(1, ge=0, le=1.5)
    gaze_deg: float = Field(0, ge=-65, le=65)
    gesture: Literal["natural", "talk", "ticket"] = "natural"
    blink: bool = True

    @model_validator(mode="after")
    def check_steps(self):
        crowd.Company(speed_m_s=self.speed_m_s, advances=self.advances, walks=self.walks)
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


def blend_rotation(a, b, weight):
    delta = Rotation.from_matrix(b @ a.T).as_rotvec()
    return Rotation.from_rotvec(weight * delta).as_matrix() @ a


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
        self.target_at = None
        if spec.reach:
            self.grip = Grip(self, spec.reach.hand)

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
        travel = V(0, -self.floor, (gait.travel if gait.center is None else 0) / self.scale)
        root = hips + travel + delta
        goal = {"Hips": rot[0], "Spine": rot[1], "Head": rot[2]}
        facing = RY(gait.yaw)
        center = V(0, 0, 0) if gait.center is None else gait.center / self.scale
        reach = self.spec.reach
        weight = reach.weight(frame) if reach else 0.0
        if weight:
            if self.target_at is None:
                raise ValueError("reach needs a target in the scene")
            anchor = self.target_at(frame)
            at = facing.T @ (anchor[:3, 3] / self.scale - center)
            axes = facing.T @ anchor[:3, :3]
            ray = at - (self.pos["Head"] + travel)
            yaw = np.clip(math.atan2(ray[0], max(0.06, ray[2])), -0.8, 0.8)
            pitch = np.clip(math.atan2(-ray[1], math.hypot(ray[0], ray[2])), -0.28, 0.61)
            goal["Head"] = blend_rotation(rot[2], RY(yaw * 0.73) @ RX(pitch * 0.8), weight)
            goal["Spine"] = blend_rotation(rot[1], RY(yaw * 0.25) @ RX(0.135), weight)
        targets = []
        for i, (hip, ankle, thigh, shin, *_) in enumerate(self.chains):
            pitch = gait.feet[i][2]
            target = travel + gait.ankle(i, ankle, self.size)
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
            turn = gait.footprints[i][1] if gait.footprints is not None else 0
            goal[side + "Foot"] = RY(turn) @ RX(pitch)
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
        if weight:
            error = self.grip.solve(world, at, axes, weight)
            self.state["reach"] = dict(
                target=reach.target,
                hand=reach.hand,
                weight=weight,
                holding=weight == 1 and error * self.scale < 0.005,
                gap_m=error * self.scale,
            )
        if gait.center is not None:
            self.state.update(local_m=gait.center.tolist(), yaw_deg=math.degrees(gait.yaw))
            world[:, :3, :] = facing @ world[:, :3, :]
            world[:, :3, 3] += center
        return world


class Grip:
    """Solve shoulder and elbow to a wrist frame measured from the actor's rest hand."""

    def __init__(self, actor, hand):
        self.actor = actor
        side = hand.capitalize()
        self.sign = 1 if hand == "left" else -1
        self.arm, self.elbow, self.wrist = (actor.ids[side + n] for n in ARMS)
        p = actor.rest[:, :3, 3]
        self.upper = p[self.elbow] - p[self.arm]
        self.lower = p[self.wrist] - p[self.elbow]
        self.a, self.b = np.linalg.norm(self.upper), np.linalg.norm(self.lower)
        self.curl = {}
        self.basis = np.eye(3)
        self.offset = V(0, 0, 0)
        # With no finger joints the wrist itself serves as the contact socket.
        prefix = next(
            n for n, ids in actor.skin.names.items() if ids == [self.wrist] and n.endswith("Hand")
        )
        fingers = {}
        for part in ("Index", "Pinky", "Middle", "Ring", "Thumb"):
            ids = actor.skin.names.get(prefix + part + "1", ())
            if len(ids) == 1:
                fingers[part] = ids[0]
        if not {"Middle", "Pinky", "Index", "Thumb"} <= fingers.keys():
            return
        forward = p[fingers["Middle"]] - p[self.wrist]
        normal = self.sign * np.cross(forward, p[fingers["Index"]] - p[fingers["Pinky"]])
        if np.linalg.norm(normal) < 1e-6:
            return
        z, y = unit(forward), unit(normal)
        self.basis = axes = np.stack((np.cross(y, z), y, z), axis=1)
        self.offset = np.linalg.norm(forward) * V(0.26 * self.sign, 0.39, 1.28)
        for part, idx in fingers.items():
            if part == "Thumb":
                tip = actor.skin.names.get(prefix + "Thumb3", ())
                if len(tip) == 1:
                    # Leave the thumb pad above the sheet and the index pad just below it.
                    pad = np.clip(np.linalg.norm(forward) * 0.225, 0.012, 0.027)
                    toward = p[self.wrist] + axes @ (self.offset + V(0, pad, 0)) - p[idx]
                    self.curl[idx] = aim(p[tip[0]] - p[idx], toward)
            else:
                self.curl[idx] = axes @ RX(0.302 if part == "Index" else 0.31) @ axes.T

    def solve(self, world, point, axes, amount):
        actor = self.actor
        wrist = world[self.wrist]
        rest = actor.rest
        old = wrist[:3, :3] @ np.linalg.inv(rest[self.wrist, :3, :3])
        hand = blend_rotation(old, axes @ self.basis.T, amount)
        shoulder = world[self.arm, :3, 3]
        desired = point - axes @ self.offset
        # Lift the hand clear of a ledge before reaching across it.
        goal = wrist[:3, 3] + amount * (desired - wrist[:3, 3])
        goal += Y * (0.9 * self.b * amount * (1 - amount))
        delta = goal - shoulder
        length = np.linalg.norm(delta)
        axis = delta / length if length > 1e-8 else -Y
        d = np.clip(length, abs(self.a - self.b) + 1e-5, self.a + self.b - 1e-5)
        along = (self.a**2 - self.b**2 + d**2) / (2 * d)
        h = math.sqrt(max(0, self.a**2 - along**2))
        current = world[self.elbow, :3, 3] - shoulder
        side = V(0.83 * self.sign, -1.0, -0.5)
        pole = unit(current - axis * (axis @ current)) * (1 - amount) + amount * side
        bend = unit(pole - axis * (axis @ pole))
        upper = axis * along + h * bend
        rotations = {
            self.arm: aim(self.upper, upper),
            self.elbow: aim(self.lower, d * axis - upper),
            self.wrist: hand,
        }
        # Re-evaluate only this branch so sockets, finger joints and skinned
        # vertices all use exactly the same fractional-time hand transform.
        active = set()
        pinch = crowd.ease(max(0.0, (amount - 0.66) / 0.34))
        for i in actor.skin.order:
            parent = actor.skin.parents[i]
            if parent in active:
                world[i] = world[parent] @ actor.local[i]
            elif i != self.arm:
                continue
            active.add(i)
            if i in rotations:
                world[i, :3, :3] = rotations[i] @ rest[i, :3, :3]
            elif i in self.curl:
                flex = blend_rotation(np.eye(3), self.curl[i], pinch)
                world[i, :3, :3] = hand @ flex @ rest[i, :3, :3]
        return float(np.linalg.norm(wrist[:3, 3] + hand @ self.basis @ self.offset - point))
