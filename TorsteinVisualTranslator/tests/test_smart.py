import pathlib
import tempfile
import threading
import unittest
from unittest.mock import patch,Mock
from PIL import Image
from smart_tools import (PROFILE_LABELS,PRESETS,FEATURES,OCRSettings,AdaptiveScan,
                         detect_language,enhanced_image,merge_ocr)
from gaming_glossary import EN_PL,PL_EN,lookup
from visual_core import Line,Row,Translator
from local_models import LocalModels,PROFILES
from translation_memory import TranslationMemory
from ocr_dictionary import OCRDictionary
from steady_overlay import SteadyRows
from hover_translate import direction_for,AUTO

class SmartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.dictionary=OCRDictionary(custom_path=pathlib.Path(cls.temp.name)/"rules.json")
        cls.dictionary.load()
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):self.cancel=threading.Event()
    def test_profiles_keep_legacy_defaults_and_new_presets(self):
        for label in ("Turbo","Zrównoważony","Dokładny AI"):
            self.assertEqual(PRESETS[PROFILE_LABELS[label]],())
        for label in ("Ultra Turbo","Gaming AI","Smart AI","Offline AI"):
            self.assertIn(PROFILE_LABELS[label],PROFILES)
            self.assertTrue(PRESETS[PROFILE_LABELS[label]])
        self.assertEqual(set(PRESETS["gaming"]),set(FEATURES))
        self.assertEqual(PROFILES["ultra"],(1,16))
    def test_adaptive_restores_cadence_on_change(self):
        scan=AdaptiveScan(.1,True)
        self.assertEqual(scan.observe(True),.1)
        for _ in range(10):scan.observe(False)
        self.assertAlmostEqual(scan.period,.4)
        self.assertEqual(scan.observe(True),.1)
        unchanged=AdaptiveScan(.1,False)
        for _ in range(20):self.assertEqual(unchanged.observe(False),.1)
        self.assertEqual(AdaptiveScan(1.5,True).period,1.5)
    def test_game_terms_exact_and_both_directions(self):
        self.assertGreaterEqual(len(EN_PL),100);self.assertGreaterEqual(len(PL_EN),100)
        self.assertEqual(lookup("Inventory","en","pl"),"Ekwipunek")
        self.assertEqual(lookup("DRZEWKO UMIEJĘTNOŚCI","pl","en"),"SKILL TREE")
        self.assertEqual(lookup("Quest completed!","en","pl"),"Zadanie ukończone!")
        self.assertIsNone(lookup("I lost my inventory","en","pl"))
        self.assertIsNone(lookup("Health points 10","en","pl"))
        tr=Translator("en","pl",offline=True,glossary=True,request=lambda t:self.fail("network"))
        self.assertEqual(tr.translate("Health potion",self.cancel),"Mikstura zdrowia")
        self.assertEqual(Translator("en","pl",offline=True).cached_many(["Health potion"]),{})
    def test_manual_translation_takes_priority_over_glossary(self):
        with tempfile.TemporaryDirectory() as folder:
            mem=TranslationMemory(pathlib.Path(folder)/"mem.sqlite")
            try:
                mem.remember("en","pl","Inventory","Mój plecak")
                tr=Translator("en","pl",offline=True,memory=mem,context=True,glossary=True)
                self.assertEqual(tr.translate("Inventory",self.cancel),"Mój plecak")
            finally:mem.close()
    def test_context_memory_only_exact_variants_and_conflicts(self):
        with tempfile.TemporaryDirectory() as folder:
            path=pathlib.Path(folder)/"mem.sqlite"
            mem=TranslationMemory(path)
            mem.remember("en","pl","Open  the door","Otwórz drzwi")
            mem.remember("en","pl","Go left","Idź w lewo")
            mem.remember("en","pl","Go  left","W lewo")
            mem.close()
            mem=TranslationMemory(path)
            try:
                tr=Translator("en","pl",memory=mem,offline=True,context=True)
                hits=tr.cached_many(["Open the door","Go   left","Do not open the door","Open the door 2","open the door"])
                self.assertEqual(hits,{"Open the door":"Otwórz drzwi"})
            finally:mem.close()
    def test_sentence_context_for_centered_subtitles(self):
        tr=Translator("en","pl",context=True,offline=True,local_batch_request=lambda lines,c:["Całe zdanie"]*len(lines))
        a=Line("When you",(110,10,190,30))
        b=Line("open the old door",(60,32,240,52))
        self.assertEqual(tr.prepare_lines([a,b])[0].text,"When you open the old door")
        self.assertEqual(len(Translator("en","pl").prepare_lines([a,b])),2)
        separated=[Line("Open the door.",(0,0,180,25)),Line("Close the window.",(0,27,180,52))]
        self.assertEqual(tr.prepare_lines(separated),separated)
    def test_language_detection_and_local_routing(self):
        detect=lambda text:detect_language(text,self.dictionary)
        self.assertEqual(detect("Please open the inventory"),"en")
        self.assertEqual(detect("Otwórz drzwi i włącz dźwięk"),"pl")
        self.assertIsNone(detect("123"))
        self.assertEqual(LocalModels._source("auto","pl","Otwórz drzwi",detect),"pl")
        self.assertEqual(direction_for("Please open the inventory",AUTO,{},detect),"en")
        self.assertEqual(direction_for("Otwórz drzwi",AUTO,{},detect),"pl")
    def test_image_enhancement_preserves_geometry_and_pixels(self):
        image=Image.new("RGB",(400,200),"#707070")
        before=image.tobytes()
        enhanced=enhanced_image(image)
        self.assertGreater(enhanced.width,image.width)
        self.assertEqual(image.tobytes(),before)
        calls=[]
        class Engine:
            language="en-US"
            def recognize(self,img):
                calls.append(img.size)
                if len(calls)==1:return {"width":img.width,"height":img.height,"lines":[]}
                sx=img.width/400;sy=img.height/200
                return {"width":img.width,"height":img.height,"lines":[{"text":"Open the door","box":[20*sx,30*sy,160*sx,49*sy]}]}
        result=OCRSettings(True,False,(),self.dictionary).wrap(Engine()).recognize(image)
        self.assertEqual((result["width"],result["height"]),image.size)
        self.assertEqual(result["lines"][0]["text"],"Open the door")
        self.assertTrue(all(abs(a-b)<=1 for a,b in zip(result["lines"][0]["box"],(20,30,160,49))))
        self.assertEqual(len(calls),2)
    def test_auto_ocr_tries_installed_alternative_and_restores_language(self):
        image=Image.new("RGB",(300,100),"white")
        calls=[]
        class Engine:
            language="en-US"
            def recognize(self,img):
                calls.append(self.language)
                content="Zamknij okno" if self.language=="pl-PL" else "Z4rnkn1j 0kn0"
                return {"width":img.width,"height":img.height,"lines":[{"text":content,"box":[10,10,180,45]}]}
        native=Engine();result=OCRSettings(False,True,("en-US","pl-PL"),self.dictionary).wrap(native).recognize(image)
        self.assertEqual(calls,["en-US","pl-PL"])
        self.assertEqual(native.language,"en-US")
        self.assertEqual(result["lines"][0]["text"],"Zamknij okno")
    def test_enhancement_does_not_replace_good_reading_or_break_on_error(self):
        image=Image.new("RGB",(300,150),"white")
        class Engine:
            language="en-US"
            calls=0
            def recognize(self,img):
                self.calls+=1
                if self.calls==2:raise RuntimeError("enhancement unsupported")
                return {"width":img.width,"height":img.height,"lines":[{"text":"Open the door","box":[10,10,160,26]}]}
        engine=Engine()
        result=OCRSettings(True,False,(),self.dictionary).wrap(engine).recognize(image)
        self.assertEqual(result["lines"][0]["text"],"Open the door")
        self.assertEqual(engine.calls,2)
        good=Line("Open the door",(10,10,160,26))
        self.assertEqual(merge_ocr([good],[Line("0p3n th3 d00r",good.box)],self.dictionary),[good])
    def test_overlay_holds_two_misses_then_clears_and_replaces(self):
        state=SteadyRows(stable=True);old=Row(Line("Hi",(10,10,70,30)),"Cześć")
        state.complete([old])
        self.assertEqual(state.complete([]),[old]);self.assertEqual(state.complete([]),[old])
        self.assertEqual(state.complete([]),[])
        state.complete([old])
        new=Row(Line("Bye",old.line.box),"Pa")
        self.assertEqual(state.complete([new]),[new])
    def test_gpu_preference_falls_back_and_new_profiles_set_inference(self):
        models=LocalModels()
        with patch.object(models,"_infer",side_effect=[RuntimeError("CUDA missing"),{0:"Otwórz drzwi"}]) as infer:
            result=models.translate_many("en","pl",["Open the door"],self.cancel,profile="gaming",device="gpu")
            self.assertEqual(result,["Otwórz drzwi"])
            self.assertEqual([x.args[-1] for x in infer.call_args_list],["cuda","cpu"])
            self.assertTrue(all(x.args[-2]=="gaming" for x in infer.call_args_list))
if __name__=="__main__":unittest.main()
