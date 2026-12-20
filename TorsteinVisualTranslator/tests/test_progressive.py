import threading
import unittest
from visual_core import Translator,Line,Row

class ProgressiveTests(unittest.TestCase):
    def test_partial_before_slow_line(self):
        """A ready line is shown while the original first line is still pending."""
        gate=threading.Event()
        frames=[]
        def request(text):
            if text=="slow":
                if not gate.wait(2):raise RuntimeError("progress not delivered")
                return "powoli"
            return "szybko"
        def progress(rows,skipped):
            frames.append((list(rows),skipped))
            if any(r.translation=="szybko" for r in rows):gate.set()
        first=Line("slow",(0,0,10,10));second=Line("fast",(0,20,10,30))
        rows,skipped=Translator("en","pl",request).rows([first,second],threading.Event(),on_progress=progress)
        self.assertTrue(gate.is_set())
        self.assertTrue(any([r.translation for r in rr]==["szybko"] for rr,_ in frames))
        self.assertEqual(rows,[Row(first,"powoli"),Row(second,"szybko")])
        self.assertEqual(skipped,0)
    def test_cached_partial_and_limit(self):
        cancel=threading.Event();calls=[]
        def request(text):calls.append(text);return "PL "+text
        tr=Translator("en","pl",request)
        tr.translate("old",cancel)
        lines=[Line("new",(0,0,10,10)),Line("old",(0,20,10,30)),Line("skip",(0,30,10,40))]
        frames=[]
        rows,n=tr.rows(lines,cancel,limit=2,on_progress=lambda r,s:frames.append((list(r),s)))
        self.assertEqual(frames[0],([Row(lines[1],"PL old")],1))
        self.assertEqual([x.translation for x in rows],["PL new","PL old"])
        self.assertEqual(calls,["old","new"])
        self.assertEqual(n,1)
    def test_cancel_does_not_publish(self):
        cancel=threading.Event();cancel.set()
        frames=[]
        with self.assertRaises(InterruptedError):
            Translator("en","pl",lambda t:t).rows([Line("hi",(0,0,10,10))],cancel,on_progress=lambda *x:frames.append(x))
        self.assertEqual(frames,[])
if __name__=="__main__":unittest.main()
