"""Conservative duplicate-speech filter for live captions.

Only automatic TTS is filtered. Captions, source text, translation and SRT
history retain the unmodified content. All state belongs to one live session.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import unicodedata

WORDS=re.compile(r"[^\W_]+(?:[’'\-][^\W_]+)*",re.UNICODE)
SHORT_WINDOW=10.0
LONG_WINDOW=30.0
ECHO_WINDOW=20.0
MAX_RECENT=64

def tokens(text):
    return tuple(m.group().casefold() for m in WORDS.finditer(unicodedata.normalize("NFC",str(text))))

def collapse_blocks(text):
    """Remove literal adjacent repetitions while keeping novel words/punctuation."""
    text=str(text);matches=list(WORDS.finditer(text))
    words=[unicodedata.normalize("NFC",m.group()).casefold() for m in matches]
    ranges=[];i=0;n=len(words)
    while i<n:
        found=None
        for width in range(1,min(48,(n-i)//2)+1):
            repeats=1
            base=words[i:i+width]
            while i+(repeats+1)*width<=n and words[i+repeats*width:i+(repeats+1)*width]==base:
                repeats+=1
            # Natural emphasis such as "tak, tak" is not an endless loop.
            minimum=4 if width==1 else 3 if width==2 else 2
            if repeats>=minimum:
                found=(width,repeats);break
        if found is None:
            i+=1;continue
        width,repeats=found;start=i+width;end=i+width*repeats
        ranges.append((matches[start].start(),matches[end].start() if end<n else len(text)))
        i=end
    if not ranges:return text.strip()
    parts=[];pos=0
    for start,end in ranges:parts.append(text[pos:start]);pos=end
    parts.append(text[pos:])
    return "".join(parts).strip()

@dataclass
class Entry:
    original:tuple
    spoken:tuple
    source:str
    target:str
    seen:float

@dataclass(frozen=True)
class Decision:
    text:str
    entry:Entry|None
    reason:str=""
    trimmed:bool=False

class VoiceRepeatFilter:
    def __init__(self):
        self.history=[]
        self.last=None
        self.last_time=0.0
        self.skipped=0
    def clear(self):
        self.history.clear();self.last=None;self.last_time=0.0
    def _time(self,stamp):
        self.last_time=max(self.last_time,float(stamp))
        return self.last_time
    def check(self,original,translated,source,target,stamp,detect_echo=False):
        now=self._time(stamp)
        self.history=[e for e in self.history if now-e.seen<=LONG_WINDOW]
        if self.last is not None and not any(e is self.last for e in self.history):self.last=None
        cleaned=collapse_blocks(translated)
        spoken=tokens(cleaned);orig=tokens(collapse_blocks(original))
        if not spoken:return Decision("",None,"empty")
        entry=Entry(orig,spoken,source,target,now)
        # Exact token matches ignore punctuation and letter case, but preserve
        # accents, changed numbers, negation, and distinct words.
        for old in reversed(self.history):
            age=now-old.seen
            identical=(old.source==source and old.target==target and old.spoken==spoken)
            long=len(spoken)>=3
            repeated=identical and (age<=LONG_WINDOW if long else (old is self.last and age<=SHORT_WINDOW))
            # Strong evidence of a reverse-direction feedback loop: both sides
            # of the recent translation return swapped. Short common words are
            # excluded to avoid muting normal yes/no exchanges.
            echo=(detect_echo and age<=ECHO_WINDOW and old.source==target and old.target==source
                  and len(orig)>=3 and len(spoken)>=3 and old.spoken==orig and old.original==spoken)
            if repeated or echo:
                old.seen=now;self.last=old;self.skipped+=1
                return Decision("",None,"echo" if echo else "repeat",cleaned!=str(translated).strip())
        return Decision(cleaned,entry,trimmed=cleaned!=str(translated).strip())
    def accepted(self,decision):
        # Record only text which actually entered the voice queue.
        if decision.entry is None:return
        self.history.append(decision.entry)
        self.history=self.history[-MAX_RECENT:]
        self.last=decision.entry
