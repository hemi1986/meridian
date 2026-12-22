"""Metric surface kernel, derived from The Last Ride. Right handed, +Y up, +Z out.
All calls inside one build run on a single thread. Workers own separate processes.
"""

import contextlib
import random
from contextvars import ContextVar
from functools import lru_cache
from math import *

import mapbox_earcut
import numpy as np
from scipy.interpolate import CubicSpline

WHITE = "ffffff"
V = lambda *xyz: np.array(xyz, dtype=float)
X, Y, Z = np.eye(3)
O = X * 0.0
rad = lambda a: V(sin(a), 0, cos(a))
tanx = lambda a: V(cos(a), 0, -sin(a))


def RX(a):
    return np.array([[1.0, 0, 0], [0, cos(a), -sin(a)], [0, sin(a), cos(a)]])


def RY(a):
    return np.array([[cos(a), 0, sin(a)], [0, 1, 0], [-sin(a), 0, cos(a)]])


def RZ(a):
    return np.array([[cos(a), -sin(a), 0], [sin(a), cos(a), 0], [0, 0, 1.0]])


def unit(d):
    return d / np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-10)


def basis(d, up=Y):
    i = unit(np.array(d))
    if abs(i @ up) > 0.998:
        up = Z if abs(i[2]) < 0.9 else X
    k = unit(np.cross(i, up))
    return np.array([i, np.cross(k, i), k]).T


def seed(n):
    random.seed(n)
    np.random.seed(n)


rr = random.uniform
pick = random.choice


def rgb(v):
    if type(v) == str:
        return np.frombuffer(bytes.fromhex(v.lstrip("#")), np.uint8).astype(float) / 255.0
    return np.array(v, dtype=float) * np.ones(3)


def tint(v, b):
    return rgb(v) * b


def boxnorm(A):
    return np.array(A).reshape(-1, 3)


def colorvar(v, b=0.12):
    return tint(v, rr(1 - b, 1 + b))


@lru_cache(None)
def quads(nx, ny):
    a = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)[:-1, :-1].ravel()
    return (a[:, None] + np.array([0, 1, nx + 1, 0, nx + 1, nx], np.int32)).reshape(-1, 3)


@lru_cache(None)
def griduv(nx, ny):
    return np.stack(np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)), axis=-1)


def gridsurface(g):
    v = np.gradient(g, axis=0)
    u = np.gradient(g, axis=1)
    return unit(np.cross(u, v))


def coord(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


def framepoint(v):
    return (np.array(v) @ world.R.T) + world.t


class Geometry:
    def __init__(self):
        self.R = np.eye(3)
        self.t = O * 0
        self.groups = {}
        self.active = "base"

    @contextlib.contextmanager
    def transform(self, t=O, R=None, scale=1.0):
        a, b = self.R, self.t
        self.t = a @ t + b
        self.R = (a if R is None else a @ R) * scale
        try:
            yield
        finally:
            self.R, self.t = a, b

    @contextlib.contextmanager
    def group(self, name):
        old = self.active
        self.active = name
        try:
            yield
        finally:
            self.active = old

    def emit(self, p, f, n, m, c, u, flip=False):
        p = np.asarray(p, dtype=float).reshape(-1, 3)
        f = np.asarray(f, np.int32).reshape(-1, 3)
        n = np.broadcast_to(np.asarray(n).reshape(-1, 3), p.shape)
        v = np.empty((len(p), 12), np.float32)
        v[:, :3] = p @ self.R.T + self.t
        v[:, 3:6] = n @ self.R.T
        v[:, 6:8] = np.asarray(u).reshape(-1, 2)
        v[:, 8:11] = rgb(c).reshape(-1, 3)
        v[:, 11] = m
        if (np.linalg.det(self.R) < 0) ^ flip:
            f = f[:, ::-1]
        if flip:
            v[:, 3:6] *= -1
        self.groups.setdefault(self.active, []).append((v, f))

    def reuse(self, template, colors=None):
        v, f = template
        v = v.copy()
        v[:, :3] = v[:, :3] @ self.R.T + self.t
        v[:, 3:6] = v[:, 3:6] @ self.R.T
        if colors is not None:
            colors(v)
        self.groups.setdefault(self.active, []).append((v, f if np.linalg.det(self.R) > 0 else f[:, ::-1]))

    def pop(self, name):
        return merge(self.groups.pop(name))


def merge(parts):
    sizes = np.cumsum([0] + [len(v) for v, f in parts], dtype=np.int32)
    return np.vstack([v for v, f in parts]), np.vstack([f + o for (v, f), o in zip(parts, sizes)])


world = Geometry()
tr = world.transform
grp = world.group
emit = world.emit


def grid(p, m, c=WHITE, uv=None, n=None, flip=False):
    p = np.asarray(p)
    h, w = p.shape[:2]
    if uv is None:
        uv = griduv(w, h)
    if n is None:
        n = gridsurface(p)
    emit(p, quads(w, h), n, m, c, uv, flip)


def panel(center, right, up, m, c=WHITE, scale=1.0, uv=None, step=0, flip=False):
    # right and up are full edge vectors
    a, b = np.array(right), np.array(up)
    w, h = np.linalg.norm(a), np.linalg.norm(b)
    nx, ny = (max(2, 1 + ceil(w / step)), max(2, 1 + ceil(h / step))) if step else (2, 2)
    u = griduv(nx, ny)
    p = center + (u[:, :, [0]] - 0.5) * a + (u[:, :, [1]] - 0.5) * b
    if uv is None:
        uv = (rr(0, 1), rr(0, 1), w / scale, h / scale)
    grid(p, m, c, uv[:2] + u * uv[2:], unit(np.cross(a, b)), flip)


def sheet(center, w, h, m, c=WHITE, **kw):
    panel(center, X * w, Y * h, m, c, **kw)


def grid_box(center, size, m, c=WHITE, scale=1.0, step=0, axis=1, uv0=None, skip=""):
    # axis specifies grain direction (+v). Face tags in pairs xX,yY,zZ.
    p = np.array(center)
    dim = np.array(size)
    axes = np.eye(3) * dim[:, None]
    uv0 = uv0 if uv0 is not None else (rr(0, 1), rr(0, 1))
    for j in range(3):
        ii = (j + 1) % 3
        jj = (j + 2) % 3
        u, v = axes[ii], axes[jj]
        if ii == axis:
            u, v = -v, u
        w, h = np.linalg.norm(u), np.linalg.norm(v)
        for s in (1, -1):
            if "XxYyZz"[2 * j + int(s < 0)] in skip:
                continue
            panel(p + axes[j] * (s * 0.5), u * s, v, m, c, uv=(*uv0, w / scale, h / scale), step=step)


def beam(a, b, w, h, m, c=WHITE, twist=0, scale=1.0, step=0, up=Y):
    a = np.array(a)
    b = np.array(b)
    with tr((a + b) * 0.5, basis(b - a, up) @ RX(twist)):
        box(O, (np.linalg.norm(b - a), h, w), m, c, scale, step, axis=0)


def path_curve(points, count):
    pp = np.asarray(points)
    ab = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pp[:, :3], axis=0), axis=-1))]
    return CubicSpline(ab, pp, bc_type="natural")(np.linspace(0, ab[-1], count))


@lru_cache(None)
def trig(n):
    t = np.linspace(0, tau, n + 1)
    return np.cos(t), np.sin(t)


def tube(points, r, m, c=WHITE, sides=8, scale=1.0, caps=False, up=None, stretched=1.0):
    p = np.asarray(points, dtype=float)
    radii = np.broadcast_to(r, (len(p),))
    tangents = unit(np.gradient(p, axis=0)) if len(p) > 2 else unit(p[[1, 1]] - p[[0, 0]])
    if up is None:
        up = np.eye(3)[np.argmin(np.max(np.abs(tangents), axis=0))]
    b = unit(np.cross(tangents, up))
    a = unit(np.cross(b, tangents))
    co, si = trig(sides)
    dirs = co[None, :, None] * a[:, None, :] + si[None, :, None] * b[:, None, :]
    pts = (
        p[:, None, :] + (dirs + (stretched - 1) * co[None, :, None] * a[:, None, :]) * radii[:, None, None]
    )
    dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    normal = unit(
        dirs
        + (1 / stretched - 1) * co[None, :, None] * a[:, None, :]
        - (np.gradient(radii) / np.maximum(0.00001, np.gradient(dist)))[:, None, None]
        * tangents[:, None, :]
    )
    uv = coord(np.linspace(0, tau * np.max(radii), sides + 1)[None, :], dist[:, None], 0)[
        :, :, :2
    ] / scale + [rr(0, 1), rr(0, 1)]
    grid(pts, m, c, uv, normal)
    if caps:
        for i in [0, -1]:
            if radii[i] <= 0.00001:
                continue
            j = np.arange(1, sides - 1)
            f = np.stack([j * 0, j, j + 1], axis=1)
            emit(
                pts[i, :-1],
                f if i else f[:, ::-1],
                tangents[i] if i else -tangents[i],
                m,
                c,
                np.stack([co[:-1], si[:-1]], axis=1) * radii[i] / scale + 0.5,
            )


def rod(a, b, r, m, c=WHITE, sides=8, step=0, **kw):
    d = np.linalg.norm(np.subtract(b, a))
    n = 2 if not step else max(2, ceil(d / step) + 1)
    tube(np.linspace(a, b, n), r if np.ndim(r) == 0 else np.linspace(*r, n), m, c, sides, **kw)


def rope(points, r, m, c=WHITE, sides=6, density=3, **kw):
    p = path_curve(points, density * (len(points) - 1) + 1)
    tube(
        p,
        np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(r)), r) if np.ndim(r) else r,
        m,
        c,
        sides,
        **kw,
    )


def lathe(center, ry, m, c=WHITE, sides=24, scale=1.0, angle=(0, tau), hard=False):
    ry = np.array(ry)
    t = np.linspace(*angle, sides + 1)
    r = ry[:, 0:1]
    p = center + coord(np.sin(t) * r, ry[:, 1:2], np.cos(t) * r)
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ry, axis=0), axis=-1))]
    uv = coord(t * max(r[:, 0]), arc[:, None], 0)[:, :, :2] / scale
    if hard:
        for i in range(len(ry) - 1):
            grid(p[i : i + 2], m, c, uv[i : i + 2])
    else:
        dr, dy = np.gradient(ry, axis=0).T
        norm = unit(coord(np.sin(t) * dy[:, None], -dr[:, None], np.cos(t) * dy[:, None]))
        grid(p, m, c, uv, norm)


def ring(center, r, width, m, c=WHITE, n=32, s=5, span=(0, tau), scale=1.0):
    t = np.linspace(*span, n + 1)[:, None]
    b = np.linspace(0, tau, s + 1)[None, :]
    nn = coord(np.sin(t) * np.cos(b), np.sin(b), np.cos(t) * np.cos(b))
    p = center + coord(np.sin(t) * r, 0, np.cos(t) * r) + width * nn
    grid(p, m, c, coord(b * width, t * r, 0)[:, :, :2] / scale, nn)


@lru_cache(None)
def ellipsoid(n, h):
    t = np.linspace(0, tau, n + 1)[None, :]
    b = np.linspace(-pi / 2, pi / 2, h + 1)[:, None]
    return coord(np.sin(t) * np.cos(b), np.sin(b), np.cos(t) * np.cos(b)), griduv(n + 1, h + 1)


def ball(center, r, m, c=WHITE, n=10, h=0, scale=1.0, rotation=None):
    if not h:
        h = max(4, n // 2)
    d, uv = ellipsoid(n, h)
    p = np.array(r) * d
    norm = unit(d / np.maximum(0.0001, r))
    if rotation is not None:
        p = p @ rotation.T
        norm = norm @ rotation.T
    r = rgb(r)
    grid(
        np.array(center) + p,
        m,
        c,
        uv * [pi * (r[0] + r[2]) / scale, pi * r[1] / scale] + [rr(0, 0.95), rr(0, 0.95)],
        norm,
    )


def poly(xy, z, thick, m, c=WHITE, scale=1.0, side=None, back=True, uv=None):
    """Extruded simple polygon, front facing local +Z."""
    a = np.asarray(xy, dtype=float)
    if np.linalg.norm(a[0] - a[-1]) < 1e-7:
        a = a[:-1]
    if np.sum(a[:, 0] * np.roll(a[:, 1], -1) - a[:, 1] * np.roll(a[:, 0], -1)) < 0:
        a = a[::-1]
    f = mapbox_earcut.triangulate_float64(a, np.array([len(a)], np.uint32)).astype(np.int32).reshape(-1, 3)
    p = np.c_[a, np.full(len(a), z)]
    tc = (
        a / scale
        if uv is None
        else uv[:2] + (a - a.min(axis=0)) / np.maximum(np.ptp(a, axis=0), 0.0001) * uv[2:]
    )
    emit(p, f, Z, m, c, tc)
    if thick:
        if back:
            emit(p - Z * thick, f[:, ::-1], -Z, m, c, tc)
        p2 = np.roll(p, -1, axis=0)
        u = p2 - p
        vs = np.stack([p - Z * thick, p2 - Z * thick, p, p2], axis=1)
        n = np.broadcast_to(unit(np.cross(u, Z))[:, None, :], vs.shape)
        uvs = (
            griduv(2, 2).reshape(1, 4, 2)
            * np.stack([np.linalg.norm(u, axis=1), np.full(len(a), thick)], axis=-1)[:, None, :]
            / scale
        )
        fs = quads(2, 2)[None, :, :] + 4 * np.arange(len(a))[:, None, None]
        emit(vs, fs, n, side if side is not None else m, c, uvs)


def arc2d(cx, cy, rx, ry, a, b, n):
    t = np.linspace(a, b, n)
    return np.stack([cx + rx * np.cos(t), cy + ry * np.sin(t)], axis=-1)


def oval(cx, cy, rx, ry, z, r, m, c, n=32, s=6, a=0, b=tau):
    p = arc2d(cx, cy, rx, ry, a, b, n + 1)
    tube(np.c_[p, p[:, 0] * 0 + z], r, m, c, s, up=Z)


# Most hardware consists of repeated boxes. Keep flat normals and metric UVs
# while emitting all six faces in one array operation.
@lru_cache(None)
def cube():
    corners = np.array([[-0.5, -0.5], [0.5, -0.5], [-0.5, 0.5], [0.5, 0.5]])
    faces = []
    normals = []
    axis = []
    for j in range(3):
        for sign in [1, -1]:
            n = np.eye(3)[j] * sign
            u, v = np.eye(3)[(j + 1) % 3] * sign, np.eye(3)[(j + 2) % 3]
            faces.append(0.5 * n + corners[:, :1] * u + corners[:, 1:] * v)
            normals.extend([n] * 4)
            axis.extend([[(j + 1) % 3, (j + 2) % 3]] * 4)
    indices = quads(2, 2)[None, :, :] + 4 * np.arange(6, dtype=np.int32)[:, None, None]
    return (
        np.vstack(faces),
        np.array(normals),
        indices.reshape(-1, 3),
        np.tile(corners + 0.5, (6, 1)),
        np.array(axis),
    )


# A zero radius keeps both geometry and the random stream of older recipes.
# The token must be restored even when a nested template raises.
_edge_policy = ContextVar("meridian_edge_policy", default=None)


@contextlib.contextmanager
def finish_edges(millimetres, surfaces):
    token = _edge_policy.set((millimetres * 0.001, surfaces) if millimetres else None)
    try:
        yield
    finally:
        _edge_policy.reset(token)


@lru_cache(maxsize=256)
def _blank(dim, r):
    """Project the six faces onto the Minkowski sum of a smaller box and a ball.

    The central faces retain their exact planes, with circular edge fillets
    and spherical corners. Adjacent patches meet with equal analytic normals.
    """
    half = np.array(dim) * 0.5
    inner = half - r
    k = 2 if r > 0.0035 else 1
    stations = []
    for h, t in zip(half, inner):
        outer = np.linspace(t, h, k + 1)
        mid = [0.0] if t > 0.35 else []
        stations.append(np.r_[-outer[::-1], mid, outer])
    out = []
    for j in range(3):
        a, b = (j + 1) % 3, (j + 2) % 3
        u, v = np.meshgrid(stations[a], stations[b])
        for sign in (-1, 1):
            q = np.empty((*u.shape, 3))
            q[:, :, j] = half[j] * sign
            q[:, :, a] = u * sign
            q[:, :, b] = v
            spine = np.clip(q, -inner, inner)
            n = unit(q - spine)
            pts = spine + r * n
            uv = np.stack([pts[:, :, a] * sign + half[a], pts[:, :, b] + half[b]], axis=-1)
            out.append((pts, n, uv))
    return out


def box(center, size, m, c=WHITE, scale=1.0, step=0, axis=1, uv0=None, skip=""):
    if step or skip:
        return grid_box(center, size, m, c, scale, step, axis, uv0, skip)
    p, n, f, uv, ab = cube()
    dim = np.asarray(size)
    origin = uv0 if uv0 is not None else (rr(0, 1), rr(0, 1))
    policy = _edge_policy.get()
    if policy and m in policy[1] and uv0 is None and np.min(dim) >= 0.004:
        # Keep a generous flat even on thin sheet stock. Explicit UVs,
        # missing faces, stepped panels and non-solid materials are excluded.
        r = min(policy[0], float(np.min(dim)) * 0.18)
        for pts, nn, st in _blank(tuple(dim), r):
            grid(np.asarray(center) + pts, m, c, st / scale + origin, nn)
        return
    emit(np.asarray(center) + dim * p, f, n, m, c, uv * dim[ab] / scale + origin)


def template(draw, *args, **kwargs):
    """Model once at the origin. Place instances with world.reuse(mesh)."""
    a, b = world.R, world.t
    name = "tmp" + str(len(world.groups))
    world.R, world.t = np.eye(3), O
    try:
        with grp(name):
            draw(*args, **kwargs)
        return world.pop(name)
    finally:
        world.R, world.t = a, b
        world.groups.pop(name, None)


def build(draw, master_seed, **parameters):
    if world.groups:
        raise RuntimeError("nested mesh build")
    try:
        seed(master_seed)
        draw(**parameters)
        v, f = world.pop("base")
        if not np.isfinite(v).all() or f.min() < 0 or f.max() >= len(v):
            raise ValueError("invalid vertices or triangle indices")
        # Exclude zero-area caps. Fill collapsed poles with an adjacent normal.
        a, b, c = v[f, :3].transpose(1, 0, 2)
        norms = np.cross(b - a, c - a)
        ok = np.square(norms).sum(axis=1) > 1.0e-17
        bad = np.square(v[:, 3:6]).sum(axis=1) < 1.0e-14
        if bad.any():
            for j in range(3):
                use = ok & bad[f[:, j]]
                v[f[use, j], 3:6] = norms[use]
        v[:, 3:6] = unit(v[:, 3:6])
        v[:, 8:11] = np.clip(v[:, 8:11], 0.0, 1.5)
        return v, f[ok]
    finally:
        world.groups.clear()
