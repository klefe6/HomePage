@echo off
REM Capture first-viewport screenshots for each homepage tile (requires Playwright + Chromium).
cd /d "%~dp0"
echo Installing Playwright browsers if needed...
python -m playwright install chromium 2>nul
python scripts\capture_homepage_thumbnails.py %*
pause
