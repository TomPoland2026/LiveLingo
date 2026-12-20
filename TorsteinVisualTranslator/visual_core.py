"""Spatial OCR rendering and line translation. No capture, GUI or network at import."""
from __future__ import annotations
from dataclasses import dataclass
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
import math
import os
from pathlib import Path
import statistics
import threading
import time
import urllib.parse
import urllib.request
import unicodedata
import re
from PIL import Image,ImageDraw,ImageFont,ImageOps

LANGUAGES={"en":"Angielski","pl":"Polski","es":"Hiszpański","de":"Niemiecki","fr":"Francuski","it":"Włoski","pt":"Portugalski","uk":"Ukraiński","ru":"Rosyjski","cs":"Czeski","sk":"Słowacki","nl":"Niderlandzki","sv":"Szwedzki","da":"Duński","no":"Norweski","fi":"Fiński","tr":"Turecki","ja":"Japoński","zh-CN":"Chiński","ko":"Koreański","ar":"Arabski"}
FONT_NAMES=("segoeui.ttf","arial.ttf","DejaVuSans.ttf")
FONT_PATHS=tuple(str(Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"/n) for n in FONT_NAMES)+("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",)+FONT_NAMES
@dataclass(frozen=True)
class Line:
    text:str
    box:tuple[int,int,int,int]
    lines:int=1
    direct:bool=False  # exact accessibility text, not an OCR spelling guess
@dataclass(frozen=True)
class Row:
    line:Line
    translation:str
    error:str=""
@dataclass
class Rendered:
    image:Image.Image
    overlay:Image.Image
    rows:list[Row]
    skipped:int=0
    visible_rows:list[Row]|None=None

def normalize_lines(raw,size):
    """Clip OCR boxes to original image pixel space and reject malformed detections."""
    w,h=size;out=[]
    for item in raw:
        try:
            text=str(item["text"]).strip();coords=tuple(math.floor(float(x)) if i<2 else math.ceil(float(x)) for i,x in enumerate(item["box"]))
            if len(coords)!=4 or not text:continue
            l,t,r,b=coords
            l=max(0,min(w,l));r=max(0,min(w,r));t=max(0,min(h,t));b=max(0,min(h,b))
            if r-l>=2 and b-t>=2:out.append(Line(text,(l,t,r,b)))
        except (ValueError,TypeError,KeyError,OverflowError):continue
    return out

def font(size):
    for path in FONT_PATHS:
        try:return ImageFont.truetype(path,max(1,int(size)))
        except OSError:pass
    return ImageFont.load_default(size=max(1,int(size)))

def padded_box(box,size):
    x,y,r,b=box;w,h=size;pad=max(2,min(6,round((b-y)*.12)))
    return max(0,x-pad),max(0,y-pad),min(w,r+pad),min(h,b+pad)

def sample_color(img,box):
    """Sample pixels OUTSIDE the OCR box. This is a backdrop approximation, not inpainting."""
    x,y,r,b=box;w,h=img.size
    points=[]
    for d in (1,3,5):
        for xx in range(x,r,max(1,(r-x)//18)):
            if y-d>=0:points.append((xx,y-d))
            if b+d-1<h:points.append((xx,b+d-1))
        for yy in range(y,b,max(1,(b-y)//12)):
            if x-d>=0:points.append((x-d,yy))
            if r+d-1<w:points.append((r+d-1,yy))
    if not points:return (25,30,39)
    colors=[img.getpixel(p)[:3] for p in points]
    return tuple(int(statistics.median(c[i] for c in colors)) for i in range(3))

def text_color(bg):
    # WCAG relative luminance: choose black or white with higher contrast.
    s=[c/255 for c in bg];lin=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in s]
    y=.2126*lin[0]+.7152*lin[1]+.0722*lin[2]
    return (0,0,0) if (y+.05)/.05>=1.05/(y+.05) else (255,255,255)

def draw_fitted(text,w,h,color):
    """Render the whole translation inside the detected rectangle, without clipping."""
    text=" ".join(text.split())
    tile=Image.new("RGBA",(max(1,w),max(1,h)),(0,0,0,0))
    if not text or w<2 or h<2:return tile
    # Keep text on the original baseline. For long translations, reduce font size;
    # if the text is exceptionally long, scale a rendered line rather than clipping.
    probe=ImageDraw.Draw(Image.new("RGB",(1,1)))
    low,high,best=1,max(2,min(180,int(h*1.35))),None
    while low<=high:
        mid=(low+high)//2;f=font(mid);bb=probe.textbbox((0,0),text,font=f)
        tw=max(1,bb[2]-bb[0]);th=max(1,bb[3]-bb[1])
        if tw<=max(1,w-2) and th<=max(1,h-2):
            best=(f,bb);low=mid+1
        else:high=mid-1
    if best is None:
        f=font(max(8,min(32,h)));bb=probe.textbbox((0,0),text,font=f)
    else:f,bb=best
    tw=max(1,bb[2]-bb[0]);th=max(1,bb[3]-bb[1])
    raw=Image.new("RGBA",(tw+2,th+2),(0,0,0,0));ImageDraw.Draw(raw).text((1-bb[0],1-bb[1]),text,font=f,fill=(*color,255))
    if raw.width>w or raw.height>h:
        scale=min(w/raw.width,h/raw.height);raw=raw.resize((max(1,int(raw.width*scale)),max(1,int(raw.height*scale))),Image.Resampling.LANCZOS)
    tile.alpha_composite(raw,(max(0,(w-raw.width)//2),max(0,(h-raw.height)//2)))
    return tile

def draw_paragraph(text,w,h,color,lines):
    """Fit context-aware translations into the original multi-line block."""
    tile=Image.new("RGBA",(max(1,w),max(1,h)),(0,0,0,0))
    words=text.split()
    if not words:return tile
    draw=ImageDraw.Draw(tile)
    candidate=None
    for size in range(max(1,min(120,int(h/max(1,lines)*1.3))),0,-1):
        f=font(size);rows=[];line=""
        for word in words:
            attempt=(line+" "+word).strip()
            if line and draw.textlength(attempt,font=f)>w-2:
                rows.append(line);line=word
            else:line=attempt
        if line:rows.append(line)
        paragraph="\n".join(rows)
        bb=draw.multiline_textbbox((0,0),paragraph,font=f,spacing=max(1,size//7),align="left")
        if bb[2]-bb[0]<=w-2 and bb[3]-bb[1]<=h-2:
            candidate=(paragraph,f,bb,max(1,size//7));break
    if candidate is None:return draw_fitted(text,w,h,color)
    paragraph,f,bb,spacing=candidate
    draw.multiline_text((max(0,(w-(bb[2]-bb[0]))//2-bb[0]),max(0,(h-(bb[3]-bb[1]))//2-bb[1])),paragraph,font=f,fill=(*color,255),spacing=spacing,align="left")
    return tile

def context_lines(lines,cached,smart=False):
    """Join only likely continuations in one column, never join known corrected lines."""
    result=[];group=[]
    def finish():
        if not group:return
        if len(group)==1:result.append(group[0])
        else:
            result.append(Line(" ".join(line.text for line in group),
                (min(line.box[0] for line in group),min(line.box[1] for line in group),
                 max(line.box[2] for line in group),max(line.box[3] for line in group)),sum(line.lines for line in group)))
        group.clear()
    ordered=sorted(lines,key=lambda line:(line.box[1],line.box[0]))
    for line in ordered:
        if line.text.strip() in cached:
            finish();result.append(line);continue
        if group:
            prev=group[-1];a,b,c,d=prev.box;x,y,r,z=line.box
            h=d-b;other=z-y
            # Consecutive lines must be vertically close, similar height, same column,
            # and the preceding line must look like an unfinished sentence.
            join=(len(group)<4 and len(" ".join(l.text for l in group))+len(line.text)<400
                  and len(prev.text.split())>=(2 if smart else 3) and len(line.text.split())>=2
                  and (not smart or (len(prev.text.split())+len(line.text.split())>=5 and not prev.text.isupper()))
                  and not prev.text.strip().rstrip(chr(34)+chr(39)+")]").endswith((".","!","?",";",":","…"))
                  and -2<=y-d<=max(8,int(h*.85)) and (abs(a-x)<=max(14,int(h*1.1)) or (smart and abs((a+c)-(x+r))<=max(20,h*2)))
                  and .7<=other/max(1,h)<=1.4 and not re.match(r"^[-•*]|^\d+[.)]",line.text))
            # Do not obscure an unrelated line inside the proposed rectangle.
            if join:
                box=(min(g.box[0] for g in group+[line]),group[0].box[1],max(g.box[2] for g in group+[line]),z)
                members=set(group+[line])
                join=not any(o not in members and min(box[2],o.box[2])>max(box[0],o.box[0]) and min(box[3],o.box[3])>max(box[1],o.box[1]) for o in ordered)
            if not join:finish()
        group.append(line)
    finish()
    return result

def render(source,rows,style="auto",skipped=0,tile_cache=None):
    """Transparent overlay touches only OCR boxes; original pixels elsewhere are unchanged."""
    img=source.convert("RGB");overlay=Image.new("RGBA",img.size,(0,0,0,0))
    for row in rows:
        result=row.translation.strip()
        if row.error or not result or result.casefold()==row.line.text.strip().casefold():continue
        box=padded_box(row.line.box,img.size);x,y,r,b=box;w=r-x;h=b-y
        cache_key=(box,result,style,row.line.lines)
        tile=tile_cache.get(cache_key) if tile_cache is not None else None
        if tile is None:
            bg=(22,27,35) if style=="dark" else (248,248,248) if style=="light" else sample_color(img,box)
            # Exact chroma key would cut a hole in a live window; avoid it.
            if bg==(255,0,255):bg=(254,0,255)
            tile=Image.new("RGBA",(w,h),(*bg,255));tile.alpha_composite(draw_paragraph(result,w,h,text_color(bg),row.line.lines) if row.line.lines>1 else draw_fitted(result,w,h,text_color(bg)))
            if tile_cache is not None:
                # Bound memory even for very large regions.
                if len(tile_cache)>=160:tile_cache.clear()
                if w*h<=500_000:tile_cache[cache_key]=tile
        overlay.alpha_composite(tile,(x,y))
    combined=Image.alpha_composite(img.convert("RGBA"),overlay).convert("RGB")
    return Rendered(combined,overlay,list(rows),skipped,list(rows))

def load_image(path):
    with Image.open(path) as open_image:
        if open_image.width*open_image.height>36_000_000:raise ValueError("Obraz przekracza 36 megapikseli. Zmniejsz go przed wczytaniem.")
        return ImageOps.exif_transpose(open_image).convert("RGB")

class Translator:
    """One bounded worker pool and in-memory translation cache, only sends text."""
    def __init__(self,source,target,request=None,*,memory=None,offline=False,save=True,on_memory_error=None,local_request=None,local_batch_request=None,profile="balanced",ocr_corrector=None,context=False,glossary=False,language_detector=None,fallback_request=None):
        self.source=source;self.target=target;self.request=request or self._online
        self.cache=OrderedDict();self.lock=threading.Lock()
        self.memory=memory;self.offline=offline;self.save=save;self.on_memory_error=on_memory_error
        self.memory_failed=False
        self.fallback_request=fallback_request if not offline else None
        self.online_retry_at=0.0
        self.local_request=local_request;self.local_batch_request=local_batch_request if offline else None
        self.cache_only=offline and local_request is None and local_batch_request is None
        self.ocr_corrector=ocr_corrector
        self.profile=profile;self.batch_size={"turbo":12,"balanced":8,"accurate":6,"ultra":16,"gaming":10,"smart":6,"offline":8}.get(profile,8)
        self.context=context;self.glossary=glossary;self.language_detector=language_detector
        self.context_index=None;self.context_lock=threading.Lock()
    def _memory_error(self,error):
        with self.lock:
            first=not self.memory_failed
            self.memory_failed=True
        if first and self.on_memory_error:self.on_memory_error(str(error))
    def _cache_value(self,key,value):
        self.cache[key]=value;self.cache.move_to_end(key)
        if len(self.cache)>1500:self.cache.popitem(last=False)
    def _context_hits(self,keys):
        from smart_tools import canonical_phrase
        with self.context_lock:
            if self.context_index is None:
                try:self.context_index=self.memory.context_snapshot(self.source,self.target) if self.memory else {}
                except Exception as error:
                    self.context_index={};self._memory_error(error)
            return {key:self.context_index[canonical_phrase(key)] for key in keys
                    if self.context_index.get(canonical_phrase(key)) is not None}
    def _remember_context(self,values):
        if not self.context:return
        from smart_tools import canonical_phrase
        with self.context_lock:
            if self.context_index is None:return
            for key,value in values.items():
                canonical=canonical_phrase(key)
                if canonical not in self.context_index:self.context_index[canonical]=value
                elif self.context_index[canonical]!=value:self.context_index[canonical]=None
    def cached_many(self,texts):
        keys=list(dict.fromkeys(t.strip() for t in texts));found={}
        with self.lock:
            for key in keys:
                if key in self.cache:
                    found[key]=self.cache[key];self.cache.move_to_end(key)
        missing=[key for key in keys if key not in found]
        if self.memory and missing:
            try:stored=self.memory.lookup_many(self.source,self.target,missing)
            except Exception as e:self._memory_error(e)
            else:
                found.update(stored)
                with self.lock:
                    for key,value in stored.items():self._cache_value(key,value)
        # Reuse only whitespace/Unicode-canonical variants for local models.
        # Never fuzzy-match a changed word, negation, punctuation or number.
        if self.offline and self.local_batch_request and not self.context:
            aliases={key:unicodedata.normalize("NFC"," ".join(key.split())) for key in keys if key not in found}
            aliases={key:value for key,value in aliases.items() if key!=value}
            alias_hits={}
            if aliases:
                with self.lock:
                    alias_hits={value:self.cache[value] for value in aliases.values() if value in self.cache}
                if self.memory:
                    try:alias_hits.update(self.memory.lookup_many(self.source,self.target,list(aliases.values())))
                    except Exception as e:self._memory_error(e)
                found.update({key:alias_hits[value] for key,value in aliases.items() if value in alias_hits})
        if self.context and any(key not in found for key in keys):
            found.update(self._context_hits([key for key in keys if key not in found]))
        if self.glossary:
            from gaming_glossary import lookup
            terms={}
            for key in keys:
                if key not in found:
                    value=lookup(key,self.source,self.target,self.language_detector)
                    if value is not None:terms[key]=value
            if terms and self.memory and self.save:
                try:terms=self.memory.remember_many(self.source,self.target,terms)
                except Exception as error:self._memory_error(error)
            found.update(terms)
            self._remember_context(terms)
        if self.source==self.target:
            found.update((key,key) for key in keys if key not in found)
        return found
    def _online(self,text):
        if self.source==self.target:return text
        pieces=[];start=0
        while start<len(text):
            end=min(len(text),start+1000)
            if end<len(text):
                cut=text.rfind(" ",start,end)
                if cut>start+200:end=cut+1
            q=text[start:end]
            params=urllib.parse.urlencode({"client":"gtx","sl":self.source,"tl":self.target,"dt":"t","q":q})
            req=urllib.request.Request("https://translate.googleapis.com/translate_a/single?"+params,headers={"User-Agent":"TorsteinVisualTranslator/1.0"})
            with urllib.request.urlopen(req,timeout=3 if self.fallback_request else 12) as response:
                raw=response.read(256001)
            if len(raw)>256000:raise ValueError("Za duża odpowiedź.")
            data=json.loads(raw);part="".join(segment[0] or "" for segment in data[0] if isinstance(segment,list) and segment)
            if not part.strip():raise ValueError("Brak tłumaczenia.")
            pieces.append(part);start=end
        return " ".join(pieces)
    def translate(self,text,cancel):
        if cancel.is_set():raise InterruptedError("Anulowano.")
        key=text.strip()
        cached=self.cached_many([key])
        if key in cached:return cached[key]
        if self.cache_only:raise RuntimeError("Brak tłumaczenia w pamięci lub modelu (tryb offline).")
        if self.local_batch_request:
            value,error=self.translate_many([key],cancel)[key]
            if error:raise RuntimeError(error)
            return value
        if self.offline:
            result=str(self.local_request(key,cancel)).strip()
        elif self.fallback_request:
            with self.lock:retry_at=self.online_retry_at
            try:
                if time.monotonic()<retry_at:raise RuntimeError("Online chwilowo niedostępne.")
                result=str(self.request(key) or "").strip()
                if not result:raise ValueError("Pusta odpowiedź online.")
            except InterruptedError:raise
            except Exception:
                if cancel.is_set():raise InterruptedError("Anulowano.")
                with self.lock:
                    if time.monotonic()>=self.online_retry_at:self.online_retry_at=time.monotonic()+25
                result=str(self.fallback_request(key,cancel) or "").strip()
        else:result=str(self.request(key)).strip()
        if not result:raise ValueError("Pusta odpowiedź.")
        if cancel.is_set():raise InterruptedError("Anulowano.")
        if self.memory and self.save:
            try:result=self.memory.remember(self.source,self.target,key,result,cancel)
            except Exception as e:self._memory_error(e)
        with self.lock:self._cache_value(key,result)
        self._remember_context({key:result})
        return result
    def correct_source(self,text):
        if not self.ocr_corrector or text.strip() in self.cached_many([text]):return text
        return self.ocr_corrector(text)
    def prepare_lines(self,lines):
        lines=list(lines)
        if self.ocr_corrector:
            known=self.cached_many([line.text for line in lines])
            lines=[Line(self.ocr_corrector(line.text),line.box,line.lines) if not line.direct and line.text.strip() not in known else line for line in lines]
        if (self.local_batch_request and self.profile=="accurate") or self.context:
            return context_lines(lines,self.cached_many([line.text for line in lines]),smart=self.context)
        return list(lines)
    def translate_many(self,texts,cancel):
        """Map original text to (translated,error), with memory priority and bounded batching."""
        if cancel.is_set():raise InterruptedError("Anulowano.")
        keys=list(dict.fromkeys(t.strip() for t in texts))
        cached=self.cached_many(keys);results={key:(value,"") for key,value in cached.items()}
        missing=[key for key in keys if key not in cached]
        if self.cache_only:
            results.update((key,("","Brak tłumaczenia w pamięci (tryb offline).")) for key in missing)
            return results
        if not self.local_batch_request:
            for key in missing:
                try:results[key]=(self.translate(key,cancel),"")
                except Exception as e:results[key]=("",str(e))
            return results
        for start in range(0,len(missing),self.batch_size):
            if cancel.is_set():raise InterruptedError("Anulowano.")
            chunk=missing[start:start+self.batch_size]
            try:
                output=self.local_batch_request(chunk,cancel)
                if len(output)!=len(chunk):raise RuntimeError("Niepełna odpowiedź lokalnego modelu.")
            except InterruptedError:raise
            except Exception as error:
                results.update((key,("",str(error))) for key in chunk);continue
            if cancel.is_set():raise InterruptedError("Anulowano.")
            valid={key:str(value).strip() for key,value in zip(chunk,output) if str(value).strip()}
            if self.memory and self.save and valid:
                try:valid=self.memory.remember_many(self.source,self.target,valid,cancel)
                except Exception as error:self._memory_error(error)
            with self.lock:
                for key,value in valid.items():self._cache_value(key,value)
            self._remember_context(valid)
            for key in chunk:results[key]=(valid[key],"") if key in valid else ("","Pusta odpowiedź modelu.")
        return results

    def rows(self,lines,cancel,limit=120,on_progress=None):
        """Return rows in OCR order, optionally reporting finished lines while others translate."""
        selected=self.prepare_lines(lines[:limit]);skipped=max(0,len(lines)-limit)
        unique=list(dict.fromkeys(l.text for l in selected));values={}
        def snapshot():
            return [Row(l,*values[l.text]) for l in selected if l.text in values]
        def one(text):
            try:return self.translate(text,cancel),""
            except Exception as e:return "",str(e)
        if cancel.is_set():raise InterruptedError("Anulowano.")
        # Resolve all local hits before occupying network workers.
        cached=self.cached_many(unique)
        for key in unique:
            if key.strip() in cached:values[key]=(cached[key.strip()],"")
        pending=[text for text in unique if text not in values]
        if self.cache_only:
            for key in pending:values[key]=("","Brak tłumaczenia w pamięci (tryb offline).")
            return snapshot(),skipped
        if pending and self.local_batch_request:
            if on_progress:on_progress(snapshot(),skipped)
            for start in range(0,len(pending),self.batch_size):
                chunk=pending[start:start+self.batch_size]
                translated=self.translate_many(chunk,cancel)
                for key in chunk:values[key]=translated[key.strip()]
                if on_progress and len(values)<len(unique):on_progress(snapshot(),skipped)
            return snapshot(),skipped
        if pending:
            if on_progress and not cancel.is_set():on_progress(snapshot(),skipped)
            last_progress=0.0
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures={executor.submit(one,text):text for text in pending}
                for future in as_completed(futures):
                    if cancel.is_set():
                        for f in futures:f.cancel()
                        break
                    values[futures[future]]=future.result()
                    now=time.monotonic()
                    if on_progress and len(values)<len(unique) and now-last_progress>=.15:
                        on_progress(snapshot(),skipped);last_progress=now
        if cancel.is_set():raise InterruptedError("Anulowano.")
        return snapshot(),skipped
