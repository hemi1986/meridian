"""Author once outside the application. Read data only on a fresh machine."""

import numpy as np
from test_engine import Sandbox

from meridian import forge
from meridian.io import checksum
from meridian.project import Project
from meridian.workspace import freeze
from tools.make_oiler import make


class Props(Sandbox):
    def setUp(self):
        super().setUp()
        self.path = make(self.root / "tin.mprop")

    def test_roundtrip_without_builder_and_mounted_child(self):
        again = make(self.root / "again.mprop")
        self.assertEqual(checksum(again), checksum(self.path))
        with self.assertRaisesRegex(ValueError, "new"):
            make(again)
        media = self.cli(0, "study", self.path)
        self.assertEqual(media["kind"], "prop")
        self.assertAlmostEqual(media["lower"][1], 0)
        self.assertIn("neck", media["anchors"])
        role = self.cli(
            0,
            "ref-add",
            self.root,
            self.path,
            "--role",
            "mesh",
            "--origin",
            "authored",
            "--rights",
            "own",
            "--credit",
            "Test",
            "--use",
            "Keep the cap attached to the tin",
            "--bind",
        )
        key = next(iter(role["scene_references"]))
        self.story["references"] = role["scene_references"]
        self.story["objects"] = [
            dict(
                id="housing",
                asset="library.prop@1",
                params=dict(source=key),
                motion=dict(type="spin", axis="y", degrees_sec=90),
            ),
            dict(
                id="cap",
                asset="kit.solid@1",
                attach="housing:neck",
                pos=[0, 0.006, 0],
                params=dict(size=[0.035, 0.012, 0.035]),
            ),
        ]
        p = self.project()
        p.compile()
        self.assertEqual(len(p.nodes["housing"].f), media["triangles"])
        path = self.root / "portable"
        freeze(p, path)
        q = Project(path)
        self.assertEqual(p.geometry, q.geometry)
        for frame in (0, 14, 23):
            m = q.rig.matrices(frame)
            np.testing.assert_allclose(
                m["cap"][:3, 3], (m["housing"] @ [-0.033, 0.1955, 0, 1])[:3], atol=1e-8
            )
        self.story["objects"][0]["asset"] = "library.glb@1"
        with self.assertRaisesRegex(ValueError, "registered"):
            self.project()
        (path / role["file"]).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "changed reference"):
            Project(path)

    def test_pack_replaces_original_generators_but_keeps_mounts_and_motion(self):
        from meridian.catalog import ASSETS
        from meridian.io import read

        self.story["objects"] = [
            dict(
                id="housing",
                asset="layby.pickup@1",
                motion=dict(
                    type="path",
                    keys=[dict(frame=0, pos=[0, 0, -1.7]), dict(frame=14, pos=[0, 0, 0], curve="brake")],
                ),
            ),
            dict(
                id="hand",
                asset="layby.axle@1",
                attach="housing:front",
                motion=dict(type="axle", radius=0.37),
            ),
            dict(
                id="glow", asset="kit.solid@1", attach="housing:headlamp", params=dict(size=[0.1, 0.1, 0.1])
            ),
        ]
        p = self.project()
        p.compile()
        out = self.root / "pack"
        result = self.cli(0, "freeze", self.root, "--out", out, "--props")
        self.assertEqual(result["packed"], 3)
        self.assertEqual(result["kept"], {})
        self.assertEqual(checksum(out / "props.json"), read(out / "snapshot.json")["files"]["props.json"])
        removed = {k: ASSETS.pop(k) for k in ("layby.pickup@1", "layby.axle@1")}
        try:
            q = Project(out)
            q.compile()
            for k, v in p.nodes.items():
                np.testing.assert_array_equal(q.nodes[k].v, v.v)
                np.testing.assert_array_equal(q.nodes[k].f, v.f)
            for t in (0, 7.125, 14, 23):
                poses = q.rig.matrices(t)
                for k, v in p.rig.matrices(t).items():
                    np.testing.assert_array_equal(v, poses[k])
        finally:
            ASSETS.update(removed)
        self.cli(2, "freeze", self.root, "--out", out, "--props")

    def test_reader_refuses_excess_data_bad_normals_or_indices(self):
        data = forge.Prop(self.path)
        v = data.v.copy()
        for col, bad in [
            (0, float("nan")),
            (5, 3.0),
            (11, 28),
            (11, 32),
            (11, 305),
            (8, -1),
            (6, float("inf")),
        ]:
            v[:] = data.v
            v[:, col] = bad
            with self.assertRaises(ValueError):
                forge.save(self.root / "bad.mprop", v, data.f, title="invalid")
        for tri in ([[0, 0, 1]], [[0, -1, 1]], [[0, len(v), 1]], [[0, 0.5, 1]]):
            with self.assertRaises(ValueError):
                forge.validate(data.v, np.array(tri))
        raw = self.path.read_bytes()
        for broken in (
            raw[:-1],
            raw + b"excess",
            b"unknown",
            raw[:10],
            forge.HEADER.pack(forge.MAGIC, 3, 200000000, 4),
        ):
            self.path.write_bytes(broken)
            with self.assertRaises(ValueError):
                forge.Prop(self.path)
        self.assertFalse((self.root / "bad.mprop").exists())
