"""The hero rope follows one continuous path, including the two underpasses."""

import os
import unittest

import numpy as np
from scipy.spatial import cKDTree
from test_engine import Sandbox

from meridian.artdirection import mooring
from meridian.catalog import builder_sources, recipe
from meridian.generators import cordage as c
from meridian.generators import finishes, waterside
from meridian.geo import build
from meridian.io import read, write, write_yaml
from meridian.render import Profile, Renderer


def subdivide(p):
    t = np.arange(4)[None, :, None] / 4
    return np.vstack([(p[:-1, None] + np.diff(p, axis=0)[:, None] * t).reshape(-1, 3), p[-1]])


class Crossings(unittest.TestCase):
    def test_spacing_at_turns_and_near_the_post(self):
        for span in (0.77, 1.046, 1.72):
            for sag in (0.128, 0.292):
                with self.subTest(span=span, sag=sag):
                    q = c.hitch(span, sag)
                    self.assertLess(q[-1, 1], -0.18)
                    np.testing.assert_array_equal(q[0], [0, 0, span])
                    s = c.distance(q)
                    self.assertGreater(np.diff(s).min(), 0.002)
                    angle = np.unwrap(np.arctan2(-q[:, 0], -q[:, 2]))
                    self.assertGreater(np.ptp(angle), 4 * np.pi)
                    p = subdivide(q)
                    along = c.distance(p)
                    i, j = cKDTree(p).query_pairs(0.034, output_type="ndarray").T
                    distant = np.abs(along[i] - along[j]) > 0.05
                    sep = np.linalg.norm(p[i[distant]] - p[j[distant]], axis=1)
                    self.assertGreater(sep.min(), 2 * c.RAD)
                    self.assertLess(sep.min(), 2 * c.RAD + 0.002)
                    u, v, t = c.transported(q)
                    np.testing.assert_allclose(np.cross(u, v), t, atol=2e-10)
                    strands = [subdivide(ply) for ply in c.three_strands(q)]
                    for k, strand in enumerate(strands):
                        reach = np.linalg.norm(strand[:, [0, 2]], axis=1)
                        self.assertGreater(reach.min(), c.PILE + c.STRAND)
                        for other in strands[k + 1 :]:
                            gap = cKDTree(strand).query(other)[0].min()
                            self.assertGreater(gap, 2 * c.STRAND)

    def test_deterministic_uv_normals_and_appearance(self):
        args = dict(origin=np.zeros(3), span=1.03, sag=0.198, c="a5864f", wear=0.87)
        v, f = build(c.tie, 343, **args)
        u, k = build(c.tie, 343, **args)
        np.testing.assert_array_equal(v, u)
        np.testing.assert_array_equal(f, k)
        plane = v[:, 11] == finishes.HEMP
        core = v[plane]
        self.assertGreater(len(core), 20000)
        self.assertLess(len(f), 82000)
        self.assertTrue(np.all((core[:, 6] >= 0) & (core[:, 6] <= 1)))
        self.assertTrue(np.all((core[:, 8:11] >= 0) & (core[:, 8:11] <= 1)))
        self.assertGreater(np.ptp(core[:, 8]), 0.25)
        np.testing.assert_allclose(np.linalg.norm(core[:, 3:6], axis=1), 1.0, atol=0.00001)
        a, b, d = v[f[plane[f[:, 0]]]].transpose(1, 0, 2)
        n = np.cross(b[:, :3] - a[:, :3], d[:, :3] - a[:, :3])
        self.assertTrue(np.all((n * (a[:, 3:6] + b[:, 3:6] + d[:, 3:6])).sum(axis=1) > 0))
        self.assertIn("generators/cordage.py", builder_sources(recipe("rural.pier@2").build))

    def test_story_cues_and_explicit_choice(self):
        for s in (
            "Hanfseil und seinem Knoten",
            "mastwurf",
            "A clove hitch.",
            "Close on a rope knot.",
            "A knotted handline.",
        ):
            self.assertTrue(mooring(s), s)
        for s in (
            "Ohne Knoten am Seil.",
            "Ein Knoten im Holz.",
            "ohne Mastwurf",
            "12 Knoten Wind am Handlauf.",
            "rope without a knot",
            "ein Hanfseil\nKnoten im Holz",
        ):
            self.assertFalse(mooring(s), s)
        self.assertNotIn("hitch", waterside.Pier.model_fields)
        with self.assertRaises(ValueError):
            waterside.Quayside(hitch=True, line=False)

    def test_upgraded_piles_keep_support_and_isolate_the_end_fitting(self):
        old = recipe("rural.pier@1")
        new = recipe("rural.pier@2")
        a = old.schema(width=1.28, length=3.48, height=0.36)
        b = new.schema(**a.model_dump())
        self.assertEqual(old.anchors(a), new.anchors(b))
        alt = new.schema(**a.model_dump(), hitch=True)
        for k, pos in new.anchors(b).items():
            if k != "tie":
                self.assertEqual(pos, new.anchors(alt)[k])
        plain, old_faces = build(old.build, 17, **a.model_dump())
        rich, rich_faces = build(new.build, 17, **b.model_dump())
        tied, tf = build(new.build, 17, **alt.model_dump())
        self.assertGreater(len(rich_faces), len(old_faces))
        self.assertGreater(len(tf), len(rich_faces))
        self.assertNotIn(finishes.HEMP, plain[:, 11])
        self.assertIn(finishes.HEMP, tied[:, 11])
        for kind in (finishes.CEDAR, finishes.ZINC):
            np.testing.assert_array_equal(rich[rich[:, 11] == kind], tied[tied[:, 11] == kind])
        # Include the rail, colours and fasteners from the next bay onward.
        beyond = lambda v: v[v[:, 2] > 2.0]
        np.testing.assert_array_equal(beyond(rich), beyond(tied))
        self.assertLess(float(tied[:, 1].min()), 0)
        self.assertAlmostEqual(new.anchors(b)["top"].pos[1], b.height)


class Design(Sandbox):
    def test_one_knot_target_for_both_camera_formats(self):
        source = self.root / "Dreh.md"
        write(
            source,
            "# Steg\n\n| Zeit | Bild |\n| --- | --- |\n| 0–1 | Am Bootssteg am Bergsee. |\n| 1–2 | Nah an einem Mastwurf. |\n",
        )
        guide = self.root / "Wahl.yaml"
        for i, params in enumerate(({}, dict(hitch=False))):
            out = self.root / f"Set{i}"
            write_yaml(guide, dict(density="bare", objects=dict(pier=dict(params=params))))
            result = self.cli(0, "design", source, "--out", out, "--guide", guide, "--preview-height", "0")
            self.assertTrue(result["staged"])
            spec = read(out / "venue.yaml")
            pier = next(o for o in spec["objects"] if o["id"] == "pier")
            self.assertEqual(pier["asset"], "rural.pier@2")
            self.assertEqual(pier["params"]["hitch"], not i)
            self.assertEqual(read(out / "board.yaml")["shots"][1]["target"], "pier:tie")

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_knot_closeup_and_seek(self):
        self.story = dict(
            version=1,
            id="cleat",
            title="Tie",
            fps=24,
            seed=3321,
            environment=dict(sun=[0.4, 0.74, -0.31], sun_rgb=[2.6, 2.1, 1.7], fill=[0.09, 0.104, 0.11]),
            objects=[
                dict(id="jetty", asset="rural.pier@2", params=dict(hitch=True, length=2.18, width=1.4))
            ],
            shots=[
                dict(
                    id="ply",
                    frames=8,
                    note="The eye",
                    camera=dict(
                        keys=[
                            dict(
                                t=t,
                                eye=[-0.689 - 0.091 * t, 1.173, -0.342],
                                aim=[-0.801, 1.08, 0.034],
                                fov=31,
                            )
                            for t in (0, 1)
                        ]
                    ),
                )
            ],
        )
        with Renderer(self.project(), Profile(144, 3, 64, 1024)) as r:
            first = r.frame(2, linear=True)
            self.assertTrue(np.isfinite(first).all())
            self.assertGreater(np.std(first), 0.002)
            self.assertGreater(np.abs(first - r.frame(6, linear=True)).mean(), 0.0001)
            np.testing.assert_array_equal(first, r.frame(2, linear=True))
