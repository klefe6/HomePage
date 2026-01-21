# Service Dashboard Launcher with Auto-Restart (PowerShell)
# This script monitors the Service Dashboard and automatically restarts it if it exits.
# Required for the "Relaunch Page" button to work properly.

$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptPath

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "Service Dashboard Launcher (Auto-Restart Enabled)" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This launcher will automatically restart the Service Dashboard" -ForegroundColor Yellow
Write-Host "if it exits. This enables the 'Relaunch Page' button to work." -ForegroundColor Yellow
Write-Host ""
Write-Host "Press Ctrl+C to stop the launcher and dashboard." -ForegroundColor Yellow
Write-Host ""

$pythonExe = "python"
$venvPath = Join-Path $scriptPath ".venv13\Scripts\python.exe"

# Check if venv exists
if (Test-Path $venvPath) {
    $pythonExe = $venvPath
    Write-Host "[INFO] Using virtual environment Python" -ForegroundColor Green
} else {
    Write-Host "[WARN] Virtual environment not found, using system Python" -ForegroundColor Yellow
}

while ($true) {
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "[$timestamp] Starting Service Dashboard..." -ForegroundColor Green
    Write-Host ""
    
    try {
        # Start the Service Dashboard
        & $pythonExe debug.py
        
        $exitCode = $LASTEXITCODE
        $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        Write-Host ""
        Write-Host "[$timestamp] Service Dashboard exited (exit code: $exitCode)" -ForegroundColor Yellow
        Write-Host "[INFO] Waiting 1 second before restarting..." -ForegroundColor Yellow
        Start-Sleep -Seconds 1
        Write-Host ""
    }
    catch {
        Write-Host "[ERROR] Exception occurred: $_" -ForegroundColor Red
        Write-Host "[INFO] Waiting 1 second before restarting..." -ForegroundColor Yellow
        Start-Sleep -Seconds 1
    }
}
