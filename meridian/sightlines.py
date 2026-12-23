"""Bounded recovery when an unpinned detail blocks a required landmark.

The envelopes propose a change. Only a second ordinary stage of the whole
production can accept it. No model or cache entry is ever edited in place.
"""

from functools import lru_cache

import numpy as np

from .artdirection import Guide
from .check_plan import MAX_ROUNDS
from .generators.rural import Gate, rope_point
from .io import digest
from .layout import Footprint, overlap

MAX_REBUILDS = MAX_ROUNDS
MAX_RAYS = 8192


def crosses(lines, lower, upper):
    """Segment versus closed box. Parallel rays on a face are contacts."""
    origins = lines[:, 0]
    directions = lines[:, 1] - origins
    parallel = np.abs(directions) < 1e-12
    moving = np.where(parallel, 1, directions)
    a, b = (np.asarray(lower) - origins) / moving, (np.asarray(upper) - origins) / moving
    near = np.where(parallel, -np.inf, np.minimum(a, b)).max(axis=1)
    far = np.where(parallel, np.inf, np.maximum(a, b)).min(axis=1)
    outside = np.any(parallel & ((a > 0) | (b < 0)), axis=1)
    return bool(np.any(~outside & (np.maximum(0, near) <= np.minimum(far, 1))))


def clear_knots(gate, lines):
    """Keep five knots on the rope, in order, minimizing the number moved first."""
    clear = []
    for i in range(5, 44):
        p = np.asarray(rope_point(gate.opening, gate.height, i))
        if not crosses(lines, p - (0.061, 0.232, 0.007), p + (0.112, 0.016, 0.019)):
            clear.append(i)
    if set(gate.ribbons) <= set(clear):
        # A post, vine or the rope itself was hit. Leave the geometry alone.
        return None

    @lru_cache(maxsize=None)
    def best(k, first):
        if k == len(gate.ribbons):
            return 0, 0, ()
        start = gate.ribbons[k]
        options = []
        for i in clear:
            if i < first:
                continue
            tail = best(k + 1, i + 4)
            if tail is not None:
                options.append((tail[0] + (i != start), tail[1] + (i - start) ** 2, (i, *tail[2])))
        return min(options, default=None)

    solution = best(0, 5)
    return solution[2] if solution is not None else None


def bounds(row):
    return row["lower_m"][0], row["lower_m"][2], row["upper_m"][0], row["upper_m"][2]


def clear_surface(key, surface, rows, zone, lines):
    """Stay on the original level and inside the assigned zone, with all neighbours."""
    row = rows[key]
    lo = np.array(row["lower_m"])
    hi = np.array(row["upper_m"])
    x, z = row["center_m"]
    if not crosses(lines, lo - 0.002, hi + 0.002):
        return None
    item = Footprint(key, tuple((hi - lo)[[0, 2]]), zone)
    x0, z0, x1, z1 = item.bounds(surface)
    step = max(0.008, max(x1 - x0, z1 - z0) / 42)

    def axis(p, low, high):
        return np.unique(np.clip(p + np.arange(-43, 44) * step, low, high)).tolist()

    candidates = sorted(
        ((u - x) ** 2 + (v - z) ** 2, u, v) for u in axis(x, x0, x1) for v in axis(z, z0, z1)
    )
    occupied = [bounds(other) for name, other in rows.items() if key != name]
    for distance, u, v in candidates:
        if distance < 1e-12:
            continue
        box = item.box(u, v)
        if any(overlap(box, b, surface.gap) for b in occupied) or any(
            overlap(box, b, 0) for b in surface.keep_clear
        ):
            continue
        offset = np.array([u - x, 0, v - z])
        if not crosses(lines, lo + offset - 0.007, hi + offset + 0.007):
            return (u, v)
    return None


class Adviser:
    """Observe failed full-shot tests. Retain only numeric segments and a short receipt."""

    def __init__(self, guide, report):
        self.guide = guide
        self.objects = report["objects"]
        self.lines = {}
        self.details = []
        self.remaining = MAX_RAYS

    def bind(self, venue, plan, brief):
        self.shelves = venue.surfaces
        self.layouts = plan["surfaces"]
        self.placement = dict(
            floor=digest(plan["placements"]),
            supports=digest(
                {
                    k: {field: v for field, v in row.items() if field != "items"}
                    for k, row in self.layouts.items()
                }
            ),
            props={
                (shelf, k): digest(obj)
                for shelf, row in self.layouts.items()
                for k, obj in row["items"].items()
            },
        )
        self.subjects = {t.target.partition(":")[0] for t in brief.takes}
        for take in brief.takes:
            for framing in (take, take.portrait):
                if framing and framing.span:
                    self.subjects.update(key.partition(":")[0] for key in framing.span.anchors)

    def unchanged_neighbours(self, before, changes):
        moved = {(change["surface"], change["object"]) for change in changes if change["field"] == "at"}
        if any(before[k] != self.placement[k] for k in ("floor", "supports")):
            return False
        return before["props"].keys() == self.placement["props"].keys() and all(
            self.placement["props"][k] == v for k, v in before["props"].items() if k not in moved
        )

    def eligible(self, key):
        item = self.objects.get(key)
        opt = self.guide.objects.get(key)
        if not item:
            return None
        if item["asset"] == "rural.gate@1":
            if opt and "ribbons" in opt.params:
                return None
            if Gate.model_validate(item["params"]).rope:
                return "gate", key, np.zeros(3)
            return None
        if (
            item.get("placement")
            or item.get("lit_by")
            or item.get("beside")
            or any(key in (other.get("lit_by"), other.get("beside")) for other in self.objects.values())
            or key in self.subjects
            or item.get("count") != 1
            or (opt and (opt.at or opt.pos))
        ):
            return None
        for shelf, layout in self.layouts.items():
            if key in layout["items"]:
                return shelf, layout["on"], np.asarray(layout["origin_m"])
        return None

    def record(self, search, lens, intent, portrait, note):
        key = note["blocker"]
        eligible = self.eligible(key)
        summary = dict(shot=intent.shot, format="9x16" if portrait else "16x9", **note)
        if eligible is None or self.remaining < 1:
            self.details.append(dict(**summary, adjustable=False))
            return
        rays = dict(self._targets(search, intent))
        count = self._rays(
            search, lens, note["target"], key, eligible, note["frame"], only=rays.get(note["target"])
        )
        extra = 0
        for target, only in rays.items():
            if target != note["target"] and target.partition(":")[0] != key:
                extra += self._rays(search, lens, target, key, eligible, note["frame"], only=only)
        self.details.append(dict(**summary, adjustable=True, rays=count, other_rays=extra))

    def reserve(self, search, lens, intent):
        """A correction in one format must not move a detail into the other lens."""
        for note in self.details:
            if not note["adjustable"] or note["shot"] != intent.shot:
                continue
            key = note["blocker"]
            eligible = self.eligible(key)
            for target, only in self._targets(search, intent):
                if target.partition(":")[0] != key:
                    note["other_rays"] += self._rays(
                        search, lens, target, key, eligible, note["frame"], only=only
                    )

    @staticmethod
    def _targets(search, intent):
        for target in intent.must_see:
            yield target, None
        if intent.span:
            frame = search.start + intent.span.index(search.stop - search.start)
            for target in intent.span.anchors:
                if target not in intent.must_see:
                    yield target, frame

    def _rays(self, search, lens, target, key, eligible, observed, *, only=None):
        if self.remaining == 0:
            return 0
        group, anchor, origin = eligible
        frames = range(search.start, search.stop) if only is None else [only]
        if len(frames) > self.remaining:
            # Always keep the observed obstruction even for very long takes.
            frames = sorted(
                {observed, *np.linspace(search.start, search.stop - 1, self.remaining - 1, dtype=int)}
            )
        lines = []
        for i in frames:
            camera = search.camera(lens, i)
            pose = search.pose[i]
            transform = pose[anchor]
            coords = np.array([camera.eye, pose[target][:3, 3]])
            lines.append((coords - transform[:3, 3]) @ transform[:3, :3] - origin)
        self.remaining -= len(lines)
        self.lines.setdefault((key, group), []).extend(lines)
        return len(lines)

    def propose(self):
        data = self.guide.model_dump(exclude_unset=True)
        objects = data.setdefault("objects", {})
        changes = []
        for (key, group), segments in sorted(self.lines.items()):
            item = self.objects[key]
            if item["asset"] == "rural.gate@1":
                gate = Gate.model_validate(item["params"])
                proposed = clear_knots(gate, np.asarray(segments))
                if proposed is None:
                    continue
                objects.setdefault(key, {}).setdefault("params", {})["ribbons"] = proposed
                changes.append(
                    dict(object=key, field="params.ribbons", before=gate.ribbons, after=proposed)
                )
            else:
                rows = self.layouts[group]["items"]
                proposed = clear_surface(key, self.shelves[group], rows, item["zone"], np.asarray(segments))
                if proposed is None:
                    continue
                entry = objects.setdefault(key, {})
                entry.pop("zone", None)
                entry["at"] = proposed
                changes.append(
                    dict(
                        object=key,
                        field="at",
                        before=rows[key]["center_m"],
                        after=proposed,
                        surface=group,
                        zone=item["zone"],
                    )
                )
                # Do not let two previously free pieces choose the same new area.
                break
        note = dict(obstructions=self.details, changes=changes)
        return (Guide.model_validate(data) if changes else None), note


def same_design(before, after, changes):
    """Only placement and the unmeasured paper knots may change."""
    for k in ("source", "setting", "seed", "weather", "palette", "observations", "props", "lenses"):
        if before.get(k) != after.get(k):
            return False
    if before["files"]["board.yaml"] != after["files"]["board.yaml"]:
        return False
    if before["objects"].keys() != after["objects"].keys():
        return False
    modified = {c["object"]: c for c in changes}
    for key, old in before["objects"].items():
        new = after["objects"][key].copy()
        compare = old.copy()
        if key in modified:
            correction = modified[key]
            if correction["field"] == "at":
                if tuple(new.pop("at")) != tuple(correction["after"]):
                    return False
                compare.pop("at")
                for side in (new, compare):
                    side.pop("zone", None)
            else:
                params = new["params"].copy()
                if tuple(params.pop("ribbons")) != tuple(correction["after"]):
                    return False
                new["params"] = params
            for side in (compare, new):
                side.pop("source", None)
        if new != compare:
            return False
    return True


def recover(root, report, guide, variant, cache, cameras_from, protect, stage, *, lock_mounts=False):
    """Try bounded changes in private folders. On failure keep the original diagnostics."""

    def attempt(folder, adviser):
        try:
            return stage(
                folder / "board.yaml",
                folder / "shoot",
                cache=cache,
                cameras_from=cameras_from,
                lock_mounts=lock_mounts,
                adviser=adviser,
            )
        except ValueError as exc:
            return dict(ok=False, message=str(exc))

    adviser = Adviser(guide, report) if protect else None
    initial = attempt(root, adviser)
    if not protect:
        return root, report, initial
    history = dict(applied=False, attempts=[], changes=[])
    report["sightlines"] = history
    if initial["ok"]:
        return root, report, initial
    history["original_blocked"] = initial.get("blocked", [])
    changes = []
    original = getattr(adviser, "placement", None)
    for n in range(1, MAX_REBUILDS + 1):
        next_guide, record = adviser.propose()
        history["attempts"].append(record)
        if next_guide is None:
            record["status"] = "no_safe_change"
            break
        changes.extend(record["changes"])
        try:
            folder, other = variant(n, next_guide)
        except ValueError as exc:
            record.update(status="rejected", message=str(exc))
            break
        if not same_design(report, other, changes):
            record["status"] = "different_design"
            break
        adviser = Adviser(next_guide, other)
        trial = attempt(folder, adviser)
        if trial["ok"]:
            if not adviser.unchanged_neighbours(original, changes):
                record["status"] = "changed_neighbours"
                break
            record["status"] = "accepted"
            history.update(applied=True, changes=changes)
            other["sightlines"] = history
            return folder, other, trial
        record.update(status="rejected", message=trial["message"])
    return root, report, initial
