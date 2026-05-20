# Port Migration — Step 2B Mapping (Exact)

**Date:** 2026-05-19
**Sources:** `PORT_RENAME_PLAN.md` (Section A), `PORT_MIGRATION_STEP_2A_AUDIT.md`, `debug.py`
**Scope:** Mapping only — no application files, ports, or URLs were changed.

---

## Summary

| Metric | Value |
|--------|------:|
| Active dashboard sites mapped | **28** |
| Safe To Change = **Yes** | **18** |
| Safe To Change = **No** | **10** |
| Appendix rows (not active in `sites`) | **5** |

### Uniqueness checks (Safe To Change = Yes only)

- **Proposed new ports:** All unique
- **Proposed short words:** All unique

---

## Safe To Change rules applied

Marked **No** if any of the following (per instructions):

- Plan confidence is **Medium** or **Low**
- Service shares `SERVICE_PORTS` with another service name (including config-only aliases)
- No `SERVICE_BAT_FILES` entry in `debug.py`
- Not active in `debug.py` `sites` (appendix only)
- Commented / config-only / launcher-only (appendix only)
- Listed in `DOCKER_COMPOSE_FILES` (Docker port publishing)
- `debug.py` public URL prefix does not match Cloudflare tunnel hostname prefix for the **current** port (when tunnel entry exists)
- No hcresearch public URL in `debug.py` (localhost only)

---

## Active dashboard sites (28)

| Current Name | Current Port | Proposed New Port | Current URL Prefix | Proposed Short Word | Group | Confidence | Safe To Change | Reason |
|--------------|-------------:|------------------:|--------------------|---------------------|-------|------------|:--------------:|--------|
| AGM Allocation | 1001 | 8511 | agm1 | agmalloc | 5 — AGM | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| AGM CO | 3010 | 8512 | agmco | agmco | 5 — AGM | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Agent Control Center | 8007 | 8601 | agents | agents | 6 — AI | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Almanac | 8072 | 8105 | almanac | almanac | 1 — Trading dashboards | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| BTC Cycle Analysis | 5175 | 8801 | btc | btc | 8 — BTC | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| BTC Macro Classes | 5177 | 8802 | btcc | btcc | 8 — BTC | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Compare Tearsheets | 8077 | 8306 | compare-ts | compare | 3 — Tearsheets | Medium | **No** | Plan confidence is Medium; debug.py URL prefix "compare-ts" differs from Cloudflare tunnel hostname(s) for port 8077: ts-generator |
| CTA Outreach | 3000 | 8901 | ctaout | cta | 9 — CTA | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| CTA Outreach Backend | 9000 | 8902 | ctabackend | ctapi | 9 — CTA | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| ES Options | 8081 | 8201 | options | options | 2 — Market data | Medium | **No** | Plan confidence is Medium; Shares port 8081 with SERVICE_PORTS entry/entries: ES Historical Data; debug.py URL prefix "options" differs from Cloudflare tunnel hostname(s) for port 8081: es-historical |
| Filtered Articles | 8065 | 8401 | articles | articles | 4 — Content | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Homepage | 8005 | 8001 | home | home | 0 — Platform | High | **No** | debug.py URL prefix "home" differs from Cloudflare tunnel hostname(s) for port 8005: homepage |
| Momentum Pacer Tearsheet | 8079 | 8304 | agm-ts | mpacer | 3 — Tearsheets | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Order Flow Website | 8012 | 8202 | (none) | flow | 2 — Market data | Medium | **No** | Plan confidence is Medium; No entry in debug.py SERVICE_BAT_FILES; No hcresearch public URL in debug.py (localhost only) |
| QuantLab Monitor | 8501 | 8103 | quantlab | quantlab | 1 — Trading dashboards | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Sector RRG | 8003 | 8101 | sector | sector | 1 — Trading dashboards | Medium | **No** | Plan confidence is Medium; debug.py URL prefix "sector" differs from Cloudflare tunnel hostname(s) for port 8003: sector-rrg |
| Sector Ratio | 8080 | 8104 | secratio | secratio | 1 — Trading dashboards | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| SriPNL | 7878 | 8106 | amf | amf | 1 — Trading dashboards | Medium | **No** | Plan confidence is Medium; No entry in debug.py SERVICE_BAT_FILES |
| SR3 CVOL Monitor | 4000 | 8701 | sr3-v1 | sr3 | 7 — Rates | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| SR3 Dashboard | 4001 | 8702 | sr3-v2 | sr3dash | 7 — Rates | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Strategy Optimizer | 8004 | 8102 | optimizer | optimizer | 1 — Trading dashboards | High | **No** | debug.py URL prefix "optimizer" differs from Cloudflare tunnel hostname(s) for port 8004: strategy-optimizer |
| Summary Engine | 3001 | 8420 | summary | summary | 4 — Content | Medium | **No** | Plan confidence is Medium; Depends on Docker compose port publishing (UI and API ports) |
| TGM Tearsheet | 8075 | 8305 | tgm-ts | tgm | 3 — Tearsheets | High | **No** | Shares port 8075 with SERVICE_PORTS entry/entries: Gold Maker |
| TCP Tearsheet | 8078 | 8302 | tcp-ts | tcp | 3 — Tearsheets | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| TKP Tearsheet | 8076 | 8301 | tkp-ts | tkp | 3 — Tearsheets | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Trading Video Library | 3003 | 8410 | tvl | tvl | 4 — Content | Medium | **No** | Plan confidence is Medium; Depends on Docker compose port publishing (UI and API ports); debug.py URL prefix "tvl" differs from Cloudflare tunnel hostname(s) for port 3003: trading-video-library |
| VizLab | 8011 | 8110 | vizlab | vizlab | 1 — Trading dashboards | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |
| Y&Q Tearsheet | 8071 | 8303 | yq-ts | yq | 3 — Tearsheets | High | **Yes** | High confidence; bat in debug.py; unique port among active sites; debug.py URL prefix matches Cloudflare tunnel for current port (or tunnel not listed) |

---

## Appendix — not active in `debug.py` `sites` (Safe To Change = No)

| Current Name | Current Port | Proposed New Port | Current URL Prefix | Proposed Short Word | Group | Confidence | Safe To Change | Reason |
|--------------|-------------:|------------------:|--------------------|---------------------|-------|------------|:--------------:|--------|
| Gold Maker | 8075 | 8305 | gold | gold | 3 — Tearsheets | Medium | **No** | Not in debug.py sites; SERVICE_PORTS alias of TGM |
| ES Historical Data | 8081 | 8201 | es-historical | eshist | 2 — Market data | Medium | **No** | Not in debug.py sites; SERVICE_PORTS alias of ES Options |
| Price Dashboard | 8002 | 8002 | price-dashboard | price | 0 — Platform | Low | **No** | Commented legacy in debug.py sites |
| Debug Page / Service Dashboard | 8006 | 8000 | debug | debug | 0 — Platform | High | **No** | Not in debug.py sites list (is the dashboard process) |
| TWIFO Import Dropbox |  | 8402 | import-dropbox | import | 4 — Content | Low | **No** | Not in debug.py sites; launcher-only |

---

## Machine-readable export

See **`port_migration_step_2b_mapping.csv`** (28 active rows + appendix rows).

---

*End of Step 2B mapping.*
