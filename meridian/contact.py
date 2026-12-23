"""Persistent barycentric marks on the same triangles used for rendering."""

import re
from hashlib import sha256
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, field_validator, model_validator

from .io import digest
from .skin import accumulate_shape, deform
from .spec import Name, Record

Weight = Annotated[float, Field(ge=0, le=1, strict=True)]


class Pin(Record):
    """The side facing the picking camera defines positive height."""

    object: Name
    triangle: int = Field(ge=0, strict=True)
    weights: tuple[Weight, Weight, Weight]
    side: Literal[-1, 1]
    mesh_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("weights", mode="before")
    @classmethod
    def json_numbers(cls, value):
        # The YAML reader retains 1e-06 as text. Accept JSON's exponent form
        # when the exact inspection result is sent back as a rule.
        if isinstance(value, (list, tuple)):
            return tuple(
                float(x) if isinstance(x, str) and re.fullmatch(r"[0-9]+[eE][+-]?[0-9]+", x) else x
                for x in value
            )
        return value

    @field_validator("side", mode="before")
    @classmethod
    def integer_side(cls, value):
        if type(value) is not int:
            raise ValueError("use +1 or -1 to choose the support side")
        return value

    @model_validator(mode="after")
    def barycentric(self):
        if abs(sum(self.weights) - 1) > 1e-6:
            raise ValueError("use barycentric weights summing to one")
        return self


def fingerprint(project, name):
    """Pose, material substitution and camera edits must not invalidate an anchor."""
    mesh = project.nodes[name]
    topology = sha256(np.ascontiguousarray(mesh.f, dtype="<u4")).hexdigest()
    player = project.rig.actors.get(name)
    if player is None:
        source = sha256(np.ascontiguousarray(mesh.v[:, :3], dtype="<f4")).hexdigest()
    else:
        # Project.compile has already put frame zero into mesh.v. Identify the
        # immutable file and its unit conversion, independent of the edit.
        source = (project.refs[player.spec.source]["sha256"], player.spec.scale)
    return digest("pin-v1", mesh.name, topology, source)


def pick(name, face, weights, corners, normal, signature):
    a, b, c = np.asarray(corners, dtype=np.float64)
    sign = 1 if np.cross(b - a, c - a) @ normal >= 0 else -1
    w = np.clip(weights, 0, 1)
    return Pin(
        object=name, triangle=face, weights=w / w.sum(), side=sign, mesh_sha256=signature
    ).model_dump(mode="json")


class Subset:
    """Apply the film kernels to just the vertices of the tracked faces."""

    def __init__(self, player, faces, triangles):
        self.player = player
        skin = player.skin
        ids = sorted(triangles)
        vertices, inverse = np.unique(faces[ids].ravel(), return_inverse=True)
        self.faces = dict(zip(ids, inverse.reshape(-1, 3), strict=True))
        self.base = skin.bind[vertices]
        self.indices = skin.index[vertices]
        self.weights = skin.weight[vertices]
        self.changes = []
        # Each shape part stores sorted non-zero vertex IDs. A binary search
        # keeps cost proportional to the marked region even on dense faces.
        for slot, active, changes in skin.shape_parts:
            rows = np.minimum(np.searchsorted(active, vertices), len(active) - 1)
            use = np.flatnonzero(active[rows] == vertices).astype(np.int32)
            if len(use):
                self.changes.append((slot, use, changes[rows[use]]))
        self.bind = np.empty_like(self.base)
        self.dst = np.empty_like(self.base)
        self.frame = None

    def positions(self, triangle, frame):
        if self.frame != frame:
            palette = self.player.sample(frame)[0]
            self.bind[:] = self.base
            for slot, indices, changes in self.changes:
                if (gain := self.player.channels[slot]) != 0:
                    accumulate_shape(self.bind, indices, changes, np.float32(gain))
            deform(self.bind, self.indices, self.weights, palette, self.dst)
            self.frame = frame
        return self.dst[self.faces[triangle], :3]


class Surfaces:
    """One read-only mesh and at most one scratch deformation per actor and time."""

    def __init__(self, project):
        project.compile()
        self.project = project
        self.signatures = {}
        self.scratch = {}
        self.faces = {}

    def check(self, pin):
        obj = pin.object
        if obj not in self.project.nodes or obj in self.project.rig.plates:
            raise ValueError(f"{obj}: a contact pin needs a scene mesh or skinned actor")
        if obj not in self.signatures:
            self.signatures[obj] = fingerprint(self.project, obj)
        if pin.mesh_sha256 != self.signatures[obj]:
            raise ValueError(f"{obj}: contact mesh changed. Pick the surface again with inspect --pixel")
        if pin.triangle >= len(self.project.nodes[obj].f):
            raise ValueError(f"{obj}: missing contact triangle {pin.triangle}")

        if obj in self.project.rig.actors:
            registered = self.faces.setdefault(obj, set())
            if pin.triangle not in registered:
                registered.add(pin.triangle)
                self.scratch.pop(obj, None)

    def sample(self, pin, frame, poses):
        obj = pin.object
        mesh = self.project.nodes[obj]
        player = self.project.rig.actors.get(obj)
        if player is None:
            corners = mesh.v[mesh.f[pin.triangle], :3]
        else:
            if obj not in self.scratch:
                self.scratch[obj] = Subset(player, mesh.f, self.faces[obj])
            corners = self.scratch[obj].positions(pin.triangle, frame)
        pose = poses[obj]
        xyz = corners @ pose[:3, :3].astype(float).T + pose[:3, 3]
        a, b, c = xyz
        x = b - a
        n = np.cross(x, c - a)
        length = np.linalg.norm(n)
        if not np.isfinite(xyz).all() or length < 1e-12:
            raise ValueError(f"{obj}: degenerate contact triangle {pin.triangle} at frame {frame}")
        x /= np.linalg.norm(x)
        n *= pin.side / length
        at = (np.array(pin.weights) / sum(pin.weights)) @ xyz
        return at, np.array([x, np.cross(n, x), n])


class Contact:
    """Track a point in the moving frame of a second triangle, including skin and morphs."""

    def __init__(self, surfaces, rule):
        surfaces.check(rule.point)
        surfaces.check(rule.support)
        self.surfaces = surfaces
        self.rule = rule
        self.start = None
        self.extrema = {}
        self.trace = {}
        self.stride = max(1, (rule.stop - rule.start + 255) // 256)

    def measure(self, edit_frame, frame, poses):
        point, _ = self.surfaces.sample(self.rule.point, frame, poses)
        support, basis = self.surfaces.sample(self.rule.support, frame, poses)
        rel = basis @ (point - support)
        if self.start is None:
            self.start = rel[:2].copy()
        height = float(rel[2])
        dx, dy = rel[:2] - self.start
        slip = float(np.hypot(dx, dy))
        sample = dict(
            frame=edit_frame, source_frame=frame, offset_m=[float(dx), float(dy)], signed_gap_m=height
        )
        if (edit_frame - self.rule.start) % self.stride == 0 or edit_frame == self.rule.stop - 1:
            self.trace[edit_frame] = sample
        values = dict(
            distance_m=float(np.linalg.norm(rel)),
            gap_m=abs(height),
            penetration_m=max(0.0, -height),
            slip_m=slip,
        )
        value = values[self.rule.metric]
        for label, score in (
            ("highest", value),
            ("lowest", -value),
            ("front", height),
            ("back", -height),
            ("drift", slip),
        ):
            if label not in self.extrema or score > self.extrema[label][0]:
                self.extrema[label] = (
                    score,
                    dict(
                        **sample,
                        point_m=point.tolist(),
                        support_m=support.tolist(),
                        normal=basis[2].tolist(),
                        **values,
                    ),
                )
        return value

    def report(self):
        report = {key: pair[1] for key, pair in self.extrema.items()}
        for entry in report.values():
            self.trace[entry["frame"]] = {
                k: entry[k] for k in ("frame", "source_frame", "offset_m", "signed_gap_m")
            }
        report.update(path=[self.trace[i] for i in sorted(self.trace)], stride=self.stride)
        return report


def chart(test):
    """Two equal-scale tangent axes and a signed side view in the support frame."""
    data = test["contact"]
    rule = test["rule"]
    path = data["path"]
    radius = rule.get("maximum", 0) if rule["metric"] == "slip_m" else 0
    peak = data["drift"]
    length = max(peak["slip_m"], 0.001, radius)
    depth = max(abs(data["back"]["signed_gap_m"]), abs(data["front"]["signed_gap_m"]), 0.001)
    a, b = rule["start"], rule["stop"] - 1

    def top(row):
        x, y = row["offset_m"]
        return 116 + 82 * x / length, 125 - 82 * y / length

    def side(row):
        u = (row["frame"] - a) / (b - a) if a != b else 0.5
        return 277 + 460 * u, 125 - 74 * row["signed_gap_m"] / depth

    def line(mapping):
        return " ".join("%.2f,%.2f" % mapping(p) for p in path)

    def dot(mapping, row, color):
        x, y = mapping(row)
        return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="{color}"><title>F{row["frame"]} · Quelle {row["source_frame"]}</title></circle>'

    limit = (
        f'<circle cx="116" cy="125" r="{82 * radius / length:.3f}" stroke="#f4b474" stroke-dasharray="4 3" fill="none"/>'
        if radius
        else ""
    )
    return f"""<svg class="map" role="img" aria-label="Versatz auf der Auflage und Höhe über der Zeit" viewBox="0 0 770 244" font-family="monospace" font-size="13">
    <g fill="#e1e9ee"><text x="20" y="24">Versatz · Draufsicht</text><text x="277" y="24">Höhe über der Auflage</text></g>
    <g stroke="#465b6c" stroke-width="1"><path d="M25 125H207 M116 40V210 M277 125H737 M277 46V204"/><circle fill="none" cx="116" cy="125" r="82"/></g>
    {limit}
    <g stroke="#7ee3ca" stroke-width="2" fill="none"><polyline points="{line(top)}"/><polyline points="{line(side)}"/></g>
    {dot(top, path[0], "#ffffff")}{dot(top, peak, "#ffb071")}
    {dot(side, data["front"], "#ffb071")}{dot(side, data["back"], "#ffb071")}
    <g fill="#b3c5d0"><text x="116" y="230" text-anchor="middle">Radius {1000 * length:.3g} mm</text>
    <text x="266" y="55" text-anchor="end">+{1000 * depth:.3g}</text><text x="266" y="129" text-anchor="end">0 mm</text>
    <text x="266" y="202" text-anchor="end">−{1000 * depth:.3g}</text>
    <text x="277" y="230">F{a}</text><text x="737" y="230" text-anchor="end">F{b}</text>
    <text x="507" y="230" text-anchor="middle">Größter Versatz bei F{peak["frame"]}</text></g></svg>"""
