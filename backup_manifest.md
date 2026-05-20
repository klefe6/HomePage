# HomePage — Backup Manifest

Phase 1B reference for **GitHub** (code) vs **Google Drive** (private runtime). Do not commit secrets, logs, or virtualenvs.

## Files safe for GitHub

### Application code
- `main.py` — Dash homepage
- `debug.py` — Service Dashboard
- `templates/index.html`
- `metrics_cache.py`, `metrics_scan_config.py`, `metrics_scan_config.json`

### Dependencies and config templates
- `requirements.txt`
- `.env.example` (placeholders only)
- `.gitignore`

### Scripts and launchers
- `reboot_homepage.bat`, `reboot_debug.bat`
- `launch_service_dashboard.bat`, `launch_service_dashboard.ps1`
- `restart_debug.py`, `capture_homepage_thumbnails.bat`
- `scripts/capture_homepage_thumbnails.py`

### Assets
- `assets/*.png`, `assets/home.css`
- `assets/thumb_*.png` (homepage card screenshots)

### Tests and docs
- `tests/`
- `docs/`
- `README.md`, `RECOVERY.md`, `backup_manifest.md` (this file)
- `PID_TRACKING_README.md`, `DOCKER_SERVICE_FIX.md`, `PERFORMANCE_FIX.md`, `RELIABILITY_IMPROVEMENTS.md`
- Port-migration markdown/CSV (historical; safe but optional)

### Git metadata
- `pids/.gitignore` (keeps `pids/` directory without committing `.pid` files)

## Files excluded from GitHub

| Category | Paths | Reason |
|----------|-------|--------|
| Secrets | `.env`, `.env.*` (not `.env.example`) | Credentials |
| Virtualenv | `.venv13/`, `.venv/`, `venv/` | Reinstall from `requirements.txt` |
| Logs | `logs/`, `*.log`, `web_app.log` | Large, machine-specific |
| Cache | `cache/` | Regenerated metrics cache |
| PID files | `pids/*.pid` | Runtime process tracking |
| Bytecode | `__pycache__/`, `*.pyc` | Generated |
| Test cache | `.pytest_cache/` | Local |
| Node | `node_modules/` | Not used today; guard for future |
| Migration snapshots | `_port_migration_backups_phase2/` | Old copies; not active source of truth |
| IDE/OS | `.vscode/`, `.idea/`, `.DS_Store`, etc. | Local |

## Files to back up to Google Drive

| Path | Priority | Notes |
|------|----------|-------|
| `.env` | **High** (when created) | Real `DEBUG_*`, `FLASK_SECRET_KEY`, `METRICS_ADMIN_KEY` |
| `cache/metrics_cache.json` | Low | Optional; rebuilds over time |
| `logs/` | Low | Historical debugging only |
| `web_app.log` | Low | If present at repo root |
| `pids/*.pid` | Optional | Regenerated on each service start |

**Do not** back up `.venv13/` to Drive (size, platform-specific). Use `pip freeze > requirements-lock.txt` in Drive only if you need a pin snapshot.

## Optional or regenerable

| Item | How to recreate |
|------|-----------------|
| `cache/metrics_cache.json` | Run metrics scan from dashboard |
| `pids/*.pid` | Start services / reboot from dashboard |
| `assets/thumb_*.png` | `python scripts/capture_homepage_thumbnails.py` |
| `.venv13` | `python -m venv .venv13` + `pip install -r requirements.txt` |
| Log files | New logs after restart |

## Trading Video Library exclusion

**Trading Video Library** is **archived** and must **not** be included in the active HomePage backup plan.

- Not listed in current `debug.py` service registry.
- May appear only in old migration docs, `_port_migration_backups_phase2/`, or stale `pids/trading_video_library.pid`.
- Do not add TVL paths to GitHub commits or Drive restore scripts for HomePage.
- Later: confirm separately whether TVL content was migrated to **Condensa** or another archive.

## Suggested Google Drive folder structure

```
Google Drive/
└── HC-Backups/
    └── HomePage/
        ├── .env
        ├── README-Drive.txt          (optional: “copy .env into repo root”)
        ├── cache/
        │   └── metrics_cache.json
        ├── logs/
        │   └── (rotated log exports)
        └── manifest/
            └── backup_manifest.md    (optional copy for offline reference)
```

## Before first GitHub push (later phase)

1. Confirm `git status` shows no `.env`, logs, or `cache/` staged.
2. Stage new docs: `.env.example`, `RECOVERY.md`, `backup_manifest.md`, updated `.gitignore`.
3. Stage intentional code/assets; review `debug.py` / `main.py` diffs.
4. Push only after explicit approval — Phase 1B does **not** commit or push.
