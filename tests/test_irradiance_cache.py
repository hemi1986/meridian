"""Partial light bakes keep the original float32 sample ordering."""

import os
import unittest
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox

from meridian.irradiance_cache import Blocks
from meridian.light import Transport, context
from meridian.pacing import limit_gpu
from meridian.project import Project


class Checkpoints(Sandbox):
    def setUp(self):
        super().setUp()
        self.path = self.root / "light/surface.npy"
        self.shape = (11, 12)
        self.samples = np.random.default_rng(42).standard_normal((4, *self.shape), dtype=np.float32)

    def state(self):
        return Blocks(self.path, "dev", self.shape, 4, 4)

    def test_partial_pass_exact_restart(self):
        reference = np.zeros(self.shape, dtype="f")
        for values in self.samples:
            reference += values
        # The final tile has a different size. Break in the middle of any tile.
        for fail in range(12):
            with self.subTest(fail=fail):
                progress = self.state()
                clock = iter(range(0, 1000, 5))

                def step(start, n, i):
                    if start + i == fail:
                        raise InterruptedError
                    return self.samples[i, start : start + n]

                target = np.full(self.shape, np.nan, "f")
                with self.assertRaises(InterruptedError):
                    progress.accumulate(target, step, "chart", clock=lambda: next(clock))
                calls = []
                recovered = self.state()

                def resume(start, n, i):
                    calls.append(start + i)
                    return self.samples[i, start : start + n]

                target.fill(np.nan)
                recovered.accumulate(target, resume, "chart")
                self.assertEqual(calls, list(range(fail, 12)))
                self.assertEqual(recovered.restored, fail)
                np.testing.assert_array_equal(target, reference)
                recovered.discard()
                self.assertFalse(recovered.folder.exists())

    def test_block_identity_integrity_and_scope(self):
        p = self.state()
        block = self.samples[0, :4]
        p.save(0, 2, block)
        data = p.path(0).read_bytes()
        dest = np.zeros_like(block)
        for damaged in (data[:-1], data + b"x", data[:44] + bytes([data[44] ^ 2]) + data[45:]):
            p.path(0).write_bytes(damaged)
            self.assertEqual(p.restore(0, dest), 0)
        p.path(4).write_bytes(data)
        self.assertEqual(p.restore(4, dest), 0)
        for other in (
            Blocks(self.path, "other", self.shape, 4, 4),
            Blocks(self.path, "dev", self.shape, 4, 5),
            Blocks(self.root / "elsewhere.npy", "dev", self.shape, 4, 4),
        ):
            self.assertNotEqual(other.folder, p.folder)
            other.folder.mkdir(parents=True, exist_ok=True)
            other.path(0).write_bytes(data)
            self.assertEqual(other.restore(0, dest), 0)
        self.assertFalse(dest.any())
        with self.assertRaises(ValueError):
            p.save(0, 3, block * np.inf)
        note = p.folder / "not-my-block"
        note.write_text("keep")
        p.discard()
        self.assertTrue(note.exists())
        self.assertFalse(p.path(0).exists())
        self.assertFalse(p.path(4).exists())

    @unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
    def test_interrupted_compute_and_cold_run_agree(self):
        project = self.project()

        def run(p):
            ctx = context()
            try:
                t = Transport(p, ctx)
                try:
                    with limit_gpu(14):
                        return t.bake(128), t.lightmaps
                finally:
                    t.release()
            finally:
                ctx.release()

        init, save, restore = Blocks.__init__, Blocks.save, Blocks.restore

        def smaller(blocks, path, device, shape, batch, passes):
            # Exercise more than one dispatch on a tiny fixture.
            init(blocks, path, device, shape, min(batch, 256), passes)

        def interrupt(blocks, start, step, block):
            save(blocks, start, step, block)
            if step == blocks.passes:
                raise InterruptedError("simulate a stop after a transfer")

        calls = []

        def track(blocks, start, block):
            done = restore(blocks, start, block)
            calls.append(done)
            return done

        with patch.object(Blocks, "__init__", smaller):
            with patch.object(Blocks, "save", interrupt), self.assertRaises(InterruptedError):
                run(project)
            self.assertTrue(list((project.cache / "light").rglob("*.part")))
            with patch.object(Blocks, "restore", track):
                warm, maps = run(project)
        self.assertIn(2, calls)
        self.assertFalse(list((project.cache / "light").rglob("*.part")))
        cold, other = run(Project(self.root, self.root / "clean"))
        self.assertEqual(warm, cold)
        self.assertEqual(maps.keys(), other.keys())
        for key in maps:
            np.testing.assert_array_equal(maps[key], other[key])
