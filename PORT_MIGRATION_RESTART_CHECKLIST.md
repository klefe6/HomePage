# Port Migration — Restart & Verification Checklist (Safe To Change = Yes)

**Date:** 2026-05-19  
**Purpose:** After bind migration (Steps 2F–2M), restart and verify the **18** **Safe To Change = Yes** services in **small waves**. Do **not** migrate more ports in this step.

**Conventions**

- **Base path:** `C:\Coding Projects` (adjust if your workspace root differs).
- **Verification:** Prefer **`http://127.0.0.1:<port>`** (matches `debug.py` `localhost_url` and avoids some `localhost` / IPv6 quirks on Windows).
- **Service Dashboard:** `HomePage\debug.py` (typically **http://127.0.0.1:8006**) — use **Reboot** / health where available after each wave.
- **This document does not start or stop processes** — it is an operator checklist only.

---

## Wave 1 — Tearsheets

Complete and verify this wave before starting Wave 2.

| Service | Port | Restart command (known) | Verification URL | Expected result |
|---------|-----:|---------------------------|-------------------|-----------------|
| **TKP Tearsheet** | 8301 | `cd /d "C:\Coding Projects\Tearsheet Generator"` then `call reboot_tkp_ts.bat` | http://127.0.0.1:8301 | Dash UI loads (HTTP 200). |
| **TCP Tearsheet** | 8302 | `cd /d "C:\Coding Projects\Tearsheet Generator"` then `call reboot_tcp_ts.bat` | http://127.0.0.1:8302 | Dash UI loads (HTTP 200). |
| **Y&Q Tearsheet** | 8303 | `cd /d "C:\Coding Projects\Tearsheet Generator"` then `call reboot_yq_ts.bat` | http://127.0.0.1:8303 | Dash UI loads (HTTP 200). |
| **Momentum Pacer Tearsheet** | 8304 | `cd /d "C:\Coding Projects\Tearsheet Generator"` then `call reboot_mp_ts.bat` | http://127.0.0.1:8304 | Dash UI loads (HTTP 200). |

**If the port is already occupied**

- Confirm it is the **correct** app (same service) using Task Manager or `Get-NetTCPConnection -LocalPort <port>` (read-only). If it is the tearsheet you want running, **skip restart** and only run verification.
- If it is a **stale** or **wrong** process: prefer closing that app’s **console window** or using the **Service Dashboard** reboot for that site before rerunning the bat.

**If HTTP fails**

- Wait up to **2 minutes** (first Dash compile can be slow).
- Read the **service console** for tracebacks (missing venv, import errors).
- Confirm you used **127.0.0.1** (not an old bookmark port).

---

## Wave 2 — Trading dashboards

| Service | Port | Restart command (known) | Verification URL | Expected result |
|---------|-----:|---------------------------|-------------------|-----------------|
| **QuantLab Monitor** | 8103 | `cd /d "C:\Coding Projects\QuantLab"` then `call reboot_dashboard.bat` | http://127.0.0.1:8103 | Streamlit UI loads (HTTP 200). |
| **Sector Ratio** | 8104 | `cd /d "C:\Coding Projects\GSR"` then `call reboot_gsr.bat` | http://127.0.0.1:8104 | Dash UI loads (HTTP 200). |
| **Almanac** | 8105 | `cd /d "C:\Coding Projects\Almanac Futures"` then `call reboot_almanac.bat` | http://127.0.0.1:8105 | Dash UI loads (HTTP 200). |
| **VizLab** | 8110 | `cd /d "C:\Coding Projects\VizLab"` then `call reboot_vizlab.bat` | http://127.0.0.1:8110 | Next.js dev UI loads (HTTP 200). |

**If the port is already occupied / HTTP fails** — same pattern as Wave 1 (confirm owner, prefer graceful stop, allow compile warm-up; VizLab/Next may need **30–60 s** first compile).

---

## Wave 3 — Content and AGM

| Service | Port | Restart command (known) | Verification URL | Expected result |
|---------|-----:|---------------------------|-------------------|-----------------|
| **Filtered Articles** | 8401 | `cd /d "C:\Coding Projects\TWIFO_Sharing"` then `call reboot_twifo.bat` | http://127.0.0.1:8401 | Flask app responds (HTTP 200). |
| **AGM Allocation** | 8511 | `cd /d "C:\Coding Projects\AGM_Allocation"` then `call reboot_agm_allocation.bat` | http://127.0.0.1:8511 | Flask UI loads (HTTP 200). |
| **AGM CO** | 8512 | `cd /d "C:\Coding Projects\AGM CO"` then `call reboot_agm_co.bat` | http://127.0.0.1:8512/health | Plain **`ok`** body (HTTP 200); main site uses Basic Auth. |

**If the port is already occupied / HTTP fails** — same as prior waves. For **AGM CO**, a **401** on `/` (not `/health`) can be normal — use **`/health`** for a quick check.

---

## Wave 4 — Already partly live apps (re-verify after migration)

These were **listening with HTTP 200** during the stabilization audit **at that snapshot**; still verify after any reboot or machine change.

| Service | Port | Restart command (known) | Verification URL | Expected result |
|---------|-----:|---------------------------|-------------------|-----------------|
| **BTC Cycle Analysis** | 8801 | `cd /d "C:\Coding Projects\BTCAnalysis"` then `call start_btc_analysis.bat` | http://127.0.0.1:8801 | Vite dev page loads (HTTP 200). |
| **BTC Macro Classes** | 8802 | `cd /d "C:\Coding Projects\BTCClasses"` then `call start_btc_classes.bat` | http://127.0.0.1:8802 | Vite dev page loads (HTTP 200). |
| **SR3 CVOL Monitor** | 8701 | `cd /d "C:\Coding Projects\sr3_claude"` then `call start_sr3_claude.bat` | http://127.0.0.1:8701 | Vite dev page loads (HTTP 200). |
| **SR3 Dashboard** | 8702 | `cd /d "C:\Coding Projects\CME-CVOL-IV-Rank-Monitor"` then `call start_sr3_dashboard.bat` | http://127.0.0.1:8702 | Next.js dev UI loads (HTTP 200). |

**If the port is already occupied**

- If the correct app is already healthy, you may **only verify** URLs and dashboard status.
- If you need a clean restart: stop the **Node**-owned window for Vite/Next, or use the bat (some bats kill prior listeners — follow console output).

**If HTTP fails**

- Allow **first compile** time (Vite/Next).
- Confirm **`vite.config.js` / `start_sr3_dashboard.bat`** still target **8701** / **8702** (should match `PORT_MIGRATION_STEP_2J` / **2K** results).

---

## Wave 5 — Agent and CTA

**Recommended order within this wave:** start **CTA Outreach Backend** before **CTA Outreach** (frontend) so API calls from the browser succeed.

| Service | Port | Restart command (known) | Verification URL | Expected result |
|---------|-----:|---------------------------|-------------------|-----------------|
| **Agent Control Center** | 8601 | `cd /d "C:\Coding Projects\Agent Control Center"` then `call start_server.bat` (runs `python main.py`) | http://127.0.0.1:8601 | Dashboard or API root; **http://127.0.0.1:8601/docs** for OpenAPI (HTTP 200). |
| **CTA Outreach Backend** | 8902 | `cd /d "C:\Coding Projects\CTA\backend"` then `call start_backend.bat` | http://127.0.0.1:8902/docs | FastAPI Swagger UI (HTTP 200). |
| **CTA Outreach** | 8901 | `cd /d "C:\Coding Projects\CTA\frontend"` then `call start_frontend.bat` **or** `cd /d "C:\Coding Projects\CTA"` and `call reboot_cta.bat` (starts **both** CTA windows) | http://127.0.0.1:8901 | Next.js app loads (HTTP 200). |

**CTA full stack (optional single action)**

- `cd /d "C:\Coding Projects\CTA"` then `call reboot_cta.bat` — starts backend and frontend in **separate** windows; leave both open.

**`launch_all_services.py` note**

- **CTA Outreach Backend** is launched from **`FASTAPI_APPS`**; **CTA Outreach** from **`NEXTJS_APPS`** (`npx next dev -p 8901`). If you use the full launcher, ensure **Phase 4** completed for the backend before expecting the frontend to work.

**If the port is already occupied**

- **8902:** If it is already your FastAPI server and `/docs` works, skip restart.
- **8901:** If Next is already running, skip restart.

**If HTTP fails**

- **CTA:** Confirm **`CTA\frontend\.env.local`** has `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8902` (or `localhost:8902`) and matches a **running** backend.
- **Agent:** Confirm **Python 3.10** environment has **FastAPI** / **uvicorn** (see `service_config.py` preflight notes).

---

## Do not touch yet

The following are **Safe To Change = No** in `PORT_MIGRATION_STEP_2B_MAPPING.md`. **Do not** apply the migrated **8GSN** port plan to them in this checklist; no restart here for migration verification.

| Service |
|---------|
| Homepage |
| Compare Tearsheets |
| ES Options |
| Order Flow Website |
| Sector RRG |
| SriPNL |
| Strategy Optimizer |
| Summary Engine |
| TGM Tearsheet |
| Trading Video Library |

*(Also out of scope for this checklist: appendix-only rows such as Gold Maker / ES Historical Data aliases, Import Dropbox, etc., unless you open a separate project plan.)*

---

## Manual Cloudflare update later

- **Do not** change Cloudflare tunnel / DNS **remotely** until **local** binds are verified on the **new** ports for each service you expose.
- Local `Manager/cloudflare_tunnel_config.yaml` may already document **proposed** ingress port changes (Step 2D); **public** traffic will still hit **old** tunnel targets until you apply and validate changes in the Cloudflare UI / config deploy process you use.
- Order of operations: **local restart checklist (this file) → dashboard green → then** planned Cloudflare alignment.

---

## Rollback reminders

- Phase 2 backups (if present in your repo): **`HomePage/_port_migration_backups_phase2/`** — typically held copies of `debug.py`, `main.py`, Manager config, tunnel YAML, etc., from before migration.
- To roll back a single service: restore that service’s **bind files** and **Manager/debug** port entries from backup or git history (see **`PORT_MIGRATION_STABILIZATION_AUDIT.md`** rollback section).
- Prefer a **tagged commit** or **known-good branch** before bulk reverts.

---

## Checklist summary (operator)

- [ ] Wave 1 — four tearsheets verified  
- [ ] Wave 2 — four trading dashboards verified  
- [ ] Wave 3 — Filtered Articles + two AGM apps verified  
- [ ] Wave 4 — four BTC/SR3 apps verified  
- [ ] Wave 5 — Agent + CTA backend + CTA frontend verified  
- [ ] Service Dashboard (`debug.py`) — spot-check **Online** for migrated rows  
- [ ] No edits to **Safe To Change = No** services during this pass  

---

*End of restart checklist.*
