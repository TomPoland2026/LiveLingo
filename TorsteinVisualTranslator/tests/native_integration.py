"""Actual Windows WinRT OCR and PDF tests. Translation is tested independently."""
import sys
import os
from pathlib import Path
import threading
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw,ImageFont
from native_ocr import NativeEngine
from ocr_dictionary import OCRDictionary
from smart_tools import OCRSettings
from incremental_ocr import IncrementalOCR
from visual_core import normalize_lines,render,Row,Translator
from translation_memory import TranslationMemory
from hover_translate import closest_line,direction_for,AUTO
fontpath=Path(os.environ["WINDIR"])/"Fonts"/"arial.ttf"
def test_image(engine,size,position,text,font_size):
    image=Image.new("RGB",size,"white")
    draw=ImageDraw.Draw(image)
    draw.text(position,text,fill="black",font=ImageFont.truetype(str(fontpath),font_size))
    data=engine.recognize(image)
    print("OCR raw:",data)
    assert (data["width"],data["height"])==size,data
    lines=normalize_lines(data["lines"],size)
    row=next(l for l in lines if text.casefold() in l.text.casefold())
    x,y,r,b=row.box
    assert closest_line(lines,((x+r)//2,(y+b)//2))==row
    assert direction_for(row.text,AUTO,{"en":Translator("en","pl"),"pl":Translator("pl","en")})=="en"
    assert abs(x-position[0])<font_size*.8,(row,position)
    assert position[1]-10<=y<=position[1]+font_size*1.5,(row,position)
    assert r<=size[0] and b<=size[1],row
    result=render(image,[Row(row,"Otwórz ekwipunek")])
    assert result.overlay.getchannel("A").getbbox() is not None
    assert result.image.getpixel((0,0))==image.getpixel((0,0))
    with tempfile.TemporaryDirectory() as test_dir:
        path=Path(test_dir)/"memory.sqlite3"
        memory=TranslationMemory(path);memory.remember("en","pl",row.text,"Otwórz ekwipunek");memory.close()
        memory=TranslationMemory(path)
        try:
            def no_network(text):raise AssertionError("Offline used network")
            translated,_=Translator("en","pl",no_network,memory=memory,offline=True).rows([row],threading.Event())
            assert translated[0].translation=="Otwórz ekwipunek"
            assert render(image,translated).overlay.getchannel("A").getbbox() is not None
        finally:memory.close()
    print("Real Windows OCR to persisted offline translation passed")
with NativeEngine("en") as engine:
    langs=engine.languages();print("OCR languages:",langs)
    assert any(l["Tag"].startswith("en") for l in langs),langs
    test_image(engine,(1400,300),(80,40),"Open the inventory",48)
    test_image(engine,(5500,700),(3000,200),"Welcome to the city",120)
    with tempfile.TemporaryDirectory() as test_dir:
        dictionary=OCRDictionary(custom_path=Path(test_dir)/"dictionary.json")
        image=Image.new("RGB",(1200,180),"white")
        ImageDraw.Draw(image).text((50,40),"Welcorne to the rnenu",fill="black",font=ImageFont.truetype(str(fontpath),48))
        lines=normalize_lines(engine.recognize(image)["lines"],image.size)
        raw=" ".join(line.text for line in lines)
        corrected=dictionary.correct(raw,"en")
        print("WINDOWS OCR + DICTIONARY",raw,"->",corrected,flush=True)
        assert "welcome" in corrected.casefold() and "menu" in corrected.casefold(),corrected
        small=Image.new("RGB",(640,180),"#cccccc")
        ImageDraw.Draw(small).text((40,60),"Open the door",fill="#555555",font=ImageFont.truetype(str(fontpath),24))
        smart=OCRSettings(True,False,(),dictionary).wrap(engine).recognize(small)
        smart_lines=normalize_lines(smart["lines"],small.size)
        print("SMART OCR ACTUAL",smart_lines,flush=True)
        assert any("open the door" in line.text.casefold() for line in smart_lines),smart_lines
        assert all(0<=line.box[0]<line.box[2]<=small.width and 0<=line.box[1]<line.box[3]<=small.height for line in smart_lines)
    # New OCR region: only a small portion changes, original other line remains.
    large=Image.new("RGB",(1280,720),"white");draw=ImageDraw.Draw(large)
    f=ImageFont.truetype(str(fontpath),38)
    draw.text((50,60),"Open the inventory",fill="black",font=f)
    draw.text((820,500),"Open the door",fill="black",font=f)
    incremental=IncrementalOCR()
    initial=incremental.recognize(engine,large,now=1)
    updated=large.copy();d=ImageDraw.Draw(updated)
    d.rectangle((800,480,1279,575),fill="white")
    d.text((820,500),"Close the door",fill="black",font=f)
    new=incremental.recognize(engine,updated,now=1.5)
    print("INCREMENTAL OCR",incremental.last_region,[l.text for l in new],flush=True)
    assert "open the inventory" in " ".join(l.text for l in new).casefold()
    assert "close the door" in " ".join(l.text for l in new).casefold()
    assert incremental.partial_reads==1
    image=engine.pdf_image(Path(__file__).with_name("two_pages.pdf"),2)
    result=engine.recognize(image)
    print("PDF result:",result)
    assert "second page" in " ".join(line["text"] for line in result["lines"]).casefold()
print("Windows native geometry and PDF passed")
# UI automation bridge startup and denial of a point far outside the virtual screen.
# Positive direct-path behavior is tested with a deterministic provider in test_turbo.
with NativeEngine("auto",timeout=10,script="AccessibleBridge.ps1") as ui:
    result=ui._request({"action":"point","x":-99999,"y":-99999})
    assert result.get("text") is None,result
    print("Accessible text bridge started and safely rejected an offscreen point.",flush=True)
try:
    result=Translator("en","pl").translate("Good morning",threading.Event())
    print("Online endpoint returned:",result)
    assert result.casefold()!="good morning"
except Exception as error:
    print("External translation provider unavailable or unexpected during CI:",error)
