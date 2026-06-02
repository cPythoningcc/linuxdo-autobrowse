@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_python_autobrowse.ps1"
if errorlevel 1 (
  echo.
  echo Launch failed. Please read the error message above.
  pause
)
