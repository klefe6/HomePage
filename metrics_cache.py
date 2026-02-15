"""
Purpose: Caching for computed metrics (Files, LOC).
Author: Kevin Lefebvre
Last Updated: 2026-02-08

Cache key: (service_id, metric, scan_fingerprint)
Fingerprint: exclusion rules + root path + size limit + ignore patterns
TTL: configurable, default 6 hours.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, FrozenSet, Optional, Tuple

# Default TTL: 6 hours
METRICS_CACHE_TTL_SECONDS = int(os.getenv("METRICS_CACHE_TTL_SECONDS", str(6 * 3600)))

# Optional file cache path (None = memory only)
METRICS_FILE_CACHE_PATH = os.getenv(
    "METRICS_FILE_CACHE_PATH",
    str(Path(__file__).parent / "cache" / "metrics_cache.json"),
)


def scan_fingerprint(
    root_path: str,
    max_file_bytes: int,
    ignore_dirs: FrozenSet[str],
    excluded_patterns: Tuple[str, ...],
    include_lockfiles: bool = False,
) -> str:
    """Produce a deterministic fingerprint for cache keying."""
    if not root_path or not root_path.strip():
        normalized_path = ""
    else:
        try:
            normalized_path = os.path.normpath(os.path.realpath(root_path))
        except OSError:
            normalized_path = os.path.normpath(root_path) if root_path else ""
    parts = [
        normalized_path,
        str(max_file_bytes),
        "|".join(sorted(ignore_dirs)),
        "|".join(sorted(excluded_patterns)),
        str(include_lockfiles),
    ]
    raw = "\n".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


# In-memory: (service_id, metric, fingerprint) -> {value, cached_at}
_memory_cache: Dict[Tuple[int, str, str], Dict[str, Any]] = {}


def _cache_key(sid: int, metric: str, fp: str) -> Tuple[int, str, str]:
    return (sid, metric, fp)


def get(
    service_id: int,
    metric: str,
    fingerprint: str,
    ttl_seconds: int = METRICS_CACHE_TTL_SECONDS,
) -> Optional[Tuple[int, str]]:
    """
    Get cached value if valid.
    Returns (value, status) or None. status is 'fresh' or 'stale'.
    """
    key = _cache_key(service_id, metric, fingerprint)
    entry = _memory_cache.get(key)
    if not entry:
        return None
    age = time.time() - entry["cached_at"]
    if age <= ttl_seconds:
        return (entry["value"], "fresh")
    return (entry["value"], "stale")


def set_(
    service_id: int,
    metric: str,
    fingerprint: str,
    value: int,
) -> None:
    """Store value in cache."""
    key = _cache_key(service_id, metric, fingerprint)
    _memory_cache[key] = {"value": value, "cached_at": time.time()}
    _maybe_persist()


def _maybe_persist() -> None:
    """Optionally write cache to file."""
    path = METRICS_FILE_CACHE_PATH
    if not path or not path.strip():
        return
    try:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = [
            {"sid": k[0], "metric": k[1], "fp": k[2], "value": v["value"], "cached_at": v["cached_at"]}
            for k, v in _memory_cache.items()
        ]
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=0)
    except (OSError, TypeError):
        pass


def load_from_file() -> int:
    """Load cache from file. Returns number of entries loaded."""
    path = METRICS_FILE_CACHE_PATH
    if not path or not os.path.isfile(path):
        return 0
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        count = 0
        now = time.time()
        for item in data if isinstance(data, list) else []:
            sid = item.get("sid")
            metric = item.get("metric")
            fp = item.get("fp")
            value = item.get("value")
            cached_at = item.get("cached_at", now)
            if sid is not None and metric and fp is not None and value is not None:
                key = _cache_key(int(sid), str(metric), str(fp))
                _memory_cache[key] = {"value": int(value), "cached_at": float(cached_at)}
                count += 1
        return count
    except (OSError, json.JSONDecodeError, TypeError):
        return 0


def clear_memory() -> None:
    """Clear in-memory cache (for tests)."""
    _memory_cache.clear()
