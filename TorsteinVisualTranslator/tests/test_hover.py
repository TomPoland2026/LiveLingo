import threading
import time
import unittest
from PIL import Image
from visual_core import Line,Translator
from hover_translate import (AUTO,EN_PL,PL_EN,HoverControl,language_evidence,direction_for,
    closest_line,choose_ocr,capture_bounds,tooltip_bounds,run_hover)

class HoverTests(unittest.TestCase):
    def setUp(self):
        self.translators={src:Translator(src,dst,lambda t:t.upper()) for src,dst in [("en","pl"),("pl","en")]}
    def test_bidirectional_and_ambiguity(self):
        for text in ["Otwórz ekwipunek","Zapisz gre","Witaj w naszym mieście","Przejdz do ustawien","Dzien dobry","Kontynuuj","Zamknij okno"]:
            self.assertEqual(direction_for(text,AUTO,self.translators),"pl",text)
        for text in ["Open inventory","Save game","Welcome to the city","Continue","Press to exit","Download settings"]:
            self.assertEqual(direction_for(text,AUTO,self.translators),"en",text)
        self.assertEqual(direction_for("Witaj",EN_PL,self.translators),"en")
        self.assertEqual(direction_for("Hello",PL_EN,self.translators),"pl")
        self.translators["pl"].translate("Menu",threading.Event())
        self.assertEqual(direction_for("Menu",AUTO,self.translators),"pl")
    def test_nearest_line_and_reject_far_text(self):
        a=Line("Open inventory",(50,30,200,50));b=Line("Exit",(50,60,90,80))
        self.assertEqual(closest_line([a,b],(80,40)),a)
        self.assertEqual(closest_line([a,b],(70,65)),b)
        self.assertIsNone(closest_line([a,b],(300,170)))
        self.assertIsNone(closest_line([Line("123",(0,0,50,20))],(15,10)))
    def test_dual_model_prefers_polish_accents(self):
        pl=Line("Włącz dźwięk",(20,20,170,40));en=Line("Wtacz dzwiek",(20,20,170,40))
        self.assertEqual(choose_ocr([("en",en),("pl",pl)],(80,30)),pl)
    def test_geometry_multimonitor_and_popup_never_overlaps_crop(self):
        for monitor in [(-1920,0,0,1080),(0,0,1920,1080),(1200,-1080,3120,0)]:
            l,t,r,b=monitor
            for point in [(l+1,t+1),(r-1,b-1),((l+r)//2,(t+b)//2)]:
                crop=capture_bounds(point,monitor);cl,ct,cr,cb=crop
                self.assertTrue(l<=cl<cr<=r and t<=ct<cb<=b)
                self.assertTrue(cl<=point[0]<cr and ct<=point[1]<cb)
                rect=tooltip_bounds(crop,monitor,point,(350,120));self.assertIsNotNone(rect)
                x,y,rr,bb=rect
                self.assertTrue(l<=x<rr<=r and t<=y<bb<=b)
                self.assertTrue(rr<=cl or x>=cr or bb<=ct or y>=cb)
    def test_hover_revision_and_anti_jitter(self):
        ctrl=HoverControl();self.assertTrue(ctrl.update((100,100),now=1))
        rev=ctrl.snapshot()[0];self.assertFalse(ctrl.update((103,105),now=2))
        self.assertTrue(ctrl.current(rev));self.assertTrue(ctrl.update((120,100),now=3))
        self.assertFalse(ctrl.current(rev));self.assertTrue(ctrl.update(None))
    def test_worker_stale_response_is_not_displayed_and_new_hit_is_fast(self):
        token=threading.Event();ctrl=HoverControl();gate=threading.Event();started=threading.Event()
        results=[];errors=[]
        def slow(text):
            started.set();gate.wait(2);return "Stare"
        en=Translator("en","pl",slow)
        pl=Translator("pl","en",lambda t:"Hello")
        pl.translate("Cześć",threading.Event()) # exact cached result
        class Engine:
            def __init__(self,language,cancel):self.language=language
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def recognize(self,image):
                line="Welcome" if image.getpixel((0,0))[0]==10 else "Cześć"
                # Cursor is near the center of the test capture.
                return {"width":image.width,"height":image.height,"lines":[{"text":line,"box":[240,58,660,95]}]}
        def capture(rect):
            return Image.new("RGB",(rect[2]-rect[0],rect[3]-rect[1]),(10 if rect[0]<200 else 20,0,0))
        def task():
            try:run_hover(token,ctrl,AUTO,{"en":"en-US","pl":"pl-PL"},{"en":en,"pl":pl},
                 lambda rev,res:results.append((rev,res)),dwell=.01,period=.04,capture=capture,monitor=lambda p:(0,0,1200,800),engine_factory=Engine)
            except Exception as e:errors.append(str(e))
        ctrl.update((500,300));thread=threading.Thread(target=task,daemon=True);thread.start()
        try:
            self.assertTrue(started.wait(1.5))
            ctrl.update((800,300));rev=ctrl.snapshot()[0]
            deadline=time.monotonic()+1.5
            while not results and time.monotonic()<deadline:time.sleep(.02)
            self.assertTrue(results,errors)
            self.assertEqual(results[-1][0],rev);self.assertEqual(results[-1][1].translated,"Hello")
            gate.set();time.sleep(.12)
            self.assertTrue(all(r==rev and result.translated=="Hello" for r,result in results if result))
        finally:
            gate.set();token.set();thread.join(2)
        self.assertFalse(errors)
    def test_manual_offline_unknown_no_request(self):
        token=threading.Event();ctrl=HoverControl();ctrl.update((500,300));results=[]
        def forbidden(t):raise AssertionError("offline sent text")
        class Engine:
            def __init__(self,language,cancel):self.language=language
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def recognize(self,img):return {"width":img.width,"height":img.height,"lines":[{"text":"Open settings","box":[260,60,500,95]}]}
        worker=threading.Thread(target=run_hover,args=(token,ctrl,EN_PL,{"en":"en-US"},{"en":Translator("en","pl",forbidden,offline=True)},lambda rev,res:results.append(res)),
             kwargs={"dwell":.01,"capture":lambda rect:Image.new("RGB",(rect[2]-rect[0],rect[3]-rect[1])),"monitor":lambda p:(0,0,1200,800),"engine_factory":Engine},daemon=True)
        worker.start()
        try:
            deadline=time.monotonic()+1.5
            while not results and time.monotonic()<deadline:time.sleep(.02)
            self.assertIn("offline",results[0].error)
        finally:token.set();worker.join(2)
if __name__=="__main__":unittest.main()
