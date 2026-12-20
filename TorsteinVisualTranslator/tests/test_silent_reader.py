import threading
import time
import unittest
from unittest.mock import patch
from PIL import Image
from silent_reader import direct_lines,merge_readings,fresh_reading
from visual_core import Line,Translator
from fast_window import run_window
from fast_capture import WindowTarget

class SilentReaderTests(unittest.TestCase):
    def test_limit_to_current_window_and_clean_labels(self):
        rect=(-100,20,400,300)
        good={"text":"Open the door","box":[-80,40,120,65]}
        items=[good,good,{"text":"Outside","box":[-120,40,20,60]},
               {"text":"Huge","box":[0,25,200,200]},{"text":"123","box":[0,30,30,50]},
               {"text":"multi\nline","box":[0,30,30,50]},{"text":"bad","box":[0,1,float("nan"),3]},
               {"text":"bad","box":[0,0]}]
        self.assertEqual(direct_lines(items,rect),[Line("Open the door",(20,20,220,45),direct=True)])
    def test_merge_and_skip_dictionary_for_exact_text(self):
        ocr=[Line("Open the door",(15,15,155,40)),Line("Graphic only",(30,85,200,110))]
        direct=[Line("Open the door",(10,10,160,50),direct=True),Line("Welcorne",(210,10,300,35),direct=True)]
        merged=merge_readings(ocr,direct,True)
        matched=next(x for x in merged if x.text=="Open the door")
        self.assertEqual(matched.box,ocr[0].box);self.assertTrue(matched.direct)
        self.assertIn(ocr[1],merged)
        tr=Translator("en","pl",ocr_corrector=lambda s:"CHANGED")
        self.assertEqual([x.text for x in tr.prepare_lines(merged)],["Welcorne","Open the door","CHANGED"])
        newer=Line("Close the door",direct[0].box,direct=True)
        self.assertEqual(merge_readings(ocr,[newer],True)[0],newer)
        self.assertEqual(merge_readings(ocr,[newer],False),ocr)
    def test_stale_and_wrong_window_readings_ignored(self):
        line=Line("Hello",(0,0,50,20),direct=True)
        snap=(2.,(0,0,100,100),[line])
        self.assertEqual(fresh_reading(snap,(0,0,100,100),2.1),([line],2.))
        self.assertEqual(fresh_reading(snap,(0,0,100,100),3.),([],0))
        self.assertEqual(fresh_reading(snap,(1,0,101,100),2.1),([],0))
    def run_pipeline(self,mode,provider):
        cancel=threading.Event();first={};errors=[];calls=[];img=Image.new("RGB",(300,160),"white")
        class Stream:
            def __init__(self,*args,**kwargs):pass
            def start(self):pass
            def close(self):pass
            def get(self):return 1,img
        class Engine:
            def __init__(self,*args):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def recognize(self,image):
                # Simulate expensive OCR to verify early direct results actually bypass it.
                time.sleep(.48)
                return {"width":image.width,"height":image.height,"lines":[{"text":"Open the door","box":[10,10,160,40]},{"text":"Graphic only","box":[10,80,170,110]}]}
        class Reader:
            def __init__(self,*args):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read_window(self,*args):
                if provider=="error":raise RuntimeError("Unavailable")
                if provider=="none":return []
                return [Line("Open the door",(10,10,160,40),direct=True)]
        def batch(keys,token):
            calls.extend(keys)
            return ["Otwórz drzwi" if k=="Open the door" else "Tylko grafika" for k in keys]
        tr=Translator("en","pl",offline=True,local_batch_request=batch)
        started=time.monotonic()
        def publish(image,result,pending):
            for row in result.rows:
                if row.translation:first.setdefault(row.line.text,time.monotonic()-started)
            if "Graphic only" in first and "Open the door" in first:cancel.set()
        def runner():
            try:run_window(cancel,WindowTarget(1,2,"Test"),"en","pl","en","auto",publish,lambda msg:None,translator=tr,period=.1,silent=mode)
            except Exception as e:errors.append(str(e))
        with patch("fast_window.WgcStream",Stream),patch("fast_window.NativeEngine",Engine),patch("fast_window.SilentReader",Reader),patch("fast_window.target_exists",return_value=True),patch("fast_window.target_active",return_value=True),patch("fast_window.bounds_candidates",return_value=[(0,0,300,160)]):
            worker=threading.Thread(target=runner,daemon=True);worker.start();worker.join(3);cancel.set();worker.join(2)
        self.assertFalse(errors,errors);self.assertEqual(set(first),{"Open the door","Graphic only"})
        self.assertEqual(calls.count("Open the door"),1,calls)
        return first
    def test_direct_is_early_and_ocr_keeps_graphics(self):
        baseline=self.run_pipeline(False,"none")
        fast=self.run_pipeline(True,"text")
        print("SYNTHETIC text-first latency seconds:",baseline,fast,flush=True)
        self.assertLess(fast["Open the door"],baseline["Open the door"]-.20)
        self.assertGreaterEqual(fast["Graphic only"],.45)
    def test_fallback_if_provider_empty_or_fails(self):
        for provider in ("none","error"):
            actual=self.run_pipeline(True,provider)
            self.assertGreaterEqual(actual["Open the door"],.45)
if __name__=="__main__":unittest.main()
