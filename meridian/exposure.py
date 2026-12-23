"""Lossless intermediate sums of a still or film exposure.

A partial sum never counts as a completed frame. The sample sequence and
the driver's floating point order are unchanged by saving or restoring it.
"""

import hashlib
import os
import struct
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass

import numpy as np

from .io import digest, log, publish

HEADER = struct.Struct("<8s32sIIIII")
MAGIC = b"MRDSUM01"
HASH = 32
_current = ContextVar("meridian_exposure_cache", default=None)


@dataclass
class Progress:
    every: int | None
    restored_frames: int = 0
    restored_samples: int = 0
    saved: int = 0
    ignored: int = 0

    def report(self):
        return asdict(self)


@contextmanager
def sampling(every=None, *, on_pause=False):
    """Scheduling control. Neither the interval nor the path is part of the image."""
    if every is not None and (type(every) is not int or not 1 <= every <= 255):
        raise ValueError("--checkpoint-samples expects an integer from 1 to 255")
    stats = Progress(every) if every or on_pause else None
    token = _current.set(stats)
    try:
        yield stats
    finally:
        _current.reset(token)


def active():
    return _current.get() is not None


def for_frame(renderer, frame, shot, receipt=None):
    stats = _current.get()
    if not stats or renderer.options.samples == 1:
        return None
    if renderer.signals:
        raise ValueError("sample checkpoints do not include simultaneous film passes")
    attrs = renderer.ctx.info
    device = tuple(attrs.get(k, "") for k in ("GL_VENDOR", "GL_RENDERER", "GL_VERSION"))
    options = renderer.options
    if shot not in renderer.exposure_keys:
        renderer.exposure_keys[shot] = options.key(renderer.p, shot)
    partial = FrameSum(
        renderer.p.cache,
        renderer.exposure_keys[shot],
        device,
        frame,
        options.size,
        options.samples,
        stats,
        receipt.force if receipt else False,
    )
    if receipt is not None:
        receipt.checkpoint = partial
    return partial


def finite(data):
    values = np.frombuffer(data, np.float32)
    return all(np.isfinite(values[i : i + 65536]).all() for i in range(0, len(values), 65536))


class FrameSum:
    """A fixed-size, checksummed snapshot with one atomic replacement per update."""

    def __init__(self, base, shot_key, device, frame, size, samples, stats, force=False):
        w, h = size
        key = digest("exposure-v1", sys.byteorder, shot_key, device)
        self.path = base / "samples" / key / f"{frame:06}.msum"
        self.fields = (MAGIC, bytes.fromhex(key), w, h, int(frame), samples)
        self.length = w * h * 16
        self.stats = stats
        self.force = force
        self.samples = samples
        self.frame = frame
        self.saved_at = 0

    def load(self, ctx, texture):
        if self.force:
            return 0
        try:
            with self.path.open("rb") as f:
                if os.fstat(f.fileno()).st_size != self.length + HEADER.size + HASH:
                    raise ValueError("length")
                header = f.read(HEADER.size)
                *fields, count = HEADER.unpack(header)
                if tuple(fields) != self.fields or not 0 < count < self.samples:
                    raise ValueError("identity")
                data = f.read(self.length)
                h = hashlib.sha256(header)
                h.update(data)
                if len(data) != self.length or h.digest() != f.read(HASH) or not finite(data):
                    raise ValueError("payload")
        except FileNotFoundError:
            return 0
        except (OSError, ValueError, struct.error):
            self.stats.ignored += 1
            log(f"frame {self.frame} · ignoring invalid sample checkpoint")
            return 0
        texture.write(data)
        if ctx.error != "GL_NO_ERROR":
            raise RuntimeError(f"GPU upload failed while resuming frame {self.frame}")
        self.stats.restored_samples += count
        self.stats.restored_frames += 1
        log(f"frame {self.frame} · restored {count}/{self.samples} samples")
        return count

    def update(self, ctx, texture, count, *, pausing=False):
        if not 0 < count < self.samples or count == self.saved_at:
            return
        if not pausing and (not self.stats.every or count % self.stats.every):
            return
        data = texture.read()
        if ctx.error != "GL_NO_ERROR" or len(data) != self.length or not finite(data):
            raise RuntimeError(f"invalid colour buffer at frame {self.frame}, sample {count}")
        header = HEADER.pack(*self.fields, count)
        h = hashlib.sha256(header)
        h.update(data)
        with publish(self.path) as tmp, tmp.open("wb") as f:
            f.write(header)
            f.write(data)
            f.write(h.digest())
        self.saved_at = count
        self.stats.saved += 1

    def finish(self):
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            # A second reader may still hold this file on Windows. The
            # finished frame receipt always takes precedence over this sum.
            log(f"frame {self.frame} · could not retire its sample checkpoint")


@dataclass
class Receipt:
    """Let a PNG/PQ or EXR writer retire the sum only after committing its outputs."""

    force: bool = False
    checkpoint: FrameSum | None = None

    def finish(self):
        if self.checkpoint is not None:
            self.checkpoint.finish()
            self.checkpoint = None
