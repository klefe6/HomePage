"""
Unit tests for tearsheet quick-nav cards on the debug dashboard.
"""

import sys
from pathlib import Path

import pytest

_parent = Path(__file__).resolve().parent.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

import debug
from debug import TEARSHEET_NAV_GROUPS, app


@pytest.fixture
def client():
    return app.test_client()


def _card_counts():
    counts = {}
    for group in TEARSHEET_NAV_GROUPS:
        counts[group["program"]] = len(group["cards"])
    return counts


def test_tearsheet_nav_card_counts():
    counts = _card_counts()
    assert counts == {"TKP": 2, "TCP": 2, "AGM": 3, "Y&Q": 1, "Glenn Uploader": 1}


def test_tearsheet_nav_required_fields():
    for group in TEARSHEET_NAV_GROUPS:
        assert group["program"]
        for card in group["cards"]:
            assert card["mode"]
            assert card["local_url"].startswith("http://127.0.0.1:")
            assert card["public_url"].startswith("https://")


def test_index_includes_tearsheets_section(client):
    r = client.get("/", headers={"Authorization": "Basic a2trOmtr"})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Tearsheets" in html
    assert "http://127.0.0.1:8301/" in html
    assert "https://agm-portal.hcresearch.ltd" in html
    assert "https://uploader.hcresearch.ltd" in html
