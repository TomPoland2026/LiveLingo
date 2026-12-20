import threading
import time
import unittest
from unittest.mock import patch
from PIL import Image
from fast_capture import LatestFrame,WindowTarget,match_bounds,bgra_image,PillowStream
from fast_translate import LiveTranslations
from visual_core import Line,Translator

class FastTests(unittest.TestCase):
    def test_latest_frame_overwrites(self):
        mailbox=LatestFrame()
        mailbox.publish("old");mailbox.publish("new")
        self.assertEqual(mailbox.snapshot()[:2],(2,"new"))
        mailbox.finish("closed");self.assertEqual(mailbox.snapshot()[2:],(True,"closed"))
    def test_matched_geometry(self):
        self.assertEqual(match_bounds([(-200,10,200,210),(-208,2,208,218)],(400,200)),(-200,10,200,210))
        with self.assertRaises(RuntimeError):match_bounds([(0,0,200,100)],(600,300))
    def test_bgra_conversion(self):
        class Array:
            shape=(1,2,4)
            def tobytes(self):return bytes([30,20,10,255,90,80,70,0])
        class Frame:
            width=2;height=1;frame_buffer=Array()
        self.assertEqual(list(bgra_image(Frame()).getdata()),[(10,20,30),(70,80,90)])
    def test_pillow_uses_only_target_window(self):
        target=WindowTarget(583,120,"Test")
        with patch("fast_capture.ImageGrab.grab",return_value=Image.new("RGB",(20,20),"red")) as capture:
            self.assertEqual(PillowStream(target).get()[1].size,(20,20))
            capture.assert_called_once_with(window=583)
    def test_fast_line_does_not_wait_for_slow_line(self):
        blocked=threading.Event();cancel=threading.Event()
        def request(text):
            if text=="slow":blocked.wait(2)
            return "PL "+text
        s=LiveTranslations(Translator("en","pl",request),cancel)
        try:
            s.set_lines([Line("slow",(0,0,100,20)),Line("fast",(0,20,100,40))])
            deadline=time.monotonic()+1
            while time.monotonic()<deadline:
                rows,pending=s.poll()
                if rows:break
                time.sleep(.015)
            self.assertEqual([r.translation for r in rows],["PL fast"])
            self.assertTrue(pending)
            s.set_lines([Line("new",(0,0,100,20))])
            while time.monotonic()<deadline:
                rows,pending=s.poll()
                if rows:break
                time.sleep(.015)
            self.assertEqual([r.translation for r in rows],["PL new"])
            self.assertFalse(pending)
        finally:blocked.set();cancel.set();s.close()
if __name__=="__main__":unittest.main()
