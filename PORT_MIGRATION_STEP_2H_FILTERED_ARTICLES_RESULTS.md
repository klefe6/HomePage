# Port Migration — Step 2H Filtered Articles (Content) Bind Results

**Date:** 2026-05-19  
**Scope:** Bind port for **Filtered Articles** only (`TWIFO_Sharing` / TWIFO Sharing app).  
**Not edited:** `debug.py`, Manager config, Cloudflare remote, GitHub, Summary Engine, Trading Video Library, Docker, other content or non-content services.

`PORT_MIGRATION_STEP_2H_CONTENT_BLOCKED.md` was **not** created — Part 1 safety audit passed.

---

## 1. Part 1 safety audit — **PASSED**

| Check | Result |
|-------|--------|
| Active `sites` rows in `debug.py` | **28** |
| Filtered Articles `localhost_url` port | **8401** |
| Filtered Articles `SERVICE_PORTS` | **8401** |
| `Manager/service_config.py` **TWIFO Sharing** | port **8401** (`Filtered Articles` dashboard name maps to this bat/app) |

No mismatch between `debug.py`, `service_config.py`, and this migration target.

---

## 2. Files changed

| File | Role |
|------|------|
| `TWIFO_Sharing\twifo.py` | Dash app bind (`TWIFO_PORT` default + `app.run` port) |
| `TWIFO_Sharing\reboot_twifo.bat` | Sets `PUBLIC_URL` for screenshot/API helpers (must match listen port) |
| `TWIFO_Sharing\.env` | `PUBLIC_URL` for local automation |
| `TWIFO_Sharing\screenshot_daily_recap.py` | Docstring example URL only (reads `PUBLIC_URL` from env at runtime) |

---

## 3. Exact old → new port changes

| Location | Old | New | What changed |
|----------|----:|----:|--------------|
| `twifo.py` `_APP_PORT` default | 8065 | 8401 | `os.environ.get("TWIFO_PORT", "8401")` |
| `twifo.py` `__main__` default | 8065 | 8401 | `os.environ.get("TWIFO_PORT", "8401")` → `app.run(..., port=_port)` |
| `reboot_twifo.bat` | 8065 | 8401 | `PUBLIC_URL=http://127.0.0.1:8401` |
| `.env` | 8065 | 8401 | `PUBLIC_URL=http://127.0.0.1:8401` |
| `screenshot_daily_recap.py` docstring | 8065 | 8401 | Example URL in env var documentation |

**Bind mechanism:** Dash `app.run(debug=True, host="127.0.0.1", port=_port)` where `_port` defaults to **8401** unless `TWIFO_PORT` env is set. Internal screenshot URLs use `_APP_PORT` (same default).

---

## 4. Services skipped and why

| Service | Reason |
|---------|--------|
| **Summary Engine** | Docker; Step 2C Safe To Change = **No**; not in this step |
| **Trading Video Library** | Docker; Step 2C Safe To Change = **No**; not in this step |
| **TWIFO Import Dropbox** | Separate Streamlit app (port 8009/8001); not Filtered Articles |
| All other groups | Out of scope |

---

## 5. Old port references still remaining

### Bind-related files (`.py`, `.bat`, `.env`)

**None** — no **8065** in `TWIFO_Sharing\*.{py,bat,env}` after edits.

### Documentation only (intentionally not changed)

Markdown under `TWIFO_Sharing\` still mentions port **8065** in places such as:

- `PROJECT_MAP.md`
- `SMOKE_TEST.md`, `SMOKE_RUN_CHECKLIST.md`
- `TWIFO_CURRENT_SETUP_FOR_CHATGPT.md`
- `ECON_CALENDAR_*.md`, `SAFE_CLEANUP_BASELINE.md`, etc.

These do not affect which port the server binds when started via `reboot_twifo.bat` or `python twifo.py`.

---

## 6. New port references confirmed

| File | Reference |
|------|-----------|
| `twifo.py` | `TWIFO_PORT` default `"8401"` (lines ~6943, ~7293); `app.run(..., port=_port)` |
| `reboot_twifo.bat` | `PUBLIC_URL=http://127.0.0.1:8401` |
| `.env` | `PUBLIC_URL=http://127.0.0.1:8401` |
| `screenshot_daily_recap.py` | Docstring example `http://127.0.0.1:8401` |

---

## 7. Syntax check results

| File | Result |
|------|--------|
| `TWIFO_Sharing\twifo.py` | `python -m py_compile` → **PASS** |
| `TWIFO_Sharing\screenshot_daily_recap.py` | `python -m py_compile` → **PASS** |

---

## 8. Manual restart command

Stop any process still listening on **8065** before restart.

```bat
cd /d "C:\Coding Projects\TWIFO_Sharing"
call reboot_twifo.bat
```

Or with venv python directly:

```bat
cd /d "C:\Coding Projects\TWIFO_Sharing"
set TWIFO_PORT=8401
set PUBLIC_URL=http://127.0.0.1:8401
.venv13\Scripts\python.exe twifo.py
```

(`reboot_twifo.bat` sets `PUBLIC_URL`; port comes from code default **8401** or `TWIFO_PORT` env.)

---

## 9. Manual local verification URL

**http://127.0.0.1:8401**

Also reachable via public hostname (unchanged): `https://articles.hcresearch.ltd` — requires Cloudflare/tunnel to point at **8401** when applied remotely.

Confirm on Service Dashboard (`debug.py`, default http://127.0.0.1:8006) that **Filtered Articles** shows **Online** after restart.

---

## 10. Safe to continue to the next group?

**Yes**, for Filtered Articles bind layer.

**Content group note:** Only the **non-Docker** safe service in Content is done. **Summary Engine** and **Trading Video Library** remain deferred (Docker + Step 2C **No**).

**Recommended next group:** Remaining Step 2C **safe** services outside tearsheets, dashboards, and Filtered Articles, for example:

- AGM Allocation (8511), AGM CO (8512)  
- Agent Control Center (8601)  
- BTC Cycle (8801), BTC Macro Classes (8802)  
- CTA Outreach (8901), CTA Outreach Backend (8902)  
- SR3 CVOL Monitor (8701), SR3 Dashboard (8702)  

Use the same safety-check → bind-port → verify pattern.

**Still deferred (10):** Homepage, Sector RRG, Strategy Optimizer, SriPNL, Order Flow, ES Options, TGM, Compare, Summary Engine, Trading Video Library, etc.

---

*End of Step 2H Filtered Articles results.*
