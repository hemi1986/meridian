"""A small offline shot map. Sample the chosen lenses, never the lighting renderer."""

from itertools import product

import numpy as np
from scipy.spatial import ConvexHull, QhullError

from .effects import transmittance
from .generators.hardware import INK
from .io import PACKAGE, dumps


def outlines(project):
    transforms = project.rig.matrices(0)
    result = {}
    for name, mesh in project.nodes.items():
        pose = transforms[name]
        points = mesh.v[:, :3] @ pose[:3, :3].T + pose[:3, 3]
        xz = points[:, (0, 2)]
        if len(points) < 3:
            continue
        try:
            outline = xz[ConvexHull(xz).vertices]
        except QhullError:
            continue
        # Always bound the file size for imported models with very smooth profiles.
        step = (len(outline) + 47) // 48
        result[name] = dict(
            xz=outline[::step].round(5).tolist(),
            y=round(float(points[:, 1].max()), 4),
            asset=project.rig.ids[name].asset,
        )
    return result


def view(project, row, tall):
    start, stop = row["local"]
    frames = np.rint(np.linspace(start, stop - 1, min(97, stop - start))).astype(int)
    # Exact endpoints of every named action are always retained.
    steps = set(frames.tolist())
    steps.update(t for a in row["actions"] for t in a["local"] if start <= t < stop)
    steps = sorted(set(steps).union(*((e["local"][0], e["local"][1] - 1) for e in row["effects"])))
    path = []
    for frame in steps:
        sample = project.rig.camera(frame, tall)
        axis = sample.aim
        mark = []
        if info := row["lenses"]["9x16" if tall else "16x9"].get("composition"):
            point = (
                project.rig.matrices(frame)[row["target"]][:3, 3]
                if info["basis"] == "anchor"
                else sample.aim
            )
            mark = np.round(point, 7).tolist()
        if project.rig.lenses[row["shot"], tall].data.screen:
            # The plot reconstructs the centre ray from this endpoint.
            axis = sample.eye + sample.ahead * float((sample.aim - sample.eye) @ sample.ahead)
        path.append(
            [
                frame - start,
                *np.round([*sample.eye, *axis, sample.fov, *sample.right, *sample.up], 7).tolist(),
                *mark,
            ]
        )
    return path


def composition(project, row, tall, screen):
    """Project the final camera back to its sensor, after selection and locking."""
    rig = project.rig
    lens = rig.lenses[row["shot"], tall]
    start, stop = row["local"]
    span = stop - start - 1
    worst = 0.0
    samples = []
    for frame in range(start, stop):
        poses = rig.matrices(frame)
        cam = rig.camera(frame, tall, matrices=poses)
        point = poses[row["target"]][:3, 3] if screen.basis == "anchor" else cam.aim
        wanted = lens.screen_position((frame - start) / span, screen)
        u, v, depth = cam.project(point, 9 / 16 if tall else 16 / 9)
        error = max(abs(u - wanted[0]), abs(v - wanted[1]))
        if depth <= 0 or not error <= 1e-8:
            raise ValueError(f"{row['shot']} at {frame}: selected lens missed {screen.basis} composition")
        worst = max(worst, float(error))
        if frame in (start, start + span // 2, stop - 1):
            uv = cam.project(poses[row["target"]][:3, 3], lens.aspect)
            samples.append(
                dict(
                    frame=frame,
                    expected=list(wanted),
                    uv=[float(u), float(v)],
                    anchor=[float(x) for x in uv[:2]],
                    fov=float(cam.fov),
                    depth_m=float(depth),
                    focus_m=float(cam.focus),
                )
            )
    return dict(
        basis=screen.basis,
        screen=screen.model_dump(exclude_none=True),
        frames=stop - start,
        max_error_uv=worst,
        samples=samples,
    )


def landmarks(project, row):
    """Audit the final two selected lenses, including troughs between action endpoints."""
    groups = {"16x9": row["must_see"], "9x16": row.get("portrait_must_see", row["must_see"])}
    if not any(groups.values()):
        return
    rig = project.rig
    for key, ids in groups.items():
        if ids:
            row["lenses"][key]["landmarks"] = {k: dict(margin=1.0, transmission=1.0) for k in ids}
    for i in range(*row["local"]):
        poses = rig.matrices(i)
        cloud = rig.fx.all(i) if rig.fx else None
        for key, tall in (("16x9", False), ("9x16", True)):
            ids = groups[key]
            if not ids:
                continue
            points = np.array([poses[k][:3, 3] for k in ids])
            camera = rig.camera(i, tall, matrices=poses)
            tx = transmittance(cloud, camera.eye, points, project.scene.environment.haze)
            for name, pt, t in zip(ids, points, tx, strict=True):
                stats = row["lenses"][key]["landmarks"][name]
                u, v, _ = camera.project(pt, 9 / 16 if tall else 16 / 9)
                stats["margin"] = min(stats["margin"], float(u), 1 - float(u), float(v), 1 - float(v))
                stats["transmission"] = min(stats["transmission"], float(t))


def _cluster(coords, edges, budget):
    """Keep contiguous small outlines before selecting long creases.

    Cluster the *crease graph* after measuring dihedrals on the full mesh.
    Simplifying the triangles first would invent facets on smooth castings.
    """
    count = max(8, round(np.sqrt(budget) * 0.55))
    center = (coords.max(0) + coords.min(0)) * 0.5
    step = max(1.0e-6, np.ptp(coords, axis=0).max() / count)
    cells = np.rint((coords - center) / step).astype(np.int64)
    stride = count + 2
    keys = cells @ np.array([1, stride, stride * stride])
    _, groups = np.unique(keys, return_inverse=True)
    groups = groups.reshape(-1)
    sizes = np.bincount(groups)
    points = np.column_stack([np.bincount(groups, weights=a) / sizes for a in coords.T])
    links = groups[edges]
    links.sort(axis=1)
    unique = np.unique(links[links[:, 0] != links[:, 1]], axis=0)
    return points.round(5), unique


def _wire(mesh, asset, budget):
    """A bounded set of creases. External models and footage only expose their boxes."""
    vertices = mesh.v[:, :3].astype(float)
    if asset.startswith("library.") or len(mesh.f) > 200000 or budget < 80:
        corners = np.array(list(product(*zip(vertices.min(0), vertices.max(0)))))
        edges = [(i, j) for i in range(8) for j in range(i + 1, 8) if i ^ j in (1, 2, 4)]
        return dict(points=corners.round(5).ravel().tolist(), lines=np.ravel(edges).tolist(), proxy=True)
    # Text lives on transparent quads. Their rectangular borders would look
    # like panel geometry. Decode the studio's printable ASCII atlas instead.
    ink = mesh.v[:, 11] == INK
    faces = mesh.f[~ink[mesh.f[:, 0]]]
    if not len(faces):
        return _wire(mesh, asset, 0)
    coords, index = np.unique(vertices.round(5), axis=0, return_inverse=True)
    faces = index.reshape(-1)[faces]
    tri = coords[faces]
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    pairs = np.stack([faces, np.roll(faces, 1, axis=1)], axis=2).reshape(-1, 2)
    pairs.sort(axis=1)
    # Encode each undirected edge once. A single sort on scalar keys keeps
    # detailed castings in the viewer without raising the output line budget.
    code = pairs[:, 0].astype(np.int64) * len(coords) + pairs[:, 1]
    order = np.argsort(code, kind="stable")
    start = np.r_[0, np.flatnonzero(np.diff(code[order])) + 1]
    count = np.diff(np.r_[start, len(code)])
    edges = pairs[order[start]]
    a, b = order[start] // 3, order[start + count - 1] // 3
    keep = (count != 2) | (np.einsum("ij,ij->i", normals[a], normals[b]) < 0.957)
    edges = edges[keep]
    if len(edges) > 2 * budget:
        coords, edges = _cluster(coords, edges, budget)
    if len(edges) > budget:
        delta = coords[edges[:, 1]] - coords[edges[:, 0]]
        edges = edges[np.argsort(-np.sum(delta * delta, axis=1), kind="stable")[:budget]]
    if not len(edges):
        return _wire(mesh, asset, 0)
    used, indices = np.unique(edges.ravel(), return_inverse=True)
    points = coords[used].ravel().tolist()
    letters = []
    if ink.sum() % 4 == 0:
        for quad in mesh.v[ink][:1024].reshape(-1, 4, mesh.v.shape[1]):
            uv = quad[:, 6:8]
            lo, hi = uv.min(0), uv.max(0)
            if not np.allclose(hi - lo, [1 / 16, 1 / 8], atol=1e-5):
                continue
            code = round(lo[0] * 16 + 16 * (7 - 8 * lo[1]))
            if not 33 <= code <= 126:
                continue
            pts = quad[:, :3].astype(float)
            ids = len(points) // 3
            letters.append([ids, chr(code)])
            for point in (pts.mean(0), pts[uv[:, 0] == hi[0]].mean(0), pts[uv[:, 1] == hi[1]].mean(0)):
                points.extend(point.round(6).tolist())
    return dict(points=points, lines=indices.ravel().tolist(), letters=letters, proxy=False)


def diagram(project, row, paths, geometry):
    """Measured subject lines, mounted landmarks and sample markers. No textures or light pass."""
    rig = project.rig
    members = list(
        dict.fromkeys(
            [
                row["target"].partition(":")[0],
                *row["include"],
                *(k.partition(":")[0] for k in row.get("portrait_must_see", row["must_see"])),
            ]
        )
    )
    for name in members:
        if name not in geometry:
            budget = 19000 - sum(len(v["lines"]) // 2 for v in geometry.values())
            geometry[name] = _wire(project.nodes[name], rig.ids[name].asset, min(6100, budget))
    paths["members"] = members
    paths["motion"] = []
    paths["media"] = []
    sources = (
        [s for s in rig.fx.sources.values() if s.spec.start < row["local"][1] and s.until > row["local"][0]]
        if rig.fx
        else []
    )
    paths["sources"] = [dict(name=s.spec.id, kind=s.spec.kind) for s in sources]
    for lens in paths["16x9"]:
        local = lens[0]
        t = row["local"][0] + local
        poses = rig.matrices(t)
        matrices = [poses[k][:3].ravel() for k in members]
        anchors = [poses[k][:3, 3] for k in row.get("portrait_must_see", row["must_see"])]
        paths["motion"].append([local, *np.concatenate(matrices + anchors).round(7).tolist()])
        media = []
        for source in sources:
            packet = source.packet(t)
            # Fixed subset by per-birth random value, so marks don't jump as old particles expire.
            chosen = packet[packet[:, 15] < 6.28319 * min(1, 48 / source.capacity)][:48, :4]
            media.append(
                [
                    len(packet),
                    *source.transform(t)[:3, 3].round(5).tolist(),
                    *chosen.astype(float).round(5).ravel().tolist(),
                ]
            )
        paths["media"].append(media)


def page(doc, diagram):
    data = dumps(dict(plan=doc, geometry=diagram))
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    templates = PACKAGE / "viewer"
    return (
        (templates / "stage.html")
        .read_text("utf-8")
        .replace("/*CSS*/", (templates / "stage.css").read_text("utf-8"))
        .replace("/*JS*/", (templates / "stage.js").read_text("utf-8"))
        .replace("/*DATA*/", data)
    )
