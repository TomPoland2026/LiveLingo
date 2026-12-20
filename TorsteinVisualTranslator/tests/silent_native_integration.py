"""Actual UI Automation bridge on a WinForms test window (no audio/no web)."""
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from native_ocr import NativeEngine,powershell
from fast_capture import WindowTarget,bounds_candidates,target_active,activate
from silent_reader import direct_lines
from app import dpi_aware

dpi_aware()
with NativeEngine("auto",timeout=8,script="SilentBridge.ps1") as engine:
    assert engine._request({"action":"ping"})["ok"]
    assert engine._request({"action":"window","hwnd":0,"pid":0,"bounds":[0,0,500,500]})["lines"]==[]
    print("Silent bridge handshake and invalid-window denial passed.",flush=True)
    env=os.environ.copy()
    p=subprocess.Popen([powershell(),"-NoProfile","-STA","-ExecutionPolicy","Bypass","-File",str(Path(__file__).with_name("silent_fixture.ps1"))],
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding="utf-8",text=True,creationflags=subprocess.CREATE_NO_WINDOW,env=env)
    try:
        values=queue.Queue()
        threading.Thread(target=lambda:values.put(p.stdout.readline()),daemon=True).start()
        hwnd=int(values.get(timeout=12).strip())
        target=WindowTarget(hwnd,p.pid,"Torstein silent reader integration")
        activate(target)
        deadline=time.monotonic()+3
        while not target_active(target) and time.monotonic()<deadline:time.sleep(.1)
        if not target_active(target):
            print("Positive UI Automation fixture unavailable: the runner did not grant foreground.",flush=True)
        else:
            rect=bounds_candidates(target)[0]
            samples=[]
            for _ in range(5):
                start=time.monotonic()
                response=engine._request({"action":"window","hwnd":hwnd,"pid":p.pid,"bounds":rect,"debug":True})
                labels=direct_lines(response["lines"],rect)
                if not labels:print("BRIDGE DIAGNOSTICS",response, "bounds",rect,flush=True)
                samples.append(time.monotonic()-start)
                if any("Open the door"==line.text for line in labels):break
                time.sleep(.1)
            texts=[line.text for line in labels]
            print("ACTUAL UIA LABELS:",texts,"bridge request seconds:",samples,flush=True)
            assert "Open the door" in texts,texts
            assert not any("secret" in text.casefold() or "private" in text.casefold() for text in texts),texts
            assert engine._request({"action":"window","hwnd":hwnd,"pid":0,"bounds":rect})["lines"]==[]
    finally:
        p.kill();p.wait(timeout=5)
        p.stdout.close();p.stderr.close()
