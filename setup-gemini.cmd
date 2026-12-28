@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-gemini.ps1"
if errorlevel 1 echo Setup did not complete. Check the message above.
pause
