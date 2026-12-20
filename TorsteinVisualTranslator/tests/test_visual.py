import threading
import unittest
from PIL import Image,ImageChops
from visual_core import normalize_lines,render,Row,Line,Translator,sample_color,draw_fitted,padded_box,text_color
class VisualTests(unittest.TestCase):
    def setUp(self):
        self.img=Image.new("RGB",(500,180),(40,65,90))
        self.line=Line("Open the inventory",(50,40,300,90))
    def test_bounds(self):
        raw=[{"text":" Hi ","box":[-3,2,520,185]}, {"text":"none","box":[0,0,0,0]}, {"text":"bad","box":[float("inf"),2,3,4]}]
        self.assertEqual(normalize_lines(raw,self.img.size),[Line("Hi",(0,2,500,180))])
    def test_render(self):
        row=Row(self.line,"Otwórz ekwipunek")
        result=render(self.img,[row])
        x,y,r,b=padded_box(self.line.box,self.img.size)
        self.assertEqual(result.overlay.getchannel("A").getbbox(),(x,y,r,b))
        self.assertEqual(result.image.crop((0,0,500,30)).tobytes(),self.img.crop((0,0,500,30)).tobytes())
        self.assertEqual(result.image.getpixel((x,y)),(40,65,90))
        self.assertIsNotNone(ImageChops.difference(result.image,self.img).getbbox())
        self.assertIsNone(ImageChops.difference(self.img,Image.new("RGB",self.img.size,(40,65,90))).getbbox())
    def test_failure_retains_original(self):
        for row in [Row(self.line,"","network error"),Row(self.line,self.line.text),Row(self.line,"")]:
            result=render(self.img,[row])
            self.assertIsNone(result.overlay.getchannel("A").getbbox())
            self.assertEqual(result.image.tobytes(),self.img.tobytes())
    def test_long_text_and_color(self):
        tile=draw_fitted("Zażółć gęślą jaźń "*15,90,25,(255,255,255))
        self.assertEqual(tile.size,(90,25))
        self.assertIsNotNone(tile.getchannel("A").getbbox())
        self.assertEqual(text_color((255,255,255)),(0,0,0))
        self.assertEqual(text_color((0,0,0)),(255,255,255))
    def test_translation_cache_and_limit(self):
        calls=[]
        def local(t):calls.append(t);return "PL "+t
        tr=Translator("en","pl",local);cancel=threading.Event()
        a=self.line
        lines=[a,a,Line("Hello",(1,1,100,30))]
        rows,skipped=tr.rows(lines,cancel,2)
        self.assertEqual(skipped,1);self.assertEqual(len(rows),2)
        self.assertEqual(len(calls),1)
        self.assertEqual(tr.translate(a.text,cancel),"PL "+a.text);self.assertEqual(len(calls),1)
        cancel.set()
        with self.assertRaises(InterruptedError):tr.rows(lines,cancel)
    def test_provider_failure(self):
        def bad(t):raise RuntimeError("offline")
        rows,n=Translator("en","pl",bad).rows([self.line],threading.Event())
        self.assertEqual(rows[0].error,"offline")
        self.assertEqual(n,0)
if __name__=="__main__":unittest.main()
