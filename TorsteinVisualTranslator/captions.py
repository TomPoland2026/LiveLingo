"""Nonblocking, Windows-local caption speech and optional expiry."""
from __future__ import annotations
import threading
from native_ocr import NativeEngine
from steady_overlay import ready

EXPIRIES=("Bez limitu","1 s","2 s","3 s","5 s")
RATES={"Wolno":-2,"Normalnie":0,"Szybko":3}

def caption_keys(rows):
    return tuple(sorted({(r.line.text,r.translation.strip()) for r in rows if ready(r)}))

class CaptionClock:
    def __init__(self):
        self.reset()
    def reset(self):
        self.key=();self.deadline=None
    def observe(self,rows,seconds,now):
        key=caption_keys(rows)
        if key==self.key:return False
        self.key=key
        self.deadline=now+seconds if key and seconds else None
        return True
    def expired(self,now):
        return self.deadline is not None and now>=self.deadline

class SpeechTracker:
    def __init__(self):self.previous=set()
    def reset(self):self.previous.clear()
    def update(self,lang,rows):
        # Only translated words, and only newly appearing text. Positions/OCR jitter
        # do not cause repeated speech. Preserve reading order.
        active=set();new=[]
        for row in rows:
            if not ready(row):continue
            key=(lang," ".join(row.translation.split()))
            if key not in active and key not in self.previous:new.append(key[1])
            active.add(key)
        self.previous=active
        return " ".join(new)[:1800]

class SpeechWorker:
    """One lazy bridge per session; latest pending request wins, never blocks OCR."""
    def __init__(self,report,engine_factory=NativeEngine):
        self.report=report;self.factory=engine_factory
        self.session=None
    def submit(self,lang,text,rate=0):
        if not text.strip():return
        if self.session is None:
            event=threading.Event();condition=threading.Condition();slot=[None]
            self.session=(event,condition,slot)
            threading.Thread(target=self._run,args=self.session,daemon=True).start()
        event,condition,slot=self.session
        with condition:
            slot[0]=(lang,text,rate);condition.notify()
    def _run(self,event,condition,slot):
        try:
            with self.factory("auto",event,timeout=8,script="SpeechBridge.ps1") as engine:
                while not event.is_set():
                    with condition:
                        condition.wait_for(lambda:event.is_set() or slot[0] is not None)
                        if event.is_set():break
                        lang,text,rate=slot[0];slot[0]=None
                    try:
                        engine._request({"action":"speak","language":lang,"text":text,"rate":rate})
                        if not event.is_set():self.report(event,"Lektor: "+lang.upper())
                    except Exception as error:
                        if not event.is_set():self.report(event,"Lektor: "+str(error))
        except Exception as error:
            if not event.is_set():self.report(event,"Lektor: "+str(error))
    def stop(self):
        if self.session:
            event,condition,slot=self.session;self.session=None
            with condition:
                event.set();slot[0]=None;condition.notify_all()
