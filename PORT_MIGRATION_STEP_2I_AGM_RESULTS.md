# Port Migration — Step 2I AGM Bind Results

**Date:** 2026-05-19  
**Scope:** Bind ports for **AGM Allocation** and **AGM CO** only.  
**Not edited:** `debug.py`, Manager config, Cloudflare remote, GitHub, other service groups.

`PORT_MIGRATION_STEP_2I_AGM_BLOCKED.md` was **not** created — Part 1 safety audit passed.

---

## 1. Part 1 safety audit — **PASSED**

| Check | Result |
|-------|--------|
| Active `sites` rows in `debug.py` | **28** |
| AGM Allocation `localhost_url` / `SERVICE_PORTS` | **8511** / **8511** |
| AGM CO `localhost_url` / `SERVICE_PORTS` | **8512** / **8512** (health check uses `/health` on same port) |
| `Manager/service_config.py` AGM Allocation | port **8511** |
| `Manager/service_config.py` AGM CO | port **8512** |

No mismatch between `debug.py`, `service_config.py`, and this migration target.

---

## 2. Files changed

| File | Service | Bind mechanism |
|------|---------|----------------|
| `AGM_Allocation\app.py` | AGM Allocation | Flask `app.run(..., port=port)`; default from `PORT` env |
| `AGM_Allocation\reboot_agm_allocation.bat` | AGM Allocation | `set PORT=8511` before `python app.py` |
| `AGM CO\serve.py` | AGM CO | `DEFAULT_PORT`; `--port` / `AGM_CO_PORT`; startup `print` URL |
| `AGM CO\reboot_agm_co.bat` | AGM CO | `set PORT=8512`; `python serve.py --port %PORT%` |

---

## 3. Exact old → new port changes

| Service | Old | New | Location |
|---------|----:|----:|----------|
| AGM Allocation | 1001 | 8511 | `app.py` `os.getenv("PORT", "8511")` |
| AGM Allocation | 1001 | 8511 | `reboot_agm_allocation.bat` `set PORT=8511` |
| AGM CO | 3010 | 8512 | `serve.py` `DEFAULT_PORT = 8512` |
| AGM CO | 3010 | 8512 | `reboot_agm_co.bat` `set PORT=8512` |

AGM CO startup message uses `args.port` (from CLI, bat, or `AGM_CO_PORT` env defaulting to **8512**).

---

## 4. Services skipped and why

| Service | Reason |
|---------|--------|
| All non-AGM services | Out of scope for Step 2I |
| Summary Engine, Trading Video Library | Docker; Step 2C **No** |
| Filtered Articles, tearsheets, dashboards, CTA, BTC, SR3, Agent Control Center, etc. | Other migration groups or deferred |

---

## 5. Old port references still remaining

### Bind-related files (`.py`, `.bat`, `.env`)

| Port | AGM_Allocation | AGM CO |
|------|----------------|--------|
| 1001 | None in `*.py` / `*.bat` / `*.env` | — |
| 3010 | — | None in `*.py` / `*.bat` / `*.env` |

### Documentation only (intentionally not changed)

- `AGM_Allocation\README.md` — still mentions port **1001** in run instructions (docs only).

---

## 6. New port references confirmed

| Port | File |
|------|------|
| 8511 | `AGM_Allocation\app.py`, `AGM_Allocation\reboot_agm_allocation.bat` |
| 8512 | `AGM CO\serve.py`, `AGM CO\reboot_agm_co.bat` |

---

## 7. Syntax check results

| File | Result |
|------|--------|
| `AGM_Allocation\app.py` | `python -m py_compile` → **PASS** |
| `AGM CO\serve.py` | `python -m py_compile` → **PASS** |

---

## 8. Manual restart commands

Stop processes on old ports **1001** / **3010** if still running.

**AGM Allocation (8511)**

```bat
cd /d "C:\Coding Projects\AGM_Allocation"
call reboot_agm_allocation.bat
```

**AGM CO (8512)**

```bat
cd /d "C:\Coding Projects\AGM CO"
call reboot_agm_co.bat
```

---

## 9. Manual local verification URLs

| Service | URL |
|---------|-----|
| AGM Allocation | http://127.0.0.1:8511 |
| AGM CO | http://127.0.0.1:8512/health (health check); main app at http://127.0.0.1:8512/ (Basic Auth) |

Public hostnames unchanged (`agm1.hcresearch.ltd`, `agmco.hcresearch.ltd`). Cloudflare tunnel ingress for AGM services was not in the checked tunnel YAML at Step 2D; apply remote DNS/tunnel when ready.

Confirm on Service Dashboard (`debug.py`, default http://127.0.0.1:8006) that both AGM rows show **Online** after restart.

---

## 10. Safe to continue to the next group?

**Yes**, for AGM bind layer on these two services.

**Completed bind groups:** Tearsheets (2F), Trading Dashboards (2G), Filtered Articles (2H), AGM (2I).

**Recommended next group:** Remaining Step 2C **safe** services, for example:

- Agent Control Center (8601)  
- BTC Cycle Analysis (8801), BTC Macro Classes (8802)  
- CTA Outreach (8901), CTA Outreach Backend (8902)  
- SR3 CVOL Monitor (8701), SR3 Dashboard (8702)  

**Still deferred (10):** Homepage, Sector RRG, Strategy Optimizer, SriPNL, Order Flow, ES Options, TGM, Compare, Summary Engine, Trading Video Library, etc.

---

*End of Step 2I AGM results.*
