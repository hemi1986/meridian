"""Motion cues are compiled once, then every frame is independently seekable."""

import numpy as np
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model

from meridian.io import HOME, write_yaml
from meridian.project import Project
from meridian.staging import stage


class ChoreographyTests(Sandbox):
    def test_move_cut_and_all_departments_follow(self):
        self.story["environment"]["circuits"] = [dict(id="bulbs", initial=0, objects=["glow"])]
        self.story["titles"] = [dict(id="sign", text="A B", enter=dict(start=[0, 2], duration=4))]
        self.story["choreography"] = dict(
            marks=dict(show=dict(shot="shot-002", frame=1)),
            moves=dict(lift=[dict(frame=0), dict(frame=6, pos=[0, 2, 0], curve="linear")]),
            actions=[dict(target="housing", at=dict(mark="show", offset=-3), move="lift")],
            lights=[dict(at="show", circuit="bulbs", level=1)],
            effects=[dict(id="flash", at="show", stop=4, kind="sparks", attach="housing")],
            title_starts=dict(sign="show"),
            cameras={"shot-002": ["show", dict(mark="show", offset=6)]},
        )
        for first in (14, 19):
            self.story["shots"][0]["frames"] = first
            p = self.project()
            t = first + 1
            self.assertEqual(p.rig.matrices(t)["housing"][1, 3], 1)
            self.assertEqual(p.rig.matrices(t - 1)["housing"][1, 3], 2 / 3)
            self.assertEqual(p.rig.ids["sign-02"].motion.keys[-1].frame, t + 6)
            self.assertEqual(p.scene.effects[0].start, t)
            self.assertEqual(p.scene.environment.levels(t - 1)["bulbs"], 0)
            self.assertEqual(p.scene.environment.levels(t)["bulbs"], 1)
            take = p.scene.shots[1]
            self.assertEqual(take.camera.window, take.portrait.window)
            self.assertAlmostEqual(take.camera.window.start, 1 / 9)
            self.assertAlmostEqual(take.camera.window.end, 7 / 9)

    def test_slots_repeat_hold_and_conflicts(self):
        self.story["environment"]["circuits"] = [dict(id="light", objects=["bar"])]
        self.story["assembly"] = dict(
            version=1,
            prefabs=dict(row=[dict(id="bar", asset="kit.solid@1")]),
            placements=[
                dict(id="arc", type="grid", prefab="row", rows=1, columns=3, skip=[2], step=[1, 1])
            ],
        )
        action = dict(move="beat", target="bar", at=2, stagger=1, repeat=2)
        direction = self.story["choreography"] = dict(
            groups=dict(bar=dict(placement="arc", part="bar", reverse=True)),
            moves=dict(beat=[dict(frame=0), dict(frame=2, pos=[0, 1, 0]), dict(frame=4)]),
            actions=[dict(move="beat", target="arc-001-bar", at=16), action],
        )
        p = self.project()
        self.assertEqual(p.scene.environment.circuits[0].objects, ["arc-003-bar", "arc-001-bar"])
        self.assertEqual(p.rig.matrices(4)["arc-003-bar"][1, 3], 1)
        self.assertEqual(p.rig.matrices(9)["arc-001-bar"][1, 3], 1)
        self.assertEqual(p.rig.matrices(13.45)["arc-001-bar"][1, 3], 0)
        self.assertEqual(p.rig.matrices(18)["arc-001-bar"][1, 3], 1)
        for override in [
            dict(at=10),
            dict(at="missing"),
            dict(move="absent"),
            dict(target="hand"),
            dict(stagger=14),
            dict(target="missing"),
        ]:
            direction["actions"][1] = {**action, **override}
            with self.assertRaises(ValueError):
                self.project()

    def test_stride_phase_and_clip_changes(self):
        file = self.root / "assets/references/test.glb"
        file.parent.mkdir(parents=True)
        create_model(file)
        self.story = make_scene(
            self.root, file, [dict(actor(cues=[]), id=i) for i in ("left", "right")], 36, role="mesh"
        )
        self.story["choreography"] = dict(
            groups=dict(pair=["left", "right"]),
            moves=dict(travel=[dict(frame=0), dict(frame=12, pos=[0, 0, 1.5], curve="brake")]),
            actions=[dict(target="pair", at=4, move="travel", stagger=2)],
            clips=[
                dict(target="pair", at=0, clip="Lift", loop=True, stride_m=2, phase_step_s=0.2),
                dict(target="pair", at=24, clip="Slide", blend=2, stagger=4),
            ],
        )
        p = self.project()
        left = p.rig.actors["left"]
        right = p.rig.actors["right"]
        for t in (19.5, 6, 12.25, 0, 3.75, 12.25):
            for name, player, base in [("left", left, 0), ("right", right, 0.2)]:
                z = p.rig.matrices(t)[name][2, 3]
                self.assertAlmostEqual(player.state(t)["time_s"], base + z / 2)
        self.assertEqual(left.state(23.5)["time_s"], left.state(16)["time_s"])
        self.assertEqual(left.state(24)["blend_from"], "Lift")
        self.assertEqual(right.state(24)["clip"], "Lift")
        self.story["choreography"]["moves"]["travel"][1]["pos"][0] = 1
        with self.assertRaisesRegex(ValueError, "local Z"):
            self.project()

    def test_joint_gesture_is_local_and_additive(self):
        file = self.root / "assets/references/test.glb"
        file.parent.mkdir(parents=True)
        create_model(file)
        self.story = make_scene(
            self.root, file, [dict(actor(), id=i) for i in ("left", "right")], 36, role="mesh"
        )
        cue = dict(move="turn", target="pair", joint="Tip", at=4, stagger=8)
        self.story["choreography"] = dict(
            groups=dict(pair=["left", "right"]),
            moves=dict(turn=[dict(frame=0), dict(frame=6, rot=[0, 90, 0], curve="ease"), dict(frame=12)]),
            actions=[cue],
        )
        p = self.project()
        left, right = (p.rig.actors[k] for k in ("left", "right"))
        for t in (10, 4, 10):
            a, b = (actor.sample(t)[1]["tip"] for actor in (left, right))
            np.testing.assert_allclose(a[:3, 3], b[:3, 3])
            delta = a[:3, :3].T @ b[:3, :3]
            expected = [[0, 0, -1], [0, 1, 0], [1, 0, 0]] if t == 10 else np.eye(3)
            np.testing.assert_allclose(delta, expected, atol=1e-6)
        cue["joint"] = "missing"
        with self.assertRaisesRegex(ValueError, "ambiguous joint"):
            self.project()

    def test_staged_timing_survives_coverage(self):
        world = dict(
            version=1, seed=1, environment=self.story["environment"], objects=self.story["objects"]
        )
        world["choreography"] = dict(
            marks=dict(mark=dict(shot="shot-001", frame=4)),
            moves=dict(lift=[dict(frame=0), dict(frame=5, pos=[0, 0.02, 0])]),
            actions=[dict(target="glow", move="lift", at="mark")],
            cameras={"shot-001": ["mark", 10]},
        )
        write_yaml(self.root / "venue.yaml", world)
        shot = dict(
            world="set",
            shot="shot-001",
            frames=14,
            note="Dial detail.",
            target="housing",
            mode="approach",
            yaw=0,
            pitch=2,
            radius=1.5,
            fill=0.64,
        )
        write_yaml(
            self.root / "board.yaml",
            dict(version=1, id="dial", title="Set test", fps=24, sets=dict(set="venue.yaml"), shots=[shot]),
        )
        self.assertTrue(stage(self.root / "board.yaml", self.root / "result")["ok"])
        p = Project(self.root / "result/sets/set")
        self.assertAlmostEqual(p.scene.shots[0].camera.window.start, 4 / 13)
        self.assertAlmostEqual(p.scene.shots[0].portrait.window.end, 10 / 13)
        self.assertEqual(p.rig.ids["glow"].motion.keys[0].frame, 4)

    def test_sample_cast_from_one_glb(self):
        page = self.root / "Regie.html"
        timeline = self.cli(0, "plan", HOME / "fixtures/parade", "--timeline", page)
        self.assertIn(timeline["title"], page.read_text("utf-8"))
        self.assertEqual(timeline["marks"]["salute"], 90)
        times = [r["first"] for r in timeline["tracks"] if r.get("clip") == "Salute"]
        self.assertEqual(times, [90, 93, 96, 99, 102])
        p = Project(HOME / "fixtures/parade", self.root / "cache")
        self.assertEqual(len(p.rig.actors), 6)
        a, b = p.rig.actors["pages-001-body"], p.rig.actors["pages-005-body"]
        self.assertIs(a.skin, b.skin)
        self.assertEqual(a.state(96)["clip"], "Salute")
        self.assertEqual(b.state(96)["clip"], "March")
        for t in [40, 110, 46.25, 40]:
            m = p.rig.matrices(t)
            np.testing.assert_allclose(
                m["pages-003-body:palm"] @ p.rig.base["pages-003-lamp"], m["pages-003-lamp"]
            )
