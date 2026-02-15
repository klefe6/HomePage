"""
Unit tests for sites_config: ensure TCP and TKP appear in built config when enabled.

Purpose: Guard against regressions where reordering or index-based logic
drops TCP/TKP from the config (original root cause: fragile index-based mapping).
"""

import sys
from pathlib import Path

import pytest

# Ensure parent is on path for debug import
_parent = Path(__file__).resolve().parent.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

import debug
from debug import app, site_by_key, sites


@pytest.fixture
def client():
    return app.test_client()


def _built_sites_config_site_keys():
    """Return list of site_key from the same structure used by /sites_config.json and embed."""
    return [s["site_key"] for s in sites]


def test_tcp_tkp_in_site_by_key_when_in_sites():
    """When TCP Tearsheet and TKP Tearsheet are in sites, they must be in site_by_key."""
    names = {s["name"] for s in sites}
    if "TCP Tearsheet" in names:
        assert "tcp-tearsheet" in site_by_key, "TCP Tearsheet must map to site_key tcp-tearsheet"
    if "TKP Tearsheet" in names:
        assert "tkp-tearsheet" in site_by_key, "TKP Tearsheet must map to site_key tkp-tearsheet"


def test_tcp_tkp_in_built_sites_config_when_enabled():
    """When TCP/TKP are enabled (in sites list), they appear in the built sites_config shape."""
    config_keys = _built_sites_config_site_keys()
    names = {s["name"] for s in sites}
    if "TCP Tearsheet" in names:
        assert "tcp-tearsheet" in config_keys, "sites_config must include tcp-tearsheet when TCP Tearsheet is enabled"
    if "TKP Tearsheet" in names:
        assert "tkp-tearsheet" in config_keys, "sites_config must include tkp-tearsheet when TKP Tearsheet is enabled"


def test_sites_config_json_route_returns_tcp_tkp_when_enabled(client):
    """GET /sites_config.json returns entries for TCP and TKP when they are in sites."""
    r = client.get("/sites_config.json")
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data, list)
    keys = [e["site_key"] for e in data]
    names = {s["name"] for s in sites}
    if "TCP Tearsheet" in names:
        assert "tcp-tearsheet" in keys
    if "TKP Tearsheet" in names:
        assert "tkp-tearsheet" in keys
