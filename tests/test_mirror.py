"""Known ray/plane intersections and a moving, occluded reflector."""

import unittest

import numpy as np

from meridian.geo import RX, RZ
from meridian.mirror import Reflector, footprint
from meridian.motion import rigid
from meridian.proof import PictureTest, measure


class Reflection(unittest.TestCase):
    def setUp(self):
        self.plane = Reflector(receiver="mirror", spread=0, tolerance_m=0.01)
        self.z = np.zeros((81, 121), float)
        self.normal = np.zeros((81, 121, 3), float)
        self.source = np.zeros_like(self.z, bool)
        self.receiver = self.source.copy()
        self.camera = {
            "K": [[60, 0, 60], [0, 60, 40], [0, 0, 1]],
            "camera_to_world": rigid([0, 1, 0], np.diag([1, -1, -1])),
        }
        self.pose = np.eye(4)
        # Eye at (0,1,0), lamp at (.2,2,-6). The reflected virtual point
        # (.2,-2,-6) projects to row 70, where the mirror has camera z=2m.
        self.source[30, 62] = True
        self.z[30, 62] = 6
        self.receiver[70, :] = True
        self.z[70, :] = 2
        self.normal[70, :, 1] = 1

    def predicted(self):
        layers = {"z_m": self.z, "normal_world": self.normal}
        return footprint(self.plane, self.pose, self.camera, layers, self.source, self.receiver)

    def test_exact_reflected_point_and_measured_colour(self):
        projected = self.predicted()
        self.assertEqual(np.argwhere(projected).tolist(), [[70, 62]])
        data = np.zeros((*self.z.shape, 3), dtype=np.uint8)
        data[70, 62, 0] = 255
        rule = PictureTest(
            id="red",
            kind="picture",
            metric="red",
            mask="source",
            reflection=self.plane,
            start=5,
            stop=10,
            minimum=0.5,
        )
        self.assertEqual(measure(rule, data, projected), 1)
        self.assertEqual(measure(rule, data, self.source), 0)
        self.receiver[70, 62] = False
        self.assertIsNone(measure(rule, data, self.predicted()))

    def test_tilted_mirror_separate_mesh_and_occlusion(self):
        m = RZ(-0.32) @ RX(0.74)
        self.pose = rigid([3, -8, 2], m)
        self.camera["camera_to_world"] = self.pose @ self.camera["camera_to_world"]
        self.normal[70, :, :] = m[:, 1]
        self.assertTrue(self.predicted()[70, 62])
        self.normal[70, 62] = m[:, 2]
        self.assertFalse(self.predicted().any())
        self.normal[70, 62] = m[:, 1]
        self.z[70, 62] = 1
        self.assertFalse(self.predicted().any())
        self.z[70, 62] = 2
        self.source[:] = False
        self.assertFalse(self.predicted().any())

    def test_spread_respects_edges_and_plane_validation(self):
        self.plane = Reflector(receiver="mirror", spread=0.01)
        self.assertEqual(np.argwhere(self.predicted()).tolist(), [[70, 61], [70, 62], [70, 63]])
        self.receiver[70, 61] = False
        self.z[70, 63] = 0.5
        self.assertEqual(np.argwhere(self.predicted()).tolist(), [[70, 62]])
        with self.assertRaisesRegex(ValueError, "nonzero"):
            Reflector(receiver="mirror", normal=[0, 0, 0])
        with self.assertRaisesRegex(ValueError, "source object"):
            PictureTest(
                id="p", kind="picture", metric="luma", reflection=self.plane, start=0, stop=2, minimum=0.1
            )
