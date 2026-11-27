@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY goto nopy

if not exist "config.json" (
    echo [ERROR] config.json not found. Run "1-首次配置.bat" first.
    pause
    exit /b 1
)

echo ============================================================
echo  One-click score fixing  (all units, required tasks first)
echo    recording tasks  -> target 95
echo    other tasks      -> target 100
echo    expired/locked units are skipped automatically
echo    the platform always keeps your best score, so retries are safe
echo ============================================================
echo.
%PY% ensure_scores.py --all-units --required-only --target-rec 95 --target-other 100 --rounds 2
if errorlevel 1 (
    echo.
    echo [FAILED] See the message above.
    pause
)
exit /b 0

:nopy
echo.
echo [ERROR] Python not found.
echo   Install Python 3.9 or newer from https://www.python.org/downloads/
echo.
pause
exit /b 1