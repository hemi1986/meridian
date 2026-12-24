"""Read the project graph, check references, and compile pure mesh artefacts."""

import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image

from . import geo
from .catalog import builder_sources, recipe, vehicles
from .director import load
from .generators import finishes
from .io import checksum, digest, intact, intermediate, local, read, revision, write_json
from .motion import Rig

# Blue Marble, 21600 x 10800. Retain the decompression-bomb check for larger images.
Image.MAX_IMAGE_PIXELS = 250_000_000


def references(root, scene, models=None):
    return read_references(root, scene.references, models)


def read_references(root, bindings, models=None):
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
    for name, spec in bindings.items():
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
            if spec.role == "font":
                from .generators.lettering import load_font

                if spec.window:
                    raise ValueError("fonts have no time window")
                face = load_font(source)
                record.update(kind="font", family=face.getname()[0])
                if models is not None:
                    models[name] = face
            elif spec.role == "plate":
                from .plate import Plate

                if spec.window:
                    raise ValueError("plate input does not take a study window")
                asset = Plate(source)
                record.update(asset.describe())
                if models is not None:
                    models[name] = asset
            elif spec.role == "mesh":
                from .forge import load_mesh

                if spec.window:
                    raise ValueError("mesh input does not take a time window")
                asset = load_mesh(source)
                record.update(asset.describe())
                if models is not None:
                    models[name] = asset
            else:
                from .studies import probe

                record.update(probe(source, spec.window, spec.role == "texture"))
                if spec.role == "print" and record["kind"] != "image":
                    raise ValueError(f"{name}: fabric prints require a local raster image")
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
    circuits: np.ndarray | None = None
    import_wear: np.ndarray | None = None
    aging_report: dict | None = None

    def summary(self):
        kinds = np.unique(self.v[:, 11]).astype(int).tolist()
        return dict(
            id=self.name,
            key=self.key,
            vertices=len(self.v),
            triangles=len(self.f),
            lower=self.v[:, :3].min(0),
            upper=self.v[:, :3].max(0),
            materials=kinds,
            finish_slots=finishes.slots(kinds),
            **({"aging": self.aging_report} if self.aging_report is not None else {}),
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
        self.rig = Rig(self.scene, self.models, cache=self.cache)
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
        self.fabric_prints = sorted(
            {(c.spec.print, c.spec.color) for c in self.rig.cloths.values() if c.spec.print}
        )
        if len(self.fabric_prints) > 16:
            raise ValueError("use at most 16 distinct fabric prints per set")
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

    def mesh(self, asset, params, seed, draw, finish_map=None, edge_mm=0.0, soil=None):
        # Limit the geometry dependency set to the selected builder. Changing a
        # room prop must not evict station meshes.
        # A GLB variant shares only the original, undeformed disk cache. Material
        # offsets, axis conversion and measured scale are part of that cache key.
        glb_policy = params.get("aging") if asset == "library.glb@1" else None
        raw_params = {k: v for k, v in params.items() if k != "aging"} if glb_policy else params
        key = digest(
            asset, raw_params, seed, revision("geo.py", "generators/hardware.py", *builder_sources(draw))
        )
        if edge_mm:
            key = digest(key, "edge-mm", edge_mm, revision("generators/finishes.py"))
        raw_key = key
        if glb_policy:
            key = digest(key, glb_policy, revision("glb_aging.py", "aging.py", "generators/finishes.py"))
        stamp = self.models[params["source"]].info.aging if asset == "library.prop@1" else None
        if finish_map:
            key = digest(raw_key, finish_map, revision("generators/finishes.py"))
        if stamp and stamp.wear:
            key = digest(key, "weathered", revision("aging.py"))
        if soil is not None:
            if recipe(asset).family != "static":
                raise ValueError(f"{asset}: indoor soil needs a procedural mesh")
            key = digest(key, "indoor-soil-1", soil)
        if key in self.meshes:
            return self.meshes[key]
        path = self.cache / "meshes" / (raw_key + ".npz")
        v = f = None
        if intact(path):
            try:
                with np.load(path, allow_pickle=False) as stored:
                    if stored["key"].item() == raw_key:
                        v, f = stored["v"], stored["f"]
            except (ValueError, KeyError, OSError, EOFError):
                v = None
        if v is None:
            inputs = raw_params.copy()
            if asset == "kit.type@1" and inputs.get("font"):
                inputs["typeface"] = self.models[inputs["font"]]
            if asset in ("library.glb@1", "library.actor@1", "library.plate@1", "library.prop@1"):
                inputs["model"] = self.models[inputs["source"]]
            # Props have already passed the mesh and normal checks. Preserve
            # their float32 components instead of normalising them a second time.
            if asset == "library.prop@1":
                v, f = draw(**inputs)
            else:
                with geo.finish_edges(edge_mm, finishes.edge_surfaces() if edge_mm else None):
                    v, f = geo.build(draw, seed, **inputs)
            with intermediate(path) as tmp:
                np.savez(tmp, key=raw_key, v=v, f=f)
        if (
            v.ndim != 2
            or v.shape[1] != 12
            or f.ndim != 2
            or f.shape[1] != 3
            or f.max() >= len(v)
            or f.min() < 0
        ):
            raise ValueError(f"invalid compiled mesh {key}")
        if finish_map:
            finishes.substitute(v, finish_map)
        # Preserve the pre-transform position through static batching. Industrial
        # surfaces use this channel for metric wear, glTF uses it for AO/alpha.
        finished = v[:, 11] >= finishes.START
        local_points = v[:, :3] if finished.any() else None
        if local_points is not None:
            channels = v[:, 6:8].copy() if stamp and stamp.wear else None
            # One registration per object, never per triangle. The same part
            # keeps its scratches when it moves between fixed and moving sets.
            phase = np.random.default_rng([seed, 7109]).random(2)
            # Sealed floors carry oil and tyre distance. Landscape stock keeps
            # grain direction, flow coordinates or root-to-tip blade weights.
            v[finished & (v[:, 11] < finishes.SEALER), 6:8] = phase
            # Rolled and coated parts keep a signed, metric bend along with
            # their object phase. Recompute from the original mesh even for a
            # portable prop. Existing material numbers retain both seed lanes.
            shaped = (v[:, 11] >= finishes.LACQUER) & (v[:, 11] <= finishes.PRESSED)
            if shaped.any():
                v[shaped, 6] = finishes.curvature(v, f)[shaped]
            if channels is not None:
                from .aging import register

                local_points = register(v, channels, stamp)
            if soil is not None:
                # The stock phase lane is unused for texture coordinates. Keep the
                # signed curvature in X. Imported assets retain their authored UVs.
                indoor = finished & (
                    (v[:, 11] < finishes.SEALER) | np.isin(v[:, 11], (finishes.LIME, finishes.STONEWARE))
                )
                if channels is not None:
                    # Preserve the existing per-vertex kit wear masks.
                    indoor &= v[:, 7] > -2.0
                v[indoor, 7] = -16.0 - soil
        import_wear = report = None
        if glb_policy:
            from .glb_aging import ImportAging, dress

            model = self.models[params["source"]]
            v, f, local_points, import_wear, report = dress(
                model, v, f, ImportAging.model_validate(glb_policy)
            )
        item = Mesh(asset, key, v, f, local_points, import_wear=import_wear, aging_report=report)
        self.meshes[key] = item
        return item

    def compile(self):
        if self._geometry is not None:
            return self._geometry
        matrices = self.rig.matrices(0)
        fixed = []
        fixed_auxiliary = []
        fixed_circuits = []
        slots = self.scene.environment.light_slots
        keys = []
        self.draws = {}
        self.wave_chop = None
        self.optical = False
        for obj in self.rig.order:
            seed = obj.seed if obj.seed is not None else int(digest(self.scene.seed, obj.id)[:8], 16)
            params = self.rig.params[obj.id].copy()
            if obj.asset == "kit.type@1" and params.get("font"):
                params.update(sha=self.refs[params["font"]]["sha256"])
            if recipe(obj.asset).family in ("glb", "actor"):
                name = params["source"]
                params.update(sha=self.refs[name]["sha256"], offset=self.models[name].offset)
            if obj.id in self.rig.plates or recipe(obj.asset).family == "prop":
                params.update(sha=self.refs[params["source"]]["sha256"])
            if obj.finish_map and recipe(obj.asset).family not in ("static", "prop"):
                raise ValueError(f"{obj.id}: finish_map needs a procedural part or a rigid .mprop")
            if obj.edge_mm and recipe(obj.asset).family != "static":
                raise ValueError(f"{obj.id}: edge_mm needs a rigid procedural recipe")
            if obj.id in self.rig.crowds:
                # The bind mesh and its in-memory joint weights are generated together.
                if obj.soil is not None:
                    raise ValueError(f"{obj.id}: indoor soil needs a procedural mesh")
                company = self.rig.crowds[obj.id]
                code = revision("geo.py", *builder_sources(recipe(obj.asset).build))
                unique = digest(obj.asset, obj.id, params, seed, self.scene.fps, code)
                mesh = Mesh(obj.asset, unique, *company.mesh())
            else:
                mesh = self.mesh(
                    obj.asset, params, seed, recipe(obj.asset).build, obj.finish_map, obj.edge_mm, obj.soil
                )
            if obj.id in self.rig.actors:
                # Allocate independent BVH ranges even when two instances share a mesh and clip.
                player = self.rig.actors[obj.id]
                vertices = mesh.v.copy()
                if len(vertices) != len(player.skin.bind):
                    raise ValueError("invalid actor mesh cache")
                player.vertices(0, vertices)
                unique = digest(
                    mesh.key,
                    obj.id,
                    self.scene.fps,
                    self.identity if player.spec.performance and player.spec.performance.reach else None,
                    revision("skin.py", "acting.py", "crowd.py", "generators/wardrobe.py"),
                )
                mesh = Mesh(mesh.name, unique, vertices, mesh.f)
            if obj.id in self.rig.cloths:
                # Each instance has its own moving ray geometry, even with a shared cut and print.
                body = self.rig.cloths[obj.id]
                vertices = mesh.v.copy()
                body.vertices(0, vertices)
                aux = body.register(self, vertices)
                unique = digest(mesh.key, obj.id, body.base_key, sha256(vertices).hexdigest(), aux[0])
                mesh = Mesh(mesh.name, unique, vertices, mesh.f, aux)
            if recipe(obj.asset).family in ("glb", "actor"):
                coords = self.models[params["source"]].auxiliary
                if coords is not None and mesh.auxiliary is None:
                    if len(coords) != len(mesh.v):
                        raise ValueError("inconsistent secondary vertex data")
                    mesh = Mesh(mesh.name, mesh.key, mesh.v, mesh.f, coords)
            if obj.id in self.rig.plates:
                mesh = Mesh(mesh.name, digest(mesh.key, obj.id), mesh.v, mesh.f)
            channel = slots.get(obj.id, 0)
            if channel:
                # A mesh used on two different circuits requires independent triangle
                # IDs in ray queries, even if its generator inputs are identical.
                mesh = Mesh(
                    mesh.name,
                    digest(mesh.key, "circuit", channel),
                    mesh.v,
                    mesh.f,
                    mesh.auxiliary,
                    np.full(len(mesh.v), channel, np.int32),
                    mesh.import_wear,
                    mesh.aging_report,
                )
            # Keep the reference plane consistent for probes, direct, depth
            # and forward passes. Check the final transform even for a tiled
            # .mprop or a rigid lake parented to an assembly.
            if obj.asset == "land.lake@1" or recipe(obj.asset).family == "prop":
                water = mesh.v[:, 11] == finishes.LAKE
                if water.any():
                    normals = mesh.v[water, 3:6] @ matrices[obj.id][:3, :3].T
                    if not self.rig.static[obj.id] or not np.allclose(normals, (0, 1, 0), atol=1.0e-5):
                        raise ValueError(
                            f"{obj.id}: open water needs a stationary horizontal surface facing upwards"
                        )
                    amplitude = mesh.v[water, 6]
                    if not (0 <= amplitude.min() and amplitude.max() <= 1.650001):
                        raise ValueError(f"{obj.id}: invalid open water chop")
                    self.wave_chop = max(self.wave_chop or 0.0, float(amplitude.max()))
            self.nodes[obj.id] = mesh
            if not self.optical and np.any(
                (mesh.v[:, 11] >= finishes.OPTICAL_GLASS) & (mesh.v[:, 11] <= finishes.MENISCUS)
            ):
                self.optical = True
            if self.rig.static[obj.id]:
                tr = matrices[obj.id]
                v = mesh.v.copy()
                v[:, :3] = v[:, :3] @ tr[:3, :3].T + tr[:3, 3]
                v[:, 3:6] = v[:, 3:6] @ tr[:3, :3].T
                fixed.append((v, mesh.f))
                fixed_auxiliary.append(mesh.auxiliary)
                if slots:
                    fixed_circuits.append(mesh.circuits if channel else np.zeros(len(v), np.int32))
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
            channels = np.concatenate(fixed_circuits) if fixed_circuits else None
            self.draws = {
                "@world": Mesh("@world", digest(keys), *geo.merge(fixed), ao, channels),
                **self.draws,
            }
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
        if self.scene.environment.impressions:
            from .impressions import bake

            doc["impressions"] = [mark.describe() for mark in bake(self)]
        write_json(self.cache / "compiled" / (self.identity + ".json"), doc)
        return doc
