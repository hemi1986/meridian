"""The house keeps its exterior and sockets when a scene requests the room."""

import os
import random
import unittest

import numpy as np
from test_engine import Sandbox

from meridian.artdirection import japanese_room
from meridian.catalog import builder_sources
from meridian.generators import finishes as ft
from meridian.generators import rural
from meridian.generators import washitsu as room
from meridian.geo import V, build
from meridian.io import read, write, write_yaml
from meridian.render import Profile, Renderer


def surface_dots(v, f):
    p = v[f, :3]
    normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    return np.einsum("ij,ij->i", normal, v[f, 3:6].mean(1))


class Finish(unittest.TestCase):
    def test_floor_cover_keeps_every_joint_a_tee(self):
        for bays in (3, 5, 7):
            for depth in (2, 3, 4, 5):
                with self.subTest(bays=bays, depth=depth):
                    w, h = 2 * bays, 2 * depth
                    mats = room.layout(w, h)
                    ids = np.zeros((w, h), int)
                    self.assertLessEqual(len(mats), w * h // 2 + 1)
                    for i, m in enumerate(mats):
                        self.assertIn((m.width, m.depth), ((1, 2), (2, 1), (1, 1)))
                        patch = ids[m.x : m.x + m.width, m.z : m.z + m.depth]
                        self.assertEqual(patch.shape, (m.width, m.depth))
                        self.assertFalse(patch.any())
                        patch[:] = i + 1
                    self.assertTrue(ids.all())
                    for x in range(w - 1):
                        for z in range(h - 1):
                            self.assertLess(len(set(ids[x : x + 2, z : z + 2].ravel())), 4)
        for dims in [(0, 2), (15, 6), (10, 9), (True, 4)]:
            with self.assertRaises(ValueError):
                room.layout(*dims)

    def test_floor_has_real_trim_and_a_single_contact_level(self):
        v, f = build(room.floor, 100, bays=5, depth=3, bay=rural.BAY)
        self.assertEqual(set(v[:, 11]), {ft.IGUSA, ft.HERI})
        self.assertTrue(np.all(surface_dots(v, f) > 0))
        for kind in (ft.IGUSA, ft.HERI):
            group = v[v[:, 11] == kind]
            self.assertEqual(group[:, 1].max(), 0.0)
            self.assertGreater((group[:, 1] == 0.0).sum(), 400)
        np.testing.assert_allclose(v[:, :3].max(0), [4.549, 0, -0.001], atol=1.0e-6)
        np.testing.assert_allclose(v[:, :3].min(0), [-4.549, -0.045, -5.459], atol=1.0e-6)
        # With one exposed upper surface, the projected area of all upward
        # faces equals the fitted area including bevels, without double cover.
        p = v[f, :3].astype(float)
        area = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 1].clip(min=0).sum() * 0.5
        self.assertAlmostEqual(area, 30 * 1.818 * 0.908, places=4)

    def test_broken_skin_earth_battens_and_floor_chips(self):
        midpoint = V(0.0, 0.0, 0.0)

        def draw(variant):
            wall = room.Wall(midpoint, "c0ae85", 0.81) if variant else None
            rural.wall_age(midpoint, 0.81, "c0ae85", "694735", wall)
            if variant:
                wall.draw()

        cut = 0
        for version in (1, 4, 5, 7):
            build(draw, version, variant=False)
            check = (random.random(), np.random.random())
            v, f = build(draw, version, variant=True)
            self.assertEqual(check, (random.random(), np.random.random()))
            self.assertTrue(np.all(surface_dots(v, f) > 0))
            # The split bamboo lives behind the entire lip and above the core.
            canes = v[v[:, 11] == ft.CEDAR]
            if not len(canes):
                continue
            cut += 1
            self.assertGreater(canes[:, 2].min(), -0.03)
            straw = v[v[:, 11] == ft.REED]
            self.assertGreater((straw[:, 2] > 0).sum(), 500)
            self.assertGreater((straw[:, 2] < -0.02).sum(), 80)
            self.assertGreater(straw[:, 2].min(), room.BACK)
            self.assertLess(straw[:, 2].max(), room.FACE)
            self.assertLess(canes[:, 2].max(), -0.013)
            self.assertAlmostEqual(v[v[:, 11] == ft.EARTH, 2].min(), room.BACK, places=6)
            self.assertAlmostEqual(v[v[:, 11] == ft.SHIKKUI, 2].min(), 0.0133, delta=0.001)
            chips = v[v[:, 2] > 0.058]
            self.assertGreater(len(chips), 80)
            self.assertGreaterEqual(chips[:, 1].min(), -1.0e-6)
            self.assertLess(chips[:, 2].max(), 0.27)
        self.assertGreaterEqual(cut, 2)

    def test_markers_and_every_exterior_timber_stay_put(self):
        self.assertNotIn("washitsu", rural.House().model_dump())
        self.assertIn("generators/washitsu.py", builder_sources(rural.house))
        with self.assertRaisesRegex(ValueError, "detailed"):
            rural.House(washitsu=True, detailed=False)

        def outside(new):
            p = rural.House(bays=3, depth=2, finish="boards", growth=0.21, wear=0.91, washitsu=new)
            v, _ = build(rural.house, 512, **p.model_dump())
            self.assertEqual(ft.LINING in v[:, 11], new)
            return v[(v[:, 2] > 0.3) | (v[:, 1] > 2.341)], random.random(), np.random.random()

        a, *before = outside(False)
        b, *after = outside(True)
        self.assertEqual(before, after)
        np.testing.assert_array_equal(a, b)

    def test_subject_words_need_positive_context(self):
        for phrase in ("Blick über die Tatami.", "A torn tatami mat by a sliding door.", "Ins Washitsu."):
            self.assertTrue(japanese_room(phrase))
        for phrase in ("keine Tatami", "without tatami", "Ein Holztisch", "the house in the forest"):
            self.assertFalse(japanese_room(phrase))


class Direction(Sandbox):
    def test_story_guide_and_distant_houses(self):
        story = self.root / "Dreh.md"
        write(
            story,
            "# Im Bergdorf\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Zum Holzhaus im Bergdorf. |\n| 1–2 | Durch die Schiebetür auf die Tatami. |\n",
        )
        guide = self.root / "Regie.yaml"
        for i, params in enumerate(({}, {"washitsu": False}, {"washitsu": True}, {"detailed": False})):
            out = self.root / f"Set{i}"
            write_yaml(
                guide, dict(setting="valley", density="sparse", objects=dict(house=dict(params=params)))
            )
            self.cli(0, "design", story, "--guide", guide, "--draft-only", "--out", out)
            objs = {o["id"]: o for o in read(out / "venue.yaml")["objects"]}
            self.assertEqual(objs["house"]["params"].get("washitsu", False), i in (0, 2))
            self.assertFalse(objs["house-2"]["params"].get("washitsu"))
            info = read(out / "design.json")["analysis"]["washitsu"]
            self.assertEqual(info, dict(shots=["shot-002"], brief=False))

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_reed_earth_and_cloth_are_visible_and_repeatable(self):
        self.story = dict(
            version=1,
            id="mat",
            title="Room",
            fps=24,
            seed=3321,
            environment=dict(sun=[0.4, 0.51, 0.81], sun_rgb=[2.6, 2.1, 1.7], fill=[0.131, 0.156, 0.162]),
            objects=[
                dict(
                    id="room",
                    asset="rural.house@1",
                    params=dict(bays=3, depth=2, finish="boards", growth=0, wear=1.0, washitsu=True),
                )
            ],
            shots=[
                dict(
                    id="entry",
                    frames=8,
                    note="Doorway",
                    camera=dict(
                        keys=[
                            dict(
                                t=t,
                                eye=[-0.065 + 0.27 * t, 1.26, -1.621],
                                aim=[0.019, 0.765, -3.509],
                                fov=62.0,
                            )
                            for t in (0, 1)
                        ]
                    ),
                )
            ],
        )
        p = self.project()
        p.compile()
        self.assertTrue(
            {ft.IGUSA, ft.HERI, ft.SHIKKUI, ft.EARTH, ft.LINING} <= set(p.draws["@world"].v[:, 11])
        )
        with Renderer(p, Profile(144, 2, 64, 1024)) as r:
            first = r.frame(1, linear=True)
            self.assertTrue(np.isfinite(first).all())
            self.assertGreater(np.std(first), 0.002)
            self.assertGreater(np.abs(first - r.frame(6, linear=True)).mean(), 0.0001)
            np.testing.assert_array_equal(first, r.frame(1, linear=True))
