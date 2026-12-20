# Runs only for this process. No global execution policy or system PATH changes.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$AppName = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'app_name.txt') -Raw).Trim()
$Base = Join-Path $env:LOCALAPPDATA 'TorsteinApps'
$AppData = Join-Path $Base $AppName
New-Item -ItemType Directory -Force -Path $AppData | Out-Null
$Python = Join-Path $Base 'Python312\python.exe'
function Valid-Python([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    try {
        $test = & $Path -c "import tkinter,sys,struct;print('OK' if sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 'NO')" 2>$null
        return ($LASTEXITCODE -eq 0 -and $test -eq 'OK')
    } catch { return $false }
}
if (-not (Valid-Python $Python)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try {
            $candidate = & py -3.12 -c "import sys;print(sys.executable)" 2>$null
            if ($candidate -and (Valid-Python $candidate)) { $Python = $candidate }
        } catch {}
    }
}
if (-not (Valid-Python $Python)) {
    if (Get-Command python.exe -ErrorAction SilentlyContinue) {
        try {
            $candidate = & python.exe -c "import sys;print(sys.executable)" 2>$null
            if ($candidate -and (Valid-Python $candidate)) { $Python = $candidate }
        } catch {}
    }
}
if (-not (Valid-Python $Python)) {
    Write-Host "Aplikacja wymaga Python 3.12 x64 z Tkinter." -ForegroundColor Cyan
    Write-Host "Pierwsze uruchomienie pobierze oficjalny instalator Pythona i biblioteki. Nie trzeba miec uprawnien administratora."
    $answer = Read-Host "Zgoda na pobranie i instalacje lokalna? [T/N]"
    if ($answer -notmatch '^(t|tak|y|yes)$') { Write-Host 'Anulowano.'; exit 0 }
    $Installer = Join-Path $env:TEMP 'TorsteinApps-python-3.12.10-amd64.exe'
    Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile $Installer
    $signature = Get-AuthenticodeSignature -FilePath $Installer
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Python Software Foundation') { throw 'Nie mozna potwierdzic podpisu oficjalnego instalatora Pythona.' }
    $Target = Join-Path $Base 'Python312'
    $arg = "/quiet InstallAllUsers=0 TargetDir=`"$Target`" PrependPath=0 Include_launcher=0 Include_pip=1 Include_tcltk=1 Include_test=0 Include_doc=0 Include_dev=0 Include_debug=0 Shortcuts=0"
    $process = Start-Process -FilePath $Installer -ArgumentList $arg -Wait -PassThru
    if ($process.ExitCode -notin @(0,3010)) { throw "Instalator Pythona zwrocil blad $($process.ExitCode)." }
    $Python = Join-Path $Target 'python.exe'
    if (-not (Valid-Python $Python)) { throw 'Python nie jest gotowy. Zainstaluj Python 3.12 x64 (z Tkinter) z python.org i uruchom START.bat ponownie.' }
}
$Venv = Join-Path $AppData 'venv'
$VPython = Join-Path $Venv 'Scripts\python.exe'
if (-not (Valid-Python $VPython)) {
    Write-Host 'Tworzenie lokalnego srodowiska...' -ForegroundColor Cyan
    & $Python -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw 'Blad tworzenia srodowiska.' }
}
$requirements = Join-Path $PSScriptRoot 'requirements.txt'
$hash = (Get-FileHash -Algorithm SHA256 $requirements).Hash
$marker = Join-Path $Venv 'requirements.sha256'
if ((-not (Test-Path $marker)) -or ((Get-Content $marker -Raw).Trim() -ne $hash)) {
    Write-Host 'Instalowanie bibliotek z PyPI (pierwsze uruchomienie, moze potrwac kilka minut)...' -ForegroundColor Cyan
    & $VPython -m pip --isolated install --disable-pip-version-check --no-input --index-url https://pypi.org/simple --only-binary=:all: --no-deps --require-hashes -r $requirements
    if ($LASTEXITCODE -ne 0) { throw 'Nie udalo sie zainstalowac bibliotek. Sprawdz Internet i uruchom ponownie.' }
    Set-Content -Path $marker -Value $hash
}
& $VPython (Join-Path $PSScriptRoot 'app.py')
exit $LASTEXITCODE
