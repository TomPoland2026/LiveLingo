import unittest
from unittest.mock import patch,Mock
import threading
from PIL import Image
from visual_core import Line,Row,render
from steady_overlay import SteadyRows
from capture_mode import color_matches,PROBE_BASE,PROBE_MARK
from app import App

class SteadyTests(unittest.TestCase):
    def setUp(self):
        self.old=Row(Line("Hello",(20,30,200,60)),"Cześć")
        self.other=Row(Line("Exit",(20,90,120,120)),"Wyjście")
    def test_partial_does_not_clear_and_merges(self):
        state=SteadyRows()
        state.complete([self.old,self.other])
        self.assertEqual(state.partial([]),[self.old,self.other])
        new=Row(Line("Welcome",(20,30,200,60)),"Witaj")
        self.assertEqual(state.partial([new]),[self.other,new])
        self.assertEqual(state.complete([new,self.other]),[new,self.other])
    def test_one_missing_scan_then_remove(self):
        state=SteadyRows()
        state.complete([self.old])
        self.assertEqual(state.complete([]),[self.old])
        self.assertTrue(state.needs_followup)
        self.assertEqual(state.complete([]),[])
        self.assertFalse(state.needs_followup)
    def test_stabilize_jitter_and_replace(self):
        state=SteadyRows();state.complete([self.old])
        jitter=Row(Line("Hello",(21,32,201,62)),"Cześć")
        self.assertEqual(state.complete([jitter]),[self.old])
        replacement=Row(Line("Different",(20,30,200,60)),"","offline")
        self.assertEqual(state.complete([replacement]),[])
    def test_same_tile_on_changing_background(self):
        cache={}
        img1=Image.new("RGB",(300,150),"blue")
        img2=Image.new("RGB",(300,150),"green")
        a=render(img1,[self.old],tile_cache=cache)
        b=render(img2,[self.old],tile_cache=cache)
        self.assertEqual(a.overlay.tobytes(),b.overlay.tobytes())
        self.assertNotEqual(a.image.tobytes(),b.image.tobytes())
    def test_probe_colors(self):
        self.assertTrue(color_matches(Image.new("RGB",(24,24),PROBE_BASE),PROBE_BASE))
        self.assertFalse(color_matches(Image.new("RGB",(24,24),PROBE_MARK),PROBE_BASE))
        self.assertFalse(color_matches(Image.new("RGB",(24,24),"black"),PROBE_BASE))
    @patch("app.capture_screen")
    def test_stable_capture_never_hides_overlay(self,grab):
        img=Image.new("RGB",(100,100),"white");grab.return_value=img
        app=Mock()
        token=threading.Event();app.job=token;app.capture_stable=True
        app.root.state.return_value="iconic";app.post.side_effect=lambda cb:cb()
        self.assertIs(App.capture(app,token,(0,0,100,100)),img)
        app.overlay.withdraw.assert_not_called()
        app.overlay.deiconify.assert_not_called()
        grab.assert_called_once_with((0,0,100,100))
if __name__=="__main__":unittest.main()
