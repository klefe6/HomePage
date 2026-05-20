# Port Migration — Step 2K SR3 Bind Results

**Date:** 2026-05-19  
**Scope:** Bind ports for **SR3 CVOL Monitor** and **SR3 Dashboard** only.  
**Not edited:** `debug.py`, Manager `service_config.py`, `cloudflare_tunnel_config.yaml`, GitHub, public hostnames, other service groups.

`PORT_MIGRATION_STEP_2K_SR3_BLOCKED.md` was **not** created — Part 1 safety audit passed.

---

## 1. Part 1 safety audit — **PASSED**

| Check | Result |
|-------|--------|
| Active `sites` rows in `debug.py` | **28** |
| SR3 CVOL Monitor `localhost_url` / `SERVICE_PORTS` | **8701** / **8701** |
| SR3 Dashboard `localhost_url` / `SERVICE_PORTS` | **8702** / **8702** |
| `Manager/service_config.py` SR3 CVOL Monitor | port **8701** |
| `Manager/service_config.py` SR3 Dashboard | port **8702** |

---

## 2. Files changed

| File | Service | Mechanism |
|------|---------|-----------|
| `sr3_claude\vite.config.js` | SR3 CVOL Monitor | Vite `server.port` (dev server bind); `start_sr3_claude.bat` runs `npm run dev` → `vite` |
| `CME-CVOL-IV-Rank-Monitor\start_sr3_dashboard.bat` | SR3 Dashboard | Next.js `next dev -p` (CLI bind); REM comment updated to match |

`CME-CVOL-IV-Rank-Monitor\package.json` `scripts.dev` is `next dev` with no port flag — port is supplied only by the batch file.

---

## 3. Exact old → new port changes

| Service | Old | New | Location |
|---------|----:|----:|----------|
| SR3 CVOL Monitor | 4000 | 8701 | `sr3_claude\vite.config.js` → `server.port` |
| SR3 Dashboard | 4001 | 8702 | `start_sr3_dashboard.bat` → `npx next dev -p 8702` and REM line |

`allowedHosts` in Vite (`sr3-v1.hcresearch.ltd`) unchanged.

---

## 4. Services skipped and why

| Item | Reason |
|------|--------|
| All non-SR3 services | Out of scope for Step 2K |
| Tearsheets, dashboards, Filtered Articles, AGM, BTC, CTA, agents, etc. | Other steps or deferred |

---

## 5. Old port references still remaining

### Project-owned bind / startup (excluding `node_modules`)

- **4000 / 4001:** None left in the edited bind paths above.  
- `sr3_claude\src\`: no `4000` / `4001` literals found.  
- `CME-CVOL-IV-Rank-Monitor` app source (`*.tsx`, `*.ts`, `*.js`, `*.json`, `*.env*` at repo root per search): no `4000` / `4001` matches.

### `node_modules` (do not edit)

- Searching the whole `sr3_claude` tree still finds **4000** inside dependencies (e.g. demo scripts, data files). These are **not** your SR3 app bind and were not changed.

---

## 6. New port references confirmed

| Port | File |
|------|------|
| 8701 | `sr3_claude\vite.config.js` |
| 8702 | `CME-CVOL-IV-Rank-Monitor\start_sr3_dashboard.bat` (REM + `npx` line) |

---

## 7. Syntax or JSON validation results

| Artifact | Result |
|----------|--------|
| `package.json` (either project) | **Not modified** — JSON validation N/A |
| `vite.config.js` (ESM) | **PASS** — Node dynamic `import()`; `server.port` resolves to **8701** |
| Python | **N/A** — no `.py` files changed |
| Next.js batch | Plain text — no separate parser required |

---

## 8. Manual restart commands

Stop any existing dev servers on **4000** / **4001** if they are still running.

**SR3 CVOL Monitor (8701)**

```bat
cd /d "C:\Coding Projects\sr3_claude"
call start_sr3_claude.bat
```

**SR3 Dashboard (8702)**

```bat
cd /d "C:\Coding Projects\CME-CVOL-IV-Rank-Monitor"
call start_sr3_dashboard.bat
```

---

## 9. Manual local verification URLs

| Service | URL |
|---------|-----|
| SR3 CVOL Monitor | http://127.0.0.1:8701 |
| SR3 Dashboard | http://127.0.0.1:8702 |

Confirm on the Service Dashboard (`debug.py`, typically http://127.0.0.1:8006) after restart.

---

## 10. Safe to continue to the next group?

**Yes.** SR3 dev bind ports now align with `debug.py` and `service_config.py`.

**Suggested next bind group:** CTA Outreach + backend (8901 / 8902), Agent Control Center (8601), or other remaining **Safe To Change = Yes** services per your plan.

---

*End of Step 2K SR3 results.*
