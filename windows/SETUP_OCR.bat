@echo off
setlocal
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\TorsteinApps\LiveLingo\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Najpierw uruchom START.bat. OCR przygotuje sie automatycznie w aplikacji.
  pause
  exit /b 1
)
echo Opcjonalne przygotowanie OCR: pobieranie silnika i modelu angielskiego.
"%PY%" -X utf8 ocr_runtime.py eng
if errorlevel 1 (echo Nie udalo sie przygotowac OCR. Ponow probe w aplikacji.& pause&exit /b 1)
echo OCR gotowy. Nie trzeba instalowac Tesseract osobno.
pause
