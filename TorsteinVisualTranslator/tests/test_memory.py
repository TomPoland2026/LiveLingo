import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from translation_memory import TranslationMemory,FORMAT
from visual_core import Translator,Line,render
from fast_translate import LiveTranslations
from PIL import Image

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"translations.sqlite3"
        self.memory=TranslationMemory(self.path)
        self.token=threading.Event()
    def tearDown(self):
        self.memory.close();self.tmp.cleanup()
    def no_network(self,text):raise AssertionError("Network must not be used: "+text)
    def test_persistence_offline_and_language_pairs(self):
        calls=[]
        online=Translator("en","pl",lambda t:(calls.append(t) or "Rozpocznij grę"),memory=self.memory)
        self.assertEqual(online.translate("Start Game",self.token),"Rozpocznij grę")
        self.memory.close();self.memory=TranslationMemory(self.path)
        offline=Translator("en","pl",self.no_network,memory=self.memory,offline=True)
        self.assertEqual(offline.translate(" Start Game ",self.token),"Rozpocznij grę")
        self.assertEqual(calls,["Start Game"])
        for src,dst in (("en","es"),("pl","en"),("auto","pl")):
            with self.assertRaisesRegex(RuntimeError,"offline"):
                Translator(src,dst,self.no_network,memory=self.memory,offline=True).translate("Start Game",self.token)
    def test_offline_mixed_rows_and_render(self):
        self.memory.remember("en","pl","Welcome","Witaj")
        tr=Translator("en","pl",self.no_network,memory=self.memory,offline=True)
        lines=[Line("Welcome",(5,5,120,28)),Line("Unknown",(5,45,120,68))]
        rows,n=tr.rows(lines,self.token)
        self.assertEqual(rows[0].translation,"Witaj");self.assertIn("offline",rows[1].error)
        result=render(Image.new("RGB",(150,100),"white"),rows)
        self.assertIsNotNone(result.overlay.crop((0,0,150,40)).getchannel("A").getbbox())
        self.assertIsNone(result.overlay.crop((0,40,150,100)).getchannel("A").getbbox())
    def test_local_hit_published_before_slow_network(self):
        self.memory.remember("en","pl","Known","Znany")
        gate=threading.Event();frames=[]
        def slow(text):
            self.assertTrue(gate.wait(1));return "Nowy"
        tr=Translator("en","pl",slow,memory=self.memory)
        def progress(rows,n):
            frames.append(rows)
            if any(row.translation=="Znany" for row in rows):gate.set()
        tr.rows([Line("New",(1,1,20,20)),Line("Known",(1,25,20,40))],self.token,on_progress=progress)
        self.assertEqual([r.translation for r in frames[0]],["Znany"])
    def test_fast_scheduler_cached_hit_bypasses_occupied_workers(self):
        self.memory.remember("en","pl","Known","Znany")
        gate=threading.Event()
        tr=Translator("en","pl",lambda t:(gate.wait(2) or "PL "+t),memory=self.memory)
        scheduler=LiveTranslations(tr,self.token,workers=1,max_pending=1)
        try:
            scheduler.set_lines([Line("slow",(0,0,20,20))]);scheduler.poll()
            scheduler.set_lines([Line("Known",(0,0,20,20))])
            rows,pending=scheduler.poll()
            self.assertEqual([r.translation for r in rows],["Znany"]);self.assertFalse(pending)
        finally:self.token.set();gate.set();scheduler.close()
    def test_fast_offline_unknown_never_uses_executor(self):
        self.memory.remember("en","pl","Known","Znany")
        scheduler=LiveTranslations(Translator("en","pl",self.no_network,memory=self.memory,offline=True),self.token)
        try:
            scheduler.set_lines([Line("Known",(0,0,20,20)),Line("New",(0,25,20,40))])
            rows,pending=scheduler.poll()
            self.assertFalse(pending);self.assertEqual(rows[0].translation,"Znany")
            self.assertIn("offline",rows[1].error);self.assertEqual(scheduler.futures,{})
        finally:scheduler.close()
    def test_save_disabled_and_failed_requests(self):
        t=Translator("en","pl",lambda text:"Witaj",memory=self.memory,save=False)
        self.assertEqual(t.translate("Welcome",self.token),"Witaj")
        self.assertEqual(self.memory.lookup_many("en","pl",["Welcome"]),{})
        def failure(text):raise ValueError("provider unavailable")
        with self.assertRaises(ValueError):Translator("en","pl",failure,memory=self.memory).translate("Bad",self.token)
        self.assertEqual(self.memory.page()[1],0)
    def test_edit_search_delete_and_clear(self):
        self.memory.remember("en","pl","Hello","Cześć")
        self.memory.edit("en","pl","Hello","Dzień dobry, Łódź")
        self.assertEqual(self.memory.page("ŁÓDŹ","en","pl")[1],1)
        self.assertEqual(Translator("en","pl",self.no_network,memory=self.memory,offline=True).translate("Hello",self.token),"Dzień dobry, Łódź")
        self.memory.remember("en","es","Hello","Hola")
        self.memory.delete([("en","pl","Hello")])
        self.assertEqual(self.memory.page()[1],1);self.memory.clear();self.assertEqual(self.memory.page()[1],0)
    def test_export_import_duplicate_keeps_correction(self):
        self.memory.remember("en","pl","Hello","Cześć")
        self.memory.remember("en","es","Hello","Hola")
        export=Path(self.tmp.name)/"export.json"
        self.assertEqual(self.memory.export_json(export),2)
        other=TranslationMemory(Path(self.tmp.name)/"other.sqlite3")
        try:
            other.remember("en","pl","Hello","Witam");other.edit("en","pl","Hello","Witaj")
            self.assertEqual(other.import_json(export),(1,1))
            self.assertEqual(other.lookup_many("en","pl",["Hello"]),{"Hello":"Witaj"})
            self.assertEqual(other.lookup_many("en","es",["Hello"]),{"Hello":"Hola"})
        finally:other.close()
    def test_invalid_import_is_atomic(self):
        path=Path(self.tmp.name)/"bad.json"
        path.write_text(json.dumps({"format":FORMAT,"entries":[{"source":"en","target":"pl","original":"a","translated":"b"},{"source":"xx","target":"pl","original":"z","translated":"q"}]}),encoding="utf-8")
        with self.assertRaises(ValueError):self.memory.import_json(path)
        self.assertEqual(self.memory.page()[1],0)
    def test_concurrent_writes_cancel_and_preferences(self):
        def write(i):return self.memory.remember("en","pl",f"Line {i}",f"Wiersz {i}")
        with ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(write,range(40)))
        self.token.set();self.memory.remember("en","pl","cancelled","anulowane",self.token)
        self.assertEqual(self.memory.page(limit=10)[1],40)
        self.memory.set_preference("offline",True);self.memory.set_preference("save",False)
        self.memory.close();self.memory=TranslationMemory(self.path)
        self.assertTrue(self.memory.preference("offline",False));self.assertFalse(self.memory.preference("save",True))
    def test_database_failure_does_not_break_online(self):
        self.memory.close()
        errors=[]
        try:
            tr=Translator("en","pl",lambda _: "Witaj",memory=self.memory,on_memory_error=errors.append)
            self.assertEqual(tr.translate("Welcome",self.token),"Witaj");self.assertEqual(len(errors),1)
        finally:self.memory=TranslationMemory(self.path)
if __name__=="__main__":unittest.main()
