"""Deterministic hashing for stage caching.

A stage's cache key is the hash of: its declared input artifact file contents,
its resolved parameters, and the provider/model version it ran with. If nothing
changed, the cached artifacts are reused on resume instead of recomputing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable


def hash_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    """SHA-256 of a file's bytes. Returns 'missing' if the file is absent."""
    p = Path(path)
    if not p.exists():
        return "missing"
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def hash_obj(obj: Any) -> str:
    """Stable SHA-256 of any JSON-serialisable object (order-independent)."""
    blob = json.dumps(obj, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def stage_cache_key(
    input_files: Iterable[str | Path],
    params: Any,
    provider_version: str,
) -> str:
    """Combined cache key for a stage run."""
    parts = {
        "inputs": [hash_file(p) for p in input_files],
        "params": params,
        "provider_version": provider_version,
    }
    return hash_obj(parts)
