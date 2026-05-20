# Debug dashboard — refresh button fix

## 1. What was broken or confusing

- **Refresh Status** had no visible “working” state beyond a short CSS `active` class, and **no completion toast**, so it was easy to think nothing happened or that it might have triggered a reboot.
- **Refresh Status** used plain text after the icon (no `.ctrl-btn__label`), so it could not show **“Checking…”** the same way as other controls that swap label text.
- After a full status poll, **card `dataset.status` values updated**, and **banner/KPI** updated via `applyStatus` → `updateSummary`, but **sort order did not refresh** because **`applyFilterAndSort()`** was never run at the end of **`pollAllSites()`**. With default “Status (issues first)”, cards could stay in the wrong order until another sort/filter event.
- **Restart Down Only** result copy did not match the requested summary lines (counts-first format).

No accidental cross-wiring was found: **Refresh Status** only called **`pollAllSites()`**; it did not call **`restartDownOnlyServices`** or **`POST /restart_down_services`**.

## 2. Files changed

| File | Changes |
|------|---------|
| `templates/index.html` | Refresh button markup + async click handler + toast; **`pollAllSites()`** calls **`applyFilterAndSort()`**; per-card **Refresh status** re-sorts after check; Restart Down Only label + result toast wording. |

**`debug.py`:** Not modified (backend already matched the intended contract; see sanity check below).

## 3. Final behavior — Refresh Status

- **Wiring:** `#refresh-btn` → single **`click`** listener → **`await pollAllSites()`** only (no reboot, no `restart_down_services`).
- **While running:** button disabled (and **Restart Down Only** disabled to avoid overlapping bulk actions); label shows **Checking…** (via **`.ctrl-btn__label`**).
- **`pollAllSites()`:** still runs **`checkSite`** for each entry in **`sitesConfig`** → **`GET /check_site/<site_key>`** only; then updates scan time, diagnostics, and **`applyFilterAndSort()`** so **banner, KPIs, filter, and sort** stay consistent.
- **When finished:** toast **“Status refreshed”** / **“No services were restarted.”**

## 4. Final behavior — Restart Down Only

- **Wiring:** `#restart-down-btn` → **`restartDownOnlyServices()`** → **`confirm()`** → **`await pollAllSites()`** → **`POST /restart_down_services`** → **`await pollAllSites()`** again.
- **While running:** labels **Checking…** then **Restarting…** during the POST phase; **Refresh Status** disabled for the duration.
- **Toast (success path):** lines **Restarted X**, **Skipped online Y**, **Unknown skipped Z**, **Errors N**, plus optional name lists when non-zero.

## 5. Accidental reboot path

**None found.** Refresh path never touches **`/reboot_service/`** or **`/restart_down_services`**.

## 6. Backend sanity (unchanged)

| Check | Result |
|--------|--------|
| `GET /check_site/<site_key>` | Health JSON only; **no** reboot. |
| `POST /restart_down_services` | Fresh **`check_service_health`** per site; **skips** `Online`; exceptions → **`skipped_unknown`**; response includes **`restarted`**, **`skipped_online`**, **`skipped_unknown`**, **`errors`**. |

## 7. Validation results

| Step | Result |
|------|--------|
| `python -m py_compile debug.py` | Pass (no Python edits). |
| `node --check` on extracted dashboard IIFE | Run after HTML/JS edits. |

## 8. Manual test steps

1. Open the Service Dashboard (debug page).
2. Click **Refresh Status**.
3. Confirm the button shows **Checking…**, then returns to **Refresh Status**; confirm toast **Status refreshed** / **No services were restarted.**
4. In DevTools → Network, confirm only **`/check_site/...`** (and no **`/reboot_service/`** or **`/restart_down_services`**) for that action.
5. Change sort to **Status (issues first)**; stop one service; click **Refresh Status**; confirm the offline card **moves** in the list after the poll.
6. Click **Restart Down Only** → **Cancel**; confirm no **`/restart_down_services`** request and no extra toasts from that flow.
7. When ready, confirm **Restart Down Only** and accept; confirm **`POST /restart_down_services`** runs and healthy services remain skipped (toast counts + server logs from prior implementation).

## 9. Tooltip / label text (exact)

- **Refresh Status** — `title`: *Checks websites only. Does not reboot. (check only)*
- **Restart Down Only** — `title`: *Reboots down sites only. Fresh server health check first.*
