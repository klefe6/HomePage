# Port Migration — Wave 1 Tearsheet Restart Results

**Date:** 2026-05-19  
**Scope:** Wave 1 only — **TKP**, **TCP**, **Y&Q**, **Momentum Pacer** tearsheets (Safe To Change = Yes).  
**Reference:** `PORT_MIGRATION_RESTART_CHECKLIST.md`  
**Not changed:** `debug.py`, `Manager/service_config.py`, tunnel config, app source (no edits).

---

## 1. Summary

| Outcome | Detail |
|---------|--------|
| **Overall** | **PASS** — All four services bound to the **new** ports (**8301–8304**) and returned **HTTP 200** on `http://127.0.0.1:<port>/`. |
| **Sequence** | Services were started **one after another** (each reboot bat in a new `cmd /k` window; wait up to **120 s** for bind before HTTP check, then next service). |
| **Follow-up** | **Legacy listeners** remain on **8076, 8078, 8071, 8079** (old binds). New instances run in addition; **close old tearsheet console windows** when convenient to free RAM and avoid confusion. |

**Safe to proceed to Wave 2:** **Yes** (trading dashboards), after operator sanity-check in the browser if desired.

---

## 2. Results table (four tearsheets)

| Service | New port | New port listening? | HTTP `127.0.0.1` / | HTTP code | Old port | Old port still listening? | Reboot window | Healthy? |
|---------|---------:|:-------------------:|--------------------|:-----------:|---------:|:--------------------------:|-----------------|----------|
| TKP Tearsheet | 8301 | Yes | `/` | **200** | 8076 | Yes | `cmd /k` left open (Dash runs in foreground) | Yes |
| TCP Tearsheet | 8302 | Yes | `/` | **200** | 8078 | Yes | Same | Yes |
| Y&Q Tearsheet | 8303 | Yes | `/` | **200** | 8071 | Yes | Same | Yes |
| Momentum Pacer Tearsheet | 8304 | Yes | `/` | **200** | 8079 | Yes | Same | Yes |

---

## 3. Ports checked

| Port | Role | Pre-restart (TCP connect) | Post-restart |
|-----:|------|---------------------------|--------------|
| **8301** | TKP new | Idle | Listening |
| **8302** | TCP new | Idle | Listening |
| **8303** | Y&Q new | Idle | Listening |
| **8304** | MP new | Idle | Listening |
| **8076** | TKP legacy | Listening | Still listening |
| **8078** | TCP legacy | Listening | Still listening |
| **8071** | Y&Q legacy | Listening | Still listening |
| **8079** | MP legacy | Listening | Still listening |

---

## 4. Restart commands used

All commands run from **`C:\Coding Projects\Tearsheet Generator`** via new console:

| Order | Command |
|------:|---------|
| 1 | `call reboot_tkp_ts.bat` |
| 2 | `call reboot_tcp_ts.bat` |
| 3 | `call reboot_yq_ts.bat` |
| 4 | `call reboot_mp_ts.bat` |

Launcher used for automation: `cmd /c start "<title>" cmd /k "cd /d "C:\Coding Projects\Tearsheet Generator" & call <bat>"` (equivalent to checklist intent: `cd` then `call` reboot bat).

---

## 5. HTTP results

| URL | Result |
|-----|--------|
| http://127.0.0.1:8301/ | **200** |
| http://127.0.0.1:8302/ | **200** |
| http://127.0.0.1:8303/ | **200** |
| http://127.0.0.1:8304/ | **200** |

---

## 6. Old port cleanup findings

- **8076, 8078, 8071, 8079** each had a **listener** before Wave 1 and **still** had a listener after all four new instances were up.
- **Interpretation:** Prior Dash processes (old ports) were **not** stopped by this test (reboot bats run `python …_ts.py` in a **new** window; they do not `taskkill` the old ports in the inspected bats).
- **Recommendation:** Identify the four **legacy** console windows (still bound to old ports) and close them when you are satisfied the new URLs behave correctly — **not** done automatically here to honor “do not kill unrelated processes” (treat legacy tearsheet PIDs as **related** but user-confirmed before kill).

---

## 7. Failures and error text

**None.** No Python tracebacks were captured in this log file; all four binds and HTTP checks succeeded within the **120 s** wait window.

---

## 8. Reboot command behavior (stay open vs exit)

| Bat | Behavior |
|-----|----------|
| `reboot_tkp_ts.bat` | Activates `.venv310`, runs `python tkp_ts.py` — **blocks**; window stays open while Dash runs. |
| `reboot_tcp_ts.bat` | Same pattern. |
| `reboot_yq_ts.bat` | Runs `python yq_ts.py` — **blocks**; window stays open. |
| `reboot_mp_ts.bat` | `cd` into `Momentum Pacer`, runs `python mp_ts.py` — **blocks**; window stays open. |

All four were started under **`cmd /k`**, so the console remains visible if the Python process exits with an error.

---

## 9. Whether it is safe to proceed to Wave 2

**Yes.** Wave 1 targets are listening on **8301–8304** with **HTTP 200**.  

Before Wave 2, optionally confirm in the **Service Dashboard** (`debug.py`, port **8006**) that tearsheet rows show healthy for the **new** URLs.

---

*End of Wave 1 restart results.*
