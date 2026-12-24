"""Only synthetic joint data and a triangle. No external character pack or editor."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from test_skin import create_model

from meridian import casting
from meridian.glb import Model
from meridian.io import HOME
from meridian.motion import Rig
from meridian.project import Project
from meridian.skin import ActorSpec, Player
from meridian.spec import Object
from meridian.timing import sheet


def humanoid(doc, add):
    nodes = []
    bind = []

    def bone(name, xyz, parent=None):
        k = len(nodes)
        nodes.append(dict(name="mixamorig:" + name, translation=xyz))
        inv = np.eye(4)
        inv[:3, 3] = -np.array(xyz)
        if parent is not None:
            nodes[parent].setdefault("children", []).append(k)
            inv = inv @ bind[parent]
        bind.append(inv)
        return k

    hip = bone("Hips", [0, 0.965, 0])
    spine = bone("Spine", [0, 0.2, 0], hip)
    head = bone("Head", [0, 0.42, 0], spine)
    for name, s in (("Left", 1), ("Right", -1)):
        thigh = bone(name + "UpLeg", [s * 0.097, -0.02, 0], hip)
        leg = bone(name + "Leg", [0, -0.453, 0], thigh)
        foot = bone(name + "Foot", [0, -0.409, 0], leg)
        upper = bone(name + "Arm", [s * 0.18, 0.24, 0], spine)
        lower = bone(name + "ForeArm", [s * 0.31, 0, 0], upper)
        bone(name + "Hand", [s * 0.24, 0, 0], lower)
    doc.pop("animations")
    doc["nodes"] = nodes + [dict(name="Mesh", mesh=0, skin=0)]
    doc["scenes"] = [dict(nodes=[0, len(nodes)])]
    doc["skins"] = [
        dict(joints=list(range(len(nodes))), inverseBindMatrices=add([m.T.ravel() for m in bind], "MAT4"))
    ]
    prim = doc["meshes"][0]["primitives"][0]
    prim["attributes"].update(
        POSITION=add([[-0.1, 0, 0], [12, 38, 12], [0, 1.7, 0], [-0.1, 0, 0.1]]),
        JOINTS_0=add([[i, 0, 0, 0] for i in [foot, hip, head, foot]], "VEC4", 5121),
    )
    prim["indices"] = add([0, 2, 3], "SCALAR", 5123)


class CastingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.actor = self.root / "test.glb"
        self.lib = self.root / "roles"
        create_model(self.actor, humanoid)

    def test_scale_and_reversed_time_maintain_foot_lock(self):
        m = Model(self.actor)
        self.assertEqual(m.vertices, 3)
        p = Player(
            m.skin, ActorSpec(source="r123456", scale=1.1, performance=dict(speed_m_s=1.2, seed=37)), 24
        )
        dst = m.skin.bind.copy()
        p.vertices(7.25, dst)
        first = dst.copy()
        prev = None
        checked = 0
        for t in range(36):
            p.vertices(t, dst)
            act = p.state(t)["performance"]
            self.assertAlmostEqual(act["travel_m"], t * 0.05)
            if act["planted"][0]:
                self.assertAlmostEqual(dst[0, 1], 0, places=5)
                if prev is not None:
                    np.testing.assert_allclose(dst[0, :3], prev, atol=2e-6)
                    checked += 1
                prev = dst[0, :3].copy()
            else:
                prev = None
        self.assertGreater(checked, 8)
        p.vertices(7.25, dst)
        np.testing.assert_array_equal(first, dst)

    def test_walk_to_mark_turn_wait_and_resume(self):
        walks = [
            dict(frame=2, duration=32, to=[0.35, 1.15], yaw_deg=31),
            dict(frame=47, duration=24, to=[0.8, 1.55], yaw_deg=60),
        ]
        spec = ActorSpec(
            source="r123456",
            performance=dict(walks=walks),
            scale=1.1,
            sockets=dict(shoe=dict(joint="mixamorig:RightFoot")),
        )
        player = Player(Model(self.actor).skin, spec, 24)
        end = player.sample(71)[1]["shoe"].copy()
        prev, stationary = None, 0
        for t in range(72):
            foot = player.sample(t)[1]["shoe"]
            state = player.state(t)["performance"]
            if 34 <= t <= 47:
                np.testing.assert_allclose(state["local_m"], [0.35, 0, 1.15])
                self.assertAlmostEqual(state["yaw_deg"], 31)
            if state["planted"][0]:
                if prev is not None:
                    np.testing.assert_allclose(foot, prev, atol=1e-6)
                    stationary += 1
                prev = foot
            else:
                prev = None
        self.assertGreater(stationary, 24)
        np.testing.assert_array_equal(end, player.sample(71)[1]["shoe"])
        with self.assertRaisesRegex(ValueError, "overlap"):
            ActorSpec(source="r123456", performance=dict(walks=[walks[0]] * 2))

    def test_two_people_follow_one_card_through_the_cut(self):
        card = Object(
            id="card",
            asset="kit.solid@1",
            params=dict(size=[0.14, 0.008, 0.09]),
            motion=dict(
                type="path",
                keys=[dict(frame=20, pos=[0.18, 1.21, -0.09]), dict(frame=54, pos=[0.18, 1.24, 0.09])],
            ),
        )

        def actor(name, z, angle, **times):
            return Object(
                id=name,
                asset="library.actor@1",
                pos=[0, 0, z],
                rot=[0, angle, 0],
                params=dict(
                    source="r123456",
                    performance=dict(reach=dict(target="card", **times)),
                    sockets=dict(wrist=dict(joint="mixamorig:" + times["hand"].capitalize() + "Hand")),
                ),
            )

        giver = actor("give", -0.36, 0, hand="left", start=0, grip=18, release=39, end=54)
        taker = actor("take", 0.36, 180, hand="right", start=24, grip=36)
        project = Project(HOME / "fixtures/crowd")
        s = project.scene = project.scene.model_copy(update=dict(objects=[taker, card, giver]))
        rig = project.rig = Rig(s, {"r123456": Model(self.actor)})
        holds = {
            t["target"]: (t["first"], t["last"]) for t in sheet(project)["tracks"] if t["kind"] == "grip"
        }
        self.assertEqual(holds, {"give": (18, 39), "take": (36, 95)})
        for frame in (37.5, 50, 18, 36, 39, 37.5):
            pose = rig.matrices(frame)
            for name in ("give", "take"):
                if (name == "give" and frame > 39) or (name == "take" and frame < 36):
                    continue
                self.assertTrue(rig.actors[name].state(frame)["performance"]["reach"]["holding"])
                np.testing.assert_allclose(pose[name + ":wrist"][:3, 3], pose["card"][:3, 3], atol=1e-6)
        with self.assertRaisesRegex(ValueError, "unknown grip target"):
            Rig(s.model_copy(update=dict(objects=[taker])), {"r123456": Model(self.actor)})

    def test_promote_queue_member_and_keep_slots_stable(self):
        source = HOME / "fixtures/crowd"
        out = self.root / "recut"
        casting.add(self.lib, self.actor, "lead", "Lead", "Synthetic test role", "project", ["blue"])
        self.assertEqual(casting.cast(self.lib, tags=["red"])["count"], 0)
        portrait = self.lib / "lead/portrait.png"
        portrait.touch()
        self.assertEqual(
            casting.cast(self.lib, tags=["blue"])["roles"][0]["portrait"], portrait.resolve().as_posix()
        )
        base = Project(source)
        report = casting.cast(
            self.lib, scene=source, replace=[("schlange:1", "lead"), ("gespraech:0", "lead")], out=out
        )
        self.assertEqual(report["remaining_extras"], 10)
        self.assertEqual(report["unique_models"], 1)
        self.assertFalse(list(out.rglob("portrait.png")))
        self.actor.unlink()
        (self.lib / "lead/actor.glb").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            casting.cast(self.lib)
        p = Project(out)
        p.compile()
        self.assertEqual(p.scene.shots, base.scene.shots)
        self.assertEqual(sum(r["count"] for r in sheet(p)["tracks"] if r["kind"] == "crowd"), 12)
        group = base.rig.crowds["schlange"]
        other = p.rig.crowds["schlange"]
        self.assertEqual([x["index"] for x in other.state(12)], [0, 2, 3, 4])
        player = p.rig.actors["schlange-cast-1"]
        for frame in (0, 9, 13, 35, 85):
            old = group.state(frame)
            np.testing.assert_allclose(old[2]["local_m"], other.state(frame)[1]["local_m"])
            self.assertAlmostEqual(player.state(frame)["performance"]["travel_m"], old[1]["travel_m"])
        self.assertEqual(p.rig.actors["gespraech-cast-0"].spec.performance.gesture, "talk")

    def test_will_not_relabel_an_unrelated_skeleton(self):
        create_model(self.actor)
        with self.assertRaisesRegex(ValueError, "Mixamo"):
            casting.add(self.lib, self.actor, "lead", "Lead", "Synthetic test role", "project", [])
        self.assertFalse((self.lib / "lead").exists())
        with self.assertRaisesRegex(ValueError, "already drives"):
            ActorSpec(source="r123456", performance={}, cues=[dict(frame=0, clip="Spin")])
