@echo off
cd /d "%~dp0.."
start "" "http://127.0.0.1:8765/?mode=guest"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m stores.form.shop
) else (
    python -m stores.form.shop
)
pause
