"""Language routing and subtitle helpers; importable without speech model."""
from common import LANGUAGES
def route(detected,source,target,auto):
    """Return recognized and output languages. Automatic mode swaps the selected pair."""
    heard=detected if auto and detected else source
    if heard==target:return heard,source
    return heard,target

def srt_stamp(seconds):
    ms=max(0,round(float(seconds)*1000));h,rem=divmod(ms,3600000);m,rem=divmod(rem,60000);s,ms=divmod(rem,1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def make_srt(rows,both=False):
    lines=[]
    for i,r in enumerate(rows,1):
        start=max(0,float(r["start"]));end=max(start+.1,float(r["end"]))
        text=r["translated"] or r["original"]
        if both and r["translated"] and r["original"]!=r["translated"]:text=r["original"]+"\n"+r["translated"]
        lines.append(f"{i}\n{srt_stamp(start)} --> {srt_stamp(end)}\n{text.strip()}\n")
    return "\n".join(lines)
