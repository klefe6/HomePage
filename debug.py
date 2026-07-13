"""
Purpose: Service Dashboard with real-time monitoring and control
Author: Kevin Lefebvre
Last Updated: 2026-01-19

Displays service status and provides Kill/Launch controls per service.
Uses shared utilities for robust process management with PID tracking.
"""

# Port migration in progress. Local ports follow the hcresearch 8GSN grouping plan.
# Public Cloudflare DNS may still need manual update.

import base64
import os
import re
import json
import logging
import subprocess
import socket
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, Tuple, List, Optional
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
import requests
from flask import Flask, redirect, render_template, request, session, url_for
from flask import jsonify, Response
from werkzeug.exceptions import RequestEntityTooLarge

# ─────────────────────────────────────────────────────────────────────────────
# DOCKER CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────
# Maximum time to wait for Docker Desktop to start (seconds)
# Some machines need 3+ minutes after sleep/wake
# Can be overridden via environment variable: DOCKER_START_TIMEOUT
DOCKER_START_TIMEOUT = int(os.getenv("DOCKER_START_TIMEOUT", "180"))  # Default 3 minutes

# Docker check timeout (prevents UI freeze if daemon not responding)
DOCKER_CHECK_TIMEOUT = 5  # seconds

# Restart Down Only: faster classification and reboot (override via env if needed)
RESTART_DOWN_SCAN_WORKERS = int(os.getenv("RESTART_DOWN_SCAN_WORKERS", "12"))
RESTART_DOWN_REBOOT_WORKERS = int(os.getenv("RESTART_DOWN_REBOOT_WORKERS", "2"))
RESTART_DOWN_HEALTH_TIMEOUT = float(os.getenv("RESTART_DOWN_HEALTH_TIMEOUT", "2"))
RESTART_DOWN_HEALTH_RETRIES = int(os.getenv("RESTART_DOWN_HEALTH_RETRIES", "1"))
REBOOT_QUICK_PORT_WAIT_SEC = float(os.getenv("REBOOT_QUICK_PORT_WAIT_SEC", "25"))
REBOOT_QUICK_POLL_INTERVAL_SEC = float(os.getenv("REBOOT_QUICK_POLL_INTERVAL_SEC", "0.5"))

# Metrics compute API guardrails
MAX_METRICS_IDS_PER_REQUEST = int(os.getenv("MAX_METRICS_IDS_PER_REQUEST", "50"))
METRICS_CONCURRENCY_LIMIT = int(os.getenv("METRICS_CONCURRENCY_LIMIT", "2"))
MAX_METRICS_JOBS = int(os.getenv("MAX_METRICS_JOBS", "2"))
_metrics_semaphore = threading.Semaphore(METRICS_CONCURRENCY_LIMIT)
_metrics_jobs_semaphore = threading.Semaphore(MAX_METRICS_JOBS)

# Metrics cache (in-memory + optional file)
try:
    from metrics_cache import (  # noqa: E402
        scan_fingerprint,
        get as cache_get,
        set_ as cache_set,
        load_from_file as cache_load_from_file,
        METRICS_CACHE_TTL_SECONDS,
        clear_memory as cache_clear_memory,
    )
    _cache_load_from_file = cache_load_from_file
except ImportError:
    scan_fingerprint = None  # type: ignore
    cache_get = None  # type: ignore
    cache_set = None  # type: ignore
    _cache_load_from_file = None  # type: ignore
    METRICS_CACHE_TTL_SECONDS = 6 * 3600
    cache_clear_memory = None  # type: ignore

# Load file cache on startup
if _cache_load_from_file:
    try:
        n = _cache_load_from_file()
        if n:
            logging.info("Loaded %d metrics cache entries from file", n)
    except Exception:  # noqa: BLE001
        pass

# Metrics scan config (loaded at startup)
try:
    from metrics_scan_config import load_config as _load_metrics_config
    _METRICS_SCAN_CONFIG = _load_metrics_config()
except ImportError:
    try:
        from summary.scan_metrics import DEFAULT_IGNORE_DIRS, DEFAULT_EXCLUDED_PATTERNS, DEFAULT_MAX_FILE_BYTES
        _METRICS_SCAN_CONFIG = {
            "excluded_dirs": DEFAULT_IGNORE_DIRS,
            "excluded_globs": tuple(DEFAULT_EXCLUDED_PATTERNS),
            "max_file_bytes": DEFAULT_MAX_FILE_BYTES,
        }
    except ImportError:
        _METRICS_SCAN_CONFIG = {
            "excluded_dirs": frozenset({"scripts", "node_modules", ".git", "venv", "__pycache__"}),
            "excluded_globs": ("*.min.js", "*.map", "package-lock.json"),
            "max_file_bytes": 5 * 1024 * 1024,
        }

_METRICS_SCAN_INCLUDE_LOCKFILES = False

# Metrics jobs: in-memory store, dedupe by (metric, ids, force_refresh, include_scripts)
_metrics_jobs: Dict[str, Dict[str, Any]] = {}
_metrics_jobs_lock = threading.RLock()
_metrics_job_counter = 0
_metrics_dedupe_index: Dict[tuple, str] = {}  # dedupe_key -> job_id


def clear_metrics_jobs() -> None:
    """Clear job store and dedupe index (for tests)."""
    with _metrics_jobs_lock:
        _metrics_jobs.clear()
        _metrics_dedupe_index.clear()


# Admin gating: X-Admin-Key header must match METRICS_ADMIN_KEY env
METRICS_ADMIN_KEY = os.getenv("METRICS_ADMIN_KEY", "")


def _is_metrics_admin() -> bool:
    """True if request has valid admin key (header or session cookie)."""
    if not request:
        return False
    key = request.headers.get("X-Admin-Key", "")
    if bool(METRICS_ADMIN_KEY) and key == METRICS_ADMIN_KEY:
        return True
    return bool(session.get("metrics_admin"))


def _wait_for_local_port(port: Optional[int], max_wait: float, interval: float = 0.5) -> bool:
    """Poll until something listens on 127.0.0.1:port (or timeout)."""
    if not port:
        return False
    if not UTILS_AVAILABLE:
        time.sleep(min(max_wait, 3.0))
        return False
    deadline = time.time() + max_wait
    while time.time() < deadline:
        if is_port_listening("127.0.0.1", port, timeout=0.6):
            return True
        time.sleep(interval)
    return False


def _wait_for_local_ports(ports: List[int], max_wait: float, interval: float = 0.5) -> bool:
    """
    Poll until EVERY port in *ports* is listening (or timeout).

    Glenn's Vite frontend routinely binds well after its backend, so waiting on
    the primary port alone would declare the stack ready while it was still half up.
    """
    if not ports:
        return False
    deadline = time.time() + max_wait
    remaining = list(ports)
    while time.time() < deadline:
        remaining = [p for p in remaining if not _port_is_listening(p)]
        if not remaining:
            return True
        time.sleep(interval)
    return False


def _is_port_available(host: str, port: int) -> bool:
    """Fallback function to check if a port is available."""
    try:
        with socket.create_connection((host, port), timeout=1):
            return False  # Port is in use
    except (socket.error, ConnectionRefusedError):
        return True  # Port is available

# Import shared utilities from Manager and kl-summary package
_projects_root = Path(__file__).parent.parent
sys.path.insert(0, str(_projects_root / "Manager"))
try:
    from summary.scan_metrics import scan_directory  # noqa: E402
except ImportError:
    scan_directory = None  # type: ignore

try:
    from service_launcher_utils import (  # type: ignore
        kill_process_by_port_robust,
        launch_bat_file,
        is_port_listening,
        get_pid_by_port
    )
    UTILS_AVAILABLE = True
except ImportError:
    UTILS_AVAILABLE = False
    logging.warning("Could not import service_launcher_utils - Kill/Launch functionality may be limited")

app = Flask(__name__, template_folder=os.path.join(os.path.dirname(__file__), 'templates'))
app.secret_key = os.getenv("FLASK_SECRET_KEY", os.getenv("METRICS_ADMIN_KEY", "dev-secret-change-me"))

# Debug page auth: username/password (override via DEBUG_USER / DEBUG_PASSWORD in .env)
DEBUG_USER = os.getenv("DEBUG_USER", "kkk")
DEBUG_PASSWORD = os.getenv("DEBUG_PASSWORD", "kk")


def _check_debug_auth() -> bool:
    """Return True if request has valid Basic Auth for the debug dashboard."""
    auth = request.headers.get("Authorization")
    if not auth or not auth.startswith("Basic "):
        return False
    try:
        raw = base64.b64decode(auth[6:].strip()).decode("utf-8")
        u, _, p = raw.partition(":")
        return u == DEBUG_USER and p == DEBUG_PASSWORD
    except Exception:
        return False


@app.before_request
def require_debug_auth():
    """Require HTTP Basic Auth (username kkk / password kk by default) for all routes."""
    if _check_debug_auth():
        return None
    return Response(
        "Authentication required",
        status=401,
        headers={"WWW-Authenticate": "Basic realm=\"Debug Dashboard\""},
    )


# Limit request body size to prevent MemoryError (default is 10MB, reduce to 1MB)
app.config['MAX_CONTENT_LENGTH'] = 1 * 1024 * 1024  # 1 MB

# Create logs directory if it doesn't exist
logs_dir = os.path.join(os.path.dirname(__file__), "logs")
try:
    os.makedirs(logs_dir, exist_ok=True)
    # Test if directory is writable
    test_file = os.path.join(logs_dir, "test_write.tmp")
    with open(test_file, 'w') as f:
        f.write("test")
    os.remove(test_file)
    
    # If we got here, directory is writable - set up file logging
    logging.basicConfig(
        filename=os.path.join(logs_dir, "web_app.log"),
        level=logging.DEBUG,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
except (PermissionError, OSError) as e:
    # Fall back to console-only logging if we can't write to the logs directory
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler()]
    )
    logging.warning(f"Could not set up file logging in {logs_dir}: {e}. Using console logging only.")

# -------------------------------------------------------------------
# Websites to monitor
# -------------------------------------------------------------------
BASE_DIR = r"C:\Coding Projects"
PIDS_DIR = os.path.join(os.path.dirname(__file__), "pids")

# Create pids directory if it doesn't exist
os.makedirs(PIDS_DIR, exist_ok=True)

# Map service names to their folder paths (full path for reference, display will be shortened)
SERVICE_FOLDERS = {
    "Homepage": BASE_DIR + r"\HomePage",
    "Filtered Articles": BASE_DIR + r"\TWIFO_Sharing",
    "TKP Tearsheet": BASE_DIR + r"\Tearsheet Generator",
    "TCP Tearsheet": BASE_DIR + r"\Tearsheet Generator",
    "Y&Q Tearsheet": BASE_DIR + r"\Tearsheet Generator",
    "AGM Tearsheet": BASE_DIR + r"\Tearsheet Generator\Momentum Pacer",
    "TGM Tearsheet": BASE_DIR + r"\Tearsheet Generator",
    "Compare Tearsheets": BASE_DIR + r"\Tearsheet Generator",
    "Gold Maker": BASE_DIR + r"\Tearsheet Generator",
    # "Price Dashboard": BASE_DIR + r"\Price Dashboard",
    "QuantLab Monitor": BASE_DIR + r"\QuantLab",
    "Sector RRG": BASE_DIR + r"\Sector",
    "ES Options": BASE_DIR + r"\ES Historical Data",
    "ES Historical Data": BASE_DIR + r"\ES Historical Data",
    "Almanac": BASE_DIR + r"\Almanac Futures",
    "Strategy Optimizer": BASE_DIR + r"\StrategyOptimizer",
    "Sector Ratio": BASE_DIR + r"\GSR",
    "AGM Allocation": BASE_DIR + r"\AGM_Allocation",
    "AGM CO": BASE_DIR + r"\AGM CO",
    "Agent Control Center": BASE_DIR + r"\Agent Control Center",
    "VizLab": BASE_DIR + r"\VizLab",
    "CTA Outreach": BASE_DIR + r"\CTA",
    "CTA Outreach Backend": BASE_DIR + r"\CTA",
    "BTC Cycle Analysis": BASE_DIR + r"\BTCAnalysis",
    "BTC Macro Classes": BASE_DIR + r"\BTCClasses",
    "SR3 CVOL Monitor": BASE_DIR + r"\sr3_claude",
    "SR3 Dashboard": BASE_DIR + r"\CME-CVOL-IV-Rank-Monitor",
    # Canonical checkout, NOT a scratch worktree: startup must never depend on
    # .worktrees/, which is transient developer state that can vanish at any time.
    "Glenn Uploader": BASE_DIR + r"\Tearsheet Generator\uploader",
}

# Explicit docker-compose.yml paths (absolute) for Docker dashboard services (none currently)
DOCKER_COMPOSE_FILES: Dict[str, str] = {}

# Map service names to their .bat files for starting services
SERVICE_BAT_FILES = {
    "Homepage": BASE_DIR + r"\HomePage\reboot_homepage.bat",
    "Filtered Articles": BASE_DIR + r"\TWIFO_Sharing\reboot_twifo.bat",
    "TKP Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_tkp_ts.bat",
    "TCP Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_tcp_ts.bat",
    "Y&Q Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_yq_ts.bat",
    "AGM Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_mp_ts.bat",
    "TGM Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_gold_maker.bat",  # Same as Gold Maker
    "Compare Tearsheets": BASE_DIR + r"\Tearsheet Generator\run_tsgen.bat",  # TS Generator
    "Gold Maker": BASE_DIR + r"\Tearsheet Generator\reboot_gold_maker.bat",
    # "Price Dashboard": BASE_DIR + r"\Price Dashboard\reboot_dashboard.bat",
    "QuantLab Monitor": BASE_DIR + r"\QuantLab\reboot_dashboard.bat",
    "Sector RRG": BASE_DIR + r"\Sector\reboot_app_rrg.bat",
    "ES Options": BASE_DIR + r"\ES Historical Data\reboot_es_historical_data.bat",
    "ES Historical Data": BASE_DIR + r"\ES Historical Data\reboot_es_historical_data.bat",
    "Almanac": BASE_DIR + r"\Almanac Futures\reboot_almanac.bat",
    "Strategy Optimizer": BASE_DIR + r"\StrategyOptimizer\reboot_strategy_optimizer.bat",
    "Sector Ratio": BASE_DIR + r"\GSR\reboot_gsr.bat",
    "AGM Allocation": BASE_DIR + r"\AGM_Allocation\reboot_agm_allocation.bat",
    "AGM CO": BASE_DIR + r"\AGM CO\reboot_agm_co.bat",
    "Agent Control Center": BASE_DIR + r"\Agent Control Center\start_server.bat",
    "VizLab": BASE_DIR + r"\VizLab\reboot_vizlab.bat",
    "CTA Outreach": BASE_DIR + r"\CTA\reboot_cta.bat",
    "CTA Outreach Backend": BASE_DIR + r"\CTA\backend\start_backend.bat",
    "BTC Cycle Analysis": BASE_DIR + r"\BTCAnalysis\start_btc_analysis.bat",
    "BTC Macro Classes": BASE_DIR + r"\BTCClasses\start_btc_classes.bat",
    "SR3 CVOL Monitor": BASE_DIR + r"\sr3_claude\start_sr3_claude.bat",
    "SR3 Dashboard": BASE_DIR + r"\CME-CVOL-IV-Rank-Monitor\start_sr3_dashboard.bat",
    # Glenn had a card but no launcher, so its Start/Reboot buttons 404'd and the
    # startup system had no way to bring it up. This is the missing wiring.
    "Glenn Uploader": BASE_DIR + r"\Tearsheet Generator\reboot_glenn_uploader.bat",
}

# Map service names to their ports for killing processes
SERVICE_PORTS = {
    "Homepage": 8005,
    "Filtered Articles": 8401,
    "TKP Tearsheet": 8301,
    "TCP Tearsheet": 8302,
    "Y&Q Tearsheet": 8303,
    "AGM Tearsheet": 8304,
    "TGM Tearsheet": 8075,
    "Compare Tearsheets": 8077,
    "Gold Maker": 8075,
    # "Price Dashboard": 8002,
    "QuantLab Monitor": 8103,
    "Sector RRG": 8003,
    "ES Options": 8081,
    "ES Historical Data": 8081,
    "Almanac": 8105,
    "Strategy Optimizer": 8004,
    "Sector Ratio": 8104,
    "AGM Allocation": 8511,
    "AGM CO": 8512,
    "Agent Control Center": 8601,
    "VizLab": 8110,
    "CTA Outreach": 8901,
    "CTA Outreach Backend": 8902,
    "BTC Cycle Analysis": 8801,
    "BTC Macro Classes": 8802,
    "SR3 CVOL Monitor": 8701,
    "SR3 Dashboard": 8702,
    "Glenn Uploader": 5173,
}

# Route-level tearsheet cards share process control with their parent tearsheet service.
_SERVICE_CONTROL_ALIASES: Dict[str, str] = {
    "TKP Client": "TKP Tearsheet",
    "TKP Admin": "TKP Tearsheet",
    "TCP Client": "TCP Tearsheet",
    "TCP Admin": "TCP Tearsheet",
    "Y&Q Client": "Y&Q Tearsheet",
    "AGM Client": "AGM Tearsheet",
    "AGM Admin": "AGM Tearsheet",
    "AGM Portal": "AGM Tearsheet",
}
for _alias, _source in _SERVICE_CONTROL_ALIASES.items():
    if _source in SERVICE_FOLDERS:
        SERVICE_FOLDERS[_alias] = SERVICE_FOLDERS[_source]
    if _source in SERVICE_BAT_FILES:
        SERVICE_BAT_FILES[_alias] = SERVICE_BAT_FILES[_source]
    if _source in SERVICE_PORTS:
        SERVICE_PORTS[_alias] = SERVICE_PORTS[_source]


# ─────────────────────────────────────────────────────────────────────────────
# Startup contract (source of truth: Manager/service_config.py)
# ─────────────────────────────────────────────────────────────────────────────
# Ports and launcher paths are DECLARED in Manager/service_config.py and exported
# to Manager/startup_contract.json by Manager/generate_startup_contract.py.
#
# Reading that contract here is what stops the dashboard and the startup system
# drifting apart: Glenn Uploader was a card on this dashboard for weeks while
# being absent from startup entirely, because the two sides kept separate lists.
#
# It is a static data file. Loading it never launches anything and never requires
# the Manager launcher to be running; if it is missing or unreadable we fall back
# to the literals below and log a warning. tests/test_startup_contract.py fails if
# the fallbacks and the contract ever disagree.
STARTUP_CONTRACT_PATH = Path(
    os.getenv(
        "MANAGER_STARTUP_CONTRACT",
        str(_projects_root / "Manager" / "startup_contract.json"),
    )
)

# Services whose health depends on MORE THAN ONE port. Anything absent from here
# is a single-port service and keeps its existing binary Online/Offline behaviour.
SERVICE_HEALTH_PORTS: Dict[str, List[int]] = {
    "Glenn Uploader": [8091, 5173],  # FastAPI backend + Vite frontend
}

# Health states. "Partial" is the new one: a multi-process service with some, but
# not all, of its ports listening. It must never be reported as Online.
HEALTH_ONLINE = "Online"
HEALTH_PARTIAL = "Partial"
HEALTH_OFFLINE = "Offline"


def _load_startup_contract(path: Path = STARTUP_CONTRACT_PATH) -> Dict[str, Any]:
    """Read the Manager startup contract. Never raises - the dashboard must boot."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        logging.warning(
            f"Startup contract unavailable ({path}): {exc}. "
            f"Falling back to dashboard-local port definitions."
        )
        return {}


def _apply_startup_contract(contract: Dict[str, Any]) -> None:
    """Adopt multi-port health definitions declared by the Manager."""
    for name, entry in (contract.get("services") or {}).items():
        ports = [int(p) for p in (entry.get("health_ports") or [])]
        if len(ports) > 1:
            SERVICE_HEALTH_PORTS[name] = ports


STARTUP_CONTRACT: Dict[str, Any] = _load_startup_contract()
_apply_startup_contract(STARTUP_CONTRACT)


def _port_is_listening(port: int) -> bool:
    """Single place to probe a local port, with or without the shared utils."""
    if UTILS_AVAILABLE:
        return bool(is_port_listening("127.0.0.1", port, timeout=1.0))
    return not _is_port_available("127.0.0.1", port)


def classify_port_health(port_status: Dict[int, bool]) -> str:
    """
    Map {port: is_listening} onto Online / Partial / Offline.

    Mirrors service_config.classify_port_health in the Manager; the two are kept
    in step by tests/test_startup_contract.py.
    """
    states = list(port_status.values())
    if not states:
        return HEALTH_OFFLINE
    if all(states):
        return HEALTH_ONLINE
    if any(states):
        return HEALTH_PARTIAL
    return HEALTH_OFFLINE


def service_health_ports(service_name: str) -> List[int]:
    """Every port that must be listening for *service_name* to be fully healthy."""
    ports = SERVICE_HEALTH_PORTS.get(service_name)
    if ports:
        return list(ports)
    port = SERVICE_PORTS.get(service_name)
    return [port] if port else []


def check_multi_port_health(service_name: str) -> Tuple[str, str]:
    """
    Health for a service made of several processes (Glenn = backend + frontend).

    Probes every required port and reports Online / Partial / Offline. This is a
    read-only probe: it never kills the surviving half of a partial stack.
    """
    ports = service_health_ports(service_name)
    status = {port: _port_is_listening(port) for port in ports}
    state = classify_port_health(status)

    up = [str(p) for p, ok in status.items() if ok]
    down = [str(p) for p, ok in status.items() if not ok]

    if state == HEALTH_ONLINE:
        reason = f"ports {', '.join(up)} listening"
    elif state == HEALTH_PARTIAL:
        reason = f"PARTIAL - up: {', '.join(up)} / DOWN: {', '.join(down)}"
    else:
        reason = f"ports {', '.join(down)} not listening"
    return state, reason


def is_multi_port_service(service_name: str) -> bool:
    return len(service_health_ports(service_name)) > 1


def _service_control_name(site_name: str) -> str:
    """Resolve display card name to underlying process-control service name."""
    return _SERVICE_CONTROL_ALIASES.get(site_name, site_name)


def _count_project_stats(folder_path: str) -> Tuple[int, int]:
    """
    Return (file_count, loc_total) for project at folder_path.
    Thin wrapper over summary.scan_metrics.scan_directory.
    Excludes binary, huge, minified, deps; uses realpath de-dupe. Returns (0, 0) on error.
    """
    if not scan_directory:
        return 0, 0
    t0 = time.perf_counter()
    cfg = _METRICS_SCAN_CONFIG
    result = scan_directory(
        folder_path,
        max_file_bytes=cfg["max_file_bytes"],
        ignore_dirs=cfg["excluded_dirs"],
        excluded_patterns=cfg["excluded_globs"],
        include_lockfiles=False,
        include_top_contributors=bool(os.getenv("DEBUG_LOC_DIAG", "").lower() in ("1", "true", "yes")),
    )
    if os.getenv("DEBUG_LOC_DIAG", "").lower() in ("1", "true", "yes") and folder_path:
        elapsed = time.perf_counter() - t0
        rel = os.path.relpath(folder_path, BASE_DIR) if folder_path.startswith(BASE_DIR) else folder_path
        excl = result.excluded_totals
        logging.info(
            "[LOC_DIAG] scan_root=%s | elapsed_sec=%.3f | files=%d | loc_total=%d | "
            "excluded: binary=%d large=%d pattern=%d ext=%d deduped=%d",
            rel, elapsed, result.file_count, result.loc_total,
            excl["binary"], excl["too_large"], excl["pattern"], excl["extension"], excl["deduped_symlinks"],
        )
        for i, (p, loc_t, _) in enumerate(result.top_contributors[:30], 1):
            logging.info("[LOC_DIAG]   top%d: %d LOC  %s", i, loc_t, p)
    return result.file_count, result.loc_total


def _slug(name: str) -> str:
    """Stable slug for site key: lowercase, non-alphanumeric to hyphen."""
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "site"


def _ensure_site_keys(sites_list: List[Dict[str, Any]]) -> None:
    """Mutate each site to add unique site_key (slug of name; disambiguate if needed)."""
    used: Dict[str, bool] = {}
    for site in sites_list:
        base = _slug(site["name"])
        key = base
        c = 1
        while key in used:
            key = f"{base}-{c}"
            c += 1
        used[key] = True
        site["site_key"] = key


# Dashboard layout groups (two top-level sections in the UI).
DASHBOARD_GROUP_TEARSHEETS = "Tearsheets"
DASHBOARD_GROUP_OTHER = "Other Websites"

# Primary tearsheet route cards (shown first under the Tearsheets group).
_PRIMARY_TEARSHEET_SITES: List[Dict[str, Any]] = [
    {
        "name": "TKP Client",
        "url": "https://tkp-ts.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8301/",
        "description": "TKP client tearsheet",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "TKP Admin",
        "url": "https://tkp-admin.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8301/admin",
        "description": "TKP admin portal",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "TCP Client",
        "url": "https://tcp-ts.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8302/",
        "description": "TCP client tearsheet",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "TCP Admin",
        "url": "https://tcp-admin.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8302/admin",
        "description": "TCP admin portal",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "AGM Client",
        "url": "https://agm-ts.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8304/",
        "description": "AGM client tearsheet",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "AGM Admin",
        "url": "https://agm-admin.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8304/admin",
        "description": "AGM admin portal",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "AGM Portal",
        "url": "https://agm-portal.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8304/admin",
        "description": "AGM participating-accounts portal (currently lands at /admin)",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "Y&Q Client",
        "url": "https://yq-ts.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:8303/",
        "description": "Y&Q client tearsheet",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
    {
        "name": "Glenn Uploader",
        "url": "https://uploader.hcresearch.ltd",
        "localhost_url": "http://127.0.0.1:5173/",
        "description": "Glenn Daily Uploader (Vite UI on 5173; FastAPI backend on 8091 - both required)",
        "category": DASHBOARD_GROUP_TEARSHEETS,
        "dashboard_group": DASHBOARD_GROUP_TEARSHEETS,
    },
]

# Remaining services (alphabetical); legacy single-route tearsheet entries removed.
_OTHER_SITES: List[Dict[str, Any]] = [
    {"name": "AGM Allocation",              "url": "https://agm1.hcresearch.ltd/", "localhost_url": "http://127.0.0.1:8511", "description": "Algominds (AGM) — allocation Excel + email generator (Flask, port 8511)"},
    {"name": "AGM CO",                      "url": "https://agmco.hcresearch.ltd/", "localhost_url": "http://127.0.0.1:8512/health", "description": "Algominds Client Onboarding tracker (port 8512, Basic Auth; health: /health; public: agmco.hcresearch.ltd)"},
    {"name": "Agent Control Center",        "url": "https://agents.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8601", "description": "AI agent management and control interface"},
    {"name": "Almanac",                     "url": "https://almanac.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8105", "description": "Trading almanac with historical market patterns"},
    {"name": "BTC Cycle Analysis",          "url": "https://btc.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8801", "description": "BTC cycle sector RS analysis with statistical rigor"},
    {"name": "BTC Macro Classes",           "url": "https://btcc.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8802", "description": "BTC vs macro asset classes RRG rotation analysis"},
    {"name": "Compare Tearsheets",          "url": "https://compare-ts.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8077", "description": "Compare multiple tearsheets side by side"},
    {"name": "CTA Outreach",                "url": "https://ctaout.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8901", "description": "CTA lead management with drag-and-drop workflow board"},
    {"name": "CTA Outreach Backend",        "url": "https://ctabackend.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8902", "description": "CTA Outreach FastAPI backend service"},
    {"name": "ES Options",                  "url": "https://options.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8081", "description": "ES options data and analysis dashboard"},
    {"name": "Filtered Articles",           "url": "https://articles.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8401", "description": "Article sharing and filtering system"},
    {"name": "Gold Maker",                  "url": "https://tgm-ts.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8075", "description": "Gold Maker tearsheet tool"},
    {"name": "Homepage",                    "url": "https://home.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8005", "description": "Main homepage dashboard with service links"},
    # {"name": "Price Dashboard",             "url": "https://p.fast-ticker.com", "localhost_url": "http://127.0.0.1:8002", "description": "Real-time price dashboard with market data visualization"},
    {"name": "QuantLab Monitor",            "url": "https://quantlab.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8103", "description": "QuantLab monitoring dashboard for trading strategies"},
    {"name": "Sector RRG",                  "url": "https://sector.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8003", "description": "Sector relative strength and rotation analysis"},
    {"name": "Sector Ratio",                "url": "https://secratio.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8104", "description": "Sector ratio service for market data processing"},
    {"name": "SR3 CVOL Monitor",            "url": "https://sr3-v1.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8701", "description": "CME SR3 SOFR implied volatility IV Rank dashboard with cross-asset CVOL comparison"},
    {"name": "SR3 Dashboard",               "url": "https://sr3-v2.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8702", "description": "SR3 rates volatility dashboard"},
    {"name": "Strategy Optimizer",          "url": "https://optimizer.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8004", "description": "Strategy optimization and backtesting tool"},
    {"name": "TGM Tearsheet",               "url": "https://tgm-ts.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8075", "description": "TGM trading tearsheet generator and viewer"},
    {"name": "VizLab",                      "url": "https://vizlab.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8110", "description": "3D quantitative data visualization platform"},
]

sites = _PRIMARY_TEARSHEET_SITES + sorted(_OTHER_SITES, key=lambda s: s["name"])
_ensure_site_keys(sites)
site_by_key: Dict[str, Dict[str, Any]] = {s["site_key"]: s for s in sites}


# Cards that intentionally have NO startup launcher. Empty today. Anything else
# missing a launcher is a bug of the exact kind this work exists to fix: a website
# visible on the dashboard that nothing in the startup system will ever start.
CARDS_WITHOUT_STARTUP: set = set()


def validate_card_startup_coverage(
    cards: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    """
    Every dashboard card must resolve to a startup decision.

    A card either maps to a launcher (directly or through the route-level alias
    table) or is explicitly listed in CARDS_WITHOUT_STARTUP. Anything else is
    reported here, so a new card cannot silently ship with no way to start it.
    """
    errors: List[str] = []
    for site in (sites if cards is None else cards):
        name = site.get("name")
        if not name or name in CARDS_WITHOUT_STARTUP:
            continue
        service_name = _service_control_name(name)
        if not SERVICE_BAT_FILES.get(service_name):
            errors.append(
                f"{name}: no startup launcher configured (resolves to service "
                f"'{service_name}'). Add it to Manager/service_config.py, or list it "
                f"in CARDS_WITHOUT_STARTUP if it is deliberately manual."
            )
    return errors


for _coverage_error in validate_card_startup_coverage():
    logging.warning(f"[STARTUP COVERAGE] {_coverage_error}")


def _assert_primary_tearsheet_site_keys() -> None:
    """Runtime assert: primary route-level tearsheet cards are registered."""
    expected = (
        "tkp-client",
        "tkp-admin",
        "tcp-client",
        "tcp-admin",
        "agm-client",
        "agm-admin",
        "agm-portal",
        "y-q-client",
        "glenn-uploader",
    )
    missing = [k for k in expected if k not in site_by_key]
    if missing:
        raise AssertionError(f"Missing primary tearsheet site_key(s): {', '.join(missing)}")


_assert_primary_tearsheet_site_keys()


# Display-only dashboard categories (sorting / labels only; no effect on ports or health).
_DASHBOARD_CATEGORY_BY_NAME: Dict[str, str] = {
    "Homepage": "Platform",
    "QuantLab Monitor": "Trading dashboards",
    "Sector RRG": "Trading dashboards",
    "Sector Ratio": "Trading dashboards",
    "Strategy Optimizer": "Trading dashboards",
    "Almanac": "Trading dashboards",
    "VizLab": "Trading dashboards",
    "ES Options": "Market data",
    "Compare Tearsheets": "Tearsheets",
    "AGM Tearsheet": "Tearsheets",
    "TGM Tearsheet": "Tearsheets",
    "TCP Tearsheet": "Tearsheets",
    "TKP Tearsheet": "Tearsheets",
    "Y&Q Tearsheet": "Tearsheets",
    "TKP Client": "Tearsheets",
    "TKP Admin": "Tearsheets",
    "TCP Client": "Tearsheets",
    "TCP Admin": "Tearsheets",
    "AGM Client": "Tearsheets",
    "AGM Admin": "Tearsheets",
    "AGM Portal": "Tearsheets",
    "Y&Q Client": "Tearsheets",
    "Glenn Uploader": "Tearsheets",
    "Filtered Articles": "Content",
    "AGM Allocation": "AGM",
    "AGM CO": "AGM",
    "Agent Control Center": "AI agents",
    "SR3 CVOL Monitor": "SR3",
    "SR3 Dashboard": "SR3",
    "BTC Cycle Analysis": "BTC",
    "BTC Macro Classes": "BTC",
    "CTA Outreach": "CTA",
    "CTA Outreach Backend": "CTA",
}


def _dashboard_display_category(site: Dict[str, Any]) -> str:
    explicit = site.get("category")
    if explicit:
        return str(explicit)
    return _DASHBOARD_CATEGORY_BY_NAME.get(site.get("name", ""), "Other")


def _dashboard_localhost_display_port(localhost_url: str) -> str:
    """Port extracted from localhost_url for dashboard display only."""
    if not (localhost_url or "").strip():
        return "—"
    try:
        port = urlparse(localhost_url.strip()).port
        return str(port) if port else "—"
    except Exception:
        return "—"


def check_service_health(service_name: str, url: str, timeout: float = 5.0, retries: int = 3) -> Tuple[str, str]:
    """
    Robust health check for a service.
    
    Uses HTTP-only approach with exponential backoff for reliability.
    HTTP check is the most accurate indicator because it verifies exactly
    what the browser sees - if HTTP works, the service is Online.
    
    Returns:
        Tuple of (status: "Online"/"Offline", reason: str)
    """
    effective_timeout = timeout
    effective_retries = retries

    # Use HTTP health check with exponential backoff
    status, reason = check_status_with_backoff(
        url=url,
        timeout=effective_timeout,
        max_retries=effective_retries,
        service_name=service_name
    )
    
    return (status, reason)


def check_status_with_backoff(
    url: str,
    timeout: float = 5.0,
    max_retries: int = 3,
    service_name: str = ""
) -> Tuple[str, str]:
    """
    HTTP health check with exponential backoff.
    
    Backoff pattern: 1s, 2s, 4s, 8s... (capped at 10s)
    
    Returns:
        Tuple of (status: "Online"/"Offline", reason: str)
    """
    last_error = ""
    
    for attempt in range(max_retries):
        try:
            # Exponential backoff: 1, 2, 4, 8... seconds (max 10)
            if attempt > 0:
                backoff = min(2 ** attempt, 10)
                logging.debug(f"[{service_name}] Retry {attempt}/{max_retries}, waiting {backoff}s...")
                time.sleep(backoff)
            
            # Make HTTP request
            r = requests.get(
                url,
                timeout=timeout,
                allow_redirects=True,
                stream=True  # Don't download body
            )
            r.close()
            
            if r.status_code < 400:
                logging.info(f"[{service_name}] Health check PASSED: {url} -> {r.status_code}")
                return ("Online", f"HTTP {r.status_code} OK")
            else:
                last_error = f"HTTP {r.status_code}"
                logging.debug(f"[{service_name}] HTTP error: {r.status_code}")
                
        except requests.exceptions.Timeout:
            last_error = f"Timeout after {timeout}s"
            logging.debug(f"[{service_name}] Attempt {attempt+1}: timeout")
            
        except requests.exceptions.ConnectionError as e:
            # Connection refused - service not listening
            last_error = "Connection refused"
            logging.debug(f"[{service_name}] Attempt {attempt+1}: connection refused")
            
        except Exception as e:
            last_error = str(e)[:100]
            logging.warning(f"[{service_name}] Attempt {attempt+1}: {e}")
    
    logging.info(f"[{service_name}] Health check FAILED after {max_retries} attempts: {last_error}")
    return ("Offline", f"HTTP check failed: {last_error}")


def check_status(url: str, timeout: float = 5.0, retries: int = 2) -> str:
    """
    Simple HTTP status check (legacy function for backward compatibility).
    
    For robust health checks with backoff, use check_status_with_backoff() instead.
    """
    status, _ = check_status_with_backoff(url, timeout, retries, service_name="")
    return status


def get_service_key(service_name: str) -> str:
    """
    Convert service name to a stable key for PID file naming.
    
    Examples:
        "Agent Control Center" -> "agent_control_center"
        "Price Dashboard" -> "price_dashboard"
    """
    return service_name.lower().replace(" ", "_").replace("-", "_")


def save_pid(service_name: str, pid: int) -> bool:
    """
    Save a service's PID to a file for tracking.
    
    Args:
        service_name: Name of the service
        pid: Process ID to save
        
    Returns:
        True if saved successfully, False otherwise
    """
    try:
        service_key = get_service_key(service_name)
        pid_file = os.path.join(PIDS_DIR, f"{service_key}.pid")
        
        with open(pid_file, 'w') as f:
            f.write(str(pid))
        
        logging.info(f"Saved PID {pid} for {service_name} to {pid_file}")
        return True
    except Exception as e:
        logging.error(f"Failed to save PID for {service_name}: {e}")
        return False


def load_pid(service_name: str) -> Optional[int]:
    """
    Load a service's PID from file.
    
    Args:
        service_name: Name of the service
        
    Returns:
        PID if found, None otherwise
    """
    try:
        service_key = get_service_key(service_name)
        pid_file = os.path.join(PIDS_DIR, f"{service_key}.pid")
        
        if not os.path.exists(pid_file):
            return None
        
        with open(pid_file, 'r') as f:
            pid_str = f.read().strip()
            if pid_str.isdigit():
                pid = int(pid_str)
                logging.debug(f"Loaded PID {pid} for {service_name}")
                return pid
        
        return None
    except Exception as e:
        logging.error(f"Failed to load PID for {service_name}: {e}")
        return None


def delete_pid(service_name: str) -> bool:
    """
    Delete a service's PID file.
    
    Args:
        service_name: Name of the service
        
    Returns:
        True if deleted successfully, False otherwise
    """
    try:
        service_key = get_service_key(service_name)
        pid_file = os.path.join(PIDS_DIR, f"{service_key}.pid")
        
        if os.path.exists(pid_file):
            os.remove(pid_file)
            logging.info(f"Deleted PID file for {service_name}")
            return True
        return False
    except Exception as e:
        logging.error(f"Failed to delete PID file for {service_name}: {e}")
        return False


def get_folder_display(full_path: str) -> str:
    r"""Convert full path to display format: 'Coding Projects\Folder Name'"""
    if not full_path:
        return ""
    # Extract everything after "Coding Projects"
    if "Coding Projects" in full_path:
        parts = full_path.split("Coding Projects", 1)
        if len(parts) > 1:
            # Remove leading backslash and return
            return "Coding Projects" + parts[1].replace("\\", "\\")
    return full_path


def check_docker_running() -> Tuple[bool, str]:
    """
    Check if Docker Desktop is running and Docker daemon is available.
    
    Uses docker info with a short timeout to avoid UI freezing if daemon
    is not responding (e.g., WSL backend initializing).
    
    Returns:
        Tuple of (is_running: bool, message: str)
    """
    try:
        # Use docker info with short timeout to avoid hanging
        # This prevents UI freeze if daemon is not responding yet
        result = subprocess.run(
            ["docker", "info"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=DOCKER_CHECK_TIMEOUT  # Short timeout to prevent hanging
        )
        
        if result.returncode == 0:
            # Docker daemon is available and responding
            # Get version for user-friendly message
            try:
                version_result = subprocess.run(
                    ["docker", "version", "--format", "{{.Server.Version}}"],
                    capture_output=True,
                    text=True,
                    timeout=3
                )
                if version_result.returncode == 0 and version_result.stdout.strip():
                    docker_version = version_result.stdout.strip()
                    return True, f"Docker {docker_version} is running"
            except Exception:
                pass  # Version check failed, but docker info succeeded
            
            return True, "Docker daemon is running"
        else:
            # Check stderr for more details
            error_detail = result.stderr.strip() if result.stderr else "Unknown error"
            if "Cannot connect to the Docker daemon" in error_detail or "error during connect" in error_detail:
                return False, "Docker Desktop is not running"
            return False, f"Docker check failed: {error_detail}"
            
    except FileNotFoundError:
        return False, "Docker command not found. Is Docker Desktop installed?"
    except subprocess.TimeoutExpired:
        # Timeout means daemon is not responding yet (may be starting)
        return False, "Docker daemon not responding (may be starting)"
    except Exception as e:
        return False, f"Docker check error: {str(e)}"


def open_docker_desktop() -> bool:
    """
    Open Docker Desktop application on Windows.
    
    Uses multiple methods in order of reliability:
    1. os.startfile() if executable found (Windows-native, most reliable)
    2. Windows 'start' command with shell=True
    3. Registry lookup
    4. PowerShell Start-Process
    5. docker-desktop:// protocol handler (final fallback, most reliable on Windows 10/11)
    
    Returns:
        True if command was executed successfully, False otherwise
    """
    try:
        # Common Docker Desktop installation paths on Windows
        docker_paths = [
            r"C:\Program Files\Docker\Docker\Docker Desktop.exe",
            os.path.expanduser(r"~\AppData\Local\Docker\Docker Desktop.exe"),
            r"C:\Program Files (x86)\Docker\Docker\Docker Desktop.exe",
        ]
        
        docker_path = None
        for path in docker_paths:
            expanded_path = os.path.expandvars(os.path.expanduser(path))
            if os.path.exists(expanded_path):
                docker_path = expanded_path
                logging.info(f"Found Docker Desktop at: {docker_path}")
                break
        
        # Method 1: Use os.startfile() if we found the executable (most reliable on Windows)
        if docker_path:
            try:
                os.startfile(docker_path)
                logging.info(f"✅ Opened Docker Desktop using os.startfile(): {docker_path}")
                return True
            except Exception as e:
                logging.warning(f"os.startfile() failed: {e}, trying subprocess...")
                try:
                    # Fallback: subprocess with the full path
                    subprocess.Popen([docker_path], shell=False, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
                    logging.info(f"✅ Opened Docker Desktop using subprocess: {docker_path}")
                    return True
                except Exception as e2:
                    logging.warning(f"subprocess.Popen() also failed: {e2}")
        
        # Method 2: Try Windows 'start' command (works even if path not found, uses Windows search)
        try:
            # This command works by name and Windows will search for it
            subprocess.Popen(
                'start "" "Docker Desktop"',
                shell=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
            )
            logging.info("✅ Attempted to start Docker Desktop via 'start' command")
            return True
        except Exception as e:
            logging.warning(f"'start' command failed: {e}")
        
        # Method 3: Try registry lookup for Docker Desktop (Windows-specific)
        if sys.platform == 'win32':
            try:
                import winreg
                registry_paths = [
                    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Docker Desktop.exe"),
                    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\App Paths\Docker Desktop.exe"),
                ]
                
                for hkey, reg_path in registry_paths:
                    try:
                        key = winreg.OpenKey(hkey, reg_path)
                        reg_docker_path = winreg.QueryValue(key, None)
                        winreg.CloseKey(key)
                        if reg_docker_path and os.path.exists(reg_docker_path):
                            os.startfile(reg_docker_path)
                            logging.info(f"✅ Opened Docker Desktop from registry: {reg_docker_path}")
                            return True
                    except (FileNotFoundError, OSError):
                        continue
            except ImportError:
                logging.debug("winreg module not available")
            except Exception as e:
                logging.warning(f"Registry lookup failed: {e}")
        
        # Method 4: Try PowerShell Start-Process
        try:
            ps_command = 'Start-Process "Docker Desktop" -ErrorAction SilentlyContinue'
            result = subprocess.run(
                ["powershell", "-Command", ps_command],
                shell=False,
                timeout=5,
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
            )
            logging.info("✅ Attempted to start Docker Desktop via PowerShell")
            return True
        except Exception as e:
            logging.warning(f"PowerShell method failed: {e}")
        
        # Method 5: Final fallback - Docker Desktop protocol handler (most reliable on Windows 10/11)
        try:
            # Docker registers docker-desktop:// protocol handler
            # This is the most reliable method and works even if paths change
            subprocess.Popen(
                'start docker-desktop://',
                shell=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
            )
            logging.info("✅ Attempted to start Docker Desktop via protocol handler (docker-desktop://)")
            return True
        except Exception as e:
            logging.warning(f"Protocol handler method failed: {e}")
        
        logging.error("❌ All methods to open Docker Desktop failed")
        return False
        
    except Exception as e:
        logging.error(f"Error opening Docker Desktop: {e}", exc_info=True)
        return False


def check_docker_context() -> Tuple[bool, str]:
    """
    Check if Docker context is properly set.
    
    Docker Desktop can be running but wrong context selected, causing
    'Cannot connect to the Docker daemon' errors.
    
    Returns:
        Tuple of (is_valid: bool, message: str)
    """
    try:
        # Check current context
        result = subprocess.run(
            ["docker", "context", "ls"],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode != 0:
            return True, "Context check skipped (docker context command not available)"
        
        output = result.stdout
        # Look for active context (marked with *)
        if "*" in output:
            # Try to use default context if available
            if "default" in output.lower():
                try:
                    # Attempt to switch to default context
                    switch_result = subprocess.run(
                        ["docker", "context", "use", "default"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    if switch_result.returncode == 0:
                        logging.info("✅ Switched Docker context to 'default'")
                        return True, "Docker context set to default"
                except Exception as e:
                    logging.warning(f"Failed to switch Docker context: {e}")
            
            return True, "Docker context is active"
        
        return True, "Docker context check completed"
        
    except Exception as e:
        logging.warning(f"Docker context check failed: {e}")
        return True, "Context check skipped"  # Don't fail if context check fails


def ensure_docker_running(max_wait: Optional[int] = None) -> Tuple[bool, str]:
    """
    Ensure Docker Desktop is running. If not, open it and wait for it to start.
    
    Handles the full lifecycle:
    1. Check if Docker daemon is responding
    2. If not, launch Docker Desktop
    3. Wait for daemon to become available
    4. Verify Docker context is correct
    
    Args:
        max_wait: Maximum seconds to wait for Docker to start.
                 If None, uses DOCKER_START_TIMEOUT constant.
    
    Returns:
        Tuple of (success: bool, message: str)
    """
    if max_wait is None:
        max_wait = DOCKER_START_TIMEOUT
    
    # First check if Docker is already running
    logging.info("🔍 Checking Docker daemon status...")
    is_running, message = check_docker_running()
    if is_running:
        # Verify context is correct
        context_ok, context_msg = check_docker_context()
        if context_ok:
            logging.info(f"✅ {message}")
            return True, message
    
    # Docker is not running - try to open it
    logging.info("📦 Docker Desktop is not running. Attempting to open Docker Desktop...")
    opened = open_docker_desktop()
    
    if not opened:
        error_msg = (
            "Failed to open Docker Desktop automatically. "
            "Please start Docker Desktop manually from the Start Menu or system tray, "
            "wait for it to fully start (whale icon in system tray), then try again."
        )
        logging.error(f"❌ {error_msg}")
        return False, error_msg
    
    # Wait for Docker to start with explicit state logging
    logging.info("🚀 Docker Desktop launch command executed")
    logging.info(f"⏳ Waiting for Docker daemon to start (up to {max_wait}s)...")
    logging.info("   State: Docker Desktop launched")
    
    time.sleep(8)  # Give Docker Desktop time to begin starting
    
    start_time = time.time()
    check_interval = 5  # Check every 5 seconds
    last_log_time = 0
    
    while time.time() - start_time < max_wait:
        elapsed = int(time.time() - start_time)
        
        # Log explicit states at intervals
        if elapsed >= 30 and last_log_time < 30:
            logging.info(f"   State: Still starting... ({elapsed}s elapsed)")
            last_log_time = 30
        elif elapsed >= 60 and last_log_time < 60:
            logging.info(f"   State: Still starting... ({elapsed}s elapsed)")
            last_log_time = 60
        elif elapsed >= 90 and last_log_time < 90:
            logging.info(f"   State: Still starting... ({elapsed}s elapsed)")
            last_log_time = 90
        elif elapsed >= 120 and last_log_time < 120:
            logging.info(f"   State: Still starting... ({elapsed}s elapsed)")
            last_log_time = 120
        
        is_running, message = check_docker_running()
        if is_running:
            # Verify context is correct
            context_ok, context_msg = check_docker_context()
            
            elapsed = int(time.time() - start_time)
            logging.info(f"✅ Docker daemon ready after {elapsed}s")
            if context_ok:
                logging.info(f"✅ {context_msg}")
            
            return True, f"Docker Desktop started successfully (took {elapsed}s)"
        
        time.sleep(check_interval)
    
    error_msg = (
        f"Docker Desktop did not start within {max_wait}s. "
        "Please ensure Docker Desktop is installed and start it manually from the Start Menu. "
        "Wait for the whale icon to appear in the system tray before trying again."
    )
    logging.error(f"❌ {error_msg}")
    return False, error_msg

@app.route('/')
def index():
    # Admin activation via ?metrics_admin_key=xxx (sets session, redirects to strip key from URL)
    key_param = request.args.get("metrics_admin_key", "")
    if METRICS_ADMIN_KEY and key_param == METRICS_ADMIN_KEY:
        session["metrics_admin"] = True
        session.permanent = True
        return redirect(url_for("index"), code=302)

    _DIAG_ENABLED = os.getenv("DEBUG_LOC_DIAG", "").lower() in ("1", "true", "yes")
    t_page_start = time.perf_counter() if _DIAG_ENABLED else 0

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tearsheet_sites: List[Dict[str, Any]] = []
    other_sites: List[Dict[str, Any]] = []
    for site in sites:
        status_url = site.get('localhost_url') or site['url']
        control_name = _service_control_name(site['name'])
        full_folder_path = SERVICE_FOLDERS.get(control_name, '')
        folder_display = get_folder_display(full_folder_path)
        row = {
          'site_key':   site['site_key'],
          'name':      site['name'],
          'url':       site['url'],
          'localhost_url': site.get('localhost_url', ''),
          'category': _dashboard_display_category(site),
          'display_port': _dashboard_localhost_display_port(site.get('localhost_url', '')),
          'folder_path': full_folder_path,
          'folder_display': folder_display,
          'description': site.get('description', ''),
          'file_count': None,
          'loc_total': None,
          'loc_nonempty': None,
          'line_count_display': '-',
          'metrics_status': 'not_computed',
          'status':    'Checking...',
          'since':     now
        }
        if site.get('dashboard_group') == DASHBOARD_GROUP_TEARSHEETS:
            tearsheet_sites.append(row)
        else:
            other_sites.append(row)

    table_data = tearsheet_sites + other_sites

    if _DIAG_ENABLED:
        elapsed = time.perf_counter() - t_page_start
        logging.info("[LOC_DIAG] index() total elapsed_sec=%.3f (sync, on every page load)", elapsed)

    sites_config = []
    for row in table_data:
        check_url = row['localhost_url'] if row['localhost_url'] else row['url']
        sites_config.append({'site_key': row['site_key'], 'url': check_url})
    sites_config_json = json.dumps(sites_config)

    return render_template(
      'index.html',
      tearsheet_sites=tearsheet_sites,
      other_sites=other_sites,
      sites_total=len(table_data),
      sites_config=sites_config_json,
      is_metrics_admin=bool(session.get("metrics_admin")),
    )


@app.route("/sites_config.json")
def sites_config_json():
    """Return current sites_config as JSON (same shape as embedded in page)."""
    config = [
        {"site_key": s["site_key"], "url": (s.get("localhost_url") or s["url"])}
        for s in sites
    ]
    return jsonify(config)


@app.route('/check_site/<path:site_key>')
def check_site(site_key: str):
    site = site_by_key.get(site_key)
    if not site:
        return jsonify({'site_key': site_key, 'status': 'Offline', 'reason': 'Unknown site_key'})
    service_name = _service_control_name(site['name'])

    # Multi-process services (Glenn = 8091 backend + 5173 frontend) are judged on
    # every port they own. An HTTP probe of the frontend URL alone reported the
    # whole card Offline while the backend was still live on 8091.
    if is_multi_port_service(service_name):
        status, reason = check_multi_port_health(service_name)
    else:
        status_url = site.get('localhost_url') or site['url']
        status, reason = check_service_health(service_name, status_url)

    return jsonify({
        'site_key': site_key,
        'status': status,
        'reason': reason
    })


@app.route('/api/metrics/<path:site_key>')
def get_project_metrics(site_key: str):
    """
    On-demand endpoint: compute Files and LOC for a single service.
    Keeps initial page load fast; metrics computed only when requested.
    """
    site = site_by_key.get(site_key)
    if not site:
        return jsonify({'success': False, 'error': 'Invalid site_key'}), 400
    folder_path = SERVICE_FOLDERS.get(_service_control_name(site['name']), '')
    if not folder_path:
        return jsonify({
            'success': True,
            'site_key': site_key,
            'file_count': 0,
            'loc_total': 0,
            'loc_nonempty': 0,
            'line_count_display': '0',
            'metrics_status': 'no_folder',
        })
    if not scan_directory:
        return jsonify({
            'success': True,
            'site_key': site_key,
            'file_count': 0,
            'loc_total': 0,
            'loc_nonempty': 0,
            'line_count_display': '0',
            'metrics_status': 'unavailable',
        })
    cfg = _METRICS_SCAN_CONFIG
    result = scan_directory(
        folder_path,
        max_file_bytes=cfg["max_file_bytes"],
        ignore_dirs=cfg["excluded_dirs"],
        excluded_patterns=cfg["excluded_globs"],
        include_lockfiles=False,
        include_top_contributors=bool(os.getenv("DEBUG_LOC_DIAG", "").lower() in ("1", "true", "yes")),
    )
    loc_total = result.loc_total
    return jsonify({
        'success': True,
        'site_key': site_key,
        'file_count': result.file_count,
        'loc_total': loc_total,
        'loc_nonempty': result.loc_nonempty,
        'line_count_display': f'{loc_total:,}' if loc_total else '0',
        'metrics_status': 'computed',
    })


def _metrics_job_dedupe_key(
    metric: str,
    ids: List[str],
    force_refresh: bool,
    include_scripts: bool,
    include_breakdown: bool,
) -> tuple:
    """Tuple for dedupe: same key = same logical job (same response shape)."""
    return (metric, tuple(sorted(ids)), force_refresh, include_scripts, include_breakdown)


def _round_progress(p: float) -> int:
    """Round progress to 0/25/50/75/100."""
    if p <= 0:
        return 0
    if p >= 100:
        return 100
    for t in (25, 50, 75):
        if p <= t:
            return t
    return 100


def _run_metrics_job(job_id: str) -> None:
    """Background worker: compute metrics for each id, update job state."""
    with _metrics_jobs_lock:
        job = _metrics_jobs.get(job_id)
        if not job or job["status"] not in ("pending", "running"):
            _metrics_jobs_semaphore.release()
            return
        job["status"] = "running"

    metric = job["metric"]
    valid_ids = job["valid_ids"]
    force_refresh = job["force_refresh"]
    include_breakdown = job["include_breakdown"]
    include_scripts = job["include_scripts"]
    cfg = job["cfg"]
    effective_ignore_dirs = job["effective_ignore_dirs"]

    if not scan_directory:
        with _metrics_jobs_lock:
            job = _metrics_jobs.get(job_id)
            if job:
                for sid in valid_ids:
                    job["results"][str(sid)] = 0
                    job["cache_status_by_id"][str(sid)] = "unavailable"
                job["status"] = "completed"
                job["progress"] = 100
        _metrics_jobs_semaphore.release()
        return

    ids_to_compute: List[str] = []
    for sid in valid_ids:
        site = site_by_key[sid]
        folder_path = SERVICE_FOLDERS.get(_service_control_name(site["name"]), "")
        if not folder_path:
            with _metrics_jobs_lock:
                j = _metrics_jobs.get(job_id)
                if j:
                    j["results"][str(sid)] = 0
                    j["cache_status_by_id"][str(sid)] = "computed_now"
            continue
        if not force_refresh and not include_breakdown and cache_get and scan_fingerprint:
            fp = scan_fingerprint(
                folder_path,
                cfg["max_file_bytes"],
                effective_ignore_dirs,
                cfg["excluded_globs"],
                _METRICS_SCAN_INCLUDE_LOCKFILES,
            )
            cached = cache_get(sid, metric, fp, METRICS_CACHE_TTL_SECONDS)
            if cached:
                val, status = cached
                if status == "fresh":
                    with _metrics_jobs_lock:
                        j = _metrics_jobs.get(job_id)
                        if j:
                            j["results"][str(sid)] = val
                            j["cache_status_by_id"][str(sid)] = status
                    continue
        ids_to_compute.append(sid)

    total = len(valid_ids)
    done = total - len(ids_to_compute)
    for i, sid in enumerate(ids_to_compute):
        site = site_by_key[sid]
        folder_path = SERVICE_FOLDERS.get(_service_control_name(site["name"]), "")
        val = 0
        status_str = "computed_now"
        if folder_path and scan_directory:
            result = scan_directory(
                folder_path,
                max_file_bytes=cfg["max_file_bytes"],
                ignore_dirs=effective_ignore_dirs,
                excluded_patterns=cfg["excluded_globs"],
                include_lockfiles=_METRICS_SCAN_INCLUDE_LOCKFILES,
                include_top_contributors=include_breakdown,
            )
            val = result.file_count if metric == "files" else result.loc_total
            if cache_set and scan_fingerprint and folder_path:
                fp = scan_fingerprint(
                    folder_path,
                    cfg["max_file_bytes"],
                    effective_ignore_dirs,
                    cfg["excluded_globs"],
                    _METRICS_SCAN_INCLUDE_LOCKFILES,
                )
                cache_set(sid, metric, fp, val)
            if include_breakdown:
                with _metrics_jobs_lock:
                    j = _metrics_jobs.get(job_id)
                    if j and "breakdown_by_id" in j:
                        j["breakdown_by_id"][str(sid)] = {
                            "excluded_totals": result.excluded_totals,
                            "top_contributors": [
                                {"path": p, "loc_total": lt, "loc_nonempty": ln}
                                for p, lt, ln in result.top_contributors
                            ],
                        }

        with _metrics_jobs_lock:
            j = _metrics_jobs.get(job_id)
            if j:
                j["results"][str(sid)] = val
                j["cache_status_by_id"][str(sid)] = status_str
                done += 1
                j["progress"] = _round_progress(100 * done / total)

    with _metrics_jobs_lock:
        j = _metrics_jobs.get(job_id)
        if j:
            j["status"] = "completed"
            j["progress"] = 100
            dk = j.get("dedupe_key")
            if dk and _metrics_dedupe_index.get(dk) == job_id:
                del _metrics_dedupe_index[dk]
    _metrics_jobs_semaphore.release()


@app.route('/api/services/metrics/jobs', methods=['POST'])
def create_metrics_job():
    """
    Create a metrics compute job. Returns job_id. Poll GET /jobs/{job_id} for status + results.
    Dedupes identical jobs (same metric, ids, force_refresh, include_scripts).
    """
    if not request.is_json:
        return jsonify({'error': 'Content-Type must be application/json'}), 400

    body = request.get_json(silent=True) or {}
    metric = body.get('metric')
    scope = body.get('scope')
    ids_raw = body.get('ids', [])
    is_admin = _is_metrics_admin()
    force_refresh = (body.get('force_refresh', False) is True) and is_admin
    include_breakdown = (body.get('include_breakdown', False) is True) and is_admin
    include_scripts = (body.get('include_scripts', False) is True) and is_admin

    if metric not in ('files', 'loc'):
        return jsonify({'error': 'metric must be "files" or "loc"'}), 400
    if scope != 'ids':
        return jsonify({'error': 'scope must be "ids"'}), 400

    ids = [str(x).strip() for x in ids_raw] if isinstance(ids_raw, list) else []
    if len(ids) == 0:
        return jsonify({'error': 'ids cannot be empty'}), 400
    if len(ids) > MAX_METRICS_IDS_PER_REQUEST:
        return jsonify({'error': f'Too many ids: max {MAX_METRICS_IDS_PER_REQUEST} per request'}), 400

    valid_ids = [i for i in ids if i in site_by_key]
    if len(valid_ids) != len(ids):
        return jsonify({'error': 'One or more ids (site_key) not found'}), 400

    dedupe_key = _metrics_job_dedupe_key(
        metric, valid_ids, force_refresh, include_scripts, include_breakdown
    )
    with _metrics_jobs_lock:
        existing = _metrics_dedupe_index.get(dedupe_key)
        if existing and existing in _metrics_jobs:
            j = _metrics_jobs[existing]
            if j["status"] in ("pending", "running"):
                return jsonify({'job_id': existing})

        if not _metrics_jobs_semaphore.acquire(blocking=False):
            return jsonify({'error': 'Too many jobs running, try again later'}), 503

        global _metrics_job_counter
        _metrics_job_counter += 1
        job_id = f"m{_metrics_job_counter}"

        cfg = _METRICS_SCAN_CONFIG
        effective_ignore_dirs = (
            cfg["excluded_dirs"] - frozenset({"scripts"})
            if include_scripts
            else cfg["excluded_dirs"]
        )

        _metrics_jobs[job_id] = {
            "job_id": job_id,
            "dedupe_key": dedupe_key,
            "status": "pending",
            "progress": 0,
            "metric": metric,
            "valid_ids": valid_ids,
            "force_refresh": force_refresh,
            "include_breakdown": include_breakdown,
            "include_scripts": include_scripts,
            "cfg": cfg,
            "effective_ignore_dirs": effective_ignore_dirs,
            "results": {},
            "cache_status_by_id": {},
            "breakdown_by_id": {} if include_breakdown else None,
            "computed_at": datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        }
        _metrics_dedupe_index[dedupe_key] = job_id

    t = threading.Thread(target=_run_metrics_job, args=(job_id,))
    t.daemon = True
    t.start()

    return jsonify({'job_id': job_id})


@app.route('/api/services/metrics/jobs/<job_id>')
def get_metrics_job(job_id: str):
    """Get job status and partial results. Breakdown only for admin."""
    with _metrics_jobs_lock:
        job = _metrics_jobs.get(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    resp: Dict[str, Any] = {
        'job_id': job_id,
        'status': job['status'],
        'progress': job['progress'],
        'metric': job['metric'],
        'results': dict(job['results']),
        'cache_status_by_id': dict(job['cache_status_by_id']),
        'computed_at': job['computed_at'],
    }
    if job.get('breakdown_by_id') and _is_metrics_admin():
        resp['breakdown_by_id'] = dict(job['breakdown_by_id'])
    return jsonify(resp)


@app.route('/api/services/metrics/compute', methods=['POST'])
def compute_metrics_batch():
    """
    On-demand batch metrics compute. Compute only for provided IDs.
    Uses cache when available (force_refresh=False). No internal paths in response.
    Guardrails: max ids per request, concurrency limit.
    """
    if not request.is_json:
        return jsonify({'error': 'Content-Type must be application/json'}), 400

    body = request.get_json(silent=True) or {}
    metric = body.get('metric')
    scope = body.get('scope')
    ids_raw = body.get('ids', [])
    is_admin = _is_metrics_admin()
    force_refresh = (body.get('force_refresh', False) is True) and is_admin
    include_breakdown = (body.get('include_breakdown', False) is True) and is_admin
    include_scripts = (body.get('include_scripts', False) is True) and is_admin

    if metric not in ('files', 'loc'):
        return jsonify({'error': 'metric must be "files" or "loc"'}), 400

    if scope != 'ids':
        return jsonify({'error': 'scope must be "ids"'}), 400

    ids = [str(x).strip() for x in ids_raw] if isinstance(ids_raw, list) else []
    if len(ids) == 0:
        return jsonify({
            'results': {},
            'computed_at': None,
            'cache_status_by_id': {},
            'error': 'ids cannot be empty',
        }), 400

    if len(ids) > MAX_METRICS_IDS_PER_REQUEST:
        return jsonify({
            'error': f'Too many ids: max {MAX_METRICS_IDS_PER_REQUEST} per request',
        }), 400

    valid_ids = [i for i in ids if i in site_by_key]
    if len(valid_ids) != len(ids):
        return jsonify({'error': 'One or more ids (site_key) not found'}), 400

    if not _metrics_semaphore.acquire(blocking=True, timeout=30):
        return jsonify({'error': 'Server busy, try again'}), 503

    try:
        results: Dict[str, int] = {}
        cache_status_by_id: Dict[str, str] = {}
        computed_at = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

        if not scan_directory:
            for sid in valid_ids:
                results[str(sid)] = 0
                cache_status_by_id[str(sid)] = 'unavailable'
            resp = {
                'results': results,
                'computed_at': computed_at,
                'cache_status_by_id': cache_status_by_id,
            }
            return jsonify(resp)

        cfg = _METRICS_SCAN_CONFIG
        effective_ignore_dirs = (
            cfg["excluded_dirs"] - frozenset({"scripts"})
            if include_scripts
            else cfg["excluded_dirs"]
        )

        ids_to_compute: List[str] = []
        breakdown_by_id: Dict[str, Dict[str, Any]] = {} if include_breakdown else {}
        for sid in valid_ids:
            site = site_by_key[sid]
            folder_path = SERVICE_FOLDERS.get(_service_control_name(site['name']), '')
            if not folder_path:
                results[str(sid)] = 0
                cache_status_by_id[str(sid)] = 'computed_now'
                if cache_set and scan_fingerprint:
                    fp = scan_fingerprint(
                        folder_path,
                        cfg["max_file_bytes"],
                        effective_ignore_dirs,
                        cfg["excluded_globs"],
                        _METRICS_SCAN_INCLUDE_LOCKFILES,
                    )
                    cache_set(sid, metric, fp, 0)
                continue

            if not force_refresh and not include_breakdown and cache_get and scan_fingerprint:
                fp = scan_fingerprint(
                    folder_path,
                    cfg["max_file_bytes"],
                    effective_ignore_dirs,
                    cfg["excluded_globs"],
                    _METRICS_SCAN_INCLUDE_LOCKFILES,
                )
                cached = cache_get(sid, metric, fp, METRICS_CACHE_TTL_SECONDS)
                if cached:
                    val, status = cached
                    if status == 'fresh':
                        results[str(sid)] = val
                        cache_status_by_id[str(sid)] = status
                        continue
                    # status=='stale': fall through to recompute

            ids_to_compute.append(sid)

        for sid in ids_to_compute:
            site = site_by_key[sid]
            folder_path = SERVICE_FOLDERS.get(_service_control_name(site['name']), '')
            result = scan_directory(
                folder_path,
                max_file_bytes=cfg["max_file_bytes"],
                ignore_dirs=effective_ignore_dirs,
                excluded_patterns=cfg["excluded_globs"],
                include_lockfiles=_METRICS_SCAN_INCLUDE_LOCKFILES,
                include_top_contributors=include_breakdown,
            )
            val = result.file_count if metric == 'files' else result.loc_total
            results[str(sid)] = val
            cache_status_by_id[str(sid)] = 'computed_now'

            if include_breakdown:
                breakdown_by_id[str(sid)] = {
                    'excluded_totals': result.excluded_totals,
                    'top_contributors': [
                        {'path': p, 'loc_total': lt, 'loc_nonempty': ln}
                        for p, lt, ln in result.top_contributors
                    ],
                }

            if cache_set and scan_fingerprint and folder_path:
                fp = scan_fingerprint(
                    folder_path,
                    cfg["max_file_bytes"],
                    effective_ignore_dirs,
                    cfg["excluded_globs"],
                    _METRICS_SCAN_INCLUDE_LOCKFILES,
                )
                cache_set(sid, metric, fp, val)

        resp: Dict[str, Any] = {
            'results': results,
            'computed_at': computed_at,
            'cache_status_by_id': cache_status_by_id,
        }
        if is_admin and include_breakdown and breakdown_by_id:
            resp['breakdown_by_id'] = breakdown_by_id
        return jsonify(resp)
    finally:
        _metrics_semaphore.release()


@app.route('/debug_health/<path:site_key>')
def debug_health(site_key: str):
    """
    Diagnostic endpoint to debug health check issues.
    Returns detailed information about health check process.
    """
    site = site_by_key.get(site_key)
    if not site:
        return jsonify({'error': 'Invalid site_key'}), 400
    display_name = site['name']
    service_name = _service_control_name(display_name)
    status_url = site.get('localhost_url') or site['url']
    
    result = {
        'service_name': display_name,
        'control_service': service_name,
        'status_url': status_url,
        'service_folder': SERVICE_FOLDERS.get(service_name, 'NOT FOUND'),
        'bat_file': SERVICE_BAT_FILES.get(service_name, 'NOT FOUND'),
        'port': SERVICE_PORTS.get(service_name, 'NOT FOUND'),
        'compose_file': DOCKER_COMPOSE_FILES.get(service_name, 'N/A'),
        'is_docker_service': service_name in DOCKER_COMPOSE_FILES,
    }
    
    # Check if paths exist
    result['folder_exists'] = os.path.exists(result['service_folder']) if result['service_folder'] != 'NOT FOUND' else False
    result['bat_exists'] = os.path.exists(result['bat_file']) if result['bat_file'] != 'NOT FOUND' else False
    if result['compose_file'] != 'N/A':
        result['compose_exists'] = os.path.exists(result['compose_file'])
    
    # Run health check
    status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)
    result['health_status'] = status
    result['health_reason'] = reason
    
    # For Docker services, also check docker compose status
    if result['is_docker_service'] and result.get('compose_exists', False):
        try:
            compose_file = DOCKER_COMPOSE_FILES.get(service_name)
            docker_result = subprocess.run(
                ["docker", "compose", "-f", compose_file, "ps", "--format", "json"],
                capture_output=True,
                text=True,
                timeout=15
            )
            result['docker_exit_code'] = docker_result.returncode
            result['docker_stdout'] = docker_result.stdout[:1000] if docker_result.stdout else ''
            result['docker_stderr'] = docker_result.stderr[:500] if docker_result.stderr else ''
            
            # Parse containers
            try:
                containers = json.loads(docker_result.stdout) if docker_result.stdout.strip() else []
                if not isinstance(containers, list):
                    containers = [containers]
                result['docker_containers'] = [
                    {'name': c.get('Name', 'unknown'), 'state': c.get('State', 'unknown')}
                    for c in containers
                ]
            except json.JSONDecodeError:
                result['docker_containers'] = 'JSON parse error'
        except subprocess.TimeoutExpired:
            result['docker_error'] = 'Command timed out'
        except FileNotFoundError:
            result['docker_error'] = 'docker command not found in PATH'
        except Exception as e:
            result['docker_error'] = str(e)
    
    return jsonify(result)


def kill_process_by_port(port: int) -> Tuple[bool, List[int]]:
    """
    Kill process running on a specific port.
    Uses shared utility function for robustness.
    
    Returns:
        Tuple of (success: bool, killed_pids: List[int])
    """
    if UTILS_AVAILABLE:
        # Use shared utility function (kills process tree, more robust)
        return kill_process_by_port_robust(port)
    else:
        # Fallback implementation
        try:
            result = subprocess.run(
                f'netstat -ano | findstr :{port}',
                capture_output=True,
                text=True,
                shell=True,
                timeout=5
            )
            
            lines = result.stdout.strip().split('\n')
            pids = set()
            
            for line in lines:
                if f':{port}' in line and ('LISTENING' in line or 'ESTABLISHED' in line):
                    parts = line.split()
                    if len(parts) >= 5:
                        try:
                            pid_str = parts[-1].strip()
                            if pid_str.isdigit():
                                pids.add(int(pid_str))
                        except (ValueError, IndexError):
                            pass
            
            killed_pids = []
            for pid in pids:
                try:
                    subprocess.run(
                        f'taskkill /F /T /PID {pid}',
                        capture_output=True,
                        shell=True,
                        timeout=5
                    )
                    killed_pids.append(pid)
                    logging.info(f"Killed process tree for PID {pid} on port {port}")
                except Exception as e:
                    logging.warning(f"Failed to kill PID {pid}: {e}")
            
            return len(killed_pids) > 0, killed_pids
        except Exception as e:
            logging.error(f"Error killing process on port {port}: {e}")
            return False, []


@app.route('/kill_service/<path:site_key>', methods=['POST'])
def kill_service(site_key: str):
    """
    Kill a service by its site_key.
    Uses PID-first approach, then port-based fallback.
    """
    try:
        site = site_by_key.get(site_key)
        if not site:
            return jsonify({'success': False, 'error': 'Invalid site_key'}), 400
        service_name = _service_control_name(site['name'])
        ports = service_health_ports(service_name)

        if not ports:
            return jsonify({'success': False, 'error': f'No port configured for {service_name}'}), 400

        logging.info(f"Kill request for {service_name} on port(s) {ports}")

        killed_pids = []
        kill_method = None
        
        # STEP 1: Try PID-based kill first (most reliable)
        saved_pid = load_pid(service_name)
        if saved_pid:
            logging.info(f"  Found saved PID: {saved_pid}")
            kill_method = "PID-based"
            
            # Check if process is still running
            try:
                result = subprocess.run(
                    f'tasklist /FI "PID eq {saved_pid}" /NH',
                    capture_output=True,
                    text=True,
                    shell=True,
                    timeout=5
                )
                
                if str(saved_pid) in result.stdout:
                    # Process exists, kill it
                    if UTILS_AVAILABLE:
                        from service_launcher_utils import kill_process_tree
                        if kill_process_tree(saved_pid):
                            killed_pids.append(saved_pid)
                            logging.info(f"Killed process tree for PID {saved_pid}")
                    else:
                        subprocess.run(
                            f'taskkill /F /T /PID {saved_pid}',
                            capture_output=True,
                            shell=True,
                            timeout=5
                        )
                        killed_pids.append(saved_pid)
                        logging.info(f"Killed PID {saved_pid}")
                else:
                    logging.info(f"  PID {saved_pid} no longer running")
            except Exception as e:
                logging.warning(f"Error killing PID {saved_pid}: {e}")
            
            # Delete PID file
            delete_pid(service_name)
        
        # STEP 2: Sweep EVERY port this service owns.
        #
        # Kill must take down the complete stack. The saved PID is the cmd wrapper,
        # and a tree-kill of it does NOT reach halves that were spawned into their
        # own detached console via `start` - which is exactly how an orphaned Glenn
        # backend survived on 8091 after the 5173-only kill reported success.
        #
        # Only ports still listening are touched, so this cannot kill anything that
        # is not part of this service.
        for svc_port in ports:
            if _port_is_listening(svc_port):
                logging.info(f"  Port-based kill on port {svc_port}")
                kill_method = kill_method or "port-based"
                _success, port_killed_pids = kill_process_by_port(svc_port)
                killed_pids.extend(port_killed_pids)

        # STEP 3: Check if anything was killed or if service is already offline
        if killed_pids:
            logging.info(f"Successfully killed {service_name} ({kill_method}) - PIDs: {killed_pids}")
            return jsonify({
                'success': True,
                'message': f'Killed {service_name}',
                'killed_pids': killed_pids,
                'method': kill_method
            })
        else:
            # Nothing to kill - service is already offline
            logging.info(f"{service_name} is already offline (no processes found)")
            return jsonify({
                'success': True,
                'already_offline': True,
                'message': f'{service_name} is already offline',
                'killed_pids': []
            })
    
    except Exception as e:
        logging.error(f"Error in kill_service for {site_key}: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': f'Internal error: {str(e)}'
        }), 500


@app.route('/start_service/<path:site_key>', methods=['POST'])
def start_service(site_key: str):
    """
    Start a service by running its .bat file.
    Uses shared utility function for robust launching with proper PID tracking.
    """
    site = site_by_key.get(site_key)
    if not site:
        return jsonify({'success': False, 'error': 'Invalid site_key'}), 400
    service_name = _service_control_name(site['name'])
    bat_file = SERVICE_BAT_FILES.get(service_name)
    port = SERVICE_PORTS.get(service_name)
    
    if not bat_file:
        return jsonify({'success': False, 'error': f'No .bat file configured for {service_name}'}), 404
    
    if not os.path.exists(bat_file):
        return jsonify({'success': False, 'error': f'.bat file not found: {bat_file}'}), 404
    
    # Only refuse to start a service that is ALREADY FULLY UP.
    #
    # A half-up service (Glenn backend alive on 8091, frontend dead) must remain
    # startable: reboot_glenn_uploader.bat taskkills both 5173 and 8091 before it
    # relaunches, so it resets the stack rather than colliding with the survivor.
    # For single-port services this is identical to the old "port in use" check.
    svc_ports = service_health_ports(service_name)
    port_status = {p: _port_is_listening(p) for p in svc_ports}
    current_state = classify_port_health(port_status) if svc_ports else HEALTH_OFFLINE

    if current_state == HEALTH_ONLINE:
        pids = get_pid_by_port(port) if (UTILS_AVAILABLE and port) else []
        listed = ", ".join(str(p) for p in svc_ports)
        logging.warning(f"{service_name} already fully up on port(s) {listed}; PIDs: {pids}")
        return jsonify({
            'success': False,
            'error': f'{service_name} port(s) {listed} already in use. Kill the service first.',
            'pids': pids
        }), 409

    if current_state == HEALTH_PARTIAL:
        up = ", ".join(str(p) for p, ok in port_status.items() if ok)
        logging.warning(
            f"{service_name} is PARTIAL (still listening on {up}); its launcher will "
            f"reset the whole stack."
        )
    
    try:
        logging.info(f"Start request for {service_name} using {bat_file}")
        
        wait_time = 5

        if UTILS_AVAILABLE:
            # Use shared utility for robust launching
            process = launch_bat_file(bat_file, service_name)
            if process:
                pid = process.pid
                logging.info(f"Successfully started {service_name} (PID: {pid})")
                
                # Save PID for reliable kill later
                save_pid(service_name, pid)
                
                # Wait for service to start and verify health
                logging.info(f"Waiting {wait_time}s for {service_name} to start...")
                time.sleep(wait_time)

                # Verify service is actually running. For a multi-process service
                # this reports Partial when only one half came up - never Online.
                if is_multi_port_service(service_name):
                    status, reason = check_multi_port_health(service_name)
                else:
                    status_url = site.get('localhost_url') or site['url']
                    status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)

                return jsonify({
                    'success': True,
                    'message': f'Started {service_name}',
                    'pid': pid,
                    'status': status,
                    'reason': reason,
                    'wait_time': wait_time
                })
            else:
                return jsonify({
                    'success': False,
                    'error': f'Failed to launch {service_name}'
                }), 500
        else:
            # Fallback implementation (no PID tracking)
            bat_dir = os.path.dirname(bat_file)
            bat_filename = os.path.basename(bat_file)
            
            cmd = f'start "{service_name}" cmd /k "cd /d "{bat_dir}" && {bat_filename}"'
            
            process = subprocess.Popen(cmd, shell=True)
            
            logging.info(f"Started {service_name} using {bat_file}")

            # Wait and verify for fallback too
            time.sleep(wait_time)
            if is_multi_port_service(service_name):
                status, reason = check_multi_port_health(service_name)
            else:
                status_url = site.get('localhost_url') or site['url']
                status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)

            return jsonify({
                'success': True,
                'message': f'Started {service_name}',
                'pid': None,
                'status': status,
                'reason': reason,
                'wait_time': wait_time
            })
            
    except Exception as e:
        logging.error(f"Error starting {service_name}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/get_service_pids/<path:site_key>')
def get_service_pids(site_key: str):
    """
    Get PIDs for a service based on its port.
    Returns JSON with PIDs and port status.
    """
    site = site_by_key.get(site_key)
    if not site:
        return jsonify({'success': False, 'error': 'Invalid site_key'}), 400
    service_name = _service_control_name(site['name'])
    port = SERVICE_PORTS.get(service_name)
    
    if not port:
        return jsonify({'success': False, 'error': 'No port configured'}), 400
    
    if UTILS_AVAILABLE:
        pids = get_pid_by_port(port)
        listening = is_port_listening("127.0.0.1", port)
    else:
        pids = []
        listening = False
    
    return jsonify({
        'success': True,
        'service': service_name,
        'port': port,
        'pids': pids,
        'listening': listening,
        'running': len(pids) > 0
    })


@app.route('/open_folder/<path:site_key>', methods=['POST'])
def open_folder(site_key: str):
    """
    Open the service's folder in Windows File Explorer.
    Returns JSON with success status.
    """
    site = site_by_key.get(site_key)
    if not site:
        return jsonify({'success': False, 'error': 'Invalid site_key'}), 400
    service_name = _service_control_name(site['name'])
    folder_path = SERVICE_FOLDERS.get(service_name, '')
    
    if not folder_path:
        return jsonify({'success': False, 'error': f'No folder path configured for {service_name}'}), 404
    
    if not os.path.exists(folder_path):
        return jsonify({'success': False, 'error': f'Folder does not exist: {folder_path}'}), 404
    
    try:
        # Use explorer.exe to open the folder on Windows
        subprocess.Popen(['explorer.exe', folder_path], shell=False)
        logging.info(f"Opened folder for {service_name}: {folder_path}")
        return jsonify({
            'success': True,
            'message': f'Opened folder for {service_name}',
            'path': folder_path
        })
    except Exception as e:
        logging.error(f"Error opening folder for {service_name}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/get_folder_path/<path:site_key>')
def get_folder_path(site_key: str):
    """
    Get the full folder path for a service.
    Returns JSON with the folder path.
    """
    site = site_by_key.get(site_key)
    if not site:
        return jsonify({'success': False, 'error': 'Invalid site_key'}), 400
    service_name = _service_control_name(site['name'])
    folder_path = SERVICE_FOLDERS.get(service_name, '')
    
    if not folder_path:
        return jsonify({'success': False, 'error': f'No folder path configured for {service_name}'}), 404
    
    return jsonify({
        'success': True,
        'service': service_name,
        'path': folder_path
    })


def _reboot_service_internal(site_key: str, *, quick: bool = False) -> Tuple[Dict[str, Any], int]:
    """
    Reboot a single service: kill, then start. Returns (payload dict, HTTP status).
    Shared by reboot_service and restart_down_services.
    """
    try:
        site = site_by_key.get(site_key)
        if not site:
            return {'success': False, 'error': 'Invalid site_key'}, 400
        service_name = _service_control_name(site['name'])
        port = SERVICE_PORTS.get(service_name)
        bat_file = SERVICE_BAT_FILES.get(service_name)

        logging.info(f"Reboot request for {service_name}")

        is_docker_service = service_name in DOCKER_COMPOSE_FILES
        wait_time = 90 if is_docker_service else (REBOOT_QUICK_PORT_WAIT_SEC if quick else 5)
        post_health_timeout = 4.0 if quick else 10.0
        post_health_retries = 1 if quick else 3

        # For Docker dashboard services, ensure Docker Desktop is running first
        if is_docker_service:
            logging.info(f"Checking Docker availability for {service_name}...")
            docker_ready, docker_message = ensure_docker_running()

            if not docker_ready:
                logging.error(f"Docker check failed for {service_name}: {docker_message}")
                return {
                    'success': False,
                    'error': f'{service_name} requires Docker Desktop. {docker_message}',
                    'docker_error': True
                }, 503

            logging.info(f"Docker is ready: {docker_message}")

        # STEP 1: Kill the service (PID-first, then port-based)
        killed_pids: List[Any] = []

        # Try PID-based kill
        saved_pid = load_pid(service_name)
        if saved_pid:
            try:
                result = subprocess.run(
                    f'tasklist /FI "PID eq {saved_pid}" /NH',
                    capture_output=True,
                    text=True,
                    shell=True,
                    timeout=5
                )

                if str(saved_pid) in result.stdout:
                    if UTILS_AVAILABLE:
                        from service_launcher_utils import kill_process_tree
                        if kill_process_tree(saved_pid):
                            killed_pids.append(saved_pid)
                    else:
                        subprocess.run(f'taskkill /F /T /PID {saved_pid}', shell=True, timeout=5)
                        killed_pids.append(saved_pid)
            except Exception as e:
                logging.warning(f"Error killing PID {saved_pid}: {e}")

            delete_pid(service_name)

        # Reboot is an INTENTIONAL whole-stack action, so sweep every port the
        # service owns rather than just its primary one. Glenn's backend runs in
        # its own detached console and is not inside the wrapper PID's tree, so a
        # PID-tree kill alone would leave it alive on 8091 and the relaunch would
        # then collide with it.
        for svc_port in service_health_ports(service_name):
            if _port_is_listening(svc_port):
                logging.info(f"  Reboot: port-based kill on port {svc_port}")
                _success, port_pids = kill_process_by_port(svc_port)
                killed_pids.extend(port_pids)

        # For Docker services, also stop containers using absolute path to compose file
        if is_docker_service:
            try:
                compose_file = DOCKER_COMPOSE_FILES.get(service_name, '')
                if compose_file and os.path.exists(compose_file):
                    logging.info(f"Stopping Docker containers for {service_name} using {compose_file}")
                    result = subprocess.run(
                        ["docker", "compose", "-f", compose_file, "down"],
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    if result.returncode != 0:
                        logging.warning(f"Docker compose down stderr: {result.stderr}")
                    time.sleep(3)
                else:
                    logging.warning(f"Docker compose file not found: {compose_file}")
            except subprocess.TimeoutExpired:
                logging.warning(f"Docker compose down timed out for {service_name}")
            except Exception as e:
                logging.warning(f"Error stopping Docker containers for {service_name}: {e}")

        # Wait for port to free up
        if port:
            time.sleep(1 if quick else 2)

        # STEP 2: Start the service
        if not bat_file or not os.path.exists(bat_file):
            return {
                'success': False,
                'error': f'Cannot reboot: .bat file not found for {service_name}'
            }, 404

        # For Docker services, ensure Docker Desktop is running (if not already checked)
        if is_docker_service:
            # Re-check Docker in case it was stopped during kill
            docker_ready, docker_message = ensure_docker_running()
            if not docker_ready:
                logging.error(f"Docker check failed during reboot for {service_name}: {docker_message}")
                return {
                    'success': False,
                    'error': f'{service_name} requires Docker Desktop. {docker_message}',
                    'docker_error': True
                }, 503

        if UTILS_AVAILABLE:
            process = launch_bat_file(bat_file, service_name)
            if process:
                pid = process.pid
                save_pid(service_name, pid)

                status_url = site.get('localhost_url') or site['url']
                if is_multi_port_service(service_name):
                    svc_ports = service_health_ports(service_name)
                    logging.info(
                        f"Waiting up to {wait_time}s for {service_name} on ports {svc_ports}..."
                    )
                    _wait_for_local_ports(svc_ports, wait_time, REBOOT_QUICK_POLL_INTERVAL_SEC)
                    status, reason = check_multi_port_health(service_name)
                else:
                    if quick and port and not is_docker_service:
                        logging.info(
                            f"Waiting up to {wait_time}s for {service_name} on port {port} (poll)..."
                        )
                        _wait_for_local_port(port, wait_time, REBOOT_QUICK_POLL_INTERVAL_SEC)
                    else:
                        logging.info(f"Waiting {wait_time}s for {service_name} to start...")
                        time.sleep(wait_time)

                    status, reason = check_service_health(
                        service_name, status_url, timeout=post_health_timeout, retries=post_health_retries
                    )

                logging.info(f"Rebooted {service_name} - Killed PIDs: {killed_pids}, New PID: {pid}, Status: {status}")
                return {
                    'success': True,
                    'message': f'Rebooted {service_name}',
                    'killed_pids': killed_pids,
                    'new_pid': pid,
                    'status': status,
                    'reason': reason,
                    'wait_time': wait_time
                }, 200
            else:
                return {
                    'success': False,
                    'error': f'Killed successfully but failed to restart {service_name}'
                }, 500
        else:
            # Fallback
            # Note: Docker check already done above for Docker services
            bat_dir = os.path.dirname(bat_file)
            bat_filename = os.path.basename(bat_file)
            cmd = f'start "{service_name}" cmd /k "cd /d "{bat_dir}" && {bat_filename}"'
            subprocess.Popen(cmd, shell=True)

            status_url = site.get('localhost_url') or site['url']
            if is_multi_port_service(service_name):
                _wait_for_local_ports(
                    service_health_ports(service_name), wait_time, REBOOT_QUICK_POLL_INTERVAL_SEC
                )
                status, reason = check_multi_port_health(service_name)
            else:
                if quick and port and not is_docker_service:
                    _wait_for_local_port(port, wait_time, REBOOT_QUICK_POLL_INTERVAL_SEC)
                else:
                    time.sleep(wait_time)
                status, reason = check_service_health(
                    service_name, status_url, timeout=post_health_timeout, retries=post_health_retries
                )

            logging.info(f"Rebooted {service_name} - Killed PIDs: {killed_pids}, Status: {status}")
            return {
                'success': True,
                'message': f'Rebooted {service_name}',
                'killed_pids': killed_pids,
                'new_pid': None,
                'status': status,
                'reason': reason,
                'wait_time': wait_time
            }, 200

    except Exception as e:
        logging.error(f"Error in _reboot_service_internal for {site_key}: {e}", exc_info=True)
        return {
            'success': False,
            'error': f'Internal error: {str(e)}'
        }, 500


@app.route('/reboot_service/<path:site_key>', methods=['POST'])
def reboot_service(site_key: str):
    """
    Reboot a service: kill it, then start it.
    Uses PID-based kill for reliability. Returns JSON with reboot status.
    """
    payload, status = _reboot_service_internal(site_key)
    return jsonify(payload), status


def _restart_down_classify_site(site: Dict[str, Any]) -> Dict[str, Any]:
    """Quick health check for one site (used in parallel before bulk reboot)."""
    sk = site['site_key']
    name = site['name']
    status_url = site.get('localhost_url') or site['url']
    try:
        health, reason = check_service_health(
            name,
            status_url,
            timeout=RESTART_DOWN_HEALTH_TIMEOUT,
            retries=RESTART_DOWN_HEALTH_RETRIES,
        )
        return {
            'site': site,
            'site_key': sk,
            'name': name,
            'health': health,
            'reason': reason,
            'error': None,
        }
    except Exception as e:
        logging.warning("[restart_down] health check error for %s (%s): %s", name, sk, e)
        return {
            'site': site,
            'site_key': sk,
            'name': name,
            'health': None,
            'reason': '',
            'error': str(e),
        }


def _restart_down_reboot_site(site: Dict[str, Any], health: str, reason: str) -> Dict[str, Any]:
    """Reboot one down site using quick wait/poll (bulk path)."""
    sk = site['site_key']
    name = site['name']
    logging.info(
        "[restart_down] rebooting non-online service %s (%s) health=%s reason=%s",
        name, sk, health, reason,
    )
    payload, http_code = _reboot_service_internal(sk, quick=True)
    row: Dict[str, Any] = {
        'site_key': sk,
        'name': name,
        'success': bool(payload.get('success')),
        'http_status': http_code,
        'error': payload.get('error'),
        'message': payload.get('message'),
        'docker_error': payload.get('docker_error'),
        'status': payload.get('status'),
        'reason': payload.get('reason'),
    }
    return row


@app.route('/restart_down_services', methods=['POST'])
def restart_down_services():
    """
    Run a fresh HTTP health check for each configured site, then reboot only sites
    that are not Online. Healthy services are never restarted (server-enforced).

    Uses parallel quick health checks and limited parallel quick reboots to reduce
    total wall time versus the original sequential full-retry flow.
    """
    t0 = time.perf_counter()
    restarted: List[Dict[str, Any]] = []
    skipped_online: List[Dict[str, Any]] = []
    skipped_unknown: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    down_sites: List[Tuple[Dict[str, Any], str, str]] = []

    scan_workers = min(RESTART_DOWN_SCAN_WORKERS, max(1, len(sites)))
    with ThreadPoolExecutor(max_workers=scan_workers) as executor:
        futures = [executor.submit(_restart_down_classify_site, site) for site in sites]
        for fut in as_completed(futures):
            row = fut.result()
            site = row['site']
            sk = row['site_key']
            name = row['name']
            if row['error']:
                skipped_unknown.append({'site_key': sk, 'name': name, 'error': row['error']})
                continue
            health = (row['health'] or '').strip()
            reason = row['reason'] or ''
            if health.lower() == 'online':
                logging.info("[restart_down] skip healthy service %s (%s) reason=%s", name, sk, reason)
                skipped_online.append({'site_key': sk, 'name': name, 'health': health, 'reason': reason})
                continue
            down_sites.append((site, health, reason))

    reboot_workers = min(RESTART_DOWN_REBOOT_WORKERS, max(1, len(down_sites)))
    if down_sites:
        with ThreadPoolExecutor(max_workers=reboot_workers) as executor:
            fut_map = {
                executor.submit(_restart_down_reboot_site, site, health, reason): site['site_key']
                for site, health, reason in down_sites
            }
            for fut in as_completed(fut_map):
                try:
                    err_row = fut.result()
                except Exception as e:
                    sk = fut_map[fut]
                    err_row = {
                        'site_key': sk,
                        'name': site_by_key.get(sk, {}).get('name', sk),
                        'success': False,
                        'error': str(e),
                    }
                if err_row.get('success'):
                    restarted.append(err_row)
                else:
                    errors.append(err_row)

    elapsed = round(time.perf_counter() - t0, 1)
    logging.info(
        "[restart_down] complete in %.1fs restarted=%d skipped_online=%d skipped_unknown=%d errors=%d",
        elapsed, len(restarted), len(skipped_online), len(skipped_unknown), len(errors),
    )
    return jsonify({
        'success': True,
        'restarted': restarted,
        'skipped_online': skipped_online,
        'skipped_unknown': skipped_unknown,
        'errors': errors,
        'elapsed_sec': elapsed,
    })


@app.errorhandler(RequestEntityTooLarge)
def handle_request_too_large(e):
    """Handle requests that exceed MAX_CONTENT_LENGTH."""
    logging.warning(f"Request too large from {request.remote_addr}: {e}")
    return jsonify({'error': 'Request too large'}), 413


@app.errorhandler(MemoryError)
def handle_memory_error(e):
    """Handle MemoryError exceptions."""
    logging.error(f"MemoryError from {request.remote_addr}: {e}")
    return jsonify({'error': 'Server error processing request'}), 500


@app.errorhandler(Exception)
def handle_generic_error(e):
    """Handle unexpected exceptions."""
    logging.error(f"Unexpected error from {request.remote_addr}: {e}", exc_info=True)
    return jsonify({'error': 'Internal server error'}), 500


def shutdown_server():
    """Gracefully shutdown the Flask server."""
    logging.info("Shutting down Service Dashboard server...")
    try:
        # Use werkzeug's shutdown function if available (development server)
        # This only works in the development server context
        import signal
        os.kill(os.getpid(), signal.SIGTERM)
    except (AttributeError, OSError):
        # Fallback: force exit (works in all contexts)
        logging.warning("SIGTERM not available, using os._exit")
        os._exit(0)


@app.route('/relaunch', methods=['POST'])
def relaunch():
    """
    Relaunch endpoint that gracefully shuts down the server.
    
    The external launcher script will automatically restart the process.
    """
    try:
        logging.info(f"Relaunch requested by {request.remote_addr}")
        
        # Schedule shutdown after a delay to allow response to be sent
        def delayed_shutdown():
            time.sleep(1.0)  # 1 second delay to ensure response is sent
            shutdown_server()
        
        shutdown_thread = threading.Thread(target=delayed_shutdown, daemon=True)
        shutdown_thread.start()
        
        return jsonify({
            'success': True,
            'message': 'Service Dashboard will restart in a moment. Please refresh the page.'
        })
    except Exception as e:
        logging.error(f"Error in relaunch endpoint: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


if __name__ == '__main__':
    port = int(os.getenv("PORT", "8006"))
    try:
        print(f"[INFO] Service Dashboard starting on http://127.0.0.1:{port}")
        app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False, threaded=True)
    except OSError as e:
        if "10048" in str(e) or "address already in use" in str(e).lower():
            print(f"[ERROR] Port {port} is already in use. Stop the other process or use PORT=8007 python debug.py")
        else:
            print(f"[ERROR] Failed to start: {e}")
        sys.exit(1)
    except Exception as e:
        logging.exception("Service Dashboard crashed")
        print(f"[ERROR] {e}")
        sys.exit(1)
