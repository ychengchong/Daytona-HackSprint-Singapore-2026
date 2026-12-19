@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please follow the Windows setup in README.md first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import urllib.request; assert 'TrialRun' in urllib.request.urlopen('http://127.0.0.1:8787/',timeout=2).read().decode('utf8')" >nul 2>&1
if not errorlevel 1 (
  start "" "http://127.0.0.1:8787/"
  exit /b 0
)
".venv\Scripts\python.exe" dashboard.py --open
pause
