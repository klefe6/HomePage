"""
Unit tests for POST /api/services/metrics/compute and metrics cache.
"""

import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest

# Ensure debug module is importable
_sys_path = str(Path(__file__).resolve().parent.parent.parent)
if _sys_path not in sys.path:
    sys.path.insert(0, _sys_path)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import debug
from debug import app

# Import metrics_cache for cache tests
try:
    from metrics_cache import (
        scan_fingerprint,
        get as cache_get,
        set_ as cache_set,
        clear_memory as cache_clear_memory,
        METRICS_CACHE_TTL_SECONDS,
    )
    METRICS_CACHE_AVAILABLE = True
except ImportError:
    METRICS_CACHE_AVAILABLE = False


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture(autouse=True)
def clear_metrics_cache():
    """Clear metrics cache before each test for isolation."""
    if METRICS_CACHE_AVAILABLE:
        cache_clear_memory()
    yield
    if METRICS_CACHE_AVAILABLE:
        cache_clear_memory()


@pytest.fixture(autouse=True)
def clear_metrics_jobs():
    """Clear metrics jobs before each test for isolation."""
    debug.clear_metrics_jobs()
    yield
    debug.clear_metrics_jobs()
    time.sleep(0.5)  # Allow in-flight job threads to release semaphore


def test_compute_metrics_valid_request(client):
    """Valid request returns results for provided ids."""
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({
            'metric': 'files',
            'scope': 'ids',
            'ids': [0],
            'force_refresh': False,
        }),
        content_type='application/json',
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'results' in data
    assert 'computed_at' in data
    assert 'cache_status_by_id' in data
    assert '0' in data['results']
    assert isinstance(data['results']['0'], int)
    assert data['results']['0'] >= 0
    assert 'folder_path' not in json.dumps(data)
    assert 'C:\\' not in json.dumps(data)


def test_compute_metrics_empty_ids_rejected(client):
    """Empty ids returns 400."""
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({
            'metric': 'files',
            'scope': 'ids',
            'ids': [],
            'force_refresh': False,
        }),
        content_type='application/json',
    )
    assert resp.status_code == 400
    data = resp.get_json()
    assert 'error' in data or 'ids' in data.get('error', '').lower()


def test_compute_metrics_too_many_ids_rejected(client):
    """Too many ids returns 400."""
    ids = list(range(60))  # default max is 50
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({
            'metric': 'loc',
            'scope': 'ids',
            'ids': ids,
            'force_refresh': False,
        }),
        content_type='application/json',
    )
    assert resp.status_code == 400
    data = resp.get_json()
    assert 'error' in data
    assert 'max' in data['error'].lower() or 'many' in data['error'].lower()


def test_compute_metrics_invalid_metric_rejected(client):
    """Invalid metric returns 400."""
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({
            'metric': 'invalid',
            'scope': 'ids',
            'ids': [0],
            'force_refresh': False,
        }),
        content_type='application/json',
    )
    assert resp.status_code == 400
    data = resp.get_json()
    assert 'error' in data
    assert 'metric' in data['error'].lower()


def test_cache_miss_returns_computed_now(client):
    """First request returns cache_status computed_now."""
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0], 'force_refresh': False}),
        content_type='application/json',
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['cache_status_by_id']['0'] == 'computed_now'
    assert '0' in data['results']


def test_cache_hit_returns_fresh(client):
    """Second request for same ids returns cache_status fresh."""
    payload = {'metric': 'files', 'scope': 'ids', 'ids': [0], 'force_refresh': False}
    client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
    resp = client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['cache_status_by_id']['0'] == 'fresh'
    assert '0' in data['results']


def test_force_refresh_bypasses_cache_admin_only(client):
    """Admin with force_refresh=True gets computed_now even when cache has value."""
    payload = {'metric': 'files', 'scope': 'ids', 'ids': [0], 'force_refresh': False}
    headers = {'Content-Type': 'application/json'}
    client.post('/api/services/metrics/compute', data=json.dumps(payload), headers=headers)
    payload['force_refresh'] = True
    with patch.object(debug, 'METRICS_ADMIN_KEY', 'test-admin-key'):
        resp = client.post(
            '/api/services/metrics/compute',
            data=json.dumps(payload),
            headers={**headers, 'X-Admin-Key': 'test-admin-key'},
        )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['cache_status_by_id']['0'] == 'computed_now'


@pytest.mark.skipif(not METRICS_CACHE_AVAILABLE, reason='metrics_cache not available')
def test_ttl_expiry_returns_stale_then_recomputes(client):
    """Expired cache triggers recompute, status computed_now."""
    payload = {'metric': 'files', 'scope': 'ids', 'ids': [0], 'force_refresh': False}
    client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')

    with patch.dict('os.environ', {'METRICS_CACHE_TTL_SECONDS': '0'}):
        # Reload to pick up new TTL - complex. Instead, patch the cache get to simulate expiry.
        # Simpler: directly expire the cache entry by patching time in cache_get
        from metrics_cache import _memory_cache
        for k in list(_memory_cache.keys()):
            _memory_cache[k]['cached_at'] = 0  # Ancient timestamp

    resp = client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['cache_status_by_id']['0'] in ('stale', 'computed_now')


def test_public_never_receives_breakdown_even_if_requested(client):
    """Public requests with include_breakdown=true must not receive breakdown or paths."""
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({
            'metric': 'files',
            'scope': 'ids',
            'ids': [0],
            'include_breakdown': True,
        }),
        content_type='application/json',
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'breakdown_by_id' not in data
    resp_str = json.dumps(data)
    assert 'excluded_totals' not in resp_str
    assert 'top_contributors' not in resp_str


def test_public_force_refresh_ignored(client):
    """Public requests with force_refresh=true are ignored; cache is used."""
    payload = {'metric': 'files', 'scope': 'ids', 'ids': [0], 'force_refresh': True}
    client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
    resp = client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
    assert resp.status_code == 200
    data = resp.get_json()
    # Without admin key, force_refresh is ignored; second request should hit cache
    assert data['cache_status_by_id']['0'] == 'fresh'


def test_admin_with_include_breakdown_receives_breakdown(client):
    """Admin with include_breakdown=true receives excluded_totals and top_contributors."""
    with patch.object(debug, 'METRICS_ADMIN_KEY', 'test-admin-key'):
        resp = client.post(
            '/api/services/metrics/compute',
            data=json.dumps({
                'metric': 'files',
                'scope': 'ids',
                'ids': [0],
                'include_breakdown': True,
            }),
            content_type='application/json',
            headers={'X-Admin-Key': 'test-admin-key'},
        )
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'breakdown_by_id' in data
    assert '0' in data['breakdown_by_id']
    b = data['breakdown_by_id']['0']
    assert 'excluded_totals' in b
    assert 'top_contributors' in b
    assert isinstance(b['excluded_totals'], dict)
    assert isinstance(b['top_contributors'], list)
    for key in ('binary', 'too_large', 'pattern', 'extension', 'deduped_symlinks'):
        assert key in b['excluded_totals']


def test_public_response_contains_only_aggregates(client):
    """Public response has only results (numbers), computed_at, cache_status_by_id."""
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({'metric': 'loc', 'scope': 'ids', 'ids': [0]}),
        content_type='application/json',
    )
    assert resp.status_code == 200
    data = resp.get_json()
    allowed_keys = {'results', 'computed_at', 'cache_status_by_id'}
    assert set(data.keys()) <= allowed_keys
    assert isinstance(data['results']['0'], (int, float))


def test_scripts_excluded_by_default():
    """Default config excludes scripts/; files in scripts/ are not counted."""
    from metrics_scan_config import load_config
    import tempfile
    from pathlib import Path

    cfg = load_config()
    assert "scripts" in cfg["excluded_dirs"], "scripts must be in default excluded_dirs"

    from summary.scan_metrics import scan_directory
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "src").mkdir()
        (Path(tmp) / "src" / "main.py").write_text("x = 1\n", encoding="utf-8")
        (Path(tmp) / "scripts").mkdir()
        (Path(tmp) / "scripts" / "deploy.sh").write_text("#!/bin/bash\necho done\n", encoding="utf-8")
        result = scan_directory(
            tmp,
            max_file_bytes=cfg["max_file_bytes"],
            ignore_dirs=cfg["excluded_dirs"],
            excluded_patterns=cfg["excluded_globs"],
        )
        assert result.file_count == 1, "scripts/ should be excluded; only src/main.py counted"
        assert result.loc_total == 1


def test_config_change_invalidates_fingerprint_and_cache(client):
    """Changing config produces different fingerprint; cache miss and recompute."""
    if not METRICS_CACHE_AVAILABLE:
        pytest.skip("metrics_cache not available")
    payload = {'metric': 'files', 'scope': 'ids', 'ids': [0], 'force_refresh': False}
    client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
    resp = client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
    assert resp.status_code == 200
    assert resp.get_json()['cache_status_by_id']['0'] == 'fresh'

    # Patch config to different excluded_dirs -> different fingerprint -> cache miss
    orig = debug._METRICS_SCAN_CONFIG.copy()
    try:
        debug._METRICS_SCAN_CONFIG = {
            **orig,
            "excluded_dirs": orig["excluded_dirs"] | frozenset({"extra_exclude"}),
        }
        resp2 = client.post('/api/services/metrics/compute', data=json.dumps(payload), content_type='application/json')
        assert resp2.status_code == 200
        assert resp2.get_json()['cache_status_by_id']['0'] == 'computed_now'
    finally:
        debug._METRICS_SCAN_CONFIG = orig


def test_public_include_scripts_ignored(client):
    """Public requests with include_scripts=true are ignored; scripts remain excluded."""
    resp = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({
            'metric': 'files',
            'scope': 'ids',
            'ids': [0],
            'include_scripts': True,
        }),
        content_type='application/json',
    )
    assert resp.status_code == 200
    # Same result as without include_scripts (public cannot enable it)
    files = resp.get_json()['results']['0']
    resp2 = client.post(
        '/api/services/metrics/compute',
        data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0]}),
        content_type='application/json',
    )
    assert resp2.get_json()['results']['0'] == files


def test_include_scripts_fingerprint_separation(client):
    """include_scripts changes fingerprint; cached results do not mix."""
    if not METRICS_CACHE_AVAILABLE:
        pytest.skip("metrics_cache not available")
    with patch.object(debug, 'METRICS_ADMIN_KEY', 'test-admin-key'):
        headers = {'Content-Type': 'application/json', 'X-Admin-Key': 'test-admin-key'}
        # Compute without include_scripts, cache it
        r1 = client.post(
            '/api/services/metrics/compute',
            data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0]}),
            headers=headers,
        )
        assert r1.status_code == 200
        files_default = r1.get_json()['results']['0']
        # Second request hits cache
        r2 = client.post(
            '/api/services/metrics/compute',
            data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0]}),
            headers=headers,
        )
        assert r2.get_json()['cache_status_by_id']['0'] == 'fresh'

        # With include_scripts=true, different fingerprint -> cache miss, recompute
        r3 = client.post(
            '/api/services/metrics/compute',
            data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0], 'include_scripts': True}),
            headers=headers,
        )
        assert r3.status_code == 200
        assert r3.get_json()['cache_status_by_id']['0'] == 'computed_now'
        files_with_scripts = r3.get_json()['results']['0']
        # If service 0 has scripts/, files_with_scripts >= files_default
        assert isinstance(files_with_scripts, int)
        assert files_with_scripts >= 0

        # Fingerprints must differ when include_scripts changes ignore_dirs
        cfg = debug._METRICS_SCAN_CONFIG
        fp_default = scan_fingerprint(
            "/some/path",
            cfg["max_file_bytes"],
            cfg["excluded_dirs"],
            cfg["excluded_globs"],
            False,
        )
        fp_include_scripts = scan_fingerprint(
            "/some/path",
            cfg["max_file_bytes"],
            cfg["excluded_dirs"] - frozenset({"scripts"}),
            cfg["excluded_globs"],
            False,
        )
        assert fp_default != fp_include_scripts


def test_metrics_job_lifecycle(client):
    """POST jobs creates job, GET returns status and results, job completes."""
    resp = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0]}),
        content_type='application/json',
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'job_id' in data
    job_id = data['job_id']

    for _ in range(100):
        r = client.get(f'/api/services/metrics/jobs/{job_id}')
        assert r.status_code == 200
        j = r.get_json()
        assert j['job_id'] == job_id
        assert j['status'] in ('pending', 'running', 'completed')
        assert 0 <= j['progress'] <= 100
        assert 'results' in j
        if j['status'] == 'completed':
            assert j['progress'] == 100
            assert '0' in j['results']
            assert isinstance(j['results']['0'], int)
            break
        time.sleep(0.05)
    else:
        pytest.fail('Job did not complete within 5s')


def test_metrics_job_dedupe(client):
    """Identical requests (same metric, ids, options) return same job_id."""
    payload = {'metric': 'loc', 'scope': 'ids', 'ids': [0, 1]}
    r1 = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps(payload),
        content_type='application/json',
    )
    assert r1.status_code == 200
    job_id_1 = r1.get_json()['job_id']

    r2 = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps(payload),
        content_type='application/json',
    )
    assert r2.status_code == 200
    job_id_2 = r2.get_json()['job_id']
    assert job_id_1 == job_id_2, 'Dedupe should return same job_id for identical request'

    for _ in range(100):
        j = client.get(f'/api/services/metrics/jobs/{job_id_1}').get_json()
        if j['status'] == 'completed':
            break
        time.sleep(0.05)


def test_metrics_job_different_ids_different_jobs(client):
    """Different ids produce different jobs (no dedupe)."""
    r1 = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0]}),
        content_type='application/json',
    )
    r2 = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [1]}),
        content_type='application/json',
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.get_json()['job_id'] != r2.get_json()['job_id']
    for jid in [r1.get_json()['job_id'], r2.get_json()['job_id']]:
        for _ in range(50):
            if client.get(f'/api/services/metrics/jobs/{jid}').get_json()['status'] == 'completed':
                break
            time.sleep(0.05)


def test_metrics_job_validation(client):
    """POST jobs validates metric, scope, ids."""
    r = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps({'metric': 'bad', 'scope': 'ids', 'ids': [0]}),
        content_type='application/json',
    )
    assert r.status_code == 400
    r = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': []}),
        content_type='application/json',
    )
    assert r.status_code == 400


def test_get_job_public_no_breakdown_leakage(client):
    """Public GET of job (created by admin with breakdown) must not receive breakdown."""
    with patch.object(debug, 'METRICS_ADMIN_KEY', 'test-admin-key'):
        r = client.post(
            '/api/services/metrics/jobs',
            data=json.dumps({
                'metric': 'files', 'scope': 'ids', 'ids': [0],
                'include_breakdown': True,
            }),
            content_type='application/json',
            headers={'X-Admin-Key': 'test-admin-key'},
        )
    assert r.status_code == 200
    job_id = r.get_json()['job_id']
    for _ in range(100):
        get_resp = client.get(f'/api/services/metrics/jobs/{job_id}')
        j = get_resp.get_json()
        assert 'breakdown_by_id' not in j
        if j['status'] == 'completed':
            break
        time.sleep(0.05)


def test_scan_fingerprint_empty_and_invalid_path():
    """scan_fingerprint must not raise on empty or invalid path."""
    if not METRICS_CACHE_AVAILABLE:
        pytest.skip("metrics_cache not available")
    fp_empty = scan_fingerprint("", 5_000_000, frozenset(), (), False)
    assert isinstance(fp_empty, str) and len(fp_empty) == 32
    fp_nonexistent = scan_fingerprint("/nonexistent/path/xyz", 5_000_000, frozenset(), (), False)
    assert isinstance(fp_nonexistent, str) and len(fp_nonexistent) == 32


def test_job_dedupe_include_breakdown_separate(client):
    """Jobs with include_breakdown differ from without; different job_ids."""
    with patch.object(debug, 'METRICS_ADMIN_KEY', 'test-admin-key'):
        headers = {'Content-Type': 'application/json', 'X-Admin-Key': 'test-admin-key'}
        r1 = client.post(
            '/api/services/metrics/jobs',
            data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0]}),
            headers=headers,
        )
        r2 = client.post(
            '/api/services/metrics/jobs',
            data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0], 'include_breakdown': True}),
            headers=headers,
        )
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.get_json()['job_id'] != r2.get_json()['job_id']


def test_metrics_job_not_found(client):
    """GET nonexistent job returns 404."""
    r = client.get('/api/services/metrics/jobs/nonexistent')
    assert r.status_code == 404


def test_metrics_job_partial_results_and_progress(client):
    """GET job returns partial results and progress during run."""
    resp = client.post(
        '/api/services/metrics/jobs',
        data=json.dumps({'metric': 'files', 'scope': 'ids', 'ids': [0, 1, 2]}),
        content_type='application/json',
    )
    assert resp.status_code == 200
    job_id = resp.get_json()['job_id']

    progress_seen = []
    for _ in range(150):
        r = client.get(f'/api/services/metrics/jobs/{job_id}')
        j = r.get_json()
        progress_seen.append(j['progress'])
        if j['status'] == 'completed':
            assert j['progress'] == 100
            assert len(j['results']) >= 1
            assert any(p in (0, 25, 50, 75, 100) for p in progress_seen)
            break
        time.sleep(0.03)
    else:
        pytest.fail('Job did not complete')


@pytest.mark.skipif(not METRICS_CACHE_AVAILABLE, reason='metrics_cache not available')
def test_fingerprint_invalidation():
    """Different scan params produce different fingerprints; same params same fp."""
    fp1 = scan_fingerprint('/path/a', 5_000_000, frozenset({'node_modules'}), ('*.min.js',), False)
    fp2 = scan_fingerprint('/path/a', 5_000_000, frozenset({'node_modules'}), ('*.min.js',), False)
    assert fp1 == fp2

    fp3 = scan_fingerprint('/path/b', 5_000_000, frozenset({'node_modules'}), ('*.min.js',), False)
    assert fp1 != fp3

    fp4 = scan_fingerprint('/path/a', 10_000_000, frozenset({'node_modules'}), ('*.min.js',), False)
    assert fp1 != fp4

    fp5 = scan_fingerprint('/path/a', 5_000_000, frozenset(), ('*.min.js',), False)
    assert fp1 != fp5
