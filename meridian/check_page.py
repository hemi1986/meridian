"""Portable review sheet. Feedback is an inert JSON file, read only on a subsequent command."""

from html import escape

from .io import checksum, dumps, read, write

HELP = {
    "support": "Auflage stimmt nicht mit der Vorgabe überein. Platzierung und on prüfen.",
    "ambiguous_support": "Mehrere Auflagen genannt. In den Prüfvorgaben die richtige auswählen.",
    "floating": "Unterkante liegt über der Auflage. Fußpunkt und Höhe prüfen.",
    "sunk": "Unterkante steckt in der Auflage. Ursprung oder Anschluss prüfen.",
    "off_support": "Kein Fußpunkt liegt auf der nutzbaren Fläche. Position at prüfen.",
    "intersection": "Dreiecke zweier Modelle berühren oder durchschneiden sich. Kontaktstelle prüfen.",
    "scale": "Maß außerhalb der Toleranz. Einheiten und Modellabmessungen prüfen.",
    "missing_object": "Gefordertes Modell fehlt im Set.",
    "empty_mesh": "Keine messbare Körperfläche vorhanden.",
    "missing_subject": "Pflichtmotiv fehlt in der Einstellung.",
    "outside": "Keine Silhouette erfasst. Blickrichtung, Maßstab und Bildgröße prüfen.",
    "small": "Motiv zu klein. Kameradistanz oder Bildwinkel prüfen.",
    "occluded": "Motiv verdeckt. Vordergrund oder Kamerawinkel prüfen.",
    "framing": "Motiv am Bildrand. Abstand oder bewussten Detailausschnitt prüfen.",
    "camera_clearance": "Kamerafreiraum im Drehplan prüfen.",
}


def flags(issues):
    return "".join(
        f"<li><b>{HELP.get(i['code'], 'Prüfen')}</b><pre>{escape(dumps(i))}</pre></li>" for i in issues
    )


def sizes(report):
    rows = []
    for name, obj in report["objects"].items():
        gap = obj["gap_m"]
        foot = "frei" if gap is None else f"{1000 * gap:+.2f} mm"
        dims = " × ".join(f"{100 * v:.1f}" for v in obj["size_m"].values())
        expected = " · ".join(f"{k} {v * 100:g}" for k, v in obj["expected_m"].items()) or "kein Sollmaß"
        rows.append(
            f"<tr><td>{escape(name)}</td><td>{dims}</td><td>{expected}</td><td>{escape(obj['support'])}</td><td>{foot}</td></tr>"
        )
    return "".join(rows)


def card(key, row, before):
    image = escape(row["preview"], quote=True)
    mask = escape(row["mask"], quote=True)
    old = ""
    if before:
        old = f'<figure><img src="before/{escape(before["views"][key]["preview"], quote=True)}" alt="Start"><figcaption>Vor der Änderung</figcaption></figure>'
    stats = []
    for name, records in row["subjects"].items():
        ratios = " · ".join(f"{r['fraction']:.0%}" for r in records)
        blockers = sorted({b for r in records for b in r["blockers"]})
        share = min(r["share"] for r in records)
        edge = min((r["margin"] for r in records if r["margin"] is not None), default=0)
        stats.append(
            f"<tr><td>{escape(name)}</td><td>{ratios}</td><td>{share:.2%}</td><td>{edge:.1%}</td><td>{escape(', '.join(blockers)) or '–'}</td></tr>"
        )
    return f"""<section><h2>{escape(row["shot"])} · {row["format"]} <small>Bild {row["frame"]}</small></h2>
<p>{escape(row["note"])}</p><div class="grid">{old}
<figure><img src="views/{image}" alt="Vorschau"><figcaption>Vorschau · {escape(row["target"])}</figcaption></figure>
<figure><img src="views/{mask}" alt="Objektmaske"><figcaption><b>■ sichtbar</b> · <em>■ verdeckt</em></figcaption></figure></div>
<div class="scroll"><table><tr><th>Motiv</th><th>Sichtbar im Ausschnitt</th><th>Bildanteil min.</th><th>Rand min.</th><th>Davor</th></tr>
{"".join(stats)}</table></div><div class="rating" data-view="{escape(key, quote=True)}"></div></section>"""


def page(stage, report):
    before = read(stage / "before.json") if (stage / "before.json").exists() else None
    status = "Technik bestanden" if report["technical_ok"] else "Technik prüfen"
    visual = "Sichtung abgeschlossen" if report["ready"] else "Sichtung offen"
    feedback = dumps(read(stage / "feedback.yaml")).replace("<", r"\u003c")
    cards = "".join(card(k, v, before) for k, v in report["views"].items())
    history = []
    for entry in report["history"]:
        info = {
            k: v for k, v in entry.items() if k in ("kind", "status", "edits", "reason", "prior_issues")
        }
        history.append(f"<pre>{escape(dumps(info, True))}</pre>")
    issues = flags(report["issues"])
    if report["visual_issues"]:
        issues += f"<li><pre>{escape(dumps(report['visual_issues'], True))}</pre></li>"
    director = escape(dumps(report["director"], True))
    form = checksum(stage / "check.json")[:10]
    body = f"""<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Meridian · Sichtung</title><style>{STYLE}</style><main>
<header>MERIDIAN &nbsp; / &nbsp; SICHTUNG &nbsp; {form}</header>
<h1>{status} · {visual}</h1>
<p>{len(report["views"])} Ansichten · {len(report["issues"])} technische Hinweise · {report["rounds_remaining"]} Korrekturrunden übrig</p>
<p><a href="check.json">Messwerte</a> · <a href="feedback.yaml">Bewertung für Agenten</a></p>
<ul>{issues}</ul>
<details {"open" if history else ""}><summary>Korrekturen und offene Regiehinweise</summary>{"".join(history)}<pre>{director}</pre></details>
<p>Die Bilder zeigen die Mitte jeder Einstellung. Die Messwerte stammen aus Anfang, Mitte und Ende. Sichtbarkeit bezieht sich auf den Motivteil im Bild. Eine kleine CPU-Vorschau erlaubt keine Aussage über den fertigen Film.</p>
{cards}
<section><h2>Abmessungen und Auflagen</h2><div class="scroll"><table><tr><th>Objekt</th><th>B × H × T in cm</th><th>Vorgabe in cm</th><th>Auflage</th><th>Abstand</th></tr>
{sizes(report)}</table></div></section>
<p>Jede Bewertung braucht eine konkrete Beobachtung. Speichern lädt eine lokale Datei für den nächsten Durchgang herunter. Der Entwurf bleibt unverändert.</p>
<button id="save">Bewertung speichern</button><span id="notice"></span></main>
<script>const form={feedback};{SCRIPT}</script></html>"""
    write(stage / "Check.html", body)


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#10171d;color:#eef1e8;font:16px/1.5 system-ui}
main{width:93%;max-width:1390px;margin:4vh auto 12vh}header,small,b,a{color:#65dfc4}header,small{font-size:.87rem;letter-spacing:.07em}
h1{font-size:clamp(24px,3vw,46px);margin:.2em 0}h2{font-size:1.35rem;margin:0}small{float:right}p,td,summary{color:#b9c9d4}
section{margin:1.6em 0;padding-top:1.2em;border-top:1px solid #41505c}summary,button{cursor:pointer}
em,li b,#notice{color:#f7a963;font-style:normal}.grid,.rating{display:flex;flex-wrap:wrap;gap:12px}
figure{margin:0;flex:1 1 270px;background:#17242d}img{width:100%;height:auto;max-height:430px;object-fit:contain}
figcaption,td,th{padding:7px 12px;text-align:left;background:#1a2934}table{width:100%;font-size:.9rem;font-variant-numeric:tabular-nums}
.scroll{overflow:auto;margin:14px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}select,textarea,button{background:#1b2b36;color:inherit;font:inherit;border:1px solid #486071;border-radius:4px;padding:6px 12px}
textarea{width:100%}button{background:#65dfc4;color:#10171d;font-weight:bold;margin-right:15px}
"""
SCRIPT = """
for (const el of document.querySelectorAll('.rating')) {
  const item=form.views[el.dataset.view];
  for (const [k,v] of Object.entries({material:'Material',wear:'Alterung',scale:'Proportionen',light:'Licht'})) {
    const label=document.createElement('label'), field=document.createElement('select');
    label.textContent=v+' ';
    for (const [id,name] of Object.entries({pending:'offen',pass:'passt',issue:'Mangel'})) field.add(new Option(name,id));
    field.value=item[k]; field.onchange=()=>item[k]=field.value;
    label.append(field); el.append(label);
  }
  const note=document.createElement('textarea');
  note.placeholder='Beobachtung aus dieser Ansicht'; note.maxLength=1200; note.value=item.note;
  note.oninput=()=>item.note=note.value; el.append(note);
}
document.getElementById('save').onclick=()=>{
  for (const [key,x] of Object.entries(form.views)) {
    if (!x.note.trim() && [x.material,x.wear,x.scale,x.light].some(v=>v!=='pending')) {
      document.getElementById('notice').textContent='Beobachtung fehlt für '+key; return;
    }
  }
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(form,null,2)],{type:'application/json'}));
  a.download='Bewertung.json'; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  document.getElementById('notice').textContent='Bewertung exportiert';
};
"""
