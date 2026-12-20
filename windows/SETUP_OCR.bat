@echo off
setlocal
set "PY=%LOCALAPPDATA%\TorsteinApps\LiveLingo\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Najpierw uruchom START.bat, aby zainstalowac srodowisko.
  pause
  exit /b 1
)
"%PY%" -m pip install "Pillow>=10,<13"
if errorlevel 1 (echo Nie udalo sie zainstalowac Pillow.& pause&exit /b 1)
echo Gotowe. Tesseract nalezy zainstalowac osobno wedlug PRZECZYTAJ_PL.txt.
pause
