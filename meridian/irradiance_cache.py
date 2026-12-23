"""Small, restartable blocks for the accumulation of indirect irradiance."""

import struct
import time
from contextlib import suppress
from hashlib import sha256

import numpy as np

from .io import digest, log, publish
from .pacing import Paused, acquire


class Blocks:
    """A partial sum belongs to one shader, device, mesh, batch and pass count.

    Files contain only a progress counter, little-endian float32 values and
    a checksum bound to this block. Readers never infer dimensions from disk.
    """

    def __init__(self, path, device, shape, batch, passes):
        self.batch = batch
        self.passes = passes
        self.key = digest("irradiance-blocks-1", path.stem, device, shape, batch, passes)
        self.folder = path.parent / ".parts" / self.key
        self.count = shape[0]
        self.steps = (self.count + batch - 1) // batch * passes
        self.restored = 0

    def path(self, start):
        return self.folder / (str(start) + ".part")

    def sign(self, start, data):
        check = sha256(self.key.encode("ascii"))
        check.update(struct.pack("<Q", start))
        check.update(data)
        return check.digest()

    def save(self, start, step, block):
        if not np.isfinite(block).all():
            raise ValueError("nonfinite intermediate irradiance")
        raw = struct.pack("<I", step) + block.astype("<f4", copy=False).tobytes()
        with publish(self.path(start)) as tmp:
            with tmp.open("wb") as f:
                f.write(self.sign(start, raw))
                f.write(raw)

    def restore(self, start, block):
        n = 36 + block.size * 4
        try:
            with self.path(start).open("rb") as f:
                data = f.read(n + 1)
        except OSError:
            return 0
        if len(data) != n or data[:32] != self.sign(start, data[32:]):
            return 0
        (step,) = struct.unpack_from("<I", data, 32)
        values = np.frombuffer(data, "<f4", offset=36)
        if not 0 < step <= self.passes or not np.isfinite(values).all():
            return 0
        block[:] = values.reshape(block.shape)
        return step

    def accumulate(self, target, sample, name, *, clock=time.perf_counter):
        """Keep float32 addition in the original sample order at every receiver."""
        mark = report = clock()
        done = self.restored = 0
        for start in range(0, self.count, self.batch):
            block = target[start : start + self.batch]
            block.fill(0)
            first = self.restore(start, block) if self.steps > 1 else 0
            self.restored += first
            done += first
            for i in range(first, self.passes):
                try:
                    acquire("irradiance", mesh=name, start=start, batch_pass=i + 1, passes=self.passes)
                except Paused:
                    # Even a sub-four-second window must advance on multi-pass blocks.
                    if i > first:
                        self.save(start, i, block)
                    raise
                block += sample(start, len(block), i)
                done += 1
                now = clock()
                if self.steps > 1 and (i + 1 == self.passes or now - mark >= 4):
                    self.save(start, i + 1, block)
                    mark = now
                if now - report >= 15:
                    log(f"bake {name} · {done}/{self.steps} batches · {self.restored} restored")
                    report = now
        if self.restored:
            log(f"bake {name} · resumed {self.restored}/{self.steps} batches")

    def discard(self):
        # Only known blocks after the complete lightmap has been published.
        # Another process may be reading or finishing the same bake.
        if self.folder.is_dir():
            for i in range(0, self.count, self.batch):
                with suppress(OSError):
                    self.path(i).unlink(missing_ok=True)
            with suppress(OSError):
                self.folder.rmdir()
