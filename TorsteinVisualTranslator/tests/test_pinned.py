import threading
import time
import unittest
from unittest.mock import Mock
from PIL import Image
from app import App
from pinned_overlay import PinRequests,run_pinned_loop
from steady_overlay import SteadyRows
from visual_core import Line,Row,render

class PinnedTests(unittest.TestCase):
    def test_idle_without_new_captures(self):
        cancel=threading.Event();requests=PinRequests();published=threading.Event();captures=[];results=[]
        def capture():
            captures.append(1)
            return len(captures)
        def publish(image,result):
            results.append((image,result));published.set()
        worker=threading.Thread(target=run_pinned_loop,args=(cancel,requests,capture,lambda x:x*10,publish,lambda e:None),daemon=True)
        worker.start()
        try:
            self.assertTrue(published.wait(2));published.clear()
            time.sleep(.25)
            self.assertEqual(len(captures),1)
            self.assertEqual(results,[(1,10)])
            requests.request()
            self.assertTrue(published.wait(2))
            self.assertEqual(results,[(1,10),(2,20)])
            time.sleep(.2)
            self.assertEqual(len(captures),2)
        finally:
            cancel.set();worker.join(2)
        self.assertFalse(worker.is_alive())
    def test_failure_does_not_clear_previous(self):
        app=Mock();token=threading.Event();app.job=token;app.pin_requests=PinRequests()
        source=Image.new("RGB",(200,100),"white")
        empty=render(source,[])
        App.publish_pin(app,token,source,empty)
        app.pin_failed.assert_called_once()
        app.overlay_result.assert_not_called()
    def test_live_preservation_until_replaced(self):
        state=SteadyRows(persistent=True)
        a=Row(Line("Hello",(0,0,90,25)),"Cześć")
        b=Row(Line("New",(0,0,90,25)),"Nowe")
        self.assertEqual(state.complete([a]),[a])
        for _ in range(10):self.assertEqual(state.complete([]),[a])
        self.assertFalse(state.needs_followup)
        self.assertEqual(state.complete([Row(b.line,"","offline")]),[a])
        self.assertEqual(state.complete([b]),[b])
    def test_refresh_button_requests_once(self):
        app=Mock();app.job=threading.Event();app.pin_requests=Mock();app.root.state.return_value="normal"
        App.refresh_pinned(app)
        app.root.iconify.assert_called_once()
        app.pin_requests.request.assert_called_once()
        app.progress.start.assert_called_once()
if __name__=="__main__":unittest.main()
