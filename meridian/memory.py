"""An opt-in physical RAM threshold at renderer checkpoints, in binary MiB."""

import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path


@cache
def windows_reader():
    import ctypes as c

    class Status(c.Structure):
        _fields_ = [
            ("length", c.c_uint32),
            ("load", c.c_uint32),
            ("physical", c.c_uint64),
            ("available", c.c_uint64),
            ("page_file", c.c_uint64),
            ("avail_page_file", c.c_uint64),
            ("virtual", c.c_uint64),
            ("avail_virtual", c.c_uint64),
            ("extended", c.c_uint64),
        ]

    query = c.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx
    query.argtypes = [c.POINTER(Status)]
    query.restype = c.c_int

    def read():
        state = Status(length=c.sizeof(Status))
        if not query(c.byref(state)):
            raise c.WinError(c.get_last_error())
        return state.available // (1024 * 1024)

    return read


def linux_mib():
    with Path("/proc/meminfo").open("rb") as f:
        for line in f:
            if line.startswith(b"MemAvailable:"):
                row = line.split()
                if len(row) == 3 and row[1].isdigit() and row[2] == b"kB":
                    return int(row[1]) // 1024
                break
    raise OSError("no usable MemAvailable in /proc/meminfo")


def available_mib():
    if sys.platform == "win32":
        return windows_reader()()
    if sys.platform.startswith("linux"):
        return linux_mib()
    raise OSError("--min-free-mib needs Windows or Linux")


@dataclass
class Reserve:
    min_free_mib: int
    checks: int = 0
    available: int | None = None
    lowest: int | None = None
    error: str | None = None

    def __post_init__(self):
        if type(self.min_free_mib) is not int or self.min_free_mib < 1:
            raise ValueError("--min-free-mib expects a positive integer")

    def reason(self):
        # Latch a low reading during duty pacing. The caller still has to
        # accumulate and publish the admitted unit before we raise Paused.
        if self.error is not None:
            return "memory_unavailable"
        if self.available is not None and self.available < self.min_free_mib:
            return "low_memory"
        self.checks += 1
        try:
            self.available = available_mib()
        except (OSError, ValueError) as exc:
            self.error = str(exc)
            self.available = None
            return "memory_unavailable"
        self.lowest = self.available if self.lowest is None else min(self.lowest, self.available)
        return "low_memory" if self.available < self.min_free_mib else None

    def report(self):
        row = dict(
            min_free_mib=self.min_free_mib,
            available_mib=self.available,
            lowest_mib=self.lowest,
            checks=self.checks,
        )
        if self.error is not None:
            row["error"] = self.error
        return row
