"""A rigid import keeps its original atlas, masks, support and registry entry."""

from copy import deepcopy

import numpy as np
from test_engine import Sandbox
from test_skin import create_model, cutout

from meridian import geo, glb
from meridian.glb_aging import ImportAging, dress, limit_foldover, stream_for_draw
from meridian.instances import plan
from meridian.io import checksum, write_yaml
from meridian.studies import study
from tools.make_carton import carton


def plates(doc, add):
    # A textured panel with an independently masked panel to its right.
    cutout(doc, add)
    del doc["skins"], doc["animations"], doc["nodes"][2]["skin"]
    first = doc["meshes"][0]["primitives"][0]
    attr = first["attributes"]
    del attr["JOINTS_0"], attr["WEIGHTS_0"]
    original = doc["materials"][0]
    original.update(emissiveFactor=[0, 0, 0], name="Leder")
    doc["materials"].append(deepcopy(original))
    original.update(alphaMode="OPAQUE")
    second = deepcopy(first)
    second["material"] = 1
    second["attributes"]["POSITION"] = add(
        [[0.5, -0.12, 0], [0.73, -0.12, 0], [0.73, 0.12, 0], [0.5, 0.12, 0]]
    )
    doc["meshes"][0]["primitives"].append(second)


class ImportedAging(Sandbox):
    def setUp(self):
        super().setUp()
        self.path = self.root / "assets/references/model.glb"
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(carton())
        self.model = glb.Model(self.path)

    def mesh(self, model, **options):
        v, f = geo.build(glb.build, 0, model=model, source="r123456", origin="base", scale=1)
        return dress(model, v, f, ImportAging(**options))

    def test_seed_seams_and_channels(self):
        v, f, *_ = self.mesh(self.model)
        options = dict(wear=0.81, damage=0.9, seed=378)
        aged, tri, _, lanes, report = self.mesh(self.model, **options)
        self.assertGreater(len(tri), len(f))
        self.assertGreater(report["max_shift_m"], 0.002)
        self.assertEqual(0, aged[:, 1].min())
        np.testing.assert_array_equal(v[:, 6:8], aged[: len(v), 6:8])
        np.testing.assert_allclose(np.linalg.norm(aged[:, 3:6], axis=1), 1.0, atol=2.0e-6)
        for group in np.unique(v[:, :3], axis=0):
            ids = np.flatnonzero((v[:, :3] == group).all(axis=1))
            self.assertTrue(np.all(aged[ids, :3] == aged[ids[0], :3]))
        again = self.mesh(self.model, **options)
        for i in [0, 1, 3]:
            np.testing.assert_array_equal(again[i], (aged, tri, None, lanes)[i])
        bent, _, _, stream, _ = self.mesh(self.model, damage=0.9, seed=378)
        self.assertIsNone(stream)
        np.testing.assert_array_equal(bent[:, :8], aged[:, :8])
        rub = self.mesh(self.model, wear=0.81, seed=378)[0]
        np.testing.assert_array_equal(v[:, :8], rub[:, :8])
        self.assertFalse(
            np.array_equal(aged[: len(v), :3], self.mesh(self.model, damage=0.9, seed=606)[0][: len(v), :3])
        )

    def test_limit_an_impact_that_would_turn_a_sliver_inside_out(self):
        v = np.zeros((3, 12), np.float32)
        v[:, 5] = 1
        v[1, 0] = 1
        v[2, 1] = 0.0001
        old = v[:, :6].copy()
        v[2, 1] = -0.01
        shift = np.array([0.0, 0.0, 1.0])
        limit = limit_foldover(v, np.array([[0, 1, 2]]), old, shift)
        self.assertTrue(0 < limit < 1)
        self.assertGreater(v[2, 1], 0)
        self.assertEqual(limit, shift[2])

    def test_subdivision_transfers_uv1_alpha_and_respects_masked_boundaries(self):
        create_model(self.path, plates)
        info = study(self.path)
        self.assertEqual(info["aging_slots"]["m0"]["surface"], "leather")
        self.assertEqual(info["aging_slots"]["m1"]["surface"], "protected")
        model = glb.Model(self.path)
        model.offset = 9
        v, _, aux, *_ = self.mesh(model)
        new, tri, uv1, stream, report = self.mesh(
            model, damage=0.81, wear=0.82, seed=17, surfaces={"m0": "steel"}
        )
        self.assertGreater(len(new), len(v))
        self.assertEqual(report["slots"]["m0"]["reason"], "override")
        np.testing.assert_array_equal(new[4:8], v[4:8])
        np.testing.assert_array_equal(stream[4:8], 0)
        np.testing.assert_array_equal(aux, uv1[: len(v)])
        np.testing.assert_allclose(uv1[:, :2], 1 - new[:, 6:8], atol=1.0e-6)
        np.testing.assert_allclose(uv1[:, 2], 0.8)
        np.testing.assert_array_equal(new[1:3, :3], v[1:3, :3])
        self.assertTrue(np.all(np.ptp(new[tri, 11], axis=1) == 0))
        safe = self.mesh(model, protect=["m0"], damage=1, wear=1)
        np.testing.assert_array_equal(v, safe[0])
        self.assertIsNone(safe[3])
        with self.assertRaisesRegex(ValueError, "unknown GLB material"):
            self.mesh(model, protect=["m3"], wear=0.4)
        with self.assertRaisesRegex(ValueError, "protected"):
            self.mesh(model, surfaces={"m1": "steel"}, damage=0.4)

    def test_variants_share_the_original_but_keep_their_own_wear_stream(self):
        sha = checksum(self.path)
        write_yaml(
            self.root / "references.yaml",
            dict(
                version=1,
                references=[
                    dict(id="r123456", kind="other", file="assets/references/model.glb", title="Test")
                ],
            ),
        )
        self.story["references"] = {
            "r123456": dict(
                role="mesh",
                origin="authored",
                rights="own",
                credit="Test",
                use="Test packaging",
                sha256=sha,
            )
        }
        opts = dict(wear=0.82, damage=0.9, seed=378)
        for i, aging in enumerate([{}, opts, opts, dict(opts, seed=521)]):
            params = dict(source="r123456", origin="foot", aging=aging)
            self.story["objects"].append(
                dict(
                    id=f"box{i}",
                    asset="library.glb@1",
                    params=params,
                    seed=3,
                    refs=["r123456"],
                    pos=[i, 0, 0],
                )
            )
        p = self.project()
        p.compile()
        a, b, c, d = [p.nodes[f"box{i}"] for i in range(4)]
        self.assertIsNone(a.import_wear)
        self.assertNotEqual(a.key, b.key)
        self.assertIs(b, c)
        self.assertNotEqual(b.key, d.key)
        layout = plan(p)
        self.assertTrue(layout.stats["enabled"])
        packed = stream_for_draw(p, "@world", layout)
        full = stream_for_draw(p, "@world")
        for part in layout.parts:
            end = len(p.nodes[part.owner].v)
            np.testing.assert_array_equal(
                packed[part.start : part.start + end], full[part.vertex : part.vertex + end]
            )
        self.assertEqual(checksum(self.path), sha)
