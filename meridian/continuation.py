"""Shoot a new story on the exact stage of a previous design.

Only the indexed source assets are imported. The old cameras, derived pictures,
runtime cache and any unlisted files remain in the previous production.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from .artdirection import Guide, describe
from .briefing import Briefing, page, source_file
from .catalog import recipe
from .generators import rural
from .io import checksum, local, read, write, write_json, write_yaml
from .palette import import_studies, palette
from .prop_library import bind_props
from .scenery import furnishings
from .spec import Reference
from .venue import Venue


@dataclass
class SourceSet:
    folder: Path
    report: dict
    venue: Venue
    guide: Guide
    match: Path
    record: dict

    @classmethod
    def load(cls, path, work):
        base = Path(path).resolve()
        if base.is_file() and base.name == "design.json":
            base = base.parent
        source = local(base, "design.json")
        if not source.is_file():
            raise ValueError("--set-from expects a previous design directory or its design.json")
        report = read(source)
        if not isinstance(report, dict) or report.get("version") != 1 or report.get("staged") is not True:
            raise ValueError("--set-from needs a fully staged design, including shoot/stage.json")
        for file in ("venue.yaml", "board.yaml", "guide.yaml"):
            if checksum(local(base, file)) != report["files"].get(file):
                raise ValueError(f"--set-from: changed {file}. Rebuild the source design")
        venue = Venue.model_validate(read(local(base, "venue.yaml")))
        if venue.seed != report.get("seed"):
            raise ValueError("--set-from: inconsistent seed in venue.yaml")
        guide = Guide.model_validate(read(local(base, "guide.yaml")))
        # Keep a private matching ledger for the entire camera search.
        match = work / "previous.json"
        shutil.copyfile(local(base, "shoot/stage.json"), match)
        previous = read(match)
        if previous.get("version") != 1 or set(previous.get("sets", {})) != {"set"}:
            raise ValueError("--set-from: expected one resolved set")
        ledger = previous["sets"]["set"]
        if any(ledger.get(k) != report["stage"][k] for k in ("signature", "objects", "triangles")):
            raise ValueError("--set-from: source stage does not match design.json")
        record = dict(
            verified=False,
            design_sha256=checksum(source),
            stage_sha256=checksum(match),
            venue_sha256=report["files"]["venue.yaml"],
            story_sha256=report["source"],
            signature=ledger["signature"],
            objects=ledger["objects"],
            triangles=ledger["triangles"],
        )
        return cls(base, report, venue, guide, match, record)

    def baseline(self, evidence, cache):
        """Keep --match strict. Only a separate, verified source can provide new builder keys."""
        if evidence is None:
            return self.match
        from .model_record import inspect

        path = Path(evidence).resolve()
        sha = checksum(path)
        result = inspect(self.folder, cache, evidence=read(path))
        if (
            checksum(path) != sha
            or result["source_signature"] != self.record["signature"]
            or checksum(local(self.folder, "shoot/stage.json")) != self.record["stage_sha256"]
            or checksum(local(self.folder, "venue.yaml")) != self.record["venue_sha256"]
        ):
            raise ValueError("--set-proof: the source changed during comparison")
        self.record.update(
            signature=result["signature"],
            model_check=dict(sha256=sha, **result),
        )
        if result["source_signature"] == result["signature"]:
            return self.match
        # The new signature is computed from the OLD frozen scene under this
        # revision's builders, before any new shots are interpreted. No output
        # of the requested shoot is used to infer the expected layout.
        previous = read(self.match)["sets"]["set"]
        target = self.match.with_name("reference.json")
        entry = dict(signature=result["signature"])
        if "lightning" in previous:
            entry["lightning"] = previous["lightning"]
        write_json(target, dict(version=1, sets={"set": entry}))
        return target

    def verify(self, current):
        previous = read(self.match)["sets"]["set"]
        if current["signature"] != self.record["signature"]:
            raise ValueError("--set-from: changed physical signature after staging")
        for key in (
            "seed",
            "placements",
            "surfaces",
            "floor",
            "lights_in",
            "objects",
            "triangles",
        ):
            if current.get(key) != previous.get(key):
                raise ValueError(f"--set-from: changed {key} after staging")
        self.record["verified"] = True

    def studies(self, root, doc, roles):
        """Keep declared photographs and their credits, plus the new camera studies."""
        donor = root.parent / "studies"
        prior, inherited = import_studies(local(self.folder, "brief.json"), donor, None, None, None, None)
        if prior.source_sha256 != self.record["story_sha256"]:
            raise ValueError("--set-from: source storyboard does not match design.json")
        self.record.update(title=prior.title, studies=len(prior.studies))
        photos = {im.id: im for im in doc.studies}
        combined = read(root / "references.yaml")
        previous = {row["id"]: row for row in read(donor / "references.yaml")["references"]}
        for im in prior.studies:
            ident = im.id
            if ident in photos:
                if photos[ident].sha256 != im.sha256 or Reference.model_validate(
                    roles[ident]
                ) != Reference.model_validate(inherited[ident]):
                    raise ValueError(f"{ident}: conflicting study or credit in --set-from")
                continue
            dst = local(root, im.file)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(local(donor, im.file), dst)
            if checksum(dst) != im.sha256:
                raise ValueError(f"{ident}: inherited study changed during transfer")
            photos[ident] = im
            combined["references"].append(previous[ident])
            roles[ident] = inherited[ident]
        result = Briefing.model_validate(dict(doc.model_dump(), studies=list(photos.values())))
        write_json(root / "brief.json", result)
        write_json(root / "studio/studies.json", roles)
        write_yaml(root / "references.yaml", combined)
        write(root / "Brief.html", page(result, source_file(root / "Storyboard.md")))
        return result

    def inventory(self):
        items, specs = {}, {}
        venues = [("world", self.venue.objects), ("floor", self.venue.place)]
        venues.extend((k, surface.items) for k, surface in self.venue.surfaces.items())
        audit = self.report["objects"]
        for support, rows in venues:
            for obj in rows:
                if obj.id not in audit:
                    # Architectural details are not individual art-direction targets.
                    # They remain in the venue and take part in the stage signature.
                    if support == "world" and (
                        obj.asset == "room.plan@1"
                        and obj.id == "hall"
                        or obj.asset == "city.courtyard@1"
                        and obj.id in ("court-west", "court-east", "court-view")
                        or obj.asset == "kit.solid@1"
                        and obj.id in {f"step-{i}" for i in range(1, 6)}
                    ):
                        continue
                    raise ValueError(f"--set-from: missing inventory for {obj.id}")
                entry = audit[obj.id]
                if (
                    obj.asset != entry["asset"]
                    or support != entry["support"]
                    or getattr(obj, "count", 1) != entry.get("count", 1)
                    or sorted(obj.refs) != sorted(entry["studies"])
                ):
                    raise ValueError(f"--set-from: inconsistent inventory for {obj.id}")
                schema = recipe(obj.asset).schema
                specs[obj.id] = schema.model_validate(obj.params)
                if specs[obj.id] != schema.model_validate(entry["params"]):
                    raise ValueError(f"--set-from: inconsistent parameters for {obj.id}")
                items[obj.id] = dict(asset=obj.asset, refs=obj.refs, params=obj.params)
        if items.keys() != audit.keys():
            raise ValueError("--set-from: unchecked item in design.json")
        return items, specs

    def plan(self, root, doc, roles, guide):
        extra = guide.model_fields_set - {"version", "shots", "observations", "auto_composition"}
        if extra:
            raise ValueError(f"--set-from fixes the world. Remove these guide fields: {sorted(extra)}")
        for obs in guide.observations:
            if obs.measurements or obs.planes or obs.samples or obs.subjects:
                raise ValueError("--set-from accepts camera marks only. Use observations[].screens")
        old = self.report
        items, specs = self.inventory()
        audit = old["objects"]
        # Re-import through the normal rights, checksum, unit and anchor checks.
        # A previous guide contains portable paths relative to its design.
        for key in items.keys() & self.guide.props.keys():
            mesh = self.guide.props[key].mesh
            if (
                not mesh
                or not mesh.sha256
                or mesh.file != old["props"][key]["file"]
                or mesh.file != "assets/references/r" + mesh.sha256[:12] + Path(mesh.file).suffix.lower()
            ):
                raise ValueError(f"--set-from: missing pinned mesh for {key}")
        models, portable = bind_props(
            self.guide,
            items,
            old["analysis"],
            self.folder,
            root,
            roles,
            {k: entry["dimensions"] for k, entry in audit.items()},
        )
        if models != old.get("props", {}):
            raise ValueError("--set-from: inconsistent model sources or measurements")
        text = source_file(root / "Storyboard.md")
        settings = dict(props=portable.props, setting=old["setting"])
        hall = old["analysis"].get("architecture", {})
        if hall.get("asset") == "room.plan@1":
            from .room_plan import FloorPlan

            fixed = next(
                (x for x in self.venue.objects if x.id == "hall" and x.asset == "room.plan@1"), None
            )
            plan = FloorPlan.model_validate(hall["plan"])
            if not fixed or FloorPlan.model_validate(fixed.params) != plan:
                raise ValueError("--set-from: inconsistent floorplan")
            settings.update(floorplan=plan)
        if self.venue.hall:
            shell = self.venue.hall
            if hall and (hall["asset"], hall["windows"]) != (shell.asset, shell.windows):
                raise ValueError("--set-from: inconsistent hall description")
            settings.update(
                architecture="archive" if shell.asset == "room.archive@1" else "works",
                windows=shell.windows,
            )
        camera = guide.model_copy(update=settings)
        analysis = describe(doc, text, camera, default_light=None)
        if hall:
            analysis["architecture"] = hall
        if self.venue.dressing:
            analysis["dressing"] = self.venue.dressing.model_dump()
        else:
            analysis.pop("dressing", None)
        check_story(analysis, old, specs)
        analysis["review"].extend(
            item for item in old["analysis"].get("review", []) if item["issue"] == "measurement"
        )
        _, observations, _ = palette(root, doc, roles, guide)
        inherited = []
        for note in old["observations"]:
            # Old screen marks refer to the old shot list. Other measurements
            # still describe the physical set and keep their original evidence.
            if note.get("screens") and not any(
                note.get(k) for k in ("measurements", "samples", "subjects", "planes")
            ):
                continue
            inherited.append({k: v for k, v in note.items() if k != "screens"})
        floor = self.venue.floor
        rooms = {}
        if "house" in specs:
            main = specs["house"]
            rooms["house"] = (*audit["house"]["pos"], main.bays * rural.BAY / 2, main.depth * rural.BAY)
        return SimpleNamespace(
            doc=doc,
            guide=camera,
            analysis=analysis,
            palette=old["palette"],
            observations=inherited + observations,
            audit=audit,
            items=items,
            specs=specs,
            seed=self.venue.seed,
            setting=old["setting"],
            primary=furnishings(analysis)[0],
            props=models,
            rooms=rooms,
            shelves=self.venue.surfaces,
            width=floor.size[0] if floor else None,
            depth=floor.size[1] if floor else None,
            height=floor.height if floor else None,
        )

    def copy_venue(self, root):
        dst = root / "venue.yaml"
        shutil.copyfile(local(self.folder, "venue.yaml"), dst)
        if checksum(dst) != self.record["venue_sha256"]:
            raise ValueError("--set-from: venue changed during transfer")


def check_story(analysis, old, specs):
    """Distinguish a missing subject from a suggested change of atmosphere."""
    for beat in analysis["beats"]:
        if missing := beat["words"].keys() - specs.keys():
            raise ValueError(f"{beat['shot']}: not in --set-from inventory: {sorted(missing)}")
    if missing := analysis["words"].keys() - specs.keys():
        raise ValueError(f"not in --set-from inventory: {sorted(missing)}")
    for field, attr in (("inscriptions", "inscription"), ("drinks", "drink")):
        for name, value in analysis.get(field, {}).items():
            if getattr(specs.get(name), attr, None) != value:
                raise ValueError(f"{name}: {attr} {value!r} differs from --set-from")
    review = analysis["review"]
    for name in sorted(set(analysis["excluded"]) & specs.keys()):
        review.append(
            dict(issue="fixed_object", object=name, text="Im übernommenen Set vorhanden. Bildrand prüfen.")
        )
    for name in analysis.get("close_detail_shots", {}):
        if getattr(specs.get(name), "close_detail", None) is False:
            review.append(
                dict(
                    issue="fixed_detail",
                    object=name,
                    text="Nahaufnahme mit der bisherigen Detailstufe prüfen.",
                )
            )
    requested = analysis["condition"]
    current = old["analysis"]["condition"]
    for key in ("light", "rain", "after_rain", "storm", "mist", "wind"):
        supplied = requested.get(key)
        if supplied and supplied != current.get(key):
            review.append(
                dict(
                    issue="fixed_condition",
                    subject=key,
                    text=f"Gewünscht {supplied}. Im Set bleibt {current.get(key)}.",
                )
            )
    analysis["condition"] = current
