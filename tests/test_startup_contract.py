"""
Anti-drift: the dashboard must agree with the Manager's startup contract.

Manager/service_config.py is the source of truth for what starts at sign-in and
on which ports. It exports Manager/startup_contract.json. The dashboard consumes
that contract for multi-port health, and these tests assert the rest of its local
port/launcher literals still agree with it.

Glenn Uploader existed as a dashboard card for weeks while being absent from the
startup config, because nothing compared the two lists. This is that comparison.

If the Manager repo is not checked out next to HomePage the contract tests skip
rather than fail: the dashboard must remain runnable standalone.
"""

import json
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import debug  # noqa: E402


def _resolve_contract_path() -> Path:
    """
    Find the Manager contract.

    In production debug.py sits next to Manager/ and its default path is correct.
    When running from a git worktree the sibling Manager/ is elsewhere, so fall
    back to MANAGER_STARTUP_CONTRACT and then to the canonical checkout.
    """
    candidates = [
        debug.STARTUP_CONTRACT_PATH,
        Path(r"C:\Coding Projects\Manager\startup_contract.json"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return debug.STARTUP_CONTRACT_PATH


CONTRACT_PATH = _resolve_contract_path()
STAFF_PORTS = (8321, 8322, 8324)

requires_contract = pytest.mark.skipif(
    not CONTRACT_PATH.exists(),
    reason=f"Manager startup contract not present at {CONTRACT_PATH}",
)


@pytest.fixture(scope="module")
def contract():
    if not CONTRACT_PATH.exists():
        pytest.skip("no contract")
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


# ─────────────────────────────────────────────────────────────────────────────
# The dashboard must survive a missing / corrupt contract
# ─────────────────────────────────────────────────────────────────────────────


def test_missing_contract_falls_back_instead_of_raising():
    missing = Path(__file__).parent / "no_such_startup_contract.json"
    assert not missing.exists()
    assert debug._load_startup_contract(missing) == {}


def test_corrupt_contract_falls_back_instead_of_raising():
    # NOTE: pytest's tmp_path is unusable on this machine (PermissionError on
    # %TEMP%\pytest-of-<user>), so use tempfile directly.
    with tempfile.TemporaryDirectory() as tmp:
        corrupt = Path(tmp) / "startup_contract.json"
        corrupt.write_text("{ this is not json", encoding="utf-8")
        assert debug._load_startup_contract(corrupt) == {}


def test_glenn_health_ports_survive_without_a_contract():
    """The hard-coded fallback must still describe Glenn correctly."""
    assert sorted(debug.SERVICE_HEALTH_PORTS["Glenn Uploader"]) == [5173, 8091]


# ─────────────────────────────────────────────────────────────────────────────
# Dashboard vs Manager: no drift
# ─────────────────────────────────────────────────────────────────────────────


@requires_contract
def test_glenn_is_in_the_manager_startup_contract(contract):
    """The regression under test: Glenn must be in automatic startup."""
    assert "Glenn Uploader" in contract["services"], (
        "Glenn Uploader is not in the Manager startup contract, so it will not "
        "start at sign-in"
    )


@requires_contract
def test_glenn_contract_declares_both_ports(contract):
    glenn = contract["services"]["Glenn Uploader"]
    assert sorted(glenn["health_ports"]) == [5173, 8091]
    assert glenn["launcher"].endswith("reboot_glenn_uploader.bat")


@requires_contract
def test_dashboard_health_ports_match_the_contract(contract):
    """Every multi-port service the Manager declares is honoured by the dashboard."""
    for name, entry in contract["services"].items():
        ports = [int(p) for p in entry.get("health_ports") or []]
        if len(ports) > 1 and name in debug.SERVICE_PORTS:
            assert sorted(debug.service_health_ports(name)) == sorted(ports), (
                f"{name}: dashboard health ports drifted from the Manager contract"
            )


@requires_contract
def test_shared_service_ports_agree(contract):
    """Where both sides name the same service, the port must be identical."""
    mismatches = []
    for name, entry in contract["services"].items():
        contract_port = entry.get("port")
        dash_port = debug.SERVICE_PORTS.get(name)
        if contract_port and dash_port and int(contract_port) != int(dash_port):
            mismatches.append(f"{name}: Manager={contract_port} dashboard={dash_port}")
    assert not mismatches, "Port drift between Manager and dashboard: " + "; ".join(mismatches)


@requires_contract
def test_shared_bat_launchers_agree(contract):
    """
    Where both sides name the same .bat-launched service, the .bat must match.

    Only kind == "bat" is comparable: for Dash/FastAPI services the Manager runs
    the .py entry point directly while the dashboard shells out to a wrapper .bat,
    so their "launcher" values legitimately differ.
    """
    mismatches = []
    for name, entry in contract["services"].items():
        if entry.get("kind") != "bat":
            continue
        launcher = entry.get("launcher")
        dash_bat = debug.SERVICE_BAT_FILES.get(name)
        if launcher and dash_bat and Path(launcher) != Path(dash_bat):
            mismatches.append(f"{name}: Manager={launcher} dashboard={dash_bat}")
    assert not mismatches, "Launcher drift between Manager and dashboard: " + "; ".join(mismatches)


@requires_contract
def test_contract_keeps_staff_ports_manual_only(contract):
    assert sorted(contract["manual_only_ports"]) == sorted(str(p) for p in STAFF_PORTS)
    for name, entry in contract["services"].items():
        for staff_port in STAFF_PORTS:
            assert staff_port not in entry["health_ports"], (
                f"{name} would auto-start manual-only staff port {staff_port}"
            )


@requires_contract
def test_classifiers_agree_across_repos():
    """
    The dashboard mirrors service_config.classify_port_health. Assert the two
    implementations return the same verdict for every combination.
    """
    manager_dir = CONTRACT_PATH.parent
    sys.path.insert(0, str(manager_dir))
    try:
        import service_config  # type: ignore
    except ImportError:
        pytest.skip("Manager service_config not importable")

    cases = [
        ({8091: True, 5173: True}, debug.HEALTH_ONLINE, service_config.HEALTH_ONLINE),
        ({8091: True, 5173: False}, debug.HEALTH_PARTIAL, service_config.HEALTH_PARTIAL),
        ({8091: False, 5173: True}, debug.HEALTH_PARTIAL, service_config.HEALTH_PARTIAL),
        ({8091: False, 5173: False}, debug.HEALTH_OFFLINE, service_config.HEALTH_OFFLINE),
    ]
    for status, dash_expected, mgr_expected in cases:
        assert debug.classify_port_health(status) == dash_expected
        assert service_config.classify_port_health(status) == mgr_expected
        # same semantic verdict, case-insensitively (dashboard labels are Title Case)
        assert debug.classify_port_health(status).lower() == service_config.classify_port_health(status).lower()
