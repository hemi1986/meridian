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


def room_diagram(report):
    """Render the same resolved centre lines as the constructor. No external resources."""
    from .room_plan import FloorPlan

    data = report.get("architecture", {}).get("plan")
    if not data:
        return ""
    plan = FloorPlan.model_validate(data)
    layout = plan.resolve()
    bounds = [
        (x - w / 2, z - d / 2, x + w / 2, z + d / 2)
        for r in plan.rooms.values()
        for (x, z), (w, d) in [(r.at, r.size)]
    ]
    left, top, right, bottom = zip(*bounds)
    x, z = min(left) - 0.47, min(top) - 0.47
    width, depth = max(right) - x + 0.47, max(bottom) - z + 0.47
    svg = [
        f'<svg role="img" aria-label="Grundriss" style="width:100%;max-height:430px;background:#1a222b" viewBox="{x} {z} {width} {depth}">'
    ]
    for key, r in plan.rooms.items():
        cx, cz = r.at
        w, d = r.size
        label = escape(key)
        size = min(0.31, w / (0.7 * max(9, len(label))))
        svg.append(
            f'<rect x="{cx - w / 2}" y="{cz - d / 2}" width="{w}" height="{d}" fill="#293942"/>'
            f'<text x="{cx}" y="{cz - 0.045}" text-anchor="middle" fill="#eaf4f5" font-size="{size}">{label}</text>'
            f'<text x="{cx}" y="{cz + size * 1.14}" text-anchor="middle" fill="#a2c3c6" font-size="{size * 0.78}">{w:g} × {d:g} m</text>'
        )
    for wall in layout.walls:

        def segment(a, b, stroke, color, title=""):
            p, _, q = wall.point(a, 0)
            u, _, v = wall.point(b, 0)
            return (
                f'<line x1="{p}" y1="{q}" x2="{u}" y2="{v}" stroke="{color}" stroke-width="{stroke}">'
                f"<title>{escape(title)}</title></line>"
            )

        svg.append(segment(wall.lo, wall.hi, 0.12, "#c0d0d5"))
        for a, b, key in wall.holes:
            svg.append(segment(a, b, 0.145, "#1a222b"))
            svg.append(
                segment(a, b, 0.066, "#7dd8ec" if plan.openings[key].kind == "window" else "#ffb477", key)
            )
    svg.append("</svg>")
    marks = []
    for key, item in [*plan.openings.items(), *plan.services.items()]:
        p = layout.anchors[key].pos
        link = " ↔ ".join(layout.links.get(key, [item.room]))
        marks.append(
            f"<tr><td>hall:{escape(key)}</td><td>{item.kind}</td><td>{escape(link)}</td><td>{item.side}</td><td>{p[0]:.2f} / {p[2]:.2f}</td></tr>"
        )
    return (
        f"<h2>Grundriss · {plan.height:g} m Höhe</h2>{''.join(svg)}"
        "<p>Blau markiert Fenster, Orange Türen und Durchgänge. +X verläuft nach rechts, +Z nach unten. "
        'Für Anpassungen öffne <a href="guide.yaml">floorplan in der Regie</a>.</p>'
        "<div><table><thead><tr><th>Kameraziel</th><th>Typ</th><th>Raum</th><th>Seite</th><th>X / Z in m</th></tr></thead>"
        f"<tbody>{''.join(marks)}</tbody></table></div>"
    )


def reading_notes(report):
    cues = report.get("reading", {})
    cards = []
    for label, field in [
        ("Raum und Ausbau", "architecture"),
        ("Bauteile", "parts"),
        ("Zustand und Regie", "states"),
        ("Räumliche Bezüge", "relations"),
    ]:
        items = []
        for cue in cues.get(field, []):
            relation = cue.get("parent") or cue.get("type", "")
            text = cue.get("word", cue.get("object", ""))
            if "target" in cue:
                text += " → " + cue["target"]
            detail = ", ".join(cue.get("states", []))
            items.append(
                f"<li>{escape(text)} · {escape(relation)} {escape(detail)} <span>Z. {cue['line']}</span></li>"
            )
        if items:
            cards.append(
                f"<details><summary>{label} ({len(items)})</summary><ul>{''.join(items)}</ul></details>"
            )
    return "<h2>Szenenhinweise</h2>" + "".join(cards) if cards else ""


def dressing_notes(report):
    if not (data := report.get("dressing")):
        return ""
    use = {
        "office": "Büro und Empfang",
        "home": "Wohnraum",
        "shop": "Verkauf",
        "workshop": "Werkstatt",
        "care": "Behandlung und Labor",
        "neutral": "Neutral",
    }[data["use"]]
    fields = {"amount": "Ausstattung", "disorder": "Unordnung", "soil": "Schmutz", "litter": "Lose Reste"}
    levels = " · ".join(f"{label} {data[k]:.0%}" for k, label in fields.items())
    omitted = " · Ohne " + escape(", ".join(data["omit"])) if data.get("omit") else ""
    return (
        f"<h2>Raumausstattung · {use}</h2><p>{levels}{omitted}</p>"
        "<p>Die Werte steuern die Verteilung. Welche Teile Platz fanden, steht nach dem Aufbau in <code>design.json</code> unter <code>dressing</code>.</p>"
    )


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
                    "Außenkulisse offen" if report["setting"] == "exterior" else "",
                    (f"{missing} Modelle fehlen" if missing > 1 else "Ein Modell fehlt") if missing else "",
                    (f"{pending} Platzierungen offen" if pending > 1 else "Eine Platzierung offen")
                    if pending
                    else "",
                ],
            )
        )
    )
    review = "".join(f"<li>{escape(r.get('shot', ''))} {escape(r['issue'])}</li>" for r in report["review"])
    next_step = (
        "Baue die Kulisse als eigenes Set oder wähle in der Regie ein passendes setting aus design-library. "
        "Die Modellsuche ist bereits möglich."
        if report["setting"] == "exterior"
        else "Die Analyse ist ein Vorschlag. Geometrie, Sicht und Bildausschnitt prüft der nächste Schritt mit <code>design</code>."
    )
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
{room_diagram(report)}
{dressing_notes(report)}
{reading_notes(report)}
<h2>Einstellungen</h2><section>{shots}</section>
{f"<h2>Zu prüfen</h2><ul>{review}</ul>" if review else ""}
<p>{next_step}</p>
</body></html>""",
    )
