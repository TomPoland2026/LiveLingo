"""Opt-in 2.2 recognition, language detection, and scan scheduling."""
from __future__ import annotations
from dataclasses import dataclass
import math
import re
import unicodedata
from PIL import Image,ImageOps,ImageFilter
from visual_core import normalize_lines,Line
from steady_overlay import overlap
from ocr_dictionary import base_lang

PROFILE_LABELS={"Turbo":"turbo","Zrównoważony":"balanced","Dokładny AI":"accurate",
                "Ultra Turbo":"ultra","Gaming AI":"gaming","Smart AI":"smart","Offline AI":"offline"}
FEATURES={
    "enhance":"Inteligentny OCR (kontrast / ostrość / małe czcionki)",
    "adaptive":"Adaptacyjna częstotliwość skanowania",
    "glossary":"Słownik gamingowy EN ↔ PL",
    "context":"Kontekst zdań i pamięć całych zwrotów",
    "stable":"Stabilizacja nakładki",
    "detect":"Automatyczne rozpoznawanie EN/PL (gdy źródło AUTO)",
}
PRESETS={
    "turbo":(), "balanced":(), "accurate":(),
    "ultra":("adaptive","glossary","stable","detect"),
    "gaming":tuple(FEATURES),
    "smart":("enhance","adaptive","context","stable","detect"),
    "offline":tuple(FEATURES),
}

def canonical_phrase(text):
    # Preserve case, negations, numbers, punctuation and word boundaries.
    return unicodedata.normalize("NFC"," ".join(text.split()))

def language_scores(text,dictionary=None):
    from hover_translate import language_evidence
    pl,en=language_evidence(text)
    if dictionary is None:return pl,en
    dictionary.load()
    lex=dictionary.words
    for word in re.findall(r"[^\W\d_]+",text.casefold(),re.UNICODE):
        if len(word)<3:continue
        p=lex.get("pl",{}).get(word,0);e=lex.get("en",{}).get(word,0)
        if p>=250 and e==0:pl+=2
        if e>=250 and p==0:en+=2
        # Both language frequency lists have different corpus sizes; avoid raw cross-comparison.
    return pl,en

def detect_language(text,dictionary=None):
    pl,en=language_scores(text,dictionary)
    if pl>=4 and pl>=en+3:return "pl"
    if en>=4 and en>=pl+3:return "en"
    return None

class AdaptiveScan:
    """Bounded backoff only on identical observations. New content restores the requested cadence."""
    def __init__(self,base,enabled=False):
        self.base=base;self.enabled=enabled;self.same=0
    def observe(self,changed):
        if changed:self.same=0
        else:self.same=min(self.same+1,12)
        return self.period
    @property
    def period(self):
        if not self.enabled or self.same<3:return self.base
        return min(max(self.base,min(1.2,self.base*4)),self.base*(2 if self.same<7 else 4))

def enhanced_image(image):
    """Bounded contrast/sharpen/upscale; never modifies the original screenshot."""
    w,h=image.size
    scale=min(1.7,2600/max(w,h),math.sqrt(7_500_000/(w*h)))
    scale=max(1.,scale)
    result=ImageOps.autocontrast(ImageOps.grayscale(image),cutoff=.5)
    if scale>1.10:result=result.resize((round(w*scale),round(h*scale)),Image.Resampling.LANCZOS)
    return result.filter(ImageFilter.UnsharpMask(radius=1.2,percent=115,threshold=3)).convert("RGB")

def quality(text,dictionary=None):
    tokens=re.findall(r"[^\W\d_]+",text.casefold(),re.UNICODE)
    if not tokens:return -2
    if dictionary is None:return min(6,len(tokens))+sum(c.isalpha() for c in text)/max(1,len(text))
    dictionary.load()
    words=dictionary.words
    good=sum(any(word in words.get(lang,{}) for lang in ("en","pl")) for word in tokens)
    mixed=sum(any(c.isdigit() for c in token) and any(c.isalpha() for c in token) and not token.isupper() for token in text.split())
    return 4*good/max(1,len(tokens))+min(3,len(tokens)*.35)-2*sum(c=="�" for c in text)-1.5*mixed

def _mapped(result,read_size,original):
    if (int(result["width"]),int(result["height"]))!=read_size:
        raise RuntimeError("Niezgodny rozmiar OCR.")
    sx=original[0]/read_size[0];sy=original[1]/read_size[1]
    return [Line(line.text,(max(0,math.floor(line.box[0]*sx)),max(0,math.floor(line.box[1]*sy)),
                   min(original[0],math.ceil(line.box[2]*sx)),min(original[1],math.ceil(line.box[3]*sy))))
            for line in normalize_lines(result["lines"],read_size)]

def merge_ocr(first,extra,dictionary=None):
    """Keep good original readings; accept stronger alternatives only for the same spatial line."""
    result=list(first)
    for candidate in extra:
        hits=[i for i,line in enumerate(result) if overlap(line.box,candidate.box)>.65]
        q=quality(candidate.text,dictionary)
        if len(hits)==1:
            i=hits[0];old=result[i]
            numbers=re.findall(r"(?<![\w])\d+(?:[.,]\d+)*(?![\w])",old.text)
            replacement_numbers=re.findall(r"(?<![\w])\d+(?:[.,]\d+)*(?![\w])",candidate.text)
            if (not numbers or numbers==replacement_numbers) and q>quality(old.text,dictionary)+.8:result[i]=candidate
        elif not hits and (not first or q>=3):
            result.append(candidate)
    return sorted(result,key=lambda line:(line.box[1],line.box[0]))

@dataclass(frozen=True)
class OCRSettings:
    enhance:bool=False
    auto:bool=False
    tags:tuple=()
    dictionary:object=None
    def wrap(self,engine):
        return SmartOCR(engine,self) if self.enhance or self.auto else engine

class SmartOCR:
    """First run the same Windows OCR; at most two bounded optional rescans."""
    def __init__(self,engine,settings):
        self.engine=engine;self.settings=settings;self.preferred=None
    @property
    def language(self):return self.engine.language
    @language.setter
    def language(self,value):self.engine.language=value
    def recognize(self,image):
        requested=self.engine.language
        primary=self.preferred if self.settings.auto and base_lang(requested)=="auto" and self.preferred else requested
        try:
            self.engine.language=primary
            original=self.engine.recognize(image)
        finally:self.engine.language=requested
        lines=_mapped(original,image.size,image.size)
        if self.settings.auto and base_lang(primary) in ("en","pl","auto") and self.settings.tags:
            text=" ".join(line.text for line in lines)
            detected=detect_language(text,self.settings.dictionary)
            # If primary reading already clearly matches its model, skip alternate OCR.
            alternatives=[tag for tag in self.settings.tags if base_lang(tag)!=base_lang(primary)]
            mixed=any(detect_language(line.text,self.settings.dictionary) not in (None,detected) for line in lines[:80])
            if alternatives and (not detected or (base_lang(primary)!="auto" and detected!=base_lang(primary)) or mixed or not lines):
                other=next((tag for tag in alternatives if base_lang(tag)==detected),alternatives[0])
                try:
                    self.engine.language=other
                    second=_mapped(self.engine.recognize(image),image.size,image.size)
                    lines=merge_ocr(lines,second,self.settings.dictionary)
                except InterruptedError:raise
                except Exception:pass # Alternate OCR is optional; retain primary reading.
                finally:self.engine.language=requested
            actual=detect_language(" ".join(line.text for line in lines),self.settings.dictionary)
            self.preferred=next((tag for tag in self.settings.tags if base_lang(tag)==actual),None)
        if self.settings.enhance and (not lines or any(line.box[3]-line.box[1]<=22 or quality(line.text,self.settings.dictionary)<2.5 for line in lines[:80])):
            try:
                # No second pass at extreme resolutions; protect CPU/memory and old behavior.
                if image.width*image.height<=8_000_000:
                    improved=enhanced_image(image)
                    self.engine.language=self.preferred or primary if self.settings.auto else primary
                    better=_mapped(self.engine.recognize(improved),improved.size,image.size)
                    lines=merge_ocr(lines,better,self.settings.dictionary)
            except InterruptedError:raise
            except Exception:pass
            finally:self.engine.language=requested
        return {"width":image.width,"height":image.height,"lines":[{"text":line.text,"box":line.box} for line in lines]}
