"""A frame cue may span shots, preserving the shared set's local clock."""

import unittest

from meridian.spec import Object
from meridian.staging import Storyboard, animate


def shot(world, name, **more):
    return dict(shot=name, world=world, note="example", target="truck", frames=24, **more)


class AcrossCuts(unittest.TestCase):
    def board(self, actions=None, **extra):
        return Storyboard(
            id="outside",
            title="Outside",
            fps=24,
            version=1,
            sets={"room": "inside.yaml", "yard": "outside.yaml"},
            shots=[
                shot("room", "inside"),
                shot("yard", "arrival", actions=[dict(object="truck", start=2, end=6, pos=[0, 0, 1])]),
                shot("yard", "hood"),
                shot("room", "close"),
            ],
            actions=actions or [],
            **extra,
        )

    def test_edit_relative_coast_brake_and_hold(self):
        move = dict(world="yard", object="truck", start=30, end=60, pos=[0, 0, 7], curve="brake")
        timeline = self.board([move]).timeline()
        self.assertEqual(timeline[1]["actions"][1]["film"], [30, 60])
        self.assertEqual(timeline[1]["actions"][1]["local"], [6, 36])
        objects, ending = animate([Object(id="truck", asset="layby.pickup@1")], timeline[1:3], [], {})
        self.assertEqual(ending["truck"].pos, (0, 0, 7))
        self.assertEqual([k.frame for k in objects[0].motion.keys], [0, 2, 6, 36])
        with self.assertRaisesRegex(ValueError, "overlapping"):
            animate(
                [Object(id="truck", asset="layby.pickup@1")],
                self.board([dict(move, start=27)]).timeline()[1:3],
                [],
                {},
            )
        for start, end in ((20, 26), (40, 72), (40, 40), (24, 100)):
            with self.assertRaisesRegex(ValueError, "inactive set|out-of-range"):
                self.board([dict(move, start=start, end=end)]).timeline()

    def test_static_study_of_a_driveable_vehicle(self):
        parts = [
            Object(id="truck", asset="layby.pickup@1"),
            Object(
                id="wheel",
                asset="layby.axle@1",
                attach="truck:front",
                motion={"type": "axle", "radius": 0.37},
            ),
        ]
        schedule = self.board().timeline()
        parked, closing = animate(parts, schedule[:1], [], {})
        self.assertIsNone(parked[1].motion)
        self.assertEqual(closing, {})
        self.assertEqual(parts[1].motion.type, "axle")
        driving, _ = animate(parts, schedule[1:3], [], {})
        self.assertEqual(driving[1].motion.type, "axle")
        self.assertEqual(driving[0].motion.type, "path")

    def test_bad_opening_world(self):
        with self.assertRaisesRegex(ValueError, "undeclared"):
            self.board(initial={"next": {"truck": {"pos": [0, 0, 0]}}})
