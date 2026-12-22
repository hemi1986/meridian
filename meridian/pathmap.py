"""Metered XZ sections of real unbatched geometry for the CPU passage report."""

from html import escape
from math import ceil, log10

import numpy as np
from scipy.spatial import ConvexHull, QhullError


def section(body, transform, level):
    """Intersect the triangle soup with a single horizontal half-open plane."""
    r, p = transform[:3, :3], transform[:3, 3]
    height = body.v @ r[1] + p[1] - level
    for start in range(0, len(body.f), 32768):
        faces = body.f[start : start + 32768]
        above = height[faces] > 0
        pick = np.any(above, axis=1) & ~np.all(above, axis=1)
        if not pick.any():
            continue
        selected = faces[pick]
        crossed = above[pick] != np.roll(above[pick], -1, axis=1)
        a = selected[crossed]
        b = np.roll(selected, -1, axis=1)[crossed]
        f = height[a] / (height[a] - height[b])
        lines = body.v[a] * (1 - f[:, None]) + body.v[b] * f[:, None]
        yield (lines @ r[[0, 2]].T + p[[0, 2]]).reshape(-1, 2, 2)


def pathmap(passage, number):
    """A top-down diagnostic. Contact tests themselves use all three dimensions."""
    rule = passage.rule
    time, poses = passage.snapshot
    focus = passage.parts[rule.target]
    m = poses[rule.target]
    pts = focus.v @ m[:3, :3].T + m[:3, 3]
    y = rule.section_m
    if y is None:
        y = (pts[:, 1].min() + pts[:, 1].max()) * 0.5
    footprint = pts[:, [0, 2]]
    track = np.array(passage.track)
    extent = np.vstack((footprint, track))
    lo, hi = extent.min(axis=0), extent.max(axis=0)
    centre = (hi + lo) / 2
    # Leave margins for obstacles, not for the extent of the entire world.
    scale = min(730 / max(hi[0] - lo[0], 0.1), 239 / max(hi[1] - lo[1], 0.1))
    spacing = 10.0 ** ceil(log10(27.5 / scale))
    if scale * spacing > 180:
        spacing *= 0.2
    elif scale * spacing > 95:
        spacing *= 0.5

    def px(xz):
        return (xz - centre) * scale + [460, 201]

    def path(coords):
        return " ".join(f"{x:.1f},{z:.1f}" for x, z in px(coords))

    clip = f"field-{number}"
    alarm = "#ff9665"
    normal = "#82dbca"
    witness = passage.hits[0] if passage.hits else None
    status = alarm if witness else normal
    label = "Kontakt" if witness else "Freie Fahrt"
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" class="map" role="img" viewBox="0 0 920 398">',
        f"<title>{escape(rule.id)} · {escape(rule.target)} · {label}</title>",
        '<rect width="920" height="398" fill="#0c151c"/>',
        f'<defs><clipPath id="{clip}"><rect x="1" y="46" width="918" height="309"/></clipPath></defs>',
        f'<g clip-path="url(#{clip})">',
        '<g stroke="#20323c" stroke-width="1">',
    ]
    step = spacing * scale
    x, z = px(np.zeros(2)) % step
    for i in np.arange(x, 920, step):
        lines.append(f'<path d="M{i:.1f} 0v398"/>')
    for j in np.arange(z, 398, step):
        lines.append(f'<path d="M0 {j:.1f}h920"/>')
    lines.append("</g>")
    try:
        border = footprint[ConvexHull(footprint).vertices]
        lines.append(f'<polygon points="{path(border)}" fill="#48c2b9" opacity=".14" stroke="#71b4ac"/>')
    except QhullError:
        pass
    truncated = False
    for name in [*rule.against, rule.target]:
        color = "#9aafbd"
        if witness and witness["obstacle"] == name:
            color = alarm
        if name == rule.target:
            color = normal
        strokes = []
        for spans in section(passage.parts[name], poses[name], y):
            screen = px(spans)
            visible = (screen.min(1) < [920, 356]).all(1) & (screen.max(1) > [0, 45]).all(1)
            for (x1, y1), (x2, y2) in screen[visible]:
                if len(strokes) >= 5000:
                    truncated = True
                    break
                strokes.append(f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}")
        if strokes:
            lines.append(
                f'<path stroke="{color}" stroke-width="1.7" fill="none" stroke-linecap="round" d="{"".join(strokes)}"><title>{escape(name)}</title></path>'
            )
    lines.append(
        f'<polyline points="{path(track)}" stroke="#eff8ee" stroke-width="1.8" stroke-dasharray="6 5" fill="none"/>'
    )
    for i in (0, -1):
        x, z = px(track[i])
        lines.append(
            f'<circle cx="{x:.2f}" cy="{z:.2f}" r="5" stroke="#f8f4dc" stroke-width="2.2" fill="#10181f"/>'
        )
    if witness:
        # Locate the offending surface pair independently of the section height.
        name = witness["obstacle"]
        for key, face in [(name, witness["obstacle_face"]), (rule.target, witness["face"])]:
            obj = passage.parts[key]
            m = poses[key]
            f = obj.f[np.searchsorted(obj.ids, face)]
            tri = obj.v[f] @ m[[0, 2], :3].T + m[[0, 2], 3]
            lines.append(
                f'<polygon stroke="#ffba59" fill="#fcb571" fill-opacity=".41" stroke-width="2" points="{path(tri)}"/>'
            )
        x, z = px(tri.mean(axis=0))
        lines.append(
            f'<circle cx="{x:.1f}" cy="{z:.1f}" r="15" fill="none" stroke="{alarm}" stroke-width="2.8"/>'
        )
    lines.append("</g>")
    tag = (
        f"{escape(rule.target)} · {escape(witness['obstacle'])}"
        if witness
        else f"{escape(rule.target)} · {len(rule.against)} Hindernisse"
    )
    lines.append('<g font-family="system-ui,sans-serif" font-size="17">')
    lines.append(f'<text x="21" y="30" fill="{status}">{label} · {tag}</text>')
    lines.append(
        f'<text x="899" y="30" text-anchor="end" fill="#c6d2d6">F{time:g} · Schnitt auf {y:.3f} m</text>'
    )
    lines.append(
        f'<text x="21" y="383" fill="#c9dbdf">X nach rechts · Z nach unten · Raster {spacing:g} m</text>'
    )
    caption = "Vereinfachte Kontur" if truncated else "Grundriss und Weg des Mittelpunkts"
    lines.append(f'<text x="899" y="383" text-anchor="end" fill="#8fabb9">{caption}</text></g></svg>')
    return "".join(lines)
