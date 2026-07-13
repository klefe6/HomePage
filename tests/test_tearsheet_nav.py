"""
Unit tests for tearsheet route cards on the debug dashboard.
"""

import sys
from pathlib import Path

import pytest

_parent = Path(__file__).resolve().parent.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

from debug import (
    DASHBOARD_GROUP_TEARSHEETS,
    DASHBOARD_GROUP_OTHER,
    _PRIMARY_TEARSHEET_SITES,
    _OTHER_SITES,
    app,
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
