"""An offline human view of the same inventory consumed by agents."""

from html import escape

from .io import write


def sourcing_notes(report, decisions):
    cards = []
    for key, row in report["objects"].items():
        model = row["model"]
        proof = model.get("provenance")
        decision = decisions.get(key, {})
        if proof:
            dims = " × ".join(f"{n * 100:.2f}" for n in model["size_m"])
            maps = ", ".join(
                f"{k} {v} px" for k, v in model.get("materials", {}).get("maps_px", {}).items()
            )
            label = f"{dims} cm · {model['triangles']:,} Dreiecke".replace(",", " ")
            cards.append(f"""<article><b>{escape(key)} · {escape(proof["detail"])}</b>
            <h3>{escape(proof["candidate"])}</h3><p>{label}</p><span>{escape(maps)}</span>
            <p>{escape(proof["credit"])} · {escape(proof["terms"])}</p>
            <details><summary>Quelle und Prüfsumme</summary><p>{escape(proof["source"])}</p>
            <span>SHA-256 {escape(model["sha256"])}</span></details></article>""")
        elif decision:
            if decision["status"] == "ambiguous":
                note = "Gleichwertige Modelle · " + ", ".join(decision["tied"])
            elif decision["candidates"]:
                note = " · ".join(
                    f"{c['candidate']} ({', '.join(c['issues'])})" for c in decision["candidates"][:5]
                )
            else:
                note = "Kein passender Eintrag. Der Suchauftrag bleibt offen."
            cards.append(
                f"<article><b>{escape(key)}</b><h3>Auswahl offen</h3><p>{escape(note)}</p></article>"
            )
    return "<h2>Modellbeschaffung</h2><section>" + "".join(cards) + "</section>" if cards else ""


def write_inventory(root, report, decisions=None):
    priorities = {"hero": "Nahaufnahme", "main": "Hauptmotiv", "background": "Hintergrund"}
    supports = {
        "floor": "Boden",
        "table": "Werkbank / Tisch",
        "drawers": "Schrank",
        "fixed": "Feste Position",
        "unresolved": "Position offen",
        "room": "Raum",
    }
    rows = []
    order = list(priorities)
    for key, item in sorted(report["objects"].items(), key=lambda pair: order.index(pair[1]["priority"])):
        model = item["model"]
        label = {"local": "Fundus", "stock": model.get("asset", ""), "missing": "Modell fehlt"}[
            model["status"]
        ]
        where = item["support"]
        location = supports.get(where, where)
        if key in report["needs_placement"]:
            location += " · " + ", ".join(report["needs_placement"][key])
        evidence = ", ".join(str(i) for i in sorted({s["line"] for s in item["evidence"]})) or "–"
        activity = (
            "missing" if model["status"] == "missing" or key in report["needs_placement"] else "assigned"
        )
        rows.append(f"""<tr><th>{escape(key)}</th><td>{priorities[item["priority"]]}</td>
        <td class="{activity}">{escape(label)}</td><td>{escape(location)}</td><td>{evidence}</td></tr>""")
    shots = "".join(
        f"""<article><b>{i:02} · {s["frames"][0]}–{s["frames"][1] - 1}</b>
        <h3>{escape(s["target"] or "Ziel offen")}</h3><span>{escape(s["mode"])}</span>
        <p>{escape(s["text"])}</p></article>"""
        for i, s in enumerate(report["shots"], 1)
    )
    room = " × ".join(f"{n:g}" for n in report["room_m"]) + " m" if report["room_m"] else "Außenraum"
    title = escape(report["title"])
    missing = len(report["missing"])
    pending = len(report["needs_placement"])
    status = (
        "Bereit für die Stellprobe"
        if report["ready"]
        else " · ".join(
            filter(
                None,
                [
                    (f"{missing} Modelle fehlen" if missing > 1 else "Ein Modell fehlt") if missing else "",
                    (f"{pending} Platzierungen offen" if pending > 1 else "Eine Platzierung offen")
                    if pending
                    else "",
                ],
            )
        )
    )
    review = "".join(f"<li>{escape(r.get('shot', ''))} {escape(r['issue'])}</li>" for r in report["review"])
    links = '<a href="requests.json">Suchaufträge</a>' if missing else ""
    if decisions is not None:
        links += '<a href="selection.json">Auswahl</a><a href="catalog.yaml">Fundus</a>'
    write(
        root / "Auftrag.html",
        f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title} · Szenenauftrag</title><style>
*{{box-sizing:border-box}}body{{margin:0 auto;max-width:1180px;padding:5vw 4vw;background:#12181e;color:#eef1f1;font:16px/1.5 system-ui}}
nav,section{{display:flex;flex-wrap:wrap;gap:15px}}nav,b,span,a{{font:600 14px/1.6 monospace;color:#9ccbc7}}
nav b{{margin-right:auto;letter-spacing:1px}}b,.missing{{color:#ffb477}}h1{{font-size:clamp(34px,5vw,60px);letter-spacing:-.03em;margin:40px 0 0}}
h2{{margin:38px 0 12px}}h3{{margin:16px 0 0;overflow-wrap:anywhere}}p{{color:#c1cdd3;margin:10px 0}}div{{overflow:auto}}
table{{border-collapse:collapse;width:100%;text-align:left;white-space:nowrap}}th,td{{border-top:1px solid #405057;padding:10px 20px 10px 0}}thead{{color:#bcc9d0}}
article{{padding:20px;flex:1 1 245px;background:#202a33;border-radius:6px;min-width:0}}.assigned{{color:#9ccbc7}}
details,article{{overflow-wrap:anywhere}}summary{{cursor:pointer;color:#9ccbc7}}
</style></head><body>
<nav><b>MERIDIAN / SZENENAUFTRAG</b><a href="Brief.html">Storyboard</a><a href="guide.yaml">Regie</a><a href="breakdown.json">JSON</a>{links}</nav>
<h1>{title}</h1><p>{room} · {escape(report["setting"])} · {report["frames"]} Frames · {report["fps"]} fps</p>
<h2>{status}</h2><div><table><thead><tr><th>Objekt-ID</th><th>Bildrolle</th><th>Modell</th><th>Aufstellung</th><th>Textzeile</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p>Eine fehlende Zeilennummer kennzeichnet Ergänzungen aus Regie, Referenzen oder Raumausstattung.</p>
{sourcing_notes(report, decisions or {})}
<h2>Einstellungen</h2><section>{shots}</section>
{f"<h2>Zu prüfen</h2><ul>{review}</ul>" if review else ""}
<p>Die Analyse ist ein Vorschlag. Geometrie, Sicht und Bildausschnitt prüft der nächste Schritt mit <code>design</code>.</p>
</body></html>""",
    )
