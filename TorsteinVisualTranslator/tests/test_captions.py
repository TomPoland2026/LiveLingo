import threading
import time
import unittest
from unittest.mock import Mock,patch
from visual_core import Translator,Line,Row
from steady_overlay import SteadyRows
from captions import CaptionClock,SpeechTracker,SpeechWorker

class V23Tests(unittest.TestCase):
    def setUp(self):
        self.cancel=threading.Event()
        self.a=Row(Line("Hello",(0,0,100,30)),"Cześć")
        self.b=Row(Line("Door",(0,0,100,30)),"Drzwi")
    def test_hybrid_fallback_and_cooldown(self):
        online=Mock(side_effect=OSError("unavailable"))
        local=Mock(side_effect=lambda text,cancel:"PL "+text)
        t=Translator("en","pl",request=online,fallback_request=local)
        self.assertEqual(t.translate("Hello",self.cancel),"PL Hello")
        self.assertEqual(t.translate("Door",self.cancel),"PL Door")
        self.assertEqual(t.translate("Hello",self.cancel),"PL Hello")
        online.assert_called_once_with("Hello")
        self.assertEqual(local.call_count,2)
        t.online_retry_at=0;online.side_effect=None;online.return_value="Okno"
        self.assertEqual(t.translate("Window",self.cancel),"Okno")
        self.assertEqual(local.call_count,2)
    def test_empty_and_cancel(self):
        fallback=Mock(return_value="Cześć")
        t=Translator("en","pl",request=lambda text:"",fallback_request=fallback)
        self.assertEqual(t.translate("Hello",self.cancel),"Cześć")
        def abort(text):
            self.cancel.set()
            raise OSError()
        t=Translator("en","pl",request=abort,fallback_request=fallback)
        with self.assertRaises(InterruptedError):t.translate("Other",self.cancel)
        fallback.assert_called_once()
    def test_offline_never_calls_online_or_fallback(self):
        online=Mock();fallback=Mock()
        t=Translator("pl","en",request=online,offline=True,local_request=lambda text,cancel:"Hello",fallback_request=fallback)
        self.assertEqual(t.translate("Cześć",self.cancel),"Hello")
        online.assert_not_called();fallback.assert_not_called()
    def test_quick_prune_new_and_removed(self):
        state=SteadyRows(quick=True);state.complete([self.a])
        self.assertFalse(state.prune([self.a.line]))
        self.assertTrue(state.prune([self.b.line]))
        self.assertEqual(state.partial([]),[])
        state.complete([self.b]);self.assertEqual(state.complete([]),[])
        keep=SteadyRows(persistent=True,quick=True);keep.complete([self.a])
        self.assertFalse(keep.prune([]));self.assertEqual(keep.complete([]),[self.a])
    def test_ttl_not_reset_by_unchanged_frame(self):
        timer=CaptionClock()
        self.assertTrue(timer.observe([self.a],2,10))
        self.assertFalse(timer.observe([Row(Line("Hello",(1,1,101,31)),"Cześć")],2,11))
        self.assertTrue(timer.expired(12))
        self.assertFalse(timer.observe([self.a],2,13))
        self.assertTrue(timer.expired(13))
        self.assertTrue(timer.observe([self.b],2,13))
        self.assertFalse(timer.expired(14))
        timer.observe([],2,14);self.assertIsNone(timer.deadline)
    def test_speech_target_and_dedup(self):
        t=SpeechTracker()
        self.assertEqual(t.update("pl",[self.a,self.a]),"Cześć")
        self.assertEqual(t.update("pl",[self.a]),"")
        self.assertEqual(t.update("pl",[self.a,self.b]),"Drzwi")
        self.assertEqual(t.update("en",[Row(Line("Cześć",(0,0,100,30)),"Hello")]),"Hello")
        self.assertEqual(t.update("pl",[Row(self.a.line,"","error"),Row(self.a.line,"Hello")]),"")
    def test_speech_bridge_worker(self):
        engine=Mock();engine.__enter__=Mock(return_value=engine);engine.__exit__=Mock()
        called=threading.Event();report=Mock(side_effect=lambda *a:called.set())
        worker=SpeechWorker(report,engine_factory=Mock(return_value=engine))
        try:
            worker.submit("pl","Cześć",3)
            self.assertTrue(called.wait(2))
            engine._request.assert_called_once_with({"action":"speak","language":"pl","text":"Cześć","rate":3})
        finally:worker.stop()
        self.assertIsNone(worker.session)
if __name__=="__main__":unittest.main()
