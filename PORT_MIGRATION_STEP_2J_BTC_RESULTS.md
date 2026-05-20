# Port Migration — Step 2J BTC Bind Results

**Date:** 2026-05-19  
**Scope:** Bind ports for **BTC Cycle Analysis** and **BTC Macro Classes** only.  
**Not edited:** `debug.py`, Manager `service_config.py`, `cloudflare_tunnel_config.yaml`, GitHub, public hostnames, other service groups.

`PORT_MIGRATION_STEP_2J_BTC_BLOCKED.md` was **not** created — Part 1 safety audit passed.

---

## 1. Part 1 safety audit — **PASSED**

| Check | Result |
|-------|--------|
| Active `sites` rows in `debug.py` | **28** |
| BTC Cycle Analysis `localhost_url` / `SERVICE_PORTS` | **8801** / **8801** |
| BTC Macro Classes `localhost_url` / `SERVICE_PORTS` | **8802** / **8802** |
| `Manager/service_config.py` BTC Cycle Analysis | port **8801** |
| `Manager/service_config.py` BTC Macro Classes | port **8802** |

---

## 2. Files changed

| File | Service | Mechanism |
|------|---------|-----------|
| `BTCAnalysis\vite.config.js` | BTC Cycle Analysis | Vite `server.port` (dev bind) |
| `BTCClasses\vite.config.js` | BTC Macro Classes | Vite `server.port` (dev bind) |

Startup path: `start_btc_analysis.bat` / `start_btc_classes.bat` run `npm run dev` → `vite` → ports from `vite.config.js`. No port literals in batch files or root `package.json`.

---

## 3. Exact old → new port changes

| Service | Old | New | Location |
|---------|----:|----:|----------|
| BTC Cycle Analysis | 5175 | 8801 | `BTCAnalysis\vite.config.js` → `server.port` |
| BTC Macro Classes | 5177 | 8802 | `BTCClasses\vite.config.js` → `server.port` |

`allowedHosts` unchanged (`btc.hcresearch.ltd`, `btcc.hcresearch.ltd`).

---

## 4. Services skipped and why

| Item | Reason |
|------|--------|
| All non-BTC services | Out of scope for Step 2J |
| Tearsheets, dashboards, Filtered Articles, AGM, CTA, SR3, agents, etc. | Other steps or deferred |

---

## 5. Old port references still remaining

### Project-owned source (excluding `node_modules`)

- **5175 / 5177:** None in project roots under `BTCAnalysis` or `BTCClasses` for typical app config files (`vite.config.js`, `package.json`, `*.bat`, `src/`) after this edit.  
  A full-text search that includes `node_modules` still matches **5175** / **5177** inside third-party data (e.g. `caniuse-lite` region bundles); those are **not** server bind settings and must not be edited.

### Documentation drift (not updated — not bind, and not the migrated literals)

- `BTCAnalysis\README.md` — example Vite output still shows `http://localhost:5173/` (generic / wrong vs configured port); it did **not** mention 5175 explicitly.

---

## 6. New port references confirmed

| Port | File |
|------|------|
| 8801 | `BTCAnalysis\vite.config.js` (`server.port`) |
| 8802 | `BTCClasses\vite.config.js` (`server.port`) |

---

## 7. Syntax or JSON validation results

| Artifact | Result |
|----------|--------|
| `package.json` (both projects) | **Not modified** — JSON validation N/A |
| `vite.config.js` (ESM) | **PASS** — loaded with Node dynamic `import()`; resolved `server.port` **8801** / **8802** |
| Python | **N/A** — no `.py` files changed |

---

## 8. Manual restart commands

Stop any existing Vite dev servers on the old ports if they are still running.

**BTC Cycle Analysis (8801)**

```bat
cd /d "C:\Coding Projects\BTCAnalysis"
call start_btc_analysis.bat
```

**BTC Macro Classes (8802)**

```bat
cd /d "C:\Coding Projects\BTCClasses"
call start_btc_classes.bat
```

---

## 9. Manual local verification URLs

| Service | URL |
|---------|-----|
| BTC Cycle Analysis | http://127.0.0.1:8801 |
| BTC Macro Classes | http://127.0.0.1:8802 |

Confirm on the Service Dashboard (`debug.py`, typically http://127.0.0.1:8006) after restart.

---

## 10. Safe to continue to the next group?

**Yes.** BTC dev bind ports now align with `debug.py` and `service_config.py`.

**Suggested next bind group:** SR3 (8701 / 8702), CTA Outreach + backend (8901 / 8902), Agent Control Center (8601), or other remaining **Safe To Change = Yes** services per your plan.

---

*End of Step 2J BTC results.*
