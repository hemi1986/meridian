"""An opt-in, deterministic finishing pass for staged locations.

Work with measured stock, never infer industrial finishes from object names,
colours or a picture. The result is ordinary, explicit scene geometry. The
render worker needs neither the policy nor the blockout to reproduce it.
"""

import numpy as np
from pydantic import Field, StrictBool

from .catalog import REFINEMENTS, recipe
from .generators import finishes
from .spec import EdgeRadius, Name, Record


class Detail(Record):
    geometry: StrictBool = True
    materials: StrictBool = True
    edge_mm: EdgeRadius = 2.4
    lock_layout: StrictBool = True
    keep: list[Name] = Field(default_factory=list, max_length=512)


def _measure(mesh, slots=None):
    """Object-space limits, including overhangs on either side of the pivot."""
    points = mesh.v[:, :3]
    if slots is None:
        slots = finishes.slots(np.unique(mesh.v[:, 11]).astype(int))
    return dict(
        lower_m=points.min(axis=0).tolist(),
        upper_m=points.max(axis=0).tolist(),
        finish_slots=slots,
    )


def detail_objects(project, settings):
    project.compile()
    ids = {obj.id for obj in project.scene.objects}
    keep = set(settings.keep)
    if keep - ids:
        raise ValueError(f"unknown detail.keep objects: {', '.join(sorted(keep - ids))}")
    out = []
    report = {}
    for obj in project.scene.objects:
        model = recipe(obj.asset)
        # Keep a version with authored slot bindings, since the replacement
        # can intentionally have different slots. An existing edge_mm wins.
        if obj.id in keep or model.family != "static" or obj.finish_map:
            out.append(obj)
            continue
        alternate = REFINEMENTS.get(obj.asset) if settings.geometry else None
        before = project.nodes[obj.id]
        kinds = np.unique(before.v[:, 11]).astype(int)
        slots = finishes.slots(kinds)
        changes = {}
        if alternate:
            changes["asset"] = alternate
        elif obj.asset not in REFINEMENTS.values():
            if settings.materials:
                mapping = finishes.defaults(slots)
                if mapping:
                    changes["finish_map"] = mapping
            if (
                settings.geometry
                and settings.edge_mm
                and not obj.edge_mm
                and finishes.edge_surfaces().intersection(kinds)
            ):
                changes["edge_mm"] = settings.edge_mm
        out.append(obj.model_copy(update=changes))
        if changes:
            report[obj.id] = dict(
                source=obj.asset, before=len(before.f), stock=_measure(before, slots), **changes
            )
    return out, report


def detail_report(project, settings, rows, nominal):
    project.compile()
    moved = {}
    parts = {}
    for obj in project.scene.objects:
        if obj.id in rows:
            entry = {**rows[obj.id], "after": len(project.nodes[obj.id].f)}
            # Some recipes contain eligible materials but no flat stock.
            # Do not count a requested bevel if no box was actually formed.
            if entry["after"] == entry["before"]:
                entry.pop("edge_mm", None)
            if any(k in entry for k in ("asset", "edge_mm", "finish_map")):
                entry["result"] = _measure(project.nodes[obj.id])
                parts[obj.id] = entry
        if nominal is None:
            continue
        shift = np.subtract(obj.pos, nominal[obj.id].pos)
        if max(abs(shift)) > 1.0e-7:
            moved[obj.id] = shift.tolist()
    return dict(
        policy=settings.model_dump(), parts=parts, translation_m=moved if nominal is not None else None
    )
