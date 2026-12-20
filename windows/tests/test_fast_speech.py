import sys,threading,time,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fast_speech import SpeechPipeline,phrase_limits,guard_voice,TURBO,CLASSIC
from common import Segmenter
import struct

class FastSpeechTests(unittest.TestCase):
    def test_timing(self):
        self.assertEqual(phrase_limits({"speed_profile":TURBO,"silence":.7,"segment":7}),(.35,2.4))
        self.assertEqual(phrase_limits({"speed_profile":CLASSIC,"silence":.7,"segment":7}),(.7,7))
        seg=Segmenter(2.5,85,.35,2.4)
        voiced=struct.pack("<h",900)*1600
        result=None
        for i in range(24):
            result,_=seg.feed(voiced,100+i*.1)
            if result:break
        self.assertIsNotNone(result);self.assertLessEqual(i+1,24)
    def test_guard(self):
        self.assertTrue(guard_voice({"source_input":"Dźwięk komputera (WASAPI)","headphones":True}))
        self.assertTrue(guard_voice({"source_input":"Mikrofon","headphones":False}))
        self.assertFalse(guard_voice({"source_input":"Mikrofon","headphones":True}))
    def test_stages_independent(self):
        stop=threading.Event();translation_started=threading.Event();allow_translate=threading.Event()
        second_recognized=threading.Event();output=[];done=threading.Event()
        def recognize(item):
            if item=="second":second_recognized.set()
            return item
        def translate(item):
            if item=="first":
                translation_started.set()
                allow_translate.wait(2)
            output.append(item)
            if len(output)==2:done.set()
        pipeline=SpeechPipeline(stop,recognize,translate,lambda item:None,lambda item:None,lambda e:None)
        pipeline.start()
        try:
            pipeline.submit("first")
            self.assertTrue(translation_started.wait(1))
            pipeline.submit("second")
            self.assertTrue(second_recognized.wait(1),"ASR must continue while translation waits")
            allow_translate.set()
            self.assertTrue(done.wait(1));self.assertEqual(output,["first","second"])
        finally:allow_translate.set();pipeline.close()
    def test_overload_only_evicts_queued_oldest(self):
        stop=threading.Event();entered=threading.Event();release=threading.Event();dropped=[];result=[];done=threading.Event()
        def recognize(item):
            if item==1:entered.set();release.wait(2)
            return item
        def translate(item):
            result.append(item)
            if item==3:done.set()
        p=SpeechPipeline(stop,recognize,translate,dropped.append,lambda item:None,lambda e:None,audio_capacity=1)
        p.start()
        try:
            p.submit(1);self.assertTrue(entered.wait(1));p.submit(2);p.submit(3)
            self.assertEqual(dropped,[2]);release.set();self.assertTrue(done.wait(1));self.assertEqual(result,[1,3])
        finally:release.set();p.close()
if __name__=="__main__":unittest.main()
