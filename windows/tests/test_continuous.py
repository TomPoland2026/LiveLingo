import sys,unittest,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fast_speech import CONTINUOUS,TURBO,continuous,guard_voice,read_allowed,phrase_limits
from voice_queue import VoiceQueue
from common import Segmenter

class ContinuousTests(unittest.TestCase):
    def test_no_guard(self):
        for source in ("Mikrofon","Dźwięk komputera (WASAPI)"):
            for headphones in (False,True):
                cfg={"speed_profile":CONTINUOUS,"source_input":source,"headphones":headphones}
                self.assertFalse(guard_voice(cfg))
                self.assertEqual(read_allowed(cfg,{"read":True}),source=="Dźwięk komputera (WASAPI)" or (source=="Mikrofon" and headphones))
                self.assertFalse(read_allowed(cfg,{"read":False}))
        self.assertTrue(guard_voice({"speed_profile":TURBO,"source_input":"Mikrofon"}))
    def test_many_phrases_no_silence(self):
        seg=Segmenter(1,85,*phrase_limits({"speed_profile":CONTINUOUS}))
        pcm=struct.pack("<h",900)*1600
        received=[]
        for i in range(120):
            result,_=seg.feed(pcm,100+i*.1)
            if result:received.append(result[0])
        self.assertEqual(b"".join(received),pcm*120)
    def test_order_and_limit(self):
        q=VoiceQueue(capacity=3)
        self.assertTrue(q.put("first",True));self.assertTrue(q.put("second",True));self.assertTrue(q.put("third",True))
        self.assertFalse(q.put("overflow",True))
        gen,first=q.get();self.assertEqual(first,"first")
        self.assertTrue(q.valid(gen));self.assertTrue(q.put("fourth",True))
        self.assertEqual([q.get()[1] for _ in range(3)],["second","third","fourth"])
        q.cancel();self.assertFalse(q.valid(gen));q.close();self.assertIsNone(q.get())
    def test_classic_replaces(self):
        q=VoiceQueue();q.put("first");gen,_=q.get();q.put("waiting");q.put("newest")
        self.assertFalse(q.valid(gen));self.assertEqual(q.get()[1],"newest");q.close()
if __name__=="__main__":unittest.main()
