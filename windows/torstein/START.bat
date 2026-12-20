@echo off
setlocal
cd /d "%~dp0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0TorsteinOCR.ps1"
if errorlevel 1 (
  echo.
  echo Torstein OCR nie mogl sie uruchomic. Sprawdz komunikat powyzej.
  pause
)
