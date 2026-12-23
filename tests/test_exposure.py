"""Interruptions before, within and after the integration of a film frame."""

import hashlib
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from test_engine import Sandbox

from meridian.delivery import RenderJob, frame_valid
from meridian.exposure import HEADER, FrameSum, Progress, Receipt, active, sampling
from meridian.render import Profile, Renderer


class Pixels:
    def __init__(self):
        self.data = np.arange(24, dtype=np.float32).tobytes()

    def read(self):
        return self.data

    def write(self, data):
        self.data = data


class Checkpoints(Sandbox):
    def setUp(self):
        super().setUp()
        self.ctx = SimpleNamespace(error="GL_NO_ERROR")
        self.pixels = Pixels()
        self.stats = Progress(2)

    def state(self, frame=6, shot="a", device="driver", samples=9, size=(3, 2), force=False):
        return FrameSum(self.root, shot, device, frame, size, samples, self.stats, force)

    def test_schedule_is_local_optional_and_validated(self):
        self.assertFalse(active())
        for n in (False, 0, 256, 1.5, -1):
            with self.assertRaises(ValueError), sampling(n):
                self.fail()
        with sampling(255) as p:
            self.assertTrue(active())
            with self.assertRaises(InterruptedError), sampling():
                self.assertFalse(active())
                raise InterruptedError()
            self.assertTrue(active())
        self.assertEqual(
            p.report(), dict(every=255, saved=0, restored_frames=0, restored_samples=0, ignored=0)
        )
        self.assertFalse(active())
        self.cli(2, "render", self.root, "--checkpoint-samples", "0")
        self.cli(2, "passes", self.root, "--checkpoint-samples", "1")

    def test_interval_force_driver_and_deferred_retirement(self):
        m = self.state()
        for i in [0, 1, 7, 9]:
            m.update(self.ctx, self.pixels, i)
        self.assertFalse(m.path.exists())
        m.update(self.ctx, self.pixels, 2)
        original = self.pixels.data
        self.pixels.data = b""
        self.assertEqual(self.state(force=True).load(self.ctx, self.pixels), 0)
        data = m.path.read_bytes()
        for other in (
            self.state(5),
            self.state(shot="b"),
            self.state(device="other"),
            self.state(samples=6),
            self.state(size=(2, 3)),
        ):
            other.path.parent.mkdir(parents=True, exist_ok=True)
            other.path.write_bytes(data)
            self.assertEqual(other.load(self.ctx, self.pixels), 0)
            self.assertFalse(self.pixels.data)
        self.assertEqual(self.stats.ignored, 5)
        self.assertEqual(m.load(self.ctx, self.pixels), 2)
        self.assertEqual(original, self.pixels.data)
        self.assertEqual(self.stats.restored_samples, 2)
        receipt = Receipt(checkpoint=m)
        receipt.finish()
        receipt.finish()
        self.assertFalse(m.path.exists())

    def test_ignore_corruption_and_impossible_samples(self):
        m = self.state()
        m.update(self.ctx, self.pixels, 2)
        good = m.path.read_bytes()

        def valid_checksum(content):
            return content + hashlib.sha256(content).digest()

        bad = [
            b"",
            good[:-1],
            good + b".",
            good[:-1] + bytes([good[-1] ^ 8]),
            valid_checksum(good[: HEADER.size] + np.full(24, np.nan, np.float32).tobytes()),
        ]
        for n in (0, 9, 10):
            bad.append(valid_checksum(HEADER.pack(*m.fields, n) + self.pixels.data))
        self.pixels.data = b"kept"
        for content in bad:
            m.path.write_bytes(content)
            self.assertEqual(m.load(self.ctx, self.pixels), 0)
            self.assertEqual(self.pixels.data, b"kept")
        self.assertEqual(self.stats.ignored, len(bad))
        self.assertEqual(self.stats.restored_frames, 0)

    def test_failed_write_and_failed_upload_do_not_consume_previous_sum(self):
        m = self.state()
        m.update(self.ctx, self.pixels, 2)
        old = m.path.read_bytes()
        self.pixels.data = np.full(24, -23, np.float32).tobytes()
        with patch("meridian.io.os.replace", side_effect=OSError("stop")), self.assertRaises(OSError):
            m.update(self.ctx, self.pixels, 4)
        self.assertFalse(list(m.path.parent.glob(".pending-*")))
        for invalid in [np.full(24, np.inf, np.float32).tobytes(), b"tiny"]:
            self.pixels.data = invalid
            with self.assertRaises(RuntimeError):
                m.update(self.ctx, self.pixels, 4)
        self.ctx.error = "GL_OUT_OF_MEMORY"
        with self.assertRaises(RuntimeError):
            m.load(self.ctx, self.pixels)
        self.assertEqual(self.stats.restored_frames, 0)
        with self.assertRaises(RuntimeError):
            m.update(self.ctx, self.pixels, 4)
        self.assertEqual(m.path.read_bytes(), old)
        self.assertEqual(self.stats.saved, 1)


@unittest.skipUnless(os.getenv("MERIDIAN_GPU_TESTS") == "1", "needs GL 4.3")
class Integration(Sandbox):
    def test_partial_exposure_matches_fresh_linear_sdr_and_pq(self):
        p = self.project()
        cfg = Profile(144, 7, 64, 1024, shutter=211, hdr=True)
        for linear in (False, True):
            with Renderer(p, cfg) as renderer, sampling(3) as a:
                real = renderer.sample

                def halt(*args, **kwargs):
                    if args[-1] == 5:
                        raise InterruptedError()
                    return real(*args, **kwargs)

                with patch.object(renderer, "sample", halt), self.assertRaises(InterruptedError):
                    renderer.frame(3, linear=linear)
                self.assertEqual(a.saved, 1)
            paths = list((p.cache / "samples").rglob("*.msum"))
            self.assertEqual(len(paths), 1)
            with (
                Renderer(p, cfg) as renderer,
                sampling(2) as b,
                patch.object(renderer, "sample", wraps=renderer.sample) as work,
            ):
                resumed = renderer.frame(3, linear=linear)
                source = renderer.accum.read()
                if not linear:
                    pq = renderer.pq_readback().copy()
                self.assertEqual([x.args[-1] for x in work.call_args_list], [4, 5, 6, 7])
                self.assertEqual(
                    b.report(), dict(every=2, saved=2, restored_frames=1, restored_samples=3, ignored=0)
                )
            self.assertFalse(paths[0].exists())
            with Renderer(p, cfg) as renderer:
                fresh = renderer.frame(3, linear=linear)
                self.assertEqual(source, renderer.accum.read())
                if not linear:
                    np.testing.assert_array_equal(pq, renderer.pq_readback())
                np.testing.assert_array_equal(np.asarray(resumed), np.asarray(fresh))

    def test_cli_hdr_interruption_recovery_force_and_finished_receipt(self):
        p = self.project()
        cfg = Profile(144, 5, 64, 1024, hdr=True)
        path = RenderJob(p, cfg).file(3)
        common = [
            self.root,
            "--frames",
            "3",
            "--height",
            "144",
            "--samples",
            "5",
            "--rays",
            "64",
            "--atlas",
            "1024",
            "--hdr",
            "--gpu-duty",
            "14",
        ]

        def stop():
            with patch("meridian.hdr.cache", side_effect=OSError("interrupted PQ")):
                failure = self.cli(2, "render", *common, "--checkpoint-samples", "2")
                self.assertEqual(failure["message"], "interrupted PQ")
            self.assertTrue(path.is_file())
            self.assertFalse(frame_valid(path, True))
            self.assertEqual(len(list((p.cache / "samples").rglob("*.msum"))), 1)

        stop()
        success = self.cli(0, "resume", *common, "--checkpoint-samples", "1")
        self.assertEqual(success["sample_cache"]["restored_samples"], 4)
        self.assertTrue(frame_valid(path, True))
        self.assertFalse(list((p.cache / "samples").rglob("*.msum")))
        png = path.read_bytes()
        pq = path.with_suffix(".pqz").read_bytes()
        done = self.cli(0, "resume", *common)
        self.assertNotIn("sample_cache", done)
        self.assertEqual(done["reused"], 1)
        self.assertEqual(done["key"], success["key"])
        path.with_suffix(".pqz").unlink()
        stop()
        force = self.cli(0, "render", *common, "--force", "--checkpoint-samples", "2")
        self.assertEqual(force["sample_cache"]["restored_samples"], 0)
        self.assertEqual(force["sample_cache"]["saved"], 2)
        self.assertTrue(frame_valid(path, True))
        self.assertEqual(png, path.read_bytes())
        self.assertEqual(pq, path.with_suffix(".pqz").read_bytes())
        self.assertFalse(list((p.cache / "samples").rglob("*.msum")))
