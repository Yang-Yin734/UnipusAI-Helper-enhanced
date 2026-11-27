@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY goto nopy

echo ============================================================
echo  Step 1/3  Read all scores from the study record
echo ============================================================
%PY% fetch_scores.py --json scores.json
if errorlevel 1 goto fail

echo.
echo ============================================================
echo  Step 2/3  Dry run: locate every task below 90
echo ============================================================
%PY% review_all.py --dry-run --no-fetch
if errorlevel 1 goto fail

echo.
echo ============================================================
echo  Step 3/3  Redo and submit (platform keeps the best score)
echo ============================================================
%PY% review_all.py --threshold 90 --no-fetch
if errorlevel 1 goto fail

echo.
echo ============================================================
echo  Re-check scores
echo ============================================================
%PY% fetch_scores.py --json scores.json
goto end

:fail
echo.
echo [FAILED] The step above returned non-zero.
echo   Most likely: Edge is not running, or the login expired.
echo   The script tries to fix it automatically; if it still fails,
echo   open Edge manually, log in to u-campus, then run this again.

:end
echo.
pause
exit /b 0

:nopy
echo.
echo [ERROR] Python not found.
echo   Install Python 3.9 or newer from https://www.python.org/downloads/
echo.
pause
exit /b 1