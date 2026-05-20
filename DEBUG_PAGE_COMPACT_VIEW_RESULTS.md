# Debug dashboard — compact view, summary, and sorting

## 1. Files changed

| File | Role |
|------|------|
| `debug.py` | Adds display-only `category` and `display_port` to each row in `table_data` (index route). |
| `templates/index.html` | Status banner, KPI pending count, Full/Compact toggle, compact CSS, sort options, card `data-*` attributes, compact meta row, compute-button label fix. |

## 2. What changed (high level)

- **Top summary:** A **status banner** under the top bar shows a short headline (all online / sites down / pending checks) plus a compact numeric line: total, online, offline, pending.
- **KPI row:** Added a **pending** chip (checking or starting, anything that is not yet resolved to online/offline).
- **View density:** **Full** vs **Compact** toggle; choice is stored in **`localStorage`** under key `sd_dashboard_view` (`full` or `compact`).
- **Sorting:** Default sort is **Status (issues first)** — offline first, then starting, checking, online; ties broken by name. Added **Category A→Z** and **Category Z→A**.
- **Categories:** Server-side mapping from service **name** to one of the requested display buckets; unknown names map to **Other**.
- **Metrics buttons:** Wrapped labels in `<span class="ctrl-btn__label">` and updated the computing state to target that span so **Compute Files / LOC** no longer assume a bare `<span>` child (avoids a runtime error when the button is only SVG + text wrapper).

## 3. How Full View works

- Default layout matches the previous card structure: description, stats grid, dividers, status row with “since” time, link pills, and Start / Reboot / Kill.
- The **category** and **port** are also present as `data-category` / `data-port` on each card for sorting and tooling; the **compact meta** row exists in the DOM but is **hidden** via CSS until Compact View is enabled.

## 4. How Compact View works

- Toggle **Compact** (or reload with `localStorage` set to `compact`).
- Class **`view-compact`** is applied to the root **`.app`** container.
- **Hidden (visual only):** long description (`.card-desc`), files/LOC/PID/checked stats row and the dividers around it, “since” time in the status row.
- **Shown:** the **compact meta** line (category + port) under the header row.
- **Smaller footprint:** tighter padding, slightly smaller avatar/name, denser grid (`minmax(280px, 1fr)`), healthy online cards use slightly reduced opacity so **offline / starting** cards stay more prominent (existing offline styling is unchanged).

All actions (local/public links, overflow menu, Start, Reboot, Kill, refresh, etc.) remain in the DOM unchanged.

## 5. How sorting works

- Implemented in **`applyFilterAndSort()`** in `templates/index.html`.
- **Status (issues first):** rank order `offline` → `starting` → `checking` → `online`; then **name A→Z**.
- **Name:** ascending or descending locale compare on `data-name`.
- **Category:** locale compare on `data-category`, then name as tiebreaker.
- **Files / LOC:** unchanged (numeric descending on `data-files` / `data-loc`).

## 6. How the top status summary is calculated

- On each **`updateSummary()`** run (including after every **`applyStatus()`** and after filter/sort):

  - **`total`:** number of `.card` elements in `#grid`.
  - **`online`:** `dataset.status === 'online'`.
  - **`offline`:** `dataset.status === 'offline'`.
  - **`pending`:** all other statuses (initial **`checking`**, **`starting`**, or any unexpected value).

- **Banner headline:**

  - If **`offline > 0`:** warning style — **“1 website down”** or **“N websites down”**.
  - Else if **`pending > 0`:** idle style — pending check message (no offline).
  - Else: success style — **“All systems online”**.

- **Banner detail line:** `{total} sites · {online} online · {offline} offline · {pending} pending`.

Counts reflect **all** service cards in the grid, not only those visible under the current search/filter (same behavior as before for totals vs hidden cards).

## 7. Known limitations

- **Categories** are keyed by exact **`sites`** display name in `debug.py`. Renaming a service without updating `_DASHBOARD_CATEGORY_BY_NAME` will show **Other** until the map is updated.
- **`display_port`** is parsed from **`localhost_url`** only; if a service had no localhost URL, the UI shows **Port —** (display only).
- **Pending** mixes “never polled yet”, “checking”, and “starting”; the UI does not distinguish unknown vs checking beyond the headline/detail text.
- **Filter + summary:** the banner counts **all** cards; filtering does not change those global counts (consistent with prior KPI behavior for hidden rows).

## 8. How to test locally

1. From the **HomePage** project directory, run the Flask app the way you usually do (e.g. `python debug.py` or your wrapper).
2. Open the dashboard in a browser (root `/`).
3. **Summary:** Confirm the banner and KPI counts update as polls complete; with everything up, see green **All systems online**; stop a service and confirm warning **N websites down**.
4. **Full / Compact:** Toggle both; confirm **Compact** hides descriptions and stats, shows category/port line, and **localStorage** persists after refresh.
5. **Sort:** Try **Status (issues first)** (default), name, and category sorts; confirm offline cards rise to the top when using status sort.
6. **Metrics:** Click **Compute Files** / **Compute LOC** and confirm the label switches to **Computing…** without console errors, then restores.

No service start/stop or port changes are required for this UI verification.
