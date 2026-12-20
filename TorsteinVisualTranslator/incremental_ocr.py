"""Lossless change detection and conservative dirty-region OCR for live capture."""
from __future__ import annotations
from PIL import ImageChops
from visual_core import normalize_lines,Line
import time

def intersects(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])

def expand(box,pad,size):
    x,y,r,b=box;w,h=size
    return (max(0,x-pad),max(0,y-pad),min(w,r+pad),min(h,b+pad))

def union(a,b):
    return (min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3]))

class IncrementalOCR:
    def __init__(self,enabled=True,full_interval=3.0):
        self.enabled=enabled;self.image=None;self.lines=[];self.last_full=0
        self.full_interval=full_interval
        self.full_reads=0;self.partial_reads=0;self.reused=0;self.last_region=None
    def _read(self,engine,img):
        result=engine.recognize(img)
        if (int(result["width"]),int(result["height"]))!=img.size:
            raise RuntimeError("Silnik OCR zwrócił niezgodny rozmiar obrazu.")
        return normalize_lines(result["lines"],img.size)
    def recognize(self,engine,img,force=False,now=None):
        """Refresh only pixels that changed; full scan periodically or on uncertain crop."""
        now=time.monotonic() if now is None else now
        current=img if img.mode=="RGB" else img.convert("RGB")
        area=None
        if self.enabled and not force and self.image is not None and self.image.size==current.size:
            delta=ImageChops.difference(self.image,current).getbbox()
            if delta is None and now-self.last_full<self.full_interval:
                self.reused+=1;self.last_region=None;return list(self.lines)
            if delta and now-self.last_full<self.full_interval:
                # Pad for complete words and join any intersected original lines.
                area=expand(delta,48,current.size)
                while True:
                    extended=area
                    for line in self.lines:
                        if intersects(expand(line.box,10,current.size),area):extended=union(extended,expand(line.box,16,current.size))
                    if extended==area:break
                    area=extended
                if (area[2]-area[0])*(area[3]-area[1])>=current.width*current.height*.50:area=None
        if area:
            crop=current.crop(area);part=self._read(engine,crop)
            l,t,r,b=area
            # A text box touching an artificial crop edge may be incomplete.
            unsafe=any((l>0 and line.box[0]<8) or (t>0 and line.box[1]<8) or
                (r<current.width and crop.width-line.box[2]<8) or (b<current.height and crop.height-line.box[3]<8) for line in part)
            if not unsafe:
                fresh=[Line(line.text,(line.box[0]+l,line.box[1]+t,line.box[2]+l,line.box[3]+t),line.lines) for line in part]
                self.lines=sorted([line for line in self.lines if not intersects(line.box,area)]+fresh,key=lambda line:(line.box[1],line.box[0]))
                self.image=current.copy();self.partial_reads+=1;self.last_region=area
                return sorted(self.lines,key=lambda line:(line.box[1],line.box[0]))
        self.lines=sorted(self._read(engine,current),key=lambda line:(line.box[1],line.box[0]));self.image=current.copy()
        self.last_full=now;self.full_reads+=1;self.last_region=(0,0,*current.size)
        return list(self.lines)
