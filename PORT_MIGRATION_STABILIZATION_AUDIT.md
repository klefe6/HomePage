# Port Migration — Stabilization Audit (Safe To Change = Yes Only)

**Date:** 2026-05-19  
**Scope:** The **18** services marked **Safe To Change = Yes** in `PORT_MIGRATION_STEP_2B_MAPPING.md`.  
**Out of scope:** All **Safe To Change = No** services (10 active sites + appendix), Cloudflare remote, GitHub, further port migrations.

**Sources read (per instructions):**  
`PORT_MIGRATION_STEP_2B_MAPPING.md`, `PORT_MIGRATION_STEP_2C_DEBUGPY_RESULTS.md`, `PORT_MIGRATION_STEP_2D_CONFIG_RESULTS.md`, `PORT_MIGRATION_STEP_2F_TEARSHEETS_BIND_RESULTS.md`, `PORT_MIGRATION_STEP_2G_TRADING_DASHBOARDS_RESULTS.md`, `PORT_MIGRATION_STEP_2H_FILTERED_ARTICLES_RESULTS.md`, `PORT_MIGRATION_STEP_2I_AGM_RESULTS.md`, `PORT_MIGRATION_STEP_2J_BTC_RESULTS.md`, `PORT_MIGRATION_STEP_2K_SR3_RESULTS.md`, `PORT_MIGRATION_STEP_2L_AGENT_CONTROL_RESULTS.md`, `PORT_MIGRATION_STEP_2M_CTA_RESULTS.md`.

**Live checks (this audit only):**  
- TCP connect to `127.0.0.1:<port>` (non-destructive; infers “listening”).  
- Optional short `HTTP GET` to each service’s `sites[].localhost_url` from `debug.py` when the port was accepting connections.  
- **Did not:** start or stop services, kill processes, or mass-edit files.

**Important:** Listener and HTTP results reflect **machine state at audit time** and change as you start/stop apps.

---

## 1. Executive summary

| Theme | Finding |
|-------|---------|
| **Config alignment** | For all **18** services, **`debug.py`** `SERVICE_PORTS` / `sites[].localhost_url` ports match **`Manager/service_config.py`** on the corresponding entry (including name mapping: *Filtered Articles* ↔ `TWIFO Sharing`, *QuantLab Monitor* ↔ `QuantLab Dashboard`, *Almanac* ↔ `Almanac Futures`). |
| **Bind migration** | Steps **2F–2M** document updated bind/start paths for each Yes service; no additional port migration was performed in this audit. |
| **Runtime (audit snapshot)** | Only **4** of **18** expected ports accepted a TCP connection on `127.0.0.1`: **BTC Cycle (8801)**, **BTC Macro (8802)**, **SR3 CVOL (8701)**, **CTA Outreach Backend (8902)**. **HTTP GET** to the configured `localhost_url` returned **200** for those four where probed. The other **14** ports were **not listening** at check time → **Needs restart** (or processes never started), not a config/bind mismatch. |
| **CTA** | **`reboot_cta.bat`** and **`start_all.bat`** echo lines and backend `uvicorn` port are consistent with **8901 / 8902**. **`launch_all_services.py` includes CTA**: backend in **`FASTAPI_APPS`** (Phase 4), frontend in **`NEXTJS_APPS`** (Phase 6) with `npx next dev -p {port}` from config — classify any gap as **operational** (process not running, Phase order, compile time), **not** “missing from launcher.” |
| **Launcher nuance** | `launch_all_services.py` still uses **generic port ranges** for Docker classification (see Step 2D); that does **not** remove CTA from the launcher but may affect **classification** of edge cases — separate hardening, not rollback of port values. |

---

## 2. Eighteen-service status table

**Legend — `status`:**  
- **OK** — Config aligned; bind step completed; port listening; HTTP 200 on `localhost_url` (audit snapshot).  
- **Needs restart** — Config/bind OK; port not listening (or HTTP not probed).  
- **Config mismatch** — `debug.py` vs `service_config` port differ (none found).  
- **Bind missing** — No migrated bind artifact per step docs (none for this 18).  
- **Unclear** — Not used below.

**`sc` key** = key in `Manager/service_config.py` (`BAT_SERVICES`, `STREAMLIT_APPS`, `FASTAPI_APPS`, or `NEXTJS_APPS`).

| Service | Expected new port | debug.py | service_config.py | Bind / start updated (per 2F–2M) | Primary start / reboot path (debug or config) | Listening (127.0.0.1) | HTTP GET `localhost_url` | status |
|---------|------------------:|---------:|--------------------:|:--------------------------------:|--------------------------------------------------|:-----------------------:|:--------------------------:|:-------|
| AGM Allocation | 8511 | 8511 | 8511 | Yes | `AGM_Allocation\reboot_agm_allocation.bat` | No | — | Needs restart |
| AGM CO | 8512 | 8512 | 8512 | Yes | `AGM CO\reboot_agm_co.bat` | No | — | Needs restart |
| Agent Control Center | 8601 | 8601 | 8601 | Yes | `Agent Control Center\start_server.bat` + `config.py` (FASTAPI uses `main.py`) | No | — | Needs restart |
| Almanac | 8105 | 8105 | 8105 | Yes | `Almanac Futures\reboot_almanac.bat` | No | — | Needs restart |
| BTC Cycle Analysis | 8801 | 8801 | 8801 | Yes | `BTCAnalysis\start_btc_analysis.bat` | Yes | 200 | OK |
| BTC Macro Classes | 8802 | 8802 | 8802 | Yes | `BTCClasses\start_btc_classes.bat` | Yes | 200 | OK |
| CTA Outreach | 8901 | 8901 | 8901 | Yes | `CTA\reboot_cta.bat` / `frontend\package.json` `dev` (NEXTJS also `npx next dev -p 8901`) | No | — | Needs restart |
| CTA Outreach Backend | 8902 | 8902 | 8902 | Yes | `CTA\backend\start_backend.bat` | Yes | 200 | OK |
| Filtered Articles | 8401 | 8401 | 8401 (TWIFO Sharing) | Yes | `TWIFO_Sharing\reboot_twifo.bat` | No | — | Needs restart |
| Momentum Pacer Tearsheet | 8304 | 8304 | 8304 | Yes | `Tearsheet Generator\reboot_mp_ts.bat` | No | — | Needs restart |
| QuantLab Monitor | 8103 | 8103 | 8103 (QuantLab Dashboard) | Yes | `QuantLab\reboot_dashboard.bat` (Streamlit in launcher) | No | — | Needs restart |
| Sector Ratio | 8104 | 8104 | 8104 | Yes | `GSR\reboot_gsr.bat` | No | — | Needs restart |
| SR3 CVOL Monitor | 8701 | 8701 | 8701 | Yes | `sr3_claude\start_sr3_claude.bat` | Yes | 200 | OK |
| SR3 Dashboard | 8702 | 8702 | 8702 | Yes | `CME-CVOL-IV-Rank-Monitor\start_sr3_dashboard.bat` | No | — | Needs restart |
| TCP Tearsheet | 8302 | 8302 | 8302 | Yes | `Tearsheet Generator\reboot_tcp_ts.bat` | No | — | Needs restart |
| TKP Tearsheet | 8301 | 8301 | 8301 | Yes | `Tearsheet Generator\reboot_tkp_ts.bat` | No | — | Needs restart |
| VizLab | 8110 | 8110 | 8110 | Yes | `VizLab\reboot_vizlab.bat` | No | — | Needs restart |
| Y&Q Tearsheet | 8303 | 8303 | 8303 | Yes | `Tearsheet Generator\reboot_yq_ts.bat` | No | — | Needs restart |

---

## 3. Services that are fully OK (audit snapshot)

At the time of the TCP/HTTP sweep:

- **BTC Cycle Analysis** (8801)  
- **BTC Macro Classes** (8802)  
- **SR3 CVOL Monitor** (8701)  
- **CTA Outreach Backend** (8902)  

*Interpretation:* Config and binds match; these processes were accepting connections. Other services may be OK when started — they were simply not listening during the check.

---

## 4. Services that only need restart (or start)

The following had **no listener** on the **new** port at audit time (config/bind assumed correct from Steps 2C–2M):

- AGM Allocation, AGM CO, Agent Control Center, Almanac, CTA Outreach **frontend**, Filtered Articles, Momentum Pacer, QuantLab Monitor, Sector Ratio, SR3 Dashboard, TCP, TKP, VizLab, Y&Q  

**Action:** Use `debug.py` **Reboot** targets (`SERVICE_BAT_FILES`), `CTA\reboot_cta.bat`, or `Manager` launch flows; no port re-migration required.

---

## 5. Services with config mismatch

**None** among the 18: every `debug.py` port matched the corresponding `service_config.py` port (including mapped keys above).

---

## 6. Services with bind/start mismatch

**None identified** against Step **2F–2M** deliverables: each service’s documented bind file or startup command was updated to the new port in the cited step results.

**Residual risk (informational, not “mismatch”):**  
- Some **Markdown** or **example env** files under project trees may still mention old ports (called out in several step result docs). Those do not change runtime bind until someone follows stale docs.

---

## 7. Services not handled by `launch_all_services.py`

**None of the 18** are omitted from the launcher **model**:

| Mechanism | Services (Yes = 18 subset) |
|-----------|----------------------------|
| **BAT_SERVICES** (Phase 1) | TWIFO/Filtered, TKP, TCP, Y&Q, Momentum Pacer, Sector Ratio, Almanac, AGM ×2, BTC ×2, SR3 ×2 |
| **STREAMLIT_APPS** (Phase 3) | QuantLab Dashboard (= QuantLab Monitor) |
| **FASTAPI_APPS** (Phase 4) | Agent Control Center, CTA Outreach Backend |
| **NEXTJS_APPS** (Phase 6) | VizLab, CTA Outreach |

**Note:** `service_config.py` comments that CTA bats are avoided for duplicate launch; **`launch_all_services.py`** still starts CTA via **FastAPI + Next.js** entries, not via `BAT_SERVICES` duplicate rows.

---

## 8. CTA-specific findings

| Check | Result |
|-------|--------|
| **8901 listening** | **No** at audit time (frontend not running). |
| **8902 listening** | **Yes**; **HTTP 200** on `http://127.0.0.1:8902/`. |
| **`reboot_cta.bat`** vs **8901/8902** | **Consistent** (netstat kill, `uvicorn --port 8902`, `npm run dev` → `package.json` **`-p 8901`**, echoed URLs). |
| **`start_all.bat`** summary | **Consistent** with **8901 / 8902** (per Step 2M). |
| **`launch_all_services.py` includes CTA?** | **Yes** — `CTA Outreach Backend` in **`FASTAPI_APPS`**, `CTA Outreach` in **`NEXTJS_APPS`**. If the frontend appears “missing,” treat as **Needs separate operational check** (Phase 6 order, `npx` path, window closed, compile timeout), **not** as “excluded from launcher.” |

---

## 9. Recommended rollback points (if needed)

| Layer | Rollback lever |
|-------|----------------|
| **Dashboard + ports** | `HomePage/debug.py` — revert `SERVICE_PORTS` / `sites[].localhost_url` to pre–Step 2C values (or restore from `_port_migration_backups_phase2` if you keep that tree). |
| **Manager** | `Manager/service_config.py` (and local `cloudflare_tunnel_config.yaml` if edited) from the same backup set. |
| **Per-repo binds** | Git working copies / backups per service (`vite.config.js`, `package.json`, `*.bat`, `*.py` defaults) per Step **2F–2M** result files. |

Prefer **tagged commit** or **copy of backup folder** before any wide revert.

---

## 10. Recommended next actions (before touching more ports)

1. **Stabilize runtime:** Restart (or start) each **Needs restart** service using existing bats / `reboot_cta.bat` / `launch_all_services.py` phases; confirm **Service Dashboard** (`debug.py`) health on **127.0.0.1** URLs.  
2. **CTA:** Ensure **two long-lived processes** (backend + frontend) stay up; confirm **`NEXT_PUBLIC_API_BASE_URL`** in `CTA\frontend\.env.local` matches **8902** (done in 2M).  
3. **Tunnel / public ingress:** When ready, apply **local** tunnel YAML changes remotely (out of scope here); until then, public URLs may still target **old** ingress ports.  
4. **Launcher hardening (optional):** Revisit **Docker port-range heuristics** in `launch_all_services.py` (Step 2D note) so **8901** is not misclassified — **not** a bind migration rollback.  
5. **Doc sweep (optional):** Align stray README / `CONFIGURATION.md` / `env.local.example.txt` with new ports to reduce human error.  
6. **Explicitly pause port work** on **Safe To Change = No** services until a separate plan exists.

---

## 11. Step-result crosswalk (bind work completed)

| Step | Group | Bind / start artifacts (summary) |
|------|-------|-----------------------------------|
| 2F | Tearsheets | TKP, TCP, Y&Q, Momentum Pacer `*_ts.py` (8301–8304) |
| 2G | Trading dashboards | QuantLab bat, GSR, Almanac bat, VizLab `package.json` / bat (8103–8105, 8110) |
| 2H | Filtered Articles | TWIFO `twifo.py`, bat, env example paths (8401) |
| 2I | AGM | `AGM_Allocation` `app.py` + bat; `AGM CO` `serve.py` + bat (8511–8512) |
| 2J | BTC | `BTCAnalysis` / `BTCClasses` `vite.config.js` (8801–8802) |
| 2K | SR3 | `sr3_claude` Vite; SR3 Dashboard `start_sr3_dashboard.bat` (8701–8702) |
| 2L | Agent | `Agent Control Center` `config.py` + `dummy_agent.py` (8601) |
| 2M | CTA | Frontend `package.json`, `.env.local`, `lib/api.ts`, bats under `CTA\` + backend `start_backend.bat` (8901–8902) |

---

*End of stabilization audit.*
