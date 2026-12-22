"""Single-part scanline OpenEXR. Uncompressed HALF or lossless ZIP blocks of FLOAT data."""

import re
import struct
import zlib

import numpy as np

from .io import publish


def header(width, height, names, half):
    def s(text):
        return text.encode("ascii") + b"\0"

    def prop(name, kind, val):
        return s(name) + s(kind) + struct.pack("<I", len(val)) + val

    if not names or any(not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9._]{0,30}", k) for k in names):
        raise ValueError("invalid EXR channel name")
    desc = struct.pack("<i4xii", 1 if half else 2, 1, 1)
    layer = b"".join(s(c) + desc for c in sorted(names)) + b"\0"
    window = struct.pack("<4i", 0, 0, width - 1, height - 1)
    return (
        struct.pack("<II", 20000630, 2)
        + prop("channels", "chlist", layer)
        + prop("compression", "compression", b"\0" if half else b"\3")
        + prop("dataWindow", "box2i", window)
        + prop("displayWindow", "box2i", window)
        + prop("lineOrder", "lineOrder", b"\0")
        + prop("pixelAspectRatio", "float", struct.pack("<f", 1))
        + prop("screenWindowCenter", "v2f", struct.pack("<ff", 0, 0))
        + prop("screenWindowWidth", "float", struct.pack("<f", 1))
        + b"\0"
    )


def encode_zip(raw):
    """Separate alternating bytes and predict from the preceding byte modulo 256."""
    x = np.frombuffer(raw, np.uint8)
    block = np.concatenate((x[::2], x[1::2]))
    block[1:] = block[1:] - block[:-1] + 128
    packed = zlib.compress(block, level=3)
    return packed if len(packed) < len(raw) else raw


def write_exr(path, planes, *, half=False):
    """Write all named planes with the same data window, sorted within each row."""
    names = sorted(planes)
    if not names or planes[names[0]].ndim != 2:
        raise ValueError("expected EXR planes")
    h, w = planes[names[0]].shape
    if not h or not w or any(v.shape != (h, w) for v in planes.values()):
        raise ValueError("inconsistent EXR resolution")
    head = header(w, h, names, half)
    rows = 1 if half else 16
    dtype = "<f2" if half else "<f4"
    positions = np.empty((h + rows - 1) // rows, dtype="<u8")
    ordered = [planes[k] for k in names]
    with publish(path) as tmp, tmp.open("wb") as stream:
        stream.write(head)
        stream.write(bytes(positions.nbytes))
        for index, y in enumerate(range(0, h, rows)):
            values = np.stack([a[y : y + rows] for a in ordered], axis=1).astype(dtype, copy=False)
            if not np.isfinite(values).all():
                raise ValueError("nonfinite or out-of-range EXR sample")
            raw = values.tobytes()
            packed = raw if half else encode_zip(raw)
            positions[index] = stream.tell()
            stream.write(struct.pack("<ii", y, len(packed)))
            stream.write(packed)
        stream.seek(len(head))
        stream.write(positions.tobytes())


def decode_zip(packed, size):
    if len(packed) == size:
        return np.frombuffer(packed, np.uint8)
    decoder = zlib.decompressobj()
    uncompressed = decoder.decompress(packed, size + 1)
    if not decoder.eof or decoder.unused_data or len(uncompressed) != size:
        raise ValueError("invalid EXR ZIP size")
    block = np.frombuffer(uncompressed, np.uint8).copy()
    block[1:] -= 128
    np.cumsum(block, dtype=np.uint8, out=block)
    out = np.empty_like(block)
    out[::2], out[1::2] = np.split(block, 2)
    return out


def scan_blocks(file, size, names):
    """Read only our named FLOAT layout. Bounds and channels come from the requested plan."""
    w, h = size
    names = sorted(names)
    if not (1 <= w <= 8192 and 1 <= h <= 8192 and 1 <= len(names) <= 64):
        raise ValueError("unsupported film channel layout")
    expected = header(w, h, names, False)
    with file.open("rb") as stream:
        if stream.read(len(expected)) != expected:
            raise ValueError("film EXR header mismatch")
        offsets = np.frombuffer(stream.read(((h + 15) // 16) * 8), dtype="<u8")
        if len(offsets) != (h + 15) // 16:
            raise ValueError("incomplete EXR offsets")
        for index, y in enumerate(range(0, h, 16)):
            if stream.tell() != offsets[index]:
                raise ValueError("EXR offsets disagree with scan lines")
            start, n = struct.unpack("<ii", stream.read(8))
            rows = min(h - y, 16)
            size_bytes = rows * w * len(names) * 4
            if start != y or not 0 < n <= size_bytes:
                raise ValueError("bad EXR block")
            packed = stream.read(n)
            if len(packed) != n:
                raise ValueError("incomplete EXR block")
            decoded = decode_zip(packed, size_bytes).view("<f4").reshape(rows, len(names), w)
            if not np.isfinite(decoded).all():
                raise ValueError("nonfinite film pass")
            yield y, {name: decoded[:, i] for i, name in enumerate(names)}
        if stream.read(1):
            raise ValueError("unexpected EXR data")
