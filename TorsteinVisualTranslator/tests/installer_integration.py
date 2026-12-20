"""Execute the installer's actual PowerShell control flow against fake DISM tools.
No actual package installation / UAC prompt is performed on CI."""
import sys,base64,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ocr_packages import install_script
from native_ocr import powershell
mock=r'''
$global:states=@{
    'Language.Basic~~~en-US~0.0.1.0'='NotPresent'
    'Language.OCR~~~en-US~0.0.1.0'='NotPresent'
}
function Get-WindowsCapability {
    param([switch]$Online,[string]$Name)
    foreach($key in $global:states.Keys) {
        if (-not $Name -or $key -eq $Name) {
            [pscustomobject]@{Name=$key;State=$global:states[$key]}
        }
    }
}
function Add-WindowsCapability {
    param([switch]$Online,[string]$Name)
    if (-not $global:states.ContainsKey($Name)) {throw 'Cannot install unknown package'}
    if ($Name -like 'Language.OCR*' -and $global:states['Language.Basic~~~en-US~0.0.1.0'] -ne 'Installed') {throw 'Basic missing'}
    $global:states[$Name]='Installed'
    Write-Host "MOCK INSTALLED $Name"
    [pscustomobject]@{RestartNeeded=$false}
}
'''
def run(code):
    encoded=base64.b64encode(code.encode("utf-16-le")).decode("ascii")
    p=subprocess.run([powershell(),"-NoProfile","-EncodedCommand",encoded],capture_output=True,encoding="utf-8",errors="replace",timeout=60)
    print(p.stdout,p.stderr)
    return p
p=run(mock+install_script("en"))
assert p.returncode==0,p.returncode
assert "MOCK INSTALLED Language.Basic~~~en-US" in p.stdout
assert "MOCK INSTALLED Language.OCR~~~en-US" in p.stdout
p=run(mock+"\n$global:states['Language.Basic~~~en-US~0.0.1.0']='Installed'\n$global:states['Language.OCR~~~en-US~0.0.1.0']='Installed'\n"+install_script("en"))
assert p.returncode==0 and "MOCK INSTALLED" not in p.stdout
p=run(mock+install_script("pl"))
assert p.returncode==20 and "MOCK INSTALLED" not in p.stdout
print("Windows installer logic passed: missing, already installed, unavailable; no system changes.")
