import threading
import time
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch,Mock
from PIL import Image,ImageDraw
from incremental_ocr import IncrementalOCR
from local_models import LocalModels
from visual_core import Translator,Line,Row,context_lines,render
from translation_memory import TranslationMemory
from fast_translate import LiveTranslations
from hover_translate import run_hover,HoverControl,EN_PL

class FakeEngine:
    def __init__(self):
        self.calls=[]
    def recognize(self,image):
        self.calls.append(image.size)
        # Detect colored marker pixels as synthetic OCR boxes; offsets are relative to crop.
        markers=[]
        for color,text in [((255,0,0),"Old"),((0,0,255),"New"),((0,255,0),"Unchanged")]:
            mask=Image.new("L",image.size)
            mask.putdata([255 if x==color else 0 for x in image.getdata()])
            box=mask.getbbox()
            if box:markers.append({"text":text,"box":box})
        return {"width":image.width,"height":image.height,"lines":markers}

class TurboTests(unittest.TestCase):
    def setUp(self):self.cancel=threading.Event()
    def test_batch_uses_one_native_request_and_memory(self):
        calls=[]
        with tempfile.TemporaryDirectory() as root:
            mem=TranslationMemory(Path(root)/"memory.sqlite")
            mem.remember("en","pl","Known","Znany")
            mem.edit("en","pl","Known","Poprawiony")
            try:
                def batch(xs,cancel):
                    calls.append(list(xs));return ["PL "+x for x in xs]
                tr=Translator("en","pl",lambda t:self.fail("network"),offline=True,memory=mem,local_batch_request=batch,profile="turbo")
                lines=[Line("Known",(0,0,30,20)),Line("First",(0,30,200,50)),Line("Second",(0,60,200,80))]
                rows,_=tr.rows(lines,self.cancel)
                self.assertEqual(calls,[["First","Second"]])
                self.assertEqual([r.translation for r in rows],["Poprawiony","PL First","PL Second"])
                self.assertEqual(mem.lookup_many("en","pl",["First","Second"]),{"First":"PL First","Second":"PL Second"})
            finally:mem.close()
    def test_safe_whitespace_alias_not_fuzzy(self):
        tr=Translator("en","pl",offline=True,local_batch_request=lambda xs,c:["T "+x for x in xs])
        tr.translate("Open door 1",self.cancel)
        self.assertEqual(tr.translate("Open  door 1",self.cancel),"T Open door 1")
        self.assertNotIn("Open door 2",tr.cached_many(["Open door 2"]))
        self.assertNotIn("Do not open door 1",tr.cached_many(["Do not open door 1"]))
    def test_batch_failure_no_network_no_overlay(self):
        def fail(xs,c):raise RuntimeError("model error")
        tr=Translator("en","pl",lambda t:self.fail("network"),offline=True,local_batch_request=fail)
        rows,_=tr.rows([Line("New",(2,2,100,30))],self.cancel)
        self.assertIn("model error",rows[0].error)
        self.assertIsNone(render(Image.new("RGB",(120,50)),rows).overlay.getchannel("A").getbbox())
    def test_batch_scheduler_and_newest_frame(self):
        calls=[];gate=threading.Event();started=threading.Event()
        def batch(xs,c):
            calls.append(list(xs));started.set()
            if "old" in xs:gate.wait(2)
            return ["T "+x for x in xs]
        tr=Translator("en","pl",offline=True,local_batch_request=batch)
        s=LiveTranslations(tr,self.cancel)
        try:
            s.set_lines([Line("old",(0,0,80,20)),Line("old 2",(0,30,80,50))]);s.poll()
            self.assertTrue(started.wait(1))
            s.set_lines([Line("new",(0,0,80,20)),Line("new 2",(0,30,80,50))])
            gate.set()
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                rows,pending=s.poll()
                if not pending:break
                time.sleep(.01)
            self.assertFalse(pending)
            self.assertEqual([r.translation for r in rows],["T new","T new 2"])
            self.assertEqual(calls,[["old","old 2"],["new","new 2"]])
        finally:gate.set();s.close()
    def test_context_and_known_lines(self):
        a=Line("When you reach the",(10,10,170,30))
        b=Line("old castle, turn left.",(10,33,180,53))
        c=Line("Settings",(260,10,340,30))
        lines=context_lines([a,b,c],{})
        # Separate column remains separate. Consecutive single-column input joins.
        self.assertEqual(len(lines),3)
        grouped=context_lines([a,b],{})
        self.assertEqual(len(grouped),1)
        self.assertEqual(grouped[0].lines,2)
        self.assertEqual(grouped[0].text,"When you reach the old castle, turn left.")
        self.assertEqual(context_lines([a,b],{a.text:"saved"}),[a,b])
        result=render(Image.new("RGB",(300,100),"white"),[Row(grouped[0],"Gdy dotrzesz do starego zamku, skręć w lewo.")])
        self.assertIsNotNone(result.overlay.getchannel("A").getbbox())
    def test_partial_ocr_and_static_reuse(self):
        engine=FakeEngine();ocr=IncrementalOCR(full_interval=3)
        img=Image.new("RGB",(440,300),"white");draw=ImageDraw.Draw(img)
        draw.rectangle((30,30,75,46),fill="lime");draw.rectangle((300,220,340,235),fill="red")
        initial=ocr.recognize(engine,img,now=1)
        updated=img.copy();ImageDraw.Draw(updated).rectangle((300,220,340,235),fill="blue")
        lines=ocr.recognize(engine,updated,now=1.5)
        self.assertEqual({line.text for line in lines},{"New","Unchanged"})
        self.assertLess(engine.calls[-1][0]*engine.calls[-1][1],440*300*.5)
        self.assertEqual(ocr.partial_reads,1)
        self.assertEqual(ocr.recognize(engine,updated,now=2),lines)
        self.assertEqual(len(engine.calls),2)
        self.assertEqual(ocr.recognize(engine,updated,force=True,now=2.2),lines)
        self.assertEqual(engine.calls[-1],(440,300))
    def test_large_change_ocr_full(self):
        e=FakeEngine();ocr=IncrementalOCR()
        ocr.recognize(e,Image.new("RGB",(160,120),"red"),now=1)
        ocr.recognize(e,Image.new("RGB",(160,120),"blue"),now=1.5)
        self.assertEqual(e.calls,[(160,120),(160,120)])
    def test_cuda_failure_retries_local_cpu(self):
        model=LocalModels()
        with patch.object(model,"_infer",side_effect=[RuntimeError("CUDA missing"),{0:"Otwórz drzwi."}]) as infer:
            result=model.translate_many("en","pl",["Open the door."],self.cancel,device="auto")
            self.assertEqual(result,["Otwórz drzwi."])
            self.assertTrue(model.cuda_failed)
            self.assertEqual([call.args[-1] for call in infer.call_args_list],["cuda","cpu"])
    def test_turbo_profile_native_batch(self):
        model=LocalModels()
        engine=Mock()
        engine.translate_batch.side_effect=lambda items,**kw:[Mock(hypotheses=[tokens]) for tokens in items]
        tokenizer=Mock();tokenizer.encode.side_effect=lambda text:text.split();tokenizer.decode.side_effect=lambda tokens:" ".join(tokens)
        with patch.object(model,"_engine",return_value=(engine,tokenizer)):
            self.assertEqual(model.translate_many("en","pl",["one line","two lines","three lines"],self.cancel,profile="turbo"),["one line","two lines","three lines"])
            self.assertEqual(engine.translate_batch.call_count,1)
            self.assertEqual(engine.translate_batch.call_args.kwargs["beam_size"],1)
            model.translate_many("en","pl",["two lines"],self.cancel,profile="accurate")
            self.assertEqual(engine.translate_batch.call_args.kwargs["beam_size"],4)
    def test_direct_hover_skips_capture_and_ocr(self):
        ctrl=HoverControl();ctrl.update((300,200));results=[]
        class Reader:
            def __init__(self,c):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def text_at(self,point):return "Open the window"
        class Engine:
            def __init__(self,*args):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def recognize(self,img):raise AssertionError("OCR should be skipped")
        def capture(rect):raise AssertionError("capture should be skipped")
        tr=Translator("en","pl",offline=True,local_batch_request=lambda xs,c:["Otwórz okno"])
        worker=threading.Thread(target=run_hover,args=(self.cancel,ctrl,EN_PL,{"en":"en-US"},{"en":tr},lambda rev,res:results.append(res)),
              kwargs={"dwell":.01,"capture":capture,"monitor":lambda p:(0,0,900,700),"engine_factory":Engine,"direct":True,"reader_factory":Reader},daemon=True)
        worker.start()
        try:
            deadline=time.monotonic()+2
            while not results and time.monotonic()<deadline:time.sleep(.02)
            self.assertEqual(results[0].translated,"Otwórz okno")
        finally:self.cancel.set();worker.join(2)
if __name__=="__main__":unittest.main()
