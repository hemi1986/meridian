"""Record the actual meshes of a resolved, static design.

For an older studio a trusted operator may copy this single file next to that
studio's studio.py and run it using that installation. A design never supplies
code, an interpreter, a search path or a command to Meridian.
"""

import hashlib
from pathlib import Path

import numpy as np


def array_sha(array):
    if array is None:
        return None
    data = np.ascontiguousarray(array)
    if data.dtype.hasobject:
        raise ValueError("geometry records require numeric data")
    h = hashlib.sha256(f"{data.dtype.str} {data.shape}\n".encode("ascii"))
    h.update(data.tobytes() if not data.size else memoryview(data).cast("B"))
    return h.hexdigest()


def summarize(project):
    project.compile()
    models = {}
    seen = {}
    for name, mesh in sorted(project.nodes.items()):
        if id(mesh) not in seen:
            seen[id(mesh)] = dict(
                key=mesh.key,
                vertices=len(mesh.v),
                triangles=len(mesh.f),
                attributes=array_sha(mesh.v),
                indices=array_sha(mesh.f),
                auxiliary=array_sha(getattr(mesh, "auxiliary", None)),
                circuits=array_sha(getattr(mesh, "circuits", None)),
                **(
                    {"import_wear": array_sha(mesh.import_wear)}
                    if getattr(mesh, "import_wear", None) is not None
                    else {}
                ),
            )
        models[name] = seen[id(mesh)]
    matrices = project.rig.matrices(0)
    return dict(models=models, anchors={k: array_sha(m) for k, m in sorted(matrices.items())})


def signature(project, venue, ledger, models):
    """Fingerprint this layout with a particular set of builder keys."""
    from meridian.io import digest

    fixes = {
        o.id: dict(mesh=models[o.id]["key"], mount=o.attach, pos=o.pos, rot=o.rot, motion=o.motion)
        for o in project.scene.objects
    }
    value = digest("set-1", venue.seed, fixes, venue.floor, venue.environment, project.textures)
    visible = getattr(venue, "visible_flashes", ())
    if visible:
        from meridian.skyline import directions

        value = digest(digest(value, visible), directions(ledger["lightning"]))
    return value


def inspect(root, cache, *, project=None, evidence=None):
    """Reconstruct the original signature before considering a new revision."""
    from meridian.io import checksum, local, read
    from meridian.project import Project
    from meridian.venue import Venue

    root = Path(root).resolve()
    scene = local(root, "shoot/sets/set/studio/scene.yaml")
    stage = local(root, "shoot/stage.json")
    venue_file = local(root, "venue.yaml")
    ledger = read(stage)["sets"]["set"]
    venue = Venue.model_validate(read(venue_file))
    header = dict(
        version=1,
        stage_sha256=checksum(stage),
        scene_sha256=checksum(scene),
        venue_sha256=checksum(venue_file),
        signature=ledger["signature"],
    )
    if evidence is not None and (
        not isinstance(evidence, dict) or any(evidence.get(k) != v for k, v in header.items())
    ):
        raise ValueError("--set-proof does not describe this stage, scene and venue")
    if project is None:
        project = Project(scene, cache)
    elif project.file.resolve() != scene:
        raise ValueError("model record belongs to a different project")
    current = summarize(project)
    models = current["models"]
    if evidence is None:
        if signature(project, venue, ledger, models) != ledger["signature"]:
            raise ValueError("set-proof needs the studio revision that built this design")
        return {**header, **current}
    prior = evidence.get("models")
    poses = evidence.get("anchors")
    if (
        not isinstance(prior, dict)
        or prior.keys() != models.keys()
        or not isinstance(poses, dict)
        or not poses
    ):
        raise ValueError("--set-proof requires the same model inventory and placement data")
    for name, row in models.items():
        old = prior[name]
        if not isinstance(old, dict) or not isinstance(old.get("key"), str):
            raise ValueError(f"--set-proof: incomplete model {name}")
        for field in sorted(row.keys() - {"key"}):
            if old.get(field) != row[field] or field not in old:
                raise ValueError(f"--set-proof: changed {field} on {name}")
    # Comparing the complete anchor map also protects attachments and focus targets.
    if poses != current["anchors"]:
        names = poses.keys() | current["anchors"].keys()
        changed = sorted(k for k in names if poses.get(k) != current["anchors"].get(k))
        raise ValueError(f"--set-proof: changed transform or anchor {changed[:3]}")
    if signature(project, venue, ledger, prior) != ledger["signature"]:
        raise ValueError("--set-proof: source keys, light or layout do not reproduce the source signature")
    return dict(
        source_signature=ledger["signature"],
        signature=signature(project, venue, ledger, models),
        models=len(models),
        anchors=len(poses),
        revised=sorted(k for k in models if models[k]["key"] != prior[k]["key"]),
    )


def record(directory, out, *, cache=None):
    import tempfile

    from meridian.io import checksum, read, write_json

    src = Path(directory).resolve()
    if src.name == "design.json" and src.is_file():
        src = src.parent
    design = read(src / "design.json")
    if not design.get("staged"):
        raise ValueError("set-proof requires a staged design")
    out = Path(out).resolve()
    if out.exists() or out.suffix.lower() != ".json":
        raise ValueError("set-proof requires a new JSON file")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        result = inspect(src, cache or Path(tmp) / "cache")
        if (
            result["signature"] != design["stage"]["signature"]
            or result["venue_sha256"] != design["files"]["venue.yaml"]
        ):
            raise ValueError("set-proof design and stage disagree")
        write_json(out, result)
    return dict(
        ok=True,
        file=out,
        sha256=checksum(out),
        models=len(result["models"]),
        anchors=len(result["anchors"]),
        signature=result["signature"],
    )


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    try:
        reply = record(args.design, args.out, cache=args.cache)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps(dict(ok=False, message=str(exc))))
        raise SystemExit(2)
    print(json.dumps(reply, default=str))
