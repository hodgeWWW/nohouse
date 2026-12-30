@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Scripts\run.ps1" -Play %*
echo.
pause
