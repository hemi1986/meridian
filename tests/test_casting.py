"""Only synthetic joint data and a triangle. No external character pack or editor."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from test_skin import create_model

from meridian import casting
from meridian.glb import Model
from meridian.io import HOME
from meridian.project import Project
from meridian.skin import ActorSpec, Player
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
