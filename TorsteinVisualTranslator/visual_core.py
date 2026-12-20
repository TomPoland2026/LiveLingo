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
from PIL import Image,ImageDraw,ImageFont,ImageOps

LANGUAGES={"en":"Angielski","pl":"Polski","es":"Hiszpański","de":"Niemiecki","fr":"Francuski","it":"Włoski","pt":"Portugalski","uk":"Ukraiński","ru":"Rosyjski","cs":"Czeski","sk":"Słowacki","nl":"Niderlandzki","sv":"Szwedzki","da":"Duński","no":"Norweski","fi":"Fiński","tr":"Turecki","ja":"Japoński","zh-CN":"Chiński","ko":"Koreański","ar":"Arabski"}
FONT_NAMES=("segoeui.ttf","arial.ttf","DejaVuSans.ttf")
FONT_PATHS=tuple(str(Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"/n) for n in FONT_NAMES)+("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",)+FONT_NAMES
@dataclass(frozen=True)
class Line:
    text:str
    box:tuple[int,int,int,int]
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

def render(source,rows,style="auto",skipped=0,tile_cache=None):
    """Transparent overlay touches only OCR boxes; original pixels elsewhere are unchanged."""
    img=source.convert("RGB");overlay=Image.new("RGBA",img.size,(0,0,0,0))
    for row in rows:
        result=row.translation.strip()
        if row.error or not result or result.casefold()==row.line.text.strip().casefold():continue
        box=padded_box(row.line.box,img.size);x,y,r,b=box;w=r-x;h=b-y
        cache_key=(box,result,style)
        tile=tile_cache.get(cache_key) if tile_cache is not None else None
        if tile is None:
            bg=(22,27,35) if style=="dark" else (248,248,248) if style=="light" else sample_color(img,box)
            # Exact chroma key would cut a hole in a live window; avoid it.
            if bg==(255,0,255):bg=(254,0,255)
            tile=Image.new("RGBA",(w,h),(*bg,255));tile.alpha_composite(draw_fitted(result,w,h,text_color(bg)))
            if tile_cache is not None:
                # Bound memory even for very large regions.
                if len(tile_cache)>=160:tile_cache.clear()
                if w*h<=500_000:tile_cache[cache_key]=tile
        overlay.alpha_composite(tile,(x,y))
    combined=Image.alpha_composite(img.convert("RGBA"),overlay).convert("RGB")
    return Rendered(combined,overlay,list(rows),skipped)

def load_image(path):
    with Image.open(path) as open_image:
        if open_image.width*open_image.height>36_000_000:raise ValueError("Obraz przekracza 36 megapikseli. Zmniejsz go przed wczytaniem.")
        return ImageOps.exif_transpose(open_image).convert("RGB")

class Translator:
    """One bounded worker pool and in-memory translation cache, only sends text."""
    def __init__(self,source,target,request=None,*,memory=None,offline=False,save=True,on_memory_error=None,local_request=None):
        self.source=source;self.target=target;self.request=request or self._online
        self.cache=OrderedDict();self.lock=threading.Lock()
        self.memory=memory;self.offline=offline;self.save=save;self.on_memory_error=on_memory_error
        self.memory_failed=False
        self.local_request=local_request;self.cache_only=offline and local_request is None
    def _memory_error(self,error):
        with self.lock:
            first=not self.memory_failed
            self.memory_failed=True
        if first and self.on_memory_error:self.on_memory_error(str(error))
    def _cache_value(self,key,value):
        self.cache[key]=value;self.cache.move_to_end(key)
        if len(self.cache)>1500:self.cache.popitem(last=False)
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
            with urllib.request.urlopen(req,timeout=12) as response:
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
        result=str(self.local_request(key,cancel) if self.offline else self.request(key)).strip()
        if not result:raise ValueError("Pusta odpowiedź.")
        if cancel.is_set():raise InterruptedError("Anulowano.")
        if self.memory and self.save:
            try:result=self.memory.remember(self.source,self.target,key,result,cancel)
            except Exception as e:self._memory_error(e)
        with self.lock:self._cache_value(key,result)
        return result
    def rows(self,lines,cancel,limit=120,on_progress=None):
        """Return rows in OCR order, optionally reporting finished lines while others translate."""
        selected=list(lines[:limit]);skipped=max(0,len(lines)-limit)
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
