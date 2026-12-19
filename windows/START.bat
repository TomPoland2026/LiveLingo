@echo off
cd /d "%~dp0"
title Uruchamianie aplikacji
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start.ps1"
if errorlevel 1 (
  echo.
  echo Nie udalo sie uruchomic. Przeczytaj komunikat powyzej.
  pause
)
