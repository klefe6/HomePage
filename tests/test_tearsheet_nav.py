"""
Unit tests for tearsheet route cards on the debug dashboard.
"""

import sys
from pathlib import Path

import pytest

_parent = Path(__file__).resolve().parent.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

import os

import debug
from debug import (
    DASHBOARD_GROUP_TEARSHEETS,
    DASHBOARD_GROUP_OTHER,
    _PRIMARY_TEARSHEET_SITES,
    _OTHER_SITES,
    _SERVICE_CONTROL_ALIASES,
    _dedupe_down_sites_by_control,
    _service_ports,
    SERVICE_BAT_FILES,
    SERVICE_FOLDERS,
    SERVICE_HEALTH_URLS,
    SERVICE_PORT_GROUPS,
    SERVICE_PORTS,
    app,
    check_site_health,
    site_by_key,
    sites,
)


@pytest.fixture
def client():
    return app.test_client()


def test_primary_tearsheet_card_names():
    names = [s["name"] for s in _PRIMARY_TEARSHEET_SITES]
    assert names == [
        "TKP Client",
        "TKP Admin",
        "TCP Client",
        "TCP Admin",
        "AGM Client",
        "AGM Admin",
        "AGM Portal",
        "Y&Q Client",
        "Glenn Uploader",
    ]


def test_no_legacy_single_route_tearsheets_in_other_group():
    other_names = {s["name"] for s in _OTHER_SITES}
    assert "TKP Tearsheet" not in other_names
    assert "TCP Tearsheet" not in other_names
    assert "AGM Tearsheet" not in other_names
    assert "Y&Q Tearsheet" not in other_names


def test_dashboard_groups():
    tearsheet_count = sum(
        1 for s in sites if s.get("dashboard_group") == DASHBOARD_GROUP_TEARSHEETS
    )
    other_count = len(sites) - tearsheet_count
    assert tearsheet_count == 9
    assert other_count == len(_OTHER_SITES)


def test_glenn_uploader_service_control_config():
    name = "Glenn Uploader"
    assert SERVICE_PORTS[name] == 5173
    bat = SERVICE_BAT_FILES[name]
    assert bat.endswith(r"Tearsheet Generator\reboot_glenn_uploader.bat")
    assert os.path.isfile(bat)
    folder = SERVICE_FOLDERS[name]
    assert folder.endswith(r"Tearsheet Generator\uploader")
    assert os.path.isdir(folder)


def test_agm_cards_alias_one_shared_process():
    """AGM Client/Admin/Portal are routes on ONE mp_ts.py process (port 8304)."""
    for card in ("AGM Client", "AGM Admin", "AGM Portal"):
        assert _SERVICE_CONTROL_ALIASES[card] == "AGM Tearsheet"
        assert SERVICE_PORTS[card] == 8304
        assert SERVICE_BAT_FILES[card].endswith(
            r"live-deploy-main\reboot_mp_ts.bat"
        )
    assert os.path.isfile(SERVICE_BAT_FILES["AGM Tearsheet"])
    assert "live-deploy-main" in SERVICE_BAT_FILES["AGM Tearsheet"]
    assert "live-deploy-main" in SERVICE_FOLDERS["AGM Tearsheet"]


def test_tkp_tcp_fleet_launchers_use_live_deploy_runtime():
    for name in ("TKP Tearsheet", "TCP Tearsheet", "AGM Tearsheet"):
        bat = SERVICE_BAT_FILES[name]
        assert os.path.isfile(bat)
        assert r"live-deploy-main" in bat
        folder = SERVICE_FOLDERS[name]
        assert r"live-deploy-main" in folder
    assert SERVICE_BAT_FILES["TKP Tearsheet"].endswith(r"reboot_tkp_ts.bat")
    assert SERVICE_BAT_FILES["TCP Tearsheet"].endswith(r"reboot_tcp_ts.bat")
    dirty = os.path.normpath(r"C:\Coding Projects\Tearsheet Generator")
    assert os.path.normpath(debug._TEARSHEET_RUNTIME_ROOT) != dirty


def test_tkp_tcp_yq_alias_cards_share_parent_ports():
    expected = {
        "TKP Client": 8301,
        "TKP Admin": 8301,
        "TCP Client": 8302,
        "TCP Admin": 8302,
        "Y&Q Client": 8303,
    }
    for card, port in expected.items():
        assert SERVICE_PORTS[card] == port


def test_glenn_uploader_composite_port_group():
    assert SERVICE_PORT_GROUPS["Glenn Uploader"] == [5173, 8091]
    assert _service_ports("Glenn Uploader") == [5173, 8091]
    # Non-composite services resolve to their single port.
    assert _service_ports("AGM Tearsheet") == [8304]
    urls = SERVICE_HEALTH_URLS["Glenn Uploader"]
    assert "http://127.0.0.1:8091/health" in urls
    assert "http://127.0.0.1:5173/" in urls


def test_check_site_health_requires_all_composite_endpoints(monkeypatch):
    """Glenn Uploader must NOT report Online when only the Vite frontend answers."""
    def fake_check(service, url, timeout=5.0, retries=3):
        return ("Online", "ok") if "5173" in url else ("Offline", "Connection refused")

    monkeypatch.setattr(debug, "check_service_health", fake_check)
    site = {"name": "Glenn Uploader", "localhost_url": "http://127.0.0.1:5173/"}
    status, reason = check_site_health(site)
    assert status == "Offline"
    assert "8091" in reason


def test_check_site_health_online_when_all_composite_endpoints_up(monkeypatch):
    monkeypatch.setattr(
        debug, "check_service_health", lambda *a, **k: ("Online", "HTTP 200 OK")
    )
    site = {"name": "Glenn Uploader", "localhost_url": "http://127.0.0.1:5173/"}
    status, _reason = check_site_health(site)
    assert status == "Online"


def test_restart_down_dedupes_alias_cards():
    """Three down AGM cards must queue exactly one reboot of AGM Tearsheet."""
    down = [
        (site_by_key["agm-client"], "Offline", "refused"),
        (site_by_key["agm-admin"], "Offline", "refused"),
        (site_by_key["agm-portal"], "Offline", "refused"),
        (site_by_key["glenn-uploader"], "Offline", "refused"),
    ]
    deduped = _dedupe_down_sites_by_control(down)
    names = [site["name"] for site, _h, _r in deduped]
    assert names == ["AGM Client", "Glenn Uploader"]


def test_kill_skips_stale_saved_pid(monkeypatch):
    """A stale/recycled saved PID must be discarded, never killed."""
    deleted = []
    monkeypatch.setattr(debug, "kill_process_by_port", lambda p: (True, [111]))
    monkeypatch.setattr(debug, "load_pid", lambda name: 222)
    monkeypatch.setattr(debug, "delete_pid", lambda name: deleted.append(name) or True)
    monkeypatch.setattr(debug, "_pid_belongs_to_service", lambda pid, name: False)
    killed, method = debug._kill_service_processes("AGM Tearsheet", [8304])
    assert killed == [111]
    assert deleted == ["AGM Tearsheet"]
    assert method == "port-based"


def test_kill_includes_validated_saved_pid(monkeypatch):
    import service_launcher_utils

    monkeypatch.setattr(debug, "kill_process_by_port", lambda p: (False, []))
    monkeypatch.setattr(debug, "load_pid", lambda name: 333)
    monkeypatch.setattr(debug, "delete_pid", lambda name: True)
    monkeypatch.setattr(debug, "_pid_belongs_to_service", lambda pid, name: True)
    monkeypatch.setattr(service_launcher_utils, "kill_process_tree", lambda pid: True)
    killed, _method = debug._kill_service_processes("AGM Tearsheet", [8304])
    assert killed == [333]


def test_pid_belongs_to_service_rejects_foreign_process():
    """The pytest process itself must never validate as a tearsheet service."""
    assert debug._pid_belongs_to_service(os.getpid(), "AGM Tearsheet") is False


def test_index_renders_grouped_service_cards(client):
    r = client.get("/", headers={"Authorization": "Basic a2trOmtr"})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert 'id="tearsheets-heading">Tearsheets<' in html
    assert 'id="other-websites-heading">Other Websites<' in html
    assert "tearsheets-section" not in html
    assert 'class="ts-card"' not in html
    for title in ("TKP Client", "TKP Admin", "AGM Portal", "Glenn Uploader"):
        assert title in html
    assert "Y&amp;Q Client" in html or "Y&Q Client" in html
    assert "TKP Tearsheet" not in html
    assert "https://uploader.hcresearch.ltd" in html
    assert site_by_key["tkp-client"]["name"] == "TKP Client"
    assert site_by_key["glenn-uploader"]["name"] == "Glenn Uploader"
