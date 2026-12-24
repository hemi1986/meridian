"""Model sourcing uses small local fixtures and never contacts a real provider."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from meridian import geo, glb
from meridian.breakdown import breakdown
from meridian.design import design
from meridian.io import checksum, read, write, write_yaml
from meridian.model_fetch import Transfers
from meridian.project import Project
from meridian.prop_library import MeshFile, PropEntry, inspect_prop
from meridian.sourcing import acquire
from tools.make_carton import carton


class Sourcing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mesh = self.root / "tape.glb"
        self.mesh.write_bytes(carton())
        self.catalog = self.root / "catalog.yaml"
        self.offer = dict(
            file=self.mesh.name,
            words=["tape box"],
            functions=["audio-case"],
            detail="hero",
            origin="authored",
            rights="own",
            credit="Test scene",
            terms="Own design",
            source="Studio test, edition 1",
            sha256=checksum(self.mesh),
        )

    def plan(self, glb_aging=None, **changes):
        path = self.root / "Story.md"
        write(
            path,
            """# Studio
Werkstatt.
| Zeit | Bild |
| --- | --- |
| 0–2 | Nahaufnahme der Tonbandschachtel auf der Werkbank. |
""",
        )
        need = dict(
            function="audio-case",
            size_m={"width": 0.186},
            tolerance=0.05,
            maps=["base"],
            min_texture_px=512,
        )
        need.update(changes)
        guide = self.root / "Regie.yaml"
        write_yaml(
            guide,
            dict(
                density="bare",
                glb_aging=glb_aging,
                props=dict(tape=dict(words=["Tonbandschachtel"], need=need)),
                shots={"shot-001": {"target": "tape", "radius": 0.128}},
            ),
        )
        return breakdown(path, self.root / "order", guide=guide)

    def test_source_aged_glb_keep_hash_and_budget_for_subdivision(self):
        opts = dict(wear=0.81, damage=0.9, seed=378)
        write_yaml(self.catalog, dict(version=1, models=dict(box=self.offer)))
        order = self.plan(glb_aging=opts)
        result = acquire(order["report"], self.root / "stock", catalog=[self.catalog])
        self.assertTrue(result["ready"])
        model = read(result["report"])["objects"]["tape"]["model"]
        self.assertEqual(model["sha256"], self.offer["sha256"])
        self.assertEqual(model["aging"]["slots"]["m0"]["surface"], "paper")
        self.assertGreater(model["triangles"], model["aging"]["source_triangles"])
        draft = design(result["report"], self.root / "draft", preview_height=0)
        self.assertTrue(draft["staged"])
        p = Project(self.root / "draft/shoot/sets/set")
        p.compile()
        self.assertEqual(len(p.nodes["tape"].f), model["triangles"])
        self.assertEqual(p.nodes["tape"].aging_report, model["aging"])
        np.testing.assert_allclose(np.ptp(p.nodes["tape"].v[:, :3], axis=0), model["size_m"], rtol=1.0e-6)

    def test_aged_import_cannot_bypass_triangle_limit(self):
        write_yaml(self.catalog, dict(version=1, models=dict(box=self.offer)))
        order = self.plan(glb_aging=dict(damage=0.9, seed=378), max_triangles=70)
        result = acquire(order["report"], self.root / "stock", catalog=[self.catalog])
        self.assertFalse(result["ready"])
        row = read(result["selection"])["decisions"]["tape"]["candidates"][0]
        self.assertIn("triangle_budget", row["issues"])

    def test_select_fit_and_replay_without_supplier(self):
        order = self.plan()
        query = read(order["requests"])["requests"]["tape"]
        self.assertEqual((query["support"], query["detail"]), ("table", "hero"))
        offers = dict(
            useful=self.offer,
            offsize=dict(self.offer, scale=0.6),
            low=dict(self.offer, detail="background"),
            closer=dict(self.offer, scale=0.96),
            mistagged=dict(self.offer, functions=["container"]),
            unrelated=dict(self.offer, functions=["suitcase"], file="private.glb"),
            unauthorized=dict(self.offer, rights="study"),
            incomplete=dict(self.offer, source="", terms="unknown"),
            remote=dict(self.offer, file="other.glb", download="https://models.example.org/tape.glb"),
            changed=dict(self.offer, sha256="0" * 64),
            other=dict(self.offer, origin="supplied", rights="project", project="foreign"),
        )
        write_yaml(self.catalog, dict(version=1, models=offers))
        result = acquire(order["report"], self.root / "stock", catalog=[self.catalog])
        self.assertTrue(result["ready"])
        self.assertEqual(result["selected"], {"tape": "useful"})
        rows = read(result["selection"])["decisions"]["tape"]["candidates"]
        rejected = {r["candidate"]: r["issues"] for r in rows}
        self.assertEqual(rejected["low"], ["insufficient_detail"])
        self.assertIn("size_width", rejected["offsize"])
        self.assertIn("missing_source", rejected["incomplete"])
        self.assertIn("missing_terms", rejected["incomplete"])
        self.assertIn("rights_not_cleared", rejected["unauthorized"])
        self.assertIn("wrong_project", rejected["other"])
        self.assertIn("unusable_model", rejected["changed"])
        self.assertIn("local_match_available", rejected["remote"])
        self.assertNotIn("unrelated", rejected)
        self.assertNotIn("mistagged", rejected)
        self.assertEqual(len(list((self.root / "stock").rglob("*.glb"))), 1)
        self.mesh.unlink()
        self.catalog.unlink()
        again = acquire(order["report"], self.root / "again", catalog=[result["catalog"]])
        self.assertEqual(again["selected"], result["selected"])
        stage = design(again["report"], self.root / "draft", draft_only=True)
        plan = read(stage["report"])
        self.assertEqual(plan["props"]["tape"]["sha256"], self.offer["sha256"])
        self.assertAlmostEqual(plan["lenses"]["shot-001"]["bias"][1], 0.0108, places=5)
        entry = read(self.root / "draft/studio/studies.json")[plan["props"]["tape"]["id"]]
        self.assertEqual(entry["provenance"]["candidate"], "useful")
        guide = read(again["guide"])
        guide["props"]["tape"]["mesh"]["credit"] = "changed"
        write_yaml(again["guide"], guide)
        with self.assertRaisesRegex(ValueError, "rights changed"):
            design(again["report"], self.root / "changed", draft_only=True)
        self.assertFalse((self.root / "changed").exists())

    def test_request_binding_materials_and_tie(self):
        order = self.plan(maps=["normal"])
        query = read(order["requests"])["requests"]["tape"]
        response = dict(self.offer, request=query["request"], words=[], functions=[])
        write_yaml(
            self.catalog,
            dict(version=1, models=dict(reply=response, stale=dict(response, request="b" * 64))),
        )
        result = acquire(order["report"], self.root / "unusable", catalog=[self.catalog])
        decisions = read(result["selection"])["decisions"]["tape"]
        self.assertEqual([x["candidate"] for x in decisions["candidates"]], ["reply"])
        self.assertIn("missing_map_normal", decisions["candidates"][0]["issues"])
        self.assertFalse(result["ready"])
        self.assertEqual(read(result["requests"])["requests"]["tape"]["request"], query["request"])
        self.assertFalse(list((self.root / "unusable").rglob("*.glb")))
        guide = read(order["guide"])
        rule = guide["props"]["tape"]["need"]
        rule["maps"] = ["base"]
        write_yaml(order["guide"], guide)
        write_yaml(self.catalog, dict(version=1, models=dict(one=self.offer, two=self.offer)))
        ambiguous = acquire(order["report"], self.root / "tie", catalog=[self.catalog])
        self.assertEqual(read(ambiguous["selection"])["decisions"]["tape"]["tied"], ["one", "two"])
        self.assertFalse(ambiguous["ready"])
        rule["prefer"] = "two"
        write_yaml(order["guide"], guide)
        picked = acquire(order["report"], self.root / "pick", catalog=[self.catalog])
        self.assertEqual(picked["selected"], {"tape": "two"})

    def test_units_orientation_and_bottom_are_applied_to_the_mesh(self):
        mesh = MeshFile(
            file=self.mesh.name,
            credit="Demo",
            origin="authored",
            rights="own",
            use="Check the axis mapping.",
        )
        entry = PropEntry(mesh=mesh, unit="cm", up="+z", front="-y", pivot="foot")
        info, _ = inspect_prop("demo", entry, self.root)
        vertices, faces = geo.build(glb.build, 1, model=glb.Model(self.mesh), **info["params"])
        self.assertTrue(len(faces))
        np.testing.assert_allclose(np.ptp(vertices[:, :3], axis=0), info["size_m"], rtol=1e-6)
        np.testing.assert_allclose(info["size_m"], [0.00186, 0.00194, 0.000216], rtol=1e-5)
        self.assertAlmostEqual(vertices[:, 1].min(), 0, places=7)
        with self.assertRaisesRegex(ValueError, "perpendicular"):
            PropEntry(mesh=mesh, up="-y", front="+y")

    def test_network_is_opt_in_hash_checked_and_redirect_free(self):
        url = "https://models.example.org/tape.glb"
        mesh = MeshFile(
            file="download.glb",
            credit="Demo",
            origin="authored",
            rights="own",
            use="Test download only.",
            sha256=self.offer["sha256"],
        )
        with patch("meridian.model_fetch.http.client.HTTPSConnection") as start:
            client = Transfers(self.root / "download", ["models.example.org"])
            with self.assertRaisesRegex(ValueError, "not_enabled"):
                Transfers(self.root, []).resolve(self.root, mesh, url)
            with self.assertRaisesRegex(ValueError, "not_enabled"):
                client.resolve(self.root, mesh, url.replace("models.", "other.models."))
            with self.assertRaisesRegex(ValueError, "pinned"):
                client.resolve(self.root, mesh.model_copy(update={"sha256": None}), url)
            start.assert_not_called()
            reply = start.return_value.getresponse.return_value
            reply.status = 302
            with self.assertRaisesRegex(ValueError, "302"):
                client.resolve(self.root, mesh, url)
            reply.status, reply.length = 200, None
            reply.read.side_effect = [b"bad", b""]
            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                client.resolve(self.root, mesh, url)
            self.assertFalse(list((self.root / "download").glob("*.glb")))
            reply.read.side_effect = [self.mesh.read_bytes(), b""]
            folder, pinned = client.resolve(self.root, mesh, url)
            self.assertEqual(checksum(folder / pinned.file), mesh.sha256)
