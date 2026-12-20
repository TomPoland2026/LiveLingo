import hashlib
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image
from local_models import LocalModels, extract_model
from visual_core import Translator, Line, render
from translation_memory import TranslationMemory
from fast_translate import LiveTranslations

class OfflineModelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.token = threading.Event()
    def tearDown(self):
        self.temp.cleanup()
    def no_online(self, text):
        raise AssertionError("Unexpected online translation")
    def test_native_miss_and_cache_priority_both_directions(self):
        memory = TranslationMemory(self.root / "memory.sqlite")
        try:
            for src, dst, original, translated in (("en","pl","Welcome","Witaj"),("pl","en","Witaj","Welcome")):
                calls=[]
                t=Translator(src,dst,self.no_online,memory=memory,offline=True,
                             local_request=lambda key,cancel:(calls.append(key) or translated))
                self.assertFalse(t.cache_only)
                self.assertEqual(t.translate(original,self.token),translated)
                self.assertEqual(t.translate(original,self.token),translated)
                self.assertEqual(calls,[original])
                # The persistent cache stays available in a new translator without models.
                self.assertEqual(Translator(src,dst,self.no_online,memory=memory,offline=True).translate(original,self.token),translated)
        finally:
            memory.close()
    def test_failure_does_not_fall_back_to_online_or_cover_original(self):
        def bad(key,cancel):
            raise RuntimeError("Missing or broken local model")
        t=Translator("en","pl",self.no_online,offline=True,local_request=bad)
        rows,n=t.rows([Line("New",(2,2,100,20))],self.token)
        self.assertIn("local model",rows[0].error)
        self.assertIsNone(render(Image.new("RGB",(120,40),"white"),rows).overlay.getchannel("A").getbbox())
    def test_local_fast_scheduler_schedules_uncached_text(self):
        t=Translator("en","pl",self.no_online,offline=True,local_request=lambda key,cancel:"Nowy napis")
        scheduler=LiveTranslations(t,self.token)
        try:
            scheduler.set_lines([Line("New line",(2,2,100,20))])
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                rows,pending=scheduler.poll()
                if not pending:break
                time.sleep(.01)
            self.assertFalse(pending)
            self.assertEqual(rows[0].translation,"Nowy napis")
        finally:scheduler.close()
    def test_available_model_choices(self):
        m=LocalModels(self.root)
        with patch.object(m,"available",side_effect=lambda pair:pair in {("en","pl"),("pl","en")}):
            self.assertTrue(m.supports("en","pl"));self.assertTrue(m.supports("pl","en"))
            self.assertTrue(m.supports("auto","pl"));self.assertFalse(m.supports("es","pl"))
        self.assertFalse(m.ready(("en","pl")))
    def test_language_detection_without_network(self):
        m=LocalModels(self.root)
        with patch.object(m,"_engine") as engine:
            self.assertEqual(m.translate("auto","pl","Otwórz drzwi",self.token),"Otwórz drzwi")
            self.assertEqual(m.translate("auto","en","Open the door",self.token),"Open the door")
            self.assertEqual(m.translate("en","pl","1234",self.token),"1234")
            engine.assert_not_called()
        with self.assertRaises(RuntimeError):m.translate("fr","pl","Bonjour",self.token)
    def test_checked_extraction_bpe_and_sentencepiece(self):
        for tokenizer in ("bpe.model","sentencepiece.model"):
            path=self.root / (tokenizer+".zip")
            dest=self.root / tokenizer
            dest.mkdir()
            with zipfile.ZipFile(path,"w") as archive:
                archive.writestr("pkg/metadata.json",json.dumps({"from_code":"en","to_code":"pl"}))
                archive.writestr("pkg/"+tokenizer,"tokenizer")
                archive.writestr("pkg/model/model.bin","dummy")
                archive.writestr("pkg/model/config.json","{}")
                archive.writestr("pkg/README.md","ignored")
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            extract_model(path,dest,("en","pl"),digest,self.token)
            self.assertTrue((dest/tokenizer).is_file())
            self.assertFalse((dest/"README.md").exists())
            with self.assertRaises(ValueError):extract_model(path,dest,("en","pl"),"00",self.token)
    def test_unsafe_archive_rejected(self):
        path=self.root / "bad.zip"; dest=self.root / "bad";dest.mkdir()
        with zipfile.ZipFile(path,"w") as archive:
            archive.writestr("pkg/metadata.json",json.dumps({"from_code":"en","to_code":"pl"}))
            archive.writestr("pkg/bpe.model","tokenizer")
            archive.writestr("pkg/model/model.bin","dummy")
            archive.writestr("pkg/model/config.json","{}")
            archive.writestr("pkg/model/../../escaped","bad")
        with self.assertRaises(ValueError):
            extract_model(path,dest,("en","pl"),hashlib.sha256(path.read_bytes()).hexdigest(),self.token)
        self.assertFalse((self.root/"escaped").exists())
    def test_cancel_before_native(self):
        self.token.set()
        with self.assertRaises(InterruptedError):LocalModels(self.root).translate("en","pl","Welcome",self.token)

if __name__=="__main__":unittest.main()
