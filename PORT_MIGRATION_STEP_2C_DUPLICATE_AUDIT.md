# Port Migration — Step 2C Duplicate Audit (`debug.py`)

**Date:** 2026-05-19  
**Scope:** Audit only — `debug.py` was not modified.  
**Question:** Did Step 2C accidentally duplicate `SERVICE_PORTS` keys or `sites` rows?

---

## Verdict

**Step 2C did not duplicate entries.** `debug.py` is **safe to continue** to Step 2F (app bind ports) without cleanup of duplicate keys or duplicate site rows.

---

## 1. Active site row count

| Metric | Count |
|--------|------:|
| **Active rows in `sites`** | **28** |
| Expected | 28 |
| **More than 28 active rows?** | **No** |
| Commented-out rows | 1 (`Price Dashboard`) |

---

## 2. `SERVICE_PORTS` audit

### Every service key (30 total)

| # | Key | Port |
|---|-----|-----:|
| 1 | Homepage | 8005 |
| 2 | Filtered Articles | 8401 |
| 3 | TKP Tearsheet | 8301 |
| 4 | TCP Tearsheet | 8302 |
| 5 | Y&Q Tearsheet | 8303 |
| 6 | Momentum Pacer Tearsheet | 8304 |
| 7 | TGM Tearsheet | 8075 |
| 8 | Compare Tearsheets | 8077 |
| 9 | Gold Maker | 8075 |
| 10 | QuantLab Monitor | 8103 |
| 11 | Sector RRG | 8003 |
| 12 | ES Options | 8081 |
| 13 | ES Historical Data | 8081 |
| 14 | Almanac | 8105 |
| 15 | Strategy Optimizer | 8004 |
| 16 | Sector Ratio | 8104 |
| 17 | SriPNL | 7878 |
| 18 | AGM Allocation | 8511 |
| 19 | AGM CO | 8512 |
| 20 | Agent Control Center | 8601 |
| 21 | Trading Video Library | 3003 |
| 22 | Summary Engine | 3001 |
| 23 | VizLab | 8110 |
| 24 | Order Flow Website | 8012 |
| 25 | CTA Outreach | 8901 |
| 26 | CTA Outreach Backend | 8902 |
| 27 | BTC Cycle Analysis | 8801 |
| 28 | BTC Macro Classes | 8802 |
| 29 | SR3 CVOL Monitor | 8701 |
| 30 | SR3 Dashboard | 8702 |

(`Price Dashboard` is commented out — not a live dict key.)

### Duplicate keys in source text

**None.** Each string key appears exactly once in `SERVICE_PORTS`.

### Same service with both old and new port in `SERVICE_PORTS`

**None.** Each key has a single integer value. Migrated services show **new** ports only (e.g. TKP **8301**, not 8076).

### Extra keys not in `sites` (aliases — pre-existing, not Step 2C dupes)

| Key | Port | Notes |
|-----|-----:|-------|
| Gold Maker | 8075 | Alias of TGM; not in `sites` |
| ES Historical Data | 8081 | Alias of ES Options; not in `sites` |

### Shared port values (two keys, one port — intentional aliases)

| Port | Keys |
|------|------|
| 8075 | TGM Tearsheet, Gold Maker |
| 8081 | ES Options, ES Historical Data |

Among the **28 active `sites` rows only**, all ports are **unique** (no two active sites share a port).

---

## 3. `sites` list audit

### Every active site name (28)

AGM Allocation, AGM CO, Agent Control Center, Almanac, BTC Cycle Analysis, BTC Macro Classes, Compare Tearsheets, CTA Outreach, CTA Outreach Backend, ES Options, Filtered Articles, Homepage, Momentum Pacer Tearsheet, Order Flow Website, QuantLab Monitor, Sector RRG, Sector Ratio, SriPNL, SR3 CVOL Monitor, SR3 Dashboard, Strategy Optimizer, Summary Engine, TGM Tearsheet, TCP Tearsheet, TKP Tearsheet, Trading Video Library, VizLab, Y&Q Tearsheet

### Duplicate site names

**None** (AST parse + uncommented line scan).

### Same site with both old and new `localhost_url`

**None.** Each active site has one row and one `localhost_url`.

### `localhost_url` vs `SERVICE_PORTS` consistency

**All 28 active sites match:** `urlparse(localhost_url).port == SERVICE_PORTS[name]` for every row. **Zero mismatches.**

### Migrated services — old ports in `sites`

No active `sites` row still uses a Step 2C **old** localhost port (1001, 3010, 8007, 8072, 5175, 5177, 3000, 9000, 8065, 8079, 8501, 8080, 4000, 4001, 8078, 8076, 8011, 8071).

---

## 4. Services with both old and new ports anywhere in `debug.py`

| Finding | Detail |
|---------|--------|
| Duplicate rows / keys | **None** |
| Same service, old + new port in config | **None** |
| Stray old migrated port in file | One **non-service** reference: startup error hint suggests `PORT=8007` as an example alternate for the debug process (line ~2158). **Not** a duplicate `SERVICE_PORTS` or `sites` entry. |

Skipped / unmigrated services correctly still use **old** ports only (e.g. Homepage 8005, Compare 8077, TGM 8075).

---

## 5. Is `debug.py` safe to continue from?

**Yes.**

| Check | Status |
|-------|--------|
| Exactly 28 active dashboard sites | Pass |
| No duplicate `SERVICE_PORTS` keys | Pass |
| No duplicate `sites` names | Pass |
| No dual old/new ports per migrated service | Pass |
| `sites` ↔ `SERVICE_PORTS` aligned for active rows | Pass |

Step 2C does **not** need duplicate cleanup before Step 2F.

---

## 6. Recommended next step (not a repair)

No repair to `debug.py` is required for duplication.

Continue migration with **Step 2F**: update **application bind ports** (and any reboot `.bat` env vars if added later) for the **18 safe services** so running processes listen on the same ports `debug.py` already expects. Tearsheets first (`tkp_ts.py`, `tcp_ts.py`, `yq_ts.py`, `mp_ts.py`).

Remaining gap from earlier steps (unchanged by this audit): config expects new ports; apps still bind old ports — that is **incomplete migration**, not **duplicate config** in `debug.py`.

---

*Audit method: AST `literal_eval` of `sites` and `SERVICE_PORTS`, regex scan of dict/list source blocks, port cross-check. `debug.py` not edited.*
