"""Independent use, order and cleanliness, followed by placement on the locked set."""

import tempfile
import unittest
from pathlib import Path
from typing import get_args

import numpy as np

from meridian.artdirection import Guide
from meridian.breakdown import breakdown
from meridian.catalog import recipe
from meridian.decor import Accents, Kind, Piece, resolve
from meridian.decor_layout import RADII, clear, footprint, rect
from meridian.design import design
from meridian.geo import build
from meridian.io import read, write_yaml

EXAMPLE = Path(__file__).resolve().parents[1] / "fixtures/rooms"


class DressingTest(unittest.TestCase):
    def test_upkeep_is_not_a_missing_prop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "story.md"
            script.write_text(
                "# Klinik\n\nSaubere, aufgeräumte Praxis. Ein Tisch. Zwei Fenster.\n\n"
                "| Zeit | Einstellung |\n|---|---|\n| 0–2 | Blick in den Raum. |\n",
                encoding="utf-8",
            )
            write_yaml(root / "guide.yaml", dict(setting="interior", architecture="plan"))
            report = read(breakdown(script, root / "plan", guide=root / "guide.yaml")["report"])
            self.assertTrue(report["ready"], report["missing"])
            self.assertNotIn("mug", report["objects"])
            self.assertEqual(report["dressing"]["soil"], 0)
            self.assertEqual(report["architecture"]["plan"]["damage"], 0)

    def test_upkeep_does_not_follow_density_or_age(self):
        def infer(text, **guide):
            return resolve(Guide(**guide), "interior", True, "", text)

        clean = infer("Eine saubere, vollgestellte Werkstatt.", wear=0.8)
        self.assertEqual((clean.use, clean.soil, clean.litter), ("workshop", 0, 0))
        self.assertGreater(clean.amount, 0.8)
        self.assertGreater(clean.disorder, 0.7)
        old = infer("Verlassene Pförtnerloge. Kein Telefon, kein Schutt.")
        self.assertEqual((old.use, old.litter, old.omit), ("office", 0, ["phone"]))
        self.assertGreater(old.soil, 0.6)
        spare = infer("Das Zimmer ist leer.")
        self.assertEqual((spare.amount, spare.litter), (0, 0))
        self.assertIsNone(infer("Cluttered store.", density="bare"))
        self.assertIsNone(infer("Abandoned ward.", dressing=False))
        for word, use in (
            ("Apartment", "home"),
            ("Clinic", "care"),
            ("Kiosk", "shop"),
            ("Rotunde", "neutral"),
        ):
            d = infer(word, dressing={"amount": 0.93, "soil": 0.0, "litter": 0.0, "disorder": 0.1})
            self.assertEqual((d.use, d.amount, d.soil, d.litter, d.disorder), (use, 0.93, 0, 0, 0.1))

    def test_all_recipes_produce_finite_geometry(self):
        draw = recipe("set.dressing@1").build
        for i, k in enumerate(get_args(Kind)):
            with self.subTest(piece=k):
                params = Accents(pieces=[Piece(kind=k, host="floor", pos=(0, 0, 0), seed=i)])
                v, f = build(draw, 33, **params.model_dump())
                self.assertGreater(len(f), 0)
                self.assertTrue(np.all(np.isfinite(v)))

    def test_main_set_and_pickup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = dict(preview_height=0, cache=root / "cache")
            source = EXAMPLE / "Storyboard.md"
            note = read(EXAMPLE / "Regie.yaml")
            write_yaml(root / "off.yaml", {**note, "dressing": False})
            for name, guide in (("bare", root / "off.yaml"), ("full", EXAMPLE / "Regie.yaml")):
                out = design(source, root / name, guide=guide, **args)
                self.assertTrue(out["staged"])
            before, after = [read(root / k / "shoot/stage.json")["sets"]["set"] for k in ("bare", "full")]
            self.assertNotIn("dressing", before)
            for key in ("placements", "surfaces"):
                self.assertEqual(before[key], after[key])
            data = after["dressing"]
            self.assertTrue({"phone", "board", "grit", "sheet"} <= data["counts"].keys())
            blocks = [footprint(p) for p in after["placements"].values()] + read(root / "full/venue.yaml")[
                "floor"
            ]["keep_clear"]
            for row in data["placements"]:
                if row["kind"] not in RADII:
                    continue
                x, _, z = row["pos"]
                size = 2 * row["scale"] * RADII[row["kind"]]
                b = rect(x, z, size, size)
                self.assertTrue(clear(b, blocks, 0.003))
                blocks.append(b)
            write_yaml(root / "new.yaml", {"version": 1, "shots": note["shots"]})
            pickup = design(
                source, root / "pickup", set_from=root / "full", guide=root / "new.yaml", **args
            )
            self.assertTrue(pickup["staged"])
            repeat = read(root / "pickup/shoot/stage.json")["sets"]["set"]
            self.assertEqual(after["signature"], repeat["signature"])
            self.assertEqual(data, repeat["dressing"])
