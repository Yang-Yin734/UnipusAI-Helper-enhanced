@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY goto nopy

if not exist "config.json" (
    echo ============================================================
    echo  First run detected - creating config.json from template
    echo ============================================================
    copy /y "config.example.json" "config.json" >nul
    echo.
    echo  config.json created.
    echo  Fill in YOUR OWN u-campus account and YOUR OWN API key.
    echo  Read "README-FIRST.txt" first if you have not.
    echo.
)

echo ============================================================
echo  Opening the config editor...
echo ============================================================
echo.
%PY% config_editor.py
if errorlevel 1 (
    echo.
    echo [ERROR] config_editor.py failed. See the message above.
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