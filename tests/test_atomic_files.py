"""Only an atomic rename may replace the last valid render checkpoint."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from meridian.io import publish


class AtomicFiles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "000069.msum"
        self.path.write_bytes(b"old")

    def commit(self):
        with publish(self.path) as tmp:
            tmp.write_bytes(b"complete")
            self.assertEqual(self.path.read_bytes(), b"old")

    def test_windows_rename_reuses_the_same_complete_temporary_file(self):
        move = os.replace
        offered = []

        def locked(src, dst):
            self.assertEqual(Path(src).read_bytes(), b"complete")
            self.assertEqual(dst.read_bytes(), b"old")
            offered.append(src)
            if len(offered) <= 3:
                exc = PermissionError("active reader")
                exc.winerror = (5, 32, 33)[len(offered) - 1]
                raise exc
            move(src, dst)

        with patch("meridian.io.os.replace", locked), patch("meridian.io.time.sleep") as delay:
            self.commit()
        self.assertEqual(len(offered), 4)
        self.assertEqual(len(set(offered)), 1)
        self.assertEqual(delay.call_count, 3)
        self.assertEqual(self.path.read_bytes(), b"complete")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_real_errors_surface_and_retries_are_bounded(self):
        for code, tries in ((5, 7), (112, 1), (None, 1)):
            error = OSError("no replacement")
            if code is not None:
                error.winerror = code
            with (
                patch("meridian.io.os.replace", side_effect=error) as attempt,
                patch("meridian.io.time.sleep") as delay,
                self.assertRaises(OSError) as exc,
            ):
                self.commit()
            self.assertIs(exc.exception, error)
            self.assertEqual(attempt.call_count, tries)
            self.assertLessEqual(sum(c.args[0] for c in delay.call_args_list), 1.27)
            self.assertEqual(self.path.read_bytes(), b"old")
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    @unittest.skipUnless(os.name == "nt", "Windows sharing semantics")
    def test_living_reader_releases_an_actual_windows_checkpoint(self):
        with (
            self.path.open("rb") as reader,
            patch("meridian.io.time.sleep", side_effect=lambda seconds: reader.close()) as delay,
        ):
            self.commit()
        self.assertEqual(delay.call_count, 1)
        self.assertEqual(self.path.read_bytes(), b"complete")
