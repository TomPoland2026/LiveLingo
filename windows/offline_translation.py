"""One strict routing policy shared by speech, typed text, OCR and subtitle files."""
from __future__ import annotations
import threading
from collections import OrderedDict
from common import translate as online_translate
from local_models import LocalModels,MODELS

ONLINE="Online (wszystkie języki)"
OFFLINE="Tylko offline (EN ↔ PL)"
MODES=(ONLINE,OFFLINE)

class TranslationEngine:
    def __init__(self,models=None,online=online_translate):
        self.models=models if models is not None else LocalModels()
        self.online=online
        self.lock=threading.Lock()
        self.cache=OrderedDict()
    def available(self,source,target,auto=False):
        if source==target:return True
        if source=="auto":return target in ("pl","en") and self.models.supports("auto",target)
        if (source,target) not in MODELS:return False
        return self.models.supports(source,target) and (not auto or self.models.supports(target,source))
    def require(self,source,target,auto=False):
        if not self.available(source,target,auto):
            raise RuntimeError("Offline obsługuje EN ↔ PL. Wybierz te języki i kliknij Przygotuj modele offline.")
    def translate(self,text,source,target,mode=ONLINE,cancel=None,session=None):
        token=cancel if cancel is not None else threading.Event()
        if token.is_set():raise InterruptedError("Anulowano.")
        if not text.strip() or source==target:return text.strip()
        if mode==ONLINE:return self.online(text,source,target,session)
        if mode!=OFFLINE:raise ValueError("Nieznany tryb tłumaczenia.")
        self.require(source,target)
        key=(source,target,text.strip())
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key);return self.cache[key]
        value=self.models.translate(source,target,text,token,device="cpu",profile="turbo")
        if token.is_set():raise InterruptedError("Anulowano.")
        if not value.strip():raise RuntimeError("Brak tłumaczenia offline.")
        with self.lock:
            self.cache[key]=value;self.cache.move_to_end(key)
            if len(self.cache)>1500:self.cache.popitem(last=False)
        return value
