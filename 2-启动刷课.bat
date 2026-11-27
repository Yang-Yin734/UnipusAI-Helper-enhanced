@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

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
echo  Starting the auto-study GUI
echo ============================================================
echo.
%PY% UnipusAI_Helper.py
if errorlevel 1 (
    echo.
    echo [ERROR] UnipusAI_Helper.py failed. See the message above.
    pause
)
exit /b 0

:nopy
echo.
echo [ERROR] Python not found.
echo   Install Python 3.9 or newer from https://www.python.org/downloads/
echo   IMPORTANT: tick "Add python.exe to PATH" during installation.
echo.
pause
exit /b 1