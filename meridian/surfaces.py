"""Identify the substrate that an artist can change, using the actual set and film camera."""

from collections import defaultdict

import numpy as np

from .catalog import recipe
from .generators import finishes as ft
from .generators import grove
from .generators import hardware as hw
from .geo import unit
from .io import digest

# These materials are meaningful to pick but aren't assignable via finish_map.
PROTECTED = {
    hw.FOIL: "foil",
    hw.CELLS: "cells",
    hw.GLASS: "glass",
    hw.LIGHT: "light",
    hw.INK: "ink",
    hw.TILE: "tile",
    hw.GRILLE: "grille",
    hw.FLASH: "flash",
    hw.PV_BACK: "pv_back",
    hw.CABIN: "cabin",
    hw.HOT: "hot",
    hw.LABEL: "label",
    hw.PADDED: "padded",
    hw.ACCESS: "access",
    hw.TITANIUM: "titanium",
    hw.SIGNAL: "signal",
    hw.PORTHOLE: "porthole",
    hw.METER: "meter",
    28: "plate",
    grove.LEAF: "leaf",
    grove.BARK: "bark",
    hw.NEON: "neon",
    ft.PRISM: "prism",
    ft.DIAL: "dial",
    ft.SCREED: "screed",
    ft.PUDDLE: "puddle",
    ft.SEALER: "sealer",
    ft.CURRENT: "current",
    ft.CANOPY: "canopy",
    ft.LAKE: "lake",
    ft.DISTANT: "far_shore",
    ft.PIGMENT: "painted_timber",
    ft.HEMP: "hemp",
    ft.SPUN: "spun_hemp",
    ft.IGUSA: "woven_rush",
    ft.HERI: "mat_binding",
    ft.SHIKKUI: "lime_finish",
    ft.EARTH: "earth_plaster",
    ft.LINING: "wood_lining",
    ft.JOINERY: "planed_wood",
    ft.GLAZE: "ceramic_glaze",
    ft.BISCUIT: "unglazed_clay",
    ft.DRINK: "drink",
    ft.LEAVES_EDGE: "page_edges",
    ft.BOOKCLOTH: "book_cover",
    ft.FIBRE_PAPER: "fibre_paper",
    ft.PENCIL_PAINT: "pencil_lacquer",
    ft.SHAVED_WOOD: "shaved_wood",
    ft.OPTICAL_GLASS: "optical_glass",
    ft.WET_GLASS: "glass_liquid",
    ft.MENISCUS: "liquid_air",
    ft.BUNTING: "cloth",
    ft.SKIN: "skin",
    ft.SUITING: "suiting",
    ft.HAIR: "hair",
}
SLOTS = {number: name for name, number in ft.slots(range(ft.START + len(ft.DIFFUSE))).items()}


def label(kind):
    if ft.FIRST <= kind < ft.START:
        return f"glTF[{kind - ft.FIRST}]"
    return SLOTS.get(kind) or PROTECTED.get(kind) or f"material[{kind}]"


def material_name(p, kind):
    """Report a human-readable GLB slot when present. Shading never depends on it."""
    if ft.FIRST <= kind < ft.FIRST + len(p.materials):
        model = p.materials[kind - ft.FIRST].model
        slot = kind - ft.FIRST - model.offset
        table = model.data.get("materials", [])
        if 0 <= slot < len(table):
            raw = table[slot].get("name")
            if isinstance(raw, str) and raw.strip():
                return raw.strip()[:256]
    return label(kind)


def setup(p, frame, portrait, height, *, allow_actors=False):
    from .render import Profile

    if p.rig.plates:
        raise ValueError("use proxy --guides and probe for scenes with film plates")
    if p.rig.deformers and not allow_actors:
        raise ValueError(
            "materialmap requires a rigid set. Use inspect --pixel for skinned meshes or cloth"
        )
    w, h = Profile(height=height, portrait=portrait).size
    poses = p.rig.matrices(frame)
    camera = p.rig.camera(frame, portrait, matrices=poses)
    return w, h, poses, camera


def instances(p):
    p.compile()
    yield from p.nodes.items()
    for _, _, key in p.rig.shoes:
        yield key, p.draws[key]


def slot_mesh(p, key, mesh):
    """The displayed material can be the destination of several different bindings."""
    obj = p.rig.ids.get(key)
    if obj is None or recipe(obj.asset).family not in ("static", "prop"):
        return None
    if not obj.finish_map:
        return mesh
    args = p.rig.params[key].copy()
    if recipe(obj.asset).family == "prop":
        args.update(sha=p.refs[args["source"]]["sha256"])
    seed = obj.seed if obj.seed is not None else int(digest(p.scene.seed, key)[:8], 16)
    return p.mesh(obj.asset, args, seed, recipe(obj.asset).build, edge_mm=obj.edge_mm)


def substrates(p, frame, selected=None):
    """Yield the unprinted BVH and current vertices for each selected instance."""
    from .deformation import Deformed
    from .light import accel
    from .studyprint import Imported

    models = defaultdict(list)
    for k, m in instances(p):
        if selected is None or k in selected:
            models[m.key].append((k, m))
    masked = any(material.masked for material in p.materials)
    for copies in models.values():
        mesh = copies[0][1]
        # The acceleration structure drops printed faces and reorders the others.
        # Convert its local hit index back to the original recipe triangle.
        kinds = mesh.v[mesh.f[:, 0], 11]
        solid = np.flatnonzero((kinds != hw.INK) & (kinds != hw.LABEL))
        if not len(solid):
            continue
        nodes, tris, order = accel(mesh, p.cache, p.materials, ordered=True)
        faces = solid[order]
        imported = Imported(mesh, mesh.f[faces], p.materials) if masked else None
        for key, item in copies:
            vertices = item.v
            if key in p.rig.deformers:
                skin = Deformed(p.rig.deformers[key], item, order, nodes, tris)
                skin.update(frame)
                vertices = skin.v
            yield key, item, vertices, faces, nodes, tris, imported


def query(p, frame, portrait, height, pixels):
    """Pinhole measurement at integer frame time. Exclude ink and printed overlays like the GI BVH."""
    from .contact import fingerprint, pick
    from .studyprint import trace_cutouts

    w, h, poses, camera = setup(p, frame, portrait, height, allow_actors=True)
    if not 1 <= len(pixels) <= 256:
        raise ValueError("choose 1 to 256 pixels per inspection")
    if any(type(x) is not int or type(y) is not int or not (0 <= x < w and 0 <= y < h) for x, y in pixels):
        raise ValueError(f"pixel outside {w} × {h}, origin is the top left")
    # Choose the centre of each pixel before jitter, defocus and time sampling.
    dx, dy = (np.asarray(pixels) + 0.5 - (w * 0.5, h * 0.5)).T * (
        2 * np.tan(np.radians(camera.fov) * 0.5) / h
    )
    rays = unit(camera.ahead + dx[:, None] * camera.right - dy[:, None] * camera.up)
    result = [dict(pixel=list(xy), object=None) for xy in pixels]
    best = np.full(len(pixels), np.inf)
    signatures = {}
    for key, item, vertices, faces, nodes, tris, imported in substrates(p, frame):
        pose = poses[key]
        rot = pose[:3, :3]
        eye = (camera.eye - pose[:3, 3]) @ rot
        info = np.full((len(rays), 3), -1.0)
        distance, normals = trace_cutouts(eye.reshape(1, 3), rays @ rot, nodes, tris, imported, info)
        mask = (info[:, 0] >= 0) & (distance < best) & (distance * (rays @ camera.ahead) <= 1600)
        if not np.any(mask):
            continue
        raw = slot_mesh(p, key, item)
        for i in np.flatnonzero(mask):
            index, u, v = info[i]
            face = int(faces[int(index)])
            corner = int(item.f[face, 0])
            kind = int(item.v[corner, 11])
            weights = np.array([1 - u - v, u, v])
            corners = vertices[item.f[face], :3]
            local = weights @ corners
            if key in p.nodes:
                if item.key not in signatures:
                    signatures[item.key] = fingerprint(p, key)
                result[i]["pin"] = pick(key, face, weights, corners, normals[i], signatures[item.key])
            else:
                # An automatically generated instance may have replaced
                # a prior, farther hit on an authored object.
                result[i].pop("pin", None)
            best[i] = distance[i]
            result[i].update(
                object=key,
                asset=item.name,
                triangle=face,
                material=label(kind),
                material_id=kind,
                material_name=material_name(p, kind),
                finish_slot=SLOTS.get(int(raw.v[corner, 11])) if raw else None,
                distance_m=distance[i],
                local_xyz_m=local,
                world_xyz_m=rot @ local + pose[:3, 3],
                normal_world=rot @ normals[i],
            )
    return dict(
        size=[w, h],
        frame=frame,
        shot=camera.shot,
        geometry=p.geometry,
        method="posed-substrate" if p.rig.deformers else "rigid-substrate",
        samples=result,
    )
