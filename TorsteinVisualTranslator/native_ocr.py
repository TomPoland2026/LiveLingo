"""Use the same native Windows OCR engine as the bundled Torstein tool."""
from __future__ import annotations
import base64
import json
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time

ROOT=Path(__file__).resolve().parent/"torstein"

def powershell():
    path=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    if not path.is_file():
        raise RuntimeError("Torstein OCR wymaga Windows PowerShell 5.1.")
    return str(path)

def command(script):
    return [powershell(),"-NoLogo","-NoProfile","-STA","-ExecutionPolicy","Bypass","-File",str(ROOT/script)]

class NativeEngine:
    def __init__(self,language, cancel=None,timeout=50,script="Bridge.ps1"):
        self.language=language
        self.cancel=cancel or threading.Event()
        self.timeout=timeout
        self.script=script
        self.process=None
        self.responses=queue.Queue()
        self.reader=None
    def __enter__(self):
        self.process=subprocess.Popen(command(self.script),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,encoding="utf-8",text=True,bufsize=1,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        def receive():
            try:
                for line in self.process.stdout:self.responses.put(line)
            finally:self.responses.put(None)
        self.reader=threading.Thread(target=receive,daemon=True);self.reader.start()
        return self
    def _request(self,request):
        if self.cancel.is_set():raise InterruptedError("Anulowano OCR.")
        if not self.process or self.process.poll() is not None:raise RuntimeError("Torstein OCR nie uruchomił się.")
        self.process.stdin.write(json.dumps(request,ensure_ascii=True)+"\n")
        self.process.stdin.flush()
        deadline=time.monotonic()+self.timeout
        while not self.cancel.is_set():
            if time.monotonic()>deadline:raise TimeoutError("Torstein OCR nie odpowiedział na czas.")
            try:line=self.responses.get(timeout=.1)
            except queue.Empty:continue
            if line is None:raise RuntimeError("Silnik Windows OCR został zamknięty.")
            try:r=json.loads(base64.b64decode(line.strip()).decode("utf-8"))
            except (ValueError,UnicodeError):continue
            if not r.get("ok"):raise RuntimeError(r.get("error","Błąd natywnego OCR."))
            return r
        raise InterruptedError("Anulowano OCR.")
    def languages(self):
        return self._request({"action":"languages"})["languages"]
    def recognize(self,image):
        with tempfile.TemporaryDirectory(prefix="torstein-visual-") as tmp:
            path=Path(tmp)/"screen.bmp"
            image.convert("RGB").save(path,"BMP")
            return self._request({"action":"layout","path":str(path),"language":self.language})["result"]
    def pdf_image(self,path,page):
        from PIL import Image
        with tempfile.TemporaryDirectory(prefix="torstein-pdf-") as tmp:
            out=Path(tmp)/"page.img"
            self._request({"action":"pdf","path":str(Path(path).resolve()),"page":page,"output":str(out)})
            with Image.open(out) as im:return im.convert("RGB")
    def camera_image(self):
        from PIL import Image,ImageOps
        with tempfile.TemporaryDirectory(prefix="torstein-camera-") as tmp:
            out=Path(tmp)/"picture.jpg"
            self._request({"action":"camera","output":str(out)})
            with Image.open(out) as im:return ImageOps.exif_transpose(im).convert("RGB")
    def __exit__(self,*exc):
        p=self.process
        if p:
            if p.poll() is None:
                try:
                    p.stdin.write('{"action":"quit"}\n');p.stdin.flush();p.wait(timeout=1)
                except (OSError,subprocess.TimeoutExpired):
                    p.kill();p.wait(timeout=5)
            if p.stdin:p.stdin.close()
            if self.reader:self.reader.join(timeout=2)
            if p.stdout:p.stdout.close()
            self.process=None

class AccessibleReader:
    def __init__(self,cancel):
        self.cancel=cancel;self.engine=None
        self.ready=threading.Event();self.startup=None
    def __enter__(self):
        try:
            self.engine=NativeEngine("auto",self.cancel,timeout=6,script="AccessibleBridge.ps1")
            self.engine.__enter__()
            engine=self.engine
            # Startup assemblies can take longer than a hover. Start independently of OCR.
            def warm():
                try:
                    engine._request({"action":"ping"})
                    engine.timeout=.35
                    self.ready.set()
                except Exception:pass
            self.startup=threading.Thread(target=warm,daemon=True);self.startup.start()
        except Exception:self.engine=None
        return self
    def text_at(self,point):
        if not self.engine or not self.ready.is_set():return None
        try:
            value=self.engine._request({"action":"point","x":point[0],"y":point[1]}).get("text")
            if isinstance(value,str) and 1<len(value)<=300 and any(c.isalpha() for c in value):return value.strip()
        except Exception:
            # Do not let an unresponsive provider stall OCR. Kill the separate bridge.
            self.close()
        return None
    def close(self):
        if self.engine:
            try:
                if self.engine.process and self.engine.process.poll() is None:self.engine.process.kill()
            except OSError:pass
            if self.startup:self.startup.join(timeout=.5)
            try:self.engine.__exit__(None,None,None)
            except Exception:pass
            self.engine=None
    def __exit__(self,*args):self.close()
