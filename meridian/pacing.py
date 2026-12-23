"""An opt-in scheduling limit, independent of image content and cache keys."""

import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

from .memory import Reserve

_budget = ContextVar("meridian_gpu_percent", default=100)
_work = ContextVar("meridian_render_window", default=None)


class Paused(Exception):
    """The next unit was declined before submission. The current unit is safe."""

    def __init__(self, reason, phase, **where):
        self.reason = reason
        self.phase = phase
        self.where = where
        super().__init__(f"paused before {phase} ({reason})")


@dataclass
class Work:
    limit: int | None
    marker: Path | None
    irradiance: int = 0
    exposure: int = 0
    reserve: Reserve | None = None

    def signalled(self):
        if self.marker is None:
            return False
        try:
            self.marker.lstat()
        except FileNotFoundError:
            return False
        return True

    def inhibition(self):
        if self.signalled():
            return "pause_file"
        return self.reserve.reason() if self.reserve else None

    def report(self):
        return dict(
            limit=self.limit,
            irradiance=self.irradiance,
            exposure=self.exposure,
            used=self.irradiance + self.exposure,
            **({"memory": self.reserve.report()} if self.reserve else {}),
        )

    def poll(self, phase, **where):
        if reason := self.inhibition():
            raise Paused(reason, phase, **where)
        if self.limit is not None and self.irradiance + self.exposure >= self.limit:
            raise Paused("work_limit", phase, **where)


@contextmanager
def window(limit=None, marker=None, *, min_free_mib=None):
    """Scope a cooperative workload to this call only. The caller owns the flag."""
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("--work-limit expects a positive integer")
    work = None
    if limit is not None or marker is not None or min_free_mib is not None:
        work = Work(
            limit,
            Path(marker).expanduser().absolute() if marker is not None else None,
            reserve=Reserve(min_free_mib) if min_free_mib is not None else None,
        )
    token = _work.set(work)
    try:
        yield work
    finally:
        _work.reset(token)


def controlled():
    return _work.get() is not None


def before_context():
    """Memory or the pause marker may change while the CPU prepares a set."""
    work = _work.get()
    if work is not None and (reason := work.inhibition()):
        raise Paused(reason, "context")


def acquire(phase, **where):
    """Count only new work. Cache hits, planning and encoding do not count."""
    work = _work.get()
    if work is None:
        return
    work.poll(phase, **where)
    if phase == "irradiance":
        work.irradiance += 1
    elif phase == "exposure":
        work.exposure += 1
    else:
        raise ValueError(f"unknown render phase {phase}")


@contextmanager
def limit_gpu(percent):
    """Provide regular idle time on a shared desktop. No driver settings change."""
    if type(percent) is not int or not 1 <= percent <= 100:
        raise ValueError("gpu-duty must be an integer from 1 to 100")
    token = _budget.set(percent)
    try:
        yield
    finally:
        _budget.reset(token)


@contextmanager
def gpu_work(ctx=None):
    """Bound a submission to one film sample, one preview or one GI batch.

    Buffer readback already waits for submitted work. Other passes need an
    explicit fence only when sharing the GPU. Elapsed host time is a proxy for
    busy time, so this is a duty target and cannot constrain other processes.
    """
    budget = _budget.get()
    if budget == 100:
        yield
        return
    start = time.perf_counter()
    yield
    if ctx is not None:
        ctx.finish()
    cost = min(0.5, max(0.0, time.perf_counter() - start))
    delay = cost * (100 - budget) / budget
    work = _work.get()
    if work is None or (work.marker is None and work.reserve is None):
        time.sleep(delay)
        return
    # Finish persisting this unit first. Do not stay asleep on a fresh stop signal.
    end = time.perf_counter() + delay
    while delay > 0 and not work.inhibition():
        time.sleep(min(0.08, delay))
        delay = end - time.perf_counter()
