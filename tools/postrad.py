"""An example asset builder for agents. The emitted prefab uses only existing Meridian primitives.

Rebuild its checked-in example with
python -m tools.postrad --out fixtures/nordkai/studio/prefabs/postrad.yaml
"""

import argparse
import json
import math
from pathlib import Path

from meridian.assembly import Prefabs
from meridian.catalog import recipe
from meridian.io import write


def bicycle(paint="284337", bag="865337"):
    """Upright single-speed roadster, in metres. Pedal axle at y=.302. +X is forward."""
    steel, chrome, black, gold = "555a56", "b7b9b4", "252424", "ac864d"
    parts = []

    def xyz(values):
        return [round(x, 6) + 0.0 for x in values]

    def put(name, pos, params, rot=(0, 0, 0), asset="solid"):
        entry = dict(id=name, asset="kit." + asset + "@1")
        if parts:
            entry["attach"] = "crank"
            pos = (pos[0], pos[1] - 0.302, pos[2])
        if any(pos):
            entry["pos"] = xyz(pos)
        if any(rot):
            entry["rot"] = xyz(rot)
        entry["params"] = params
        parts.append(entry)

    def form(name, shape, center, size, color, surface="steelwork", rot=(0, 0, 0)):
        put(name, center, dict(shape=shape, size=xyz(size), color=color, surface=surface), rot)

    def ring(name, at, diameter, tube, color, surface="steelwork", rot=(0, 0, 0)):
        form(name, "torus", at, (diameter, diameter, tube), color, surface, rot)

    def rod(name, a, b, radius, color, surface="steelwork"):
        # Local cylinders point down +Z. This rotation maps the axis onto b-a.
        dx, dy, dz = (j - i for i, j in zip(a, b))
        length = math.dist(a, b)
        angles = (-math.degrees(math.asin(dy / length)), math.degrees(math.atan2(dx, dz)), 0)
        form(
            name,
            "cylinder",
            tuple((x + y) / 2 for x, y in zip(a, b)),
            (2 * radius, 2 * radius, length),
            color,
            surface,
            angles,
        )

    def curve(name, vertices, radius, color, surface="coat", sides=12):
        points = [xyz((x, y - 0.302, z)) for x, y, z in vertices]
        put(
            name,
            (0, 0.302, 0),
            dict(points=points, radius=radius, color=color, surface=surface, sides=sides),
            asset="cable",
        )

    def radial(cx, cy, z, r, t):
        return cx + r * math.cos(t), cy + r * math.sin(t), z

    crank = (0, 0.302, 0)
    rear = -0.451
    front = 0.665
    axle = 0.353
    rod("crank", (0, 0.302, -0.049), (0, 0.302, 0.049), 0.024, black)
    for k, x in [("front", front), ("rear", rear)]:
        hub = (x, axle, 0)
        ring(k + "-tyre", hub, 0.664, 0.042, black, "gum")
        ring(k + "-rim", hub, 0.621, 0.024, chrome)
        ring(k + "-liner", hub, 0.608, 0.008, steel)
        rod(k + "-barrel", (x, axle, -0.054), (x, axle, 0.054), 0.018, steel)
        rod(k + "-bolt", (x, axle, -0.083), (x, axle, 0.083), 0.0061, black)
        for tag, s in (("l", -1), ("r", 1)):
            rod(k + "-flange-" + tag, (x, axle, 0.032 * s), (x, axle, 0.038 * s), 0.029, chrome)
            rod(k + "-nut-" + tag, (x, axle, 0.061 * s), (x, axle, 0.077 * s), 0.012, chrome)
            ring(k + "-stripe-" + tag, (x, axle, 0.0194 * s), 0.655, 0.0051, "c3a86f", "gum")
        for i in range(32):
            # Two flanges and alternating crossed spokes.
            a = math.tau * i / 32
            s = 1 if i % 2 else -1
            r = radial(x, axle, s * 0.035, 0.024, a + (0.79 if i % 4 < 2 else -0.79))
            rod(f"{k}-spoke-{i}", r, radial(x, axle, 0, 0.309, a), 0.00103, "97928b", "steel")
        lo, hi = (0.44, 3.83) if k == "front" else (-0.28, 3.44)
        arc = [radial(x, axle, 0, 0.38, lo + (hi - lo) * i / 14) for i in range(15)]
        for side in (-1, 0, 1):
            curve(
                f"{k}-guard-{side + 1}",
                [(xx, yy, 0.016 * side) for xx, yy, z in arc],
                0.011,
                paint if side else "886734",
                "coat",
                10,
            )
        for i, s in enumerate((-1, 1)):
            for j, a in enumerate((lo + 0.17, hi - 0.18)):
                rod(
                    f"{k}-stay-{i}-{j}",
                    (x, axle, 0.057 * s),
                    radial(x, axle, 0.022 * s, 0.38, a),
                    0.0025,
                    steel,
                )

    # A lugged diamond frame. Split stays leave the entire wheel clear.
    seat = (-0.149, 0.854, 0)
    crown = (0.539, 0.79, 0)
    head = (0.494, 0.958, 0)
    for tag, a, b, r in [
        ("seat", crank, seat, 0.0156),
        ("down", crank, crown, 0.0171),
        ("rail", (-0.141, 0.831, 0), (0.505, 0.913, 0), 0.0141),
        ("head", (0.544, 0.777, 0), (0.49, 0.975, 0), 0.0215),
    ]:
        rod(tag, a, b, r, paint, "enamel")
    for tag, s in (("l", -1), ("r", 1)):
        a = (rear, axle, 0.057 * s)
        rod("base-" + tag, a, (0, 0.302, 0.032 * s), 0.011, paint, "enamel")
        rod("stay-" + tag, a, (-0.145, 0.84, 0.019 * s), 0.0085, paint, "enamel")
        curve(
            "fork-" + tag,
            [
                (front, axle, 0.051 * s),
                (0.612, 0.463, 0.048 * s),
                (0.559, 0.704, 0.046 * s),
                (0.537, 0.765, 0.029 * s),
            ],
            0.0128,
            paint,
        )
    rod("bridge", (0.543, 0.769, -0.049), (0.543, 0.769, 0.049), 0.017, chrome)
    for i, (a, b) in enumerate(
        [
            ((0.54, 0.797, 0), (0.535, 0.816, 0)),
            ((0.502, 0.932, 0), (0.497, 0.95, 0)),
            ((-0.14, 0.82, 0), (-0.149, 0.854, 0)),
        ]
    ):
        rod(f"lug-{i}", a, b, 0.023, gold, "brass")

    # Chain, cranks and pedals.
    ring("chainring", (0, 0.302, 0.065), 0.193, 0.012, chrome)
    ring("sprocket", (rear, axle, 0.065), 0.078, 0.009, steel)
    for i in range(5):
        rod(
            f"spider-{i}",
            (0, 0.302, 0.065),
            radial(0, 0.302, 0.065, 0.096, math.tau * i / 5),
            0.008,
            chrome,
        )
    for i, ang in enumerate((-0.24 + math.pi, -0.24)):
        s = 2 * i - 1
        rod(f"chain-{i}", (rear, axle + s * 0.041, 0.066), (0, 0.302 + s * 0.098, 0.066), 0.0042, black)
        end = radial(0, 0.302, 0.078 * s, 0.162, ang)
        rod(f"arm-{i}", (0, 0.302, 0.078 * s), end, 0.011, chrome)
        x, y, z = end
        rod(f"pedal-{i}", end, (x, y, 0.186 * s), 0.0065, steel)
        form(f"rubber-{i}", "casing", (x, y, 0.141 * s), (0.077, 0.025, 0.089), black, "gum")
        form(f"reflector-{i}", "box", (x, y, 0.187 * s), (0.05, 0.011, 0.003), "d39846", "enamel")
    rod("post", seat, (-0.173, 0.941, 0), 0.012, chrome)
    form("saddle", "ellipsoid", (-0.206, 0.974, 0), (0.207, 0.068, 0.186), bag, "leather")
    form("nose", "ellipsoid", (-0.106, 0.979, 0), (0.18, 0.049, 0.069), bag, "leather")
    for j in range(2):
        rod(f"spring-{j}", (-0.214, 0.908, -0.04 + 0.08 * j), (-0.23, 0.95, -0.04 + 0.08 * j), 0.014, black)
    rod("stem", head, (0.461, 1.083, 0), 0.0125, chrome)
    rod("clamp", (0.461, 1.083, 0), (0.546, 1.097, 0), 0.014, chrome)
    curve(
        "bars",
        [
            (0.29, 1.115, -0.306),
            (0.458, 1.125, -0.278),
            (0.53, 1.117, -0.194),
            (0.546, 1.097, 0),
            (0.53, 1.117, 0.194),
            (0.458, 1.125, 0.278),
            (0.29, 1.115, 0.306),
        ],
        0.011,
        chrome,
        "steel",
        16,
    )

    for i, s in enumerate((-1, 1)):
        rod(f"grip-{i}", (0.286, 1.115, 0.306 * s), (0.412, 1.124, 0.289 * s), 0.017, bag, "leather")
        rod(f"brake-{i}", (0.428, 1.121, 0.285 * s), (0.34, 1.07, 0.293 * s), 0.006, chrome)
    curve(
        "wire",
        [
            (0.421, 1.121, 0.28),
            (0.49, 1.06, 0.213),
            (0.714, 1.041, 0.071),
            (0.666, 0.856, 0.068),
            (0.547, 0.765, 0.052),
        ],
        0.0027,
        black,
    )
    form("bell", "ellipsoid", (0.454, 1.155, 0.274), (0.056, 0.041, 0.056), gold, "brass")
    rod("bell-pin", (0.454, 1.125, 0.274), (0.454, 1.143, 0.274), 0.011, steel)
    rod("light-strut", (0.518, 0.869, 0), (0.636, 0.831, 0), 0.007, chrome)
    form("light", "ellipsoid", (0.632, 0.875, 0), (0.122, 0.107, 0.107), black, "enamel")
    ring("trim", (0.679, 0.875, 0), 0.09, 0.011, chrome, rot=(0, 90, 0))
    form("optic", "ellipsoid", (0.682, 0.875, 0), (0.031, 0.084, 0.084), "ddcea9", "glass")

    # Parcel rack, pannier and two-legged parking stand.
    for i, s in enumerate((-1, 1)):
        rod(f"rack-{i}", (-0.723, 0.773, 0.074 * s), (-0.193, 0.773, 0.074 * s), 0.0063, steel)
        rod(f"brace-{i}", (rear, axle, 0.064 * s), (-0.625, 0.773, 0.074 * s), 0.0061, steel)
        rod(f"lug-back-{i}", (-0.268, 0.773, 0.074 * s), (-0.145, 0.822, 0.016 * s), 0.0055, steel)
        rod(f"prop-{i}", (-0.067, 0.31, 0.033 * s), (-0.129, 0.008, 0.148 * s), 0.0078, black)
    for i in range(6):
        x = -0.707 + 0.098 * i
        rod(f"basket-{i}", (x, 0.773, -0.074), (x, 0.773, 0.074), 0.0058, steel)
    form("case", "casing", (-0.47, 0.592, 0.149), (0.362, 0.325, 0.141), bag, "leather")
    form("flap", "casing", (-0.47, 0.694, 0.223), (0.376, 0.151, 0.02), "8c5430", "leather")
    # Bound edges and hammered keepers. The front sits on top of the flap.
    for j, x in enumerate((-0.648, -0.292)):
        rod(f"edge-{j}", (x, 0.635, 0.233), (x, 0.752, 0.233), 0.0028, "613922", "leather")
    for j, y in enumerate((0.628, 0.758)):
        rod(f"welting-{j}", (-0.648, y, 0.233), (-0.292, y, 0.233), 0.0028, "613922", "leather")
    # Tuck a folded cream dispatch into the front document sleeve.
    form("pocket", "casing", (-0.47, 0.509, 0.228), (0.175, 0.113, 0.021), "6d432e", "leather")
    form("envelope", "box", (-0.472, 0.570, 0.224), (0.154, 0.062, 0.005), "d4b481", "textile", (0, 0, -6))
    form("seal", "box", (-0.418, 0.579, 0.2265), (0.019, 0.016, 0.0018), "99482f", "enamel", (0, 0, -6))
    for j, x in enumerate((-0.549, -0.391)):
        rod(f"piping-{j}", (x, 0.464, 0.239), (x, 0.563, 0.239), 0.0014, "bd8d50", "fibre")
    rod("piping-base", (-0.548, 0.462, 0.239), (-0.392, 0.462, 0.239), 0.0014, "bd8d50", "fibre")
    curve(
        "carry",
        [
            (-0.551, 0.763, 0.156),
            (-0.534, 0.811, 0.16),
            (-0.462, 0.815, 0.156),
            (-0.403, 0.803, 0.143),
            (-0.391, 0.765, 0.149),
        ],
        0.009,
        "4e3120",
        "leather",
    )
    for j, x in enumerate((-0.587, -0.353)):
        form(f"strap-{j}", "casing", (x, 0.592, 0.236), (0.033, 0.331, 0.008), "4e3120", "leather")
        form(f"wrap-{j}", "casing", (x, 0.763, 0.153), (0.033, 0.009, 0.166), "4e3120", "leather")
        form(f"keeper-{j}", "box", (x, 0.576, 0.242), (0.039, 0.013, 0.007), "936238", "leather")
        for i, s in enumerate((-1, 1)):
            y = 0.618 + 0.021 * s
            rod(f"lug-x-{j}-{i}", (x - 0.022, y, 0.246), (x + 0.022, y, 0.246), 0.0035, gold, "brass")
            rod(
                f"lug-y-{j}-{i}",
                (x + s * 0.021, 0.596, 0.246),
                (x + s * 0.021, 0.639, 0.246),
                0.0035,
                gold,
                "brass",
            )
            rod(
                f"rivet-{j}-{i}",
                (x, 0.592 + s * 0.139, 0.239),
                (x, 0.592 + s * 0.139, 0.244),
                0.00395,
                gold,
                "brass",
            )
        for i in range(5):
            y = 0.526 + 0.026 * i
            rod(f"notch-{j}-{i}", (x, y, 0.239), (x, y, 0.2406), 0.00272, "1f120d", "gum")
        rod(f"pin-{j}", (x, 0.597, 0.246), (x, 0.621, 0.242), 0.003, chrome)
    put(
        "address",
        (-0.47, 0.704, 0.237),
        dict(
            size=[0.164, 0.061, 0.006],
            surface="enamel",
            color="b68631",
            ink="2c2013",
            labels=[dict(at=[0, 0], text="POST", height=0.029)],
        ),
        asset="panel",
    )
    form("tail", "ellipsoid", (-0.809, 0.541, 0), (0.034, 0.061, 0.06), "af211d", "enamel")
    rod("tail-pin", (-0.805, 0.541, 0), (-0.77, 0.534, 0), 0.009, black)
    return parts


def blueprint():
    rows = bicycle()
    Prefabs.model_validate(dict(version=1, prefabs={"roadster": rows}))
    for row in rows:
        recipe(row["asset"]).schema.model_validate(row["params"])
    text = [
        "# Created with tools.postrad. +X forward. Z faces the leather post bag.",
        "version: 1",
        "prefabs:",
        "  roadster:",
    ]
    for part in rows:
        text.append("    - " + json.dumps(part, separators=(", ", ": ")))
    return "\n".join(text) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    write(cli.parse_args().out, blueprint())
