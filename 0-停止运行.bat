@echo off
chcp 65001 >nul
title Stop UnipusAI Helper
set "PROF1=%~dp0UnipusAI-Helper\logs\edge_profile"
set "PROF2=%~dp0logs\edge_profile"
echo ============================================================
echo   Stopping UnipusAI Helper
echo   - python jobs of this project
echo   - msedgedriver
echo   - Edge started with the project profile
echo   (your own Edge windows are NOT touched)
echo ============================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$pat='UnipusAI-Helper|ensure_scores|sentence_loop|redo_|review|fetch_scores|UnipusAI_Helper'; $k=0; Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match $pat } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $k++ }; Get-CimInstance Win32_Process -Filter \"Name='msedgedriver.exe'\" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $k++ }; Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -match 'edge_profile' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $k++ }; Start-Sleep -Seconds 2; foreach ($p in @('%PROF1%','%PROF2%')) { foreach ($n in 'SingletonLock','SingletonCookie','SingletonSocket','Lockfile') { $f=Join-Path $p $n; if (Test-Path $f) { Remove-Item $f -Force -ErrorAction SilentlyContinue } } }; Write-Host ('  processes stopped: ' + $k)"
echo.
echo   Done. The profile lock has been released, you can start again now.
echo.
pause
