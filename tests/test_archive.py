"""Literal artwork, dependable coverage and physically measured desk details."""

import os
import string
import unittest
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
from test_engine import Sandbox

from meridian import geo
from meridian.artdirection import Guide, describe
from meridian.catalog import builder_sources, recipe
from meridian.design import design
from meridian.generators import archive
from meridian.generators import finishes as ft
from meridian.inscriptions import direction
from meridian.io import HOME, read, write, write_yaml
from meridian.print_check import inspect, label_mesh, measure, warnings
from meridian.render import Profile, Renderer
from meridian.scenery import choose
from meridian.surfaces import label


def analysis(*rows, guide=None, brief=""):
    doc = SimpleNamespace(shots=[SimpleNamespace(text=t) for t in rows])
    return describe(doc, brief, guide or Guide())


def mesh(part, **args):
    r = recipe("set." + part + "@1")
    return geo.build(r.build, 417, **r.schema(**args).model_dump())


class Literal(unittest.TestCase):
    def test_printed_subjects_are_not_instructions(self):
        for phrase in (
            "Mappe trägt die Aufschrift „Blitz im Wald“",
            "Akte mit dem Aufdruck »Blitz im Wald«",
            'Folder marked "Blitz im Wald"',
            "Dossier with the label “Blitz im Wald”",
            "Aufschrift «Blitz im Wald» auf der Mappe",
            "The label “Blitz im Wald” on the folder",
        ):
            a = analysis(phrase)
            self.assertEqual(a["inscriptions"], {"dossier": "Blitz im Wald"})
            self.assertEqual(set(a["words"]), {"dossier"})
            self.assertFalse(a["condition"]["storm"])
            self.assertEqual(a["setting"], "interior")
            self.assertFalse(a["review"])
        a = analysis("Nahaufnahme der Aktenmappe.", brief="Akte „KEINE LAMPE“")
        self.assertFalse(a["negatives"])
        self.assertEqual(a["inscriptions"]["dossier"], "KEINE LAMPE")
        for t in ("Er sagt „Kiste“.", 'A drawer marked "Lamp".', "Bleistift."):
            self.assertEqual(direction(t), t)

    def test_one_literal_across_cuts_and_no_silent_fallback(self):
        a = analysis("Mappe „Gru\u0308n 3“", "Dossier labeled “Grün 3”")
        self.assertEqual(a["inscriptions"], {"dossier": "Grün 3"})
        for rows, reason in (
            (["Akte „Plan A“", "Dossier „Plan B“"], "conflicting_inscriptions"),
            (['A folder marked "09" and a dossier marked "18"'], "conflicting_inscriptions"),
            (["Mappe „Bücher & 悪“", "Mappe „Bücher“"], "unsupported_inscription"),
            (["Mappe „Ein viel zu langer Schriftzug“"], "unsupported_inscription"),
            (["Mappe „<script>Haus</script>“"], "unsupported_inscription"),
        ):
            report = analysis(*rows)
            self.assertNotIn("inscriptions", report)
            self.assertEqual(report["review"][0]["issue"], reason)
            self.assertEqual(set(report["words"]), {"dossier"})
        for word in ("a" * 23, "Kein  Titel", " lab", "!"):
            with self.assertRaises(ValueError):
                archive.Dossier(inscription=word)
        for typ in (archive.Dossier, archive.Pencil):
            with self.assertRaises(ValueError):
                typ(close_detail=1)

    def test_negative_phrases_and_an_explicit_title(self):
        for phrase in (
            'Table. No folder labeled "Lamp".',
            "Auf dem Tisch liegt keine Aktenmappe „Ufer“. ",
            "Bleistift. Nicht die Mappe „Schloss“.",
            "Dossier without label “House”.",
            "Mappe ohne Aufschrift „Lampe“.",
        ):
            a = analysis(phrase)
            self.assertNotIn("inscriptions", a)
            self.assertFalse(a["words"].keys() & {"house", "lamp", "lake"})
        override = Guide(objects={"dossier": {"params": {"inscription": "Titel 2"}}})
        a = analysis("Tisch. Mappe „Titel 1“", guide=override)
        self.assertNotIn("inscriptions", a)
        self.assertEqual(a["review"][0]["issue"], "inscription_overridden")
        a = analysis("Aktenmappe „Titel 2“", guide=override)
        self.assertFalse(a["review"])
        blank = analysis("Schrank und Akte", guide=Guide(exclude=["dossier"]))
        self.assertEqual(blank["setting"], "archive")
        self.assertNotIn("dossier", choose(blank, Guide()))

    def test_archive_context_respects_the_story(self):
        g = Guide(setting="archive", density="rich")
        for text, expected in (
            ("Tisch.", {"dossier", "pencil"}),
            ("Buch auf dem Tisch.", {"ledger", "paper"}),
        ):
            a = analysis(text, guide=g)
            self.assertEqual(set(choose(a, g)) & {"ledger", "paper", "dossier", "pencil"}, expected)
        a = analysis("Akte ohne Bleistift.", guide=g)
        self.assertNotIn("pencil", choose(a, g))
        self.assertNotIn("dossier", analysis("Ein Aktenschrank.")["words"])


class Geometry(unittest.TestCase):
    def test_all_allowed_letters_have_outlines_and_their_own_case(self):
        data = {}
        for ch in string.digits + string.ascii_letters + "ÄÖÜäöüß&'#()+./-":
            shapes = archive.glyph(ch)
            self.assertTrue(shapes)
            data[ch] = tuple(p.tobytes() for p, f in shapes)
            for p, f in shapes:
                self.assertTrue(len(f) and np.isfinite(p).all())
                self.assertLess(float(np.max(abs(p[:, 0]))), 0.5)
            if ch in "ÖÜäÄöü":
                self.assertGreaterEqual(len(shapes), 3)
        for a, b in zip("AaOoUuBs", "ÄäÖöÜüßS", strict=True):
            self.assertNotEqual(data[a], data[b])
        self.assertGreater(len(archive.outlines("8")[0]), 2)
        for word in ("A", "B" * 22, "Straße 18", "ÄÖÜ"):
            _, width, h = archive.title_box(word)
            self.assertLessEqual(width, 0.14400001)
            self.assertGreater(h, 0.007)

    def test_repeatable_contacts_normals_and_materials(self):
        for part, args, kinds in (
            ("pencil", {}, {ft.PENCIL_PAINT, ft.SHAVED_WOOD}),
            ("dossier", {"inscription": "Schlüssel 17"}, {ft.FIBRE_PAPER, ft.BOOKCLOTH}),
        ):
            for wear in (0.0, 1.0):
                args.update(close_detail=True, wear=wear)
                v, f = mesh(part, **args)
                again = mesh(part, **args)
                np.testing.assert_array_equal(v, again[0])
                np.testing.assert_array_equal(f, again[1])
                self.assertAlmostEqual(float(v[:, 1].min()), 0, places=7)
                self.assertTrue(np.isfinite(v).all())
                np.testing.assert_allclose(np.linalg.norm(v[:, 3:6], axis=1), 1, atol=2e-6)
                self.assertTrue(kinds <= set(v[:, 11]))
                a, b, c = v[f, :3].transpose(1, 0, 2)
                n = v[f, 3:6].mean(1)
                self.assertTrue((np.einsum("ij,ij->i", np.cross(b - a, c - a), n) > 0).all())
                for k in kinds:
                    self.assertFalse(label(k).startswith("material["))
            plain = mesh(part)[0]
            self.assertFalse(kinds & set(plain[:, 11]))
        self.assertIn("generators/letterpress.py", builder_sources(archive.dossier))
        x = archive.label_anchors("Dr. Grün")
        self.assertLess(x["label_left"][0], x["label"][0])
        self.assertLess(x["label"][0], x["label_right"][0])


class Direction(Sandbox):
    def test_automatic_insert_across_both_aspects(self):
        output = self.root / "Set"
        cache = self.root / "cache"
        result = design(HOME / "fixtures/nah/Akte.md", output, cache=cache, name="kartei", preview_height=0)
        self.assertTrue(result["ok"])
        self.assertFalse(result["review"])
        plan = read(output / "design.json")
        self.assertEqual(plan["print_checks"], result["print_checks"])
        self.assertEqual(plan["targets"]["shot-003"], "pencil:tip")
        self.assertTrue(plan["prop_lighting"]["dossier"]["on_target"])
        self.assertTrue(plan["prop_neighbours"]["pencil"]["matched"])
        self.assertEqual(plan["prop_neighbours"]["pencil"]["side"], "right")
        self.assertEqual(plan["objects"]["dossier"]["params"]["wear"], 0.82)
        self.assertNotIn("ledger", plan["objects"])
        check = result["print_checks"]["shot-002"]
        self.assertEqual(check["inscription"], "Schlüssel 17")
        for k in ("landscape", "portrait"):
            self.assertEqual(check[k]["frames"], 48)
            self.assertGreater(check[k]["cap_px"], 30)
            self.assertLess(check[k]["blur_px"], 1)
            self.assertEqual(check[k]["obscured"], 0)
            self.assertFalse(check[k]["first_failures"])
        # A blocked ray and an extreme focus pull must actually trigger a warning.
        _, view = inspect(output, cache, plan)
        p = view.p
        ink = label_mesh(p.nodes["dossier"], check["inscription"])
        pose = p.rig.matrices(60)["dossier"]
        cam = p.rig.camera(60)

        def issues(scene, camera):
            return set(warnings(measure(scene, camera, pose, (1920, 1080), ink)))

        self.assertFalse(issues(view, cam))
        block = SimpleNamespace(trace=lambda o, r: (np.full(len(r), 0.17), None))
        self.assertIn("occluded", issues(block, cam))
        self.assertIn("defocus", issues(view, replace(cam, focus=0.11, aperture=0.025)))
        self.assertIn("small_print", issues(view, replace(cam, fov=100.0)))
        self.assertIn("cropped", issues(view, replace(cam, fov=6.0)))
        self.assertIn("orientation", issues(view, replace(cam, right=-cam.right, up=-cam.up)))

    def test_guide_precedence_and_no_flash_or_extra_prop(self):
        story = self.root / "Test.md"
        write(
            story,
            "# Kartei\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Aktenmappe mit dem Aufdruck „BLITZ Frau Nacht“ auf dem Tisch. |\n",
        )
        guide = self.root / "Guide.yaml"
        write_yaml(
            guide,
            dict(
                setting="interior",
                density="bare",
                objects={"dossier": {"params": {"inscription": "Grüße"}}},
            ),
        )
        output = self.root / "Set"
        result = design(
            story, output, guide=guide, cache=self.root / "cache", name="mappe", draft_only=True
        )
        self.assertTrue(result["ok"])
        plan = read(output / "design.json")
        self.assertEqual(plan["objects"]["dossier"]["params"]["inscription"], "Grüße")
        self.assertEqual(plan["analysis"]["condition"]["light"], "day")
        self.assertIsNone(plan["weather"])
        self.assertEqual([x["issue"] for x in result["review"]], ["inscription_overridden"])
        self.assertIn("BLITZ Frau Nacht", plan["lenses"]["shot-001"]["note"])


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
class Camera(Sandbox):
    def test_real_ink_in_light_and_visible_pencil(self):
        self.story = dict(
            version=1,
            id="akten",
            title="Archiv",
            fps=24,
            seed=3321,
            environment=dict(sun=[0.41, 0.84, 0.13], sun_rgb=[2.6, 2.1, 1.7], fill=[0.12, 0.16, 0.17]),
            objects=[
                dict(
                    id="dossier",
                    asset="set.dossier@1",
                    params=dict(inscription="B8 Grüße", wear=0.97, close_detail=True),
                ),
                dict(id="pencil", asset="set.pencil@1", pos=[0.141, 0, 0], params=dict(close_detail=True)),
            ],
            shots=[
                dict(
                    id="insert",
                    frames=8,
                    note="Insert",
                    camera=dict(
                        keys=[
                            dict(t=t, eye=[0.032, 0.37, 0.068], aim=[0.032, 0.012, -0.019], fov=31)
                            for t in (0, 1)
                        ]
                    ),
                )
            ],
        )
        p = self.project()
        p.compile()
        self.assertTrue(
            {ft.PENCIL_PAINT, ft.SHAVED_WOOD, ft.FIBRE_PAPER} <= set(p.draws["@world"].v[:, 11])
        )
        with Renderer(p, Profile(216, 4, 64, 1024)) as r:
            image = r.frame(1, linear=True)
            self.assertTrue(np.isfinite(image).all())
            np.testing.assert_array_equal(image, r.frame(1, linear=True))
            self.assertGreater(float(image.std()), 0.01)
            v = p.nodes["dossier"].v
            ink = v[(v[:, 11] == ft.DIAL) & (np.abs(v[:, 1] - archive.TITLE[2]) < 1e-6), :3]
            q = np.array([p.rig.camera(1).project(pt, 16 / 9)[:2] for pt in ink]) * [384, 216]
            x, y = q.min(0).astype(int)
            u, w = q.max(0).astype(int)
            band = image[y:w, x:u, :3].mean(axis=-1)
            # Contrast in the centre of a cream label comes from real geometry.
            self.assertGreater(band.size, 240)
            self.assertLess(np.percentile(band, 12), np.percentile(band, 88) * 0.69)
