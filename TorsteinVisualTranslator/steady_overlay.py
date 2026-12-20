"""Keep live translations stable through partial results and temporary OCR misses."""
from __future__ import annotations
from visual_core import Line,Row

def overlap(a,b):
    x,y,r,t=a;u,v,s,w=b
    area=max(0,min(r,s)-max(x,u))*max(0,min(t,w)-max(y,v))
    small=min(max(1,(r-x)*(t-y)),max(1,(s-u)*(w-v)))
    return area/small

def same_text(a,b):
    return " ".join(a.split()).casefold()==" ".join(b.split()).casefold()

def matches(a,b):
    return same_text(a.line.text,b.line.text) and overlap(a.line.box,b.line.box)>.55

def ready(row):
    return bool(row.translation.strip()) and not row.error and not same_text(row.line.text,row.translation)

def anchored(row,previous,stable=False):
    old=next((x for x in previous if matches(row,x)),None)
    if old and row.translation==old.translation:
        tol=max(2,min(10 if stable else 5,(old.line.box[3]-old.line.box[1])//(4 if stable else 8)))
        if max(abs(a-b) for a,b in zip(row.line.box,old.line.box))<=tol:
            return Row(Line(row.line.text,old.line.box,row.line.lines,row.line.direct),row.translation)
    return row

class SteadyRows:
    def __init__(self,persistent=False,stable=False,quick=False):
        self.persistent=persistent;self.stable=stable;self.quick=quick and not persistent;self.misses={}
        self.committed=[]
        self.held=[]
    @property
    def needs_followup(self):
        return bool(self.held)
    def prune(self,lines):
        if not self.quick:return False
        previous=self.committed
        self.committed=[row for row in previous if any(same_text(row.line.text,line.text) and overlap(row.line.box,line.box)>.55 for line in lines)]
        self.held=[];self.misses={}
        return self.committed!=previous
    def partial(self,rows):
        # A partial snapshot can be empty, or contain just the first completed line.
        # Keep everything previously visible until new translated lines can replace it.
        current=list(self.committed)
        for new in rows:
            if not ready(new):continue
            new=anchored(new,self.committed,self.stable)
            current=[old for old in current if overlap(new.line.box,old.line.box)<.55]
            current.append(new)
        return current
    def complete(self,rows):
        incoming=[anchored(row,self.committed,self.stable) for row in rows if ready(row)]
        keep=[];missing=[];new_misses={}
        for old in self.committed:
            if any(overlap(old.line.box,new.line.box)>=.55 for new in incoming):
                continue
            if self.persistent:keep.append(old);continue
            nearby=[row for row in rows if overlap(old.line.box,row.line.box)>=.55]
            # Do not keep old translations over a newly detected different text.
            if nearby:
                if any(matches(old,row) and row.error for row in nearby):
                    keep.append(old)
                continue
            # One complete scan may miss a character or line; remove it only on a second miss.
            count=self.misses.get(old,0)+1
            if not self.quick and count<(3 if self.stable else 2):
                keep.append(old);missing.append(old);new_misses[old]=count
        self.committed=incoming+keep
        self.held=missing;self.misses=new_misses
        return list(self.committed)
