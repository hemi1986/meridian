"""Insert shots, wear and the boundary between the tabletop and its dressing."""

import os
import unittest

import numpy as np
from test_engine import Sandbox

from meridian import geo
from meridian.artdirection import Guide, drink_cue, insert_targets, mentions
from meridian.catalog import builder_sources, recipe
from meridian.generators import finishes as ft
from meridian.generators.atelier import CROCKS
from meridian.io import digest, read, write, write_yaml
from meridian.pacing import window
from meridian.render import Profile, Renderer
from meridian.surfaces import label


def mesh(part, seed=4703, **fields):
    r = recipe(f"set.{part}@1")
    return geo.build(r.build, seed, **r.schema(**fields).model_dump())


def inserts(text, **options):
    guide = Guide(**options)
    seen, miss, _ = mentions(text)
    return insert_targets(guide, "shot-001", text, seen, miss, set(guide.exclude))


class Stock(unittest.TestCase):
    def assert_faces(self, v, f):
        self.assertTrue(np.isfinite(v).all())
        np.testing.assert_allclose(np.linalg.norm(v[:, 3:6], axis=1), 1.0, atol=0.000001)
        i = f[v[f[:, 0], 11] >= ft.JOINERY]
        self.assertGreater(len(i), 20)
        a, b, c = v[i, :3].transpose(1, 0, 2)
        n = v[i, 3:6].mean(1)
        self.assertTrue((np.einsum("ij,ij->i", np.cross(b - a, c - a), n) > 0).all())
        self.assertAlmostEqual(v[:, 1].min(), 0, places=7)

    def test_existing_recipes_are_stable_without_a_close_shot(self):
        for kind in ("crock", "ledger", "table"):
            r = recipe(f"set.{kind}@1")
            args = r.schema().model_dump()
            self.assertNotIn("close_detail", args)
            self.assertNotIn("drink", args)
            self.assertIn("generators/closeups.py", builder_sources(r.build))
            old = mesh(kind)
            off = mesh(kind, close_detail=False)
            self.assertLess(float(old[0][:, 11].max()), ft.JOINERY)
            for x, y in zip(old, off, strict=True):
                np.testing.assert_array_equal(x, y)
        for k in range(ft.JOINERY, ft.BOOKCLOTH + 1):
            self.assertFalse(label(k).startswith("material["))

    def test_foot_joint_and_wood_stay_on_the_right_plane(self):
        for form in ("metal", "timber"):
            for width, depth, height in ((1.1, 0.56, 0.25), (1.83, 0.87, 0.82), (4.2, 1.5, 1.35)):
                v, f = mesh(
                    "table",
                    close_detail=True,
                    joinery=form,
                    width=width,
                    depth=depth,
                    height=height,
                    wear=1,
                    wet=0.43,
                )
                self.assert_faces(v, f)
                q = v[v[:, 11] == ft.JOINERY]
                self.assertNotIn(ft.PUDDLE, v[:, 11])
                self.assertNotIn(ft.PUDDLE, q[:, 11])
                self.assertLessEqual(np.abs(q[:, 0]).max(), width / 2 + 1e-6)
                self.assertLessEqual(np.abs(q[:, 2]).max(), depth / 2 + 1e-6)
                self.assertAlmostEqual(v[:, 1].max(), height, places=6)
                np.testing.assert_allclose(q[:, 6] % 4, 2.0, atol=1.0e-5)
                np.testing.assert_allclose(q[:, 7] % 4, 1.43, atol=6.0e-5)
                if form == "timber":
                    tongue = v[(v[:, 11] == ft.HARDWOOD) & (v[:, 1] > height - 0.002)]
                    self.assertAlmostEqual(height - tongue[:, 1].max(), 0.0012, places=6)

    def test_fractures_and_meniscus_meet_the_wall_without_an_annular_gap(self):
        for shape, (r, h, _, neck) in CROCKS.items():
            for scale, wear in ((0.4, 0.0), (2.4, 1.0)):
                with self.subTest(shape=shape, scale=scale):
                    v, f = mesh(
                        "crock",
                        shape=shape,
                        scale=scale,
                        surface="porcelain",
                        close_detail=True,
                        liquid=True,
                        wear=wear,
                    )
                    self.assert_faces(v, f)
                    wet = v[v[:, 11] == ft.DRINK]
                    clay = v[v[:, 11] == ft.GLAZE]
                    expected = (r * neck - min(0.0052, r * neck * 0.245)) * scale
                    self.assertNotIn(ft.PUDDLE, v[:, 11])
                    self.assertIn(ft.BISCUIT, v[:, 11])
                    self.assertAlmostEqual(float(wet[:, 1].min()), (h - 0.013) * scale, places=6)
                    rim = wet[wet[:, 1] == wet[:, 1].max()]
                    np.testing.assert_allclose(np.hypot(rim[:, 0], rim[:, 2]), expected, atol=1.0e-6)
                    points = clay[np.isclose(clay[:, 1], rim[0, 1], atol=1.0e-7)]
                    self.assertEqual(len(points), len(rim))
                    np.testing.assert_allclose(points[:, :3], rim[:, :3], atol=1.0e-7)
                    self.assertAlmostEqual(float(v[:, 1].max()), h * scale, places=6)
                    self.assertEqual(bool((clay[:, 6] > 0.5).any()), wear > 0)

    def test_coffee_caps_and_dry_pages(self):
        v, f = mesh("crock", shape="mug", drink="coffee")
        self.assert_faces(v, f)
        self.assertEqual(set(v[v[:, 11] == ft.DRINK, 7]), {1.0, 3.0})
        t, g = mesh("crock", shape="mug", drink="tea", surface="enamel")
        self.assert_faces(t, g)
        self.assertNotIn(ft.GLAZE, t[:, 11])
        self.assertEqual(set(t[t[:, 11] == ft.DRINK, 7]), {2.0})
        for conflict in [dict(liquid=False), dict(close_detail=False)]:
            with self.assertRaisesRegex(ValueError, "drink requires"):
                mesh("crock", shape="mug", drink="tea", **conflict)
        v, f = mesh("ledger", count=2, close_detail=True)
        self.assert_faces(v, f)
        self.assertIn(ft.BOOKCLOTH, v[:, 11])
        self.assertIn(ft.LEAVES_EDGE, v[:, 11])
        v2, f2 = mesh("ledger", count=2, close_detail=True)
        np.testing.assert_array_equal(v, v2)
        np.testing.assert_array_equal(f, f2)

    def test_insert_requires_a_positive_unambiguous_cue(self):
        self.assertEqual(inserts("Nahe an einer Tasse."), dict(mug="mug", table="table"))
        self.assertEqual(inserts("Close-up of the book, no cup."), dict(ledger="ledger", table="table"))
        self.assertFalse(inserts("A table and a book. No close-up."))
        self.assertFalse(inserts("Ein Buch in Nahaufnahme.", auto_closeups=False))
        self.assertNotIn("auto_closeups", Guide().model_dump())
        self.assertFalse(inserts("Keine Nahaufnahme der Tasse."))
        self.assertFalse(inserts("Der Tisch liegt nahe der Wand."))
        self.assertFalse(inserts("Close the door over the table."))
        self.assertFalse(inserts("A detailed table. Not a close-up."))
        self.assertEqual(inserts("Close on the cup."), dict(mug="mug", table="table"))
        self.assertFalse(inserts("A close-up of the book.", shots={"shot-001": dict(target="lamp")}))
        self.assertFalse(
            inserts("Detail der Tasse.", objects=dict(mug=dict(params=dict(close_detail=False))))
        )
        self.assertEqual(inserts("Detail der Tasse.", objects=dict(mug=dict(on="drawers"))), {"mug": "mug"})
        self.assertEqual(
            inserts(
                "Nahaufnahme.",
                objects=dict(other=dict(kind="mug", on="desk"), desk=dict(kind="table")),
                shots={"shot-001": dict(target="other:rim")},
            ),
            {"other": "mug", "desk": "table"},
        )
        for text in (
            "An empty coffee cup.",
            "Tasse ohne Kaffee.",
            "A table with coffee.",
            "Die Kaffeetasse.",
            "Keine Tasse mit Tee.",
            "The cup. A tray with coffee.",
            "Eine Tasse neben dem Teller mit Kaffee.",
            "No tea in the cup.",
            "Tea in the room. A mug.",
            "Die Tasse mit Kaffee und eine Tasse mit Tee.",
        ):
            self.assertIsNone(drink_cue(text))
        self.assertEqual(drink_cue("Die Tasse mit Tee"), "tea")
        self.assertEqual(drink_cue("Black coffee in the mug."), "coffee")
        self.assertEqual(drink_cue("A cup of tea."), "tea")
        self.assertEqual(drink_cue("No tray. A cup of hot tea."), "tea")
        self.assertEqual(drink_cue("Eine Tasse mit heißem Kaffee."), "coffee")
        self.assertEqual(drink_cue("Schwarztee in der Tasse."), "tea")


class Direction(Sandbox):
    def design(self, prose, options):
        board = self.root / "Table.md"
        guide = self.root / "Guide.yaml"
        out = self.root / "set"
        write(board, "# Kaffeepause\n\n| Zeit | Bild |\n| --- | --- |\n" + prose + "\n")
        write_yaml(guide, dict(setting="archive", density="bare", seed=57420, **options))
        result = self.cli(0, "design", board, "--guide", guide, "--preview-height", "0", "--out", out)
        self.assertTrue(result["staged"])
        return read(out / "design.json")

    def test_story_continuity_and_filled_cup(self):
        report = self.design(
            "| 0–1 | Nahaufnahme der Tasse mit Kaffee. |\n| 1–2 | Die Kamera schaut zum Buch. |",
            dict(objects=dict(table=dict(params=dict(joinery="timber")))),
        )
        items = report["objects"]
        self.assertTrue(items["mug"]["params"]["liquid"])
        self.assertEqual(items["mug"]["params"]["drink"], "coffee")
        self.assertTrue(items["table"]["params"]["close_detail"])
        self.assertNotIn("close_detail", items["ledger"]["params"])
        self.assertEqual(
            report["analysis"]["close_detail_shots"], {"table": ["shot-001"], "mug": ["shot-001"]}
        )

    def test_guide_wins_and_steel_does_not_turn_into_wood(self):
        report = self.design(
            "| 0–1 | Close-up on a cup of tea. |",
            dict(
                objects=dict(
                    table=dict(params=dict(surface="steelwork")), mug=dict(params=dict(liquid=False))
                )
            ),
        )
        items = report["objects"]
        self.assertTrue(items["mug"]["params"]["close_detail"])
        self.assertNotIn("drink", items["mug"]["params"])
        self.assertFalse(items["mug"]["params"]["liquid"])
        self.assertNotIn("close_detail", items["table"]["params"])
        self.assertEqual(items["table"]["params"]["surface"], "steelwork")

    def test_conflicting_drinks_are_flagged_for_review(self):
        report = self.design(
            "| 0–1 | Nahaufnahme der Tasse mit Tee. |\n| 1–2 | Nahaufnahme der Tasse mit Kaffee. |", {}
        )
        self.assertIn("conflicting_drinks", [r["issue"] for r in report["analysis"]["review"]])
        self.assertNotIn("drink", report["objects"]["mug"]["params"])

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_glaze_changes_under_a_locked_camera_without_rebaking(self):
        self.story = dict(
            version=1,
            id="rim",
            title="Ceramic",
            fps=24,
            seed=5182,
            environment=dict(sun=[0.35, 0.58, 0.84], sun_rgb=[2.5, 2.4, 2.1], ambient=[0.19, 0.18, 0.21]),
            objects=[
                dict(
                    id="bowl",
                    asset="set.crock@1",
                    params=dict(
                        shape="bowl", surface="ceramic", color="985736", wear=0.94, close_detail=True
                    ),
                )
            ],
            shots=[
                dict(
                    id="rim",
                    frames=8,
                    note="Rim",
                    camera=dict(
                        keys=[dict(t=t, eye=[0, 0.118, 0.369], aim=[0, 0.044, 0], fov=26) for t in (0, 1)]
                    ),
                )
            ],
        )
        p = self.project()
        p.compile()
        mesh = p.draws["@world"]
        mask = mesh.v[:, 11] == ft.GLAZE
        self.assertTrue(np.any(mesh.v[mask, 6] > 0.5))  # an exposed chip
        cfg = Profile(144, 2, 64, 1024)

        def shoot():
            with Renderer(p, cfg) as r:
                frame = r.frame(2, linear=True)
                self.assertTrue(np.isfinite(frame).all())
                return r.transport.bakes["@world"], frame

        key, aged = shoot()
        # Exchange just the glaze wear channel on the same chipped pottery.
        # The first six columns, BVH, smooth normals and materials stay fixed.
        with window(100) as work:
            for age in (0.32, 0.94):
                mesh.v[mask, 7] = age
                mesh.key = digest(mesh.key, "glaze study", age)
                current, image = shoot()
                self.assertEqual(key, current)
                if age < 0.5:
                    fraction = (np.max(np.abs(image - aged), axis=2) > 0.005).mean()
                    self.assertGreater(fraction, 0.025)
                else:
                    np.testing.assert_array_equal(aged, image)
        self.assertEqual(work.irradiance, 0)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_wood_liquid_and_cover_are_finite_and_repeatable(self):
        self.story = dict(
            version=1,
            id="coffee",
            title="Coffee",
            fps=24,
            seed=3321,
            environment=dict(sun=[0.4, 0.51, 0.81], sun_rgb=[2.6, 2.1, 1.7], fill=[0.131, 0.156, 0.162]),
            objects=[
                dict(
                    id="table",
                    asset="set.table@1",
                    params=dict(
                        joinery="timber",
                        height=0.8,
                        width=1.6,
                        depth=0.83,
                        wear=1.0,
                        wet=0.64,
                        close_detail=True,
                    ),
                ),
                dict(
                    id="mug",
                    asset="set.crock@1",
                    pos=[0.068, 0.8, 0.013],
                    params=dict(
                        surface="porcelain", shape="mug", wear=0.91, color="ede3c1", drink="coffee"
                    ),
                ),
                dict(
                    id="ledger",
                    asset="set.ledger@1",
                    pos=[-0.159, 0.8, -0.028],
                    params=dict(count=1, wear=0.64, close_detail=True),
                ),
            ],
            shots=[
                dict(
                    id="insert",
                    frames=8,
                    note="Insert",
                    camera=dict(
                        keys=[
                            dict(
                                t=t,
                                eye=[-0.117 + 0.257 * t, 1.087, 0.461],
                                aim=[-0.01, 0.84, 0.026],
                                fov=56,
                            )
                            for t in (0, 1)
                        ]
                    ),
                )
            ],
        )
        p = self.project()
        p.compile()
        self.assertTrue(set(range(ft.JOINERY, ft.BOOKCLOTH + 1)) <= set(p.draws["@world"].v[:, 11]))
        with Renderer(p, Profile(144, 2, 64, 1024)) as r:
            first = r.frame(1, linear=True)
            self.assertTrue(np.isfinite(first).all())
            self.assertGreater(np.std(first), 0.002)
            self.assertGreater(np.abs(first - r.frame(6, linear=True)).mean(), 0.0001)
            np.testing.assert_array_equal(first, r.frame(1, linear=True))
