# Port Migration — Step 2G Trading Dashboards Bind Results

**Date:** 2026-05-19  
**Scope:** Bind ports for four migrated Trading Dashboards services (align with `debug.py` / Manager config from Steps 2C–2D).  
**Not edited:** `debug.py`, Manager config, Cloudflare remote, GitHub, skipped services, tearsheets, non-dashboard groups.

`PORT_MIGRATION_STEP_2G_TRADING_DASHBOARDS_BLOCKED.md` was **not** created — Part 1 safety audit passed.

---

## 1. Part 1 safety audit — **PASSED**

| Check | Result |
|-------|--------|
| Active `sites` rows in `debug.py` | **28** (expected 28) |
| QuantLab Monitor → localhost / `SERVICE_PORTS` | **8103** / **8103** |
| Sector Ratio → localhost / `SERVICE_PORTS` | **8104** / **8104** |
| Almanac → localhost / `SERVICE_PORTS` | **8105** / **8105** |
| VizLab → localhost / `SERVICE_PORTS` | **8110** / **8110** |
| `Manager/service_config.py` QuantLab Dashboard | port **8103**, url `http://localhost:8103` |
| `Manager/service_config.py` Sector Ratio (BAT) | port **8104** |
| `Manager/service_config.py` Almanac Futures (BAT) | port **8105** |
| `Manager/service_config.py` VizLab (NEXTJS) | port **8110**, url `http://localhost:8110` |

No mismatches between `debug.py` and `service_config.py` for these four services.

---

## 2. Files changed

| File | Service | Bind mechanism |
|------|---------|----------------|
| `QuantLab\reboot_dashboard.bat` | QuantLab Monitor | Streamlit `--server.port` |
| `GSR\gsr.py` | Sector Ratio | Dash `app.run(..., port=...)` |
| `Almanac Futures\reboot_almanac.bat` | Almanac | CLI `--port` → `runalmanac.py` |
| `VizLab\package.json` | VizLab | `next dev` / `next start` `-p` |
| `VizLab\reboot_vizlab.bat` | VizLab | `npx next dev -p` + echo URLs |

**Inspected, not changed:** `GSR\reboot_gsr.bat` (calls `python gsr.py` only — port in `gsr.py`), `QuantLab\dashboard\app.py` (no hardcoded port; Streamlit uses CLI flag), `Almanac Futures\runalmanac.py` / `almanac\config.py` (port from `--port` arg or env default **8086**, not 8072 in code — launch uses bat `--port 8105`).

---

## 3. Exact old → new port changes

| Service | Old | New | Location |
|---------|----:|----:|----------|
| QuantLab Monitor | 8501 | 8103 | `reboot_dashboard.bat` `--server.port` |
| Sector Ratio | 8080 | 8104 | `gsr.py` `app.run(debug=True, port=...)` |
| Almanac | 8072 | 8105 | `reboot_almanac.bat` `--port` |
| VizLab | 8011 | 8110 | `package.json` `dev` and `start` scripts |
| VizLab | 8011 | 8110 | `reboot_vizlab.bat` echo lines and `npx next dev -p` |

---

## 4. Services skipped and why

| Service | Reason |
|---------|--------|
| Sector RRG | Step 2C skipped (Medium confidence / hostname mismatch) |
| Strategy Optimizer | Step 2C skipped |
| SriPNL | Step 2C skipped |
| Homepage | Step 2C skipped |
| Order Flow Website | Step 2C skipped |
| ES Options | Step 2C skipped |
| All non-dashboard groups | Out of scope for this step |

---

## 5. Old port references still remaining (bind-related files)

### Scoped project folders — `.py` / `.bat` / `package.json` (bind paths)

| Port | QuantLab | GSR | Almanac | VizLab |
|------|----------|-----|---------|--------|
| 8501 | None | — | — | — |
| 8080 | — | None | — | — |
| 8072 | — | — | None | — |
| 8011 | — | — | — | None in bind files |

**VizLab documentation only (not bind):** `README.md`, `QUICK_START.md`, `CONFIGURATION.md`, `STANDALONE_TESTING.md`, `IMPLEMENTATION_SUMMARY.md` still mention port **8011** — documentation only; not updated in this step.

**VizLab data files:** `public/demo/assets/*.json` and `public/data/**/*.json` may contain digit sequences matching old ports inside market data — **not** server bind configuration; intentionally not changed.

**Almanac `almanac/config.py`:** default port from env is **8086** when `ALMANAC_PORT` unset — different from old dashboard port 8072. Production path uses `reboot_almanac.bat --port 8105`. No change made (unclear / not the migrated 8072 literal).

**QuantLab markdown:** `dashboard/README.md`, `DASHBOARD_STATUS.md` still say **8501** — docs only.

---

## 6. New port references confirmed (bind paths)

| Port | File |
|------|------|
| 8103 | `QuantLab\reboot_dashboard.bat` |
| 8104 | `GSR\gsr.py` |
| 8105 | `Almanac Futures\reboot_almanac.bat` |
| 8110 | `VizLab\package.json` (dev + start), `VizLab\reboot_vizlab.bat` |

---

## 7. Syntax check results

| File | Result |
|------|--------|
| `GSR\gsr.py` | `python -m py_compile` → **PASS** |
| `VizLab\package.json` | `json.load` → **PASS** |
| `QuantLab\reboot_dashboard.bat` | N/A (batch) |
| `Almanac Futures\reboot_almanac.bat` | N/A (batch) |
| `VizLab\reboot_vizlab.bat` | N/A (batch) |

---

## 8. Manual restart commands

Stop any process still listening on the **old** port before restart.

**QuantLab Monitor (8103)**

```bat
cd /d "C:\Coding Projects\QuantLab"
call reboot_dashboard.bat
```

**Sector Ratio (8104)**

```bat
cd /d "C:\Coding Projects\GSR"
call reboot_gsr.bat
```

**Almanac (8105)**

```bat
cd /d "C:\Coding Projects\Almanac Futures"
call reboot_almanac.bat
```

**VizLab (8110)**

```bat
cd /d "C:\Coding Projects\VizLab"
call reboot_vizlab.bat
```

Or from `VizLab`: `npm run dev` (uses `package.json` port **8110**).

---

## 9. Manual local verification URLs

| Service | URL |
|---------|-----|
| QuantLab Monitor | http://127.0.0.1:8103 |
| Sector Ratio | http://127.0.0.1:8104 |
| Almanac | http://127.0.0.1:8105 |
| VizLab | http://127.0.0.1:8110 |

Confirm on the Service Dashboard (`debug.py`, default http://127.0.0.1:8006) that these four rows show **Online** after restart.

Public hostnames unchanged; Cloudflare tunnel file already points at new local ports for quantlab, secratio, almanac, vizlab — apply remotely when ready.

---

## 10. Safe to continue to the next group?

**Yes**, for Trading Dashboards bind layer on these four services.

**Completed migration groups so far:**

- Tearsheets (4) — Step 2F  
- Trading Dashboards (4) — Step 2G  

**Recommended next group:** Remaining Step 2C **safe** services outside tearsheets/dashboards, for example:

- Filtered Articles (8401)  
- AGM Allocation (8511), AGM CO (8512)  
- Agent Control Center (8601)  
- BTC Cycle (8801), BTC Macro Classes (8802)  
- CTA Outreach (8901), CTA Backend (8902)  
- SR3 CVOL (8701), SR3 Dashboard (8702)  

Use the same safety-check → bind-port → verify pattern per group.

**Still deferred:** 10 Step 2C **No** services (Homepage, Sector RRG, Strategy Optimizer, SriPNL, Order Flow, ES Options, TGM, Compare, Summary Engine, Trading Video Library, etc.).

---

*End of Step 2G results.*
