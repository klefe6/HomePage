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
    """Primary route-level TKP/TCP cards must be in site_by_key."""
    names = {s["name"] for s in sites}
    if "TKP Client" in names:
        assert "tkp-client" in site_by_key, "TKP Client must map to site_key tkp-client"
    if "TCP Client" in names:
        assert "tcp-client" in site_by_key, "TCP Client must map to site_key tcp-client"


def test_tcp_tkp_in_built_sites_config_when_enabled():
    """When TKP/TCP client cards are enabled, they appear in the built sites_config shape."""
    config_keys = _built_sites_config_site_keys()
    names = {s["name"] for s in sites}
    if "TCP Client" in names:
        assert "tcp-client" in config_keys, "sites_config must include tcp-client when TCP Client is enabled"
    if "TKP Client" in names:
        assert "tkp-client" in config_keys, "sites_config must include tkp-client when TKP Client is enabled"


def test_sites_config_json_route_returns_tcp_tkp_when_enabled(client):
    """GET /sites_config.json returns entries for TKP/TCP client cards when enabled."""
    r = client.get("/sites_config.json", headers={"Authorization": "Basic a2trOmtr"})
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data, list)
    keys = [e["site_key"] for e in data]
    names = {s["name"] for s in sites}
    if "TCP Client" in names:
        assert "tcp-client" in keys
    if "TKP Client" in names:
        assert "tkp-client" in keys
