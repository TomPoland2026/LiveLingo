"""Keep OCR and network translation independent; only current lines are displayed."""
from __future__ import annotations
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import time
from visual_core import Row

class LiveTranslations:
    def __init__(self,translator,cancel,workers=4,max_pending=8):
        self.translator=translator;self.cancel=cancel;self.max_pending=max_pending
        self.pool=ThreadPoolExecutor(max_workers=workers)
        self.futures={};self.values=OrderedDict();self.errors={};self.lines=[]
    def set_lines(self,lines):
        self.lines=list(lines)
        active={l.text for l in self.lines}
        for text,future in list(self.futures.items()):
            if text not in active and future.cancel():del self.futures[text]
        self.errors={k:v for k,v in self.errors.items() if k in active}
        # Database hits bypass the network queue even if all workers are blocked.
        missing=[text for text in active if text not in self.values]
        cached=self.translator.cached_many(missing)
        for text in missing:
            if text.strip() in cached:
                self.values[text]=cached[text.strip()]
                self.errors.pop(text,None)
                if len(self.values)>1500:self.values.popitem(last=False)
            elif self.translator.cache_only:
                self.errors[text]=("Brak tłumaczenia w pamięci (tryb offline).",float("inf"))
    def poll(self):
        now=time.monotonic()
        for text,future in list(self.futures.items()):
            if not future.done():continue
            del self.futures[text]
            try:
                self.values[text]=future.result();self.errors.pop(text,None)
                if len(self.values)>1500:self.values.popitem(last=False)
            except Exception as error:
                self.errors[text]=(str(error),now+4)
        active=list(dict.fromkeys(l.text for l in self.lines))
        for text in active:
            if len(self.futures)>=self.max_pending or self.cancel.is_set():break
            if self.translator.cache_only or text in self.values or text in self.futures:continue
            if text in self.errors and self.errors[text][1]>now:continue
            self.errors.pop(text,None)
            self.futures[text]=self.pool.submit(self.translator.translate,text,self.cancel)
        rows=[]
        for line in self.lines:
            if line.text in self.values:rows.append(Row(line,self.values[line.text]))
            elif line.text in self.errors:rows.append(Row(line,"",self.errors[line.text][0]))
        return rows,len(rows)<len(self.lines)
    def close(self):
        for f in self.futures.values():f.cancel()
        self.pool.shutdown(wait=False,cancel_futures=True)
