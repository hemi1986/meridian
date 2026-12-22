"""Film raster sharing must preserve per-copy material coordinates and GI."""

import copy
import os
import unittest
from dataclasses import replace

import numpy as np
from test_engine import Sandbox

from meridian.instances import plan
from meridian.render import Profile, Renderer


def instrument(story):
    scene = copy.deepcopy(story)
    scene["environment"].update(
        rain=dict(center=[0, 0, 1], size=[7, 7, 7], wetness=0.76, mm_per_hour=21),
        circuits=[
            dict(id="left", objects=["glow", "outer"], keys=[dict(frame=11, level=0.12)]),
            dict(id="right", objects=["extra"], initial=0.24, keys=[dict(frame=11, level=1)]),
        ],
    )
    body, ring, hand = scene["objects"]
    body["params"]["surface"] = "enamel"
    ring.update(seed=761)
    ring["params"]["size"] = [0.35, 0.41, 0.061]
    part = dict(
        id="bolt",
        seed=7,
        asset="kit.solid@1",
        attach="housing",
        pos=[-0.8, 0.45, 0.27],
        params=dict(shape="casing", size=[0.28, 0.22, 0.13], surface="brass", color="9e9064"),
    )
    scene["objects"] = [
        body,
        part,
        dict(part, id="bolt2", pos=[-0.4, 0.45, 0.27], rot=[9, 7, 9]),
        dict(part, id="bolt3", pos=[0.4, 0.45, 0.27], rot=[-5, 0, 9]),
        ring,
        dict(ring, id="outer", pos=[-0.601, -0.241, 0.24]),
        hand,
        dict(part, id="bolt4", pos=[0.8, 0.45, 0.27], rot=[0, 0, 10]),
        dict(part, id="plate", pos=[0.68, -0.45, 0.28], finish_map={"brass": "enamel"}),
        dict(ring, id="extra", pos=[0.589, -0.192, 0.24]),
    ]
    return scene


class FilmInstances(Sandbox):
    def checked(self):
        self.story = instrument(self.story)
        p = self.project()
        layout = plan(p)
        self.assertTrue(layout.stats["enabled"])
        return p, layout

    def test_controller_reports_no_savings_for_unique_geometry(self):
        p = self.project()
        layout = plan(p)
        self.assertFalse(layout.stats["enabled"])
        self.assertEqual(layout.stats["saved_bytes"], 0)
        self.assertEqual(layout.commands().shape, (0, 5))
        self.assertEqual(self.cli(0, "compile", p.root, "--instances")["instances"], layout.stats)

    def test_indirect_commands_replay_original_indices_and_light_offsets(self):
        p, layout = self.checked()
        source = p.draws["@world"]
        self.assertIn("hand", p.draws)
        self.assertEqual(layout.stats["objects"], len(self.story["objects"]) - 1)
        self.assertEqual(layout.stats["shared_meshes"], 2)
        self.assertNotEqual(p.nodes["bolt"].key, p.nodes["plate"].key)
        self.assertNotEqual(p.nodes["glow"].key, p.nodes["extra"].key)
        self.assertEqual(layout.stats["light_bytes"], len(source.v) * 16 * 3)
        v, f, aux = layout.arrays(p)
        self.assertIsNotNone(aux)
        commands = layout.commands()
        self.assertEqual(commands.dtype, np.uint32)
        self.assertEqual(commands.shape[1], 5)
        self.assertIn(3, commands[:, 1])
        self.assertEqual(layout.stats["submissions_per_pass"], 1)
        self.assertEqual(
            layout.stats["packed_bytes"],
            v.nbytes
            + f.nbytes
            + aux.nbytes
            + layout.placements.nbytes
            + commands.nbytes
            + len(layout.placements) * 4,
        )
        self.assertLess(layout.stats["packed_bytes"], layout.stats["raster_bytes"])
        self.assertEqual(self.cli(0, "compile", p.root, "--instances")["instances"], layout.stats)
        cursor = 0
        for count, copies, first, base, placement in commands.astype(int):
            indices = f.reshape(-1)[first : first + count] + base
            for index in range(placement, placement + copies):
                m = layout.placements[index].T
                # gl_VertexID + the stored offset addresses the original
                # per-instance irradiance, even after a singleton run.
                world_ids = indices + int(m[3, 3])
                np.testing.assert_array_equal(world_ids, source.f.reshape(-1)[cursor : cursor + count])
                local = v[indices].copy()
                local[:, :3] = local[:, :3] @ m[:3, :3].T + m[:3, 3]
                local[:, 3:6] = local[:, 3:6] @ m[:3, :3].T
                np.testing.assert_array_equal(local, source.v[world_ids])
                np.testing.assert_array_equal(aux[indices], source.auxiliary[world_ids])
                cursor += count
        self.assertEqual(cursor, source.f.size)
        with self.assertRaisesRegex(ValueError, "storage"):
            layout.check_limits({"GL_MAX_SHADER_STORAGE_BUFFER_BINDINGS": 8})
        with self.assertRaisesRegex(ValueError, "large"):
            layout.check_limits({"GL_MAX_SHADER_STORAGE_BLOCK_SIZE": 1})

    def test_preserve_secondary_coordinates_in_mixed_world(self):
        p, layout = self.checked()
        mesh = p.draws["@world"]
        # Emulate an extra glTF UV stream on one of the singleton parts.
        extra = mesh.v[:, 6:9].copy()
        extra[: len(p.nodes["housing"].v)] = [0.71, 0.25, 1.0]
        p.draws["@world"] = replace(mesh, auxiliary=extra)
        v, _, aux = layout.arrays(p)
        self.assertEqual(len(aux), len(v))
        for part in layout.parts:
            n = len(p.nodes[part.owner].v)
            np.testing.assert_array_equal(
                aux[part.start : part.start + n], extra[part.vertex : part.vertex + n]
            )

    def test_distinct_image_cache_and_unmodified_trace_world(self):
        p, _ = self.checked()
        fingerprint = p.geometry
        profile = Profile(144, 1, 64, 1024)
        self.assertNotEqual(profile.key(p, "shot-001"), replace(profile, instances=True).key(p, "shot-001"))
        self.assertEqual(fingerprint, p.geometry)
        self.assertEqual(plan(p).stats, plan(p).stats)

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_gpu_pair_keeps_wet_surfaces_circuits_motion_and_hdr(self):
        p, _ = self.checked()
        frames = (2, 12, 17)
        reference = Profile(180, 2, 64, 1024, hdr=True)
        for profile in (reference, replace(reference, instances=True)):
            with Renderer(p, profile) as render:
                images, shelter = [], []
                for frame in frames:
                    linear = render.frame(frame, linear=True)
                    sdr = np.asarray(render.frame(frame))
                    pq = render.pq_readback().copy()
                    self.assertTrue(np.isfinite(linear).all())
                    self.assertGreater(float(linear.max()), 0.2)
                    images.append((linear, sdr, pq))
                    shelter.append(np.frombuffer(render.rain.roof.read(), "<f4"))
                if not profile.instances:
                    original, roofs = images, shelter
                    light = render.light_bake["key"]
                else:
                    self.assertEqual(light, render.light_bake["key"])
                    self.assertTrue(render.instance_report["enabled"])
                    # A different shelter map shifts droplets and reflections
                    # even when every camera vertex and GI receiver matches.
                    for a, b in zip(roofs, shelter, strict=True):
                        self.assertTrue(np.any(a < 1))
                        np.testing.assert_array_equal(a, b)
                    for first, second in zip(original, images, strict=True):
                        for left, right in zip(first, second, strict=True):
                            diff = np.abs(left.astype(float) - right)
                            self.assertLess(
                                float(diff.mean()), 0.0004 if left.dtype == np.float32 else 0.05
                            )
                            self.assertGreater(np.mean(diff == 0), 0.97)
