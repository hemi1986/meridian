"""Surface picks stay on a moving mesh through skinning, shape keys and recuts."""

import copy
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model, cutout, with_shapes

from meridian.contact import Pin, Subset, Surfaces
from meridian.contact import deform as skin_kernel
from meridian.io import read, write_json, write_yaml
from meridian.project import Project
from meridian.proof import ContactTest, simulation
from meridian.surfaces import query


class ContactTests(Sandbox):
    def make(self, edit=None, **options):
        asset = self.root / "assets/references/hinge.glb"
        asset.parent.mkdir(parents=True, exist_ok=True)
        create_model(asset, edit)
        self.wall = dict(
            id="wall",
            asset="kit.solid@1",
            pos=[0, 0, -0.07],
            params=dict(surface="enamel", size=[2, 1.6, 0.06]),
        )
        self.story = make_scene(self.root, asset, [actor(**options), self.wall], 25, role="mesh")
        self.rules = self.root / "checks.yaml"
        return Project(self.root)

    def pins(self):
        packet = self.cli(
            0, "inspect", self.root, "--frame", 0, "--height", 180, "--pixel", 196, 97, "--pixel", 84, 100
        )["surfaces"]
        self.assertEqual(packet["method"], "posed-substrate")
        self.assertEqual([x["object"] for x in packet["samples"]], ["hinge", "wall"])
        point, support = (x["pin"] for x in packet["samples"])
        return dict(
            kind="contact",
            id="sole",
            metric="gap_m",
            start=0,
            stop=25,
            maximum=0.041,
            point=point,
            support=support,
        )

    def save(self, *checks):
        write_yaml(self.rules, dict(version=1, fps=24, frames=25, checks=list(checks)))

    def test_picking_skin_and_morph_in_both_formats_never_mutates_frame_zero(self):
        p = self.make(with_shapes)
        lines = Surfaces(p)
        original = p.nodes["hinge"].v.copy()
        for frame in (0, 16, 5, 3):
            for tall, w, h in ((False, 320, 180), (True, 180, 320)):
                # Project an independent combination of the undeformed and animated vertices.
                theta = np.pi * frame / 48
                x, y = 0.375, -0.12 + 0.25 * frame / 24
                b = np.array(
                    [
                        0.125 + x * np.cos(theta) - y * np.sin(theta),
                        x * np.sin(theta) + y * np.cos(theta),
                        0,
                    ]
                )
                y = 0.12 + 0.06 * frame / 24
                c = np.array(
                    [
                        0.125 + x * np.cos(theta) - y * np.sin(theta),
                        x * np.sin(theta) + y * np.cos(theta),
                        0,
                    ]
                )
                a = np.array([-0.58, -0.12, 0])
                center = (a + b + c) / 3
                camera = p.rig.camera(frame, tall)
                uv = camera.project(center, w / h)[:2]
                pixel = [int(u * n) for u, n in zip(uv, (w, h))]
                got = query(p, frame, tall, 180, [pixel])["samples"][0]
                pin = Pin.model_validate(got["pin"])
                self.assertEqual(pin.object, "hinge")
                self.assertEqual(pin.triangle, 0)
                lines.check(pin)
                result, basis = lines.sample(pin, frame, p.rig.matrices(frame))
                np.testing.assert_allclose(result, pin.weights @ np.array([a, b, c]), atol=2e-6)
                np.testing.assert_allclose(got["world_xyz_m"], result, atol=1e-7)
                np.testing.assert_allclose(got["normal_world"], basis[2], atol=1e-7)
        np.testing.assert_array_equal(original, p.nodes["hinge"].v)

    def test_picks_through_glb_cutout_keep_the_first_opaque_surface(self):
        p = self.make(cutout)
        picks = query(p, 0, False, 180, [[130, 90], [190, 90], [5, 5]])["samples"]
        self.assertEqual([x["object"] for x in picks], ["wall", "hinge", None])
        self.assertEqual(picks[0]["pin"]["object"], "wall")
        self.assertNotIn("pin", picks[-1])

    def test_motion_cli_slip_vs_clearance_and_independent_readback(self):
        self.make()
        gap = self.pins()
        slide = dict(gap, id="slide", metric="slip_m", maximum=0.005)
        self.save(gap, slide)
        out = self.root / "result"
        answer = self.cli(3, "proof", self.root, self.rules, "--phase", "motion", "--out", out)
        self.assertEqual(answer["failed"], ["slide"])
        a, b = read(out / "proof.json")["checks"]
        np.testing.assert_allclose(a["samples"], [0.04] * 25, atol=1e-6)
        np.testing.assert_allclose(
            [a["contact"][i]["signed_gap_m"] for i in ("front", "back")], 0.04, atol=1e-6
        )
        _, u, v = gap["point"]["weights"]
        radius = np.linalg.norm([0.375 * (u + v), 0.12 * (v - u)])
        np.testing.assert_allclose(b["samples"], 2 * radius * np.sin(np.arange(25) * np.pi / 96), atol=2e-6)
        self.assertEqual(b["contact"]["highest"]["frame"], 24)
        self.assertEqual(b["inspect"], [1, 24])
        page = (out / "Proof.html").read_text(encoding="utf-8")
        self.assertIn("Höhe zur Auflage", page)
        self.assertIn("Größter Versatz bei F24", page)
        self.assertEqual(len(b["contact"]["path"]), 25)
        self.assertEqual(b["contact"]["drift"]["frame"], 24)

    def test_pin_survives_retiming_but_not_changed_geometry(self):
        self.make()
        rule = self.pins()
        self.save(dict(rule, metric="slip_m", maximum=0.00001))
        self.story["objects"][0]["params"]["cues"] = []
        self.project()
        self.cli(0, "proof", self.root, self.rules, "--phase", "motion")
        self.story["objects"][0]["params"]["scale"] = 1.2
        self.project()
        self.assertIn("mesh changed", str(self.cli(2, "proof", self.root, self.rules)))
        self.story["objects"][0]["params"]["scale"] = 1
        self.wall["params"]["size"][0] += 0.1
        self.project()
        self.assertIn("wall: contact mesh changed", str(self.cli(2, "proof", self.root, self.rules)))

    def test_sign_and_distance_follow_the_picked_side_and_rigid_transform(self):
        p = self.make(cues=[])
        rule = self.pins()
        self.story["objects"][0]["pos"] = [0, 0, -0.052]
        p = self.project()
        inverse = dict(rule["support"], side=-rule["support"]["side"])
        self.save(
            dict(rule, metric="penetration_m"),
            dict(rule, id="reverse", metric="penetration_m", support=inverse),
            dict(rule, id="chord", metric="distance_m", maximum=1.5),
        )
        a, b, c = self.cli(0, "proof", self.root, self.rules)["checks"]
        np.testing.assert_allclose(a["samples"], 0.012, atol=1e-6)
        self.assertEqual(b["samples"], [0] * 25)
        pair = c["contact"]["highest"]
        self.assertAlmostEqual(
            c["samples"][0], np.linalg.norm(np.subtract(pair["point_m"], pair["support_m"])), places=6
        )
        poses = p.rig.matrices

        def common(frame):
            m = np.eye(4)
            x, y = np.cos(frame), np.sin(frame)
            m[:3, :3] = [[x, 0, y], [0, 1, 0], [-y, 0, x]]
            m[:3, 3] = [frame, frame / 10, -5]
            return {k: m @ v for k, v in poses(frame).items()}

        p.compile()
        with patch.object(p.rig, "matrices", common):
            values = {"sole": []}
            simulation(p, [ContactTest(**dict(rule, metric="slip_m"))], values)
        self.assertLess(max(values["sole"]), 1e-12)

    def test_morph_motion_is_visible_even_without_a_moving_joint_and_evaluated_once(self):
        p = self.make(with_shapes, cues=[dict(frame=0, clip="Face")])
        rule = self.pins()
        a = ContactTest(**dict(rule, metric="slip_m"))
        b = ContactTest(**dict(rule, id="other", metric="distance_m"))
        p.compile()
        with patch("meridian.contact.deform", wraps=skin_kernel) as deform:
            values = {"sole": [], "other": []}
            simulation(p, [a, b], values)
            self.assertEqual(deform.call_count, 25)
            self.assertEqual(len(deform.call_args.args[0]), 3)
        _, u, v = rule["point"]["weights"]
        self.assertAlmostEqual(values["sole"][-1], u * 0.25 + v * 0.06, places=6)

    def test_sparse_morph_and_skin_match_every_vertex_including_reverse_playback(self):
        p = self.make(with_shapes)
        p.compile()
        player = p.rig.actors["hinge"]
        mesh = p.nodes["hinge"]
        full = mesh.v.copy()
        for ids in ([0], [1], [1, 0]):
            sub = Subset(player, mesh.f, ids)
            for frame in (0, 3, 14.5, 23.75, 12, 0):
                player.vertices(frame, full)
                for i in ids:
                    np.testing.assert_array_equal(sub.positions(i, frame), full[mesh.f[i], :3])

    def test_pin_json_scientific_notation_survives_the_proof_reader(self):
        self.make()
        rule = self.pins()
        rule["point"]["weights"] = [1e-6, 0.499999, 0.5]
        file = self.root / "contact.json"
        write_json(file, dict(version=1, fps=24, frames=25, checks=[rule]))
        self.cli(0, "proof", self.root, file, "--phase", "motion")

    def test_edit_reports_local_frame_of_peak_and_invalid_pins_fail(self):
        self.make()
        first = self.story["shots"][0]
        first["frames"] = 12
        self.story["shots"].append(dict(copy.deepcopy(first), id="rest", frames=13))
        self.project()
        rule = self.pins()
        path = self.root / "production.yaml"
        write_yaml(
            path,
            dict(
                version=1,
                id="recut",
                title="B then A",
                sets={"hinge": {"project": "."}},
                edit=[dict(world="hinge", shot="rest"), dict(world="hinge", shot="play")],
            ),
        )
        self.save(dict(rule, metric="slip_m", start=1, stop=13, maximum=0.001))
        msg = self.cli(3, "proof", path, self.rules, "--edit", "--phase", "motion")
        worst = msg["checks"][0]["contact"]["highest"]
        self.assertEqual((worst["frame"], worst["source_frame"]), (12, 24))
        self.assertEqual(msg["inspect"][-1]["source_frame"], 24)
        for value in (
            dict(weights=[0.6, 0.6, 0]),
            dict(weights=[1.1, -0.1, 0]),
            dict(triangle=-1),
            dict(mesh_sha256="b4"),
            dict(side=2),
            dict(side=False),
            dict(side=True),
        ):
            with self.assertRaises(ValueError):
                Pin(**dict(rule["point"], **value))
        for value in (dict(object="unknown"), dict(triangle=100)):
            self.save(dict(rule, point=dict(rule["point"], **value)))
            self.cli(2, "proof", self.root, self.rules)
