"""Editable first checks from the director's cues, before seeing any render or fitted samples."""

from collections import Counter, defaultdict

from .proof import Proof
from .spec import Pose


def held_poses(shots, opening):
    """In local set time, emit the cue endpoints and the exact holds between them."""
    moves = defaultdict(list)
    for row in shots:
        for action in row["actions"]:
            moves[action["object"]].append(action)
    end = shots[-1]["local"][1]
    for obj in sorted(opening.keys() | moves.keys()):
        previous = opening.get(obj, Pose())
        start = 0
        for action in moves[obj]:
            left, right = action["local"]
            yield start, left + 1, obj, previous
            start = right
            previous = Pose(pos=action["pos"], rot=action["rot"])
        yield start, end, obj, previous


def runs(shots):
    """Map intervals back to the edit without testing through shots in other sets."""
    first = shots[0]["local"][0]
    offset = shots[0]["film"][0] - first
    for shot in shots[1:]:
        left = shot["local"][0]
        shift = shot["film"][0] - left
        if shift != offset:
            yield first, left, offset
            first, offset = left, shift
    yield first, shots[-1]["local"][1], offset


def light_levels(shots, circuits):
    """Only assert constant levels and the endpoints of authored fades."""
    for name, value in sorted(circuits.items()):
        start = 0
        for shot in shots:
            for switch in sorted(shot["switches"], key=lambda q: q["local"]):
                if switch["circuit"] != name:
                    continue
                at = switch["local"]
                stop = at
                if switch["curve"] == "linear":
                    # A fade begins no earlier than the start of this shot.
                    stop = min(at, max(start, shot["local"][0]) + 1)
                if start < stop:
                    yield start, stop, name, value
                start, value = at, switch["level"]
        yield start, shots[-1]["local"][1], name, value


def responses(shots, state):
    """Where the two neighbours belong to the same take, inspect the emission too."""
    for circuit, objects in sorted(state.get("emitters", {}).items()):
        if not objects:
            continue
        level = state["lights_in"][circuit]
        for shot in shots:
            a, b = shot["film"]
            cues = sorted((s for s in shot["switches"] if s["circuit"] == circuit), key=lambda q: q["film"])
            for i, cue in enumerate(cues):
                before, level = level, cue["level"]
                n = cue["film"]
                if before == level or cue["curve"] != "step" or not a < n < b - 1:
                    continue
                if i + 1 < len(cues) and (cues[i + 1]["film"] <= n + 1 or cues[i + 1]["curve"] == "linear"):
                    continue
                for target in objects:
                    yield target, n, "rise" if level > before else "fall", shot.get("reflector")


def propose(report):
    """Write conservative hypotheses. Nothing here inspects solved poses, proxies or pixels."""
    rows = report["shots"]
    by_world = defaultdict(list)
    tests = []
    measured = 0
    omitted = 0
    if report["frames"] > 5_000_000:
        return None, dict(reason="edit exceeds proof limit. Split it into shorter tests")

    def add(prefix, name, first, last, **rule):
        nonlocal measured, omitted
        if len(tests) >= 256 or measured + last - first > 2_000_000:
            omitted += 1
            return
        measured += last - first
        tests.append(dict(id=f"{prefix}-{len(tests) + 1:03}-{name}"[:48], start=first, stop=last, **rule))

    for row in rows:
        by_world[row["world"]].append(row)
        for action in row["actions"]:
            if action.get("passage"):
                target = action["object"]
                a, b = action["film"]
                spec = action["passage"]
                if (b - a + 1) * spec.get("substeps", 1) * len(spec["against"]) > 2_000_000:
                    omitted += 1
                else:
                    add("weg", target, a, b + 1, kind="passage", target=target, **spec)
        first, last = row["film"]
        center = (first + last - 1) // 2
        name = row["target"].partition(":")[0]
        # At least one visible pixel in a centre-shutter mask and at least one
        # non-black part of that subject. A silhouette or cutaway needs editing.
        add("sicht", name, center, center + 1, kind="picture", metric="area", minimum=1e-8, mask=name)
        add(
            "tonwert",
            name,
            center,
            center + 1,
            kind="picture",
            metric="luma",
            percentile=95,
            minimum=0.02,
            mask=name,
        )

        # A proposed focus pull needs both endpoint accuracy and a visible
        # distinction in depth. A small/closed iris can satisfy just the first.
        focus = row.get("focus")
        if focus:
            far = focus["target"]
            near = focus.get("source")
            if near and near != far:
                for tick, sharp, blurred in ((first, near, far), (last - 1, far, near)):
                    add(
                        "scharf",
                        sharp.split(":")[0],
                        tick,
                        tick + 1,
                        kind="focus",
                        target=sharp,
                        maximum=0.5,
                    )
                    add(
                        "unscharf",
                        blurred.split(":")[0],
                        tick,
                        tick + 1,
                        kind="focus",
                        target=blurred,
                        minimum=0.75,
                    )
            else:
                start = last - 1 if focus.get("window") else first
                add("scharf", far.split(":")[0], start, last, kind="focus", target=far, maximum=0.5)

    for name, shots in by_world.items():
        state = report["sets"][name]
        spans = list(runs(shots))
        for emitter, frame, direction, reflector in responses(shots, state):
            add(
                "licht",
                emitter,
                frame - 1,
                frame + 2,
                kind="response",
                mask=emitter,
                children=False,
                direction=direction,
            )
            if reflector:
                add(
                    "reflex",
                    emitter,
                    frame - 1,
                    frame + 2,
                    kind="response",
                    mask=emitter,
                    children=False,
                    direction=direction,
                    reflection=reflector,
                )
        for lo, hi, circuit, value in light_levels(shots, state["lights_in"]):
            for a, b, offset in spans:
                if max(lo, a) < min(hi, b):
                    add(
                        "pegel",
                        circuit,
                        max(lo, a) + offset,
                        min(hi, b) + offset,
                        kind="circuit",
                        circuit=circuit,
                        minimum=max(0, value - 1e-6),
                        maximum=value + 1e-6,
                    )
        for lo, hi, target, expected in held_poses(shots, state["state_in"]):
            for a, b, offset in spans:
                if max(lo, a) < min(hi, b):
                    left, right = max(lo, a) + offset, min(hi, b) + offset
                    for label, metric, eps in (
                        ("ort", "translation_error_m", 0.001),
                        ("lage", "rotation_error_deg", 0.02),
                    ):
                        add(
                            label,
                            target,
                            left,
                            right,
                            kind="pose",
                            target=target,
                            expected=expected,
                            metric=metric,
                            maximum=eps,
                        )
    summary = dict(
        draft=True, proposed=len(tests), omitted=omitted, kinds=dict(Counter(t["kind"] for t in tests))
    )
    if not tests:
        return None, summary
    doc = dict(
        version=1,
        draft=True,
        frames=report["frames"],
        fps=report["fps"],
        cuts=[r["film"][0] for r in rows[1:]],
        checks=tests,
    )
    Proof.model_validate(doc)
    return doc, summary
