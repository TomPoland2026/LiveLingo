"""Actual Windows native wheel + official model download and recognition."""
from pathlib import Path
import sys
import tempfile
import threading
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ocr_runtime as ocr

with tempfile.TemporaryDirectory() as temp:
    token = threading.Event()
    ocr.ensure("eng", token, print, temp)
    from PIL import Image, ImageDraw, ImageFont
    import tesserocr
    print(tesserocr.tesseract_version())
    img = Image.new("RGB",(1000,130),"white")
    font = ImageFont.truetype("arial.ttf",48)
    ImageDraw.Draw(img).text((28,32),"LiveLingo automatic subtitles",font=font,fill="black")
    assert ocr.ready("eng",temp)
    with ocr.OcrEngine("eng",temp) as engine:
        result = engine.recognize(img)
        print("OCR:",result)
        assert "automatic subtitles" in result.lower(),result
        assert "automatic subtitles" in engine.recognize(img).lower()
    ocr.ensure("pol",token,print,temp)
    img = Image.new("RGB",(1000,130),"white")
    ImageDraw.Draw(img).text((28,32),"Dzień dobry, Polska",font=font,fill="black")
    with ocr.OcrEngine("pol",temp) as engine:
        result=engine.recognize(img)
        print("OCR PL:",result)
        assert "dzień dobry" in result.lower(),result
    with patch.object(ocr.urllib.request,"urlopen",side_effect=AssertionError("Unnecessary re-download")):
        ocr.ensure("eng",token,print,temp)
    print("Native OCR and cached setup passed.")
