"""Create the release package from tracked Windows source and the compiled relay."""
from pathlib import Path
import hashlib,subprocess,zipfile
root=Path(__file__).resolve().parents[2]
windows=root/"windows"
target=root/"downloads";target.mkdir(exist_ok=True)
zip_path=target/"LiveLingo_Windows_1.5_Continuous_Voice.zip"
paths=subprocess.check_output(["git","-C",str(root),"ls-files","-z","windows"],text=True).split("\0")
with zipfile.ZipFile(zip_path,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for rel in filter(None,paths):
        p=root/rel
        if p.is_file():z.write(p,p.relative_to(windows).as_posix())
    exe=windows/"native"/"LiveLingoAudio.exe"
    assert exe.is_file() and exe.read_bytes()[:2]==b"MZ","Missing native binary"
    z.write(exe,"native/LiveLingoAudio.exe")
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None
    assert "native/LiveLingoAudio.exe" in z.namelist() and "START.bat" in z.namelist()
sha=hashlib.sha256(zip_path.read_bytes()).hexdigest()
(target/"SHA256SUMS-LiveLingo-1.5.txt").write_text(f"{sha}  {zip_path.name}\n",encoding="ascii")
print(zip_path,sha,flush=True)
