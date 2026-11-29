"""On-disk response cache keyed by (model, version, prompt hash, image sha256)."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_key(model: str, version: str, phash: str, image_sha: str) -> str:
    return hashlib.sha256("\x1f".join([model, version, phash, image_sha]).encode()).hexdigest()


class DiskCache:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _p(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def get(self, key: str) -> str | None:
        p = self._p(key)
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text())["response"]
        except (ValueError, KeyError):
            return None

    def put(self, key: str, response: str, **meta) -> None:
        p = self._p(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent)
        with os.fdopen(fd, "w") as f:
            json.dump({"response": response, **meta}, f)
        os.replace(tmp, p)  # atomic: concurrent writers cannot corrupt
