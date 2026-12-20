import gzip
import hashlib
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from PIL import Image

from ocr_dictionary import OCRDictionary,DATA
from refresh_timing import REFRESH_OPTIONS,DEFAULT_REFRESH,refresh_period,next_delay
from translation_memory import TranslationMemory
from visual_core import Translator,Line,render
from fast_translate import LiveTranslations
from hover_translate import run_hover,HoverControl,EN_PL
from fast_window import run_window

class DictionaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.dictionary=OCRDictionary(custom_path=self.path/"rules.json")
        self.cancel=threading.Event()
    def tearDown(self):
        self.cancel.set();self.temp.cleanup()
    def test_exact_bundled_wordlists_and_counts(self):
        expected={"en":"bbf5fa991058ff642732784b31af023f66462e1d","pl":"b391cbc1f8d0de17b7e0f32878b573ffb9afbcf1"}
        for lang,digest in expected.items():
            raw=gzip.decompress((DATA/f"{lang}_50k.txt.gz").read_bytes())
            self.assertEqual(len(raw.splitlines()),50000)
            self.assertEqual(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest(),digest)
        self.assertGreater(self.dictionary.stats()["en"],45000)
        self.assertGreater(self.dictionary.stats()["pl"],48000)
    def test_english_visual_confusions(self):
        for raw,correct in [
            ("Welcorne to the rnenu.","Welcome to the menu."),
            ("Heilo worid!","Hello world!"),
            ("0pen the cloor.","open the door."),
            ("Open settlngs.","Open settings."),
        ]:
            self.assertEqual(self.dictionary.correct(raw,"en-US"),correct)
    def test_polish_diacritics_and_visual_confusions(self):
        for raw,correct in [
            ("Otworz drzwi i wlacz dzwiek.","Otwórz drzwi i włącz dźwięk."),
            ("Prosze, dziekuje.","Proszę, dziękuję."),
            ("Witaj w naszym swiecie.","Witaj w naszym świecie."),
            ("Zarnknij okno.","Zamknij okno."),
        ]:
            self.assertEqual(self.dictionary.correct(raw,"pl-PL"),correct)
    def test_protect_names_codes_numbers_other_languages(self):
        texts=[
            "Tomek Busia RTX 3060 v1.9 A1B2 user@email.com www.test.com",
            "Open the door 1.5%; room A-102, https://example.com/rnenu",
            "Łódź sad laska Marek",
            "tum torn turn",
            "ACME-123 10 100% PL-01",
        ]
        for text in texts:
            for lang in ("en","pl"):
                self.assertEqual(self.dictionary.correct(text,lang),text,(text,lang))
        self.assertEqual(self.dictionary.correct("Welcorne","fr"),"Welcorne")
    def test_punctuation_and_spacing(self):
        self.assertEqual(self.dictionary.correct('("Welcorne"),  to\t the rnenu!',"en"),'("Welcome"),  to\t the menu!')
    def test_custom_rule_language_and_persistence(self):
        self.dictionary.add("en","cusstom","custom")
        self.assertEqual(self.dictionary.correct("cusstom","en"),"custom")
        reopened=OCRDictionary(custom_path=self.path/"rules.json")
        self.assertEqual(reopened.correct("cusstom","en"),"custom")
        self.assertIn(("en","cusstom","custom"),reopened.list_custom())
        self.assertEqual(reopened.correct("cusstom","pl"),"cusstom")
        reopened.delete("en","cusstom")
        self.assertNotIn(("en","cusstom","custom"),reopened.list_custom())
        with self.assertRaises(ValueError):reopened.add("en","123","one")
    def test_missing_data_does_not_break_translation(self):
        missing=OCRDictionary(custom_path=self.path/"empty.json",data_dir=self.path/"absent")
        self.assertEqual(missing.correct("Welcorne","en"),"Welcorne")
        missing.add("en","Welcorne","Welcome")
        self.assertEqual(missing.correct("Welcorne","en"),"Welcome")
    def test_pipeline_memory_prioritized_and_preserves_geometry(self):
        mem=TranslationMemory(self.path/"memory.sqlite")
        try:
            calls=[]
            mem.remember("en","pl","rnenu","Moje tłumaczenie")
            mem.edit("en","pl","rnenu","Moja poprawka")
            tr=Translator("en","pl",offline=True,memory=mem,ocr_corrector=lambda t:self.dictionary.correct(t,"en"),
                          local_batch_request=lambda xs,c:(calls.extend(xs) or ["Otwórz drzwi" for _ in xs]))
            a=Line("rnenu",(2,2,85,25));b=Line("0pen the cloor.",(2,30,150,55))
            rows,_=tr.rows([a,b],self.cancel)
            self.assertEqual(calls,["open the door."])
            self.assertEqual(rows[0].translation,"Moja poprawka")
            self.assertEqual(rows[0].line,a)
            self.assertEqual(rows[1].line.box,b.box)
            self.assertEqual(rows[1].line.text,"open the door.")
            self.assertIsNotNone(render(Image.new("RGB",(200,100),"white"),rows).overlay.getchannel("A").getbbox())
        finally:mem.close()
    def test_fast_scheduler_corrects_before_batch(self):
        captured=[]
        t=Translator("pl","en",offline=True,local_batch_request=lambda xs,c:(captured.extend(xs) or ["Open the door"]*len(xs)),
                     ocr_corrector=lambda text:self.dictionary.correct(text,"pl"))
        scheduler=LiveTranslations(t,self.cancel)
        try:
            scheduler.set_lines([Line("Otworz drzwi",(0,0,180,25))])
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                rows,pending=scheduler.poll()
                if not pending:break
                time.sleep(.01)
            self.assertEqual(captured,["Otwórz drzwi"])
            self.assertEqual(rows[0].translation,"Open the door")
        finally:scheduler.close()
    def test_hover_corrects_ocr_but_not_direct_text(self):
        for direct in (False,True):
            cancel=threading.Event();ctrl=HoverControl();ctrl.update((300,200));results=[];sent=[]
            class Engine:
                def __init__(self,*args):self.language="en"
                def __enter__(self):return self
                def __exit__(self,*args):pass
                def recognize(self,img):
                    return {"width":img.width,"height":img.height,"lines":[{"text":"Welcorne","box":[260,55,400,95]}]}
            class Reader:
                def __init__(self,*args):pass
                def __enter__(self):return self
                def __exit__(self,*args):pass
                def text_at(self,point):return "Welcorne"
            tr=Translator("en","pl",offline=True,local_batch_request=lambda xs,c:(sent.extend(xs) or ["Witaj"]*len(xs)),
                          ocr_corrector=lambda t:self.dictionary.correct(t,"en"))
            worker=threading.Thread(target=run_hover,args=(cancel,ctrl,EN_PL,{"en":"en-US"},{"en":tr},lambda r,res:results.append(res)),
                  kwargs={"dwell":.01,"period":.10,"capture":lambda crop:Image.new("RGB",(crop[2]-crop[0],crop[3]-crop[1])),
                          "monitor":lambda p:(0,0,900,700),"engine_factory":Engine,"direct":direct,"reader_factory":Reader},daemon=True)
            worker.start()
            try:
                deadline=time.monotonic()+2
                while not results and time.monotonic()<deadline:time.sleep(.02)
                self.assertTrue(results)
                self.assertEqual(sent,["Welcorne" if direct else "Welcome"])
            finally:cancel.set();worker.join(2)

class RefreshTests(unittest.TestCase):
    def test_100ms_option_and_remaining_delay(self):
        self.assertIn("0,1 s",REFRESH_OPTIONS);self.assertEqual(DEFAULT_REFRESH,"0,1 s")
        self.assertAlmostEqual(refresh_period("0,1 s"),.1)
        self.assertAlmostEqual(next_delay(5.,.1,5.04),.06)
        self.assertAlmostEqual(next_delay(5.,.1,5.18),.005)
        self.assertAlmostEqual(next_delay(5.,.4,5.04),.36)
    def test_fast_window_respects_100ms_target_with_no_backlog(self):
        cancel=threading.Event();calls=[];errors=[]
        img=Image.new("RGB",(200,120),"white")
        class Stream:
            def __init__(self,target,**kwargs):self.seq=0
            def start(self):pass
            def close(self):pass
            def get(self):
                self.seq+=1
                frame=img.copy();frame.putpixel((0,0),(self.seq%255,0,0))
                return self.seq,frame
        class Engine:
            def __init__(self,*args):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def recognize(self,image):
                calls.append(time.monotonic())
                time.sleep(.025)
                if len(calls)>=5:cancel.set()
                return {"width":image.width,"height":image.height,"lines":[]}
        tr=Translator("en","pl",offline=True)
        with patch("fast_window.WgcStream",Stream),patch("fast_window.NativeEngine",Engine),patch("fast_window.target_exists",return_value=True),patch("fast_window.target_active",return_value=True),patch("fast_window.bounds_candidates",return_value=[(0,0,200,120)]):
            worker=threading.Thread(target=lambda:run_window(cancel,object(),"en","pl","en","auto",lambda *args:None,lambda msg:None,translator=tr,period=.1),daemon=True)
            worker.start();worker.join(3)
            cancel.set();worker.join(2)
        self.assertGreaterEqual(len(calls),5)
        intervals=[b-a for a,b in zip(calls,calls[1:])]
        self.assertTrue(all(delta>.07 for delta in intervals),intervals)
        self.assertLess(sum(intervals)/len(intervals),.23,intervals)
        print("100 ms synthetic capture intervals:",[round(x,3) for x in intervals])
if __name__=="__main__":unittest.main()
