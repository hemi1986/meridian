"""Regression checks for metric finishes, factory fittings and the older recipe IDs."""

import os
import unittest

import numpy as np
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model, cutout

from meridian import geo, glb
from meridian.catalog import builder_sources, recipe
from meridian.floorplan import _wire
from meridian.generators import finishes, works
from meridian.io import HOME, read
from meridian.light import accel
from meridian.project import Mesh
from meridian.render import Profile, Renderer
from meridian.spec import Pane
from meridian.textures import wear_field
from meridian.venue import Venue, expand


def mesh(name, **args):
    part = recipe(name)
    return geo.build(part.build, 4703, **part.schema(**args).model_dump())


class Fabrication(Sandbox):
    def test_typed_surfaces_and_versions(self):
        self.assertEqual(finishes.START, glb.FIRST + glb.MAX_MATERIALS)
        self.assertEqual(finishes.SCREED, finishes.START + 16)
        self.assertEqual(finishes.LIVERY, finishes.START + 20)
        self.assertEqual(finishes.ASPHALT, finishes.LIVERY + 1)
        self.assertEqual(finishes.PUDDLE, finishes.ASPHALT + 1)
        self.assertEqual(finishes.LACQUER, finishes.CARPAINT + 1)
        self.assertEqual(finishes.SEALER, finishes.PRESSED + 1)
        self.assertEqual(finishes.SEALER, 192)
        self.assertEqual(finishes.CEDAR, finishes.SEALER + 1)
        self.assertEqual(finishes.CANOPY, 201)
        self.assertEqual(finishes.LIME, 203)
        self.assertEqual((finishes.LAKE, finishes.DISTANT, finishes.PIGMENT), (204, 205, 206))
        self.assertEqual(finishes.HEMP, 207)
        self.assertEqual(finishes.SPUN, 208)
        self.assertEqual(finishes.SPUN, finishes.HEMP + 1)
        self.assertEqual(
            (finishes.IGUSA, finishes.HERI, finishes.SHIKKUI, finishes.EARTH), (209, 210, 211, 212)
        )
        self.assertEqual(finishes.LINING, 213)
        self.assertEqual(finishes.JOINERY, 214)
        self.assertEqual(finishes.BOOKCLOTH, 219)
        self.assertEqual(finishes.FIBRE_PAPER, 220)
        self.assertEqual(finishes.PENCIL_PAINT, 221)
        self.assertEqual(finishes.SHAVED_WOOD, 222)
        self.assertEqual(finishes.LAST_INSERT, finishes.SHAVED_WOOD)
        self.assertEqual((finishes.OPTICAL_GLASS, finishes.WET_GLASS, finishes.MENISCUS), (223, 224, 225))
        self.assertEqual(finishes.BUNTING, 226)
        self.assertEqual((finishes.SKIN, finishes.SUITING, finishes.HAIR), (227, 228, 229))
        self.assertEqual(finishes.HAIR + 1, finishes.START + len(finishes.DIFFUSE))
        shader = (HOME / "meridian/shaders/landscape.glsl").read_text("utf8")
        self.assertIn(f"LINING={finishes.LINING};", shader)
        self.assertIn(f"HEMP={finishes.HEMP}, SPUN={finishes.SPUN};", shader)
        self.assertIn(
            f"IGUSA={finishes.IGUSA}, HERI={finishes.HERI}, SHIKKUI={finishes.SHIKKUI}, EARTH={finishes.EARTH};",
            shader,
        )
        for tool in ("kit.solid@1", "kit.panel@1"):
            for name, kind in finishes.SURFACES.items():
                with self.subTest(tool=tool, surface=name):
                    self.assertIn(kind, mesh(tool, surface=name)[0][:, 11])
        for name in ("works.pump@2", "works.wheel@2", "works.selector@2", "room.works@2"):
            recipe1, recipe2 = recipe(name[:-1] + "1"), recipe(name)
            self.assertEqual(recipe1.anchors(recipe1.schema()), recipe2.anchors(recipe2.schema()))
            self.assertIn("generators/fittings.py", builder_sources(recipe2.build))
            self.assertIn("generators/finishes.py", builder_sources(recipe2.build))
        old = read(HOME / "fixtures/pump-hall.yaml")
        old["place"] = []
        old["libraries"] = []
        old["hall"] = {}
        objects, _ = expand(Venue(**old), self.root)
        # Loose debris is placed before the generated architecture.
        (hall,) = (item for item in objects if item.id == "hall")
        self.assertEqual(hall.asset, "room.works@1")
        self.assertNotIn("asset", hall.params)
        self.assertLess(mesh(hall.asset)[0][:, 11].max(), glb.FIRST)
        with self.assertRaises(ValueError):
            Venue(**{**old, "hall": {"asset": "works.pump@2"}})

    def test_service_equipment_has_contact_and_outward_normals(self):
        for item in ("wash", "header", "bench", "trolley", "tools", "sweep", "hose"):
            name = f"works.{item}@1"
            with self.subTest(asset=name):
                self.assertIn("generators/servicing.py", builder_sources(recipe(name).build))
                v, f = mesh(name)
                self.assertTrue(np.all(np.isfinite(v)))
                self.assertAlmostEqual(float(np.min(v[:, 1])), 0, places=6)
                a, b, c = v[f, :3].transpose(1, 0, 2)
                sign = np.einsum("ij,ij->i", np.cross(b - a, c - a), v[f, 3:6].mean(1))
                self.assertGreaterEqual(sign.min(), -1e-10)
        a, _ = mesh("works.sweep@1")
        b, _ = mesh("works.sweep@1")
        np.testing.assert_array_equal(a, b)

    def test_new_faces_have_consistent_winding(self):
        for name in (
            "room.works@2",
            "works.pump@2",
            "works.wheel@2",
            "works.pointer@2",
            "works.selector@2",
            "works.lever@2",
            "works.pilot@2",
            "works.case@2",
            "works.fascia@1",
            "works.louver@1",
            "works.cabinet@1",
        ):
            with self.subTest(name=name):
                v, f = mesh(name)
                a, b, c = v[f, :3].transpose(1, 0, 2)
                normal = np.cross(b - a, c - a)
                self.assertTrue(np.all((v[f, 3:6].mean(1) * normal).sum(-1) > 0))
                np.testing.assert_allclose(np.linalg.norm(v[:, 3:6], axis=1), 1.0, atol=0.00001)
                if name in ("works.pump@2", "works.case@2"):
                    self.assertEqual(v[:, 1].min(), 0.0)

    def test_hall_clear_span_is_walkable(self):
        for width, depth, height, windows in [(6, 6, 3.4, False), (12, 15, 5.2, True)]:
            v, _ = mesh("room.works@2", width=width, depth=depth, height=height, windows=windows)
            x, y, z = v[:, :3].T
            clear = (abs(x) < width * 0.5 - 0.00001) & (abs(z) < depth * 0.5 - 0.00001)
            self.assertFalse(np.any(clear & (y > 0.00001) & (y < height - 0.44001)))
            grid = clear & (abs(z) < 0.14) & (y < height - 0.44)
            self.assertGreater(grid.sum(), 50)
            self.assertLessEqual(y[grid].max(), 0.0)
            self.assertGreaterEqual(abs(z[v[:, 11] == finishes.SCREED]).min(), 0.147)

    def test_nozzle_and_gauge_clearances(self):
        v, f = mesh("works.pump@2")
        # A blind bore under the outlet. Check the axis against every
        # triangle in the port using barycentric coordinates on the XZ plane.
        a, b, c = (v[f, :3] - works.VENT).transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        ids = np.flatnonzero(abs(n[:, 1]) > 1.0e-12)
        hits = (
            np.stack([np.cross(u, t)[ids, 1] for u, t in ((a, b), (b, c), (c, a))], axis=1)
            / n[ids, 1, None]
        )
        depth = (n[ids] * a[ids]).sum(1) / n[ids, 1]
        top = depth[hits.min(1) > -1.0e-7].max()
        self.assertAlmostEqual(top, -0.018, places=5)
        dial = Venue(**read(HOME / "fixtures/pump-hall.yaml")).environment.panes[0]
        needle, _ = mesh("works.pointer@2")
        self.assertLess(needle[:, 2].max() + 0.0005, dial.pos[2])
        self.assertGreater(dial.corner, np.linalg.norm(needle[:, :2], axis=1).max())
        mark = recipe("works.pointer@2").describe()["anchors"]["tip"]["pos"]
        self.assertAlmostEqual(mark[2], needle[needle[:, 1] > 0.09, 2].max(), places=6)

    def test_dense_pump_retains_dial_and_vent_in_plan(self):
        body = Mesh("pump", "preview", *mesh("works.pump@2"))
        diagram = _wire(body, "works.pump@2", 6100)
        self.assertFalse(diagram["proxy"])
        points = np.reshape(diagram["points"], (-1, 3))
        lines = np.reshape(diagram["lines"], (-1, 2))
        self.assertLessEqual(len(lines), 6100)
        self.assertTrue(np.all(lines[:, 0] != lines[:, 1]))
        centers = points[lines].mean(axis=1)
        for anchor, radius in [(works.GAUGE, 0.16), (works.VENT, 0.05)]:
            self.assertGreater((np.linalg.norm(centers - anchor, axis=1) < radius).sum(), 6)
        self.assertTrue(_wire(body, "library.glb@1", 6100)["proxy"])
        self.assertTrue(_wire(body, "works.pump@2", 0)["proxy"])

    def test_safety_glazing_is_bounded(self):
        self.assertIsNone(Pane(size=(0.5, 1)).wired)
        self.assertEqual(Pane(size=(15, 3.11), wired=[30, 4]).wired, (30, 4))
        for dims in ([0, 1], [1.5, 2], [5, 257], [-1, 1], [True, 1], [3]):
            with self.assertRaises(ValueError):
                Pane(size=(1, 1), wired=dims)

    def test_seeded_wear_and_registration_survive_batching(self):
        field = wear_field(19, 128)
        self.assertEqual(field.shape, (128, 128, 4))
        np.testing.assert_array_equal(field, wear_field(19, 128))
        self.assertFalse(np.array_equal(field, wear_field(20, 128)))
        self.assertTrue((field.std(axis=(0, 1)) > 4).all())
        self.assertTrue((abs(field[:, :, 2:].mean(axis=(0, 1)) - 127.5) < 3).all())
        # Compile identical instances, one moving and one fixed. Do not lose
        # local positions when transforming vertices into the static batch.
        self.story["objects"] = [
            dict(id="housing", asset="works.wheel@2", rot=[17, 31, 9], pos=[1, 0, -1], seed=7139),
            dict(
                id="spin",
                asset="works.wheel@2",
                seed=7139,
                motion=dict(type="spin", axis="z", degrees_sec=61),
            ),
        ]
        for _ in range(2):
            project = self.project()
            project.compile()
            moving = project.draws["spin"]
            fixed = project.draws["@world"]
            np.testing.assert_array_equal(moving.auxiliary, moving.v[:, :3])
            np.testing.assert_array_equal(fixed.auxiliary, moving.auxiliary)
            np.testing.assert_array_equal(fixed.v[:, 6:8], moving.v[:, 6:8])
            self.assertGreater(np.abs(fixed.v[:, :3] - fixed.auxiliary).max(), 0.5)
            self.assertFalse(
                np.array_equal(project.rig.matrices(0)["spin"], project.rig.matrices(11)["spin"])
            )

    def test_diffuse_fractions_and_pilot_in_ray_buffer(self):
        self.story["objects"] = [dict(id="housing", asset="works.pilot@2")]
        project = self.project()
        project.compile()
        world = project.draws["@world"]
        _, tris = accel(world, project.cache)
        self.assertTrue((tris[:, :, 3] < 0).all(axis=1).any())
        self.assertTrue((tris[:, :, 3] > 0).all(axis=1).any())
        self.story["objects"] = [
            dict(id="housing", asset="kit.solid@1", params=dict(surface="copper", color="aaaaaa"))
        ]
        project = self.project()
        project.compile()
        _, tris = accel(project.draws["@world"], project.cache)
        expected = (170 / 255) ** 2.2 * finishes.DIFFUSE[finishes.COPPER - finishes.START]
        np.testing.assert_allclose(tris[:, :, 3], expected, atol=0.00001)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_wire_glass_and_rotating_finishes_replay(self):
        self.story["objects"] = [
            dict(id="housing", asset="works.selector@2"),
            dict(
                id="knob",
                asset="works.lever@2",
                attach="housing:spindle",
                motion=dict(type="spin", axis="z", degrees_sec=148),
            ),
        ]
        self.story["shots"] = self.story["shots"][:1]
        self.story["shots"][0]["auto"].update(radius=0.164, yaw=7, pitch=6, mode="hold")
        profile = Profile(height=144, samples=4, rays=64, atlas=1024, gi="hybrid")
        with Renderer(self.project(), profile) as r:
            first = r.frame(1, linear=True)
            turned = r.frame(12, linear=True)
            self.assertGreater(np.abs(first - turned).max(), 0.01)
            self.assertTrue(np.isfinite(first).all())
            np.testing.assert_array_equal(first, r.frame(1, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")
        self.story["environment"]["panes"] = [
            dict(attach="housing", pos=[0, 0, 0.142], size=[0.34, 0.34], wired=[2, 2], residue=0.77)
        ]
        with Renderer(self.project(), profile) as r:
            covered = r.frame(1, linear=True)
            self.assertGreater(np.abs(first - covered).mean(), 0.005)
            np.testing.assert_array_equal(covered, r.frame(1, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_masked_import_and_industrial_materials_share_draw(self):
        file = self.root / "assets/references/hinge.glb"
        file.parent.mkdir(parents=True)
        create_model(file, cutout)
        panel = dict(
            id="behind",
            asset="kit.solid@1",
            pos=[0, 0, -0.17],
            params=dict(size=[1.74, 1.52, 0.04], color="c87a31", surface="enamel"),
        )
        make_scene(self.root, file, [panel, actor()], 25, role="mesh")
        scene = read(self.file)
        scene["environment"].update(ambient=[0.18, 0.16, 0.14])
        self.story = scene
        with Renderer(self.project(), Profile(height=144, samples=2, rays=64, atlas=1024, gi="path")) as r:
            first = r.frame(0, linear=True)
            self.assertTrue(np.isfinite(first).all())
            self.assertGreater(first[72, 101, 0], 0.014)
            self.assertGreater(first[72, 152, 0], 0.65)
            r.frame(24, linear=True)
            np.testing.assert_array_equal(first, r.frame(0, linear=True))
            self.assertEqual(r.ctx.error, "GL_NO_ERROR")
