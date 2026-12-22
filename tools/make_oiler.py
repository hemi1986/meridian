"""An example external authoring step. Run python -m tools.make_oiler output.mprop."""

import argparse
from math import pi
from pathlib import Path

from meridian import forge
from meridian.generators import finishes as f
from meridian.generators import hardware as h
from meridian.geo import RX, RY, V, box, tr


def tin():
    """A 1 qt workshop tin, with folded edges, neck, a recessed label and numbered lot."""
    red, cream, ink = "9d3525", "e1ce9f", "253435"
    with tr(V(0, 0.088, 0), RX(-pi / 2)):
        h.casing(h.O, (0.122, 0.064, 0.169), f.ENAMEL, red, 0.011, 0.0023)
        for z in (-0.086, 0.086):
            h.casing(V(0, 0, z), (0.125, 0.067, 0.004), f.ZINC, "938a72", 0.012, 0.001)
        with tr(V(-0.033, 0, 0.088)):
            h.drum(0.019, 0, 0.002, f.STEELWORK, "737469", 32)
            h.drum(0.016, 0.002, 0.013, f.BRASS, "796850", 32)
            h.drum(0.013, 0.013, 0.0135, f.PHENOLIC, ink, 32)
            for i in range(3):
                h.torus(0.0164, 0.004 + i * 0.003, 0.00085, f.BRASS, "a48d65", 28, 5)
    for yaw in (0, pi):
        with tr(h.O, RY(yaw)):
            for y, height, color in (
                (0.126, 0.04, cream),
                (0.151, 0.003, cream),
                (0.101, 0.003, cream),
                (0.064, 0.056, ink),
            ):
                box(V(0, y, 0.03212), (0.099, height, 0.00023), f.ENAMEL, color)
            h.stamp((0, 0.127, 0.03228), "NORTH", 0.026, ink, 0.671)
            h.stamp((0, 0.082, 0.03228), "MOTOR OIL", 0.0117, cream)
            h.stamp((0, 0.058, 0.03228), "SAE 30", 0.019, cream)
            h.stamp((0, 0.022, 0.03221), "1 US QT   946 ML", 0.0067, cream)
            h.stamp((0.012, 0.161, 0.03224), "NO.  23  5  154", 0.0059, ink)


def make(path):
    return forge.make(
        path,
        tin,
        title="Workshop oil tin",
        anchors={
            "neck": {"pos": [-0.033, 0.1895, 0]},
            "label": {"pos": [0, 0.127, 0.03228]},
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    print(make(parser.parse_args().out))
