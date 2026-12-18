"""Exercise the two agent workflows through --json, from empty project to portable shot."""

from PIL import Image
from test_engine import Sandbox
from test_skin import create_model, with_shapes

from meridian.io import write_yaml
from meridian.project import Project


class AssetWorkflows(Sandbox):
    def test_delivery_contract(self):
        project = self.root / "example"
        project.mkdir()
        inbox = self.root / "in"
        color = inbox / "rgb"
        depth = inbox / "z"
        color.mkdir(parents=True)
        depth.mkdir()
        for i in range(3):
            Image.new("RGBA", (32, 24), (40 * i, 0, 128, 210)).save(color / f"shot-{i + 1}.png")
            Image.new("L", (32, 24), 46 * i).save(depth / f"z-{i + 1}.png")
        plate = inbox / "take.mplate"
        model = inbox / "face.glb"
        create_model(model, with_shapes)
        self.cli(0, "schema", "plate")
        self.cli(0, "describe", "library.actor@1")
        self.cli(0, "describe", "library.plate@1")
        data = self.cli(0, "pack-plate", color, "--depth", depth, "--fps", 24, "--out", plate)
        report = self.cli(0, "inspect-plate", plate)
        self.assertEqual(data["sha256"], report["sha256"])
        self.assertEqual(report["checked"], 3)
        sheet = self.root / "preview.jpg"
        study = self.cli(0, "study", plate, "--count", 6, "--columns", 2, "--out", sheet)
        self.assertEqual(study["sample_frames"], [0, 1, 2])
        self.assertTrue(sheet.exists())
        sk = self.cli(0, "study", model)
        self.assertTrue(sk["skinned"])
        self.assertIn("Raise", sk["morphs"][0]["targets"])
        self.cli(
            2,
            "ref-add",
            project,
            plate,
            "--role",
            "plate",
            "--origin",
            "supplied",
            "--rights",
            "study",
            "--credit",
            "Test",
            "--use",
            "Wrong rights",
        )
        names = []
        for f, role in [(plate, "plate"), (model, "mesh")]:
            result = self.cli(
                0,
                "ref-add",
                project,
                f,
                "--role",
                role,
                "--origin",
                "supplied",
                "--rights",
                "project",
                "--credit",
                "Test",
                "--use",
                "Exercise the CLI",
                "--bind",
            )
            names.append(next(iter(result["scene_references"])))
        lens = dict(keys=[dict(t=t, eye=[0, 0, 3], aim=[0, 0, 0], fov=32) for t in [0, 1]])
        scene = dict(
            version=1,
            id="pair",
            title="Pair",
            seed=57,
            fps=24,
            environment=dict(sun=[1, 1, 1]),
            objects=[
                dict(
                    id="performer",
                    asset="library.plate@1",
                    params=dict(
                        source=names[0], height_m=1, pivot=[0.5, 0.5], relief_m=0.13, camera_m=3.0, rows=18
                    ),
                ),
                dict(
                    id="actor",
                    asset="library.actor@1",
                    pos=[1, 0, -0.3],
                    params=dict(
                        source=names[1],
                        cues=[dict(clip="Lift", frame=0)],
                        expressions=[
                            dict(
                                node="Shell",
                                target="Raise",
                                keys=[dict(frame=0, value=0.0), dict(frame=2, value=1.0)],
                            )
                        ],
                    ),
                ),
            ],
            shots=[
                dict(
                    id="take",
                    frames=3,
                    note="Plate in front",
                    camera=lens,
                    portrait=lens,
                    subject="performer:middle",
                )
            ],
        )
        write_yaml(project / "studio/scene.yaml", scene)
        self.cli(0, "validate", project)
        self.cli(0, "compile", project)
        self.cli(0, "check", project, "--strict")
        self.cli(0, "check", project, "--strict", "--portrait")
        state = self.cli(0, "inspect", project, "--frame", 1)
        self.assertEqual(state["plates"]["performer"]["source_frame"], 1)
        self.assertAlmostEqual(state["actors"]["actor"]["morphs"][0]["values"]["Raise"], 0.5)
        snapshot = self.root / "frozen"
        registered = self.cli(0, "freeze", project, "--out", snapshot)
        self.assertEqual(registered["source"], Project(snapshot).identity)
        self.assertEqual(state, self.cli(0, "inspect", snapshot, "--frame", 1))
