"""
Purpose: Load metrics scan config from JSON; safe defaults if missing.
Author: Kevin Lefebvre
Last Updated: 2026-02-07

Config: excluded_dirs, excluded_globs, max_file_size_mb.
Defaults exclude scripts/, node_modules, build, etc.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, FrozenSet, Tuple

# Safe defaults (scripts excluded by default)
_DEFAULT_EXCLUDED_DIRS: FrozenSet[str] = frozenset({
    ".git", "node_modules", ".next", "dist", "build", ".cache",
    "venv", ".venv", "__pycache__", "coverage", "scripts",
    ".pytest_cache", ".mypy_cache", ".tox",
})

_DEFAULT_EXCLUDED_GLOBS: Tuple[str, ...] = (
    "*.min.js", "*.min.css", "*.map", "bundle*.js", "*.bundle.js",
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
)

_DEFAULT_MAX_FILE_SIZE_MB = 5


def _config_path() -> Path:
    """Path to metrics scan config JSON."""
    base = Path(__file__).resolve().parent
    return Path(os.getenv("METRICS_SCAN_CONFIG_PATH", str(base / "metrics_scan_config.json")))


def load_config() -> Dict[str, Any]:
    """
    Load metrics scan config from JSON file. Safe defaults if missing/invalid.

    Returns:
        dict with: excluded_dirs (frozenset), excluded_globs (tuple), max_file_bytes (int).
    """
    path = _config_path()
    if not path.is_file():
        return _defaults()

    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return _defaults()

    if not isinstance(data, dict):
        return _defaults()

    excluded_dirs: FrozenSet[str]
    raw_dirs = data.get("excluded_dirs")
    if isinstance(raw_dirs, list):
        excluded_dirs = frozenset(str(x).strip() for x in raw_dirs if x)
        if not excluded_dirs:
            excluded_dirs = _DEFAULT_EXCLUDED_DIRS
    else:
        excluded_dirs = _DEFAULT_EXCLUDED_DIRS

    excluded_globs: Tuple[str, ...]
    raw_globs = data.get("excluded_globs")
    if isinstance(raw_globs, list):
        excluded_globs = tuple(str(x).strip() for x in raw_globs if x)
        if not excluded_globs:
            excluded_globs = _DEFAULT_EXCLUDED_GLOBS
    else:
        excluded_globs = _DEFAULT_EXCLUDED_GLOBS

    max_mb = data.get("max_file_size_mb")
    if isinstance(max_mb, (int, float)) and 0 < max_mb <= 10_000:
        max_file_bytes = int(max_mb * 1024 * 1024)
    else:
        max_file_bytes = _DEFAULT_MAX_FILE_SIZE_MB * 1024 * 1024

    return {
        "excluded_dirs": excluded_dirs,
        "excluded_globs": excluded_globs,
        "max_file_bytes": max_file_bytes,
    }


def _defaults() -> Dict[str, Any]:
    """Return default config (scripts excluded)."""
    return {
        "excluded_dirs": _DEFAULT_EXCLUDED_DIRS,
        "excluded_globs": _DEFAULT_EXCLUDED_GLOBS,
        "max_file_bytes": _DEFAULT_MAX_FILE_SIZE_MB * 1024 * 1024,
    }
