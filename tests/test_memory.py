"""An external editor can reclaim host RAM between units, including during duty pacing."""

import os
import sys
import unittest
from unittest.mock import mock_open, patch

import numpy as np
from test_engine import Sandbox

from meridian import memory, pacing
from meridian.delivery import RenderJob, frame_valid
from meridian.irradiance_cache import Blocks
from meridian.pacing import Paused, acquire, window
from meridian.render import Profile, Renderer


class Readings(unittest.TestCase):
    def test_linux_available_is_an_estimate_in_kib(self):
        for text, mib in [
            (b"MemFree: 1 kB\nMemAvailable: 6241234 kB\n", 6241234 // 1024),
            (b"MemAvailable: 1023 kB", 0),
        ]:
            with patch("pathlib.Path.open", mock_open(read_data=text)):
                self.assertEqual(memory.linux_mib(), mib)
        for text in (
            b"MemFree: 200 kB",
            b"MemAvailable: -6 kB",
            b"MemAvailable: 123000 MB",
            b"MemAvailable: unknown kB",
        ):
            with patch("pathlib.Path.open", mock_open(read_data=text)), self.assertRaises(OSError):
                memory.linux_mib()

    @unittest.skipUnless(
        sys.platform == "win32" or sys.platform.startswith("linux"), "needs a supported host"
    )
    def test_host_value_is_a_nonnegative_integer(self):
        value = memory.available_mib()
        self.assertIs(type(value), int)
        self.assertGreaterEqual(value, 0)

    def test_optional_call_scope_equality_and_context(self):
        with patch("meridian.memory.available_mib", side_effect=[4096, 5372, 4095]) as sensor:
            for n in (0, -1, True, 1.5, "4096"):
                with self.assertRaises(ValueError), window(min_free_mib=n):
                    pass
            with window(1) as unrelated:
                acquire("irradiance")
                self.assertNotIn("memory", unrelated.report())
            self.assertEqual(sensor.call_count, 0)
            with window(min_free_mib=4096) as task:
                task.poll("startup")
                pacing.before_context()
                with self.assertRaises(Paused) as exc:
                    pacing.before_context()
                self.assertEqual((exc.exception.reason, exc.exception.phase), ("low_memory", "context"))
                self.assertEqual(
                    task.report()["memory"],
                    dict(min_free_mib=4096, available_mib=4095, lowest_mib=4095, checks=3),
                )
            self.assertFalse(pacing.controlled())
            self.assertEqual(sensor.call_count, 3)


class Cooperative(Sandbox):
    def test_low_reading_or_failure_precedes_opening_a_scene(self):
        with patch("meridian.cli.execute", side_effect=AssertionError("scene opened")):
            for cmd in ("bake", "frame", "preview", "render", "resume", "anchors", "produce", "run"):
                args = {
                    "frame": ["--frame", 1],
                    "anchors": ["--reference", "m.yaml", "--out", self.root / "art"],
                }.get(cmd, [])
                with patch("meridian.memory.available_mib", return_value=5799):
                    report = self.cli(75, cmd, self.root / "missing", *args, "--min-free-mib", 5800)
                self.assertTrue(report["paused"])
                self.assertEqual((report["reason"], report["phase"]), ("low_memory", "startup"))
                self.assertEqual(report["work"]["used"], 0)
                self.assertEqual(report["work"]["memory"]["lowest_mib"], 5799)
            with patch("meridian.memory.available_mib", side_effect=OSError("cannot read")):
                report = self.cli(75, "resume", self.root, "--min-free-mib", 512)
                self.assertEqual(report["reason"], "memory_unavailable")
                self.assertIn("cannot read", report["work"]["memory"]["error"])
                self.assertIsNone(report["work"]["memory"]["available_mib"])
        self.assertFalse(list(self.root.iterdir()))
        self.cli(2, "render", self.root, "--min-free-mib", 0)

    def test_marker_takes_priority_and_pressure_is_latched_during_pacing(self):
        flag = self.root / "stop"
        flag.touch()
        with patch("meridian.memory.available_mib", side_effect=AssertionError("not needed")):
            report = self.cli(75, "bake", self.root, "--min-free-mib", 1, "--pause-file", flag)
            self.assertEqual(report["reason"], "pause_file")
            self.assertEqual(report["work"]["memory"]["checks"], 0)
        with (
            window(min_free_mib=512) as w,
            pacing.limit_gpu(10),
            patch("meridian.memory.available_mib", side_effect=[512, 511]) as measure,
            patch.object(pacing.time, "sleep") as sleep,
            patch.object(pacing.time, "perf_counter", side_effect=[10, 10.05, 10.05]),
        ):
            acquire("exposure")
            with pacing.gpu_work():
                pass
            sleep.assert_not_called()
            with self.assertRaises(Paused) as exc:
                acquire("exposure", frame=7, sample=2)
            self.assertEqual(measure.call_count, 2)
            self.assertEqual(exc.exception.reason, "low_memory")
            self.assertEqual(exc.exception.where, dict(frame=7, sample=2))
            self.assertEqual(w.exposure, 1)

    def test_indirect_pass_survives_loss_of_the_sensor(self):
        shape = (8, 4)
        control = self.root / "bake.npy"
        values = np.random.default_rng(70).standard_normal((4, *shape)).astype("f")
        calls = []

        def sample(start, n, i):
            calls.append((start, i))
            return values[i, start : start + n]

        result = np.zeros(shape, "f")
        with (
            window(min_free_mib=4096) as w,
            patch("meridian.memory.available_mib", side_effect=[4321, OSError("offline")]),
        ):
            blocks = Blocks(control, "dev", shape, 3, 4)
            with self.assertRaises(Paused) as exc:
                blocks.accumulate(result, sample, "mesh", clock=lambda: 0.0)
            self.assertEqual(exc.exception.reason, "memory_unavailable")
            self.assertEqual(exc.exception.where["batch_pass"], 2)
            self.assertEqual(w.report()["memory"]["lowest_mib"], 4321)
        result.fill(0)
        with window(min_free_mib=1), patch("meridian.memory.available_mib", return_value=4096):
            done = Blocks(control, "dev", shape, 3, 4)
            done.accumulate(result, sample, "mesh", clock=lambda: 0.0)
        self.assertEqual(done.restored, 1)
        self.assertEqual(calls, [(s, i) for s in (0, 3, 6) for i in range(4)])
        np.testing.assert_array_equal(result, np.add.reduce(values, axis=0))


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
class Integration(Sandbox):
    def test_memory_pause_writes_hdr_sum_and_retries_only_unfinished_work(self):
        project = self.project()
        job = RenderJob(project, Profile(144, 5, 128, 1024, hdr=True))
        common = [
            self.root,
            "--frames",
            3,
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
        available = 6900
        orig = Renderer.sample

        def ask(renderer, *args, **kw):
            nonlocal available
            image = orig(renderer, *args, **kw)
            if args[-1] == 2:
                available = 5800
            return image

        with (
            patch("meridian.memory.available_mib", side_effect=lambda: available),
            patch.object(Renderer, "sample", ask),
        ):
            pause = self.cli(75, "render", *common, "--min-free-mib", 6144)
        self.assertEqual((pause["phase"], pause["reason"]), ("exposure", "low_memory"))
        self.assertEqual(pause["next"]["sample"], 3)
        self.assertEqual(pause["work"]["memory"]["lowest_mib"], 5800)
        self.assertEqual(pause["sample_cache"]["saved"], 1)
        self.assertFalse(job.file(3).exists())
        self.assertEqual(len(list(project.cache.rglob("*.msum"))), 1)
        with patch("meridian.memory.available_mib", return_value=6900):
            done = self.cli(0, "resume", *common, "--min-free-mib", 6000)
        self.assertEqual(done["sample_cache"]["restored_samples"], 2)
        self.assertEqual(done["work"]["used"], 3)
        self.assertTrue(frame_valid(job.file(3), True))
        self.assertFalse(list(project.cache.rglob("*.msum")))

        def pixels():
            return [job.file(3).with_suffix(ext).read_bytes() for ext in (".png", ".pqz")]

        current = pixels()
        force = self.cli(0, "render", *common, "--force")
        self.assertEqual(force["key"], done["key"])
        self.assertEqual(current, pixels())
