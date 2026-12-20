"""Actual Windows native bridge, including persistent requests and cancellation."""
from pathlib import Path
import sys
import threading
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from torstein_bridge import NativeEngine
from PIL import Image, ImageDraw, ImageFont
token=threading.Event()
img=Image.new("RGB",(1300,220),"white")
ImageDraw.Draw(img).text((30,40),"Torstein OCR automatic subtitles",font=ImageFont.truetype("arial.ttf",56),fill="black")
with NativeEngine("en",token) as engine:
    langs=engine.languages()
    print("Native OCR languages:",langs)
    assert any(x["Tag"].startswith("en") for x in langs),langs
    for _ in range(2):
        result=engine.recognize(img)
        print("Native OCR:",result)
        assert "automatic subtitles" in result.lower(),result
    token.set()
    try:engine.recognize(img)
    except InterruptedError:pass
    else:raise AssertionError("Cancellation not respected")
print("Torstein bridge passed")
