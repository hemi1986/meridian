"""Select rigid models from a local vocabulary and replay without the source library."""

from pathlib import Path

import numpy as np
from PIL import Image
from test_engine import Sandbox

from meridian.artdirection import Guide, mentions, prop_words
from meridian.design import design
from meridian.io import checksum, read, write, write_yaml
from meridian.project import Project
from meridian.workspace import freeze
from tools.make_carton import carton
from tools.make_oiler import make


def credit(filename):
    return dict(
        file=filename,
        rights="own",
        origin="authored",
        credit="Test </script>",
        use="The only marked tin on the table.",
    )


class PropLibrary(Sandbox):
    def setUp(self):
        super().setUp()
        self.page = self.root / "request/Storyboard.md"
        self.guide = self.root / "fundus/Guide.yaml"
        self.path = make(self.guide.parent / "models/tin.mprop")
        self.target = self.root / "design"
        self.mesh = credit(r"models\tin.mprop")
        self.tin = dict(
            words=["Motoröldose", "Motoröldosen", "North oil can", "blue wrench"],
            on="table",
            anchor="label",
            mesh=self.mesh,
        )
        self.rules = dict(density="bare", props={"tin": self.tin})
        self.storyboard("Nahaufnahme der Motoröldose.")
        self.save()

    def save(self):
        write_yaml(self.guide, self.rules)

    def storyboard(self, *shots):
        header = "# Werkstatt\n\n| Zeit | Bild |\n| --- | --- |\n"
        write(self.page, header + "".join(f"| {i}–{i + 1} | {s} |\n" for i, s in enumerate(shots)))

    def build(self, **kw):
        self.save()
        return design(self.page, self.target, guide=self.guide, **kw)

    def test_inventory_stage_freeze_and_portable_guide(self):
        before = checksum(self.guide)
        scan = self.cli(0, "design-library", "--guide", self.guide)["props"]["tin"]
        self.assertEqual(scan["asset"], "library.prop@1")
        self.assertEqual(scan["sha256"], checksum(self.path))
        self.assertEqual(scan["anchors"], ["label", "neck"])
        self.assertAlmostEqual(scan["size_m"][1], 0.1895, places=5)
        self.assertEqual(before, checksum(self.guide))
        self.assertFalse((self.guide.parent / "assets").exists())
        result = self.cli(
            0, "design", self.page, "--guide", self.guide, "--preview-height", "96", "--out", self.target
        )
        self.assertTrue(result["staged"])
        self.assertEqual(result["views"], 1)
        for key in ("board", "guide", "report"):
            result[key] = Path(result[key])
        plan = read(result["report"])
        self.assertEqual(plan["targets"]["shot-001"], "tin:label")
        self.assertEqual(plan["objects"]["table"]["source"], "support")
        self.assertEqual(plan["objects"]["tin"]["support"], "table")
        uid = scan["id"]
        self.assertEqual(plan["objects"]["tin"]["mesh"], uid)
        self.assertEqual(read(result["board"])["shots"][0]["refs"], [uid])
        local = read(result["guide"])["props"]["tin"]["mesh"]
        self.assertEqual(local["sha256"], scan["sha256"])
        rel = f"assets/references/{uid}.mprop"
        self.assertEqual(local["file"], rel)
        self.assertNotIn("Test </script>", (self.target / "Design.html").read_text("utf8"))
        self.assertFalse(read(self.target / "brief.json")["studies"])
        self.path.unlink()
        p = Project(self.target / "shoot/sets/set")
        p.compile()
        self.assertEqual(p.scene.references[uid].rights, "own")
        self.assertEqual(len(p.nodes["tin"].f), scan["triangles"])
        self.assertIn("tin:label", p.rig.matrices(0))
        frozen = self.root / "frozen"
        freeze(p, frozen)
        self.assertEqual(Project(frozen).geometry, p.geometry)
        other = self.root / "replay"
        again = design(
            self.target / "brief.json", other, guide=self.target / "guide.yaml", preview_height=0
        )
        self.assertTrue(again["staged"], again)
        self.assertEqual(read(other / "design.json")["files"], plan["files"])
        self.assertEqual(again["signature"], result["signature"])
        (self.target / rel).write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "sha256"):
            design(
                self.target / "brief.json",
                self.root / "fail",
                guide=self.target / "guide.yaml",
                draft_only=True,
            )
        self.assertFalse((self.root / "fail").exists())

    def test_compounds_do_not_select_an_unintended_support_or_litter(self):
        for text in ("Von der Werkbank blättert der Lack.", "Abblätternde Farbe."):
            self.assertNotIn("leaves", mentions(text)[0])
        self.assertIn("leaves", mentions("Auf den Bodendielen liegen nasse Blätter.")[0])
        self.assertEqual(list(mentions("Schreibtischlampe")[0]), ["lamp"])
        self.assertEqual(list(mentions("Tischlampe auf dem Tisch")[0]), ["lamp", "table"])

    def test_longest_match_and_local_negation(self):
        spec = Guide.model_validate(
            dict(
                props={
                    "tin": self.tin,
                    "blue": dict(words=["blue"]),
                    "oilcan": dict(words=["oil can"]),
                }
            )
        )
        lookup = prop_words(spec.props)
        hits, no, hints = mentions("Blue wrench. Ohne North oil can. Oil can. Drei Motoröldosen.", lookup)
        self.assertEqual(hits, dict(tin="blue wrench", oilcan="oil can"))
        self.assertEqual(no, dict(tin="north oil can"))
        self.assertEqual(hints["tin"][-1], ["drei"])
        self.assertEqual(mentions("Blue, wrench", lookup)[0], dict(blue="blue", tools="wrench"))
        self.assertEqual(mentions("Blue ohne wrench", lookup)[:2], ({"blue": "blue"}, {"tools": "wrench"}))
        self.assertEqual(mentions("MOTOROELDOSE", lookup)[0], {"tin": "motoroeldose"})
        self.assertNotIn("tin", mentions("Motoröldosensammlung", lookup)[0])
        self.assertNotIn("tin", mentions("Blue\nwrench", lookup)[0])

    def test_count_anchor_and_duplicate_hash(self):
        self.storyboard("Zwei Motoröldosen auf der Werkbank.", "Nah an der zweiten Dose.")
        self.rules["shots"] = {"shot-002": dict(target="tin-002:neck")}
        result = self.build(preview_height=0)
        self.assertTrue(result["staged"], result)
        plan = read(result["report"])
        self.assertEqual(plan["targets"], {"shot-001": "tin-001:label", "shot-002": "tin-002:neck"})
        p = Project(self.target / "shoot/sets/set")
        self.assertEqual(len(p.refs), 1)
        self.assertTrue({"tin-001", "tin-002"} <= p.rig.ids.keys())
        self.assertEqual(read(result["board"])["shots"][1]["refs"], [plan["props"]["tin"]["id"]])

    def test_suppressed_models_are_not_opened_or_distributed(self):
        self.storyboard("Eine Tasse ohne Motoröldose.")
        self.rules["props"]["secret"] = dict(words=["Étagère"], mesh=credit("private/secret.mprop"))
        self.path.unlink()
        self.assertTrue(self.build(draft_only=True)["ok"])
        self.assertFalse(read(self.target / "references.yaml")["references"])
        guide = read(self.target / "guide.yaml")
        self.assertEqual(guide["props"], {"tin": {"words": self.tin["words"]}})
        for doc in ("design.json", "guide.yaml", "Design.html", "studio/studies.json"):
            content = (self.target / doc).read_text("utf8")
            self.assertNotIn("secret", content)
            self.assertNotIn("tin.mprop", content)
            self.assertNotIn("Test <", content)
        plan = read(self.target / "design.json")
        self.assertNotIn("tin", plan["objects"])
        self.assertEqual(plan["analysis"]["negatives"], {"tin": "motoroeldose"})
        second = self.root / "again"
        design(self.target / "brief.json", second, guide=self.target / "guide.yaml", draft_only=True)
        self.assertEqual(read(second / "design.json")["files"], plan["files"])
        self.storyboard("Motoröldose.")
        with self.assertRaisesRegex(ValueError, "needs a mesh"):
            design(self.page, self.root / "missing", guide=self.target / "guide.yaml", draft_only=True)

    def test_hand_selected_from_photo_binds_both_roles(self):
        self.storyboard("Auf der Tischplatte.")
        Image.new("RGB", (80, 100), "lightgray").save(self.page.parent / "Study.png")
        self.rules["observations"] = [dict(source="Study.png", subjects=["tin"])]
        self.rules["shots"] = {"shot-001": dict(target="tin:neck")}
        result = self.build(draft_only=True)
        plan = read(result["report"])
        self.assertEqual(plan["objects"]["tin"]["source"], "observation")
        self.assertEqual(plan["targets"]["shot-001"], "tin:neck")
        keys = read(self.target / "studio/studies.json")
        self.assertEqual(set(keys), set(read(result["board"])["shots"][0]["refs"]))
        self.assertEqual({row["role"] for row in keys.values()}, {"mood", "mesh"})
        self.assertEqual(len(read(self.target / "brief.json")["studies"]), 1)
        second = self.root / "again"
        design(self.target / "brief.json", second, guide=self.target / "guide.yaml", draft_only=True)
        for f in ("references.yaml", "studio/studies.json", "venue.yaml", "guide.yaml", "board.yaml"):
            self.assertEqual(checksum(self.target / f), checksum(second / f), f)

    def test_rigid_glb_with_named_support_and_metric_scale(self):
        self.storyboard("Eine Streichholzschachtel.")
        source = self.guide.parent / "box.glb"
        source.write_bytes(carton())
        self.rules["props"] = {
            "box": dict(words=["Streichholzschachtel"], mesh=credit("box.glb"), on="drawers", scale=0.55)
        }
        self.rules.update(setting="archive", density="sparse")
        result = self.build(preview_height=0)
        self.assertTrue(result["staged"], result)
        plan = read(result["report"])
        asset = plan["props"]["box"]
        self.assertEqual(asset["asset"], "library.glb@1")
        self.assertEqual(asset["params"], dict(source=asset["id"], origin="base", scale=0.55))
        self.assertEqual(plan["objects"]["drawers"]["count"], 1)
        self.assertEqual(plan["objects"]["box"]["support"], "drawers")
        p = Project(self.target / "shoot/sets/set")
        p.compile()
        np.testing.assert_allclose(np.ptp(p.nodes["box"].v[:, :3], axis=0), asset["size_m"], rtol=1.0e-6)
        self.assertAlmostEqual(p.nodes["box"].v[:, 1].min(), 0, places=6)

    def test_two_items_one_copy_with_different_finishes(self):
        self.rules["props"]["other"] = dict(
            mesh=self.mesh, words=["Reserve"], on="table", finish_map={"brass": "copper"}
        )
        self.storyboard("Die Motoröldose und eine Reserve.")
        result = self.build(preview_height=0)
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(list((self.target / "assets/references").glob("*.mprop"))), 1)
        p = Project(self.target / "shoot/sets/set")
        p.compile()
        self.assertNotEqual(p.nodes["tin"].key, p.nodes["other"].key)
        self.assertFalse(np.array_equal(p.nodes["tin"].v[:, 11], p.nodes["other"].v[:, 11]))
        self.assertEqual(len(p.refs), 1)

    def test_validate_vocabulary_and_permissions(self):
        for change in (
            dict(words=["*"]),
            dict(words=["ohne Lampe"]),
            dict(words=["a b c d e f"]),
            dict(words=["Öler", "Oeler"]),
            dict(words=["\n"]),
            dict(words=["A, B"]),
            dict(mesh=credit("../tin.mprop")),
            dict(mesh=credit(r"C:\models\tool.mprop")),
            dict(mesh=credit(r"models\..\obj.glb")),
            dict(mesh=credit("http://example.test/tin.glb")),
            dict(mesh=credit("script.py")),
            dict(mesh=credit("x.glb:other.mprop")),
            dict(mesh=dict(self.mesh, rights="study")),
            dict(mesh=dict(self.mesh, rights="project")),
            dict(mesh=dict(self.mesh, origin="cloud-model")),
            dict(mesh=dict(self.mesh, origin="local-model", model="A")),
            dict(scale=2),
            dict(mesh=credit("box.glb"), anchor="test"),
            dict(mesh=credit("box.glb"), finish_map={"brass": "steelwork"}),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                Guide.model_validate(dict(props={"tin": dict(self.tin, **change)}))
        for key in ("table", "room", "floor", "hall"):
            with self.assertRaisesRegex(ValueError, "reserved"):
                Guide.model_validate(dict(props={key: self.tin}))
        with self.assertRaisesRegex(ValueError, "duplicate prop phrase"):
            Guide.model_validate(dict(props={"one": self.tin, "two": dict(words=["MoToRoElDose"])}))
        with self.assertRaisesRegex(ValueError, "set placement"):
            Guide.model_validate(
                dict(props={"one": self.tin}, objects={"one": dict(params={"source": "raabbcc"})})
            )

    def test_rejected_imports_publish_nothing(self):
        for change, message in (
            (dict(anchor="invisible"), "missing anchor"),
            (dict(mesh=dict(self.mesh, sha256="0" * 64)), "sha256"),
            (dict(mesh=dict(self.mesh, file="lost.mprop")), "missing local"),
            (dict(finish_map={"textile": "copper"}), "no textile"),
        ):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                self.rules["props"]["tin"] = dict(self.tin, **change)
                self.build(draft_only=True)
            self.assertFalse(self.target.exists())
        self.rules["props"]["tin"] = self.tin
        self.rules["props"]["other"] = dict(words=["Otto"], mesh=dict(self.mesh, credit="Other"))
        self.rules["objects"] = {"other": {}}
        with self.assertRaisesRegex(ValueError, "conflicting credits"):
            self.build(draft_only=True)
        self.assertFalse(self.target.exists())
        self.rules["props"].pop("other")
        self.rules["objects"].clear()
        self.path.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "Meridian prop"):
            self.build(draft_only=True)
        self.assertFalse(self.target.exists())

    def test_only_the_camera_requests_it(self):
        self.storyboard("Nahaufnahme vom Etikett.")
        self.rules["shots"] = {"shot-001": {"target": "tin:label"}}
        result = self.build(draft_only=True)
        self.assertEqual(read(result["report"])["objects"]["tin"]["source"], "camera")

    def test_guide_explicit_placement_no_alias_and_provenance(self):
        self.storyboard("Holz und Messing.")
        self.tin["words"] = []
        self.tin["mesh"].update(
            origin="local-model", model="example", prompt="Studio test, no actual generator", seed=719
        )
        self.rules["objects"] = {"tin": dict(pos=[1, 0, 1], yaw=63)}
        self.rules["shots"] = {"shot-001": dict(target="tin:label")}
        result = self.build(draft_only=True)
        details = read(result["report"])["objects"]["tin"]
        self.assertEqual(details["support"], "world")
        self.assertEqual(details["pos"], [1, 0, 1])
        self.assertEqual(details["yaw"], 63)
        role = read(self.target / "studio/studies.json")[details["mesh"]]
        self.assertEqual(role["origin"], "local-model")
        self.assertEqual(role["seed"], 719)

    def test_photo_measurement_scales_all_glb_axes_once(self):
        self.storyboard("Eine Packung auf der Werkbank.")
        Image.new("RGB", (192, 96), "gray").save(self.page.parent / "Ruler.png")
        gauge = dict(
            object="box",
            field="width",
            span=[[0, 0], [0.5, 0]],
            baseline=[[0, 0], [0, 0.5]],
            baseline_m=0.078,
            assumption="Side by side in the same plane.",
        )
        self.rules.update(
            props={"box": dict(words=["Packung"], mesh=credit("box.glb"), on="table")},
            observations=[dict(source="Ruler.png", measurements=[gauge])],
        )
        (self.guide.parent / "box.glb").write_bytes(carton())
        result = self.build(draft_only=True)
        item = read(result["report"])["props"]["box"]
        self.assertEqual(item["measured_m"], {"width": 0.156})
        self.assertAlmostEqual(item["size_m"][0], 0.156)
        np.testing.assert_allclose(
            np.asarray(item["unscaled_m"]) * item["params"]["scale"], item["size_m"], rtol=1.0e-12
        )
        again = design(
            self.target / "brief.json", self.root / "again", guide=result["guide"], draft_only=True
        )
        self.assertEqual(read(again["report"])["props"]["box"], item)
        self.rules["props"]["box"]["scale"] = 1.0
        self.save()
        with self.assertRaisesRegex(ValueError, "scale or an image"):
            design(self.page, self.root / "conflict", guide=self.guide, draft_only=True)
        self.rules["props"]["box"].pop("scale")
        self.rules["observations"][0]["measurements"].append(dict(gauge, field="height"))
        self.save()
        with self.assertRaisesRegex(ValueError, "one of width"):
            design(self.page, self.root / "double", guide=self.guide, draft_only=True)

    def test_skin_and_joints_belong_to_actor_workflow(self):
        from test_skin import create_model

        create_model(self.guide.parent / "puppet.glb")
        self.rules["props"]["tin"] = dict(words=["Motoröldose"], mesh=credit("puppet.glb"))
        with self.assertRaisesRegex(ValueError, "rigid GLB"):
            self.build(draft_only=True)
        self.assertFalse(self.target.exists())

    def test_resolved_path_must_stay_below_guide(self):
        alias = self.guide.parent / "alias.mprop"
        elsewhere = self.root / "other.mprop"
        self.path.rename(elsewhere)
        try:
            alias.symlink_to(elsewhere)
        except OSError:
            # Standard Windows accounts may lack permission for symlinks.
            # Exercise the same post-resolution boundary with a simulated link.
            from unittest.mock import patch

            resolve = Path.resolve

            def simulate(path, *args, **kwargs):
                return elsewhere if path == alias else resolve(path, *args, **kwargs)

            self.enterContext(patch.object(Path, "resolve", simulate))
        self.mesh.update(file="alias.mprop")
        with self.assertRaisesRegex(ValueError, "project-relative"):
            self.build(draft_only=True)
        self.assertFalse(self.target.exists())

    def test_reject_unavailable_host_or_anchor(self):
        self.rules["exclude"] = ["table"]
        with self.assertRaisesRegex(ValueError, "table was excluded"):
            self.build(draft_only=True)
        self.rules.pop("exclude")
        self.rules["shots"] = {"shot-001": dict(target="tin:impossible")}
        with self.assertRaisesRegex(ValueError, "missing anchor"):
            self.build(draft_only=True)
        self.rules["shots"]["shot-001"]["target"] = "tin:label"
        self.rules["exclude"] = ["tin"]
        with self.assertRaisesRegex(ValueError, "targeted and excluded"):
            self.build(draft_only=True)
