# Port Migration — Step 2C `debug.py` Results

**Date:** 2026-05-19  
**Edited file:** `HomePage/debug.py` only  
**Source mapping:** `PORT_MIGRATION_STEP_2B_MAPPING.md` (Safe To Change = **Yes** rows only)

---

## 1. Names changed

**Display names:** None. All `sites[].name` values are unchanged.

**Services with updated local ports** (18):

AGM Allocation, AGM CO, Agent Control Center, Almanac, BTC Cycle Analysis, BTC Macro Classes, CTA Outreach, CTA Outreach Backend, Filtered Articles, Momentum Pacer Tearsheet, QuantLab Monitor, Sector Ratio, SR3 CVOL Monitor, SR3 Dashboard, TCP Tearsheet, TKP Tearsheet, VizLab, Y&Q Tearsheet

**Also updated in `debug.py`:**

- Migration comment block added after the module docstring
- `SERVICE_PORTS` entries for the 18 services above
- `sites[].localhost_url` for each of the 18 services
- `sites[].description` port text only for **AGM Allocation** and **AGM CO** (those descriptions embedded the old port number)

**Not changed:** `sites[].url` (public hostnames), all skipped services, `SERVICE_BAT_FILES`, `SERVICE_FOLDERS`, `DOCKER_COMPOSE_FILES`.

---

## 2. Old port → new port (changed sites)

| Service | Old port | New port |
|---------|----------:|---------:|
| AGM Allocation | 1001 | 8511 |
| AGM CO | 3010 | 8512 |
| Agent Control Center | 8007 | 8601 |
| Almanac | 8072 | 8105 |
| BTC Cycle Analysis | 5175 | 8801 |
| BTC Macro Classes | 5177 | 8802 |
| CTA Outreach | 3000 | 8901 |
| CTA Outreach Backend | 9000 | 8902 |
| Filtered Articles | 8065 | 8401 |
| Momentum Pacer Tearsheet | 8079 | 8304 |
| QuantLab Monitor | 8501 | 8103 |
| Sector Ratio | 8080 | 8104 |
| SR3 CVOL Monitor | 4000 | 8701 |
| SR3 Dashboard | 4001 | 8702 |
| TCP Tearsheet | 8078 | 8302 |
| TKP Tearsheet | 8076 | 8301 |
| VizLab | 8011 | 8110 |
| Y&Q Tearsheet | 8071 | 8303 |

---

## 3. Sites skipped

10 active dashboard sites (Safe To Change = **No** in Step 2B):

1. Compare Tearsheets  
2. ES Options  
3. Homepage  
4. Order Flow Website  
5. Sector RRG  
6. SriPNL  
7. Strategy Optimizer  
8. Summary Engine  
9. TGM Tearsheet  
10. Trading Video Library  

Not in scope (not active in `sites`): Gold Maker, ES Historical Data, Price Dashboard, Debug Page, TWIFO Import Dropbox — unchanged in `debug.py`.

---

## 4. Reason each skipped site was skipped

| Site | Reason (from Step 2B) |
|------|------------------------|
| Compare Tearsheets | Plan confidence Medium; debug prefix `compare-ts` vs Cloudflare `ts-generator` on port 8077 |
| ES Options | Plan confidence Medium; shares port 8081 with ES Historical Data in `SERVICE_PORTS`; debug `options` vs Cloudflare `es-historical` |
| Homepage | debug prefix `home` vs Cloudflare `homepage` on port 8005 |
| Order Flow Website | Plan confidence Medium; no `SERVICE_BAT_FILES` entry; localhost-only public URL |
| Sector RRG | Plan confidence Medium; debug `sector` vs Cloudflare `sector-rrg` on port 8003 |
| SriPNL | Plan confidence Medium; no `SERVICE_BAT_FILES` entry |
| Strategy Optimizer | debug `optimizer` vs Cloudflare `strategy-optimizer` on port 8004 |
| Summary Engine | Plan confidence Medium; Docker compose port publishing |
| TGM Tearsheet | Shares port 8075 with Gold Maker in `SERVICE_PORTS` |
| Trading Video Library | Plan confidence Medium; Docker compose; debug `tvl` vs Cloudflare `trading-video-library` |

---

## 5. Syntax check result

```text
python -m py_compile debug.py
```

**Result:** **PASS** (exit code 0)

---

## 6. Remaining pre-migration ports still in `debug.py`

These are **expected** — skipped services and aliases not yet migrated.

### Active `sites` / `SERVICE_PORTS` (skipped services)

| Port | Service(s) |
|------|------------|
| 8002 | Price Dashboard (commented out of `sites`) |
| 8003 | Sector RRG |
| 8004 | Strategy Optimizer |
| 8005 | Homepage |
| 8012 | Order Flow Website |
| 8075 | TGM Tearsheet, Gold Maker (`SERVICE_PORTS` alias) |
| 8077 | Compare Tearsheets |
| 8081 | ES Options, ES Historical Data (`SERVICE_PORTS` alias) |
| 7878 | SriPNL |
| 3001 | Summary Engine |
| 3003 | Trading Video Library |

### Other references

| Location | Port | Note |
|----------|------|------|
| `if __name__ == '__main__'` | 8006 (default) | Debug dashboard bind port — not migrated in Step 2C |
| Startup error hint (line ~2158) | `8007` in example text | Generic alternate-port example string; not a service port mapping |

### Migrated ports — verification

No remaining `127.0.0.1` or `SERVICE_PORTS` references to the **old** ports of the 18 changed services (1001, 3010, 8007, 8072, 5175, 5177, 3000, 9000, 8065, 8079, 8501, 8080, 4000, 4001, 8078, 8076, 8011, 8071).

---

## Important operational note

`debug.py` now expects the **new** local ports for the 18 safe services. Batch files, `Manager/service_config.py`, and running processes still use **old** ports until those are updated in a later step. Health checks and kill/launch for migrated services may show **Offline** until apps are reconfigured and restarted on the new ports.

---

*End of Step 2C results.*
