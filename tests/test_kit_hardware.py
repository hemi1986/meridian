"""CPU-only contracts for assembled, dimensioned kit props."""

import tempfile
import unittest
from pathlib import Path

import jsonschema
import numpy as np

from meridian.breakdown import breakdown
from meridian.design import design
from meridian.forge import Prop
from meridian.io import read, write, write_yaml
from meridian.kit import Kit, build_prop, kit_library, kit_schema
from meridian.motion import pose
from meridian.sourcing import acquire

EXAMPLE = Path(__file__).resolve().parents[1] / "fixtures/hardware"


class HardwareKit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_cart_fit_includes_handle_and_preserves_rolling_contact(self):
        file = self.root / "cart.kit.yaml"
        source = kit_library("cart", file)["recipe"]
        schema = kit_schema()
        jsonschema.validate(source, schema)
        width = 0.9
        wanted = dict(width=width, height=0.875, depth=0.51)
        result = build_prop(file, self.root / "one.mprop", sizes=wanted)
        np.testing.assert_allclose(result["size_m"], [width, 0.875, 0.51], atol=1e-6)
        self.assertAlmostEqual(result["parameters"]["width"], 0.826, places=6)
        np.testing.assert_allclose(result["links_m"]["posts"], [0.82 - 0.112 - 0.0024] * 4)
        again = build_prop(file, self.root / "two.mprop", need=wanted)
        self.assertEqual(result["sha256"], again["sha256"])
        self.assertEqual(read(file), source)
        kit = Kit.model_validate(dict(source, parameters=result["parameters"]))
        matrices, anchors = kit.layout()
        self.assertEqual(len(matrices["wheels"]), 4)
        self.assertAlmostEqual(anchors["contact"].pos[1], 0)
        self.assertAlmostEqual(anchors["grip"].pos[0] + 0.009, width - 0.826 / 2)
        for wheel, (bottom, top) in zip(matrices["wheels"], kit.spans(matrices)["posts"], strict=True):
            np.testing.assert_allclose(wheel[[0, 2], 3], bottom[[0, 2]])
            np.testing.assert_allclose(bottom[[0, 2]], top[[0, 2]])
        np.testing.assert_allclose(pose(anchors["grip"])[:3, :3], matrices["handle"][0][:3, :3], atol=1e-6)

    def test_fallen_cart_uses_final_dimensions_and_keeps_anchor_frames(self):
        library = kit_library()
        self.assertEqual(library["components"]["tray"]["sockets"]["right"]["rot"][1], 90)
        path = EXAMPLE / "Wagen.kit.yaml"
        size = dict(width=0.9, depth=0.51, height=0.875)
        upright = build_prop(path, self.root / "up.mprop", sizes=size)
        flat = build_prop(
            path, self.root / "flat.mprop", sizes=dict(width=0.9, height=0.51, depth=0.875), rest_on="back"
        )
        self.assertEqual(upright["parameters"], flat["parameters"])
        self.assertEqual(flat["sizing"]["depth"]["param"], "shelf")
        self.assertEqual(flat["lower"][1], 0)
        a, b = (Prop(result["file"]) for result in [upright, flat])
        r = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
        shift = [-0.037, 0.255, 0.4375]
        np.testing.assert_allclose(b.v[:, :3], a.v[:, :3] @ r.T + shift, atol=1e-6)
        np.testing.assert_allclose(b.v[:, 3:6], a.v[:, 3:6] @ r.T, atol=1e-6)
        for key in a.info.anchors:
            p, q = pose(a.info.anchors[key]), pose(b.info.anchors[key])
            np.testing.assert_allclose(q[:3, 3], r @ p[:3, 3] + shift, atol=1e-6)
            np.testing.assert_allclose(q[:3, :3], r @ p[:3, :3], atol=1e-6)

    def test_hinged_pad_and_perforated_head(self):
        source = kit_library("bench")["recipe"]

        def angle(deg):
            obj = Kit.model_validate(dict(source, parameters={**source["parameters"], "tilt": deg}))
            return obj.layout()[1]

        low, high = angle(0), angle(25)
        self.assertEqual(low["hinge"], high["hinge"])
        self.assertEqual(low["centre"], high["centre"])
        self.assertGreater(high["rest"].pos[1], low["rest"].pos[1] + 0.1)
        file = EXAMPLE / "Leuchte.kit.yaml"
        product = build_prop(file, self.root / "light.mprop", sizes={"height": 1.68})
        self.assertAlmostEqual(product["size_m"][1], 1.68, places=5)
        mesh = Prop(product["file"])
        # Orthographic ray through the centre of an unused aperture in local head coordinates.
        frame = pose(mesh.info.anchors["head"])
        eye = mesh.info.anchors["eye"].pos
        tri = ((mesh.v[:, :3] - eye) @ frame[:3, :3])[mesh.f]
        z = tri[:, :, 2]
        tri = tri[(z.min(axis=1) <= 0.05) & (z.max(axis=1) >= -0.05)]
        a = tri[:, :, :2]
        b = np.roll(a, -1, axis=1)
        side = a[:, :, 0] * b[:, :, 1] - a[:, :, 1] * b[:, :, 0]
        self.assertFalse(np.any((side.min(axis=1) > 1e-10) | (side.max(axis=1) < -1e-10)))

    def test_reject_ambiguous_connections_and_impossible_fit(self):
        for label, change, error in [
            ("socket", lambda d: d["parts"]["wheels"].update(socket="absent"), "unknown socket"),
            ("count", lambda d: d["links"]["posts"]["end"].update(socket="foot-left-*"), "equally many"),
            ("instance", lambda d: d["anchors"]["hub"].update(instance=4), "outside 4"),
            ("wrong", lambda d: d["sizing"].update(width="swivel"), "independent sizing"),
            ("slot", lambda d: d["parts"]["wheels"]["accents"].update(tread="tyre"), "unknown accent"),
        ]:
            with self.subTest(label=label):
                recipe = kit_library("cart")["recipe"]
                change(recipe)
                path = self.root / (label + ".kit.yaml")
                out = path.with_suffix(".mprop")
                write_yaml(path, recipe)
                with self.assertRaisesRegex(ValueError, error):
                    build_prop(path, out, sizes={"width": 0.92})
                self.assertFalse(out.exists())

    def test_multiple_sizes_from_one_catalog_offer_are_portable(self):
        text = self.root / "Board.md"
        write(
            text,
            """# Depot
Raum 8 x 7 x 4 m.
| Sekunden | Einstellung |
| --- | --- |
| 0–2 | Schmalwagen und Breitwagen. |
""",
        )
        guide = self.root / "Regie.yaml"
        slots = {
            name: dict(words=[name], need=dict(function="rolling-cart", size_m=dict(width=w)))
            for name, w in [("schmalwagen", 0.6), ("breitwagen", 1.01)]
        }
        write_yaml(guide, dict(version=1, setting="interior", density="bare", props=slots))
        plan = breakdown(text, self.root / "plan", guide=guide)
        picked = acquire(plan["report"], self.root / "built", catalog=[EXAMPLE / "Katalog.yaml"])
        self.assertTrue(picked["ready"])
        locked = read(picked["report"])
        self.assertEqual(set(locked["selections"]), set(slots))
        self.assertEqual(len(set(locked["selections"].values())), 2)
        for k, slot in slots.items():
            info = locked["objects"][k]["model"]
            self.assertAlmostEqual(info["size_m"][0], slot["need"]["size_m"]["width"], places=5)
        self.assertEqual(len(read(picked["catalog"])["models"]), 2)
        self.assertTrue(design(picked["report"], self.root / "draft", draft_only=True)["ok"])

    def test_ceiling_mount_needs_an_explicit_height(self):
        board = self.root / "suspension.md"
        write(
            board,
            """# Werkraum
Raum 7 x 8 x 4 m.
| Sekunden | Einstellung |
| --- | --- |
| 0–2 | Darüber hängt eine runde, mehrteilige Arbeitsleuchte mit einzelnen Fassungen. |
""",
        )
        plan = breakdown(board, self.root / "mount")
        selected = acquire(plan["report"], self.root / "mounted", catalog=[EXAMPLE / "Katalog.yaml"])
        self.assertEqual(selected["selected"], {"arbeitsleuchte": "suspended-lamp"})
        self.assertEqual(selected["needs_placement"], {"arbeitsleuchte": ["suspended"]})
        self.assertFalse(selected["ready"])

    def test_credits_do_not_become_props(self):
        text = self.root / "story.md"
        write(
            text,
            """# Test
Raum 7 x 8 x 4 m.
## Bildnachweise
- Die Dampfpumpe, das Segelboot und ein Ventilator.
### Rechte
Ein rostiger Bohrkopf.
## Regie
Objekte: Zinkwanne
| Sekunden | Einstellung |
| --- | --- |
| 0–2 | An einem umgekippten Instrumentenwagen vorbei zur Tür. |
""",
        )
        data = read(breakdown(text, self.root / "plan")["report"])
        self.assertEqual(set(data["missing"]), {"instrumentenwagen", "zinkwanne"})
        self.assertEqual(data["shots"][0]["line"], 11)
        self.assertEqual(data["shots"][0]["subjects"], ["instrumentenwagen"])
