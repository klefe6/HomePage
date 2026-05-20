# HomePage

Central **homepage** (Dash, port 8005) and **Service Dashboard** (Flask, port 8006) for Hughes & Company LLC internal tools.

## Canonical repository

- **GitHub:** [klefebvre6/homepage](https://github.com/klefebvre6/homepage)
- **Local folder:** `C:\Coding Projects\HomePage`

If your git remote still points at another URL (e.g. `klefe6/HomePage`), align it with the canonical repo before pushing.

## Recovery and backup

| Document | Purpose |
|----------|---------|
| [RECOVERY.md](RECOVERY.md) | Full restore after machine loss |
| [backup_manifest.md](backup_manifest.md) | GitHub vs Google Drive split |
| [.env.example](.env.example) | Placeholder environment keys (copy to `.env` locally) |

**GitHub** = code, templates, scripts, safe configs.  
**Google Drive** = real `.env`, logs, cache (see manifest). Never commit secrets.

## Quick start

1. Clone and install:
   ```bash
   git clone https://github.com/klefebvre6/homepage.git
   cd homepage
   python -m venv .venv13
   .venv13\Scripts\activate
   pip install -r requirements.txt
   ```

2. Copy `.env` from Google Drive (see `.env.example` for keys).

3. Start apps:
   ```bat
   reboot_homepage.bat          REM port 8005
   launch_service_dashboard.bat REM port 8006 (auto-restart)
   ```

4. Verify: `http://127.0.0.1:8005/` (200), `http://127.0.0.1:8006/` (401 without auth).

Requires sibling folders under `C:\Coding Projects`: **Manager**, **summary**, and each linked service repo. Details in [RECOVERY.md](RECOVERY.md).

## Service Dashboard (debug.py)

Monitoring and reboot controls for sibling services. Use `launch_service_dashboard.bat` so the **Relaunch Page** button works (auto-restart loop).

Direct run (no relaunch): `python debug.py`

## Project structure

```
HomePage/
├── main.py                 # Dash homepage (:8005)
├── debug.py                # Service Dashboard (:8006)
├── templates/index.html    # Dashboard UI
├── assets/                 # Icons and thumb_*.png tiles
├── scripts/                # Thumbnail capture, utilities
├── metrics_*.py/json       # LOC/files metrics
├── requirements.txt
├── reboot_*.bat
└── RECOVERY.md             # Restore guide
```

## License

Proprietary — Hughes & Company LLC.
