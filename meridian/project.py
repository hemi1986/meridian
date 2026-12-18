"""Read the project graph, check references, and compile pure mesh artefacts."""

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from . import geo
from .catalog import recipe, vehicles
from .director import load
from .io import checksum, digest, intact, intermediate, local, read, revision, write_json
from .motion import Rig

# Blue Marble, 21600 x 10800. Retain the decompression-bomb check for larger images.
Image.MAX_IMAGE_PIXELS = 250_000_000


def references(root, scene, models=None):
    path = local(root, "references.yaml")
    refs = {}
    if path.exists():
        manifest = read(path)
        if manifest.get("version") != 1:
            raise ValueError("references.yaml requires version 1")
        for r in manifest.get("references", []):
            name = r["id"]
            if name in refs:
                raise ValueError(f"duplicate reference {name}")
            refs[name] = r
    result = {}
    for name, spec in scene.references.items():
        if name not in refs:
            raise ValueError(f"{name} not listed in references.yaml")
        r = refs[name]
        url = r.get("url")
        if url and not re.fullmatch(r"https?://[^\s]+", url):
            raise ValueError(f"invalid provenance URL {name}")
        record = dict(
            id=name,
            role=spec.role,
            origin=spec.origin,
            rights=spec.rights,
            credit=spec.credit,
            use=spec.use,
            url=url,
            title=r.get("title"),
            window=spec.window,
        )
        if spec.model:
            record.update(model=spec.model, prompt=spec.prompt, seed=spec.seed)
        if r.get("file"):
            if not re.fullmatch(r"assets/references/[^/:\\]+", r["file"]):
                raise ValueError(f"{name} file must sit directly in assets/references")
            source = local(root, r["file"])
            if not source.is_file():
                raise ValueError(f"missing reference file {r['file']}")
            sha = checksum(source)
            if spec.sha256 and sha != spec.sha256:
                raise ValueError(f"changed reference file {r['file']}")
            record.update(file=r["file"], sha256=sha)
            if spec.role == "plate":
                from .plate import Plate

                if spec.window:
                    raise ValueError("plate input does not take a study window")
                asset = Plate(source)
                record.update(asset.describe())
                if models is not None:
                    models[name] = asset
            elif spec.role == "mesh":
                from .glb import Model

                if spec.window:
                    raise ValueError("mesh input does not take a time window")
                asset = Model(source)
                record.update(asset.describe())
                if models is not None:
                    models[name] = asset
            else:
                from .studies import probe

                record.update(probe(source, spec.window, spec.role == "texture"))
        elif not url or spec.role == "texture" or spec.sha256:
            raise ValueError(f"{name} needs a local reference")
        else:
            record.update(status="link-only")
        result[name] = record
    return result


@dataclass
class Mesh:
    name: str
    key: str
    v: np.ndarray
    f: np.ndarray
    auxiliary: np.ndarray | None = None

    def summary(self):
        return dict(
            id=self.name,
            key=self.key,
            vertices=len(self.v),
            triangles=len(self.f),
            lower=self.v[:, :3].min(0),
            upper=self.v[:, :3].max(0),
            materials=np.unique(self.v[:, 11]).astype(int).tolist(),
        )


class Project:
    def __init__(self, path, cache=None):
        path = Path(path).expanduser().resolve()
        if path.is_file():
            self.file = path
            self.root = path.parent.parent if path.parent.name == "studio" else path.parent
            if path.parent.name == "compiled" and path.parent.parent.name == ".meridian":
                self.root = path.parent.parent.parent
        else:
            self.root = path
            self.file = local(path, "studio/scene.yaml")
        self.cache = Path(cache).resolve() if cache else local(self.root, ".meridian")
        self.scene = load(self.root, self.file)
        self.models = {}
        self.refs = references(self.root, self.scene, self.models)
        self.rig = Rig(self.scene, self.models)
        self.materials = []
        used = sorted(
            {
                self.rig.params[o.id]["source"]
                for o in self.rig.order
                if recipe(o.asset).family in ("glb", "actor")
            }
        )
        for name in used:
            if name not in self.models:
                raise ValueError(f"{name} needs a declared mesh reference")
            self.models[name].offset = len(self.materials)
            self.materials.extend(self.models[name].materials)
        if len(self.materials) > 128:
            raise ValueError("limit each scene to 128 imported materials")
        self.textures = {k: v for k, v in self.refs.items() if v["role"] == "texture"}
        self.identity = digest(self.scene, self.refs)
        self.meshes = {}
        self.draws = {}
        self.nodes = {}
        self._geometry = None

    @property
    def geometry(self):
        if self._geometry is None:
            self.compile()
        return self._geometry

    def mesh(self, asset, params, seed, draw):
        # Limit the geometry dependency set to the selected builder. Changing a
        # room prop must not evict station meshes.
        source = draw.__module__.partition(".")[2].replace(".", "/") + ".py"
        key = digest(asset, params, seed, revision("geo.py", "generators/hardware.py", source))
        if key in self.meshes:
            return self.meshes[key]
        path = self.cache / "meshes" / (key + ".npz")
        v = f = None
        if intact(path):
            try:
                with np.load(path, allow_pickle=False) as stored:
                    if stored["key"].item() == key:
                        v, f = stored["v"], stored["f"]
            except (ValueError, KeyError, OSError, EOFError):
                v = None
        if v is None:
            inputs = params.copy()
            if asset in ("library.glb@1", "library.actor@1", "library.plate@1"):
                inputs["model"] = self.models[inputs["source"]]
            v, f = geo.build(draw, seed, **inputs)
            with intermediate(path) as tmp:
                np.savez(tmp, key=key, v=v, f=f)
        if (
            v.ndim != 2
            or v.shape[1] != 12
            or f.ndim != 2
            or f.shape[1] != 3
            or f.max() >= len(v)
            or f.min() < 0
        ):
            raise ValueError(f"invalid compiled mesh {key}")
        item = Mesh(asset, key, v, f)
        self.meshes[key] = item
        return item

    def compile(self):
        if self._geometry is not None:
            return self._geometry
        matrices = self.rig.matrices(0)
        fixed = []
        fixed_auxiliary = []
        keys = []
        self.draws = {}
        for obj in self.rig.order:
            seed = obj.seed if obj.seed is not None else int(digest(self.scene.seed, obj.id)[:8], 16)
            params = self.rig.params[obj.id].copy()
            if recipe(obj.asset).family in ("glb", "actor"):
                name = params["source"]
                params.update(sha=self.refs[name]["sha256"], offset=self.models[name].offset)
            if obj.id in self.rig.plates:
                params.update(sha=self.refs[params["source"]]["sha256"])
            mesh = self.mesh(obj.asset, params, seed, recipe(obj.asset).build)
            if obj.id in self.rig.actors:
                # Allocate independent BVH ranges even when two instances share a mesh and clip.
                player = self.rig.actors[obj.id]
                vertices = mesh.v.copy()
                if len(vertices) != len(player.skin.bind):
                    raise ValueError("invalid actor mesh cache")
                player.vertices(0, vertices)
                unique = digest(mesh.key, obj.id, self.scene.fps, revision("skin.py"))
                mesh = Mesh(mesh.name, unique, vertices, mesh.f)
            if recipe(obj.asset).family in ("glb", "actor"):
                coords = self.models[params["source"]].auxiliary
                if coords is not None:
                    if len(coords) != len(mesh.v):
                        raise ValueError("inconsistent secondary vertex data")
                    mesh = Mesh(mesh.name, mesh.key, mesh.v, mesh.f, coords)
            if obj.id in self.rig.plates:
                mesh = Mesh(mesh.name, digest(mesh.key, obj.id), mesh.v, mesh.f)
            self.nodes[obj.id] = mesh
            if self.rig.static[obj.id]:
                tr = matrices[obj.id]
                v = mesh.v.copy()
                v[:, :3] = v[:, :3] @ tr[:3, :3].T + tr[:3, 3]
                v[:, 3:6] = v[:, 3:6] @ tr[:3, :3].T
                fixed.append((v, mesh.f))
                fixed_auxiliary.append(mesh.auxiliary)
                keys.append((mesh.key, tr))
            else:
                self.draws[obj.id] = mesh
        if fixed:
            ao = None
            if any(u is not None for u in fixed_auxiliary):
                ao = np.vstack(
                    [
                        coords if coords is not None else vertices[:, 6:9]
                        for coords, (vertices, _) in zip(fixed_auxiliary, fixed)
                    ]
                )
            self.draws = {"@world": Mesh("@world", digest(keys), *geo.merge(fixed), ao), **self.draws}
        for parent, j, name in self.rig.shoes:
            self.draws[name] = self.mesh("port.shoe@1", {}, 0, vehicles.latch)
        self._geometry = digest([(name, item.key) for name, item in self.draws.items()])
        return self._geometry

    def describe(self):
        return dict(
            id=self.scene.id,
            title=self.scene.title,
            plan=self.identity,
            fps=self.scene.fps,
            length=self.scene.length,
            seconds=self.scene.length / self.scene.fps,
            shots=[
                dict(
                    id=s.id,
                    range=self.rig.spans[s.id],
                    note=s.note,
                    portrait=s.portrait is not None,
                    subject=s.subject,
                )
                for s in self.scene.shots
            ],
            objects=[
                dict(
                    id=o.id,
                    asset=o.asset,
                    attach=o.attach,
                    params=self.rig.params[o.id],
                    anchors=list(self.rig.anchors[o.id]),
                    baked=self.rig.static[o.id],
                )
                for o in self.rig.order
            ],
            references=list(self.refs.values()),
            docking={k: a.m.model_dump() for k, a in self.rig.berths.items()},
        )

    def manifest(self):
        self.compile()
        doc = dict(
            **self.describe(),
            geometry=self.geometry,
            vertices=sum(len(i.v) for i in self.draws.values()),
            triangles=sum(len(i.f) for i in self.draws.values()),
            meshes={n: m.summary() for n, m in self.nodes.items()},
        )
        write_json(self.cache / "compiled" / (self.identity + ".json"), doc)
        return doc
