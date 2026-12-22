"""Camera fitting against explicitly labelled, local reference photographs."""

import os
import tempfile
from html import escape
from math import asin, atan, atan2, degrees, radians, sin, tan
from pathlib import Path
from typing import Literal
from urllib.parse import quote

import numpy as np
from PIL import Image
from pydantic import Field, model_validator

from .director import Move, compose
from .geo import Y, Z, unit
from .io import checksum, local, read, write, write_json, write_yaml
from .motion import Lens
from .project import Project
from .resection import solve
from .spec import RENDER_ROLES, Anchor, Camera, CameraKey, Frame, Name, Point, Record, RefId


class Landmark(Record):
    id: Name
    pixel: tuple[float, float]
    on: Anchor | None = None
    pos: Point = (0, 0, 0)
    check: bool = Field(
        False, description="Measure the prediction here, excluding this point from the fit."
    )


class CameraFit(Record):
    version: Literal[1]
    source: RefId
    frame: Frame = 0
    target: Anchor | None = None
    format: Literal["16x9", "9x16"] = "16x9"
    fov: float | None = Field(
        None,
        ge=2,
        le=150,
        description="Known vertical field of view of the input, in degrees. Omit for a free lens.",
    )
    max_error_px: float = Field(4, ge=0.01, le=300)
    points: list[Landmark] = Field(min_length=4, max_length=256)

    @model_validator(mode="after")
    def distinct(self):
        if len({p.id for p in self.points}) != len(self.points):
            raise ValueError("use distinct point IDs")
        if len({p.pixel for p in self.points}) != len(self.points):
            raise ValueError("use distinct image locations")
        if sum(not p.check for p in self.points) < (6 if self.fov is None else 4):
            raise ValueError("insufficient points for this lens. Withheld checks do not count")
        return self


def landmarks(spec, poses, size):
    anchors = {p.on for p in spec.points if p.on}
    if spec.target:
        anchors.add(spec.target)
    if missing := anchors - poses.keys():
        raise ValueError(f"unknown camera anchors {sorted(missing)}")
    x = []
    for p in spec.points:
        if not all(0 <= v <= n - 1 for v, n in zip(p.pixel, size, strict=True)):
            raise ValueError(f"{p.id}: pixel outside the oriented image {size}")
        xyz = np.asarray(p.pos)
        if p.on:
            xyz = poses[p.on][:3, :3] @ xyz + poses[p.on][:3, 3]
        if max(abs(xyz)) > 1e6:
            raise ValueError(f"{p.id}: invalid landmark location")
        x.append(xyz)
    if len(np.unique(x, axis=0)) != len(x):
        raise ValueError("assign each point to a different position in space")
    return np.array(x)


def framing(eye, aim, roll, fov, pose, spec):
    """Invert the sphere and direction math in director.compose for a locked hold."""
    tall = spec.format == "9x16"
    lens = fov / 1.35 if tall else fov
    diff = pose[:3, :3].T @ (eye - aim)
    distance = np.linalg.norm(diff)
    fill = 0.65
    radius = distance * sin(atan(fill * (9 / 16 if tall else 1) * tan(radians(fov / 2))))
    pitch = degrees(asin(float(np.clip(diff[1] / distance, -1, 1))))
    if abs(pitch) > 86 or not (8 <= lens <= 91 and 0.001 < radius <= 280) or (tall and fov > 82):
        return None
    move = Move(
        target=spec.target,
        bias=pose[:3, :3].T @ (aim - pose[:3, 3]),
        pitch=pitch,
        yaw=degrees(atan2(diff[0], diff[2])),
        fill=fill,
        radius=radius,
        fov=lens,
        roll=roll,
        mode="hold",
    )
    patch = move.model_dump(exclude_unset=True)
    patch.update(arc=0, pitch_arc=0)
    return patch


def measure(spec, poses, size):
    xyz = landmarks(spec, poses, size)
    uv = np.array([p.pixel for p in spec.points])
    training = np.array([not p.check for p in spec.points])
    camera = solve(xyz[training], uv[training], size, spec.max_error_px, spec.fov)
    eye, rot, f = camera["eye"], camera["rotation"], camera["focal_px"]
    origin = (np.array(size) - 1) * 0.5
    x = (xyz - eye) @ rot.T
    predicted = origin + f * x[:, :2] / np.maximum(x[:, 2:], 1e-6)
    err = np.linalg.norm(uv - predicted, axis=1)
    w, h = size
    aspect = 16 / 9 if spec.format == "16x9" else 9 / 16
    height = min(h, w / aspect)
    crop = np.array([height * aspect, height])
    fov = degrees(2 * atan(height / (2 * f)))
    ahead = rot[2]
    base = unit(np.cross(ahead, Y if abs(ahead[1]) < 0.99999 else -Z))
    up = np.cross(base, ahead)
    roll = degrees(atan2(rot[0] @ up, rot[0] @ base))
    distance = float(np.median(x[training, 2]))
    if spec.target:
        distance = float((poses[spec.target][:3, 3] - eye) @ ahead)
        if distance < 0.01:
            raise ValueError("target must be in front of the camera")
    aim = eye + ahead * distance
    rows = []
    for i, p in enumerate(spec.points):
        rows.append(
            dict(
                id=p.id,
                check=p.check,
                world=xyz[i],
                pixel=p.pixel,
                projected=predicted[i],
                depth_m=x[i, 2],
                error_px=err[i],
                ok=bool(x[i, 2] > 0.01 and err[i] <= spec.max_error_px),
                in_crop=bool(np.all(abs(uv[i] - origin) <= crop * 0.5)),
            )
        )
    bad = [r["id"] for r in rows if not r["ok"]]
    if not 4 <= fov <= 113:
        raise ValueError(f"centred crop gives vertical FOV {fov:.2f} outside 4–113 degrees")
    cam = Camera(keys=[CameraKey(t=i, eye=eye, aim=aim, roll=roll, fov=fov) for i in [0, 1]])
    patch = framing(eye, aim, roll, fov, poses[spec.target], spec) if spec.target else None
    # Check Meridian's actual handedness, roll and framing, including an anchor with rotation.
    for lens in [cam] + (
        [
            compose(
                Move.model_validate({k: v for k, v in patch.items() if k in Move.model_fields}),
                spec.format == "9x16",
            )
        ]
        if patch
        else []
    ):
        c = Lens(lens).sample(0, "fit", spec.frame, poses)
        basis = np.array([c.right, -c.up, c.ahead])
        if (
            not np.allclose(basis, rot, rtol=0, atol=1e-7)
            or abs(c.fov - fov) > 1e-7
            or np.linalg.norm(c.eye - eye) > 1e-6
        ):
            raise ValueError("unable to express the camera with this set of keys")
    issues = []
    if bad:
        issues.append("landmarks exceed the requested tolerance, or are behind the camera")
    if camera["lens_sensitivity_deg_per_px"] > 5:
        issues.append("free lens is unstable. Add depth separation or specify a known fov")
    return dict(
        ok=not issues,
        issues=issues,
        offenders=bad,
        frame=spec.frame,
        format=spec.format,
        size=size,
        crop_size=crop,
        measurements=rows,
        fit_count=sum(map(bool, training)),
        check_count=sum(p.check for p in spec.points),
        max_error_px=spec.max_error_px,
        rms_px=np.sqrt(np.mean(err[training] ** 2)),
        worst_px=err.max(),
        worst_check_px=err[~training].max() if (~training).any() else None,
        lens_fixed=bool(spec.fov),
        input_lens=camera,
        camera=cam,
        framing=patch,
    )


def relative_photo(photo, out):
    # This local report links to the registered study without copying it.
    try:
        return quote(Path(os.path.relpath(photo, out)).as_posix(), safe="/")
    except ValueError:  # Output and project on different Windows volumes.
        return photo.as_uri()


def page(doc, photo):
    w, h = doc["size"]
    cw, ch = doc["crop_size"]
    marks = []
    rows = []
    scale = max(w, h) / 860
    for row in doc["measurements"]:
        a, b = row["pixel"]
        u, v = row["projected"]
        color = "#f98666" if not row["ok"] else "#96d4ff" if row["check"] else "#93f2cc"
        name = escape(row["id"])
        r = scale * 6
        marks.append(
            f'<g stroke="{color}" stroke-width="{1.6 * scale}" fill="none"><title>{name}</title>'
            f'<path d="M{a} {b} L{u} {v} M{u - r} {v}h{2 * r} M{u} {v - r}v{2 * r}"/>'
            f'<circle cx="{a}" cy="{b}" r="{r}"/></g>'
        )
        rows.append(
            f'<tr style="color:{color}"><td>{name}</td><td>{"Kontrolle" if row["check"] else "Messung"}</td>'
            f"<td>{row['error_px']:.2f}</td><td>{'ja' if row['in_crop'] else 'nein'}</td></tr>"
        )
    lens = doc["input_lens"]
    status = "Vorgabe erfüllt" if doc["ok"] else "Abweichung prüfen"
    info = " · ".join(map(escape, doc["issues"]))
    return f"""<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Meridian · Kameraprobe</title><style>
*{{box-sizing:border-box}}body{{background:#12181b;color:#f2edde;max-width:1220px;margin:3vw auto;padding:0 4vw;font:16px/1.55 system-ui}}
figure{{margin:20px 0;position:relative}}img,svg{{width:100%;display:block}}svg{{position:absolute;inset:0;height:100%}}
h1{{font:normal clamp(27px,4vw,47px) Georgia,serif;margin:14px 0}}small{{color:#a7c7d0}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}td,th{{text-align:left;padding:.45em;border-bottom:1px solid #334249}}
td:first-child{{overflow-wrap:anywhere}}a{{color:#a2e8cf}}body:has(input:not(:checked)) svg{{display:none}}</style>
<small>MERIDIAN / {escape(doc["source"])} · {w} × {h} · F {doc["frame"]}</small>
<h1>{status}</h1>
<p>Vertikaler Bildwinkel der Studie {lens["vertical_fov_deg"]:.2f}° · Brennweite {lens["focal_px"]:.1f} px ·
Größte Abweichung {doc["worst_px"]:.2f} px · Zugelassen {doc["max_error_px"]:.2f} px</p>
<p>{info}</p>
<label><input checked type="checkbox"> Messpunkte und Ausschnitt</label>
<figure><img alt="Lokale Studie" src="{escape(photo, quote=True)}">
<svg viewBox="-.5 -.5 {w} {h}"><rect fill="none" stroke="#fff9" stroke-dasharray="{6 * scale}" stroke-width="{scale * 2}"
 x="{(w - cw - 1) / 2}" y="{(h - ch - 1) / 2}" width="{cw}" height="{ch}"/>{"".join(marks)}</svg></figure>
<p>Der Kreis markiert den Bildpunkt, das Kreuz seine Projektion. Blaue Kontrollpunkte waren bei der Kamerasuche ausgeschlossen. Der Rahmen zeigt den mittigen Ausschnitt.</p>
<table><thead><tr><th>Punkt</th><th>Aufgabe</th><th>Fehler in px</th><th>Im Schnitt</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<p><a href="fit.json">Messwerte und Projektionen</a></p></html>"""


def fit_camera(project, spec_path, out, cache=None):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError("camera-fit requires a new output folder")
    spec = CameraFit.model_validate(read(Path(spec_path)))
    p = Project(project, cache)
    if spec.frame >= p.scene.length:
        raise ValueError("choose a frame inside the specified set")
    ref = p.refs.get(spec.source)
    if not ref or ref.get("kind") != "image" or ref["role"] in RENDER_ROLES:
        raise ValueError("camera-fit needs a local still image registered for study")
    photo = local(p.root, ref["file"])
    with Image.open(photo) as img:
        size = img.size
        if img.getexif().get(274) in (5, 6, 7, 8):
            size = size[::-1]
    poses = p.rig.matrices(spec.frame)
    doc = measure(spec, poses, size)
    doc.update(
        version=1,
        source=spec.source,
        sha256=ref["sha256"],
        scene=p.identity,
        request=checksum(Path(spec_path)),
    )
    response = {
        key: doc[key]
        for key in (
            "ok",
            "issues",
            "offenders",
            "fit_count",
            "check_count",
            "rms_px",
            "worst_px",
            "worst_check_px",
        )
    }
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".fit-") as temp:
        dest = Path(temp) / "fit"
        write_json(dest / "fit.json", doc)
        write(dest / "Fit.html", page(doc, relative_photo(photo, out)))
        if doc["ok"]:
            write_yaml(dest / "camera.yaml", doc["camera"].model_dump(exclude_none=True))
            response["camera"] = out / "camera.yaml"
            if doc["framing"]:
                write_yaml(dest / "framing.yaml", doc["framing"])
                response["framing"] = out / "framing.yaml"
        dest.rename(out)
    return dict(**response, report=out / "fit.json", viewer=out / "Fit.html")
