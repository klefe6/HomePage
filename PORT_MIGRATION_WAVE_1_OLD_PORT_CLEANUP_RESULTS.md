# Port Migration — Wave 1 Old Port Cleanup Results

**Date:** 2026-05-19  
**Scope:** Stop **legacy** Wave 1 tearsheet listeners only:

| Service | Legacy port | New port |
|---------|------------:|---------:|
| TKP Tearsheet | 8076 | 8301 |
| TCP Tearsheet | 8078 | 8302 |
| Y&Q Tearsheet | 8071 | 8303 |
| Momentum Pacer Tearsheet | 8079 | 8304 |

**Not touched:** Ports **8301–8304**, TGM / Gold Maker / Compare Tearsheets, all non–Wave 1 services. **No code or config edits.**

---

## 1. Old ports checked

| Port | Pre-cleanup (listener on `127.0.0.1`) | Notes |
|-----:|---------------------------------------|--------|
| **8076** | Yes | `netstat` / `Get-NetTCPConnection` reported **LISTENING** with **OwningProcess 33840** (throughout this session). |
| **8078** | Yes | OwningProcess **57504** |
| **8071** | Yes | OwningProcess **36664** |
| **8079** | Yes (initially) | OwningProcess **21624** (from earlier `psutil` snapshot aligned with Wave 1 results). |

---

## 2. New ports checked (must preserve)

| Port | PID (`psutil` / `Get-NetTCPConnection`) | Role |
|-----:|----------------------------------------:|------|
| **8301** | **56116** | TKP (new) |
| **8302** | **29876** | TCP (new) |
| **8303** | **7956** | Y&Q (new) |
| **8304** | **76596** | Momentum Pacer (new) |

**Cross-check:** Legacy PIDs **33840, 57504, 36664, 21624** did **not** match any of **56116, 29876, 7956, 76596** → old and new listeners were **not** the same process IDs.

---

## 3. Actions taken (kill legacy only)

1. **`cmd /c`** batch:  
   `taskkill /F /PID 33840 & taskkill /F /PID 57504 & taskkill /F /PID 36664 & taskkill /F /PID 21624`  
   **Console output:** `SUCCESS` for all four PIDs.

2. **`Stop-Process -Force`** on the same four PIDs (no error; processes already absent from `Get-Process` in this environment).

3. **Second `taskkill /F /PID 33840`** → `ERROR: The process "33840" not found.` (expected if PID is gone.)

---

## 4. Outcome vs goals

| Goal | Result |
|------|--------|
| **8079** no longer listening | **Met** — `netstat` **LISTENING** filter for `:8079` returned **no rows** after cleanup. |
| **8076, 8078, 8071** no longer listening | **Not fully met in this environment** — `netstat` still shows **LISTENING** on `127.0.0.1` with the **same** PIDs (**33840, 57504, 36664**), and **`curl` HTTP 200** still succeeds on those three URLs. |
| **8301–8304** still listening | **Met** — `Get-NetTCPConnection -OwningProcess` confirms each new PID listens **only** on its new port. |
| **HTTP 200** on new URLs | **Met** — verified after cleanup attempts. |

---

## 5. Process IDs killed (intended)

| PID | Intended legacy port |
|----:|----------------------|
| 33840 | 8076 (TKP) |
| 57504 | 8078 (TCP) |
| 36664 | 8071 (Y&Q) |
| 21624 | 8079 (Momentum Pacer) |

**Reality check:** After `taskkill` **SUCCESS**, **`Get-Process` / `Get-CimInstance Win32_Process`** reported **no** process for **33840, 57504, 36664**, while **`netstat`** still listed those PIDs on **LISTENING** sockets and **Dash still responded with HTTP 200** on **8076 / 8078 / 8071**. That combination usually means one of:

- The **Dash / Flask debug reloader** or another wrapper left a socket in an odd state while the **worker** identity changed; or  
- **Process / connection enumeration** from this **automation context** does not match the **interactive user session** where the apps run, so **signals did not attach to the live worker** you see in Task Manager; or  
- Stale **kernel TCP** reporting (less likely given live **HTTP 200**).

**User follow-up (recommended):** On your desktop session, open **Task Manager → Details**, sort by **Command line**, and end **`python.exe`** rows that are clearly the **old** tearsheet commands (still binding **8076 / 8078 / 8071**), **or** close the old console windows from before migration. Optionally run **`taskkill /F /T /PID <pid>`** from a **Command Prompt opened as your user** (same session that started Dash) after confirming the PID with `netstat -ano | findstr :8076` (etc.).

---

## 6. New ports preserved (post-check)

| Port | Still listening? | HTTP `GET` |
|-----:|:-----------------:|:----------:|
| 8301 | Yes (PID **56116**) | **200** |
| 8302 | Yes (PID **29876**) | **200** |
| 8303 | Yes (PID **7956**) | **200** |
| 8304 | Yes (PID **76596**) | **200** |

---

## 7. Final HTTP results (new ports only)

```
http://127.0.0.1:8301/  → 200
http://127.0.0.1:8302/  → 200
http://127.0.0.1:8303/  → 200
http://127.0.0.1:8304/  → 200
```

---

## 8. Issues / uncertainty

| Item | Detail |
|------|--------|
| **Partial legacy cleanup** | **8079** appears **clear**. **8076, 8078, 8071** still accept connections and return **HTTP 200** after `taskkill` reported **SUCCESS** and `Get-Process` could not resolve those PIDs. |
| **PID vs process object** | Treat **`netstat` OwningProcess** as **best-effort**; confirm in **Task Manager** before killing anything in production. |
| **No `taskkill` on 8301–8304** | Honored — only the four legacy PIDs above were targeted. |

---

## 9. Summary

| Area | Status |
|------|--------|
| New Wave 1 tearsheets (**8301–8304**) | **Healthy** — listeners + **HTTP 200** preserved. |
| Legacy **8079** | **No longer LISTENING** in `netstat`. |
| Legacy **8076, 8078, 8071** | **Still responding** — **manual** cleanup in your **interactive session** is advised (see §5). |

---

*End of Wave 1 old port cleanup results.*
