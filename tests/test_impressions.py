"""Spatially bounded, seekable transfer of real contact patterns onto a rigid surface."""

import copy
import os
import unittest
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model, cutout, with_shapes

from meridian.impressions import Print, bake, lowest_vertex, stamp
from meridian.io import HOME, read
from meridian.project import Project
from meridian.render import Profile, Renderer
from meridian.spec import Impression, Scene
from meridian.surfaces import query


def block(name, x, z, width=1.0, height=1.0):
    return dict(
        id=name,
        asset="kit.solid@1",
        seed=47,
        pos=[x, 0, z],
        params=dict(size=[width, height, 0.1], surface="cedar", color="a5815c"),
    )


def order(p, name="foot", x=155, pixel_y=90, **options):
    support = query(p, 0, False, 180, [(x, pixel_y)])["samples"][0]["pin"]
    assert support["object"] == "wall", support
    mark = dict(
        id="drop",
        source=name,
        support=support,
        start=0,
        stop=5,
        size_m=1.0,
        resolution=128,
        reach_mm=0.6,
        strength=0.94,
        half_life_s=1.0,
    )
    mark.update(options)
    return mark


class Transfer(Sandbox):
    def setup_board(self, **kw):
        foot = block("foot", 0, 0, 0.25, 0.125)
        keys = [(-2, 0.28), (0, 0.2), (0, 0.05), (0, 0.05), (0, 0.2), (-2, 0.28)]
        foot["motion"] = dict(
            type="path", keys=[dict(frame=i, pos=[x, 0, z]) for i, (x, z) in enumerate(keys)]
        )
        eye = [0, 0, 2]
        camera = dict(keys=[dict(t=t, eye=eye, aim=[0, 0, 0], fov=46) for t in (0.0, 1.0)])
        self.story = dict(
            version=1,
            id="test",
            title="Test",
            fps=24,
            seed=95,
            environment=dict(
                sun=[0.1, 0.2, 1.0],
                sun_rgb=[1.0, 0.98, 0.97],
                ambient=[0.08] * 3,
                fill=[0.1] * 3,
                grain=0.0,
                bloom=0.0,
            ),
            objects=[block("wall", -0.5, -0.05), block("other", 0.5, -0.05), foot],
            shots=[dict(id="close", frames=144, note="A moving stamp", camera=camera, portrait=camera)],
        )
        self.story["environment"]["impressions"] = [order(self.project(), **kw)]
        return self.project()

    def test_turning_fixture_produces_an_open_ring_and_a_clean_first_frame(self):
        p = Project(HOME / "fixtures/impression.yaml", self.root)
        (mark,) = bake(p)
        d = mark.describe()
        self.assertAlmostEqual(d["printed_cm2"], 157.3, delta=0.25)
        self.assertAlmostEqual(d["lowest_vertex"]["height_mm"], 0.0, places=4)
        self.assertEqual(d["contact_frames"][0], 13.75)
        self.assertEqual(d["contact_frames"][-1], 26.25)
        self.assertFalse(d["at_border"])
        self.assertFalse(mark.moisture(13.5).any())
        after = mark.moisture(58)
        self.assertFalse(after[90:166, 90:166].any())
        self.assertGreater(after.max(), 0.68)
        self.assertLess(after.max(), 0.82)

    def test_triangles_preserve_slopes_edges_and_all_time_bits(self):
        field = np.zeros((8, 8, 4), np.uint32)
        xyz = np.array([[-0.5, -0.5, -0.002], [0.5, -0.5, 0.002], [0.5, 0.5, 0.002], [-0.5, 0.5, -0.002]])
        # Opposite winding and shared diagonal, only the inner 4 columns are in range.
        faces = np.array([[0, 1, 2], [3, 2, 0]], np.uint32)
        for t in (31, 32, 63, 64, 90, 127):
            stamp(xyz, faces, 0.001, 1.0, field, t)
        np.testing.assert_array_equal(field[:, :2], 0)
        np.testing.assert_array_equal(field[:, 6:], 0)
        expected = [1 << 31, (1 << 31) + 1, (1 << 26) + 1, 1 << 31]
        np.testing.assert_array_equal(field[:, 2:6], np.broadcast_to(expected, (8, 4, 4)))
        low = lowest_vertex(xyz, np.arange(4), field, 1.0)
        self.assertEqual(low[0], -1)
        support = np.ones((8, 8, 1), np.uint32)
        self.assertEqual(lowest_vertex(xyz, np.arange(4), support, 1.0), (0, -0.002))

    def test_history_has_no_pre_echo_reactivates_and_decays_in_seconds(self):
        p = self.setup_board(start=4, stop=68, substeps=2)
        m = p.scene.environment.impressions[0]
        field = np.zeros((128, 128, 4), np.uint32)
        field[8, 19] = [1 << 31, 1, 0, 1 << 31]
        mark = Print(m, 24, np.zeros(3), np.eye(3), field, np.zeros((128, 3)))
        for frame, strength in (
            (91.5, None),
            (19.5, 1.0),
            (19.0, 0.0),
            (0, 0.0),
            (20.5, 1.0),
            (44.5, 0.5),
            (67.5, 1.0),
            (92, 0.5),
            (20, 1.0),
        ):
            if strength is None:
                strength = 2 ** (-23.5 / 24.0)
            got = mark.moisture(frame)
            self.assertAlmostEqual(got.sum(), strength * m.strength, places=10)
            self.assertEqual(got.sum(), got[8, 19])

    def test_only_covered_cells_on_the_selected_board_are_wet(self):
        p = self.setup_board(substeps=2)
        (mark,) = bake(p)
        d = mark.describe(4)
        self.assertEqual(d["contact_frames"], [2, 2.5, 3])
        self.assertAlmostEqual(d["printed_cm2"], 156.25, places=5)
        self.assertFalse(d["at_border"])
        self.assertEqual(d["bytes"], 128 * 128 * 4)
        self.assertIsNone(d["sampled"][0]["height_mm"])
        self.assertAlmostEqual(d["sampled"][1 * 2]["height_mm"], 150, places=3)
        self.assertAlmostEqual(d["lowest_vertex"]["height_mm"], 0, places=3)
        self.assertEqual(d["sampled"][4]["touching_cm2"], d["printed_cm2"])
        self.assertEqual(d["sampled"][8]["touching_cm2"], 0.0)
        self.assertEqual(mark.describe(1)["equivalent_cm2"], 0.0)
        self.assertAlmostEqual(mark.describe(27.5)["equivalent_cm2"], 0.47 * 156.25)
        self.assertEqual(self.cli(0, "inspect", self.root, "--frame", 4)["impressions"], [d])
        self.assertEqual(self.cli(0, "compile", self.root)["impressions"], [mark.describe()])
        self.assertEqual(
            read(p.cache / "compiled" / (p.identity + ".json"))["impressions"], [mark.describe()]
        )

    def test_motion_of_the_support_and_signed_vertex_coverage(self):
        (fixed,) = bake(self.setup_board())
        wall, other, foot = self.story["objects"]
        wall["motion"] = dict(type="path", keys=[dict(frame=i, pos=[0.14 * i, 0, 0]) for i in range(6)])
        for k in foot["motion"]["keys"]:
            k["pos"][0] += 0.14 * k["frame"]
        (driven,) = bake(self.project())
        np.testing.assert_array_equal(driven.history, fixed.history)
        # One millimetre of penetration can be missed by the .6 mm band.
        # Report it from actual vertices even when there is no wet surface.
        for t in (2, 3):
            foot["motion"]["keys"][t]["pos"][2] -= 0.0011
        (missed,) = bake(self.project())
        self.assertAlmostEqual(missed.describe()["lowest_vertex"]["height_mm"], -1.1, places=3)
        self.assertEqual(missed.describe()["contact_frames"], [])
        self.assertTrue(bake(self.setup_board(size_m=0.024))[0].describe()["at_border"])

    def test_damaged_cache_rebuilds_and_stale_topology_rejected(self):
        p = self.setup_board()
        (old,) = bake(p)
        (cache,) = (p.cache / "impressions").glob("*.npz")
        with patch("meridian.impressions.transfer", side_effect=AssertionError):
            (again,) = bake(Project(self.root))
            self.assertEqual(again.describe(), old.describe())
        cache.write_bytes(b"partial")
        np.testing.assert_array_equal(bake(p)[0].history, old.history)
        self.story["objects"][0]["params"]["size"][0] = 1.03
        with self.assertRaisesRegex(ValueError, "mesh changed"):
            bake(self.project())

    def test_skinned_source_with_morphs_and_masked_material(self):
        asset = self.root / "assets/references/hinge.glb"
        asset.parent.mkdir(parents=True)
        for edit in (with_shapes, cutout):
            create_model(asset, edit)
            wall = block("wall", 0, -0.05, 2.0, 2.0)
            self.story = make_scene(self.root, asset, [actor(), wall], 25, role="mesh")
            p = self.project()
            pin = order(p, "hinge", 160, 136, stop=25, size_m=2.0, substeps=3, resolution=256)
            self.story["environment"]["impressions"] = [pin]
            p = self.project()
            p.compile()
            vertices = p.nodes["hinge"].v.copy()
            if edit == cutout:
                with self.assertRaisesRegex(ValueError, "no opaque"):
                    bake(p)
                continue
            (mark,) = bake(p)
            np.testing.assert_array_equal(p.nodes["hinge"].v, vertices)
            v = vertices.copy()
            for t in (0, 10, 24, 7.5 + 1 / 6):
                tick = round(t * 3)
                p.rig.actors["hinge"].vertices(t, v)
                physical = v[p.nodes["hinge"].f, :3]
                area = (
                    0.5
                    * np.abs(
                        np.cross(physical[:, 1] - physical[:, 0], physical[:, 2] - physical[:, 0])[:, 2]
                    ).sum()
                )
                self.assertAlmostEqual(mark.trace[tick, 2] * (2 / 256) ** 2, area, delta=0.011)
            self.assertNotEqual(mark.trace[0, 2], mark.trace[72, 2])
            self.story["environment"]["impressions"][0]["support"]["object"] = "hinge"
            self.story["environment"]["impressions"][0]["source"] = "wall"
            with self.assertRaisesRegex(ValueError, "rigid support"):
                self.project()

    def test_boundaries_and_exclusive_times(self):
        self.setup_board()
        mark = self.story["environment"]["impressions"][0]
        self.assertTrue(Impression.model_validate(mark))
        for data in (
            dict(source="wall"),
            dict(stop=0),
            dict(stop=129),
            dict(stop=17, substeps=8),
            dict(start=132, stop=145),
            dict(source="missing"),
            dict(resolution=129),
            dict(half_life_s=0),
            dict(strength=0),
            dict(substeps=True),
            dict(support={**mark["support"], "object": "absent"}),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.story["environment"]["impressions"] = [{**mark, **data}]
                Scene.model_validate(self.story)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.story["environment"]["impressions"] = [mark, mark]
            Scene.model_validate(self.story)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_graphics_time_order_and_per_instance_receiver(self):
        p = self.setup_board()
        dry = copy.deepcopy(self.story)
        dry["environment"].pop("impressions")
        wet = self.story
        self.story = dry
        origin = self.project()
        self.story = wet
        outputs = []
        for inst in (False, True):
            profile = Profile(144, 1, 64, 1024, shutter=0.0, instances=inst)
            with Renderer(origin, profile) as render:
                before = render.frame(0, linear=True).copy()
                dry_late = render.frame(6, linear=True).copy()
            with Renderer(p, profile) as render:
                if inst:
                    self.assertTrue(render.instance_report["enabled"])
                after = render.frame(6, linear=True).copy()
                first = render.frame(0, linear=True).copy()
                repeat = render.frame(6, linear=True).copy()
            np.testing.assert_array_equal(repeat, after)
            np.testing.assert_allclose(first, before, atol=2e-6, rtol=1.0e-5)
            delta = np.max(np.abs(after - dry_late), axis=-1)
            mid = delta.shape[1] // 2
            # Camera sees two contiguous identical planks through the contact patch.
            self.assertGreater(np.count_nonzero(delta[:, :mid] > 1.0e-3), 35)
            self.assertLess(float(delta[:, mid + 2 :].max()), 3.0e-5)
            outputs.append(after)
        np.testing.assert_allclose(*outputs, atol=3e-5, rtol=1.0e-4)
