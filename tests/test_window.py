"""Short work windows must retain every admitted unit without changing the image."""

import os
import unittest
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox

from meridian import pacing
from meridian.delivery import RenderJob, frame_valid
from meridian.irradiance_cache import Blocks
from meridian.pacing import Paused, acquire, window
from meridian.render import Profile, Renderer


class Cooperative(Sandbox):
    def test_existing_marker_skips_gpu_and_scene_and_survives(self):
        flag = self.root / "hold"
        flag.write_text("owner", "utf8")
        with patch("meridian.cli.execute", side_effect=AssertionError("not yet")):
            for cmd in ("bake", "frame", "preview", "render", "resume", "anchors", "produce", "run"):
                extras = {
                    "frame": ["--frame", 1],
                    "anchors": ["--reference", "m.yaml", "--out", self.root / "art"],
                }.get(cmd, [])
                r = self.cli(75, cmd, self.root / "missing", *extras, "--pause-file", flag)
                self.assertEqual((r["reason"], r["phase"]), ("pause_file", "startup"))
                self.assertTrue(r["paused"])
                self.assertEqual(r["work"]["used"], 0)
        self.assertEqual(flag.read_text("utf8"), "owner")
        self.assertFalse(pacing.controlled())
        self.assertEqual([flag], list(self.root.iterdir()))

    def test_limit_has_call_scope_and_cannot_be_zero(self):
        for x in (0, -1, 1.3, True):
            with self.assertRaises(ValueError), window(x):
                pass
        self.cli(2, "render", self.root, "--work-limit", 0)
        with window(1) as first:
            acquire("irradiance")
            with window() as nested:
                self.assertIsNone(nested)
                acquire("irradiance")
            with self.assertRaises(Paused) as exc:
                acquire("exposure", frame=8, sample=6)
            self.assertEqual(exc.exception.where, dict(frame=8, sample=6))
            self.assertEqual(exc.exception.reason, "work_limit")
            self.assertEqual(first.report(), dict(irradiance=1, exposure=0, limit=1, used=1))
        self.assertFalse(pacing.controlled())

    def test_marker_before_context_stops_early(self):
        from meridian.light import context

        flag = self.root / "hold"
        with window(marker=flag), patch("moderngl.create_standalone_context", side_effect=AssertionError()):
            pacing.before_context()
            flag.touch()
            with self.assertRaises(Paused) as exc:
                context()
            self.assertEqual(exc.exception.phase, "context")

    def test_every_one_pass_slice_advances_before_regular_flush(self):
        shape = (8, 4)
        control = self.root / "bake.npy"
        values = np.random.default_rng(42).standard_normal((4, *shape)).astype("f")
        calls = []

        def sample(start, n, i):
            calls.append((start, i))
            return values[i, start : start + n]

        for j in range(12):
            result = np.zeros(shape, "f")
            blocks = Blocks(control, "dev", shape, 3, 4)
            with window(1) as progress:
                if j == 11:
                    blocks.accumulate(result, sample, "mesh", clock=lambda: 0.0)
                else:
                    with self.assertRaises(Paused):
                        blocks.accumulate(result, sample, "mesh", clock=lambda: 0.0)
                self.assertEqual(progress.irradiance, 1)
                self.assertEqual(blocks.restored, j)
        self.assertEqual(calls, [(s, i) for s in (0, 3, 6) for i in range(4)])
        fresh = np.zeros_like(result)
        for part in values:
            fresh += part
        np.testing.assert_array_equal(result, fresh)

    def test_marker_does_not_wait_through_full_duty_cycle(self):
        flag = self.root / "hold"
        with window(marker=flag), pacing.limit_gpu(1), patch.object(pacing.time, "sleep") as sleep:
            with pacing.gpu_work():
                flag.touch()
            sleep.assert_not_called()
            self.assertTrue(flag.is_file())


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
class Integration(Sandbox):
    def test_slice_and_marker_across_gi_and_two_hdr_frames(self):
        p = self.project()
        cfg = Profile(144, 5, 128, 1024, hdr=True)
        job = RenderJob(p, cfg)
        flag = self.root / "pause"
        common = [
            self.root,
            "--frames",
            "3,4",
            "--height",
            144,
            "--samples",
            5,
            "--rays",
            128,
            "--atlas",
            1024,
            "--hdr",
        ]
        before = self.cli(75, "render", *common, "--work-limit", 1)
        self.assertEqual(before["phase"], "irradiance")
        self.assertEqual(before["next"]["batch_pass"], 2)
        self.assertEqual(before["work"]["irradiance"], 1)
        self.assertEqual(len(list(p.cache.rglob("*.part"))), 1)
        self.assertEqual(job.pending([3, 4]), [3, 4])
        orig = Renderer.sample

        def ask(r, *a, **kw):
            value = orig(r, *a, **kw)
            if a[-1] == 2:
                flag.touch()
            return value

        with patch.object(Renderer, "sample", ask):
            after = self.cli(75, "resume", *common, "--pause-file", flag, "--checkpoint-samples", 5)
        self.assertEqual((after["reason"], after["phase"]), ("pause_file", "exposure"))
        self.assertEqual(after["next"]["sample"], 3)
        self.assertEqual(after["work"]["exposure"], 2)
        self.assertEqual(after["sample_cache"]["saved"], 1)
        self.assertFalse(list(p.cache.rglob("*.part")))
        self.assertFalse(job.file(3).exists())
        self.assertTrue(flag.is_file())
        flag.unlink()

        after = self.cli(75, "resume", *common, "--work-limit", 4)
        self.assertEqual((after["next"]["frame"], after["next"]["sample"]), (4, 2))
        self.assertEqual(after["work"], dict(irradiance=0, exposure=4, limit=4, used=4))
        self.assertEqual(after["sample_cache"]["restored_samples"], 2)
        self.assertEqual(after["sample_cache"]["saved"], 1)
        self.assertEqual(job.pending([3, 4]), [4])
        self.assertTrue(frame_valid(job.file(3), True))
        self.assertFalse(job.file(4).exists())

        done = self.cli(0, "resume", *common, "--work-limit", 4, "--pause-file", flag)
        self.assertEqual(done["sample_cache"]["restored_samples"], 1)
        self.assertEqual(done["work"]["used"], 4)
        self.assertFalse(list(p.cache.rglob("*.msum")))
        self.assertEqual(job.pending([3, 4]), [])
        reuse = self.cli(0, "resume", *common, "--work-limit", 1)
        self.assertEqual((reuse["work"]["used"], reuse["reused"]), (0, 2))

        def pixels():
            return [job.file(i).with_suffix(ext).read_bytes() for i in [3, 4] for ext in (".png", ".pqz")]

        current = pixels()
        force = self.cli(0, "render", *common, "--force")
        self.assertNotIn("work", force)
        self.assertNotIn("sample_cache", force)
        self.assertEqual(done["key"], force["key"])
        self.assertEqual(current, pixels())
