"""CPU artwork and cutout tests. Inputs are in memory or made by the included examples."""

import unittest
from types import SimpleNamespace

import numpy as np
from test_engine import Sandbox

from meridian.bvh import build_bvh
from meridian.forge import Prop
from meridian.generators import hardware
from meridian.glb import Model
from meridian.studyprint import Imported, Markings, sample
from meridian.studyview import View
from tools.make_carton import carton
from tools.make_oiler import make


class Pixels(unittest.TestCase):
    def test_pixel_centres_repeat_mirror_and_clamp(self):
        image = np.array([[0, 255], [51, 102]], np.uint8)
        points = np.array([[0.25, 0.25], [0.5, 0.25], [0, 0.25], [1.25, 0.25], [-0.25, 0.25], [0.75, 0.75]])
        for mode, expected in [
            (0, [0, 0.5, 0.5, 0, 1, 0.4]),
            (1, [0, 0.5, 0, 1, 0, 0.4]),
            (2, [0, 0.5, 0, 1, 0, 0.4]),
        ]:
            np.testing.assert_allclose(sample(image, points, (mode, mode))[:, 0], expected)
        more = np.array([[1.75, 1.25], [-1.25, -0.25]])
        np.testing.assert_allclose(sample(image, more, (2, 0))[:, 0], [0, 0.4])
        np.testing.assert_allclose(sample(image, more, (1, 0))[:, 0], [1, 0.2])

    def test_two_cutouts_reveal_the_underlying_plane(self):
        # Three planes facing the eye. The first is a cutout on the left,
        # the second uses vertex alpha zero, the third is opaque.
        v = np.zeros((12, 12), np.float32)
        aux = np.ones((12, 3), np.float32)
        aux[4:8, 2] = 0
        faces = []
        for i in range(3):
            start = 4 * i
            part = v[start : start + 4]
            part[:, :2] = [[-1, -1], [1, -1], [1, 1], [-1, 1]]
            part[:, 2] = 2 - i
            part[:, 6:8] = (part[:, :2] + 1) / 2.0
            part[:, 11] = 32 if i < 2 else 1
            faces.extend(start + np.array([[0, 1, 2], [0, 2, 3]]))
        faces = np.array(faces, np.int32)
        pts = v[faces, :3]
        view = View.__new__(View)
        view.nodes, order = build_bvh(pts.min(axis=1) - 0.000045, pts.max(axis=1) + 0.000045)
        pts[:, 1:] -= pts[:, :1]
        view.tris = np.zeros((len(faces), 3, 4), np.float32)
        view.tris[:, :, :3] = pts[order]
        material = SimpleNamespace(
            masked=True,
            cutoff=0.5,
            maps={"base": 0},
            wrap=(1, 1),
            model=SimpleNamespace(image_sizes=[(2, 2)]),
            coverage=lambda n: np.array([[0, 255], [0, 255]], np.uint8),
        )
        view.imported = Imported(SimpleNamespace(v=v, auxiliary=aux), faces[order], [material])
        origins = np.array([[-0.5, 0, 3.0], [0.5, 0, 3.0], [2, 0, 3.0]])
        directions = np.broadcast_to([0.0, 0.0, -1.0], origins.shape)
        info = np.full((3, 3), -1.0)
        depth, normals = view.trace(origins, directions, info)
        np.testing.assert_allclose(depth[:2], [3.0, 1.0])
        np.testing.assert_allclose(normals[:2, 2], 1.0)
        self.assertGreater(depth[2], 10000)
        self.assertEqual(info[2, 0], -1)
        self.assertEqual(v[faces[order[int(info[0, 0])], 0], 11], 1)
        # One origin and several camera rays, including a hole to sky.
        aux[8:, 2] = 0
        v[8:, 11] = 32
        view.imported = Imported(SimpleNamespace(v=v, auxiliary=aux), faces[order], [material])
        result = view.trace(np.array([[-0.5, 0, 3.0]]), np.array([[0, 0, -1.0], [1, 0, -1.0]]))[0]
        self.assertGreater(result[0], 10000)
        self.assertAlmostEqual(result[1], 1.0)


class ContactProof(Sandbox):
    def test_stamp_has_real_silhouettes_and_respects_depth(self):
        prop = Prop(make(self.root / "tin.mprop"))
        faces = prop.f[prop.v[prop.f[:, 0], 11] == hardware.INK]
        marks = Markings(prop, faces)
        x, y = np.meshgrid(np.linspace(-0.047, 0.047, 150), np.linspace(0.115, 0.139, 40))
        target = np.column_stack([x.ravel(), y.ravel(), x.ravel() * 0 + 0.032235])
        origins = target + [0, 0, 0.25]
        rays = np.tile([0.0, 0.0, -1], (len(origins), 1))
        depth = np.full(len(origins), 0.25)
        base = np.ones_like(target)
        marks.paint(origins, rays, depth - 0.001, base)
        self.assertTrue(np.all(base == 1))
        marks.paint(origins, rays, depth, base)
        self.assertGreater(np.mean(base[:, 0] < 0.15), 0.14)
        self.assertGreater(np.mean(base[:, 0] == 1), 0.29)

    def test_base_map_comes_from_embedded_glb(self):
        path = self.root / "cover.glb"
        path.write_bytes(carton())
        prop = Model(path)
        view = Imported(SimpleNamespace(v=None, auxiliary=None), None, prop.materials)
        x, y = np.meshgrid(np.linspace(0.05, 0.76, 60), np.linspace(0.05, 0.76, 60))
        uv = np.column_stack((x.ravel(), y.ravel()))
        kind = np.full(len(uv), 32)
        kind[0] = 161
        base = np.ones((len(uv), 3))
        view.apply(kind, uv, base)
        self.assertTrue(np.all(base[0] == 1))
        self.assertGreater(np.count_nonzero(base[:, 0] - base[:, 1] > 0.19), 400)
        self.assertGreater(np.count_nonzero(np.max(base, axis=1) < 0.05), 200)
