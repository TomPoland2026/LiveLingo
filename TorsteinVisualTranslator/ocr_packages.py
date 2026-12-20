"""Install only the requested, official Windows language capabilities after user consent."""
from __future__ import annotations
import base64
import subprocess
from native_ocr import powershell

# Preferred regional tag; the elevated command queries the actual Windows capability list.
PREFERRED={"en":"en-US","pl":"pl-PL","es":"es-ES","de":"de-DE","fr":"fr-FR","it":"it-IT","pt":"pt-PT","uk":"uk-UA","ru":"ru-RU","cs":"cs-CZ","sk":"sk-SK","nl":"nl-NL","sv":"sv-SE","da":"da-DK","no":"nb-NO","fi":"fi-FI","tr":"tr-TR","ja":"ja-JP","zh":"zh-CN","zh-CN":"zh-CN","ko":"ko-KR","ar":"ar-SA"}

def matching_language(language,available):
    tags=[str(x.get("Tag","")) for x in available if isinstance(x,dict) and x.get("Tag")]
    if language=="auto":return "auto" if tags else None
    preferred=PREFERRED.get(language,language).lower()
    base=preferred.split("-")[0]
    # Windows Norwegian OCR uses nb-NO (Bokmal).
    matches=[tag for tag in tags if tag.lower()==preferred]
    if matches:return matches[0]
    if base=="zh":
        matches=[tag for tag in tags if tag.lower() in ("zh-hans","zh-hans-cn")]
        return matches[0] if matches else None
    return next((tag for tag in tags if tag.lower().split("-")[0]==base),None)

def install_script(language):
    if language=="auto":language="en"
    if language not in PREFERRED:raise ValueError("Nieobsługiwany język OCR.")
    preferred=PREFERRED[language]
    # Values are selected from a fixed whitelist, never interpolated from typed text.
    base=preferred.split("-")[0]
    return '''
$ErrorActionPreference = 'Stop'
try {
    Write-Host "Torstein Visual Translator - Windows OCR (%s)" -ForegroundColor Cyan
    Write-Host "Sprawdzam oficjalne pakiety Windows. Moze to potrwac kilka minut."
    $caps = @(Get-WindowsCapability -Online | Where-Object { $_.Name -like 'Language.OCR~~~*' })
    $ocr = $caps | Where-Object { $_.Name -like 'Language.OCR~~~%s~*' } | Select-Object -First 1
    if (-not $ocr -and '%s' -ne 'zh') {
        $ocr = $caps | Where-Object { $_.Name -like 'Language.OCR~~~%s-*' } | Select-Object -First 1
    }
    if (-not $ocr) { Write-Host 'Windows nie udostepnia pakietu OCR dla tego jezyka.'; Start-Sleep 3; exit 20 }
    $tag = ($ocr.Name -split '~')[3]
    $basic = Get-WindowsCapability -Online -Name ("Language.Basic~~~" + $tag + "~0.0.1.0")
    $restart = $false
    if ($basic.State -ne 'Installed') {
        Write-Host "Instaluje wymagany pakiet podstawowy: $tag"
        $result = Add-WindowsCapability -Online -Name $basic.Name
        $restart = $restart -or $result.RestartNeeded
    }
    if ($ocr.State -ne 'Installed') {
        Write-Host "Instaluje pakiet OCR: $tag"
        $result = Add-WindowsCapability -Online -Name $ocr.Name
        $restart = $restart -or $result.RestartNeeded
    }
    $state = (Get-WindowsCapability -Online -Name $ocr.Name).State
    if ($restart -or $state -eq 'InstallPending') { Write-Host 'Wymagany restart Windows.'; Start-Sleep 3; exit 21 }
    if ($state -ne 'Installed') { throw "Stan pakietu: $state" }
    Write-Host 'Pakiet OCR jest zainstalowany.' -ForegroundColor Green
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Start-Sleep 5
    exit 22
}
''' % (preferred,preferred,base,base)

def install_language(language):
    """Windows UAC is shown. Never elevate the whole translator or change display language."""
    payload=base64.b64encode(install_script(language).encode("utf-16-le")).decode("ascii")
    # Start-Process uses the fixed system executable; the only arguments are literal flags and
    # a base64-encoded command generated from the whitelist above.
    wrapper=f"""
$ErrorActionPreference='Stop'
try {{
    $exe=Join-Path $env:SystemRoot 'System32\\WindowsPowerShell\\v1.0\\powershell.exe'
    $p=Start-Process -FilePath $exe -ArgumentList @('-NoProfile','-EncodedCommand','{payload}') -Verb RunAs -PassThru -Wait
    exit $p.ExitCode
}} catch {{ exit 23 }}
"""
    encoded=base64.b64encode(wrapper.encode("utf-16-le")).decode("ascii")
    result=subprocess.run([powershell(),"-NoProfile","-EncodedCommand",encoded],
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),check=False)
    return result.returncode
