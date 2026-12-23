"""Opt-in transfer of hash-pinned binary props. No redirects, registry clients or credentials."""

import hashlib
import http.client
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from .io import local, publish


class Transfers:
    """One temporary cache per sourcing command, isolated from the output project."""

    def __init__(self, base, hosts):
        self.base = Path(base)
        self.hosts = {host.lower() for host in hosts}
        for host in self.hosts:
            if len(host) > 253 or not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,63}", host):
                raise ValueError(
                    "--fetch-from requires an exact DNS hostname without port, path or wildcard"
                )
        self.remaining = 512 * 1024**2
        self.files = 16

    def resolve(self, folder, mesh, url):
        if not url or local(folder, mesh.file.replace("\\", "/")).is_file():
            return folder, mesh
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc.lower() not in self.hosts:
            raise ValueError("download_host_not_enabled")
        if (
            parsed.fragment
            or parsed.query
            or not parsed.path.startswith("/")
            or parsed.path.startswith("//")
        ):
            raise ValueError("use a direct HTTPS asset URL without query or fragment")
        ext = Path(mesh.file).suffix.lower()
        if not mesh.sha256 or ext not in (".glb", ".mprop"):
            raise ValueError("downloads require a pinned .glb or .mprop sha256")
        target = self.base / (mesh.sha256 + ext)
        if not target.is_file():
            self.download(parsed, target, mesh.sha256)
        return self.base, mesh.model_copy(update={"file": target.name})

    def download(self, parsed, target, expected):
        if self.files <= 0 or self.remaining <= 0:
            raise ValueError("transfer budget exhausted")
        self.files -= 1
        connection = http.client.HTTPSConnection(parsed.hostname, timeout=20)
        start = time.monotonic()
        try:
            connection.request(
                "GET",
                parsed.path,
                headers={"User-Agent": "Meridian-Model-Sourcing/1", "Accept-Encoding": "identity"},
            )
            reply = connection.getresponse()
            if reply.status != 200:
                raise ValueError(f"asset server returned HTTP {reply.status}. Use a direct URL")
            limit = min(self.remaining, 256 * 1024**2)
            if reply.length is not None and reply.length > limit:
                raise ValueError("download exceeds the transfer budget")
            sha = hashlib.sha256()
            with publish(target) as tmp:
                with tmp.open("wb") as stream:
                    while block := reply.read(256 * 1024):
                        self.remaining -= len(block)
                        limit -= len(block)
                        if limit < 0 or time.monotonic() - start > 120:
                            raise ValueError("transfer budget exhausted")
                        sha.update(block)
                        stream.write(block)
                if sha.hexdigest() != expected:
                    raise ValueError("download sha256 mismatch")
        except (OSError, http.client.HTTPException) as exc:
            raise ValueError(f"model download failed ({type(exc).__name__})") from exc
        finally:
            connection.close()
