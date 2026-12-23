"""The underwater mark must move by the amount implied by the view ray."""

import math
import os
import unittest
from types import SimpleNamespace

import numpy as np
from scipy.optimize import brentq
from test_engine import Sandbox

from meridian import geo
from meridian.forge import save
from meridian.generators import finishes as ft
from meridian.generators import hardware as hw
from meridian.io import checksum, write_yaml
from meridian.light import Cutouts, packed_directions
from meridian.render import Profile, Renderer


def unpack(values):
    uv = np.stack([values % 4096, values // 4096], axis=2) / 2047 - 1
    z = 1 - np.abs(uv).sum(2, keepdims=True)
    uv -= np.where(uv < 0, -1.0, 1.0) * np.maximum(0, -z)
    return geo.unit(np.concatenate((uv, z), axis=-1))


class Address(unittest.TestCase):
    def test_poles_and_oblique_normals(self):
        poles = np.concatenate((np.eye(3), -np.eye(3))).reshape(2, 3, 3)
        rows = geo.unit(np.random.default_rng(4332).normal(size=(3000, 3, 3)))
        data = np.concatenate((poles, rows)).astype("f")
        encoded = packed_directions(data).astype("f")
        self.assertTrue(((encoded >= 0) & (encoded < 2**24)).all())
        decoded = unpack(encoded)
        np.testing.assert_array_equal(decoded[:2], poles)
        self.assertLess(float(np.linalg.norm(decoded - data, axis=2).max()), 0.0011)

    def test_interleaved_normals_masks_and_circuit_ids(self):
        # The second draw starts at a nonzero offset in both tables.
        mats = [SimpleNamespace(masked=True)]
        table = Cutouts(mats, True)
        v = np.zeros((12, 12), np.float32)
        v[:, 11] = np.repeat([hw.INK, 32, ft.GLAZE, ft.CEDAR], 3)
        v[:, 3:6] = np.eye(3)[np.arange(12) % 3]
        v[:, 6:8] = np.arange(24).reshape(-1, 2) / 24
        aux = np.ones((12, 3), np.float32) * 0.721
        mesh = SimpleNamespace(
            v=v,
            f=np.arange(12).reshape(4, 3),
            auxiliary=aux,
            circuits=np.repeat(np.array([1, 0, 2, 3], np.int32), 3),
        )
        table.index(mesh, np.array([2, 0, 1]))
        table.index(mesh, np.array([1, 2, 0]))
        self.assertTrue(table.smooth and table.masked)
        data = np.concatenate(table.entries)
        np.testing.assert_array_equal(table.indirect[0], [-1, 1, -2])
        np.testing.assert_array_equal(table.indirect[1], [-6, -1, 5])
        np.testing.assert_array_equal(table.channels[0], [ft.CEDAR * 8 + 3, 32 * 8, ft.GLAZE * 8 + 2])
        for offset in (0, 4):
            np.testing.assert_array_equal(unpack(data[offset : offset + 1, :3])[0], np.eye(3))
            np.testing.assert_array_equal(data[offset + 1 : offset + 4, :2], v[3:6, 6:8])
            np.testing.assert_array_equal(data[offset + 1 : offset + 4, 2], aux[3:6, 2])
            np.testing.assert_array_equal(data[offset + 1 : offset + 4, 3], 0)


def mark():
    geo.rod(geo.Y * 0.01104, geo.Y * 0.01245, 0.0128, ft.PORCELAIN, "c31f1e", 72, caps=True)


class Snell(Sandbox):
    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_real_geometry_below_water(self):
        name = "r43ada981"
        tag = "assets/references/mark.mprop"
        asset = self.root / tag
        save(asset, *geo.build(mark, 511), title="Mark")
        write_yaml(
            self.root / "references.yaml",
            dict(
                version=1,
                references=[dict(id=name, file=tag, kind="other", title="Mark", added="2026-12-23")],
            ),
        )
        items = []
        shots = []
        for i, sample in enumerate(("dry", "water")):
            x = i * 0.41
            items.extend(
                [
                    dict(
                        id=sample,
                        asset="set.crock@1",
                        pos=[x, 0, 0],
                        params=dict(
                            close_detail=True,
                            liquid=bool(i),
                            surface="porcelain",
                            shape="bowl",
                            color="cddecd",
                            wear=0.62,
                        ),
                    ),
                    dict(
                        id=sample + "-mark", asset="library.prop@1", pos=[x, 0, 0], params=dict(source=name)
                    ),
                ]
            )
            shots.append(
                dict(
                    id=sample,
                    frames=8,
                    note="Mark",
                    camera=dict(
                        keys=[dict(t=t, eye=[x, 0.387, 0.55], aim=[x, 0.052, 0], fov=22.4) for t in (0, 1)]
                    ),
                )
            )
        # A macro lens looks at the far edge of the disc. Advancing
        # along the surface normal instead of along the refracted ray
        # would shift the edge across an entire sensor row.
        edge = -0.0128
        eye_y, eye_z = 0.15, 0.15

        def edge_ray(z):
            return (eye_z - z) / math.hypot(eye_z - z, eye_y - 0.092) - 1.333 * (z - edge) / math.hypot(
                z - edge, 0.092 - 0.01245
            )

        exit_edge = brentq(edge_ray, 0, 0.14)
        shots.append(
            dict(
                id="edge",
                frames=8,
                note="Edge",
                camera=dict(
                    keys=[
                        dict(t=t, eye=[0.41, eye_y, eye_z], aim=[0.41, 0.092, exit_edge], fov=4.0)
                        for t in (0, 1)
                    ]
                ),
            )
        )
        self.story = dict(
            version=1,
            id="liquid",
            title="Test",
            fps=24,
            seed=423704,
            references={
                name: dict(
                    role="mesh",
                    origin="supplied",
                    use="Optical witness",
                    credit="Test",
                    rights="project",
                    sha256=checksum(asset),
                )
            },
            objects=items,
            shots=shots,
            environment=dict(
                sun=[-0.407, 0.88, 0.114],
                sun_rgb=[2.5, 2.1, 1.79],
                ambient=[0.099, 0.114, 0.135],
                fill=[0.109, 0.123, 0.164],
                sky="697f92",
            ),
        )
        p = self.project()

        def difference(z):
            return (0.55 - z) / math.hypot(0.55 - z, 0.387 - 0.092) - 1.333 * z / math.hypot(
                z, 0.092 - 0.01245
            )

        exit_z = brentq(difference, 0, 0.15)
        with Renderer(p, Profile(144, 3, 64, 1024)) as r:
            self.assertTrue(r.transport.illum["smoothHits"])
            self.assertFalse(r.transport.illum["hasMasks"])
            for index in (0, 1):
                frame = 2 + 8 * index
                raw = r.frame(frame, linear=True)
                self.assertTrue(np.isfinite(raw).all())
                a, b, c = raw.transpose(2, 0, 1)
                h, w = a.shape
                y, x = np.nonzero((a > 1.8 * b) & (a > 1.8 * c) & (a > 0.064))
                self.assertGreater(len(y), 22)
                point = np.array([0.41, 0.092, exit_z] if index else [0, 0.01245, 0])
                u, v, _ = p.rig.camera(frame, False).project(point, 16 / 9)
                self.assertAlmostEqual(float(np.mean(x)) + 0.5, w * u, delta=0.65)
                self.assertAlmostEqual(float(np.mean(y)) + 0.5, h * v, delta=0.65)
            # At the optical axis the far top edge divides the two central rows.
            zoom = r.frame(18, linear=True)
            h, w = zoom.shape[:2]
            edge_pixels = zoom[h // 2 - 1 : h // 2 + 1, w // 2 - 4 : w // 2 + 4]
            red, green = edge_pixels[:, :, 0], edge_pixels[:, :, 1]
            self.assertTrue(np.all(red[0] < green[0] * 1.35))
            self.assertTrue(np.all(red[1] > green[1] * 4))
