# Port Migration — Step 2F Tearsheets Bind Results

**Date:** 2026-05-19  
**Scope:** Bind ports in four tearsheet Python entrypoints only (align with `debug.py` / Manager config from Steps 2C–2D).  
**Not edited:** `debug.py`, Manager config, Cloudflare, GitHub, batch files, TGM / Gold Maker / Compare, non-tearsheet services.

---

## Part 1 — Safety check (before edits)

| File | Exists | Old port locations | Single bind? | Action |
|------|--------|-------------------|--------------|--------|
| `Tearsheet Generator\tkp_ts.py` | Yes | `app.run(..., port=8076)` line ~4067 | Yes | Proceed |
| `Tearsheet Generator\tcp_ts.py` | Yes | `app.run(..., port=8078)` line ~2213 | Yes | Proceed |
| `Tearsheet Generator\yq_ts.py` | Yes | `app.run(..., port=8071)` line ~1974 | Yes | Proceed |
| `Tearsheet Generator\Momentum Pacer\mp_ts.py` | Yes | docstring URL, `print` URL, `app.run(port=8079)` | Yes (3 refs, same port) | Proceed |

No file had multiple server definitions, ambiguous bind logic, or unrelated old-port matches in bind/URL context.

**Skipped files:** None.

---

## Part 2 — Files changed

| File | Changes |
|------|---------|
| `Tearsheet Generator\tkp_ts.py` | `app.run` port |
| `Tearsheet Generator\tcp_ts.py` | `app.run` port |
| `Tearsheet Generator\yq_ts.py` | `app.run` port |
| `Tearsheet Generator\Momentum Pacer\mp_ts.py` | docstring URL, startup `print` URL, `app.run` port |

---

## Exact old → new port changes

| Service | File | Old | New | What changed |
|---------|------|----:|----:|--------------|
| TKP Tearsheet | `tkp_ts.py` | 8076 | 8301 | `app.run(debug=True, port=8301)` |
| TCP Tearsheet | `tcp_ts.py` | 8078 | 8302 | `app.run(debug=True, port=8302)` |
| Y&Q Tearsheet | `yq_ts.py` | 8071 | 8303 | `app.run(debug=True, port=8303)` |
| Momentum Pacer Tearsheet | `mp_ts.py` | 8079 | 8304 | Module docstring `Then open:` URL; `print` Open URL; `app.run(..., port=8304)` |

---

## Skipped files

None.

---

## Old port references remaining (in the four files)

| Port | tkp_ts.py | tcp_ts.py | yq_ts.py | mp_ts.py |
|------|-----------|-----------|----------|----------|
| 8076 | None | — | — | — |
| 8078 | — | None | — | — |
| 8071 | — | — | None | — |
| 8079 | — | — | — | None |

**Note:** Other files under `Tearsheet Generator` (e.g. `spx_data_test.py` with `port=8076`) were **not** in scope and were **not** changed.

---

## New port references confirmed

| Port | File | Reference |
|------|------|-----------|
| 8301 | `tkp_ts.py` | `app.run(debug=True, port=8301)` |
| 8302 | `tcp_ts.py` | `app.run(debug=True, port=8302)` |
| 8303 | `yq_ts.py` | `app.run(debug=True, port=8303)` |
| 8304 | `mp_ts.py` | docstring `http://127.0.0.1:8304`; print URL; `port=8304` |

---

## Syntax check results

```text
python -m py_compile "Tearsheet Generator\tkp_ts.py"           → PASS
python -m py_compile "Tearsheet Generator\tcp_ts.py"           → PASS
python -m py_compile "Tearsheet Generator\yq_ts.py"             → PASS
python -m py_compile "Tearsheet Generator\Momentum Pacer\mp_ts.py" → PASS
```

---

## Manual restart commands

Run from each service’s folder (or use existing reboot bats — bats call Python only; no port in `.bat`).

**TKP Tearsheet (8301)**

```bat
cd /d "C:\Coding Projects\Tearsheet Generator"
call reboot_tkp_ts.bat
```

**TCP Tearsheet (8302)**

```bat
cd /d "C:\Coding Projects\Tearsheet Generator"
call reboot_tcp_ts.bat
```

**Y&Q Tearsheet (8303)**

```bat
cd /d "C:\Coding Projects\Tearsheet Generator"
call reboot_yq_ts.bat
```

**Momentum Pacer Tearsheet (8304)**

```bat
cd /d "C:\Coding Projects\Tearsheet Generator"
call reboot_mp_ts.bat
```

If a service is already running on the **old** port, stop that process first (debug dashboard Kill, or kill the old PID), then run the matching `reboot_*.bat`.

---

## Manual local verification URLs

After restart, each app should listen on:

| Service | URL |
|---------|-----|
| TKP Tearsheet | http://127.0.0.1:8301 |
| TCP Tearsheet | http://127.0.0.1:8302 |
| Y&Q Tearsheet | http://127.0.0.1:8303 |
| Momentum Pacer Tearsheet | http://127.0.0.1:8304 |

Confirm on the Service Dashboard (`debug.py`, default http://127.0.0.1:8006) that these four rows report **Online** after restart.

Public hostnames (e.g. `tkp-ts.hcresearch.ltd`) are unchanged; Cloudflare tunnel must still route to these **new** local ports when you apply tunnel config remotely.

---

## Safe to continue to the next group?

**Yes**, for the **Tearsheets bind layer**: the four migrated tearsheet apps are configured to match `debug.py` and `Manager/service_config.py`.

**Still out of scope / unchanged:**

- TGM Tearsheet (8075), Gold Maker alias, Compare Tearsheets (8077)
- Other **14** safe non-tearsheet services from Step 2C (AGM, Almanac, BTC, CTA, Filtered Articles, QuantLab, Sector Ratio, SR3×2, VizLab, Agent Control Center, etc.) — need their own Step 2F group pass on app/compose bind ports
- Remote Cloudflare apply
- Batch files (unchanged; not required for these four)

**Recommended next group:** Non-tearsheet **safe** services (e.g. AGM Allocation `8511`, Filtered Articles `8401`, Agent Control Center `8601`, …) using the same safety-check → exact bind → verify pattern.

---

*End of Step 2F tearsheets bind results.*
