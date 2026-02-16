@echo off
REM Purpose: Kill existing debug.py process and restart it
REM Author: Kevin Lefebvre
REM Last Updated: 2026-02-16

echo ========================================
echo  Rebooting Debug Dashboard (Port 8006)
echo ========================================
echo.

REM Kill process on port 8006
echo [1/2] Killing existing process on port 8006...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8006 ^| findstr LISTENING') do (
    echo Found PID: %%a
    taskkill /F /PID %%a 2>nul
    if errorlevel 1 (
        echo Warning: Could not kill PID %%a
    ) else (
        echo Successfully killed PID %%a
    )
)

REM Small delay to ensure port is released
timeout /t 2 /nobreak >nul

REM Start debug.py in new window
echo [2/2] Starting debug.py...
cd /d "%~dp0"
start "Debug Dashboard" python debug.py

echo.
echo ========================================
echo  Debug Dashboard restarted!
echo  Access at: http://localhost:8006
echo ========================================
echo.
pause
