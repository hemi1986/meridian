"""Native-resolution evidence and a local, script-free comparison for fit-prop."""

import os
from html import escape
from math import acos, degrees
from urllib.parse import quote

import numpy as np
from PIL import Image, ImageDraw

from .io import local, write
from .shapecheck import metrics


def measure(stage, ref, mesh, name):
    mask, points = mesh.project(ref, ref.mask.shape)
    result = metrics(ref.mask, mask)
    rgb = np.empty((*mask.shape, 3), dtype=np.uint8)
    rgb[:] = (19, 26, 34)
    rgb[ref.mask] = (59, 175, 243)
    rgb[mask] = (255, 138, 76)
    rgb[mask & ref.mask] = (223, 229, 218)
    image = Image.fromarray(rgb)
    draw = ImageDraw.Draw(image)
    for point in points.values():
        u, v = point["expected"]
        x, y = point["measured"]
        draw.line((u, v, x, y), fill="#722f8d", width=2)
        draw.ellipse((u - 3, v - 3, u + 3, v + 3), fill="#0457ac")
        draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill="#ff4620")
    image.save(stage / name)
    return dict(**result, points=points, overlay=name)


def angle(one, two):
    return degrees(acos(float(np.clip(one @ two, -1, 1))))


def average(rows, phase):
    def group(role):
        ious = [r[phase]["iou"] for r in rows if r["purpose"] == role]
        return sum(ious) / len(ious) if ious else None

    return dict(fit_iou=group("fit"), holdout_iou=group("holdout"))


def review(stage, fit, withheld, before, after, kit, spec, values, progress, base, out):
    pos = after.vertices[:, :3]
    center = (pos.min(0) + pos.max(0)) / 2
    directions = [ref.camera.direction(center) for ref in fit]
    rows = []
    for ref in fit + withheld:
        photo = ref.photo
        direction = ref.camera.direction(center)
        nearest = min(angle(direction, d) for d in directions)
        reason = []
        if photo.purpose == "holdout":
            if any(ref.pins["image"] == f.pins["image"] or np.array_equal(ref.mask, f.mask) for f in fit):
                reason.append("duplicate_reference")
            if nearest < 5:
                reason.append("similar_direction")
        old = measure(stage, ref, before, photo.id + "-before.png")
        new = measure(stage, ref, after, photo.id + "-after.png")
        if new["iou"] < photo.min_iou:
            reason.append("iou")
        if new["contour_p95_px"] is None or new["contour_p95_px"] > photo.max_contour_px:
            reason.append("contour")
        if any(p["distance_px"] > photo.max_point_px for p in new["points"].values()):
            reason.append("points")
        touches = bool(ref.mask[[0, -1], :].any() or ref.mask[:, [0, -1]].any())
        rows.append(
            dict(
                id=photo.id,
                purpose=photo.purpose,
                credit=photo.credit,
                sha256=ref.pins,
                touches_frame=touches,
                width=ref.mask.shape[1],
                height=ref.mask.shape[0],
                distance_to_fit_deg=nearest,
                min_iou=photo.min_iou,
                max_contour_px=photo.max_contour_px,
                max_point_px=photo.max_point_px,
                before=old,
                after=new,
                passed=not reason,
                failures=reason,
            )
        )
    max_angle = max(angle(a, b) for a in directions for b in directions)
    depth_estimated = not any(5 <= angle(a, b) <= 175 for a in directions for b in directions)
    ok = all(r["passed"] for r in rows)
    verified = bool(withheld) and ok
    params = {k: dict(initial=kit.parameters[k], value=v, bounds=spec.vary[k]) for k, v in values.items()}
    report = dict(
        ok=ok,
        verified=verified,
        depth_estimated=depth_estimated,
        hidden_surfaces="estimated",
        fit_span_deg=max_angle,
        assumptions=spec.assumptions,
        parameters=params,
        views=rows,
        before=average(rows, "before"),
        after=average(rows, "after"),
    )
    write(stage / "Fit.html", page(kit.title, report, progress, fit + withheld, base, out))
    return report


def page(title, report, progress, refs, base, out):
    def figure(result, caption):
        px = result["contour_p95_px"]
        edge = "—" if px is None else f"{px:.1f} px"
        return (
            f'<figure><img src="{result["overlay"]}" alt="{caption}">'
            f"<figcaption>{caption} · IoU {result['iou']:.1%} · P95 {edge}</figcaption></figure>"
        )

    cards = []
    for row, ref in zip(report["views"], refs):
        name = row["id"]
        label = "Kontrolle" if row["purpose"] == "holdout" else "Anpassung"
        verdict = ", ".join(row["failures"]) or "bestanden"
        if row["touches_frame"]:
            verdict += " · Bildrand berührt"
        try:
            relative = os.path.relpath(local(base, ref.photo.image), out).replace(os.sep, "/")
            photo = f'<figure><img src="{quote(relative)}" alt="Original {name}"><figcaption>Vorlage · {name}</figcaption></figure>'
        except ValueError:  # Source on a different Windows drive. Keep absolute paths private.
            photo = ""
        cards.append(f"""<section><h2>{label} &nbsp; {name} <small>{verdict}</small></h2>
          <div class="grid">{photo}{figure(row["before"], "Start")}{figure(row["after"], "Ergebnis")}</div>
          <p>IoU ≥ {row["min_iou"]:.1%} &nbsp; P95 ≤ {row["max_contour_px"]:g} px &nbsp; · &nbsp; {escape(row["credit"])}</p></section>""")
    state = (
        "Kontrollansicht bestanden"
        if report["verified"]
        else ("Ohne unabhängige Kontrolle" if report["ok"] else "Prüfung offen")
    )
    lines = []
    for key, p in report["parameters"].items():
        note = (
            "ohne messbaren Einfluss"
            if key in progress["no_observed_effect"]
            else ("am Rand" if key in progress["at_bound"] else "")
        )
        lines.append(
            f"<tr><td>{key}</td><td>{p['initial']:.6g}</td><td>{p['value']:.6g}</td><td>{note}</td></tr>"
        )
    assumptions = ["Verdeckte Flächen bleiben geschätzt.", *report["assumptions"]]
    if any(row["touches_frame"] for row in report["views"]):
        assumptions.append("Bei Randkontakt wird nur die Kontur innerhalb des Bilds gemessen.")
    if report["depth_estimated"]:
        assumptions.insert(0, "Die Tiefe ist aus diesen Anpassungsansichten nur geschätzt.")
    return f"""<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)} · Meridian</title>
<style>
*{{box-sizing:border-box}} body{{margin:3vw auto;width:92%;max-width:1450px;background:#0d1218;color:#edf0e9;font:16px/1.5 system-ui}}
h1{{font-size:clamp(26px,4vw,48px);margin:0}}h2{{font-size:21px}}small,a{{color:#8edfc5}}small{{float:right}}
section{{margin:2em 0;border-top:1px solid #394550}}.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}
figure{{margin:0}}img{{width:100%;display:block}}figcaption,td,th{{padding:8px 10px;background:#17222c;text-align:left}}
p,li{{color:#b6c1ca}}table{{font-variant-numeric:tabular-nums;width:100%}}@media(max-width:780px){{.grid{{grid-template-columns:1fr}}small{{float:none}}}}
</style><main><b>MERIDIAN &nbsp; / &nbsp; FORMVERGLEICH</b><h1>{escape(title)}</h1>
<p>{state} · {progress["trials"]} Varianten · <a href="fit.json">Messwerte</a> · <a href="Fitted.kit.yaml">Rezept</a> · <a href="Fitted.mprop">3D-Modell</a></p>
<b style="color:#dfe5da">■ Deckung</b> &nbsp; <b style="color:#3baff3">■ fehlt</b> &nbsp; <b style="color:#ff8a4c">■ zu viel</b>
{"".join(cards)}<h2>Parameter im Rezept</h2><table><tr><th>Maß</th><th>Start</th><th>Ergebnis</th><th>Hinweis</th></tr>
{"".join(lines)}</table><ul>{"".join("<li>" + escape(a) + "</li>" for a in assumptions)}</ul></main></html>"""
