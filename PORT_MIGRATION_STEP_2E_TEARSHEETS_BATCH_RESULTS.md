# Port Migration — Step 2E Tearsheets Batch Results

**Date:** 2026-05-19  
**Scope:** Tearsheets group only; services already migrated in Step 2C (`debug.py`) and Step 2D (`service_config.py` / tunnel YAML).  
**Not edited:** `debug.py`, Manager config, Cloudflare remote, GitHub, non-tearsheet batch files, Python app source files.

---

## Migrated tearsheet services (Step 2C / 2D)

| Service | Old port | New port | `debug.py` batch file |
|---------|----------:|---------:|------------------------|
| TKP Tearsheet | 8076 | 8301 | `Tearsheet Generator\reboot_tkp_ts.bat` |
| TCP Tearsheet | 8078 | 8302 | `Tearsheet Generator\reboot_tcp_ts.bat` |
| Y&Q Tearsheet | 8071 | 8303 | `Tearsheet Generator\reboot_yq_ts.bat` |
| Momentum Pacer Tearsheet | 8079 | 8304 | `Tearsheet Generator\reboot_mp_ts.bat` |

---

## 1. Batch files changed

**None.**

No `.bat` file in scope contained a numeric port, `--port` flag, or `PORT` / `FLASK_RUN_PORT` / `DASH_*` environment variable referencing the old tearsheet ports.

---

## 2. Exact old port → new port changes in batch files

**N/A** — no port literals were present to update.

Expected mapping (for a future **Python / launcher** step, not applied here):

| Service | Old | New |
|---------|----:|----:|
| TKP Tearsheet | 8076 | 8301 |
| TCP Tearsheet | 8078 | 8302 |
| Y&Q Tearsheet | 8071 | 8303 |
| Momentum Pacer Tearsheet | 8079 | 8304 |

---

## 3. Batch files inspected but not changed

### Primary launchers (migrated services)

| File | Invokes | Port in `.bat`? | Action |
|------|---------|-----------------|--------|
| `Tearsheet Generator\reboot_tkp_ts.bat` | `python tkp_ts.py` | No | Not changed |
| `Tearsheet Generator\reboot_tcp_ts.bat` | `python tcp_ts.py` | No | Not changed |
| `Tearsheet Generator\reboot_yq_ts.bat` | `python yq_ts.py` | No | Not changed |
| `Tearsheet Generator\reboot_mp_ts.bat` | `set MP_TS_PRODUCTION=1` then `python mp_ts.py` | No (`MP_TS_PRODUCTION` only) | Not changed |

### Other tearsheet-related `.bat` files (inspected)

| File | Why not changed |
|------|-----------------|
| `Tearsheet Generator\reboot_gold_maker.bat` | TGM / Gold Maker — **not** migrated (Step 2C skipped); still port 8075 |
| `Tearsheet Generator\run_tsgen.bat` | Compare Tearsheets / TS Generator — **not** migrated; still port 8077 |
| `Tearsheet Generator\run_tsgen_user.bat` | Same as `run_tsgen.bat` — no port |
| `Tearsheet Generator\run_all_services.bat` | Calls `launch_all_services.py` — multi-service; no per-service port |

---

## 4. Skipped services and why

| Service | Port status | Batch file | Reason skipped |
|---------|-------------|------------|----------------|
| **Compare Tearsheets** | 8077 (unchanged) | `run_tsgen.bat` | Safe To Change = **No** in Step 2B; not updated in 2C/2D |
| **TGM Tearsheet** | 8075 (unchanged) | `reboot_gold_maker.bat` | Safe To Change = **No** (shares port with Gold Maker alias); not updated in 2C/2D |
| **Gold Maker** (alias) | 8075 | `reboot_gold_maker.bat` | Not an active `debug.py` `sites` row; same bat as TGM |

---

## 5. Remaining old tearsheet ports (not in batch files)

Ports are defined in **Python entrypoints** called by the reboot `.bat` files. These still use pre-migration ports and must be updated in a **later step** (app source, not batch):

| Service | File | Old port reference |
|---------|------|-------------------|
| TKP Tearsheet | `Tearsheet Generator\tkp_ts.py` | `app.run(debug=True, port=8076)` |
| TCP Tearsheet | `Tearsheet Generator\tcp_ts.py` | `app.run(debug=True, port=8078)` |
| Y&Q Tearsheet | `Tearsheet Generator\yq_ts.py` | `app.run(debug=True, port=8071)` |
| Momentum Pacer Tearsheet | `Tearsheet Generator\Momentum Pacer\mp_ts.py` | `port=8079`, print URL `127.0.0.1:8079` |

### Skipped tearsheets (intentional — still old ports in Python)

| Service | File | Port |
|---------|------|-----:|
| Compare / TS Generator | `Tearsheet Generator\tsgen.py` (if applicable) | 8077 — verify in app step |
| TGM / Gold Maker | `Tearsheet Generator\Gold_Maker_ts.py` (if applicable) | 8075 — verify in app step |

### Batch file search

Ripgrep over `Tearsheet Generator\*.bat` and `*.cmd` / `*.ps1` / `*.env`: **zero** matches for `8076`, `8078`, `8071`, `8079`, or `port` / `PORT`.

---

## Conclusion

Step 2E batch-only work is **complete with zero `.bat` edits**: the tearsheet reboot scripts delegate to Python with **hardcoded** `app.run(..., port=...)` values. `debug.py` and Manager config already expect **8301–8304** for the four safe tearsheets; those apps will not listen on the new ports until the corresponding **`.py`** files (and any kill/netstat scripts) are updated in a follow-up step.

---

*End of Step 2E results.*
