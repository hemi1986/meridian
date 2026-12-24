"""Private, portable character shelves. Materialize just the selected cast in a new set."""

import tempfile
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter
from scipy.spatial.transform import Rotation

from .acting import Performance, Performer
from .delivery import atomic_copy
from .glb import Model
from .io import checksum, local, read, write_yaml
from .motion import pose
from .project import Project
from .spec import Name, Record, Reference


class Role(Record):
    version: Literal[1] = 1
    id: Name
    name: str = Field(min_length=1, max_length=128)
    tags: list[Annotated[str, Field(min_length=1, max_length=72)]] = Field(
        default_factory=list, max_length=64
    )
    credit: str = Field(min_length=1, max_length=1200)
    rights: Literal["licensed", "project"]
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    height_m: float = Field(gt=0)
    triangles: int = Field(gt=0)
    vertices: int = Field(gt=0)
    materials: int = Field(ge=0)
    joints: int = Field(gt=0)
    targets: int = Field(ge=0)
    clips: list[str]


def add(library, file, key, name, credit, rights, tags):
    key = TypeAdapter(Name).validate_python(key)
    root = Path(library).resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = local(root, key)
    if target.exists() or (root / key).is_symlink():
        raise ValueError(f"{key} already exists. Choose a new role ID.")
    source = Path(file).resolve()
    if source.suffix.lower() != ".glb" or source.stat().st_size > 256 * 1024**2:
        raise ValueError("use a GLB up to 256 MiB")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staged = Path(tmp) / "role"
        path = staged / "actor.glb"
        atomic_copy(source, path)
        model = Model(path)
        if not model.skin:
            raise ValueError("cast-add needs an upright, skinned character")
        rig = Performer(model.skin, Performance(), 24, 1.0)
        role = Role(
            id=key,
            name=name or key,
            tags=list(dict.fromkeys(tags)),
            credit=credit,
            rights=rights,
            sha256=checksum(path),
            height_m=round(float(model.high[1] - rig.floor), 4),
            triangles=model.triangles,
            vertices=model.vertices,
            materials=len(model.materials),
            joints=len(model.skin.bones),
            targets=len({n for names in model.skin.labels.values() for n in names}),
            clips=list(model.skin.clips),
        )
        write_yaml(staged / "role.yaml", role.model_dump())
        staged.rename(target)
    return dict(directory=target, role=role.model_dump())


def inventory(root, tags):
    if not root.is_dir():
        raise ValueError(f"character library not found: {root}")
    roles = {}
    for file in sorted(root.glob("*/role.yaml")):
        folder = file.parent
        if folder.is_symlink() or file.is_symlink():
            raise ValueError("use local character folders")
        record = Role.model_validate(read(local(root, file.relative_to(root))))
        if record.id != folder.name:
            raise ValueError(f"unexpected character ID in {folder.name}")
        if not set(tags).issubset(record.tags):
            continue
        actor = local(root, Path(record.id) / "actor.glb")
        if not actor.is_file() or checksum(actor) != record.sha256:
            raise ValueError(f"{record.id}: missing or changed character GLB")
        roles[record.id] = record
    return roles


def assignments(p, roles, replace):
    groups = {}
    for slot, key in replace:
        name, sep, index = slot.partition(":")
        if key not in roles:
            raise ValueError(f"role not in selection: {key}")
        group = p.rig.crowds.get(name)
        if group is None:
            raise ValueError(f"{name}: expected set.crowd@1")
        if not sep and group.spec.count != 1:
            raise ValueError(f"{name}: specify a zero-based place, e.g. {name}:0")
        i = int(index) if sep else 0
        selected = groups.setdefault(name, {})
        if i < 0 or i >= group.spec.count or i in group.spec.reserved or i in selected:
            raise ValueError(f"{slot}: invalid, reserved or duplicate place")
        selected[i] = roles[key]
    return groups


def materialize(root, p, groups, folder):
    refs = []
    bound = {}
    for name, info in p.refs.items():
        if info.get("file"):
            atomic_copy(local(p.root, info["file"]), local(folder, info["file"]))
    if p.refs:
        refs = [r for r in read(local(p.root, "references.yaml"))["references"] if r["id"] in p.refs]
    scene = p.scene.model_dump(mode="json", exclude_none=True)
    objects = []
    assigned = []
    names = set(p.rig.ids)
    for obj in scene["objects"]:
        name = obj["id"]
        if name not in groups:
            objects.append(obj)
            continue
        company = p.rig.crowds[name]
        spec = company.spec
        reserved = sorted([*spec.reserved, *groups[name]])
        retain = len(reserved) < spec.count
        if retain:
            obj["params"]["reserved"] = reserved
            objects.append(obj)
        placement = pose(p.rig.ids[name])
        for number, (i, role) in enumerate(sorted(groups[name].items())):
            ref = "r" + role.sha256[:20]
            if ref not in bound:
                if ref in scene["references"]:
                    existing = scene["references"][ref]
                    if (
                        existing.get("sha256") != role.sha256
                        or existing["role"] != "mesh"
                        or existing["rights"] != role.rights
                        or existing["credit"] != role.credit
                    ):
                        raise ValueError(f"{role.id}: conflicting project reference")
                else:
                    file = f"assets/references/cast-{ref}.glb"
                    target = local(folder, file)
                    if target.exists():
                        raise ValueError("cast filename already used")
                    atomic_copy(local(root, Path(role.id) / "actor.glb"), target)
                    refs.append(dict(id=ref, file=file, title=role.name, kind="model"))
                    scene["references"][ref] = Reference(
                        role="mesh",
                        origin="supplied",
                        use=f"Character {role.id} from local cast",
                        credit=role.credit,
                        rights=role.rights,
                        sha256=role.sha256,
                    ).model_dump(mode="json", exclude_none=True)
                bound[ref] = role
            elif bound[ref] != role:
                raise ValueError(f"{role.id}: same GLB under multiple roles. Reuse its first ID.")
            person = company.people[i]
            offset, turn = company.places[i]
            actor = name
            if retain or number:
                actor = f"{name[:40]}-cast-{i}"
                if actor in names:
                    raise ValueError(f"rename colliding object {actor}")
                names.add(actor)
            cues = [c.model_copy(update=dict(frame=spec.start(c, i), stagger=0)) for c in spec.advances]
            act = Performance(
                seed=person.seed,
                speed_m_s=spec.speed_m_s,
                advances=cues,
                walks=spec.walks,
                energy=spec.energy,
                gaze_deg=spec.cast[i].gaze_deg if i < len(spec.cast) else 0,
                gesture="talk" if spec.formation == "circle" else "natural",
            )
            # Rows and queues inherit the exact original angles, including side-on paths.
            if spec.formation == "circle":
                rotation = (
                    Rotation.from_matrix(placement[:3, :3] @ turn)
                    .as_euler("xyz", degrees=True, suppress_warnings=True)
                    .tolist()
                )
            else:
                rotation = list(p.rig.ids[name].rot)
            addition = dict(
                id=actor,
                asset="library.actor@1",
                refs=list(dict.fromkeys([*obj.get("refs", []), ref])),
                pos=(placement[:3, :3] @ offset + placement[:3, 3]).tolist(),
                rot=rotation,
                params=dict(source=ref, performance=act.model_dump(mode="json", exclude_defaults=True)),
            )
            if "attach" in obj:
                addition["attach"] = obj["attach"]
            objects.append(addition)
            assigned.append(
                dict(
                    object=actor,
                    slot=f"{name}:{i}",
                    role=role.id,
                    source=ref,
                    seed=person.seed,
                    omitted_prop=person.carry if person.carry != "none" else None,
                )
            )
    scene["objects"] = objects
    write_yaml(folder / "references.yaml", dict(version=1, references=refs))
    write_yaml(folder / "studio/scene.yaml", scene)
    result = Project(folder)
    return dict(
        assigned=assigned,
        identity=result.identity,
        frames=result.scene.length,
        unique_models=len(bound),
        remaining_extras=sum(c.spec.count - len(c.spec.reserved) for c in result.rig.crowds.values()),
    )


def cast(library, *, tags=(), scene=None, replace=(), out=None):
    root = Path(library).resolve()
    roles = inventory(root, tags)
    if not (scene or replace or out):
        entries = []
        for role in roles.values():
            item = role.model_dump()
            portrait = root / role.id / "portrait.png"
            if not portrait.is_symlink() and portrait.is_file():
                item["portrait"] = local(root, portrait.relative_to(root)).as_posix()
            entries.append(item)
        return dict(roles=entries, count=len(roles))
    if not (scene and replace and out):
        raise ValueError("provide --scene, --replace SLOT ID and --out together")
    p = Project(scene)
    groups = assignments(p, roles, replace)
    dest = Path(out).resolve()
    if dest.exists() or Path(out).is_symlink() or dest.is_relative_to(root) or dest.is_relative_to(p.root):
        raise ValueError("choose a new destination outside the source set and character library")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / "set"
        result = materialize(root, p, groups, staged)
        staged.rename(dest)
    return dict(project=dest, **result)
