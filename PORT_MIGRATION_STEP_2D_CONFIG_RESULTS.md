# Port Migration — Step 2D Config Results

**Date:** 2026-05-19  
**Scope:** Align Manager config and proposed tunnel YAML with Step 2C `debug.py` safe port changes (18 services).  
**Not edited:** `debug.py`, batch files, project repos, Cloudflare remote, GitHub.

---

## 1. Files changed

| File | Changed |
|------|---------|
| `Manager/service_config.py` | **Yes** — 18 service port/url updates |
| `Manager/cloudflare_tunnel_config.yaml` | **Yes** — migration comment + 14 ingress port updates |
| `Manager/launch_all_services.py` | **No** — inspected only |
| `HomePage/main.py` | **No** — inspected only (no port literals) |

---

## 2. Port references changed

All mappings match Step 2C (`debug.py` safe rows).

### `Manager/service_config.py`

| Config key | Field | Old | New |
|------------|-------|----:|----:|
| TWIFO Sharing (Filtered Articles) | `port` | 8065 | 8401 |
| TKP Tearsheet | `port` | 8076 | 8301 |
| TCP Tearsheet | `port` | 8078 | 8302 |
| Y&Q Tearsheet | `port` | 8071 | 8303 |
| Momentum Pacer Tearsheet | `port` | 8079 | 8304 |
| Sector Ratio | `port` | 8080 | 8104 |
| Almanac Futures | `port` | 8072 | 8105 |
| Almanac Futures | comment | port 8072 | port 8105 |
| AGM Allocation | `port` | 1001 | 8511 |
| AGM CO | `port` | 3010 | 8512 |
| BTC Cycle Analysis | `port` | 5175 | 8801 |
| BTC Macro Classes | `port` | 5177 | 8802 |
| SR3 CVOL Monitor | `port` | 4000 | 8701 |
| SR3 Dashboard | `port` | 4001 | 8702 |
| QuantLab Dashboard | `port`, `url` | 8501 | 8103 |
| Agent Control Center | `port`, `url` | 8007 | 8601 |
| CTA Outreach Backend | `port`, `url` | 9000 | 8902 |
| VizLab | `port`, `url` | 8011 | 8110 |
| CTA Outreach | `port`, `url` | 3000 | 8901 |

`CLOUDFLARE_DOMAINS` — **unchanged** (hostnames only, no ports).

### `Manager/cloudflare_tunnel_config.yaml`

Added proposed-migration comment at top of file.

| Hostname (unchanged) | Old `localhost` port | New port |
|----------------------|----------------------:|---------:|
| quantlab.hcresearch.ltd | 8501 | 8103 |
| twifo.hcresearch.ltd | 8065 | 8401 |
| articles.hcresearch.ltd | 8065 | 8401 |
| tkp-ts.hcresearch.ltd | 8076 | 8301 |
| tcp-ts.hcresearch.ltd | 8078 | 8302 |
| yq-ts.hcresearch.ltd | 8071 | 8303 |
| agm-ts.hcresearch.ltd | 8079 | 8304 |
| secratio.hcresearch.ltd | 8080 | 8104 |
| almanac.hcresearch.ltd | 8072 | 8105 |
| agents.hcresearch.ltd | 8007 | 8601 |
| vizlab.hcresearch.ltd | 8011 | 8110 |

**Not in tunnel YAML (no ingress to update):** AGM Allocation, AGM CO, BTC Cycle Analysis, BTC Macro Classes, SR3 CVOL Monitor, SR3 Dashboard, CTA Outreach, CTA Outreach Backend — same as before migration; still absent from this file.

---

## 3. Files inspected but not changed

### `Manager/launch_all_services.py`

- No per-service port literals for the 18 migrated services.
- Lines 565–566 use generic ranges (`8000 <= p < 9000`, `3000 <= p < 4000`) for Docker port classification — **not** updated (not a clear 1:1 service port reference; CTA moved to 8901 would fall outside `3000 <= p < 4000`; deferred to a later launcher refactor).

### `HomePage/main.py`

- Contains public `https://` URLs only; **no** `localhost` or numeric port literals for any service.

---

## 4. Services skipped (Step 2C — unchanged in these files)

| Service | Old port (unchanged) | Reason |
|---------|---------------------:|--------|
| Compare Tearsheets | 8077 | Step 2C skipped |
| ES Options / ES Historical | 8081 | Step 2C skipped |
| Homepage / Home Page | 8005 | Step 2C skipped |
| Order Flow Website | 8012 | Step 2C skipped |
| Sector RRG | 8003 | Step 2C skipped |
| SriPNL | 7878 | Step 2C skipped |
| Strategy Optimizer | 8004 | Step 2C skipped |
| Summary Engine | 3001 (+ API 8001) | Step 2C skipped |
| TGM Tearsheet / Gold Maker | 8075 | Step 2C skipped |
| Trading Video Library | 3003 (+ API 8000) | Step 2C skipped |
| Debug Page | 8006 | Not in Step 2C safe set |
| Price Dashboard | 8002 | Not active / not migrated |
| TWIFO Import Dropbox | 8009 | Not in Step 2C safe set |

---

## 5. Syntax check results

```text
python -m py_compile Manager/service_config.py   → PASS
python -m py_compile Manager/launch_all_services.py → PASS
```

---

## 6. Remaining old port references in allowed files

### `Manager/service_config.py` — **intentional** (skipped / not migrated)

| Port | Service(s) |
|------|------------|
| 8002 | Price Dashboard |
| 8003 | Sector RRG |
| 8004 | Strategy Optimizer |
| 8005 | Home Page |
| 8006 | Debug Page |
| 8009 | TWIFO Import Dropbox |
| 8012 | Order Flow Website |
| 8075 | Gold Maker |
| 8077 | TS Generator |
| 8081 | ES Historical |
| 7878 | SriPNL |
| 3001, 8001 | Summary Engine (Docker) |
| 3003, 8000 | Trading Video Library (Docker) |
| 8000 | Order Flow Website Backend |

**Migrated services:** no remaining old ports from the Step 2C set in this file.

### `Manager/cloudflare_tunnel_config.yaml` — **intentional** (skipped / not in file)

| Port | Hostname / note |
|------|-----------------|
| 8002–8006 | price-dashboard, sector-rrg, strategy-optimizer, homepage, debug/dev |
| 8009 | import-dropbox |
| 8075 | tgm-ts |
| 8077 | ts-generator |
| 8081 | es-historical |
| 7878 | amf |
| 3001 | summary |
| 3003 | trading-video-library |

**Unresolved (expected until later steps):** Batch files and running apps still bind **old** ports; tunnel YAML is **proposed local config** only until Cloudflare DNS/dashboard and app restarts align.

### `Manager/launch_all_services.py`

| Reference | Status |
|-----------|--------|
| `3000 <= p < 4000` (line ~566) | **Intentional** generic heuristic; may not classify CTA (now 8901) as frontend — **unresolved** for a future launcher update |
| `8000 <= p < 9000` (line ~565) | **Intentional** generic heuristic for backend ports |

### `HomePage/main.py`

No port references.

---

## Operational note

Config files and proposed tunnel ingress now match `debug.py` for the **18 safe services**. Services will not listen on new ports until **batch files and app configs** are updated and processes restarted. Public URLs still use existing hostnames; Cloudflare remote must be verified manually before production use.

---

*End of Step 2D results.*
