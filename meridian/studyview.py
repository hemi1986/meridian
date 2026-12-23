"""CPU contact prints of a staged rigid design, using its actual lenses and BVH.

Single bounce, sampled sky, rigid surfaces. This is a scouting tool. It
intentionally does not pretend to match the final optical or HDR passes.
"""

import math

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from .generators import finishes as ft
from .geo import rgb, unit
from .io import checksum
from .light import accel, card_data
from .preview_lights import LuminousFaces, hemisphere, strata
from .project import Project
from .studyprint import Imported, Markings, trace_cutouts
from .weather import state

FIELD = np.random.default_rng(952).uniform(-1, 1, (47, 47, 47))


def dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def color(x):
    return np.clip(rgb(x), 0.001, 1) ** 2.2


def response(x):
    x = np.maximum(0, x)
    return np.clip(x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14), 0, 1) ** (1 / 2.2)


def grain(kind, points, uv, shade, footprint):
    # A deliberately cheap, metric indication of scale and grain. The actual
    # coating response belongs to the film renderer.
    x, y, z = points.T
    u, v = uv.T

    # Trilinear material noise, attenuated below a projected pixel.
    def field(scale):
        return map_coordinates(FIELD, points.T * scale, mode="grid-wrap", order=1) * np.exp(
            -footprint * scale * 0.86
        )

    noise = field(59)
    mult = 1 + 0.147 * noise + 0.117 * field(9.7)
    wood = (kind == ft.CEDAR) | (kind == ft.HARDWOOD)
    ridges = np.sin(u * 197 + 1.12 * np.cos(v * 5.9) + 2.85 * np.sin(u * 28.6 + v * 1.24))
    mult[wood] += ((0.117 * ridges + 0.091 * np.sin(u * 514 - ridges * 2.7)) * np.exp(-footprint * 111))[
        wood
    ]
    mat = kind == ft.REED
    mult[mat] += ((0.13 * np.cos(v * 1246) + 0.047 * np.sin(307 * u)) * np.exp(-footprint * 273))[mat]
    organic = np.isin(kind, (ft.SLATE, ft.MOSS, ft.LOAM, ft.TILE_ROOF, 30))
    fractal = 0.29 * field(3.41) + 0.23 * field(23.56)
    mult[organic] += (fractal + 0.20 * noise)[organic]
    return np.clip(shade * mult[:, None], 0, 1.25)


class View:
    def __init__(self, project):
        p = self.p = project
        p.compile()
        if set(p.draws) != {"@world"}:
            raise ValueError("the design contact sheet expects a rigid static set")
        self.env = p.scene.environment
        mesh = p.draws["@world"]
        self.nodes, self.tris, order = accel(mesh, p.cache, p.materials, ordered=True)
        self.emitters = LuminousFaces(self.tris)
        self.v = mesh.v
        keep = ~np.isin(self.v[mesh.f[:, 0], 11], [6, 16])
        self.faces = mesh.f[keep][order]
        self.marks = Markings(mesh, mesh.f[~keep]) if not keep.all() else None
        self.imported = Imported(mesh, self.faces, p.materials) if p.materials else None
        self.sun = unit(np.array(self.env.sun))
        self.light(0)

    def light(self, seconds):
        clock = state(self.env, seconds)
        self.sunlight = clock["sunlight"]
        self.fill = clock["fill"]
        self.ambient = clock["ambient"]
        self.sky = clock["skyColor"] * 1.12 + self.fill * 0.45

    def trace(self, origin, rays, info=None):
        return trace_cutouts(origin, rays, self.nodes, self.tris, self.imported, info)

    def skylight(self, rays):
        return (0.77 + rays[:, 1:2] * 0.26) * self.sky + np.maximum(0, dot(rays, self.sun))[
            :, None
        ] ** 66 * self.sunlight * 0.32

    def reflected(self, origin, rays, receiver=None):
        info = np.full((len(rays), 3), -1.0)
        t, n = self.trace(origin, rays, info)
        illum = self.skylight(rays)
        sel = t < 1400
        shade = self.tris[info[sel, 0].astype(int), :, 3]
        light = (
            self.fill * (0.33 + 0.29 * n[sel, 1:2])
            + np.maximum(0, dot(n[sel], self.sun))[:, None] * self.sunlight * 0.38
        )
        illum[sel] = np.where(shade < 0, -shade, shade * light)
        if receiver is not None and self.emitters:
            hits = np.flatnonzero(sel)[shade[:, 0] < 0]
            if len(hits):
                illum[hits] = self.emitters.balance(
                    illum[hits], rays[hits], receiver[hits], n[hits], t[hits]
                )
        return illum, t

    def landscape(self, origins, dirs, elapsed, cards, rng, samples, pixel, width):
        env = self.env
        info = np.full((len(dirs), 3), -1.0)
        depth, face = self.trace(origins, dirs, info)
        background = self.skylight(dirs)
        sel = depth < 1600
        if not sel.any():
            return background, depth, np.zeros_like(background), np.zeros_like(background)
        t = depth[sel]
        rays = dirs[sel]
        p = origins + t[:, None] * rays
        tri, b, c = info[sel].T
        weights = np.column_stack((1 - b - c, b, c))
        attrs = np.einsum("ij,ijk->ik", weights, self.v[self.faces[tri.astype(int)], 3:])
        n = unit(attrs[:, :3])
        n[dot(n, rays) > 0] *= -1
        face = face[sel]
        smooth = dot(n, face)
        n[smooth < 0.19] = face[smooth < 0.19]
        kind = np.rint(attrs[:, 8]).astype(int)
        uv = attrs[:, 3:5]
        base = np.clip(attrs[:, 5:8], 0, 1) ** 2.2
        if self.imported is not None:
            self.imported.apply(kind, uv, base)
        if self.marks is not None:
            self.marks.paint(origins, rays, t, base)
        base = grain(kind, p, uv, base, pixel * t)
        roots = p + face * 0.00057
        direct = np.zeros_like(roots)
        spec = np.zeros_like(roots)
        sun = np.broadcast_to(self.sun, roots.shape)
        leaf = np.isin(kind, (29, ft.CANOPY))
        brightness = dot(n, sun)
        visibility = self.trace(roots, sun)[0] > 1100
        weight = np.maximum(brightness, 0) * visibility
        weight += leaf * np.maximum(0, -brightness) * 0.18
        direct += weight[:, None] * self.sunlight
        for lamp in cards:
            to_lamp = lamp[0, :3] - p
            r = np.linalg.norm(to_lamp, axis=1)
            direction = unit(to_lamp)
            importance = np.minimum(1, lamp[0, 3] / np.maximum(r, 0.01) ** 2)
            emitter = unit(np.cross(lamp[1, :3], lamp[2, :3]))
            power = np.maximum(0, dot(direction, emitter)) * importance
            use = (power * lamp[3, :3].max() > 0.00037) & (dot(n, direction) > 0)
            if np.any(use):
                visible = self.trace(roots[use], direction[use])[0] > r[use] - 0.002
                energy = (visible * power[use])[:, None] * lamp[3, :3]
                direct[use] += energy * dot(n[use], direction[use])[:, None]
                spec[use] += (
                    energy
                    * np.maximum(0, dot(n[use], unit(direction[use] - rays[use])))[:, None] ** 42
                    * 0.19
                )
        fill = self.fill
        light = self.ambient * 0.61 + fill * (0.097 + 0.091 * n[:, 1:2])
        bounce = np.zeros_like(base)
        pixels = np.flatnonzero(sel)
        for _ in range(samples):
            d = hemisphere(n, strata(pixels, width, rng))
            scatter, dist = self.reflected(roots, d, n)
            if self.emitters:
                pick = strata(pixels, width, rng)
                scatter += self.emitters.sample(roots, n, pick, self.trace)
            # Very close walls dominate indirect colour. Distant trees and the
            # horizon screen only part of the visible sky.
            bounce += scatter * 0.71 + (np.minimum(1, dist / 1.94) ** 0.62)[:, None] * fill * 0.129
        glow = np.isin(kind, (5, 13, 31, ft.PRISM))
        result = (light + direct) * base + spec
        water = np.isin(kind, (ft.PUDDLE, ft.CURRENT, ft.LAKE))
        if water.any():
            q = p[water]
            normal = n[water].copy()
            flow = kind[water] == ft.CURRENT
            u, v = uv[water].T
            slope = np.sin(28.7 * u + 17.91 * (v - elapsed)) + np.cos(u * 68.2 - 15 * (v - elapsed))
            normal[:, 0] += 0.037 * flow * slope + 0.004 * np.cos(81 * q[:, 0])
            normal[:, 2] += 0.076 * flow * np.sin(29.8 * (v - elapsed) + 1.3 * slope)
            lake = kind[water] == ft.LAKE
            if lake.any():
                from .lake import evaluate

                clock = elapsed + (env.rain.offset_s if env.rain else 0)
                wind = env.weather.wind if env.weather else (0.0, 0.0)
                slope = evaluate(q[lake][:, [0, 2]], clock, u[lake], v[lake], wind, long=True)[1]
                normal[lake, 0] = -slope[:, 0]
                normal[lake, 2] = -slope[:, 1]
            normal = unit(normal)
            refl = rays[water] - 2 * dot(rays[water], normal)[:, None] * normal
            radiance, reach = self.reflected(roots[water], refl)
            if env.haze and env.haze.reflections:
                fog = (1.0 - np.exp(-np.minimum(370, reach) * env.haze.extinction))[:, None]
                radiance = (1 - fog) * radiance + fog * color(env.haze.albedo) * self.sky * 0.39
            fresnel = 0.09 + 0.86 * np.clip(1 + dot(normal, rays[water]), 0, 1) ** 5
            result[water] = result[water] * (1 - fresnel[:, None]) + radiance * fresnel[:, None]
        if env.rain:
            wet = env.rain.state(elapsed)[1] * np.isin(
                kind, (ft.TILE_ROOF, ft.MOSS, ft.LOAM, ft.SLATE, ft.CANOPY, 30)
            )
            f = np.clip(1 + dot(rays, n), 0, 1) ** 4
            result += wet[:, None] * f[:, None] * self.sky * 0.14
        result[glow] += base[glow] * 2.9
        # The indirect pass is filtered separately so edges, direct light,
        # material detail and contact shadows stay sharp.
        indirect = np.zeros_like(background)
        indirect[sel] = bounce / samples
        background[sel] = result
        weights = np.zeros_like(background)
        weights[sel] = base
        return background, depth, indirect, weights

    def picture(self, frame, height=180, tall=False, samples=1, scale=1):
        p, env = self.p, self.env
        self.light(frame / p.scene.fps)
        mats = p.rig.matrices(frame)
        cam = p.rig.camera(frame, tall, matrices=mats)
        aspect = 9 / 16 if tall else 16 / 9
        h, w = height * scale, round(height * aspect) * scale
        shape = (h, w, 3)
        f = math.tan(math.radians(cam.fov) / 2)
        cards = card_data(env.panels, np.eye(4), mats, levels=env.levels(frame))[: len(env.panels)]
        rgb_out = np.empty(shape)
        depth = np.empty((h, w))
        bounce = np.zeros_like(rgb_out)
        weight = np.zeros_like(rgb_out)
        rng = np.random.default_rng(5914)
        for y in range(0, h, 64):
            rows = slice(y, min(y + 64, h))
            u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h)[rows] + 0.5) / h)
            rays = unit(
                cam.ahead
                + (2 * u.ravel()[:, None] - 1) * f * aspect * cam.right
                + (1 - 2 * v.ravel()[:, None]) * f * cam.up
            )
            data = self.landscape(
                cam.eye[None], rays, frame / p.scene.fps, cards, rng, samples, 2 * f / h, w
            )
            for block, flat in zip((rgb_out, depth, bounce, weight), data):
                block[rows] = flat.reshape(block[rows].shape)
        rgb_out += gaussian_filter(bounce, (1.62, 1.62, 0)) * weight
        if env.haze:
            fog = (1 - np.exp(-np.minimum(80, depth) * env.haze.extinction))[..., None]
            rgb_out = (1 - fog) * rgb_out + fog * color(env.haze.albedo) * self.sky * 0.39
        tonemap = response(rgb_out * 2 ** (env.exposure + cam.ev))
        im = Image.fromarray(np.rint(tonemap * 255).astype("u1"))
        return im.resize((w // scale, h // scale), Image.Resampling.LANCZOS) if scale > 1 else im


def previews(root, cache, height, limit=20, *, view=None, composed=()):
    scene = view or View(Project(root / "shoot/sets/set", cache))
    p = scene.p
    folder = root / "views"
    folder.mkdir()
    captured = []
    for shot in p.scene.shots[:limit]:
        first, stop = p.rig.spans[shot.id]
        f = (first + stop - 1) // 2
        path = folder / f"{shot.id}.jpg"
        # Sample fine lettering above display resolution in the small previews.
        detailed = scene.marks is not None or scene.imported is not None
        scale = 2 if height <= (360 if detailed else 240) else 1
        scene.picture(f, height, scale=scale).save(path, quality=94, subsampling=0)
        captured.append(dict(shot=shot.id, frame=f, file=f"views/{path.name}", sha256=checksum(path)))
        if shot.id in composed or any(p.rig.lenses[shot.id, tall].data.screen for tall in (False, True)):
            # An independent camera, not a crop of the landscape film.
            vertical = folder / f"{shot.id}-portrait.jpg"
            scene.picture(f, height, tall=True, scale=scale).save(vertical, quality=94, subsampling=0)
            captured[-1]["fov"] = float(p.rig.camera(f).fov)
            captured[-1]["portrait"] = dict(
                file=f"views/{vertical.name}",
                sha256=checksum(vertical),
                fov=float(p.rig.camera(f, True).fov),
            )
    return captured
