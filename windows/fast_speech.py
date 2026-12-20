"""Bounded capture -> recognition -> translation stages. No network or GUI imports."""
from __future__ import annotations
import queue
import threading

TURBO="Turbo (mniejsze opóźnienie)"
CLASSIC="Klasyczny (większy kontekst)"
SPEEDS=(TURBO,CLASSIC)

def phrase_limits(cfg):
    if cfg.get("speed_profile",TURBO)==TURBO:
        return min(float(cfg["silence"]),.35),min(float(cfg["segment"]),2.4)
    return float(cfg["silence"]),float(cfg["segment"])

def guard_voice(config):
    # WASAPI loopback captures the output itself. Only bypass for microphone +
    # explicit headphones option, never for computer audio.
    return not (config.get("source_input")=="Mikrofon" and config.get("headphones",False))

class SpeechPipeline:
    def __init__(self,cancel,recognize,translate,on_audio_drop,on_text_drop,on_error,audio_capacity=4,text_capacity=8):
        self.cancel=cancel;self.recognize=recognize;self.translate=translate
        self.on_audio_drop=on_audio_drop;self.on_text_drop=on_text_drop;self.on_error=on_error
        self.audio=queue.Queue(maxsize=audio_capacity);self.text=queue.Queue(maxsize=text_capacity)
        self.threads=[threading.Thread(target=self._asr,daemon=True),threading.Thread(target=self._translation,daemon=True)]
    def start(self):
        for t in self.threads:t.start()
    @staticmethod
    def _offer(q,item,on_drop):
        try:q.put_nowait(item);return
        except queue.Full:pass
        # The newest speech wins only when the device is genuinely overloaded.
        try:old=q.get_nowait()
        except queue.Empty:old=None
        if old is not None:on_drop(old)
        try:q.put_nowait(item)
        except queue.Full:on_drop(item)
    def submit(self,item):
        if not self.cancel.is_set():self._offer(self.audio,item,self.on_audio_drop)
    def _asr(self):
        try:
            while not self.cancel.is_set():
                try:item=self.audio.get(timeout=.1)
                except queue.Empty:continue
                if self.cancel.is_set():break
                result=self.recognize(item)
                if result and not self.cancel.is_set():self._offer(self.text,result,self.on_text_drop)
        except Exception as e:
            if not self.cancel.is_set():self.on_error(e);self.cancel.set()
    def _translation(self):
        try:
            while not self.cancel.is_set():
                try:item=self.text.get(timeout=.1)
                except queue.Empty:continue
                if not self.cancel.is_set():self.translate(item)
        except Exception as e:
            if not self.cancel.is_set():self.on_error(e);self.cancel.set()
    def close(self):
        self.cancel.set()
        for t in self.threads:t.join(timeout=.5)
