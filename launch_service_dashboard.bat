@echo off
REM Service Dashboard Launcher with Auto-Restart
REM This script monitors the Service Dashboard and automatically restarts it if it exits.
REM Required for the "Relaunch Page" button to work properly.

cd /d "%~dp0"

echo ================================================================
echo Service Dashboard Launcher (Auto-Restart Enabled)
echo ================================================================
echo.
echo This launcher will automatically restart the Service Dashboard
echo if it exits. This enables the "Relaunch Page" button to work.
echo.
echo Press Ctrl+C to stop the launcher and dashboard.
echo.

:restart_loop
echo [%date% %time%] Starting Service Dashboard...
echo.

REM Check if venv exists and activate it
if exist ".venv13\Scripts\activate.bat" (
    call .venv13\Scripts\activate.bat
) else (
    echo [WARN] Virtual environment not found, using system Python
)

REM Start the Service Dashboard
python debug.py

REM If we get here, the process exited
echo.
echo [%date% %time%] Service Dashboard exited (exit code: %ERRORLEVEL%)
echo [INFO] Waiting 1 second before restarting...
timeout /t 1 /nobreak >nul

echo.
goto restart_loop
