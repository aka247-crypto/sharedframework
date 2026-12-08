@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "PS1=%SCRIPT_DIR%new_project_wizard.ps1"

if not exist "%PS1%" (
  echo new_project_wizard.ps1 was not found.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %*
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
  echo.
  echo Bootstrap wizard failed with exit code %EXIT_CODE%.
)

pause
exit /b %EXIT_CODE%
