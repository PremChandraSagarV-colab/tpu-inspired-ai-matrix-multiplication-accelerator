@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  start "Tile Lab server" /min py -3 web\server.py
) else (
  start "Tile Lab server" /min python web\server.py
)
echo Waiting for the local simulator...
powershell -NoProfile -Command "$limit=(Get-Date).AddSeconds(15); do { try { Invoke-WebRequest 'http://127.0.0.1:8000/api/health' -UseBasicParsing -TimeoutSec 1 | Out-Null; exit 0 } catch { Start-Sleep -Milliseconds 300 } } while ((Get-Date) -lt $limit); exit 1"
if errorlevel 1 (
  echo Tile Lab did not start. Check that Python is installed and port 8000 is available.
  pause
  exit /b 1
)
start "" http://127.0.0.1:8000
pause
