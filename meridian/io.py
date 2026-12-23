"""Shared serialization and crash-safe local artefacts."""

import contextlib
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

PACKAGE = Path(__file__).resolve().parent
HOME = PACKAGE.parent


class UniqueLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError("write out YAML aliases explicitly in studio inputs")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ValueError(f"expected string key at line {key_node.start_mark.line + 1}")
            if key in result:
                raise ValueError(f"duplicate key {key} at line {key_node.start_mark.line + 1}")
            result[key] = self.construct_object(value, deep=deep)
        return result


# CoreSlopper writes strings such as song dates and yes/no lyric fragments.
# Disable YAML 1.1's implicit date and non-JSON boolean coercion.
UniqueLoader.yaml_implicit_resolvers = {
    key: [
        (tag, rx)
        for tag, rx in rules
        if tag not in ("tag:yaml.org,2002:timestamp", "tag:yaml.org,2002:bool")
    ]
    for key, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
UniqueLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile("^(?:true|false)$", re.I), list("TtFf")
)


def read(path):
    if path.stat().st_size > 16 * 1024**2:
        raise ValueError(f"metadata file too large {path.name}")
    return yaml.load(path.read_text(encoding="utf-8-sig"), Loader=UniqueLoader)


def local(base, relative):
    """Resolve existing symlinks before checking containment, also for new outputs."""
    candidate = Path(relative)
    dest = (base / candidate).resolve()
    if (
        candidate.is_absolute()
        or candidate.drive
        or ".." in candidate.parts
        or not dest.is_relative_to(base.resolve())
    ):
        raise ValueError(f"expected project-relative path, got {relative!s}")
    return dest


def safe_name(s):
    if s.lower().split(".")[0] in (
        "con",
        "nul",
        "aux",
        "prn",
        *(f"com{i}" for i in range(10)),
        *(f"lpt{i}" for i in range(10)),
    ):
        raise ValueError("reserved device filename")
    return s


def normalize(data):
    if isinstance(data, Path):
        return data.as_posix()
    if isinstance(data, (np.ndarray, np.generic)):
        return data.tolist()
    if hasattr(data, "model_dump"):
        return data.model_dump(mode="json")
    raise TypeError(type(data).__name__)


def dumps(data, pretty=False):
    return json.dumps(
        data,
        default=normalize,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        indent=2 if pretty else None,
        separators=None if pretty else (",", ":"),
    )


def digest(*components):
    return hashlib.sha256(dumps(components).encode()).hexdigest()


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@lru_cache(maxsize=32)
def revision(*files):
    return digest([(file, checksum(PACKAGE / file)) for file in files])


def _replace(source, target):
    """Retry a transient Windows sharing conflict without exposing a partial file."""
    for attempt in range(7):
        try:
            os.replace(source, target)
            return
        except OSError as exc:
            # A reader without FILE_SHARE_DELETE can hold an otherwise
            # replaceable checkpoint. Never remove the old one as a fallback.
            if getattr(exc, "winerror", None) not in (5, 32, 33) or attempt == 6:
                raise
            time.sleep(0.02 * 2**attempt)


@contextlib.contextmanager
def publish(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=path.suffix, prefix=".pending-", dir=path.parent)
    os.close(fd)
    try:
        yield Path(tmp)
        _replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def intact(path):
    """Check intermediates before trusting cached geometry or ray data on the GPU."""
    try:
        if not path.is_file():
            return False
        return path.with_suffix(path.suffix + ".sha256").read_text(encoding="ascii").strip() == checksum(
            path
        )
    except (OSError, ValueError, UnicodeError):
        return False


@contextlib.contextmanager
def intermediate(path):
    with publish(path) as tmp:
        yield tmp
        sha = checksum(tmp)
    write(path.with_suffix(path.suffix + ".sha256"), sha + "\n")


def write(path, text):
    with publish(path) as tmp:
        tmp.write_text(text, encoding="utf-8", newline="\n")


def write_json(path, doc):
    write(path, dumps(doc, True) + "\n")


def write_yaml(path, doc):
    # Shared Python lists must not create anchors the strict reader would reject.
    plain = json.loads(json.dumps(doc, ensure_ascii=False, allow_nan=False, default=normalize))
    write(path, yaml.safe_dump(plain, allow_unicode=True, sort_keys=False, width=110))


def log(s):
    print(s, file=sys.stderr, flush=True)
