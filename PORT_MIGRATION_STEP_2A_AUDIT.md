# Port Migration — Step 2A Audit (Pre-Change Validation)

**Date:** 2026-05-19  
**Repo:** `HomePage` (hcresearch Service Dashboard / `debug.py`)  
**Scope:** Validation only — no ports, configs, Cloudflare, GitHub, or batch files were modified.

---

## 1. Active site count from `debug.py`

**28** entries in the `sites` list (alphabetical by `name`; excludes the commented-out Price Dashboard line).

Parsed via AST from `HomePage/debug.py` at audit time. Every active site has a matching entry in `SERVICE_PORTS`.

---

## 2. Active site count from `PORT_RENAME_PLAN.md`

**28** entries in **Section A — Active debug dashboard sites**.

---

## 3. Mismatch between `debug.py` and `PORT_RENAME_PLAN.md`

**None for active dashboard sites.**

| Check | Result |
|-------|--------|
| Count (`sites` vs Section A) | **28 = 28** |
| Site name set equality | **Identical** (0 names only in debug, 0 only in plan) |
| Port per active site (plan Section A vs `SERVICE_PORTS`) | **All 28 match** |

### Related notes (not active-site mismatches)

| Item | Detail |
|------|--------|
| **Commented legacy in `debug.py`** | `Price Dashboard` is commented out of `sites`; its commented `url` still references `https://p.fast-ticker.com` (inactive; not an hcresearch dashboard row). |
| **Plan scope beyond active `sites`** | Plan also documents debug console (port 8006), `SERVICE_*` aliases (Gold Maker, ES Historical Data), and launcher-only services — correctly labeled as non-dashboard in the plan. |
| **Fast ticker** | Not part of active hcresearch inventory; only appears on the commented Price Dashboard line. |

---

## 4–6. All active websites (name, port, public URL)

Ports from `SERVICE_PORTS`; public URL from each site’s `url` field in `sites`.

| # | Website (display name) | Current port | Public URL |
|---|------------------------|-------------:|------------|
| 1 | AGM Allocation | 1001 | https://agm1.hcresearch.ltd/ |
| 2 | AGM CO | 3010 | https://agmco.hcresearch.ltd/ |
| 3 | Agent Control Center | 8007 | https://agents.hcresearch.ltd |
| 4 | Almanac | 8072 | https://almanac.hcresearch.ltd |
| 5 | BTC Cycle Analysis | 5175 | https://btc.hcresearch.ltd |
| 6 | BTC Macro Classes | 5177 | https://btcc.hcresearch.ltd |
| 7 | Compare Tearsheets | 8077 | https://compare-ts.hcresearch.ltd |
| 8 | CTA Outreach | 3000 | https://ctaout.hcresearch.ltd |
| 9 | CTA Outreach Backend | 9000 | https://ctabackend.hcresearch.ltd |
| 10 | ES Options | 8081 | https://options.hcresearch.ltd |
| 11 | Filtered Articles | 8065 | https://articles.hcresearch.ltd |
| 12 | Homepage | 8005 | https://home.hcresearch.ltd |
| 13 | Momentum Pacer Tearsheet | 8079 | https://agm-ts.hcresearch.ltd/ |
| 14 | Order Flow Website | 8012 | *(none — `http://localhost:8012` only)* |
| 15 | QuantLab Monitor | 8501 | https://quantlab.hcresearch.ltd |
| 16 | Sector RRG | 8003 | https://sector.hcresearch.ltd |
| 17 | Sector Ratio | 8080 | https://secratio.hcresearch.ltd |
| 18 | SriPNL | 7878 | https://amf.hcresearch.ltd |
| 19 | SR3 CVOL Monitor | 4000 | https://sr3-v1.hcresearch.ltd |
| 20 | SR3 Dashboard | 4001 | https://sr3-v2.hcresearch.ltd |
| 21 | Strategy Optimizer | 8004 | https://optimizer.hcresearch.ltd |
| 22 | Summary Engine | 3001 | https://summary.hcresearch.ltd |
| 23 | TGM Tearsheet | 8075 | https://tgm-ts.hcresearch.ltd |
| 24 | TCP Tearsheet | 8078 | https://tcp-ts.hcresearch.ltd |
| 25 | TKP Tearsheet | 8076 | https://tkp-ts.hcresearch.ltd |
| 26 | Trading Video Library | 3003 | https://tvl.hcresearch.ltd |
| 27 | VizLab | 8011 | https://vizlab.hcresearch.ltd |
| 28 | Y&Q Tearsheet | 8071 | https://yq-ts.hcresearch.ltd |

**Public URL summary:** 27 sites use an `https://*.hcresearch.ltd` hostname; **1** (Order Flow Website) has no public hcresearch URL in `debug.py`.

**Not in `sites` but relevant:** Service Dashboard (`debug.py`) listens on port **8006** (`PORT` env override supported).

---

## 7. Files backed up

Safety copies written to:

`HomePage/_port_migration_backups_phase2/`

| Source (original) | Backup path | Status |
|-------------------|-------------|--------|
| `HomePage/debug.py` | `_port_migration_backups_phase2/debug.py` | Copied |
| `HomePage/main.py` | `_port_migration_backups_phase2/main.py` | Copied |
| `C:\Coding Projects\Manager\service_config.py` | `_port_migration_backups_phase2/Manager/service_config.py` | Copied |
| `C:\Coding Projects\Manager\cloudflare_tunnel_config.yaml` | `_port_migration_backups_phase2/Manager/cloudflare_tunnel_config.yaml` | Copied |
| `C:\Coding Projects\Manager\launch_all_services.py` | `_port_migration_backups_phase2/Manager/launch_all_services.py` | Copied |

Manager files live outside the `HomePage` git repo but were copied into this backup folder for rollback reference.

---

## 8. Git status before this step’s edits

**Dirty** (not clean) at start of Step 2A.

```
On branch main
Your branch is up to date with 'origin/main'.

Changes not staged for commit:
  modified:   debug.py
  modified:   main.py
  modified:   requirements.txt
  modified:   templates/index.html

Untracked files:
  PORT_RENAME_PLAN.md
  assets/home.css
  assets/thumb_*.png (multiple)
  capture_homepage_thumbnails.bat
  scripts/
```

**This step added (untracked until committed):**

- `_port_migration_backups_phase2/` (backup copies)
- `PORT_MIGRATION_STEP_2A_AUDIT.md` (this file)

No changes were made to ports, `debug.py` service definitions, Manager configs, Cloudflare tunnel config, or batch files.

---

## Validation conclusion

The Phase 1 inventory in `PORT_RENAME_PLAN.md` **matches** the live `debug.py` `sites` list (**28** active hcresearch websites). Safe to proceed to port-migration implementation steps when ready, using the backups above as rollback references.
