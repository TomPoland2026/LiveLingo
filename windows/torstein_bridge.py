"""Use the same native Windows OCR engine as the bundled Torstein tool."""
from __future__ import annotations
import base64
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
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

def launch_full_tool(offline=False):
    args=command("TorsteinOCR.ps1")
    if offline:args.extend(["-OfflinePython",sys.executable])
    return subprocess.Popen(args,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))

class NativeEngine:
    def __init__(self,language, cancel=None,timeout=50):
        self.language=language
        self.cancel=cancel or threading.Event()
        self.timeout=timeout
        self.process=None
        self.responses=queue.Queue()
        self.reader=None
    def __enter__(self):
        self.process=subprocess.Popen(command("Bridge.ps1"),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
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
        with tempfile.TemporaryDirectory(prefix="livel-native-ocr-") as tmp:
            path=Path(tmp)/"screen.png"
            image.save(path,"PNG")
            return self._request({"action":"image","path":str(path),"language":self.language}).get("text","")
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
