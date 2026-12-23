"""Offline index of the actual generator defaults, without creating a graphics context.

Render opaque orthographic studies from indexed geometry. The projection stored
with each plate maps local metres to unit image coordinates, including sockets.
"""

import math
import tempfile
from pathlib import Path
from typing import get_args

import numpy as np
from numba import njit
from PIL import Image

from . import __version__, geo
from .catalog import ASSETS, REFINEMENTS, recipe
from .generators import finishes
from .io import PACKAGE, checksum, dumps, log, write, write_json
from .spec import DryFinish
from .textures import type_atlas

EXAMPLES = {"kit.cable@1": {"points": [[0, 0, 0], [0.4, -0.32, 0.1], [1, 0.19, 0]], "radius": 0.035}}
ANGLES = {
    "iso": (0.9, 0.57, 1),
    "front": (0, 0, 1),
    "right": (1, 0, 0),
    "top": (0, 1, 0),
}
LABELS = {
    "garden.house": ("Glashaus", "Gewächshaus mit Rundbogen"),
    "land.ground": ("Landschaft", "Talboden mit Terrassen"),
    "land.flora": ("Landschaft", "Wald und Unterholz"),
    "land.brook": ("Landschaft", "Bach mit Stromschnellen"),
    "land.stone": ("Landschaft", "Bemooster Stein"),
    "land.fern": ("Landschaft", "Farn"),
    "rural.gate": ("Bergdorf", "Torii"),
    "rural.shrine": ("Bergdorf", "Schrein"),
    "rural.lantern": ("Bergdorf", "Steinlaterne"),
    "rural.bridge": ("Bergdorf", "Holzsteg"),
    "rural.pier": ("Seeufer", "Bootsanleger"),
    "rural.watergate": ("Seeufer", "Torii im See"),
    "rural.chest": ("Bergdorf", "Kommode mit Eisenbeschlägen"),
    "rural.cushion": ("Bergdorf", "Sitzkissen"),
    "rural.house": ("Bergdorf", "Holzhaus mit Schiebetür"),
    "set.table": ("Einrichtung", "Holztisch und Werkbank"),
    "set.stool": ("Einrichtung", "Hocker"),
    "set.drawers": ("Einrichtung", "Karteischrank"),
    "set.crate": ("Einrichtung", "Transportkiste"),
    "set.ledger": ("Einrichtung", "Gebundenes Buch"),
    "set.crock": ("Einrichtung", "Schale, Krug und Becher"),
    "set.tap": ("Einrichtung", "Wasserhahn"),
    "set.lamp": ("Einrichtung", "Schreibtischlampe"),
    "layby.stock": ("Landstraße", "Schaufensterware"),
    "layby.lamp": ("Landstraße", "Straßenlaterne"),
    "layby.oil": ("Landstraße", "Öldose"),
    "layby.pickup": ("Landstraße", "Pickup mit langer Ladefläche"),
    "layby.axle": ("Landstraße", "Achse und Räder"),
    "layby.tyres": ("Landstraße", "Autoreifen"),
    "layby.pump": ("Landstraße", "Mechanische Zapfsäule"),
    "layby.marquee": ("Landstraße", "Reklameträger"),
    "layby.neon": ("Landstraße", "Neonschrift mit Pfeil"),
    "layby.canopy": ("Landstraße", "Tankstellendach mit Insel"),
    "layby.pavement": ("Landstraße", "Nasser Vorplatz"),
    "layby.garage": ("Landstraße", "Eingerichtete Werkstatt"),
    "layby.verge": ("Landstraße", "Freileitungen und Straßenrand"),
    "city.shops": ("Stadt", "Ladenzeile"),
    "street.tree": ("Stadt", "Straßenbaum"),
    "street.planter": ("Stadt", "Blumenkübel"),
    "ground.leaves": ("Stadt", "Herbstlaub"),
    "city.block": ("Stadt", "Häuserzeile"),
    "street.clock": ("Stadt", "Bahnhofsuhr"),
    "street.second": ("Stadt", "Sekundenzeiger"),
    "street.sign": ("Stadt", "Wegweiser"),
    "street.bench": ("Stadt", "Sitzbank"),
    "luggage.case": ("Stadt", "Reisekoffer"),
    "luggage.cart": ("Stadt", "Gepäckwagen"),
    "street.bin": ("Stadt", "Papierkorb"),
    "press.paper": ("Stadt", "Zeitung"),
    "street.kiosk": ("Stadt", "Zeitungskiosk"),
    "hall.vault": ("Eisenbahn", "Bahnsteighalle"),
    "rail.platform": ("Eisenbahn", "Bahnsteig"),
    "hall.suspension": ("Eisenbahn", "Hängeleuchten"),
    "rail.motor": ("Eisenbahn", "Triebwagen"),
    "rail.leaves": ("Eisenbahn", "Schiebetüren"),
    "rail.axle": ("Eisenbahn", "Radsatz"),
    "rail.track": ("Eisenbahn", "Gleisbett"),
    "works.cabinet": ("Industrie", "Schaltschrank"),
    "works.louver": ("Industrie", "Lüftungsgitter"),
    "works.fascia": ("Industrie", "Bedienfeld"),
    "works.selector": ("Industrie", "Stufenschalter"),
    "works.lever": ("Industrie", "Schalthebel"),
    "works.pilot": ("Industrie", "Kontrollleuchte"),
    "room.works": ("Industrie", "Maschinenhalle"),
    "works.pump": ("Industrie", "Wasserpumpe"),
    "works.wheel": ("Industrie", "Handrad"),
    "works.pointer": ("Industrie", "Manometerzeiger"),
    "works.wash": ("Industrie", "Standrohr"),
    "works.header": ("Industrie", "Absperrventil"),
    "works.bench": ("Industrie", "Werkbank"),
    "works.trolley": ("Industrie", "Werkstattwagen"),
    "works.hose": ("Industrie", "Schlauch"),
    "works.sweep": ("Industrie", "Schutt und Rost"),
    "works.tools": ("Industrie", "Werkzeuge"),
    "works.case": ("Industrie", "Werkzeugkoffer"),
    "station.console": ("Raumfahrt", "Bordkonsole"),
    "station.observation": ("Raumfahrt", "Panoramafenster"),
    "library.plate": ("Import", "Tiefenaufnahme"),
    "library.actor": ("Import", "Animiertes GLB"),
    "library.glb": ("Import", "GLB-Modell"),
    "library.prop": ("Import", "Meridian-Requisite"),
    "audio.recorder": ("Tonstudio", "Bandmaschine"),
    "audio.reel": ("Tonstudio", "Tonbandspule"),
    "audio.needle": ("Tonstudio", "Pegelzeiger"),
    "room.booth": ("Tonstudio", "Regieraum"),
    "station.habitat": ("Raumfahrt", "Wohnring"),
    "station.terminal": ("Raumfahrt", "Zentralmodul"),
    "station.power": ("Raumfahrt", "Energieversorgung"),
    "port.active": ("Raumfahrt", "Andockstation"),
    "ship.cargo": ("Raumfahrt", "Raumfrachter"),
    "ship.ferry": ("Raumfahrt", "Raumfähre"),
    "kit.girder": ("Bauteile", "Fachwerkträger"),
    "kit.antenna": ("Bauteile", "Parabolantenne"),
    "kit.array": ("Bauteile", "Solarmodul"),
    "kit.panel": ("Bauteile", "Schild"),
    "kit.cable": ("Bauteile", "Kabel"),
    "kit.solid": ("Bauteile", "Grundkörper"),
    "kit.press": ("Bauteile", "Blechform"),
    "kit.punch": ("Bauteile", "Blech mit Durchbrüchen"),
    "kit.loft": ("Bauteile", "Gehäuse nach Querschnitten"),
    "kit.turn": ("Bauteile", "Drehteil mit Bohrung"),
    "kit.belt": ("Bauteile", "Treibriemen"),
    "kit.letters": ("Bauteile", "Reliefschrift"),
    "kit.neon": ("Bauteile", "Neonröhre"),
    "kit.slab": ("Bauteile", "Boden oder Arbeitsplatte"),
}
SEED = 4703
WIDTH, HEIGHT = 864, 576


def placement(vertices, eye):
    toward = geo.unit(np.asarray(eye))
    up = geo.Y if abs(toward[1]) < 0.999 else -geo.Z
    right = geo.unit(np.cross(up, toward))
    basis = np.stack([right, np.cross(right, toward), toward])
    p = vertices[:, :3] @ basis.T
    lo, hi = p.min(axis=0), p.max(axis=0)
    scale = 0.869 / max((hi[0] - lo[0]) / WIDTH, (hi[1] - lo[1]) / HEIGHT, 1e-8)
    # First two rows directly project a local point to fractional bitmap coordinates.
    transform = np.c_[basis, -0.5 * (lo + hi)]
    transform *= np.array([[scale / WIDTH], [scale / HEIGHT], [scale]])
    transform[:2, 3] += 0.5
    return basis, transform


@njit(cache=True)
def raster(p, triangles, vertices, atlas, h, w):
    depth = np.full((h, w), -np.inf, np.float32)
    rgb = np.zeros((h, w, 4), np.uint8)
    # Screen coordinates are in supersampled pixels. Work in a single
    # z buffer so thin walls and multiple overlapping pieces stay visible.
    for a, b, c in triangles:
        ax, ay, az = p[a, :3]
        bx, by, bz = p[b, :3]
        cx, cy, cz = p[c, :3]
        inv = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(inv) < 1e-10:
            continue
        inv = 1.0 / inv
        text = vertices[a, 11] == 6
        for y in range(max(0, math.ceil(min(ay, by, cy))), min(h, 1 + math.floor(max(ay, by, cy)))):
            for x in range(max(0, math.ceil(min(ax, bx, cx))), min(w, 1 + math.floor(max(ax, bx, cx)))):
                j = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) * inv
                k = ((y - ay) * (bx - ax) - (x - ax) * (by - ay)) * inv
                i = 1 - j - k
                if min(i, j, k) < -1e-6:
                    continue
                z = i * az + j * bz + k * cz
                if z <= depth[y, x]:
                    continue
                if text:
                    u = i * vertices[a, 6] + j * vertices[b, 6] + k * vertices[c, 6]
                    v = i * vertices[a, 7] + j * vertices[b, 7] + k * vertices[c, 7]
                    if (
                        atlas[
                            int(v * atlas.shape[0]) % atlas.shape[0],
                            int(u * atlas.shape[1]) % atlas.shape[1],
                        ]
                        < 105
                    ):
                        continue
                depth[y, x] = z
                nx = i * p[a, 3] + j * p[b, 3] + k * p[c, 3]
                ny = i * p[a, 4] + j * p[b, 4] + k * p[c, 4]
                nz = i * p[a, 5] + j * p[b, 5] + k * p[c, 5]
                norm = (1.0 if nz >= 0 else -1.0) / math.sqrt(max(nx * nx + ny * ny + nz * nz, 1e-12))
                nx, ny, nz = nx * norm, ny * norm, nz * norm
                # A cool rim and a broad warm key. Colour is the generator tint.
                key = max(0.0, -0.519 * nx - 0.703 * ny + 0.485 * nz)
                rim = max(0.0, 0.867 * nx - 0.46 * ny - 0.183 * nz)
                spec = max(0.0, -0.303 * nx - 0.406 * ny + 0.862 * nz) ** 35
                for d in range(3):
                    tint = i * vertices[a, 8 + d] + j * vertices[b, 8 + d] + k * vertices[c, 8 + d]
                    light = 0.57 - 0.09 * ny + (0.682 - d * 0.033) * key + 0.22 * rim
                    value = 2.3 + tint * 254 * light + spec * 54 + (9 + d * 5) * rim**3
                    rgb[y, x, d] = min(255.0, max(0.0, value))
                rgb[y, x, 3] = 255
    return depth, rgb


@njit(cache=True)
def cavities(depth, rgb):
    h, w = depth.shape
    for y in range(h):
        for x in range(w):
            z = depth[y, x]
            if not np.isfinite(z):
                continue
            weight = 0.0
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (-1, 1), (1, -1)):
                for dist in (3, 10, 27):
                    qx, qy = x + dist * dx, y + dist * dy
                    if 0 <= qx < w and 0 <= qy < h:
                        rise = depth[qy, qx] - z
                        if dist * 0.78 < rise < dist * 7:
                            weight += min(1.0, rise / dist - 0.78)
            for i in range(3):
                rgb[y, x, i] *= 1.0 - 0.029 * weight


def illustrate(v, f, atlas, eye, path):
    basis, transform = placement(v, eye)
    p = np.empty((len(v), 6), dtype=np.float32)
    # A full forecourt can project to less than one pixel exactly edge
    # on. Keep the requested orthographic axis whenever it is legible.
    # Otherwise tilt toward the missing dimension and record that fact
    # together with the actual projection used for the anchor overlay.
    span = np.ptp(v[:, :3] @ transform[:2, :3].T, axis=0) * (2 * WIDTH, 2 * HEIGHT)
    tilt = 0
    if min(span) < 3.0:
        tilt = 9
        direction = basis[0] if span[0] < span[1] else -basis[1]
        eye = basis[2] + direction * math.tan(math.radians(tilt))
        basis, transform = placement(v, eye)
    p[:, :3] = v[:, :3] @ transform[:, :3].T + transform[:, 3]
    p[:, :3] *= (2 * WIDTH, 2 * HEIGHT, 2)
    p[:, :2] -= 0.5
    p[:, 3:] = v[:, 3:6] @ basis.T
    depth, rgba = raster(p, f, v, atlas, 2 * HEIGHT, 2 * WIDTH)
    cavities(depth, rgba)
    image = Image.fromarray(rgba).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    if not image.getbbox():
        raise ValueError(f"{path.name} has no visible surface")
    image.save(path, format="WEBP", quality=91, method=3)
    return dict(
        image="views/" + path.name,
        project=transform[:2],
        tilt_deg=tilt,
        eye=basis[2],
        sha256=checksum(path),
    )


def measure(name, folder, atlas):
    item = recipe(name)
    args = EXAMPLES.get(name, {})
    desc = item.describe(args or None)
    required = desc["parameters"].get("required", [])
    data = dict(
        id=name,
        family=item.family,
        summary=item.doc,
        required=required,
        defaults=desc["defaults"],
        anchors=desc["anchors"],
        views={},
    )
    data["section"], data["label"] = LABELS.get(name.rsplit("@", 1)[0], ("Weitere", name))
    if required and not args:
        return data
    values = item.schema.model_validate(args)
    v, f = geo.build(item.build, SEED, **values.model_dump())
    low, high = v[:, :3].min(axis=0), v[:, :3].max(axis=0)
    obj = dict(id="sample", asset=name, seed=SEED, params=args)
    data.update(
        object=obj,
        low_m=low,
        high_m=high,
        size_m=high - low,
        finish_slots=finishes.slots(np.unique(v[:, 11])) if item.family == "static" else {},
        refinement=REFINEMENTS.get(name),
        source=next((k for k, target in REFINEMENTS.items() if target == name), None),
        triangles=len(f),
        vertices=len(v),
        panes=len(list(item.glazing(values, "sample"))) if item.glazing else 0,
    )
    for angle, eye in ANGLES.items():
        dest = folder / f"{name}-{angle}.webp"
        data["views"][angle] = illustrate(v, f, atlas, eye, dest)
    return data


def write_viewer(root, data):
    ui = PACKAGE / "viewer"
    payload = dumps(data).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    page = (
        (ui / "indexer.html")
        .read_text("utf8")
        .replace("/*CSS*/", (ui / "indexer.css").read_text("utf8"))
        .replace("/*JS*/", (ui / "indexer.js").read_text("utf8"))
        .replace("/*DATA*/", payload)
    )
    write(root / "Katalog.html", page)


def catalogue(out, assets=None):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("use a new folder for the illustrated catalogue")
    selection = list(ASSETS) if assets is None else list(dict.fromkeys(assets.split(",")))
    for name in selection:
        recipe(name)
    out.parent.mkdir(parents=True, exist_ok=True)
    atlas = np.asarray(type_atlas())
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".catalog-") as work:
        root = Path(work) / "index"
        folder = root / "views"
        folder.mkdir(parents=True)
        rows = []
        for i, name in enumerate(selection, 1):
            log(f"{i}/{len(selection)} · {name}")
            rows.append(measure(name, folder, atlas))
        data = dict(
            version=1,
            engine=__version__,
            size=[WIDTH, HEIGHT],
            finishes=list(get_args(DryFinish)),
            assets=rows,
        )
        write_viewer(root, data)
        write_json(root / "catalog.json", data)
        root.rename(out)
    return dict(
        viewer=out / "Katalog.html",
        manifest=out / "catalog.json",
        assets=len(rows),
        illustrated=sum(bool(x["views"]) for x in rows),
    )
