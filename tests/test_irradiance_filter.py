"""Indirect-light smoothing must preserve both topology and colour energy."""

import unittest
from types import SimpleNamespace

import numpy as np

from meridian.generators import finishes as ft
from meridian.irradiance_filter import graph, resolve


def tile():
    v = np.zeros((14, 12), np.float32)
    v[:5, :3] = np.array([[0, 0, 0], [0.005, 0, 0], [0, 0, 0.003], [0.007, 0, 0.005], [0.009, 0, 0.011]])
    v[:, 4] = 1
    v[:, 11] = ft.GLAZE
    v[5:10] = v[:5]
    v[10:13] = v[:3]
    v[10:13, 11] = ft.HARDWOOD
    v[13, 11] = ft.BISCUIT
    # Coincident but topologically separate shells, a legacy material and
    # a shared edge that crosses into a different kind.
    f = np.array(
        [[0, 2, 1], [1, 2, 3], [2, 4, 3], [5, 7, 6], [6, 7, 8], [7, 9, 8], [10, 12, 11], [1, 3, 13]],
        np.int32,
    )
    return SimpleNamespace(v=v, f=f)


class Diffusion(unittest.TestCase):
    def test_components_and_channels(self):
        mesh = tile()
        raw = np.zeros((len(mesh.v), 12), np.float32)
        raw[:, 3] = 0.81
        raw[:, 7] = np.arange(len(raw))
        raw[:, 11] = 0.7289
        raw[1, 0] = 1.57
        raw[6, 8] = 0.48
        raw[10, 1] = 0.2
        raw[13, 2] = 0.91
        initial = raw.copy()
        nodes = graph(mesh, raw)
        result = resolve(mesh, raw, 128)
        self.assertGreater(result[0, 0], 0.001)
        self.assertGreater(result[5, 8], 0.001)
        self.assertTrue(np.all(result <= raw.max(0)))
        self.assertTrue(np.all(result >= raw.min(0)))
        np.testing.assert_array_equal(result[:5, 8:11], 0)
        np.testing.assert_array_equal(result[5:10, :3], 0)
        np.testing.assert_array_equal(result[10:], raw[10:])
        np.testing.assert_array_equal(result[:, 3::4], raw[:, 3::4])
        np.testing.assert_array_equal(raw, initial)
        np.testing.assert_array_equal(result, resolve(mesh, raw, 128))
        np.testing.assert_allclose(
            nodes.area @ result[nodes.ids], nodes.area @ raw[nodes.ids], rtol=2e-7, atol=1.0e-14
        )
        # Filtering before changing a circuit gain agrees with changing it
        # first. The filter cannot borrow a different circuit's intensity.
        gain = np.array([0.031, 0.54, 0.91, 1.0, 2.0, 11.0, 0.4, 1.0, 0.4, 4.0, 13.91, 1.0], np.float32)
        np.testing.assert_allclose(result * gain, resolve(mesh, raw * gain, 128), rtol=3e-7)
        self.assertIs(resolve(mesh, raw, 1024), raw)

    def test_contact_keeps_the_dark_side_of_a_shared_edge(self):
        mesh = tile()
        raw = np.zeros((len(mesh.v), 4), np.float32)
        raw[:, 3] = 0.074
        raw[:2, 3] = 0.026
        raw[:2, :3] = (0.11, 0.12, 0.13)
        # A small absolute AO step at a contact must keep its two sides.
        np.testing.assert_array_equal(resolve(mesh, raw, 128), raw)
        raw[:, 3] += 0.8
        self.assertGreater(resolve(mesh, raw, 128)[2, 0], 0.01)

    def test_normals_ao_and_physical_span_stop_the_exchange(self):
        for kind in ("fold", "barrier", "far"):
            mesh = tile()
            raw = np.full((len(mesh.v), 4), 0.813, np.float32)
            raw[0, 0] = 0.113
            if kind == "fold":
                mesh.v[0, 3:6] = [1, 0, 0]
            if kind == "barrier":
                raw[0, 3] = 0.04
            if kind == "far":
                mesh.v[0, 0] = 0.48
            np.testing.assert_array_equal(resolve(mesh, raw, 64), raw)
        for indices in ([], [[0, 0, 0]], [[1, 3, 13]]):
            mesh.f = np.array(indices, np.int32).reshape(-1, 3)
            self.assertIs(resolve(mesh, raw, 64), raw)
        mesh = tile()
        mesh.v[:, 11] = ft.HARDWOOD
        self.assertIs(resolve(mesh, raw, 64), raw)
