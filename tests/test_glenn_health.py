"""
Glenn Uploader health model + dashboard/startup coverage.

Glenn is two processes behind one card: a FastAPI backend on 8091 and a Vite
frontend on 5173. The dashboard used to watch 5173 only, so when the frontend
died it showed the card as fully Offline while the backend was still live and
holding 8091 - and a Kill on that card left the backend orphaned.

These are pure unit tests: no live ports are opened, so they are safe to run
while the fleet is serving.
"""

import base64
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import debug  # noqa: E402


GLENN = "Glenn Uploader"
FRONTEND = 5173
BACKEND = 8091


# ─────────────────────────────────────────────────────────────────────────────
# Health states: Online / Partial / Offline
# ─────────────────────────────────────────────────────────────────────────────


def test_glenn_health_requires_both_ports():
    assert sorted(debug.service_health_ports(GLENN)) == sorted([BACKEND, FRONTEND])
    assert debug.is_multi_port_service(GLENN) is True


def test_both_ports_up_is_online():
    assert debug.classify_port_health({BACKEND: True, FRONTEND: True}) == debug.HEALTH_ONLINE


def test_backend_only_is_partial_not_online():
    state = debug.classify_port_health({BACKEND: True, FRONTEND: False})
    assert state == debug.HEALTH_PARTIAL
    assert state != debug.HEALTH_ONLINE


def test_frontend_only_is_partial_not_online():
    state = debug.classify_port_health({BACKEND: False, FRONTEND: True})
    assert state == debug.HEALTH_PARTIAL
    assert state != debug.HEALTH_ONLINE


def test_neither_port_is_offline():
    assert debug.classify_port_health({BACKEND: False, FRONTEND: False}) == debug.HEALTH_OFFLINE


@pytest.mark.parametrize(
    "backend_up, frontend_up, expected",
    [
        (True, True, "Online"),
        (True, False, "Partial"),
        (False, True, "Partial"),
        (False, False, "Offline"),
    ],
)
def test_check_multi_port_health_truth_table(monkeypatch, backend_up, frontend_up, expected):
    """The full 5173 x 8091 matrix, driven through the real health entrypoint."""
    live = {BACKEND: backend_up, FRONTEND: frontend_up}
    monkeypatch.setattr(debug, "_port_is_listening", lambda port: live[port])

    status, reason = debug.check_multi_port_health(GLENN)
    assert status == expected
    assert reason  # always explains which ports are up/down


def test_partial_reason_names_the_dead_port(monkeypatch):
    monkeypatch.setattr(
        debug, "_port_is_listening", lambda port: port == BACKEND
    )
    status, reason = debug.check_multi_port_health(GLENN)
    assert status == "Partial"
    assert "5173" in reason and "DOWN" in reason


def test_single_port_service_is_never_partial():
    """Existing services keep binary Online/Offline health."""
    assert debug.is_multi_port_service("TKP Tearsheet") is False
    assert debug.classify_port_health({8301: True}) == debug.HEALTH_ONLINE
    assert debug.classify_port_health({8301: False}) == debug.HEALTH_OFFLINE


def test_health_check_never_kills_the_surviving_half(monkeypatch):
    """A status probe must be read-only, even when the stack is half up."""
    killed = []
    monkeypatch.setattr(debug, "_port_is_listening", lambda port: port == BACKEND)
    monkeypatch.setattr(debug, "kill_process_by_port", lambda port: killed.append(port) or (True, []))

    debug.check_multi_port_health(GLENN)
    assert killed == [], "health check must not kill anything"


# ─────────────────────────────────────────────────────────────────────────────
# Kill must take down the COMPLETE stack
# ─────────────────────────────────────────────────────────────────────────────


def _kill_glenn(monkeypatch, live_ports, saved_pid=None):
    """Drive kill_service for Glenn and return the ports it swept."""
    swept = []
    monkeypatch.setattr(debug, "_port_is_listening", lambda port: live_ports.get(port, False))
    monkeypatch.setattr(
        debug, "kill_process_by_port", lambda port: (swept.append(port), (True, [1111]))[1]
    )
    monkeypatch.setattr(debug, "load_pid", lambda name: saved_pid)
    monkeypatch.setattr(debug, "delete_pid", lambda name: None)

    client = debug.app.test_client()
    creds = base64.b64encode(
        f"{debug.DEBUG_USER}:{debug.DEBUG_PASSWORD}".encode()
    ).decode()
    resp = client.post(
        "/kill_service/glenn-uploader",
        headers={"Authorization": f"Basic {creds}"},
    )
    return swept, resp


def test_kill_sweeps_both_glenn_ports(monkeypatch):
    """Kill must reach the backend too, not just the 5173 the card points at."""
    swept, resp = _kill_glenn(monkeypatch, {BACKEND: True, FRONTEND: True})
    assert resp.status_code == 200
    assert sorted(swept) == sorted([BACKEND, FRONTEND])


def test_kill_reaches_an_orphaned_backend(monkeypatch):
    """
    The exact live bug: frontend already dead, backend orphaned on 8091.

    The old code killed only SERVICE_PORTS['Glenn Uploader'] (5173) and reported
    success, leaving 8091 alive. Kill must still sweep 8091.
    """
    swept, resp = _kill_glenn(monkeypatch, {BACKEND: True, FRONTEND: False})
    assert resp.status_code == 200
    assert swept == [BACKEND]


def test_kill_does_not_touch_ports_that_are_already_down(monkeypatch):
    swept, resp = _kill_glenn(monkeypatch, {BACKEND: False, FRONTEND: False})
    assert resp.status_code == 200
    assert swept == []


def test_kill_still_sweeps_ports_even_after_a_successful_pid_kill(monkeypatch):
    """
    A saved-PID tree kill does not reach halves spawned into their own detached
    console, so the port sweep must run regardless of whether the PID kill worked.
    """
    monkeypatch.setattr(
        debug.subprocess, "run",
        lambda *a, **k: type("R", (), {"stdout": "4242 Console", "returncode": 0})(),
    )
    swept, resp = _kill_glenn(
        monkeypatch, {BACKEND: True, FRONTEND: True}, saved_pid=4242
    )
    assert resp.status_code == 200
    assert sorted(swept) == sorted([BACKEND, FRONTEND]), (
        "port sweep must still run after a PID kill"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Existing services keep their ports and launchers
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "service, port",
    [
        ("TKP Tearsheet", 8301),
        ("TCP Tearsheet", 8302),
        ("Y&Q Tearsheet", 8303),
        ("AGM Tearsheet", 8304),
        ("AGM Allocation", 8511),
    ],
)
def test_existing_service_ports_unchanged(service, port):
    assert debug.SERVICE_PORTS[service] == port
    assert debug.service_health_ports(service) == [port]


@pytest.mark.parametrize(
    "card, service",
    [
        ("TKP Client", "TKP Tearsheet"),
        ("TKP Admin", "TKP Tearsheet"),
        ("TCP Client", "TCP Tearsheet"),
        ("TCP Admin", "TCP Tearsheet"),
        ("AGM Client", "AGM Tearsheet"),
        ("AGM Admin", "AGM Tearsheet"),
        ("AGM Portal", "AGM Tearsheet"),
        ("Y&Q Client", "Y&Q Tearsheet"),
    ],
)
def test_route_level_cards_share_one_process(card, service):
    """Admin/Client/Portal cards are routes on one process, not separate services."""
    assert debug._service_control_name(card) == service


# ─────────────────────────────────────────────────────────────────────────────
# Staff/admin ports stay out of the dashboard's startup surface
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("staff_port", [8321, 8322, 8324])
def test_staff_ports_are_not_started_by_the_dashboard(staff_port):
    for service in debug.SERVICE_PORTS:
        assert staff_port not in debug.service_health_ports(service), (
            f"{service} would put manual-only staff port {staff_port} under dashboard control"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Card coverage: no card may exist without a startup decision
# ─────────────────────────────────────────────────────────────────────────────


def test_every_current_card_has_a_startup_decision():
    assert debug.validate_card_startup_coverage() == []


def test_glenn_card_has_a_launcher():
    bat = debug.SERVICE_BAT_FILES[GLENN]
    assert bat.endswith("reboot_glenn_uploader.bat")


def test_coverage_validation_catches_a_future_card_with_no_startup():
    """The check that would have caught Glenn missing from startup."""
    orphan = [{"name": "Brand New Website", "url": "http://127.0.0.1:9999/"}]
    errors = debug.validate_card_startup_coverage(cards=orphan)
    assert len(errors) == 1
    assert "Brand New Website" in errors[0]
    assert "no startup launcher" in errors[0]


def test_coverage_validation_allows_an_explicitly_manual_card(monkeypatch):
    monkeypatch.setattr(debug, "CARDS_WITHOUT_STARTUP", {"Manual Only Site"})
    orphan = [{"name": "Manual Only Site", "url": "http://127.0.0.1:9999/"}]
    assert debug.validate_card_startup_coverage(cards=orphan) == []
