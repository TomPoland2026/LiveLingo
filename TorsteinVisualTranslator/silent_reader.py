"""Experimental, silent text-first path for selected windows; OCR always remains active."""
from __future__ import annotations
import math
import time
from native_ocr import AccessibleReader, NativeEngine
from visual_core import Line
from steady_overlay import overlap, same_text

FRESH=.65

def direct_lines(items,rect):
    """Validate screen coordinates before making text-local overlay boxes."""
    if not isinstance(items,list):return []
    x,y,r,b=rect;out=[]
    for item in items[:80]:
        try:
            text=item["text"]
            if not isinstance(text,str) or not 1<len(text.strip())<=300 or "\n" in text or "\r" in text or not any(c.isalpha() for c in text):continue
            u,v,s,t=map(float,item["box"])
            if not all(math.isfinite(n) for n in (u,v,s,t)):continue
            if not (x<=u<s<=r and y<=v<t<=b and 3<s-u<=1000 and 3<t-v<=80):continue
            line=Line(text.strip(),(math.floor(u-x),math.floor(v-y),math.ceil(s-x),math.ceil(t-y)),direct=True)
            if not any(same_text(line.text,other.text) and overlap(line.box,other.box)>.75 for other in out):out.append(line)
        except (ValueError,TypeError,KeyError,OverflowError):continue
    return out

class SilentReader(AccessibleReader):
    def __enter__(self):
        # Warm the bridge asynchronously; a slow or unavailable provider never blocks OCR.
        import threading
        try:
            self.engine=NativeEngine("auto",self.cancel,timeout=6,script="SilentBridge.ps1")
            self.engine.__enter__()
            engine=self.engine
            def warm():
                try:
                    engine._request({"action":"ping"})
                    engine.timeout=1.2
                    self.ready.set()
                except Exception:pass
            self.startup=threading.Thread(target=warm,daemon=True);self.startup.start()
        except Exception:self.engine=None
        return self
    def read_window(self,target,rect):
        if not self.engine or not self.ready.is_set():return []
        try:
            response=self.engine._request({"action":"window","hwnd":target.hwnd,"pid":target.pid,"bounds":rect})
            self.engine.timeout=.45  # first provider warm-up allowed longer; OCR never waits
            return direct_lines(response.get("lines"),rect)
        except Exception:
            self.close()
            return []

def merge_readings(ocr,direct,prefer_direct):
    """Use exact accessible text early; OCR retains nonoverlapping content and precise layout."""
    result=list(ocr)
    for line in direct:
        hits=[old for old in result if overlap(line.box,old.box)>.65]
        matched=next((old for old in hits if same_text(old.text,line.text)),None)
        if matched is not None:
            result[result.index(matched)]=Line(line.text,matched.box,matched.lines,direct=True)
        elif not hits:
            result.append(line)
        elif prefer_direct:
            # Do not let a broad accessibility label replace several independent OCR lines.
            if len(hits)==1:
                result.remove(hits[0]);result.append(line)
    return sorted(result,key=lambda line:(line.box[1],line.box[0]))

def fresh_reading(snapshot,rect,now=None):
    if snapshot is None:return [],0
    at,actual,lines=snapshot
    if actual!=rect or (now if now is not None else time.monotonic())-at>FRESH:return [],0
    return lines,at
