"""An opt-in workshop pass must keep layout, generators and cached meshes separable."""

import os
import random
import unittest

import numpy as np
from test_engine import Sandbox

from meridian import catalog, forge, geo
from meridian.detail import Detail, detail_objects, detail_report
from meridian.generators import finishes as ft
from meridian.generators import forecourt
from meridian.generators import hardware as hw
from meridian.io import read, write_yaml
from meridian.project import Project
from meridian.render import Profile, Renderer
from meridian.spec import Object
from meridian.workspace import freeze_props


def make(name, **args):
    item = catalog.recipe("layby." + name + "@2")
    v, f = geo.build(item.build, 371, **item.schema(**args).model_dump())
    forge.validate(v, f)
    return v, f


def cube(name, **kw):
    return dict(
        id=name,
        asset="kit.solid@1",
        params=dict(size=(0.42, 0.163, 0.306), surface="enamel"),
        seed=13,
        **kw,
    )


class DetailTests(Sandbox):
    def test_signed_box_radius_preserves_contact_and_rng(self):
        def draw():
            hw.box(geo.O, (0.71, 0.12, 0.941), ft.PORCELAIN)
            hw.box(geo.X * 0.602, (0.001, 0.3, 0.64), ft.PORCELAIN)
            hw.box(geo.Y * 0.32, (0.1, 0.088, 0.29), hw.LIGHT)
            hw.box(geo.Z * 0.19, (0.5, 0.4, 0.32), hw.ALLOY, uv0=(0.38, 0.29))

        u, g = geo.build(draw, 4)
        after = random.random()
        with geo.finish_edges(8.7, ft.edge_surfaces()):
            v, f = geo.build(draw, 4)
            self.assertEqual(random.random(), after)
            with self.assertRaises(RuntimeError), geo.finish_edges(0, None):
                raise RuntimeError("nested template")
            b, h = geo.build(draw, 4)
        self.assertGreater(len(f), len(g))
        np.testing.assert_array_equal(v, b)
        np.testing.assert_array_equal(f, h)
        # Thin strip, calibrated emitting area and explicit UV channels.
        np.testing.assert_array_equal(u[24:], v[-72:])
        np.testing.assert_array_equal(u, geo.build(draw, 4)[0])
        coords = v[:-72, :3]
        np.testing.assert_allclose(coords.min(0), [-0.355, -0.06, -0.4705])
        np.testing.assert_allclose(coords.max(0), [0.355, 0.06, 0.4705])
        d = coords - np.clip(
            coords, -np.array([0.355, 0.06, 0.4705]) + 0.0087, np.array([0.355, 0.06, 0.4705]) - 0.0087
        )
        np.testing.assert_allclose(np.linalg.norm(d, axis=1), 0.0087, atol=6.0e-8)
        np.testing.assert_allclose(v[:-72, 3:6], geo.unit(d), atol=5.0e-6)
        p = v[f, :3]
        self.assertTrue(
            ((np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * v[f, 3:6].mean(1)).sum(1) > 0).all()
        )

    def test_binding_does_not_cascade_or_claim_protected_slots(self):
        v = np.zeros((4, 12))
        v[:, 11] = [ft.ENAMEL, ft.LACQUER, hw.INK, hw.LIGHT]
        ft.substitute(v, {"enamel": "lacquer", "lacquer": "enamel"})
        np.testing.assert_array_equal(v[:, 11], [ft.LACQUER, ft.ENAMEL, hw.INK, hw.LIGHT])
        for mapping in (
            {"light": "lacquer"},
            {"enamel": "puddle"},
            {"ink": "porcelain"},
            {"enamel": "custom"},
            {"glass": "cardstock"},
            {"gum": "neon"},
            {"puddle": "steelwork"},
        ):
            with self.subTest(mapping=mapping), self.assertRaises(ValueError):
                Object(**cube("housing", finish_map=mapping))
        for bad in (True, "1", float("inf"), -1, 70):
            with self.assertRaises(ValueError):
                Object(**cube("housing", edge_mm=bad))
        self.story["objects"] = [cube("housing", finish_map={"chrome": "brightwork"})]
        with self.assertRaisesRegex(ValueError, "no chrome.*enamel"):
            self.project().compile()

    def test_shared_input_cache_and_frozen_rebinding(self):
        self.story["objects"] = [
            cube("housing"),
            cube("lid", edge_mm=4, pos=[0, 0.194, 0]),
            cube("cover", finish_map={"enamel": "porcelain"}, pos=[0.561, 0, 0]),
            cube("door", finish_map={"enamel": "pressed"}, pos=[-0.561, 0, 0]),
            cube("hatch", edge_mm=4, finish_map={"enamel": "lacquer"}, pos=[0, -0.194, 0]),
            dict(
                id="slab",
                asset="kit.slab@1",
                params=dict(size=[1.55, 0.09, 1.94], tracks=[[0.231, 0, 0.203]]),
                pos=[0, -0.38, 0],
            ),
        ]
        p = self.project()
        p.compile()
        self.assertEqual(len(set(n.key for n in p.nodes.values())), 6)
        self.assertEqual(len(list((p.cache / "meshes").glob("*.npz"))), 3)
        self.assertEqual(p.nodes["hatch"].summary()["finish_slots"], {"lacquer": ft.LACQUER})
        self.assertGreater(p.nodes["hatch"].v[:, 6].max(), 0.7)
        f = p.nodes["slab"].v
        self.assertGreater(np.ptp(f[f[:, 11] == ft.SEALER, 7]), 1.0)
        self.assertEqual(set(p.nodes["housing"].v[:, 11]), {ft.ENAMEL})
        self.story["objects"].reverse()
        q = self.project()
        q.compile()
        for k, n in p.nodes.items():
            np.testing.assert_array_equal(n.v, q.nodes[k].v)
            np.testing.assert_array_equal(n.f, q.nodes[k].f)
        dest = self.root / "portable"
        freeze_props(p, dest)
        doc = read(dest / "studio/scene.yaml")
        for obj in doc["objects"]:
            self.assertNotIn("finish_map", obj)
            self.assertNotIn("edge_mm", obj)
            self.assertEqual(obj["asset"], "library.prop@1")
        portable = Project(dest)
        portable.compile()
        for k, n in p.nodes.items():
            np.testing.assert_array_equal(n.v, portable.nodes[k].v)
        hatch = next(x for x in doc["objects"] if x["id"] == "hatch")
        hatch["finish_map"] = {"lacquer": "tinplate"}
        write_yaml(dest / "studio/scene.yaml", doc)
        again = Project(dest)
        again.compile()
        self.assertEqual(set(again.nodes["hatch"].v[:, 11]), {ft.TINPLATE})
        hatch["edge_mm"] = 3
        write_yaml(dest / "studio/scene.yaml", doc)
        with self.assertRaisesRegex(ValueError, "edge_mm"):
            Project(dest).compile()

    def test_only_opted_in_replacements_and_existing_bindings_win(self):
        self.story["objects"] = [
            cube("housing"),
            cube("untouched"),
            cube("explicit", finish_map={"enamel": "lacquer"}),
            dict(id="tin", asset="layby.oil@1"),
            dict(id="bulb", asset="kit.solid@1", params=dict(surface="light")),
        ]
        p = self.project()
        _, rows = detail_objects(p, Detail(keep=["untouched"]))
        self.assertEqual(set(rows), {"housing", "tin"})
        self.assertEqual(rows["tin"]["asset"], "layby.oil@2")
        self.assertEqual(rows["housing"]["edge_mm"], 2.4)
        self.assertEqual(rows["housing"]["finish_map"], {"enamel": "porcelain"})
        disabled, rows = detail_objects(p, Detail(geometry=False, materials=False))
        self.assertEqual(disabled, p.scene.objects)
        self.assertFalse(rows)
        _, flat = detail_objects(p, Detail(geometry=False))
        self.assertTrue(all("edge_mm" not in p and "asset" not in p for p in flat.values()))
        with self.assertRaisesRegex(ValueError, "missing"):
            detail_objects(p, Detail(keep=["missing"]))

    def test_report_measures_local_mesh_and_final_bindings(self):
        story = [
            cube("housing", pos=[4, 0, 0], rot=[0, 37, 0]),
            cube("fixed", finish_map={"enamel": "tinplate"}),
            dict(id="tin", asset="layby.oil@1"),
        ]
        for geometry in (False, True):
            with self.subTest(geometry=geometry):
                policy = Detail(geometry=geometry)
                self.story["objects"] = story
                p = self.project()
                objs, rows = detail_objects(p, policy)
                self.story["objects"] = [obj.model_dump(mode="json") for obj in objs]
                q = self.project()
                report = detail_report(q, policy, rows, {o.id: o for o in p.scene.objects})
                self.assertEqual(report["translation_m"], {})
                self.assertNotIn("fixed", report["parts"])
                change = report["parts"]["housing"]
                self.assertEqual(change["stock"]["finish_slots"], {"enamel": ft.ENAMEL})
                self.assertEqual(change["result"]["finish_slots"], {"porcelain": ft.PORCELAIN})
                for k, mesh in (("stock", p.nodes["housing"]), ("result", q.nodes["housing"])):
                    np.testing.assert_array_equal(change[k]["lower_m"], mesh.v[:, :3].min(0))
                    np.testing.assert_array_equal(change[k]["upper_m"], mesh.v[:, :3].max(0))
                    np.testing.assert_allclose(change[k]["upper_m"], [0.21, 0.0815, 0.153], atol=2.0e-7)
                self.assertEqual(change["after"] > change["before"], geometry)
                self.assertEqual("edge_mm" in change, geometry)
                if geometry:
                    tin = report["parts"]["tin"]
                    self.assertEqual(tin["asset"], "layby.oil@2")
                    expected = q.nodes["tin"].summary()
                    self.assertEqual(tin["result"]["finish_slots"], expected["finish_slots"])
                    self.assertNotEqual(tin["stock"], tin["result"])

    def lit_sign(self):
        self.story["objects"] = [
            dict(
                id="housing",
                asset="kit.punch@1",
                params=dict(size=[0.8, 0.63, 0.093]),
                finish_map={"porcelain": "lacquer"},
            ),
            dict(
                id="liner",
                asset="kit.press@1",
                attach="housing:back",
                pos=[0, 0, -0.074],
                params=dict(color="193434", surface="pressed"),
            ),
            dict(
                id="tube",
                asset="kit.neon@1",
                attach="housing:front",
                params=dict(points=[[-0.28, 0.19], [-0.28, -0.105], [0.28, -0.105], [0.28, 0.19]]),
            ),
            dict(
                id="ground",
                asset="kit.slab@1",
                attach="housing:base",
                params=dict(stains=12, tracks=[[0.21, 0.06, 0.22]]),
            ),
        ]
        self.story["shots"] = self.story["shots"][:1]
        self.story["shots"][0]["auto"].update(mode="hold", yaw=0, pitch=5, radius=1.2)
        self.story["environment"]["circuits"] = [
            dict(id="sign", objects=["tube"], keys=[dict(frame=7, level=0)])
        ]
        return self.project()

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_punched_neon_replays_with_circuits_after_freezing(self):
        p = self.lit_sign()
        profile = Profile(height=144, samples=4, rays=64, atlas=1024, gi="hybrid", shutter=0)
        with Renderer(p, profile) as r:
            lit = r.frame(6, linear=True)
            unlit = r.frame(7, linear=True)
            self.assertTrue(np.isfinite([lit, unlit]).all())
            self.assertGreater(np.count_nonzero(lit[:, :, 0] - unlit[:, :, 0] > 0.25), 30)
            np.testing.assert_array_equal(lit, r.frame(6, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")
        target = self.root / "portable"
        freeze_props(p, target)
        with Renderer(Project(target), profile) as r:
            np.testing.assert_array_equal(unlit, r.frame(7, linear=True))
            np.testing.assert_array_equal(lit, r.frame(6, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")

    def test_every_registered_upgrade_keeps_its_anchor_contract(self):
        for name, other in catalog.REFINEMENTS.items():
            with self.subTest(recipe=name):
                a, b = map(catalog.recipe, (name, other))
                self.assertIs(a.schema, b.schema)
                self.assertIs(a.anchors, b.anchors)
                self.assertEqual((a.family, b.family), ("static", "static"))
                self.assertIn("generators/finishes.py", catalog.builder_sources(b.build))
                self.assertIn("generators/forming.py", catalog.builder_sources(b.build))
                self.assertNotEqual(a.build, b.build)
        self.assertNotIn("layby.lamp@1", catalog.REFINEMENTS)
        self.assertIn(
            "generators/letterpress.py", catalog.builder_sources(catalog.recipe("layby.canopy@2").build)
        )

    def test_clear_wheel_arch_and_driven_radius(self):
        from meridian.generators import coachwork

        v, f = make("pickup")
        w, _ = make("axle")
        radius = np.hypot(w[:, 1], w[:, 2]).max()
        self.assertAlmostEqual(radius, 0.37, places=6)
        # Check both wheel openings. The carrier may cross the centreline.
        # The fender and inner return must stay clear of a full revolution.
        x, y, z = v[:, :3].T
        panel = (abs(x) > 0.715) & (abs(x) < 0.933)
        for offset in (coachwork.FRONT, coachwork.REAR):
            spoke = np.hypot(y - 0.37, z - offset)
            self.assertGreater(spoke[panel].min(), radius + 0.045)
            # A broad closed panel can bridge clear vertices. Test the faces, too.
            centers = v[f, :3].mean(axis=1)
            use = (abs(centers[:, 0]) > 0.715) & (abs(centers[:, 0]) < 0.933)
            self.assertGreater(np.hypot(centers[use, 1] - 0.37, centers[use, 2] - offset).min(), radius)
        for grade, expected in [("REGULAR", 716), ("SUPER", 780)]:
            price, volume, sale = forecourt.reading(grade)
            self.assertEqual(sale, expected)
            self.assertAlmostEqual(volume * price / 1000, sale, delta=0.5)
