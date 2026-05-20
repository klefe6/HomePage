# HomePage — Recovery Guide

Use this document after theft, hardware loss, or a fresh Windows install. **Code** comes from GitHub. **Private runtime files** come from Google Drive.

## What this repo is

| App | File | Default port | Role |
|-----|------|--------------|------|
| **Homepage** | `main.py` | 8005 | Dash tile board linking to `*.hcresearch.ltd` services |
| **Service Dashboard** | `debug.py` | 8006 | Flask monitor: health checks, reboot, metrics for sibling projects |

Public URLs (via Cloudflare tunnel, when configured): `home.hcresearch.ltd`, `debug.hcresearch.ltd` / `dev.hcresearch.ltd`.

## Required sibling folders

HomePage is not self-contained. On the same machine (typically `C:\Coding Projects`), you also need:

| Folder | Why |
|--------|-----|
| **Manager** | `service_launcher_utils` — kill/launch by port, used by `debug.py` |
| **summary** | `scan_metrics` — file/LOC metrics for the dashboard |
| **Other project dirs** | Each tile/service in `debug.py` `SERVICE_FOLDERS` (Sector, Tearsheet Generator, etc.) |

`debug.py` assumes `BASE_DIR = C:\Coding Projects`. Change that constant if your root path differs.

## Install steps

1. **Clone the canonical repo**
   ```bash
   git clone https://github.com/klefebvre6/homepage.git
   cd homepage
   ```
   (If your remote still points at `klefe6/HomePage`, use the URL that matches your GitHub account after you align remotes.)

2. **Python 3.10+** (3.13 used locally). Create a venv:
   ```bash
   python -m venv .venv13
   .venv13\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Optional thumbnails** (regenerate homepage card images):
   ```bash
   pip install playwright
   playwright install chromium
   python scripts/capture_homepage_thumbnails.py
   ```

4. **Clone or restore sibling repos** under the same parent directory (`Manager`, `summary`, and each service project).

5. **Environment** — copy `.env` from Google Drive (see below). Set variables in the shell or wire `python-dotenv` if you add it later. Never commit `.env`.

## Restore private files from Google Drive

Copy from your Drive backup into the repo root (see `backup_manifest.md`):

```
HomePage-backup/
├── .env
├── cache/metrics_cache.json    (optional — speeds metrics)
├── logs/                       (optional — history only)
└── pids/                       (optional — regenerable)
```

Do **not** restore `.venv13` from Drive; rebuild with `pip install -r requirements.txt`.

## Start homepage

```bat
cd C:\Coding Projects\HomePage
reboot_homepage.bat
```

Or:

```bat
.venv13\Scripts\activate
python main.py
```

Listens on **127.0.0.1:8005** (or `HOMEPAGE_PORT` if you add env support later).

## Start Service Dashboard

For relaunch support, use the auto-restart launcher:

```bat
launch_service_dashboard.bat
```

Or one-shot:

```bat
reboot_debug.bat
```

Listens on **127.0.0.1:8006** (or `PORT` in environment).

## Verify ports 8005 and 8006

| Check | Expected |
|-------|----------|
| `http://127.0.0.1:8005/` | HTTP **200** (Dash homepage) |
| `http://127.0.0.1:8006/` | HTTP **401** without auth |
| `http://127.0.0.1:8006/` with Basic Auth | HTTP **200** using credentials from your `.env` |

PowerShell example (replace placeholders with your values):

```powershell
curl.exe -s -o NUL -w "8005: %{http_code}`n" http://127.0.0.1:8005/
curl.exe -s -o NUL -w "8006: %{http_code}`n" -u YOUR_USER:YOUR_PASS http://127.0.0.1:8006/
```

## What is not included in this repo

- **Other applications** (Sector, Tearsheet Generator, TWIFO, CTA, etc.) — separate GitHub repos / folders.
- **Trading Video Library** — archived; not part of the active HomePage backup plan. Confirm separately whether content was migrated to Condensa or another archive.
- **Summary Engine** — separate Docker project; may appear on the homepage tiles but is not stored in this repo.
- **Databases, uploads, API keys** for sibling services — backup those projects on their own.
- **Cloudflare tunnel config** — lives under `Manager/cloudflare_tunnel_config.yaml` (or cloud dashboard).

## Security steps after restore

1. **Rotate** `DEBUG_PASSWORD`, `FLASK_SECRET_KEY`, and `METRICS_ADMIN_KEY` if the old machine was compromised.
2. **Never** commit `.env` or paste real secrets into GitHub.
3. Replace weak **in-code defaults** in `debug.py` by setting environment variables from `.env`.
4. Restrict network access to ports 8005/8006 if the machine is on an untrusted network (tunnel + auth for public access).
5. Review Cloudflare tunnel ingress so only intended hostnames are exposed.

## Related docs

- `backup_manifest.md` — what goes to GitHub vs Google Drive
- `.env.example` — placeholder keys only
- `README.md` — quick start
