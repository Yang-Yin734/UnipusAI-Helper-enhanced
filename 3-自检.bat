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
echo  Offline self-check (no browser, no API calls)
echo ============================================================
echo.

%PY% -c "import selenium" >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Dependencies are not installed yet.
    echo   Open cmd in this folder and run:
    echo.
    echo     python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
    echo.
    echo   Then run this again.
    pause
    exit /b 1
)

%PY% diagnose_oral.py
echo.
echo Exit code: %ERRORLEVEL%    (0 = all checks passed)

if exist "scores.json" (
    echo.
    %PY% test_progress.py
) else (
    echo.
    echo [skip] test_progress.py needs scores.json; run "4-复核刷分.bat" once to create it.
)

echo.
echo --- guard checks (unit gate / task timeout / unlocked inference) ---
%PY% test_guards.py
echo Exit code: %ERRORLEVEL%    (0 = all checks passed)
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