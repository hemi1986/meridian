"""Resolve marked contact centres in local surface coordinates, independently of camera planning.

Only pin images determine the placement. Verification images cannot move any
object or adjust its size. Recheck the application against the staging ledger.
"""

import math

import numpy as np

from .artdirection import Request
from .metrology import transform


def separation(a, b):
    return abs((a - b + 180) % 360 - 180)


def projected(plane, at, name):
    """Metric support → normalized point in the withheld image. Inverse of Rectifier.contact."""
    frame = plane["layout"]
    u = np.radians(frame["yaw_deg"])
    c, s = np.cos(u), np.sin(u)
    local = (np.array(at) - frame["origin_m"]) @ [[c, s], [-s, c]]
    unit = local / [plane["width_m"], plane["height_m"]] + 0.5
    return transform(plane["unit_to_image"], unit, name)


def resolve(key, request, on, mark):
    if request.pos is not None or request.at is not None or request.zone or (request.count or 1) != 1:
        raise ValueError(f"{key}: pin one footprint without a competing at, pos, zone or count")
    if request.on and request.on != on:
        raise ValueError(f"{key}: conflicting support {request.on} and {on}")
    if request.yaw is not None and "yaw_deg" in mark:
        raise ValueError(f"{key}: specify just one orientation, axis or yaw")
    return request.model_copy(
        update=dict(at=tuple(mark["at_m"]), on=on, count=1, yaw=mark.get("yaw_deg", request.yaw))
    )


def check(key, pin, witness, shape, size, source, plane_id):
    label = f"{key} in {source}/{plane_id}"
    if pin["on"] != shape["layout"]["on"]:
        raise ValueError(f"{label}: use the same local support for pin and verification")
    delta = math.dist(pin["at_m"], witness["at_m"])
    if delta > witness["tolerance_m"] + 1e-8:
        raise ValueError(
            f"{label}: footprint differs by {delta:.6g} m, tolerance {witness['tolerance_m']:g} m"
        )
    image = projected(shape, pin["at_m"], label)
    px = np.linalg.norm((image - witness["center"]) * size)
    row = dict(
        source=source,
        plane=plane_id,
        at_m=witness["at_m"],
        delta_m=round(delta, 8),
        tolerance_m=witness["tolerance_m"],
        reprojected=np.round(image, 10).tolist(),
        error_px=round(float(px), 5),
    )
    if "yaw_deg" in witness:
        if "yaw_deg" not in pin:
            raise ValueError(f"{label}: verify a direction only against a measured axis")
        turn = separation(pin["yaw_deg"], witness["yaw_deg"])
        if turn > witness["tolerance_deg"] + 1e-7:
            raise ValueError(
                f"{label}: orientation differs by {turn:.6g} degrees, tolerance {witness['tolerance_deg']:g}"
            )
        row.update(
            yaw_deg=witness["yaw_deg"], delta_deg=round(turn, 7), tolerance_deg=witness["tolerance_deg"]
        )
    return row


class Placements:
    def __init__(self, guide, observations, analysis):
        self.pins, self.tops = {}, {}
        sources = {}
        requests = guide.objects.copy()
        tests = []
        for record in observations:
            for name, plane in record.get("planes", {}).items():
                layout = plane.get("layout")
                if not layout:
                    continue
                on = layout["on"]
                if layout["match_top"]:
                    if on in self.tops:
                        raise ValueError(f"{on}: use one photograph to size the top")
                    self.tops[on] = dict(
                        source=record["id"], plane=name, width=plane["width_m"], depth=plane["height_m"]
                    )
                concerns = []
                if plane["basis"] == "assumed":
                    concerns.append("Bezugsmaß angenommen")
                if not plane["checks"]:
                    concerns.append("kein unabhängiges Kontrollmaß auf der Fläche")
                if concerns:
                    analysis["review"].append(
                        dict(
                            subject=on,
                            source=record["id"],
                            plane=name,
                            issue="layout",
                            text=", ".join(concerns),
                        )
                    )
                for key, mark in layout["pin"].items():
                    if key in self.pins:
                        raise ValueError(f"{key}: choose one pin image and put the other under verify")
                    requests[key] = resolve(key, requests.get(key, Request()), on, mark)
                    row = dict(
                        source=record["id"],
                        plane=name,
                        on=on,
                        at_m=mark["at_m"],
                        shift_m=mark["shift_m"],
                        checks=[],
                    )
                    if "yaw_deg" in mark:
                        row.update(yaw_deg=mark["yaw_deg"], turn_deg=mark["turn_deg"])
                    self.pins[key] = row
                    sources[key] = {record["sha256"]}
                for key, mark in layout["verify"].items():
                    tests.append((key, mark, record, name, plane))
        for key, mark, record, name, plane in tests:
            if key not in self.pins:
                raise ValueError(f"{key}: verification needs a pin in another study")
            if record["sha256"] in sources[key]:
                raise ValueError(f"{key}: use distinct images for pin and each verification")
            sources[key].add(record["sha256"])
            row = self.pins[key]
            row["checks"].append(check(key, row, mark, plane, record["upright_size"], record["id"], name))
        self.guide = guide.model_copy(update={"objects": requests}) if self.pins else guide

    def dimensions(self, key, asset, measured):
        if key not in self.tops:
            return
        top = self.tops[key]
        # Drawers have a cap projecting 7 mm beyond the carcass at each end.
        if asset not in ("set.table@1", "set.drawers@1"):
            raise ValueError(f"{key}: match_top requires a table or drawers")
        overhang = 0.014 if asset == "set.drawers@1" else 0
        explicit = self.guide.objects.get(key, Request()).params
        dims = measured.setdefault(key, {})
        for field in ("width", "depth"):
            if field in explicit or field in dims:
                raise ValueError(f"{key}.{field}: use match_top or an explicit dimension")
            dims[field] = round(top[field] - overhang, 8)

    def attach(self, objects):
        for on, top in self.tops.items():
            obj = objects.get(on)
            if not obj or not {"width", "depth"} <= obj["dimensions"].keys():
                raise ValueError(f"{on}: match_top needs an available tabletop")
            obj["top_measurement"] = top
        for key, pin in self.pins.items():
            obj = objects.get(key, {})
            if obj.get("support") != pin["on"] or obj.get("count") != 1 or not obj.get("at"):
                raise ValueError(f"{key}: expected one measured placement on {pin['on']}")
            obj["placement"] = pin
            obj["source"] = "observation"


def check_staged(objects, ledger):
    """Report the actual footprint after packing and surface validation, including yaw."""
    summary = {}
    for key, obj in objects.items():
        pin = obj.get("placement")
        if not pin:
            continue
        surface = pin["on"]
        rows = ledger["placements"] if surface == "floor" else ledger["surfaces"][surface]["items"]
        placed = rows[key]
        error = math.dist(pin["at_m"], placed["center_m"])
        yaw = separation(pin.get("yaw_deg", obj["yaw"]), placed["yaw"])
        if error > 1e-7 or yaw > 1e-6:
            raise ValueError(f"{key}: measured placement changed during staging")
        pin["staged"] = dict(at_m=placed["center_m"], yaw_deg=placed["yaw"], delta_m=error, delta_deg=yaw)
        summary[key] = dict(on=surface, **pin["staged"], checks=len(pin["checks"]))
    return summary
