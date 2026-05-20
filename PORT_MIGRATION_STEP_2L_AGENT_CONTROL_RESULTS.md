# Port Migration — Step 2L Agent Control Center Bind Results

**Date:** 2026-05-19  
**Scope:** Bind port for **Agent Control Center** only.  
**Not edited:** `debug.py`, Manager `service_config.py`, `cloudflare_tunnel_config.yaml`, GitHub, public hostnames, other services.

`PORT_MIGRATION_STEP_2L_AGENT_CONTROL_BLOCKED.md` was **not** created — Part 1 safety audit passed.

---

## 1. Part 1 safety audit — **PASSED**

| Check | Result |
|-------|--------|
| Active `sites` rows in `debug.py` | **28** |
| Agent Control Center `localhost_url` / `SERVICE_PORTS` | **8601** / **8601** |
| `Manager/service_config.py` (`FASTAPI_APPS` → Agent Control Center) | port **8601**, `url` **http://localhost:8601** |

---

## 2. Files changed

| File | Role |
|------|------|
| `Agent Control Center\config.py` | Default `PORT` when `PORT` env is unset; used by `main.py` for `uvicorn.run(..., port=config.PORT)` and startup URL prints |
| `Agent Control Center\agents\dummy_agent.py` | Default `CONTROL_CENTER_URL` for local dummy agent → same service, new port |

`main.py` already uses `config.PORT` for bind and printed URLs (no literal `8007` there).  
`start_server.bat` has no port literal (`python main.py` only).

---

## 3. Exact old → new port changes

| Location | Old | New |
|----------|----:|----:|
| `config.py` — `os.getenv("PORT", ...)` | 8007 | 8601 |
| `agents\dummy_agent.py` — `CONTROL_CENTER_URL` | `http://localhost:8007` | `http://localhost:8601` |

---

## 4. Services skipped and why

| Item | Reason |
|------|--------|
| All other hcresearch sites | Out of scope for Step 2L |

---

## 5. Old port references still remaining

### Python / batch / static (bind-relevant)

- **8007:** None in `*.py` or `*.bat` under `Agent Control Center` after this step.  
- **static/**: no `8007` matches.

### Documentation only (not updated)

Multiple Markdown files still mention `http://localhost:8007` (e.g. `README.md`, `QUICK_START.md`, `QUICK_REFERENCE.md`, `PORT_CONFLICT_FIX.md`, test plans). These are **not** bind settings; updating them was skipped to avoid a broad doc sweep. They can be refreshed in a follow-up doc pass if you want URLs to match production docs.

---

## 6. New port references confirmed

| File | Content |
|------|---------|
| `config.py` | Default port **8601** |
| `agents\dummy_agent.py` | `http://localhost:8601` |

Runtime prints in `main.py` derive from `config.PORT`, so they will show **8601** on next start.

---

## 7. Syntax check results

| File | `python -m py_compile` |
|------|-------------------------|
| `config.py` | **PASS** |
| `agents\dummy_agent.py` | **PASS** |
| `main.py` | **PASS** (unchanged; sanity check) |

---

## 8. Manual restart command

Stop any process still listening on **8007** if the old server is running.

```bat
cd /d "C:\Coding Projects\Agent Control Center"
call start_server.bat
```

Or: `C:\Python310\python.exe main.py` (match `FASTAPI_APPS` / your usual Python).

---

## 9. Manual local verification URL

**http://127.0.0.1:8601** (API docs: http://127.0.0.1:8601/docs)

Confirm on the Service Dashboard (`debug.py`, typically http://127.0.0.1:8006) after restart.

---

## 10. Safe to continue to the next group?

**Yes.** Agent Control Center default bind and dummy-agent default URL align with **8601**.

**Suggested next bind group:** CTA Outreach + CTA Outreach Backend (or any remaining **Safe To Change = Yes** services in your plan).

---

*End of Step 2L Agent Control Center results.*
