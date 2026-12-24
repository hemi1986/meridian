"""Resolve named storyboard gaps from local inventories and provider replies.

A catalog is data. No provider code, paths from a search result or URLs in credits run.
Only an offer matching the request can cause a local asset to be read.
"""

import tempfile
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, ValidationError, model_validator

from .artdirection import Guide, plain
from .inventory_view import write_inventory
from .io import digest, local, read, write_json, write_yaml
from .model_fetch import Transfers
from .prop_library import Detail, MeshFile, Need, PropEntry, inspect_prop
from .spec import Axis, Name, Provenance, Record

LEVELS = ("background", "main", "hero")
DIMS = ("width", "height", "depth")
Label = Annotated[str, Field(min_length=1, max_length=96)]
Hash = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Offer(Record):
    """Supplier metadata may be incomplete. Only cleared, measurable offers can win."""

    file: str = Field(min_length=1, max_length=400)
    words: list[Label] = Field(default_factory=list, max_length=48)
    functions: list[Label] = Field(default_factory=list, max_length=16)
    request: Hash | None = None
    detail: Detail | None = None
    origin: Literal["real", "local-model", "cloud-model", "authored", "supplied"] | None = None
    rights: Literal["own", "licensed", "project", "study", "unknown"] = "unknown"
    project: Name | None = None
    source: str = Field("", max_length=1200)
    terms: str = Field("", max_length=1000)
    credit: str = Field("", max_length=1200)
    download: str | None = Field(None, max_length=2048)
    use: str = Field("Use as a rigid prop in the selected shots.", min_length=8, max_length=1500)
    sha256: Hash | None = None
    model: str | None = None
    prompt: str | None = None
    seed: int | None = None
    unit: Literal["m", "cm", "mm", "in", "ft"] = "m"
    up: Axis = "+y"
    front: Axis = "+z"
    pivot: Literal["base", "foot", "authored", "center"] | None = None
    scale: float | None = Field(None, gt=0.00001, le=500)

    @model_validator(mode="after")
    def searchable(self):
        if not (self.request or self.words or self.functions):
            raise ValueError("give the model words, functions or an exact request ID")
        return self

    def clearance(self, project):
        issues = []
        if not self.origin:
            issues.append("missing_origin")
        for field in ("credit", "source", "terms"):
            if getattr(self, field).strip().casefold() in (
                "",
                "?",
                "-",
                "unknown",
                "none",
                "pending",
                "tbd",
                "unbekannt",
                "offen",
            ):
                issues.append("missing_" + field)
        if self.rights not in ("own", "licensed", "project"):
            issues.append("rights_not_cleared")
        if (self.rights == "project" and (self.origin != "supplied" or not self.project)) or (
            self.project and self.project != project
        ):
            issues.append("wrong_project")
        return issues

    def bind(self, key, slot):
        credit = Provenance(
            candidate=key, source=self.source, terms=self.terms, detail=self.detail, project=self.project
        )
        mesh = MeshFile(**self.model_dump(include=set(MeshFile.model_fields)), provenance=credit)
        placement = slot.model_dump(exclude_unset=True, exclude={"mesh"})
        for attr in ("unit", "up", "front", "pivot", "scale"):
            value = getattr(self, attr)
            if value is not None and attr in self.model_fields_set:
                placement[attr] = value
        return PropEntry.model_validate(dict(**placement, mesh=mesh))


class ModelCatalog(Record):
    version: Literal[1]
    models: dict[Name, Offer] = Field(max_length=8192)


def request_for(report, key, slot):
    row = report["objects"][key]
    need = slot.need or Need()
    query = dict(
        object=key,
        words=slot.words or [key],
        function=need.function,
        detail=need.detail or row["priority"],
        support=row["support"],
        count=row["requested_count"] or 1,
        shots=row["shots"],
        anchor=slot.anchor,
        hints=row["modifiers"],
        **({"parts": row["parts"]} if row.get("parts") else {}),
        measured_m=row.get("measured_m", {}),
        **need.model_dump(exclude={"detail", "function", "prefer"}, exclude_none=True),
    )
    query["request"] = digest("model-request-1", report["source"], report["id"], query)
    return query


def requests(report, guide):
    return dict(
        version=1, requests={key: request_for(report, key, guide.props[key]) for key in report["missing"]}
    )


def normalized(value):
    return " ".join(plain(value).replace("-", " ").replace("_", " ").split())


def matches(offer, query):
    """An explicit reply applies to one request only. No substring or fuzzy primary matches."""
    if offer.request:
        return "request" if offer.request == query["request"] else None
    names = {normalized(word) for word in query["words"]}
    exact = any(normalized(word) in names for word in offer.words)
    functions = {normalized(w) for w in offer.functions}
    if query["function"]:
        if normalized(query["function"]) not in functions:
            return None
        return "name+function" if exact else "function"
    return "name" if exact else None


def physical_checks(info, query):
    errors, deviations = [], []
    for axis, target in query["size_m"].items():
        value = info["size_m"][DIMS.index(axis)]
        error = abs(value / target - 1)
        deviations.append(error)
        if error > query["tolerance"] + 1e-6:
            errors.append("size_" + axis)
    if query.get("max_triangles") and info["triangles"] > query["max_triangles"]:
        errors.append("triangle_budget")
    if query["support"] not in ("fixed", "unresolved"):
        if abs(info.get("alignment", {}).get("bottom_m", 0)) > 1e-5:
            errors.append("pivot_off_surface")
    materials = info.get("materials", {})
    maps = materials.get("maps_px", {})
    for kind in query["maps"]:
        if kind not in maps:
            errors.append("missing_map_" + kind)
    if query["min_texture_px"]:
        required = query["maps"] or ["base"]
        if any(maps.get(kind, 0) < query["min_texture_px"] for kind in required):
            errors.append("texture_resolution")
    if materials.get("fallback") and query["detail"] == "hero":
        errors.append("default_material")
    return errors, round(max(deviations, default=0), 7)


def catalogs(paths):
    offers = {}
    for path in paths:
        path = Path(path).resolve()
        source = ModelCatalog.model_validate(read(path))
        for key, row in source.models.items():
            if key in offers:
                raise ValueError(f"{key}: duplicate candidate ID across catalogs")
            offers[key] = (row, path.parent)
    return dict(sorted(offers.items()))


def choose_offer(project, query, slot, offers, transfers):
    choices, candidates, local_rows, remote_rows = {}, [], [], []
    wanted = LEVELS.index(query["detail"])
    for key, (offer, folder) in offers.items():
        match = matches(offer, query)
        if not match:
            continue
        issues = offer.clearance(project)
        if offer.detail is None or LEVELS.index(offer.detail) < wanted:
            issues.append("insufficient_detail")
        if slot.need and slot.need.prefer and slot.need.prefer != key:
            issues.append("not_preferred")
        row = dict(candidate=key, match=match, detail=offer.detail, issues=issues)
        candidates.append(row)
        if issues:
            continue
        try:
            prop = offer.bind(key, slot)
            remote = offer.download and not local(folder, prop.mesh.file.replace("\\", "/")).is_file()
            (remote_rows if remote else local_rows).append((key, folder, offer, prop, row))
        except ValidationError as exc:
            issues.append("invalid_metadata")
            row["reason"] = exc.errors(include_input=False)[0]["msg"]
        except (ValueError, OSError) as exc:
            issues.append("invalid_path")
            row["reason"] = type(exc).__name__

    for rows in (local_rows, remote_rows):
        if choices:
            for *_, row in rows:
                row["issues"].append("local_match_available")
            break
        for key, folder, offer, prop, row in rows:
            issues = row["issues"]
            try:
                folder, mesh = transfers.resolve(folder, prop.mesh, offer.download)
                prop = prop.model_copy(update={"mesh": mesh})
                info, _ = inspect_prop(query["object"], prop, folder, dimensions=query["measured_m"])
            except (ValueError, KeyError, TypeError, IndexError, OSError, AttributeError) as exc:
                issues.append("unusable_model")
                row["reason"] = str(exc)[:240] if isinstance(exc, ValueError) else type(exc).__name__
                continue
            failed, error = physical_checks(info, query)
            issues.extend(failed)
            if "sizing" in info:
                row["sizing"] = info["sizing"]
            if "aging" in info:
                row["aging"] = info["aging"]
            row.update(
                size_m=info["size_m"],
                triangles=info["triangles"],
                sha256=info["sha256"],
                max_relative_error=error,
                materials=info.get("materials"),
            )
            if issues:
                continue
            rank = (
                int(row["match"] == "function"),
                error,
                LEVELS.index(offer.detail) - wanted,
                info["triangles"],
            )
            choices[key] = (rank, prop, folder, info)
    if not choices:
        return None, dict(status="open", candidates=candidates)
    best = min(v[0] for v in choices.values())
    top = [k for k, v in choices.items() if v[0] == best]
    if len(top) != 1:
        return None, dict(status="ambiguous", tied=top, candidates=candidates)
    key = top[0]
    _, prop, folder, info = choices[key]
    return (prop, folder, info), dict(status="selected", candidate=key, candidates=candidates)


def pin(entry, file, sha):
    mesh = entry.mesh.model_copy(update=dict(file=file, sha256=sha))
    return entry.model_copy(update=dict(mesh=mesh))


def verify_selection(plan, models, project):
    """Lock identity, permissions and the model frame, while permitting staging edits."""
    for key, candidate in plan.get("selections", {}).items():
        stored = plan["objects"].get(key, {}).get("model", {})
        now = models.get(key, {})
        proof = now.get("provenance", {})
        if (
            proof.get("candidate") != candidate
            or proof.get("project") not in (None, project)
            or any(
                now.get(field) != stored.get(field)
                for field in ("sha256", "provenance", "params", "alignment")
            )
        ):
            raise ValueError(f"{key}: selected model, orientation or rights changed. Source the prop again")


def catalog_entry(entry):
    """New portfolios refer only to the installed, offline asset, never the download."""
    mesh = entry.mesh
    record = mesh.model_dump(exclude={"provenance"}, exclude_none=True)
    record.update(mesh.provenance.model_dump(exclude={"candidate"}, exclude_none=True))
    record.update(entry.model_dump(include={"up", "front", "unit", "scale", "pivot"}, exclude_unset=True))
    return record


def acquire(path, out, *, catalog=(), fetch_from=()):
    """Publish a new, portable breakdown with only the selected files and the remaining requests."""
    from .breakdown import breakdown, open_plan

    source, guide_path, previous = open_plan(path, None)
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("use a new folder for the sourced set")
    offers = catalogs(catalog)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".source-") as tmp:
        root = Path(tmp) / "set"
        transfers = Transfers(Path(tmp) / "downloads", fetch_from)
        # Re-read trusted local files and recompute the missing slots after guide edits.
        breakdown(source, root, guide=guide_path)
        report = read(root / "breakdown.json")
        if report["source"] != previous["source"]:
            raise ValueError("the storyboard changed. Regenerate the breakdown")
        lost = (
            {
                k
                for k, row in previous["objects"].items()
                if row["reason"] not in ("context", "setting", "support")
            }
            - set(report["objects"])
            - set(report["excluded"])
        )
        if lost:
            raise ValueError(f"required IDs changed {sorted(lost)}. Regenerate the breakdown")
        guide = Guide.model_validate(read(root / "guide.yaml"))
        verify_selection(previous, {k: obj["model"] for k, obj in report["objects"].items()}, report["id"])
        decisions, selected, reusable = {}, {}, {}
        for key, query in requests(report, guide)["requests"].items():
            pick, decision = choose_offer(report["id"], query, guide.props[key], offers, transfers)
            decisions[key] = dict(query=query, **decision)
            if not pick:
                continue
            entry, folder, scanned = pick
            if scanned.get("sizing") or (
                scanned.get("aging") and entry.mesh.file.lower().endswith(".kit.yaml")
            ):
                # The same catalog recipe can yield several distinct offline assets in one scene.
                proof = entry.mesh.provenance
                variant = proof.candidate[:31] + "-" + scanned["sha256"][:16]
                mesh = entry.mesh.model_copy(
                    update={"provenance": proof.model_copy(update={"candidate": variant})}
                )
                entry = entry.model_copy(update={"mesh": mesh})
                decisions[key]["variant"] = variant
            # Verify the same bytes at installation, including the compiled output of a kit.
            entry = pin(entry, entry.mesh.file, scanned["sha256"])
            info, _ = inspect_prop(key, entry, folder, root, query["measured_m"])
            guide.props[key] = pin(entry, info["file"], info["sha256"])
            report["objects"][key]["model"] = dict(status="local", **info)
            report["missing"].remove(key)
            selected[key] = decision["candidate"]
        for key, entry in guide.props.items():
            if not entry.mesh or not entry.mesh.provenance:
                continue
            candidate = entry.mesh.provenance.candidate
            record = catalog_entry(entry)
            offer = offers[selected[key]][0] if key in selected else None
            if offer and offer.functions:
                record["functions"] = offer.functions
            if entry.need and entry.need.function:
                record["functions"] = sorted(set(record.get("functions", [])) | {entry.need.function})
            original_words = offer.words if offer else []
            record["words"] = list(dict.fromkeys([*(entry.words or [key]), *original_words]))[:48]
            if candidate in reusable:
                old = reusable[candidate]
                if old["sha256"] != record["sha256"]:
                    raise ValueError(f"{candidate}: conflicting pinned files")
                record["words"] = sorted(set(old["words"] + record["words"]))[:48]
                record["functions"] = sorted(set(old.get("functions", []) + record.get("functions", [])))[
                    :16
                ]
            reusable[candidate] = record
        report["ready"] = (
            report["setting"] != "exterior" and not report["missing"] and not report["needs_placement"]
        )
        report["selections"] = {
            key: obj["model"]["provenance"]["candidate"]
            for key, obj in report["objects"].items()
            if "provenance" in obj["model"]
        }
        guide = Guide.model_validate(guide.model_dump(exclude_unset=True))
        write_yaml(root / "guide.yaml", guide.model_dump(exclude_unset=True))
        write_json(root / "breakdown.json", report)
        write_json(root / "requests.json", requests(report, guide))
        write_json(root / "selection.json", dict(version=1, decisions=decisions, selected=selected))
        ModelCatalog(models=reusable, version=1)
        write_yaml(root / "catalog.yaml", dict(version=1, models=reusable))
        write_inventory(root, report, decisions)
        root.rename(out)
    return dict(
        ok=True,
        ready=report["ready"],
        staged=False,
        selected=selected,
        missing=report["missing"],
        needs_placement=report["needs_placement"],
        report=out / "breakdown.json",
        guide=out / "guide.yaml",
        selection=out / "selection.json",
        requests=out / "requests.json",
        catalog=out / "catalog.yaml",
        viewer=out / "Auftrag.html",
    )
