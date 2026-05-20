"""
Capture viewport screenshots of each homepage tile URL and write PNGs to assets/.

Requirements: pip install playwright && playwright install chromium

Run from repo root:
  python scripts/capture_homepage_thumbnails.py

Or from HomePage:
  python scripts/capture_homepage_thumbnails.py

Author: HomePage maintenance
Last Updated: 2026-04-24
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Repo root = parent of scripts/
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Must match `img` keys in main.py sections (one file per site).
SITES: list[tuple[str, str]] = [
    ("thumb_filemanager.png", "https://filemanager.hcresearch.ltd"),
    ("thumb_filtered_articles.png", "https://articles.hcresearch.ltd"),
    ("thumb_tkp_ts.png", "https://tkp-ts.hcresearch.ltd"),
    ("thumb_yq_ts.png", "https://yq-ts.hcresearch.ltd"),
    ("thumb_tgm_ts.png", "https://tgm-ts.hcresearch.ltd"),
    ("thumb_tcp_ts.png", "https://tcp-ts.hcresearch.ltd"),
    ("thumb_compare_ts.png", "https://compare-ts.hcresearch.ltd"),
    ("thumb_gold.png", "https://gold.hcresearch.ltd"),
    ("thumb_price.png", "https://price.hcresearch.ltd"),
    ("thumb_quantlab.png", "https://quantlab.hcresearch.ltd"),
    ("thumb_sector_rrg.png", "https://sector.hcresearch.ltd"),
    ("thumb_es_options.png", "https://options.hcresearch.ltd"),
    ("thumb_es_historical.png", "https://es-historical.hcresearch.ltd"),
    ("thumb_almanac.png", "https://almanac.hcresearch.ltd"),
    ("thumb_optimizer.png", "https://optimizer.hcresearch.ltd"),
    ("thumb_sector_ratio.png", "https://secratio.hcresearch.ltd"),
    ("thumb_twifo.png", "https://twifo.hcresearch.ltd"),
    ("thumb_agents.png", "https://agents.hcresearch.ltd"),
    ("thumb_aiprof.png", "https://aiprof.hcresearch.ltd"),
    ("thumb_summary.png", "https://summary.hcresearch.ltd"),
    ("thumb_vizlab.png", "https://vizlab.hcresearch.ltd"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture homepage card thumbnails.")
    parser.add_argument(
        "--timeout",
        type=int,
        default=60_000,
        help="Navigation timeout per site (ms).",
    )
    parser.add_argument(
        "--wait",
        type=int,
        default=2500,
        help="Extra settle time after load (ms).",
    )
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "Playwright is not installed. Run:\n"
            "  pip install playwright\n"
            "  playwright install chromium",
            file=sys.stderr,
        )
        return 1

    ASSETS.mkdir(parents=True, exist_ok=True)

    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
        )
        page = context.new_page()

        for filename, url in SITES:
            out = ASSETS / filename
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=args.timeout)
                page.wait_for_timeout(args.wait)
                page.screenshot(path=str(out), full_page=False)
                print(f"OK  {filename}  <-  {url}")
            except Exception as e:  # noqa: BLE001
                msg = f"FAIL {filename}  <-  {url}  ({e})"
                print(msg, file=sys.stderr)
                failures.append(msg)

        context.close()
        browser.close()

    if failures:
        print(f"\n{len(failures)} failure(s). Placeholders may remain; fix network/auth and retry.", file=sys.stderr)
        return 2
    print(f"\nDone. Wrote {len(SITES)} files to {ASSETS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
