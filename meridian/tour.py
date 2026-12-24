"""An offline, free-camera rehearsal made from the compiled set.

One local file contains indexed triangles, rigid transforms, sampled lenses
and light cards. No project paths, source images or Python code are embedded.
The optional vertex illumination uses the renderer's own transport cache.
"""

import base64
import zlib
from pathlib import Path

import numpy as np

from .geo import rgb, unit
from .io import PACKAGE, dumps, write
from .light import card_data, lights

LIMIT = 256 << 20


class Buffer:
    def __init__(self):
        self.data = bytearray()

    def add(self, array, kind="<f4"):
        a = np.asarray(array, dtype=kind)
        if a.nbytes % 4:
            raise ValueError("unaligned tour array")
        if a.dtype.kind == "f" and not np.isfinite(a).all():
            raise ValueError("nonfinite tour entry")
        offset = len(self.data)
        if offset + a.nbytes > LIMIT:
            raise ValueError("tour exceeds 256 MiB uncompressed. Split the set or use fewer frames")
        self.data.extend(a.tobytes())
        return offset


def irradiance(project, rays):
    if not rays:
        return {}
    from .light import Transport, context

    ctx = context()
    try:
        job = Transport(project, ctx)
        try:
            job.bake(rays)
            return {k: job.lightmaps[h] for k, h in job.bakes.items()}
        finally:
            job.release()
    finally:
        ctx.release()


def quantize(block):
    """Four bytes per vertex and lighting basis. Last lane holds sky visibility."""
    q = np.clip(np.log2(1 + 16 * np.maximum(block[:, :3], 0)) * 0.1, 0, 1)
    return np.rint(np.column_stack((q, np.clip(block[:, 3], 0, 1))) * 255).astype("u1")


def objects(p, buffer, maps):
    # The transport kernel combines stationary receivers into one indexed mesh in rig order.
    # Split the light values back out so the viewer can address every object by its actual ID.
    cursor = 0
    items = list(p.nodes.items()) + [(key, p.draws[key]) for _, _, key in p.rig.shoes]
    result = []
    geometry = {}
    for key, mesh in items:
        fixed = p.rig.static.get(key, False)
        v = mesh.v
        count = len(v)
        if not count or not len(mesh.f):
            raise ValueError(f"{key} has no visible triangles")
        coordinates = v[:, :3]
        if mesh.key not in geometry:
            normal = np.empty((count, 4), dtype="u1")
            normal[:, :3] = np.rint((unit(v[:, 3:6]) * 0.5 + 0.5) * 255)
            normal[:, 3] = np.clip(np.rint(v[:, 11]), 0, 255)
            color = np.zeros_like(normal)
            color[:, :3] = np.rint(np.clip(v[:, 8:11], 0, 1) * 255)
            if mesh.circuits is not None:
                color[:, 3] = mesh.circuits
            letters = (normal[:, 3] == 6) | (normal[:, 3] == 16)
            uv = None
            if np.any(letters):
                plane = np.zeros((count, 2), "<u2")
                plane[letters] = np.rint(np.clip(v[letters, 6:8], 0, 1) * 65535)
                uv = buffer.add(plane, "<u2")
            geometry[mesh.key] = dict(
                uv=uv,
                vertices=count,
                indices=mesh.f.size,
                position=buffer.add(coordinates),
                normal=buffer.add(normal, "u1"),
                color=buffer.add(color, "u1"),
                index=buffer.add(mesh.f, "<u4"),
                lo=coordinates.min(0),
                hi=coordinates.max(0),
            )
        light = []
        if maps:
            if fixed:
                source = maps["@world"][cursor : cursor + count]
                cursor += count
            else:
                source = maps[key]
            if len(source) != count or source.shape[1] != 4 * (1 + len(p.scene.environment.circuits)):
                raise ValueError(f"{key}: light map and geometry differ")
            for c in range(0, source.shape[1], 4):
                light.append(buffer.add(quantize(source[:, c : c + 4]), "u1"))
        result.append(dict(id=key, asset=mesh.name, fixed=fixed, lighting=light, **geometry[mesh.key]))
    if "@world" in maps and len(maps["@world"]) != cursor:
        raise ValueError("unmatched fixed lightmap receivers")
    return result


def sequence(p, items, buffer, portrait):
    env = p.scene.environment
    frames = p.scene.length
    moving = [i for i in items if not i["fixed"]]
    floats = 19 + 16 * (len(env.panels) + len(moving)) + 4
    if 4 * (frames * floats + len(items) * 16) + len(buffer.data) > LIMIT:
        raise ValueError("tour exceeds 256 MiB uncompressed. Split the set or use fewer frames")
    models = {i["id"]: np.empty((1 if i["fixed"] else frames, 4, 4), "<f4") for i in items}
    camera = np.empty((frames, 19), "<f4")
    cards = np.empty((frames, len(env.panels), 4, 4), "<f4")
    power = np.ones((frames, 4), "<f4")
    for t in range(frames):
        poses = p.rig.matrices(t)
        for obj in moving if t else items:
            models[obj["id"]][t] = poses[obj["id"]].T
        a = p.rig.camera(t, portrait=portrait, matrices=poses)
        camera[t] = np.concatenate(
            (a.eye, a.aim, a.right, a.up, a.ahead, [a.fov, a.ev, a.focus, 2000 * a.aperture])
        )
        levels = env.levels(t)
        power[t, : len(levels)] = [levels[c.id] for c in env.circuits]
        if env.panels:
            cards[t] = card_data(env.panels, np.eye(4), poses, levels=levels)
    for obj in items:
        obj["model"] = buffer.add(models[obj["id"]])
    return dict(
        camera=buffer.add(camera), cards=buffer.add(cards), count=len(env.panels), power=buffer.add(power)
    )


def payload(p, frame=0, portrait=False, rays=0):
    scene = p.scene
    if frame < 0 or frame >= scene.length:
        raise ValueError(f"start frame must be in [0,{scene.length})")
    if p.rig.plates or p.rig.actors or p.rig.cloths or p.rig.crowds:
        raise ValueError(
            "tour supports rigid sets only. Use proxy for plates, animated characters, crowds and cloth"
        )
    if rays and (rays % 64 or not 64 <= rays <= 4096):
        raise ValueError("choose 0 or a multiple of 64 up to 4096 rays")
    for shot in scene.shots:
        if portrait and shot.portrait is None:
            raise ValueError(f"{shot.id} needs a portrait camera")
    p.compile()
    buffer = Buffer()
    items = objects(p, buffer, irradiance(p, rays))
    seq = sequence(p, items, buffer, portrait)
    from .placards import atlas
    from .surfaces import label
    from .textures import type_atlas

    materials = {int(m) for obj in p.draws.values() for m in np.unique(obj.v[:, 11])}
    print_maps = {}
    for kind, factory in ((6, type_atlas), (16, atlas)):
        if kind in materials:
            tex = factory()
            print_maps[str(kind)] = dict(size=tex.size, offset=buffer.add(np.asarray(tex), "u1"))
    e = scene.environment
    env = lights(e)
    env.update(sky=rgb(e.sky), exposure=e.exposure, bloom=e.bloom, haze=e.haze.extinction if e.haze else 0)
    if e.rain:
        from .rain import field

        projection, _, _ = field(e.rain)
        env["rain"] = dict(
            center=e.rain.center,
            size=e.rain.size,
            wind=e.rain.wind,
            speed=e.rain.speed,
            projection=projection.T.flatten(),
            wetness=e.rain.wetness,
            strength=e.rain.mm_per_hour,
            offset_s=e.rain.offset_s,
            end=e.rain.end.model_dump() if e.rain.end else None,
            seed=scene.seed,
        )
    omitted = []
    if p.materials or p.textures:
        omitted.append("Texturen und importierte Oberflächen erscheinen in Grundfarben.")
    if e.planet:
        omitted.append("Der Planet ist in dieser Ansicht ausgeblendet.")
    if e.panes:
        omitted.append("Separate Glasscheiben sind ausgeblendet.")
    if p.rig.fx:
        omitted.append("Partikelemitter sind ausgeblendet.")
    shots = [
        dict(id=s.id, first=p.rig.spans[s.id][0], last=p.rig.spans[s.id][1] - 1, subject=s.subject)
        for s in scene.shots
    ]
    doc = dict(
        version=1,
        id=scene.id,
        title=scene.title,
        source=p.identity,
        geometry=p.geometry,
        frames=scene.length,
        fps=scene.fps,
        frame=frame,
        portrait=portrait,
        shots=shots,
        environment=env,
        printing=print_maps,
        materials={str(k): label(k) for k in sorted(materials)},
        objects=items,
        rays=rays,
        omitted=omitted,
        triangles=sum(q["indices"] // 3 for q in items),
        bytes=len(buffer.data),
        **seq,
    )
    return doc, buffer.data


def page(doc, data):
    ui = PACKAGE / "viewer"
    text = dumps(doc).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    payload = base64.b64encode(zlib.compress(data, level=5)).decode("ascii")
    template = (ui / "tour.html").read_text("utf8")
    for key, ext in [("CSS", "css"), ("GL", "glsl"), ("JS", "js")]:
        template = template.replace("@@" + key + "@@", (ui / ("tour." + ext)).read_text("utf8"))
    return template.replace("@@BINARY@@", payload).replace("@@DATA@@", text)


def reframe(p, shot, camera, out, *, portrait=False, end=None, subject=None):
    """Apply a sampled view to a new snapshot without touching the supplied set."""
    import tempfile
    from copy import copy

    from .io import checksum, digest, read
    from .motion import Rig
    from .spec import Camera, Scene
    from .workspace import freeze

    out = Path(out).resolve()
    if out.exists():
        raise ValueError("use a new folder for the reframed scene")
    data = p.scene.model_dump()
    take = next((row for row in data["shots"] if row["id"] == shot), None)
    if take is None:
        raise ValueError(f"unknown shot {shot}")
    field = "portrait" if portrait else "camera"
    inputs = [Path(camera)]
    if end is not None:
        inputs.append(Path(end))
    views = [Camera.model_validate(read(path)) for path in inputs]
    if len(views) == 1:
        proposal = views[0]
    else:
        first, last = views
        for lens in views:
            a = lens.keys[0].model_dump(exclude={"t"})
            if (
                lens.aim_on
                or lens.eye_on
                or lens.focus
                or any(k.model_dump(exclude={"t"}) != a for k in lens.keys[1:])
            ):
                raise ValueError("pair two fixed world cameras, or provide one complete camera path")
        if first.iris_mm != last.iris_mm:
            raise ValueError("set a common aperture before pairing cameras")
        head = first.keys[0]
        tail = last.keys[-1]
        delta = (tail.roll - head.roll + 180) % 360 - 180
        if abs(head.roll + delta) <= 720:
            tail = tail.model_copy(update={"roll": head.roll + delta})
        proposal = Camera(keys=[head, tail], iris_mm=first.iris_mm)
    take[field] = proposal.model_dump()
    if subject is not None:
        take["subject"] = subject
    variant = copy(p)
    variant.scene = Scene.model_validate(data)
    variant.rig = Rig(variant.scene, variant.models)
    variant.identity = digest(variant.scene, variant.refs)
    first, stop = variant.rig.spans[shot]
    # Sample both the actual views and intermediate times, including a possible
    # camera/aim crossing halfway between adjacent film frames.
    for t in range(2 * first, 2 * stop - 1):
        variant.rig.camera(t / 2, portrait=portrait)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".reframe-", dir=out.parent) as tmp:
        dest = Path(tmp) / "scene"
        result = freeze(variant, dest)
        dest.rename(out)
    result.update(
        folder=out,
        original=p.identity,
        shot=shot,
        field=field,
        first=first,
        last=stop - 1,
        cameras=[checksum(path) for path in inputs],
    )
    return result


def tour(project, out, frame=0, portrait=False, rays=0):
    out = Path(out).resolve()
    if out.suffix.lower() != ".html" or out.exists():
        raise ValueError("use a new HTML destination for this set")
    doc, binary = payload(project, frame, portrait, rays)
    write(out, page(doc, binary))
    return dict(
        viewer=out,
        source=doc["source"],
        geometry=doc["geometry"],
        frames=doc["frames"],
        triangles=doc["triangles"],
        objects=len(doc["objects"]),
        bytes=out.stat().st_size,
        frame=frame,
        portrait=portrait,
        rays=rays,
        omitted=doc["omitted"],
    )
