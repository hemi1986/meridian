"""An opt-in scheduling limit, independent of image content and cache keys."""

import time
from contextlib import contextmanager
from contextvars import ContextVar

_budget = ContextVar("meridian_gpu_percent", default=100)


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
    time.sleep(cost * (100 - budget) / budget)
