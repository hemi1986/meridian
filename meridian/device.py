"""Software OpenGL as an explicit, fail-closed option for the film renderer.

Only the invoking user supplies a driver. No paths or dispatch decisions
are read from a scene, project, reference, or asset.
"""

import os
import sys
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from pathlib import Path

_selected = ContextVar("meridian_render_device", default="auto")


def backend():
    return _selected.get()


@contextmanager
def render_device(software=False):
    """Keep regular planning commands and existing hardware settings unchanged."""
    token = _selected.set("llvmpipe" if software else "auto")
    try:
        yield
    finally:
        _selected.reset(token)


def windows_mesa():
    value = os.getenv("MERIDIAN_MESA_DIR", "")
    directory = Path(value)
    if not directory.is_absolute() or value.startswith(("\\\\", "//")):
        raise ValueError("set MERIDIAN_MESA_DIR to a trusted local absolute directory with Mesa x64")
    driver = directory / "opengl32.dll"
    if not all(p.is_file() for p in (driver, directory / "libgallium_wgl.dll")):
        raise ValueError("expected Mesa opengl32.dll and libgallium_wgl.dll in MERIDIAN_MESA_DIR")
    return driver.resolve()


def worker_limit():
    value = os.getenv("LP_NUM_THREADS", "1")
    if not value.isascii() or not value.isdecimal() or not 1 <= int(value) <= 128:
        raise ValueError("choose LP_NUM_THREADS between 1 and 128")
    return int(value)


def software_context(factory):
    """No fallback to a hardware context when the user requested software."""
    env = dict(GALLIUM_DRIVER="llvmpipe", LIBGL_ALWAYS_SOFTWARE="1", LP_NUM_THREADS=str(worker_limit()))
    params = dict(require=430)
    with ExitStack() as stack:
        if sys.platform == "win32":
            path = windows_mesa()
            stack.enter_context(os.add_dll_directory(str(path.parent)))
            params["libgl"] = str(path)
            env["GLCONTEXT_WIN_LIBGL"] = str(path)
        elif sys.platform == "linux":
            params["backend"] = "egl"
        else:
            raise RuntimeError("software mode needs Mesa on Windows or Linux")
        for key, value in env.items():
            previous = os.environ.get(key)
            if previous is None:
                stack.callback(os.environ.pop, key, None)
            else:
                stack.callback(os.environ.__setitem__, key, previous)
            os.environ[key] = value
        c = factory(**params)
        try:
            if "llvmpipe" not in c.info["GL_RENDERER"].lower():
                raise RuntimeError("software mode requires llvmpipe, refusing to render on another device")
        except Exception:
            c.release()
            raise
        return c
