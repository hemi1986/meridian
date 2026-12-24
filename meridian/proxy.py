"""Fast centre-shutter rasterisation for previsualisation and model-independent guides.

No light bake, BVH traversal, model calls, history buffer or optical-flow estimator.
The same indexed geometry is projected twice in a single camera pass.
"""

import contextlib
import math
import tempfile
import time
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import imageio_ffmpeg
import moderngl as gl
import numpy as np
from PIL import Image

from . import __version__
from .delivery import frame_list, verify_video
from .geo import basis, rgb, unit
from .io import checksum, log, write_json
from .light import card_data, context, shader, uniforms
from .pacing import gpu_work
from .render import Profile, optics
from .textures import texture, type_atlas


def calibration(cam, size):
    """Pixel coordinates refer to pixel centres, top left centre at (0,0)."""
    w, h = size
    f = h * 0.5 / math.tan(math.radians(cam.fov) * 0.5)
    pose = np.eye(4)
    pose[:3] = np.column_stack((cam.right, -cam.up, cam.ahead, cam.eye))
    return dict(
        K=[[f, 0.0, (w - 1) * 0.5], [0.0, f, (h - 1) * 0.5], [0.0, 0.0, 1.0]],
        camera_to_world=pose.tolist(),
        vertical_fov_deg=cam.fov,
        focus_m=cam.focus,
    )


def sunlight(rig, instances, frames):
    """One stable light frustum over the requested edit, padded for curved moves."""
    sun = unit(np.array(rig.scene.environment.sun))
    axes = basis(sun)[:, [1, 2, 0]].T
    # In GL a larger distance from the light has a larger depth.
    axes[2] *= -1
    lower = np.full(3, np.inf)
    upper = -lower
    corners = {}
    for name, m in instances.items():
        if m.key not in corners:
            v = m.v[:, :3]
            corners[m.key] = np.array(list(product(*zip(v.min(0), v.max(0)))))
    for index in np.unique(np.linspace(frames[0], frames[-1], min(33, len(frames))).round()):
        mats = rig.matrices(index)
        for name, m in instances.items():
            if index != frames[0] and rig.static.get(name):
                continue
            tr = mats[name]
            pts = (corners[m.key] @ tr[:3, :3].T + tr[:3, 3]) @ axes.T
            lower = np.minimum(lower, pts.min(0))
            upper = np.maximum(upper, pts.max(0))
    scale = 2 / np.maximum((upper - lower) * 1.045, 0.2)
    light = np.eye(4)
    light[:3, :3] = axes * scale[:, None]
    light[:3, 3] = -0.5 * scale * (upper + lower)
    return light


@dataclass
class Capture:
    frame: int
    shot: str
    camera: dict
    image: bytes
    z: np.ndarray | None = None
    ids: np.ndarray | None = None
    normal: np.ndarray | None = None
    delta: np.ndarray | None = None
    next_z: np.ndarray | None = None


class Raster:
    """One pair of VAOs per distinct mesh. All copies reuse the same VBO/IBO."""

    def __init__(self, project, profile, frames, guides):
        self.p = project
        self.options = profile
        self.guides = guides
        self.size = profile.size
        self.tall = profile.portrait
        self.ctx = context()
        self.items = []
        try:
            self.setup(frames)
        except BaseException:
            self.close()
            raise

    def close(self):
        for obj in reversed(self.items):
            obj.release()
        self.ctx.release()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def keep(self, handle):
        self.items.append(handle)
        return handle

    def maps(self):
        p, c = self.p, self.ctx
        face = type_atlas()
        self.keep(texture(c, face.size, 1, face.tobytes(), False)).use(0)
        metadata = np.full((128, 4), -1, dtype="f")
        resolution = 256
        colors = self.keep(c.texture_array((resolution, resolution, max(1, len(p.materials))), 3))
        cutouts = [m for m in p.materials if m.masked]
        n = max([4] + [max(m.model.image_sizes[m.maps["base"]]) for m in cutouts if "base" in m.maps])
        n = min(n, 4096)
        while n * n * len(cutouts) > 32 * 1024**2:
            n //= 2
        masks = self.keep(c.texture_array((n, n, max(1, len(cutouts))), 1))
        masks.filter = (gl.LINEAR, gl.LINEAR)
        layer = 0
        for i, m in enumerate(p.materials):
            metadata[i] = [m.cutoff if m.masked else -1, *m.wrap, layer]
            colors.write(m.maps_at(resolution)[0].tobytes(), viewport=(0, 0, i, resolution, resolution, 1))
            if m.masked:
                masks.write(m.coverage(n), viewport=(0, 0, layer, n, n, 1), alignment=1)
                layer += 1
        colors.build_mipmaps()
        colors.use(1)
        masks.use(2)
        self.not_a_plate = self.keep(c.texture((1, 1), 4))
        self.plates = {}
        for name, player in p.rig.plates.items():
            tex = self.keep(c.texture(player.source.size, 4, dtype="f2"))
            tex.repeat_x = tex.repeat_y = False
            self.plates[name] = tex
        return metadata

    def setup(self, frames):
        p, c = self.p, self.ctx
        p.compile()
        self.instances = {**p.nodes, **{n: p.draws[n] for _, _, n in p.rig.shoes}}
        self.tags = {n: i + 1 for i, n in enumerate(self.instances)}
        self.light = sunlight(p.rig, self.instances, frames)
        maps = self.maps()
        vs, fs = shader("proxy.vert"), shader("proxy.frag")
        self.programs = []
        e = p.scene.environment
        self.cards = self.keep(c.buffer(reserve=64 * max(1, len(e.panels))))
        self.cards.bind_to_storage_buffer(5)
        extent = np.asarray(e.haze.size) * 0.5 if e.haze else np.zeros(3)
        center = np.asarray(e.haze.center) if e.haze else np.zeros(3)
        for is_depth in [True, False]:
            code = fs.replace("#version 430", "#version 430\n#define SHADOW") if is_depth else fs
            program = self.keep(c.program(vertex_shader=vs, fragment_shader=code))
            uniforms(
                program,
                typeMap=0,
                colors=1,
                masks=2,
                plate=3,
                shadows=4,
                sun=unit(np.array(e.sun)),
                sunlight=e.sun_rgb,
                ambient=e.ambient,
                lowAir=center - extent,
                highAir=center + extent,
                airTint=rgb(e.haze.albedo) ** 2.2 if e.haze else (1, 1, 1),
                anisotropy=e.haze.anisotropy if e.haze else 0,
                cardCount=len(e.panels),
                fill=e.fill,
                lightSpace=self.light,
                size=self.size,
                fog=e.haze.extinction if e.haze else 0,
            )
            program["imageData"].write(maps.tobytes())
            self.programs.append(program)
        self.buffers = {}
        for name, m in self.instances.items():
            if m.key in self.buffers:
                continue
            dynamic = name in p.rig.deformers or name in self.plates
            v = self.keep(c.buffer(m.v, dynamic=dynamic))
            idx = self.keep(c.buffer(m.f))
            a = m.auxiliary[:, 2] if m.auxiliary is not None else np.ones(len(m.v), "f")
            alpha = self.keep(c.buffer(np.ascontiguousarray(a, dtype="f")))
            if dynamic and self.guides and name in p.rig.deformers:
                future = self.keep(c.buffer(reserve=len(m.v) * 12, dynamic=True))
                binding = (future, "3f", "future")
            else:
                future = None
                binding = (v, "3f 36x", "future")
            args = [
                (v, "3f 3f 2f 3f 1f", "position", "normal", "coords", "color", "material"),
                binding,
                (alpha, "1f", "alpha"),
            ]
            vaos = [self.keep(c.vertex_array(pr, args, idx, skip_errors=True)) for pr in self.programs]
            self.buffers[m.key] = (v, future, vaos)
        self.depth = self.keep(c.depth_texture((2048, 2048)))
        self.depth.repeat_x = self.depth.repeat_y = False
        self.blocked = self.keep(c.framebuffer(depth_attachment=self.depth))
        self.blank = self.keep(c.depth_texture((1, 1)))
        self.color = self.keep(c.texture(self.size, 4))
        targets = [self.color]
        if self.guides:
            self.motion = self.keep(c.texture(self.size, 4, dtype="f4"))
            self.surface = self.keep(c.texture(self.size, 4, dtype="f4"))
            targets.extend((self.motion, self.surface))
        self.film = self.keep(c.framebuffer(targets, self.keep(c.depth_renderbuffer(self.size))))
        c.enable_only(gl.DEPTH_TEST)
        c.depth_func = "<"

    def update(self, frame, after):
        rig = self.p.rig
        hidden = set()
        for name, player in {**rig.deformers, **rig.plates}.items():
            m = self.instances[name]
            buf, future, _ = self.buffers[m.key]
            if name in self.plates:
                i = player.index(frame)
                if i is None:
                    hidden.add(name)
                    continue
                self.plates[name].write(player.load(i)[0].astype("f2"))
            vertices = m.v.copy()
            player.vertices(frame, vertices)
            buf.write(vertices)
            if future is not None:
                player.vertices(after, vertices)
                future.write(vertices[:, :3].tobytes())
        return hidden

    def camera(self, frame):
        rig = self.p.rig
        matrices = rig.matrices(frame)
        cam = rig.camera(frame, self.tall, matrices=matrices)
        vp = optics(cam, *self.size, (0, 0), (0, 0))[1]
        return matrices, cam, vp

    def frame(self, frame):
        with gpu_work():
            return self._capture(frame)

    def _capture(self, frame):
        p = self.p
        rig = p.rig
        shot = rig.shot(frame)
        mats, cam, vp = self.camera(frame)
        after = frame + 1 if self.guides and frame + 1 < rig.spans[shot][1] else frame
        nm, _, nv = self.camera(after) if after != frame else (mats, cam, vp)
        hidden = self.update(frame, after)
        e = p.scene.environment
        levels = e.levels(frame)
        light = {name: levels[c.id] for c in e.circuits for name in c.objects}
        if e.panels:
            self.cards.write(card_data(e.panels, np.eye(4), mats, levels=levels))
        for i, program in enumerate(self.programs):
            if not i:
                self.blank.use(4)
                self.blocked.use()
                self.blocked.clear(depth=1)
            else:
                self.film.use()
                self.film.clear(*rgb(e.sky), 0, depth=1)
                self.depth.use(4)
            uniforms(
                program,
                viewProjection=vp if i else self.light,
                nextProjection=nv,
                gain=2.0 ** (e.exposure + cam.ev),
                eye=cam.eye,
            )
            self.not_a_plate.use(3)
            for name, m in self.instances.items():
                if name in hidden:
                    continue
                if name in self.plates:
                    if not i and not rig.plates[name].spec.cast:
                        continue
                    self.plates[name].use(3)
                uniforms(
                    program,
                    model=mats[name],
                    luminosity=light.get(name, 1.0),
                    nextModel=nm[name],
                    tag=float(self.tags[name]),
                    isPlate=name in self.plates,
                )
                self.buffers[m.key][2][i].render()
        w, h = self.size
        raw = np.frombuffer(self.color.read(), "u1").reshape(h, w, 4)[::-1, :, :3].tobytes()
        result = Capture(frame, shot, calibration(cam, self.size), raw)
        if self.guides:
            motion = np.frombuffer(self.motion.read(), "f4").reshape(h, w, 4)[::-1]
            surface = np.frombuffer(self.surface.read(), "f4").reshape(h, w, 4)[::-1]
            result.ids = motion[:, :, 3].astype("u2")
            support = result.ids != 0
            result.z = np.where(support, motion[:, :, 0], 0)
            result.delta = motion[:, :, 1:3]
            result.next_z = surface[:, :, 3]
            result.normal = np.where(support[:, :, None], surface[:, :, :3], 0)
        if self.ctx.error != "GL_NO_ERROR":
            raise ValueError(f"OpenGL error in proxy frame {frame}")
        return result


def correspondences(current, following):
    """Match the projected point against the next frame, never across cuts or holes."""
    z = current.z
    h, w = z.shape
    valid = np.zeros_like(z, dtype=bool)
    if following is None or current.frame + 1 != following.frame or current.shot != following.shot:
        return np.zeros((h, w, 2), dtype="f"), valid
    d = current.delta
    zn = current.next_z
    dy, dx = np.ogrid[:h, :w]
    x, y = dx + d[:, :, 0], dy + d[:, :, 1]
    area = (current.ids > 0) & (zn > 0) & (x >= -0.5) & (x < w - 0.5) & (y >= -0.5) & (y < h - 0.5)
    # The nearest sample at the destination must still belong to this object.
    # Up to about 1.5 pixels of depth variation on tilted surfaces.
    ix = np.clip(np.floor(x + 0.5), 0, w - 1).astype(np.int32)
    iy = np.clip(np.floor(y + 0.5), 0, h - 1).astype(np.int32)
    dz = np.abs(following.z[iy, ix] - zn)
    limit = 0.0006 + zn * 1.5 / following.camera["K"][0][0]
    valid = area & (current.ids == following.ids[iy, ix]) & (dz <= limit)
    return np.where(valid[:, :, None], d, 0.0), valid


def depth_codes(z, near, far):
    """Code 0 is sky. Code 65535 is near, 1 far. Use a single range across a whole sequence."""
    out = np.clip((far - z) / (far - near), 0, 1)
    return np.where(z > 0, 1 + np.rint(out * 65534), 0).astype("uint16")


def motion_rgb(delta, valid, scale):
    """Diagnostic only. Red and green encode signed x and y, blue marks valid flow."""
    pixels = np.empty((*valid.shape, 3), dtype="u1")
    pixels[:, :, :2] = np.clip(128 + delta * (127 / scale), 1, 255)
    pixels[:, :, 2] = 192
    pixels[~valid] = 0
    return pixels


def movie(stack, path, size, fps):
    writer = imageio_ffmpeg.write_frames(
        str(path),
        size,
        fps=fps,
        codec="libx264",
        macro_block_size=1,
        quality=None,
        ffmpeg_log_level="error",
        output_params=[
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-threads",
            "2",
            "-movflags",
            "+faststart",
            "-g",
            str(fps),
        ],
    )
    writer.send(None)
    stack.callback(writer.close)
    return writer.send


def store_arrays(path, **values):
    """NumPy-compatible archive at a speed suitable for a whole shot."""
    from zipfile import ZIP_DEFLATED, ZipFile

    with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=1) as output:
        for name, value in values.items():
            with output.open(name + ".npy", "w") as stream:
                np.lib.format.write_array(stream, np.ascontiguousarray(value), allow_pickle=False)


def proxy(p, out, *, height=432, portrait=False, shots=None, frames=None, guides=False, near=0.2, far=60.0):
    """Create an independent bundle. An incomplete render cannot replace any earlier take."""
    start = time.perf_counter()
    if not 0 < near < far <= 1600 or not math.isfinite(far):
        raise ValueError("use 0 < near < far <= 1600 metres")
    if height > 1080:
        raise ValueError("proxy short edge must be 144 to 1080")
    profile = Profile(height=height, portrait=portrait, samples=1, shutter=0)
    out = Path(out).resolve()
    if out.exists() or p.cache.is_relative_to(out):
        raise ValueError("use a new proxy directory, separate from the cache")
    size = profile.size
    fps = p.scene.fps
    ids = frame_list(p, frames, shots)
    from .animatic import Edit, SequenceRaster, camera_exists, mounts

    in_edit = isinstance(p, Edit)
    engine = SequenceRaster if in_edit else Raster
    if portrait and any(not camera_exists(p, i, True) for i in ids):
        raise ValueError("missing portrait camera")
    out.parent.mkdir(parents=True, exist_ok=True)
    records = []
    files = {}
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".proxy-") as work:
        root = Path(work) / "output"
        root.mkdir()
        (root / "ends").mkdir()
        if guides:
            (root / "depth").mkdir()
            (root / "data").mkdir()

        def record(name):
            files[name] = checksum(root / name)
            return name

        with engine(p, profile, ids, guides) as renderer, contextlib.ExitStack() as stack:
            tags = renderer.tags
            preview = movie(stack, root / "proxy.mp4", size, fps)
            if guides:
                depths = movie(stack, root / "depth.mp4", size, fps)
                flows = movie(stack, root / "flow.mp4", size, fps)
            ready = time.perf_counter()
            current = renderer.frame(ids[0])
            for i, index in enumerate(ids):
                nxt = renderer.frame(ids[i + 1]) if i + 1 < len(ids) else None
                row = dict(frame=index, shot=current.shot, camera=current.camera)
                if in_edit:
                    world, tick = p.locate(index)
                    row.update(world=world, source_frame=tick, source_shot=p.by_id[current.shot].original)
                first = i == 0 or records[-1]["shot"] != current.shot or ids[i - 1] + 1 != index
                last = nxt is None or current.shot != nxt.shot or nxt.frame != index + 1
                preview(current.image)
                if first or last:
                    key = "ends/%07d.png" % index
                    Image.frombytes("RGB", size, current.image).save(root / key, compress_level=2)
                    row["endpoints"] = [s for s, present in (("start", first), ("end", last)) if present]
                    row["image"] = record(key)
                if guides:
                    delta, valid = correspondences(current, nxt)
                    z = current.z
                    if not (
                        np.isfinite(z).all()
                        and np.isfinite(delta).all()
                        and np.isfinite(current.normal).all()
                    ):
                        raise ValueError(f"{index}: non-finite guides")
                    codes = depth_codes(z, near, far)
                    key = "depth/%07d.png" % index
                    Image.fromarray(codes).save(root / key, compress_level=2)
                    row["depth"] = record(key)
                    depths(np.repeat((codes >> 8).astype("u1")[:, :, None], 3, axis=2).tobytes())
                    flows(motion_rgb(delta, valid, 32).tobytes())
                    key = "data/%07d.npz" % index
                    store_arrays(
                        root / key,
                        z_m=z,
                        object_id=current.ids,
                        normal_world=current.normal.astype("f2"),
                        flow_px=delta,
                        valid=valid,
                    )
                    row.update(
                        data=record(key),
                        valid_pixels=int(valid.sum()),
                        outside_range=int(((z > 0) & ((z < near) | (z > far))).sum()),
                        next_frame=None if last else index + 1,
                    )
                records.append(row)
                current = nxt
                if (i + 1) % 48 == 0:
                    log(f"proxy {i + 1} / {len(ids)}")
            count = len(renderer.buffers)
        for key in ["proxy.mp4"] + (["depth.mp4", "flow.mp4"] if guides else []):
            verify_video(root / key, size, fps, len(ids))
            record(key)
        info = dict(
            version=1,
            studio=__version__,
            scene=p.identity,
            geometry=p.geometry,
            fps=fps,
            frames=len(ids),
            size=size,
            portrait=portrait,
            objects=tags,
            parents=mounts(p),
            unique_meshes=count,
            samples=records,
            files=files,
            guides=guides,
            camera="Pinhole. Pixel centres start at (0,0), x right, y down, z forward. K in pixels. World in metres.",
            appearance="Proxy only. Sun shadow map, approximate haze and fill, unoccluded local lights. Omits indirect light, reflections, lens blur, planet, panes, particles and water.",
        )
        if in_edit:
            info["worlds"] = {name: project.identity for name, project in p.projects.items()}
        if guides:
            info["channels"] = dict(
                near_m=near,
                far_m=far,
                depth="PNG16. Sky 0, near 65535, far 1. Linear depth clamped at both ends.",
                z_m="float32 camera-axis depth in metres, sky 0, not normalized",
                object_id="uint16, see objects, sky 0",
                normal_world="float16 xyz, oriented towards camera, sky 0",
                flow_px="float32 dx dy to next frame, pixel centres, right and down positive",
                valid="Projected mesh point visible by nearest depth and ID test. False at cuts, gaps, plates and sky. Invalid vectors are zero.",
                movies="Visualizations only. flow.mp4 encodes ±32 px as R/G, blue marks validity.",
            )
        write_json(root / "reference.json", info)
        if out.exists():
            raise ValueError("proxy destination now exists")
        root.rename(out)
    return dict(
        ok=True,
        preview=out / "proxy.mp4",
        report=out / "reference.json",
        guides=guides,
        frames=len(ids),
        fps=fps,
        size=size,
        seconds=round(time.perf_counter() - start, 3),
        setup_seconds=round(ready - start, 3),
        unique_meshes=count,
        objects=len(tags),
    )
