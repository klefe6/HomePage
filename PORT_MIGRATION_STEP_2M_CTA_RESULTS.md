# Port Migration — Step 2M CTA Bind Results

**Date:** 2026-05-19  
**Scope:** **CTA Outreach** frontend (8901) and **CTA Outreach Backend** (8902) only, under `CTA\`.  
**Not edited:** `debug.py`, Manager `service_config.py`, `cloudflare_tunnel_config.yaml`, GitHub, public hostnames, Docker, non-CTA repos.

`PORT_MIGRATION_STEP_2M_CTA_BLOCKED.md` was **not** created — Part 1 safety audit passed.

---

## 1. Part 1 safety audit — **PASSED**

| Check | Result |
|-------|--------|
| Active `sites` rows in `debug.py` | **28** |
| CTA Outreach `localhost_url` / `SERVICE_PORTS` | **8901** / **8901** |
| CTA Outreach Backend `localhost_url` / `SERVICE_PORTS` | **8902** / **8902** |
| `Manager/service_config.py` `NEXTJS_APPS` → CTA Outreach | port **8901**, `url` **http://localhost:8901** |
| `Manager/service_config.py` `FASTAPI_APPS` → CTA Outreach Backend | port **8902**, `url` **http://localhost:8902** |

---

## 2. Files changed

### Frontend (`CTA\frontend`)

| File | Mechanism |
|------|-----------|
| `package.json` | `dev` script: `next dev -p 8901` (explicit Next.js dev bind) |
| `start_frontend.bat` | Echo line for local URL **8901** |
| `lib\api.ts` | Fallback `API_BASE` → `http://localhost:8902` |
| `.env.local` | `NEXT_PUBLIC_API_BASE_URL=http://localhost:8902` |
| `scripts\check-env.js` | Comment + dev log default text → **8902** |
| `__tests__\auth-no-domain.test.ts` | Test URLs **localhost** / **127.0.0.1** → port **8902** |

### Backend (`CTA\backend`)

| File | Mechanism |
|------|-----------|
| `start_backend.bat` | `uvicorn ... --port 8902`, netstat kill **:8902**, REM/echo text |
| `tests\test_auth_no_domain.py` | Docstring example command → `--port 8902` |

### CTA repo root (orchestration — same stack)

| File | Purpose |
|------|---------|
| `reboot_cta.bat` | Kill/start URLs and uvicorn **8902**; netstat **8901** / **8902** (avoids killing unrelated apps on generic **3000**) |
| `force_restart_cta.bat` | Kill **8901** / **8902**, start backend **8902**, echo URLs |
| `test_delete.bat` | Health curls and messages → **8901** / **8902** |
| `start_all.bat` | Summary echo lines → **8901** / **8902** (replaces incorrect **8000** / **3000** summary) |

---

## 3. Exact old → new port changes

| Area | Old | New |
|------|----:|----:|
| Frontend dev bind | 3000 | 8901 |
| Backend dev bind | 9000 | 8902 |

---

## 4. Frontend → backend API URL changes

| Location | Change |
|----------|--------|
| `lib\api.ts` | `http://localhost:9000` → `http://localhost:8902` (code default) |
| `.env.local` | `http://localhost:9000` → `http://localhost:8902` |
| `scripts\check-env.js` | Documented / logged default → **8902** |
| `__tests__\auth-no-domain.test.ts` | Test fixtures `localhost:9000` / `127.0.0.1:9000` → **8902** |

No `127.0.0.1:9000` remained in app source after edits; tests use **127.0.0.1:8902** where needed.

---

## 5. Services skipped and why

| Item | Reason |
|------|--------|
| Non-CTA hcresearch apps | Out of scope |
| Summary Engine, Trading Video Library, “Safe To Change = No” apps | Explicitly out of scope |

---

## 6. Old port references still remaining — classification

| Location | Classification |
|----------|----------------|
| `frontend\package-lock.json` | **Third party noise** — strings like `caniuse-lite` version `1.0.30001769` contain `3000` as substring; **not** a port. **Do not edit.** |
| `frontend\CONFIGURATION.md`, `frontend\API_CONFIG_SUMMARY.md` | **Docs only** — still mention `localhost:8010` / older examples; not updated in this bind-focused pass. |
| `frontend\env.local.example.txt` | **Docs / example only** — uses `NEXT_PUBLIC_API_URL` and `http://localhost:8000` (wrong variable name vs app); left unchanged to avoid scope creep; align in a doc cleanup if desired. |
| `backend\EVENT_LOGGING_GUIDE.md`, `EXCEL_IMPORT_SUMMARY.md` | **Example only** — timestamps / IDs containing `3000` as digits, not TCP port. |

**Bind / API:** No intentional **:3000** or **:9000** left under `CTA\` in `*.bat`, `*.ts`, `*.js` (app/tests/scripts), `package.json`, or `.env.local` per targeted search.

---

## 7. New port references confirmed

- **8901:** `frontend\package.json` (`next dev -p 8901`), `start_frontend.bat`, `reboot_cta.bat`, `force_restart_cta.bat`, `test_delete.bat`, `start_all.bat`.
- **8902:** `lib\api.ts`, `.env.local`, `check-env.js`, tests, `backend\start_backend.bat`, root orchestration bats, `start_all.bat`.

---

## 8. Syntax or JSON validation results

| Artifact | Result |
|----------|--------|
| `frontend\package.json` | `json.load` → **OK** |
| Changed Python | `python -m py_compile` on `backend\tests\test_auth_no_domain.py` → **OK** |
| `check-env.js` / `api.ts` | No separate compile step; edits are trivial string/flag changes |

---

## 9. Manual restart commands

**Backend**

```bat
cd /d "C:\Coding Projects\CTA\backend"
call start_backend.bat
```

**Frontend**

```bat
cd /d "C:\Coding Projects\CTA\frontend"
call start_frontend.bat
```

**Full stack (optional)**

```bat
cd /d "C:\Coding Projects\CTA"
call reboot_cta.bat
```

---

## 10. Manual local verification URLs

| Role | URL |
|------|-----|
| Frontend | http://127.0.0.1:8901 |
| Backend | http://127.0.0.1:8902 |
| API docs | http://127.0.0.1:8902/docs |

---

## 11. Whether all Safe To Change = Yes services now have bind ports updated

**Yes**, for the migration sequence through **Step 2M**: every **Safe To Change = Yes** service that was assigned new ports in `debug.py` / Manager has had its **app-level bind** (or equivalent dev command) updated in prior steps **2F–2L** plus this **CTA** step.  

Deferred services remain those marked **Safe To Change = No** (and any you intentionally skip later).

---

*End of Step 2M CTA results.*
