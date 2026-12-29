@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Tools\Start-GroundTravel.ps1" -Seat Guest
if errorlevel 1 pause
