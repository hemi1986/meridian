"""Software rendering is a separate choice from CPU-only project inspection."""

import os
from unittest.mock import Mock, patch

from test_engine import Sandbox
from test_film_channels import plane

from meridian.device import backend, render_device, software_context, windows_mesa, worker_limit
from meridian.light import context
from meridian.render import Profile


class Backend(Sandbox):
    def test_same_camera_separate_cache_and_context_restore(self):
        self.story = plane(self.story)
        p = self.project()
        profile = Profile(144, 1, 64, 1024)
        hardware = profile.key(p, "slide")
        before = self.cli(0, "passes", self.root, "--frames", 0, "--plan-only")
        with patch("moderngl.create_standalone_context", side_effect=AssertionError):
            sw = self.cli(0, "--llvmpipe", "passes", self.root, "--frames", 0, "--plan-only")
            self.cli(2, "--llvmpipe", "doctor", "--cpu")
        self.assertNotEqual(before["key"], sw["key"])
        self.assertEqual(before["frames"], sw["frames"])
        self.assertEqual(before["project"], sw["project"])
        self.assertEqual(backend(), "auto")
        with render_device(True):
            self.assertNotEqual(profile.key(p, "slide"), hardware)
            with self.assertRaises(RuntimeError), render_device():
                self.assertEqual(backend(), "auto")
                raise RuntimeError
            self.assertEqual(backend(), "llvmpipe")
        self.assertEqual(hardware, profile.key(p, "slide"))

    def test_no_automatic_fallback_or_work_on_wrong_device(self):
        ctx = Mock(info={"GL_RENDERER": "Desktop hardware"})
        with patch("sys.platform", "linux"), patch.dict(os.environ, {"GALLIUM_DRIVER": "old"}, clear=True):
            with (
                render_device(True),
                patch("moderngl.create_standalone_context", return_value=ctx) as create,
            ):
                with self.assertRaisesRegex(RuntimeError, "refusing"):
                    context()
            create.assert_called_once_with(require=430, backend="egl")
            ctx.release.assert_called_once()
            self.assertEqual(dict(os.environ), {"GALLIUM_DRIVER": "old"})

    def test_scope_and_thread_budget(self):
        expected = Mock(info={"GL_RENDERER": "llvmpipe (LLVM)"})

        def build(**kwargs):
            self.assertEqual(kwargs, dict(backend="egl", require=430))
            self.assertEqual(os.environ["LIBGL_ALWAYS_SOFTWARE"], "1")
            self.assertEqual(os.environ["LP_NUM_THREADS"], "2")
            self.assertEqual(os.environ["GALLIUM_DRIVER"], "llvmpipe")
            return expected

        with patch("sys.platform", "linux"), patch.dict(os.environ, {"LP_NUM_THREADS": "2"}, clear=True):
            self.assertIs(software_context(build), expected)
            self.assertEqual(dict(os.environ), {"LP_NUM_THREADS": "2"})
            for value in ("0", "3.5", "200", "8x", "-1"):
                os.environ["LP_NUM_THREADS"] = value
                with self.assertRaises(ValueError):
                    worker_limit()
            os.environ.pop("LP_NUM_THREADS")
            self.assertEqual(worker_limit(), 1)

    def test_windows_path_from_user_environment_only(self):
        for value in ("", "mesa", "../driver", "//example/share/driver", str(self.root)):
            with patch.dict(os.environ, {"MERIDIAN_MESA_DIR": value}):
                with self.assertRaises(ValueError):
                    windows_mesa()
        for filename in ("opengl32.dll", "libgallium_wgl.dll"):
            (self.root / filename).touch()
        with patch.dict(os.environ, {"MERIDIAN_MESA_DIR": str(self.root)}):
            self.assertEqual(windows_mesa(), self.root / "opengl32.dll")
