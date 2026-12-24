"""glTF joint transforms and skinning. The clock is an absolute shot-independent frame."""

import math
from collections import defaultdict
from typing import Annotated, Literal

import numpy as np
from numba import njit
from pydantic import Field, model_validator
from scipy.spatial.transform import Rotation

from .acting import Performance, Performer
from .glb import put, require, take, vector
from .spec import Frame, Name, PathMotion, Record, RefId

Label = Annotated[str, Field(min_length=1, max_length=256)]


class Clip(Record):
    clip: Label
    speed: float = Field(1.0, ge=-12, le=12)
    offset_s: float = Field(0.0, ge=-100000, le=100000)
    loop: bool = False
    stride_m: float | None = Field(
        None,
        gt=0.001,
        le=10000,
        exclude_if=lambda v: v is None,
        description="Local +Z travel in metres per complete cycle of an in-place loop.",
    )

    @model_validator(mode="after")
    def travel(self):
        if self.stride_m is not None and (not self.loop or self.speed != 1):
            raise ValueError("stride_m requires loop and replaces clip speed")
        return self


class Cue(Clip):
    frame: Frame
    blend: int = Field(0, ge=0, le=480, strict=True)


class Socket(Record):
    joint: Label
    follow: Literal["pose", "position"] = "pose"


class Weight(Record):
    frame: Frame
    value: float = Field(ge=-8.0, le=8.0)


class Expression(Record):
    """Local GLB target names, on the same absolute timeline as motion keys."""

    node: Label
    target: Label
    keys: list[Weight] = Field(min_length=1, max_length=50000)
    interpolation: Literal["linear", "smooth", "step"] = "linear"

    @model_validator(mode="after")
    def order(self):
        if any(a.frame >= b.frame for a, b in zip(self.keys, self.keys[1:])):
            raise ValueError("expression key times must increase")
        return self


class ActorSpec(Record):
    """Use authored clips, one procedural performance, or the authored rest pose."""

    source: RefId
    performance: Performance | None = Field(None, exclude_if=lambda v: v is None)
    scale: float = Field(1.0, gt=0.00001, le=500)
    cues: list[Cue] = Field(default_factory=list, max_length=1024)
    sockets: dict[Name, Socket] = Field(default_factory=dict, max_length=128)
    expressions: list[Expression] = Field(default_factory=list, max_length=512)
    turns: dict[Label, PathMotion] = Field(default_factory=dict, max_length=128, exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def valid(self):
        if self.performance is not None and (self.cues or self.turns):
            raise ValueError("performance already drives the skeleton. Remove cues and turns.")
        if self.cues and (self.cues[0].frame != 0 or self.cues[0].blend):
            raise ValueError("the first clip needs frame 0 and no blend")
        for a, b in zip(self.cues, self.cues[1:]):
            if a.frame + max(1, a.blend) > b.frame:
                raise ValueError("put clips in increasing frame order without overlapping blends")
        for joint, path in self.turns.items():
            if any(any(k.pos) or k.arc is not None for k in path.keys):
                raise ValueError(f"{joint}: joint turns use only rotation keys")
        return self


def slerp(a, b, t):
    """Shortest arc on the unit 3-sphere, with nlerp for small angles."""
    dot = (a * b).sum(axis=-1, keepdims=True)
    b = np.where(dot < 0, -b, b)
    ang = np.arccos(np.minimum(np.abs(dot), 1.0))
    denom = np.maximum(np.sin(ang), 1e-10)
    mixed = (a * np.sin((1 - t) * ang) + b * np.sin(t * ang)) / denom
    return normalize(np.where(ang < 1e-5, a + (b - a) * t, mixed))


def normalize(a):
    norms = np.linalg.norm(a, axis=-1, keepdims=True)
    require(np.all(norms > 1e-10), "degenerate joint quaternion")
    return a / norms


def floats(model, k, dim):
    spec = take(model.data["accessors"], k)
    require(spec["componentType"] == 5126, "animation and inverse binds require float data")
    return model.array(k, (dim,))


class Animation:
    """Group channels sharing an input sampler, keeping arbitrary joint names and order."""

    def __init__(self, model, graph, data):
        groups = defaultdict(list)
        written = set()
        inputs = {}
        self.duration = 0.0
        paths = {"translation": 0, "rotation": 1, "scale": 2, "weights": 3}
        channels = data["channels"]
        require(0 < len(channels) <= 12288, "empty or excessive channels")
        for channel in channels:
            target = channel["target"]
            dest = target.get("node")
            path = target["path"]
            require(path in paths, "unknown animation path")
            require(type(dest) is int and dest in graph.active, "joint outside active scene")
            require((dest, path) not in written, "duplicate animation channel")
            require(
                path == "weights" or "matrix" not in graph.nodes[dest],
                "animated transform nodes require TRS",
            )
            written.add((dest, path))
            sampler = take(data["samplers"], channel["sampler"])
            interp = sampler.get("interpolation", "LINEAR")
            require(interp in ("STEP", "LINEAR", "CUBICSPLINE"), "unknown animation interpolation")
            times = sampler["input"]
            if times not in inputs:
                keys = floats(model, times, 1).ravel()
                require(0 <= keys[0] and np.all(np.diff(keys) > 0), "times must be strictly increasing")
                require(keys[-1] < 1e7, "clip too long")
                inputs[times] = keys
                self.duration = max(self.duration, float(keys[-1]))
            keys = inputs[times]
            count = 3 if interp == "CUBICSPLINE" else 1
            if path == "weights":
                require(dest in graph.targets, "animation targets a mesh without morphs")
                dest = graph.targets[dest]
                dim = len(dest)
            else:
                dim = 4 if path == "rotation" else 3
            repeat = dim if path == "weights" else 1
            graph.animation_samples += count * len(keys) * repeat
            require(graph.animation_samples <= 4000000, "animation sample budget exceeded")
            data_values = floats(model, sampler["output"], 1 if path == "weights" else dim)
            require(len(data_values) == len(keys) * count * repeat, "inconsistent animation sampler")
            values = data_values.reshape((len(keys), count, dim))
            if path == "rotation":
                values[:, count // 2, :] = normalize(values[:, count // 2, :])
            groups[(paths[path], times, interp, dim)].append((dest, values))
        self.curves = []
        for (attr, times, interp, _), items in groups.items():
            dest, arrays = zip(*items)
            self.curves.append((attr, np.asarray(dest), inputs[times], interp, np.stack(arrays, axis=2)))

    def apply(self, t, trs):
        for attr, nodes, keys, interp, vals in self.curves:
            end = int(keys.searchsorted(t, side="right"))
            k = max(0, end - 1)
            if interp == "STEP" or end == 0 or end == len(keys):
                out = vals[k, vals.shape[1] // 2]
            else:
                dt = keys[end] - keys[k]
                u = (t - keys[k]) / dt
                a, b = vals[k], vals[end]
                if interp == "CUBICSPLINE":
                    s = u * u * (3 - 2 * u)
                    out = a[1] * (1 - s) + b[1] * s + dt * u * (1 - u) * ((1 - u) * a[2] - u * b[0])
                    if attr == 1:
                        out = normalize(out)
                elif attr == 1:
                    out = slerp(a[0], b[0], u)
                else:
                    out = a[0] + u * (b[0] - a[0])
            trs[attr][nodes] = out


@njit(cache=True)
def compose_chain(local, order, parents):
    world = local.copy()
    for i in order:
        parent = parents[i]
        if parent < 0:
            continue
        for a in range(3):
            for b in range(4):
                value = world[parent, a, 3] if b == 3 else 0.0
                for c in range(3):
                    value += world[parent, a, c] * local[i, c, b]
                world[i, a, b] = value
    return world


class Skeleton:
    """Validated node graph, flattened joint palettes and bind-space attributes."""

    def __init__(self, model, scene):
        self.model = model
        doc = model.data
        self.nodes = doc["nodes"]
        n = len(self.nodes)
        require(0 < n <= 4096, "invalid skeleton graph size")
        self.base = (np.zeros((n, 3)), np.tile([0.0, 0.0, 0.0, 1.0], (n, 1)), np.ones((n, 3)))
        self.constants = {}
        self.names = defaultdict(list)
        self.active = set()
        self.parents = np.full(n, -1, np.int32)
        order = []

        def visit(index, parent, depth):
            node = take(self.nodes, index)
            require(index not in self.active and depth < 128, "invalid joint hierarchy")
            order.append(index)
            self.active.add(index)
            self.parents[index] = parent
            label = node.get("name") or f"node-{index}"
            require(isinstance(label, str), "node name must be a string")
            self.names[label].append(index)
            if "matrix" in node:
                self.constants[index] = put(node)
            else:
                for i, key in enumerate(("translation", "rotation", "scale")):
                    if key in node:
                        self.base[i][index] = vector(node[key], self.base[i].shape[1])
                require(np.min(np.abs(self.base[2][index])) > 1e-9, "singular joint transform")
            for child in node.get("children", []):
                visit(child, index, depth + 1)

        for k in scene["nodes"]:
            visit(k, -1, 0)
        self.order = np.array(order, np.int32)
        self.base[1][:] = normalize(self.base[1])
        self.prepare_shapes(doc, order)
        self.animation_samples = 0
        self.clips = {}
        for i, anim in enumerate(doc.get("animations", [])):
            name = anim.get("name") or f"clip-{i}"
            require(
                isinstance(name, str) and name not in self.clips and len(name) <= 256,
                "clip name must be unique and at most 256 characters",
            )
            self.clips[name] = Animation(model, self, anim)

        palettes = {}
        joint_ids = []
        inverse = []
        indices = []
        influences = []
        cursor = 0
        for i in order:
            node = self.nodes[i]
            if "mesh" not in node:
                continue
            skin_idx = node.get("skin")
            if skin_idx is not None:
                if skin_idx not in palettes:
                    skin = take(doc["skins"], skin_idx)
                    joints = skin["joints"]
                    count = len(joints)
                    require(1 <= count <= 1024 and len(set(joints)) == count, "invalid joint palette")
                    require(all(type(j) is int and j in self.active for j in joints), "inactive skin joint")
                    if "inverseBindMatrices" in skin:
                        binds = floats(model, skin["inverseBindMatrices"], 16)
                        require(len(binds) >= count, "missing inverse bind matrices")
                        binds = binds[:count].reshape(-1, 4, 4).transpose(0, 2, 1)
                        require(
                            np.allclose(binds[:, 3, :], [0, 0, 0, 1])
                            and np.all(np.abs(np.linalg.det(binds[:, :3, :3])) > 1e-15),
                            "invalid inverse bind matrix",
                        )
                    else:
                        binds = np.tile(np.eye(4), (count, 1, 1))
                    palettes[skin_idx] = (len(joint_ids), count)
                    joint_ids.extend(joints)
                    inverse.extend(binds)
                offset, limit = palettes[skin_idx]
            else:
                offset = len(joint_ids)
                joint_ids.append(i)
                inverse.append(np.eye(4))
            require(len(joint_ids) <= 8192, "excessive total joint palette")
            for primitive in take(doc["meshes"], node["mesh"])["primitives"]:
                attr = primitive["attributes"]
                used_rows = model.add(primitive, np.eye(4), actor=True)
                total = len(model.parts[-1][0])
                self.load_shapes(i, primitive, cursor, total)
                cursor += total
                if skin_idx is None:
                    require(
                        not any(k.startswith(("JOINTS_", "WEIGHTS_")) for k in attr),
                        "unbound skinned primitive",
                    )
                    joints = np.zeros((total, 4), np.int32)
                    weights = np.zeros((total, 4), np.float32)
                    weights[:, 0] = 1
                else:
                    js = []
                    ws = []
                    for slot in range(2):
                        ka, kb = "JOINTS_" + str(slot), "WEIGHTS_" + str(slot)
                        if slot and ka not in attr and kb not in attr:
                            break
                        require(ka in attr and kb in attr, "provide matching JOINTS and WEIGHTS")
                        ja = take(doc["accessors"], attr[ka])
                        wa = take(doc["accessors"], attr[kb])
                        require(
                            ja["componentType"] in (5121, 5123), "joint indices must be bytes or shorts"
                        )
                        require(
                            wa["componentType"] == 5126
                            or (wa["componentType"] in (5121, 5123) and wa.get("normalized")),
                            "normalized unsigned weights or floats required",
                        )
                        js.append(model.array(attr[ka], (4,), True))
                        ws.append(model.array(attr[kb], (4,)))
                    require(
                        not any(
                            k.startswith(("JOINTS_", "WEIGHTS_")) and k.rsplit("_", 1)[1] not in ("0", "1")
                            for k in attr
                        ),
                        "at most 8 joint influences",
                    )
                    joints = np.hstack(js).astype(np.int32)
                    weights = np.hstack(ws)
                    require(joints.max() < limit, "joint index outside skin")
                    count = take(doc["accessors"], attr["POSITION"])["count"]
                    require(
                        len(joints) == len(weights) == count, "joint, weight and position lengths differ"
                    )
                    if used_rows is not None:
                        joints, weights = joints[used_rows], weights[used_rows]
                    elif "NORMAL" not in attr:
                        ix = (
                            model.array(primitive["indices"], (1,), True).ravel()
                            if "indices" in primitive
                            else np.arange(total)
                        )
                        joints, weights = joints[ix], weights[ix]
                    require(
                        len(weights) == total and np.all(weights >= 0) and np.all(weights <= 1.0001),
                        "invalid weights or length",
                    )
                    sums = weights.sum(1, keepdims=True)
                    require(np.all(sums > 1e-8), "empty vertex weights")
                    weights = weights / sums
                indices.append(joints + offset)
                influences.append(weights)
        require((palettes or self.targets) and model.parts, "no skin or morphs in the active scene")
        self.skinned = bool(palettes)
        self.joints = np.array(joint_ids, np.int32)
        self.inverse = np.asarray(inverse)
        width = max(a.shape[1] for a in influences)

        def pack(values, dtype):
            return np.concatenate([np.pad(a, ((0, 0), (0, width - a.shape[1]))) for a in values]).astype(
                dtype
            )

        self.index = pack(indices, np.int32)
        self.weight = pack(influences, np.float32)
        self.bind = np.ascontiguousarray(
            np.concatenate([np.c_[v, n] for v, _, n, *_ in model.parts]), dtype=np.float32
        )
        self.bones = sorted(
            {
                self.nodes[k].get("name") or f"node-{k}"
                for base, count in palettes.values()
                for k in joint_ids[base : base + count]
            }
        )
        # The weighted sum is inside the union's bounding box if every weight is nonnegative.
        low = np.full((len(joint_ids), 3), np.inf)
        high = -low.copy()
        for slot in range(self.index.shape[1]):
            used = self.weight[:, slot] > 0
            points = self.bind[used, :3]
            joints = self.index[used, slot]
            np.minimum.at(low, joints, points)
            np.maximum.at(high, joints, points)
        self.valid = np.isfinite(low[:, 0])
        self.centers = ((high[self.valid] + low[self.valid]) * 0.5)[:, :, None]
        self.extents = ((high[self.valid] - low[self.valid]) * 0.5)[:, :, None]

    def prepare_shapes(self, doc, order):
        """Flatten target weights per mesh instance, including node overrides."""
        self.targets = {}
        self.labels = {}
        self.shape_parts = []
        self.flat_parts = []
        self.shape_vertices = 0
        defaults = []
        for i in order:
            node = self.nodes[i]
            if "mesh" not in node:
                continue
            mesh = take(doc["meshes"], node["mesh"])
            counts = {len(p.get("targets", [])) for p in mesh["primitives"]}
            require(len(counts) == 1, "all primitives of a mesh need matching morph counts")
            total = counts.pop()
            require(total <= 512 and total + len(defaults) <= 16384, "too many morph targets")
            for source in [mesh, node]:
                if "weights" in source:
                    vector(source["weights"], total)
            if not total:
                continue
            extra = mesh.get("extras")
            names = extra.get("targetNames") if isinstance(extra, dict) else None
            if names is None:
                names = [f"target-{j}" for j in range(total)]
            require(
                isinstance(names, list)
                and len(names) == total
                and all(isinstance(k, str) and 0 < len(k) <= 256 for k in names)
                and len(set(names)) == total,
                "provide distinct mesh target names",
            )
            self.labels[i] = names
            self.targets[i] = np.arange(len(defaults), len(defaults) + total, dtype=np.int32)
            defaults.extend(node.get("weights", mesh.get("weights", [0.0] * total)))
        self.base += (np.asarray(defaults, dtype=np.float64),)
        self.shape_limits = np.zeros((len(defaults), 3))
        require(np.max(np.abs(self.base[3]), initial=0.0) <= 32.0, "excessive default morph weight")

    def load_shapes(self, node, prim, start, count):
        model = self.model
        attr = prim["attributes"]
        flat = "NORMAL" not in attr
        if flat:
            self.flat_parts.append(slice(start, start + count))
        if node not in self.targets:
            return
        n = take(model.data["accessors"], attr["POSITION"])["count"]
        ix = model.array(prim["indices"], (1,), True).ravel() if flat and "indices" in prim else None
        for slot, entry in zip(self.targets[node], prim["targets"]):
            self.shape_vertices += max(n, count)
            require(self.shape_vertices <= 16_000_000, "morph target memory budget exceeded")
            require(
                entry and set(entry) <= {"NORMAL", "POSITION", "TANGENT"}, "unsupported morph attributes"
            )
            change = np.zeros((count, 6), np.float32)
            for field, ref in entry.items():
                a = take(model.data["accessors"], ref)
                require(
                    a["componentType"] == 5126 and a["count"] == n, "invalid morph delta length or type"
                )
                require(field in attr, "morph attribute missing from base primitive")
                delta = model.array(ref, (3,), morph=True)
                require(np.max(np.abs(delta)) <= 1e5, "excessive morph offset")
                if field == "TANGENT":
                    continue  # tangents are reconstructed from the deformed surface and UVs
                pos = 0 if field == "POSITION" else 3
                change[:, pos : pos + 3] = delta[ix] if ix is not None else delta
            self.shape_limits[slot] = np.maximum(self.shape_limits[slot], np.abs(change[:, :3]).max(0))
            active = np.flatnonzero((change != 0).any(1)).astype(np.int32)
            if len(active):
                self.shape_parts.append((int(slot), active + start, np.ascontiguousarray(change[active])))

    def world(self, trs):
        t, r, s = trs[:3]
        local = np.tile(np.eye(4), (len(self.nodes), 1, 1))
        local[:, :3, 3] = t
        local[:, :3, :3] = Rotation.from_quat(r).as_matrix() * s[:, None, :]
        for k, m in self.constants.items():
            local[k] = m
        return compose_chain(local, self.order, self.parents)

    def describe(self):
        return dict(
            skinned=self.skinned,
            morphs=[
                dict(node=(self.nodes[k].get("name") or f"node-{k}"), targets=v)
                for k, v in self.labels.items()
            ],
            joints=self.bones,
            influences=self.weight.shape[1],
            clips={k: round(v.duration, 6) for k, v in self.clips.items()},
        )


@njit(cache=True)
def deform(bind, indices, weights, transforms, out):
    """Blended affine transforms and inverse-transposed normals. Keep UVs and PBR fields."""
    m = np.empty((3, 4), np.float32)
    for i in range(len(bind)):
        for a in range(3):
            for b in range(4):
                m[a, b] = 0.0
        for slot in range(indices.shape[1]):
            w = weights[i, slot]
            if w <= 0:
                continue
            k = indices[i, slot]
            for a in range(3):
                for b in range(4):
                    m[a, b] += w * transforms[k, a, b]
        for a in range(3):
            out[i, a] = m[a, 3] + m[a, 0] * bind[i, 0] + m[a, 1] * bind[i, 1] + m[a, 2] * bind[i, 2]
        det = 0.0
        length = 0.0
        for a in range(3):
            x = (a + 1) % 3
            y = (a + 2) % 3
            i0 = m[x, 1] * m[y, 2] - m[x, 2] * m[y, 1]
            i1 = m[x, 2] * m[y, 0] - m[x, 0] * m[y, 2]
            i2 = m[x, 0] * m[y, 1] - m[x, 1] * m[y, 0]
            if a == 0:
                det = m[0, 0] * i0 + m[0, 1] * i1 + m[0, 2] * i2
            q = i0 * bind[i, 3] + i1 * bind[i, 4] + i2 * bind[i, 5]
            length += q * q
            out[i, a + 3] = q
        if length > 1e-24:
            factor = (-1.0 if det < 0 else 1.0) / math.sqrt(length)
            for a in range(3):
                out[i, a + 3] *= factor
        else:
            for a in range(3):
                out[i, a + 3] = bind[i, a + 3]


@njit(cache=True)
def accumulate_shape(result, indices, changes, gain):
    for i, k in enumerate(indices):
        for j in range(6):
            result[k, j] += changes[i, j] * gain


class Track:
    def __init__(self, expr):
        self.time = np.array([k.frame for k in expr.keys])
        self.values = np.array([k.value for k in expr.keys])
        self.mode = expr.interpolation

    def at(self, frame):
        end = int(self.time.searchsorted(frame, side="right"))
        if not end:
            return self.values[0]
        if end == len(self.time) or self.mode == "step":
            return self.values[end - 1]
        u = (frame - self.time[end - 1]) / (self.time[end] - self.time[end - 1])
        if self.mode == "smooth":
            u = u * u * (3 - 2 * u)
        return self.values[end - 1] * (1 - u) + self.values[end] * u


class Player:
    """One clock per instance, independent of the order in which frames are requested."""

    def __init__(self, skin, spec, fps, *, drive=None):
        self.skin = skin
        self.spec = spec
        self.fps = fps
        self.drive = drive
        self.performer = (
            Performer(skin, spec.performance, fps, spec.scale) if spec.performance is not None else None
        )
        for cue in spec.cues:
            require(cue.clip in skin.clips, f"unknown clip {cue.clip!r}, available {sorted(skin.clips)}")
            if cue.stride_m is not None:
                require(
                    drive is not None and skin.clips[cue.clip].duration > 0,
                    "stride_m needs a forward path and a nonempty clip",
                )
        self.starts = np.array([cue.frame for cue in spec.cues])
        self.turns = {}
        if spec.turns:
            from .motion import TimedPath

            for name, path in spec.turns.items():
                ids = skin.names.get(name, ())
                require(len(ids) == 1 and name in skin.bones, f"missing or ambiguous joint {name!r}")
                require(ids[0] not in skin.constants, f"{name}: joint turns require TRS")
                self.turns[name] = (ids[0], TimedPath(path.keys))
        self.sockets = {}
        for name, specification in spec.sockets.items():
            ids = skin.names.get(specification.joint, ())
            require(len(ids) == 1, f"missing or ambiguous socket joint {specification.joint!r}")
            self.sockets[name] = (ids[0], specification.follow)
        self.tracks = {}
        self.channels = None
        for expr in spec.expressions:
            ids = skin.names.get(expr.node, ())
            require(
                len(ids) == 1 and ids[0] in skin.targets, f"missing or ambiguous morph node {expr.node!r}"
            )
            node = ids[0]
            names = skin.labels[node]
            require(
                expr.target in names, f"unknown morph {expr.target!r} on {expr.node!r}, available {names}"
            )
            slot = int(skin.targets[node][names.index(expr.target)])
            require(slot not in self.tracks, "duplicate expression channel")
            self.tracks[slot] = Track(expr)
        self.shape_scratch = np.empty_like(skin.bind) if skin.shape_parts else None
        self.time = None
        self.current = None

    def _time(self, cue, frame):
        animation = self.skin.clips[cue.clip]
        if cue.stride_m is not None:

            def z(t):
                return self.drive(min(max(t, self.drive.x[0]), self.drive.x[-1]))[2]

            local = cue.offset_s + (z(frame) - z(cue.frame)) * animation.duration / cue.stride_m
        else:
            local = cue.offset_s + (frame - cue.frame) * cue.speed / self.fps
        if cue.loop and animation.duration > 0:
            return local % animation.duration
        return min(animation.duration, max(0, local))

    def _sample(self, cue, frame):
        animation = self.skin.clips[cue.clip]
        local = self._time(cue, frame)
        trs = tuple(a.copy() for a in self.skin.base)
        animation.apply(local, trs)
        return trs

    def _angles(self, frame):
        for name, (node, path) in self.turns.items():
            yield name, node, path(min(max(frame, path.x[0]), path.x[-1]))[3:]

    def sample(self, frame):
        if self.time == frame:
            return self.current
        cues = self.spec.cues
        if not cues:
            trs = self.skin.base
        else:
            index = max(0, int(self.starts.searchsorted(frame, side="right")) - 1)
            cue = cues[index]
            trs = self._sample(cue, frame)
            dt = frame - cue.frame
            if index > 0 and dt < cue.blend:
                a = self._sample(cues[index - 1], frame)
                u = dt / cue.blend
                u = u * u * (3.0 - 2.0 * u)
                trs = (
                    a[0] + u * (trs[0] - a[0]),
                    slerp(a[1], trs[1], u),
                    a[2] + u * (trs[2] - a[2]),
                    a[3] + u * (trs[3] - a[3]),
                )
        if self.turns:
            # Apply in joint-local space after blending. Multiple actors share the bind pose.
            rot = trs[1].copy()
            for _, node, angles in self._angles(frame):
                delta = Rotation.from_euler("xyz", angles, degrees=True)
                rot[node] = (Rotation.from_quat(rot[node]) * delta).as_quat()
            trs = (trs[0], rot, trs[2], trs[3])
        weights = trs[3].copy()
        if self.performer is not None:
            self.performer.blink(frame, weights)
        for slot, track in self.tracks.items():
            weights[slot] = track.at(frame)
        require(
            np.isfinite(weights).all() and np.max(np.abs(weights), initial=0.0) <= 32.0,
            "excessive morph weight",
        )
        world = self.performer.world(frame) if self.performer is not None else self.skin.world(trs)
        require(
            np.isfinite(world).all() and np.max(np.abs(world)) <= 1e10,
            "non-finite or excessive joint transform",
        )
        palette = world[self.skin.joints] @ self.skin.inverse
        palette[:, :3, :] *= self.spec.scale
        require(
            np.isfinite(palette).all() and np.max(np.abs(palette)) <= 1e10, "excessive skinning transform"
        )
        sockets = {}
        for key, (n, mode) in self.sockets.items():
            matrix = np.eye(4)
            matrix[:3, 3] = world[n, :3, 3] * self.spec.scale
            if mode == "pose":
                # Follow only translation and rotation. Ray instances must stay rigid.
                u, _, v = np.linalg.svd(world[n, :3, :3])
                if np.linalg.det(u @ v) < 0:
                    u[:, -1] *= -1
                matrix[:3, :3] = u @ v
            sockets[key] = matrix
        self.channels = weights
        self.current = (np.ascontiguousarray(palette, dtype=np.float32), sockets)
        self.time = frame
        return self.current

    def bounds(self, frame):
        palette = self.sample(frame)[0][self.skin.valid, :3, :]
        center = (palette[:, :, :3] @ self.skin.centers)[:, :, 0] + palette[:, :, 3]
        spread = (np.abs(self.channels) @ self.skin.shape_limits).reshape(1, 3, 1)
        extent = (np.abs(palette[:, :, :3]) @ (self.skin.extents + spread))[:, :, 0]
        return (center - extent).min(0) - 0.0002, (center + extent).max(0) + 0.0002

    def vertices(self, frame, dst):
        palette = self.sample(frame)[0]
        bind = self.skin.bind
        if self.shape_scratch is not None:
            bind = self.shape_scratch
            bind[:] = self.skin.bind
            # glTF applies the weighted displacements before skinning.
            for slot, indices, changes in self.skin.shape_parts:
                if (gain := self.channels[slot]) != 0:
                    accumulate_shape(bind, indices, changes, np.float32(gain))
        deform(bind, self.skin.index, self.skin.weight, palette, dst)
        for part in self.skin.flat_parts:
            faces = dst[part]
            normals = np.cross(faces[1::3, :3] - faces[0::3, :3], faces[2::3, :3] - faces[0::3, :3])
            norm = np.linalg.norm(normals, axis=1, keepdims=True)
            normals = np.divide(normals, norm, out=faces[0::3, 3:6].copy(), where=norm > 1e-12)
            faces[:, 3:6] = np.repeat(normals, 3, axis=0)

    def state(self, frame):
        shapes = {}
        if self.turns:
            shapes["turns"] = {name: v.tolist() for name, _, v in self._angles(frame)}
        if self.skin.targets:
            self.sample(frame)
            shapes["morphs"] = [
                dict(
                    node=self.skin.nodes[i].get("name") or f"node-{i}",
                    values={
                        name: float(self.channels[j])
                        for name, j in zip(self.skin.labels[i], targets)
                        if self.channels[j] != 0
                    },
                )
                for i, targets in self.skin.targets.items()
            ]
        if self.performer is not None:
            self.sample(frame)
            return dict(performance=self.performer.state, **shapes)
        if not self.spec.cues:
            return dict(rest=True, **shapes)
        index = max(0, int(self.starts.searchsorted(frame, side="right")) - 1)
        cue = self.spec.cues[index]
        local = self._time(cue, frame)
        return dict(
            clip=cue.clip,
            time_s=float(local),
            **shapes,
            blend_from=self.spec.cues[index - 1].clip if index and frame < cue.frame + cue.blend else None,
        )
