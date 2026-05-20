# Port Rename Plan — Phase 1 Inventory

**Generated:** 2026-05-19  
**Scope:** Inspection only — no ports, Cloudflare, GitHub, or batch files were changed.  
**Primary source:** `HomePage/debug.py` (Service Dashboard)  
**Cross-references:** `Manager/service_config.py`, `Manager/cloudflare_tunnel_config.yaml`, `Manager/launch_all_services.py`, `HomePage/main.py`

---

## Executive summary

| Metric | Count |
|--------|------:|
| **Active websites on the debug dashboard** (`sites` list) | **28** |
| **Entries in `SERVICE_PORTS` (including config-only / commented)** | **31** |
| **Debug dashboard itself** (runs `debug.py`, not listed in `sites`) | **1** (port **8006**) |
| **Duplicate ports among active dashboard sites** | **0** |
| **Duplicate ports in full `SERVICE_PORTS` map** | **2 pairs** (see below) |
| **Sites with no Cloudflare/public hostname** (localhost-only public URL) | **1** |
| **Sites missing a start `.bat` in `SERVICE_BAT_FILES`** | **2** |

The “~40 websites” estimate likely includes launcher-only services (Import Dropbox, Price Dashboard, Gold Maker as separate from TGM, ES Historical, Debug Page, Docker API ports, and homepage-only links such as File Manager and AI Professor). Those are documented in the **Related config** section; they are **not** all rows on the debug dashboard today.

---

## How `debug.py` manages websites

For each service, `debug.py` maintains parallel dictionaries:

| Dict | Purpose |
|------|---------|
| `sites` | Display name, public URL, localhost health URL, description, auto `site_key` slug |
| `SERVICE_FOLDERS` | Project folder under `C:\Coding Projects` |
| `SERVICE_BAT_FILES` | Windows batch file used for Kill/Launch/Reboot |
| `SERVICE_PORTS` | Port used for kill-by-port and PID helpers |
| `DOCKER_COMPOSE_FILES` | Absolute path to compose file (Docker services only) |

**Status checking:** The UI loads with status `Checking...`, then the browser calls `GET /check_site/<site_key>`. That route uses `check_service_health()` → HTTP `GET` on `localhost_url` (fallback: `url`) with exponential backoff (1s, 2s, 4s…). Docker services (`Trading Video Library`, `Summary Engine`) use a longer timeout (10s) and more retries (5). Diagnostic detail: `GET /debug_health/<site_key>`.

**Debug dashboard port:** `debug.py` binds to `PORT` env or **8006** (`if __name__ == '__main__'`). It is **not** a row in `sites`.

---

## Duplicate ports

### Among active `sites` entries (28)

None — each active dashboard site has a unique port in `SERVICE_PORTS` for its display name.

### In full `SERVICE_PORTS` (includes hidden aliases)

| Port | Services sharing it | Notes |
|------|---------------------|-------|
| **8075** | `TGM Tearsheet`, `Gold Maker` | Same `reboot_gold_maker.bat`; Gold Maker is in `SERVICE_*` but **not** in `sites` |
| **8081** | `ES Options`, `ES Historical Data` | Same `reboot_es_historical_data.bat`; only **ES Options** is in `sites` |

### Cross-repo port collisions (not in `SERVICE_PORTS` but affect launcher)

| Port | Consumers | Risk |
|------|-----------|------|
| **8000** | Trading Video Library Docker API; Order Flow Website FastAPI backend | Cannot run both APIs on 8000 simultaneously |
| **8001** | Summary Engine Docker API; `TWIFO_Sharing/reboot_import_dropbox.bat` (Streamlit) | **Config drift:** `service_config.py` says Import Dropbox **8009**, bat file uses **8001** |

---

## Hostname / URL prefix mismatches (debug vs tunnel vs homepage)

Several public hostnames differ between `debug.py`, `Manager/cloudflare_tunnel_config.yaml`, and `HomePage/main.py`:

| Service | `debug.py` public URL | Cloudflare tunnel / `service_config` | `main.py` homepage |
|---------|----------------------|----------------------------------------|-------------------|
| Homepage | `home.hcresearch.ltd` | `homepage.hcresearch.ltd` | (not listed as tile) |
| Sector RRG | `sector.hcresearch.ltd` | `sector-rrg.hcresearch.ltd` | `sector.hcresearch.ltd` |
| Compare Tearsheets | `compare-ts.hcresearch.ltd` | `ts-generator.hcresearch.ltd` → port 8077 | `compare-ts.hcresearch.ltd` |
| TGM / Gold | `tgm-ts.hcresearch.ltd` (TGM in sites) | `tgm-ts.hcresearch.ltd` → 8075 | `gold.hcresearch.ltd` for Gold Maker tile |
| ES Options | `options.hcresearch.ltd` | `es-historical.hcresearch.ltd` → 8081 | both `options` and `es-historical` tiles |
| AGM Allocation | `agm1.hcresearch.ltd` | `agm-allocation.hcresearch.ltd` | (not on homepage) |
| Trading Video Library | `tvl.hcresearch.ltd` | `trading-video-library.hcresearch.ltd` | (not on homepage) |
| Agent Control Center | `agents.hcresearch.ltd` | `agent-control.hcresearch.ltd` (mapping only; tunnel uses `agents`) | `agents.hcresearch.ltd` |

Resolve these in Phase 2 when standardizing Cloudflare prefixes.

---

## Inactive, legacy, or duplicate appearances

| Item | Status | Evidence |
|------|--------|----------|
| **Price Dashboard** | Commented out of `sites`; still in `Manager/service_config.py` (port 8002) | `# {"name": "Price Dashboard"...}` in `debug.py` |
| **Gold Maker** | In `SERVICE_*` but not `sites`; same port/bat as TGM | Duplicate of TGM tearsheet stack |
| **ES Historical Data** | In `SERVICE_*` but not `sites`; same port/bat as ES Options | Renamed/consolidated to “ES Options” on dashboard |
| **Order Flow Website** | Active in `sites` but **no** `SERVICE_BAT_FILES` entry | Started via `Manager` Next.js + FastAPI config |
| **SriPNL** | Active in `sites` but **no** `SERVICE_BAT_FILES` entry | Started via `Manager` Dash `SriPNL/app.py` |
| **Database Filtering System** | On homepage (`filemanager.hcresearch.ltd`) | **Not** in `debug.py` |
| **AI Professor** | On homepage (`aiprof.hcresearch.ltd`) | **Not** in `debug.py` |
| **TWIFO Import Dropbox** | In launcher (`service_config`, port 8009) | **Not** in `debug.py` |

---

## Related config files (besides `debug.py`)

| File | What it defines |
|------|-----------------|
| `Manager/service_config.py` | Launcher ports, bat paths, Dash/Streamlit/FastAPI/Docker/Next.js apps, `CLOUDFLARE_DOMAINS` |
| `Manager/cloudflare_tunnel_config.yaml` | Hostname → `localhost` port ingress rules |
| `Manager/launch_all_services.py` | Orchestrates all `service_config` services + opens debug URL |
| `Manager/restart_debug_page.bat` | Restarts `debug.py` on port **8006** |
| `HomePage/reboot_debug.bat`, `restart_debug.py`, `launch_service_dashboard.bat` | Alternate debug restarters |
| `HomePage/main.py` | Public homepage tiles and URLs (broader than debug list) |
| `Manager/PORT_MAPPING.md`, `CLOUDFLARE_TUNNEL_SETUP.md` | Historical port/hostname documentation (may be stale) |
| `Manager/pm2_monitor.py`, `pm2_config.json` | Legacy port monitoring |
| Per-project `reboot_*.bat` / `start_*.bat` | Actual bind ports in each app (must change in Phase 2) |

---

## Proposed port grouping logic (Phase 2)

**Pattern:** `8` + **G** + **S** + **N** → four-digit port `8GSN`

| G | Category | Examples |
|---|----------|----------|
| **0** | Platform / portal / utilities | Debug, Homepage, Price (legacy), Import Dropbox |
| **1** | Trading dashboards & analytics | Sector RRG, Optimizer, QuantLab, Almanac, Sector Ratio, SriPNL, VizLab |
| **2** | Market data & execution tools | ES Options, Order Flow (FE/BE) |
| **3** | Tearsheets | TKP, TCP, Y&Q, Momentum Pacer, TGM, Compare |
| **4** | Content & media (articles, video, summary) | Filtered Articles, TVL, Summary Engine (+ API ports) |
| **5** | AGM / Algominds | AGM Allocation, AGM CO |
| **6** | AI / agents | Agent Control Center |
| **7** | Rates / vol (SR3) | SR3 CVOL Monitor, SR3 Dashboard |
| **8** | BTC / crypto research | BTC Cycle, BTC Macro Classes |
| **9** | CTA / outreach / CRM | CTA frontend, CTA backend |

**S** = sub-group (e.g. `4` = Docker API, `0` = primary UI). **N** = instance 1–9 within that sub-group.

All proposed ports below are **unique** and in the `8xxx` range.

---

## Master inventory and rename proposal

### A. Active debug dashboard sites (28)

| Current Name | Current Port | Current URL Prefix | Purpose | Group Recommendation | Suggested New Port | Suggested URL Short Word | Confidence | Notes |
|--------------|-------------:|--------------------|---------|---------------------|-------------------:|--------------------------|------------|-------|
| AGM Allocation | 1001 | `agm1` | AGM Excel allocation + email generator (Flask) | 5 — AGM | 8511 | `agmalloc` | High | Tunnel uses `agm-allocation`; debug uses `agm1` |
| AGM CO | 3010 | `agmco` | Client onboarding tracker (Basic Auth, `/health`) | 5 — AGM | 8512 | `agmco` | High | Health check uses `/health` path |
| Agent Control Center | 8007 | `agents` | AI agent management UI (FastAPI) | 6 — AI | 8601 | `agents` | High | `service_config` maps `agent-control` but tunnel uses `agents` |
| Almanac | 8072 | `almanac` | Trading almanac / historical patterns (Dash) | 1 — Trading dashboards | 8105 | `almanac` | High | |
| BTC Cycle Analysis | 5175 | `btc` | BTC cycle sector RS analysis (Vite/React) | 8 — BTC | 8801 | `btc` | High | |
| BTC Macro Classes | 5177 | `btcc` | BTC vs macro RRG (Vite/React) | 8 — BTC | 8802 | `btcc` | High | |
| Compare Tearsheets | 8077 | `compare-ts` | Side-by-side tearsheet comparison | 3 — Tearsheets | 8306 | `compare` | Medium | Tunnel/doc: `ts-generator` → same port; unify hostname in Phase 2 |
| CTA Outreach | 3000 | `ctaout` | CTA lead board (Next.js) | 9 — CTA | 8901 | `cta` | High | |
| CTA Outreach Backend | 9000 | `ctabackend` | CTA FastAPI API | 9 — CTA | 8902 | `ctapi` | High | |
| ES Options | 8081 | `options` | ES options / historical data dashboard | 2 — Market data | 8201 | `options` | Medium | Shares bat/port with legacy “ES Historical”; tunnel uses `es-historical` |
| Filtered Articles | 8065 | `articles` | TWIFO article sharing (Dash) | 4 — Content | 8401 | `articles` | High | Bat: `reboot_twifo.bat`; tunnel also has `twifo` alias |
| Homepage | 8005 | `home` | Main internal homepage (Dash) | 0 — Platform | 8001 | `home` | High | Tunnel: `homepage`; debug: `home` |
| Momentum Pacer Tearsheet | 8079 | `agm-ts` | Momentum Pacer tearsheet (Algominds) | 3 — Tearsheets | 8304 | `mpacer` | High | Public prefix `agm-ts` is overloaded (AGM vs Momentum Pacer) |
| Order Flow Website | 8012 | *(none — localhost only)* | Trading journal (Next.js FE) | 2 — Market data | 8202 | `flow` | Medium | No public URL in `sites`; backend on **8000** via Manager (not in `SERVICE_PORTS`) |
| QuantLab Monitor | 8501 | `quantlab` | QuantLab Streamlit monitor | 1 — Trading dashboards | 8103 | `quantlab` | High | |
| Sector RRG | 8003 | `sector` | Sector relative strength / RRG | 1 — Trading dashboards | 8101 | `sector` | Medium | Tunnel: `sector-rrg` |
| Sector Ratio | 8080 | `secratio` | Sector ratio processing | 1 — Trading dashboards | 8104 | `secratio` | High | |
| SriPNL | 7878 | `amf` | MNQ strategy PnL dashboard | 1 — Trading dashboards | 8106 | `amf` | Medium | **No bat in debug**; launched via `service_config` Dash |
| SR3 CVOL Monitor | 4000 | `sr3-v1` | SR3 SOFR IV Rank / CVOL | 7 — Rates | 8701 | `sr3` | High | |
| SR3 Dashboard | 4001 | `sr3-v2` | SR3 rates vol dashboard | 7 — Rates | 8702 | `sr3dash` | High | |
| Strategy Optimizer | 8004 | `optimizer` | Strategy optimization / backtest | 1 — Trading dashboards | 8102 | `optimizer` | High | Tunnel: `strategy-optimizer` |
| Summary Engine | 3001 | `summary` | Content summarization (Docker FE; API **8001**) | 4 — Content | 8420 (UI), 8421 (API) | `summary` | Medium | Health check uses FE port 3001 only |
| TGM Tearsheet | 8075 | `tgm-ts` | TGM tearsheet generator | 3 — Tearsheets | 8305 | `tgm` | High | Same bat/port as Gold Maker alias |
| TCP Tearsheet | 8078 | `tcp-ts` | TCP tearsheet generator | 3 — Tearsheets | 8302 | `tcp` | High | |
| TKP Tearsheet | 8076 | `tkp-ts` | TKP tearsheet generator | 3 — Tearsheets | 8301 | `tkp` | High | Daily restart in `service_config` |
| Trading Video Library | 3003 | `tvl` | Trading video library (Docker FE; API **8000**) | 4 — Content | 8410 (UI), 8411 (API) | `tvl` | Medium | Tunnel: `trading-video-library`; API 8000 conflicts with Order Flow BE |
| VizLab | 8011 | `vizlab` | 3D quant visualization (Next.js) | 1 — Trading dashboards | 8110 | `vizlab` | High | |
| Y&Q Tearsheet | 8071 | `yq-ts` | Y&Q tearsheet generator | 3 — Tearsheets | 8303 | `yq` | High | |

### B. Managed in `SERVICE_*` but not on dashboard (3)

| Current Name | Current Port | Current URL Prefix | Purpose | Group Recommendation | Suggested New Port | Suggested URL Short Word | Confidence | Notes |
|--------------|-------------:|--------------------|---------|---------------------|-------------------:|--------------------------|------------|-------|
| Gold Maker | 8075 | `gold` (homepage) / `tgm-ts` (tunnel) | Legacy name for TGM/Gold tearsheet | 3 — Tearsheets | 8305 | `gold` | Medium | **Consolidate with TGM** or keep as alias only |
| ES Historical Data | 8081 | `es-historical` | Legacy name for ES dashboard | 2 — Market data | 8201 | `eshist` | Medium | **Consolidate with ES Options** |
| Price Dashboard | 8002 (commented) | `price` / `price-dashboard` | Real-time price dashboard | 0 — Platform (legacy) | 8002 | `price` | Low | Commented out of `sites`; still launched by Manager |

### C. Debug console itself (1)

| Current Name | Current Port | Current URL Prefix | Purpose | Group Recommendation | Suggested New Port | Suggested URL Short Word | Confidence | Notes |
|--------------|-------------:|--------------------|---------|---------------------|-------------------:|--------------------------|------------|-------|
| Debug Page / Service Dashboard | 8006 | `debug` (+ `dev` alias) | This dashboard (`debug.py`) | 0 — Platform | 8000 | `debug` | High | Not in `sites`; `dev.hcresearch.ltd` also points to 8006 |

### D. Launcher-only (not in `debug.py`) — for Phase 2 awareness

| Current Name | Current Port | Current URL Prefix | Purpose | Group Recommendation | Suggested New Port | Suggested URL Short Word | Confidence | Notes |
|--------------|-------------:|--------------------|---------|---------------------|-------------------:|--------------------------|------------|-------|
| TWIFO Import Dropbox | 8009 (`service_config`) / **8001** (bat) | `import-dropbox` | Streamlit import tool | 4 — Content | 8402 | `import` | Low | **Fix 8001 vs 8009 drift first** |
| Database Filtering System | Unknown | `filemanager` | ZH article DB filtering | — | TBD | `files` | Low | Homepage only; port not in `debug.py` |
| AI Professor | Unknown | `aiprof` | AI Professor tool | 6 — AI | TBD | `aiprof` | Low | Homepage only |

---

## Suggested URL short words — uniqueness check

All short words in sections **A** and **C** are unique. Section **B** `gold` vs **A** `tgm` — if both kept live, use `gold` only for legacy redirect. Section **D** words are provisional.

---

## Manual updates required later (Phase 2+)

### Cloudflare Tunnel (`Manager/cloudflare_tunnel_config.yaml`)

- Update every `service: http://localhost:PORT` to match new ports.
- Reconcile duplicate/conflicting hostnames (`home` vs `homepage`, `sector` vs `sector-rrg`, `compare-ts` vs `ts-generator`, `tvl` vs `trading-video-library`, `agm1` vs `agm-allocation`, `options` vs `es-historical`, `gold` vs `tgm-ts`).
- Add missing ingress rules if new public sites get prefixes (e.g. Order Flow `flow`, BTC, CTA, AGM CO, SR3).
- Register new DNS routes for any renamed hostnames.

### GitHub

- No GitHub Actions or repo settings were inspected for port env vars; check each subproject’s `.env`, `.env.local`, `NEXT_PUBLIC_*`, and Docker compose publish mappings before merging port changes.
- If tunnel credentials or hostname docs live in repo secrets/README, update after Cloudflare changes.

### Per-project (batch files, compose, app config)

- Every `reboot_*.bat`, `start_*.bat`, `docker-compose.yml`, Streamlit/Dash/uvicorn/Next `-p` / `--port` flags referencing old ports.
- `Manager/service_config.py` (launcher source of truth alongside `debug.py`).
- `HomePage/debug.py` (`sites`, `SERVICE_PORTS`, localhost URLs).
- Order Flow: frontend **8012**, backend **8000** — both must move together.
- Docker stacks: map both published UI and API ports (TVL, Summary Engine).

---

## Phase 2 implementation order (recommended)

1. Resolve **8000 / 8001** collisions and Import Dropbox **8001 vs 8009** documentation.
2. Merge or drop legacy aliases (**Gold Maker**, **ES Historical Data**).
3. Assign final Cloudflare short words (table above).
4. Migrate **platform (80xx)** and **tearsheets (83xx)** first (most cross-references).
5. Migrate **Docker content (84xx)** including API ports.
6. Migrate **non-8xxx** ports (AGM 1001/3010, CTA 3000/9000, SR3 4000/4001, BTC 5175/5177, SriPNL 7878).
7. Update debug dashboard + launcher + tunnel in one coordinated cutover.

---

*End of Phase 1 document.*
