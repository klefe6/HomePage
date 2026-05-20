# Restart Down Only — implementation results

## 1. Files changed

| File | Change |
|------|--------|
| `debug.py` | Extracted `_reboot_service_internal()`, added `POST /restart_down_services`, thin `reboot_service()` wrapper. |
| `templates/index.html` | Renamed top refresh control to **Refresh Status**, added **Restart Down Only** button, confirmation + result toast, long-timeout fetch for bulk POST. |

## 2. Existing behavior found

- **Top bar “Refresh”** (`#refresh-btn`): called **`pollAllSites()`** only. That function uses **`/check_site/<site_key>`** in parallel (`pool` + `checkSite`) to refresh HTTP health status on each card. **It did not call `reboot_service` or start any batch reboot.**
- **Per-card Reboot**: `POST /reboot_service/<site_key>` with full kill + launch logic in **`reboot_service()`** in `debug.py`.
- **No** existing “Reboot All” or “Restart All” bulk control was found in the template; the only ambiguous label was **“Refresh”**, which was status-only.

## 3. New behavior implemented

1. **`Refresh Status`** (same code path as before): runs **`pollAllSites()`** — status checks only, no restarts.
2. **`Restart Down Only`**:  
   - Browser **`confirm()`** with the exact copy: *“Restart only currently down services? Healthy services will be skipped.”*  
   - Then **`await pollAllSites()`** so the UI gets a fresh pass before the server run (server still re-checks; this does not grant trust to the client).  
   - Then **`POST /restart_down_services`** with a **20-minute** client timeout (sequential reboots, especially Docker waits, can be slow).  
   - Toast summarizes **restarted**, **skipped (online)**, **skipped (health check error)**, **failed**.  
   - Final **`pollAllSites()`** to refresh the grid.

## 4. Backend endpoint

**New:** `POST /restart_down_services`  

- **No request body required.**  
- For each entry in the server’s **`sites`** list: runs **`check_service_health()`** (same stack as `/check_site`).  
- **Online** → append to **`skipped_online`**, log skip, **no reboot**.  
- **Health check raises** → append to **`skipped_unknown`**, log warning, **no reboot**.  
- **Any non-`Online` result** (today this is **`Offline`** from `check_service_health`) → calls **`_reboot_service_internal(site_key)`**; success → **`restarted`**, failure → **`errors`**.  
- Response JSON:

```json
{
  "success": true,
  "restarted": [ { "site_key", "name", "success", "http_status", "error", "message", "docker_error" } ],
  "skipped_online": [ { "site_key", "name", "health", "reason" } ],
  "skipped_unknown": [ { "site_key", "name", "error" } ],
  "errors": [ { ... same shape as restarted on failure ... } ]
}
```

**Refactored:** `POST /reboot_service/<site_key>` now delegates to **`_reboot_service_internal()`** so bulk and single paths share one implementation.

## 5. Frontend button labels

| Control | Label / title |
|---------|----------------|
| `#refresh-btn` | **Refresh Status** — title explains HTTP re-check only, no restart. |
| `#restart-down-btn` | **Restart Down Only** — title explains server re-check then reboot only for failed checks. |
| Card overflow menu | **Refresh status** (unchanged) — still per-card status only. |

## 6. Statuses treated as restart-eligible

Server uses **`check_service_health()`** outcomes:

- **Restart:** anything that is **not** equal to **`Online`** (case-insensitive), after a successful health call — in practice **`Offline`** today, including timeouts and HTTP failures folded into that tuple by the existing checker.

## 7. Statuses skipped (no reboot)

- **`Online`** (healthy after check) → **`skipped_online`**.  
- **Health check threw an exception** → **`skipped_unknown`** (conservative: do not restart when status could not be determined).  
- **Client UI-only states** (`checking`, `starting`) are **not** sent to the server; the server always runs a fresh check.

## 8. Validation results

| Check | Result |
|-------|--------|
| `python -m py_compile debug.py` | **Pass** |
| `node --check` on extracted dashboard IIFE | **Pass** |

## 9. How to test safely

1. Start the Service Dashboard (`debug.py`) as you normally do.  
2. Open the home page; confirm **Refresh Status** only updates badges (watch network: `/check_site/...` only).  
3. Ensure **at least one** service is **online** and **at least one** is **offline** (or stop one test service).  
4. Click **Restart Down Only**, accept the confirm dialog.  
5. In server logs, grep **`[restart_down]`**: you should see **skip healthy** for online services and **rebooting non-online** only for down ones.  
6. Confirm the completion toast: **Skipped (online)** ≥ 1 when something stayed up; **Restarted** only lists services that were down.  
7. Optionally hit **`POST /restart_down_services`** with `curl` when all sites are up: **`restarted`** should be empty and **`skipped_online`** should equal site count.

## Manual test plan (checklist)

1. [ ] Have at least one known **online** service.  
2. [ ] Have at least one known **offline** service.  
3. [ ] Click **Restart Down Only** and confirm the dialog.  
4. [ ] Confirm only **offline** (non-online) services were rebooted (logs + toast + post-run health).  
5. [ ] Confirm **online** services appear under skipped / were not restarted.  
6. [ ] Confirm the toast lists **restarted** and **skipped** counts (and failures if any).  
7. [ ] Click **Refresh Status** and confirm **no** `POST /restart_down_services` or `/reboot_service/` traffic.

## Limitations

- Bulk run is **sequential**; many Docker-backed services can take **several minutes** total (client timeout set to **20 minutes**).  
- **`skipped_unknown`** is rare unless `check_service_health` raises.  
- Restart eligibility is tied to the **same health semantics** as the dashboard (HTTP check to `localhost_url` or public `url`).
