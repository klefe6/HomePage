# Patch: Diagnostics panel + TCP/TKP config tests

## Summary

- **Diagnostics panel** on the debug page: sitesConfig count, last config refresh time, last poll time per site, error count and last error message per site.
- **Runtime assert** in `debug.py`: when TCP Tearsheet or TKP Tearsheet are in `sites`, their `site_key` must exist in `site_by_key`.
- **Unit tests** in `tests/test_sites_config.py`: assert TCP/TKP appear in `site_by_key` and in the built sites_config (and in `/sites_config.json` response) when enabled.

---

## Root cause (original issue)

The original behaviour where **TCP could appear to “not update” or be “invisible”** while TKP did update came from **index-based mapping**:

1. **Server** built `sites_config` as a list of `{ index: i, url }` where `i` was `enumerate(sites)` (0, 1, 2, …). Row order in the template and DOM followed the same list order, so row id was `row-0`, `row-1`, …, and the **position** of TCP and TKP in the list (e.g. 13 and 14) was fixed only as long as **sites** stayed in the same order.

2. **Client** stored that list as `sitesConfig` and used `sitesConfig[i].index` to call `/check_site/<idx>` and to resolve the DOM row via `row-${index}`. So the **identity** of a service was its **numeric index** in the list, not a stable id.

3. **Consequences:**
   - Reordering **sites** in `debug.py` changed indices: what was “TCP” at index 13 could become another service, so status checks and DOM updates would target the wrong row (e.g. TCP’s row could stop being updated or another service’s row could get TCP’s status).
   - Any bug or refactor that changed the order of the list or the way indices were assigned (e.g. building config from a different iteration) could drop or mis-attach TCP/TKP without any explicit special-case for them.

So the **root cause** was: **relying on list order / numeric index as the only link between server config, API routes, and DOM**, instead of a **stable id per site**.

The fix was to introduce **stable `site_key`** (slug of name, e.g. `tcp-tearsheet`, `tkp-tearsheet`) and use it everywhere: routes, `sites_config`, DOM ids, and client state. Reordering sites no longer changes which service is TCP or TKP; the diagnostics panel and tests then help verify that TCP and TKP are present and being polled correctly.

---

## Files changed

### 1. `HomePage/templates/index.html`

- **Diagnostics panel**
  - New div `#diagnostics-panel` with `#diagnostics-content`.
  - JS state: `lastConfigRefreshTime`, `lastPollBySite`, `errorCountBySite`, `lastErrorBySite`.
  - `renderDiagnostics()`: writes sitesConfig count, last config refresh time, and per-site last poll, error count, last error (first 60 chars).
  - Updated in:
    - `checkSite`: on success set `lastPollBySite[site_key] = new Date()`; on catch increment `errorCountBySite[sk]`, set `lastErrorBySite[sk]`, and still set `lastPollBySite[sk]`.
    - `pollAllSites`: on outer catch update `errorCountBySite` and `lastErrorBySite` for that site; at end of loop call `renderDiagnostics()`.
    - Config refresh: on success set `lastConfigRefreshTime = new Date()` and call `renderDiagnostics()`.
  - `setInterval(renderDiagnostics, 5000)` so the panel refreshes every 5s.

### 2. `HomePage/debug.py`

- **Runtime assert**
  - `_assert_tcp_tkp_in_config_when_enabled()`: if `"TCP Tearsheet"` is in `sites` then `"tcp-tearsheet"` must be in `site_by_key`; same for TKP.
  - Called once at module load after `site_by_key` is built. If someone removes TCP/TKP from the list but leaves the names elsewhere, or breaks `site_key` assignment, the app fails fast at startup.

### 3. `HomePage/tests/test_sites_config.py` (new)

- **test_tcp_tkp_in_site_by_key_when_in_sites**: If TCP (resp. TKP) is in `sites` by name, `site_by_key` must contain `tcp-tearsheet` (resp. `tkp-tearsheet`).
- **test_tcp_tkp_in_built_sites_config_when_enabled**: Same condition; the list of `site_key`s built the same way as `sites_config` must include `tcp-tearsheet` / `tkp-tearsheet`.
- **test_sites_config_json_route_returns_tcp_tkp_when_enabled**: `GET /sites_config.json` returns 200 and a list whose `site_key` values include TCP/TKP when those names are in `sites`.

Run: `python -m pytest tests/test_sites_config.py -v -p no:pytest_dash` (omit `-p no:pytest_dash` if you don’t have the conflicting plugin).

---

## How to verify

1. **Diagnostics**
   - Open the debug page; scroll to the Diagnostics section.
   - Confirm “sitesConfig count” and “Last config refresh” (after first 60s refresh).
   - After a full poll cycle, each site_key should show a “lastPoll” time; any failed check should show non-zero “errors” and “lastErr”.

2. **Tests**
   - From `HomePage`:  
     `python -m pytest tests/test_sites_config.py -v -p no:pytest_dash`  
     All three tests should pass.

3. **Runtime assert**
   - Start the debug app; it should start normally. If you comment out TCP or TKP from `sites` (or break `_ensure_site_keys` so their keys are missing), the assert on load will fail.
