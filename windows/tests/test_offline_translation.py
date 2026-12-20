import sys,threading,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from offline_translation import TranslationEngine,ONLINE,OFFLINE
from offline_language import language_evidence
from subtitle_files import translate_document

class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.models=Mock()
        self.models.supports.return_value=True
        self.models.translate.side_effect=lambda src,dst,t,token,**kw:{"en":"Dzień dobry","pl":"Good morning"}[src]
        self.online=Mock(return_value="ONLINE")
        self.engine=TranslationEngine(self.models,self.online)
    def test_strict_both_directions_and_cache(self):
        self.assertEqual(self.engine.translate("Hello","en","pl",OFFLINE),"Dzień dobry")
        self.assertEqual(self.engine.translate("Cześć","pl","en",OFFLINE),"Good morning")
        self.assertEqual(self.engine.translate("Hello","en","pl",OFFLINE),"Dzień dobry")
        self.assertEqual(self.models.translate.call_count,2);self.online.assert_not_called()
    def test_missing_and_unsupported_never_online(self):
        self.models.supports.return_value=False
        for a,b in [("en","pl"),("de","pl")]:
            with self.assertRaises(RuntimeError):self.engine.translate("Hello",a,b,OFFLINE)
        self.online.assert_not_called();self.models.translate.assert_not_called()
    def test_noop_and_cancel(self):
        self.assertEqual(self.engine.translate("Hello","en","en",OFFLINE),"Hello")
        cancel=threading.Event();cancel.set()
        with self.assertRaises(InterruptedError):self.engine.translate("Hello","en","pl",OFFLINE,cancel)
        self.online.assert_not_called()
    def test_online_remains_available(self):
        self.assertEqual(self.engine.translate("Hello","en","pl",ONLINE),"ONLINE")
        self.models.translate.assert_not_called()
    def test_srt_uses_same_policy(self):
        raw="1\n00:00:01,000 --> 00:00:02,000\nHello\n"
        result=translate_document(raw,".srt",lambda t:self.engine.translate(t,"en","pl",OFFLINE),lambda:False,lambda i,n:None)
        self.assertIn("00:00:01,000 --> 00:00:02,000",result);self.assertIn("Dzień dobry",result);self.online.assert_not_called()
    def test_local_language_detector(self):
        self.assertGreater(language_evidence("Dzień dobry")[0],language_evidence("Dzień dobry")[1])
        self.assertGreater(language_evidence("Open the door")[1],language_evidence("Open the door")[0])

if __name__=="__main__":unittest.main()
