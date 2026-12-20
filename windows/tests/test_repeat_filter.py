import sys,unittest,threading
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from repeat_filter import VoiceRepeatFilter,collapse_blocks,tokens,MAX_RECENT
from fast_speech import CONTINUOUS,CLASSIC
from app import LiveLingo

class RepeatTests(unittest.TestCase):
    def accept(self,f,original,translated,t,src="en",dst="pl",echo=False):
        d=f.check(original,translated,src,dst,t,detect_echo=echo)
        if d.text:f.accepted(d)
        return d
    def test_endless_duplicates_only_first_read(self):
        f=VoiceRepeatFilter()
        self.assertTrue(self.accept(f,"Thank you for watching","Dziękuję za oglądanie!",0).text)
        for t in range(2,202,2):
            d=self.accept(f,"thank you for watching","DZIĘKUJĘ ZA OGLĄDANIE.",t)
            self.assertEqual(d.reason,"repeat")
            self.assertFalse(d.text)
        self.assertEqual(f.skipped,100)
        self.assertTrue(self.accept(f,"Thank you for watching","Dziękuję za oglądanie!",240).text)
    def test_loop_alternating_two_long_fragments(self):
        f=VoiceRepeatFilter()
        self.assertTrue(self.accept(f,"The door is open","Drzwi są już otwarte.",0).text)
        self.assertTrue(self.accept(f,"Take a look here","Spójrz na to tutaj.",2).text)
        for t in range(4,100,4):
            self.assertFalse(self.accept(f,"The door is open","Drzwi są już otwarte",t).text)
            self.assertFalse(self.accept(f,"Take a look here","Spójrz na to tutaj",t+2).text)
    def test_short_resumes_after_different_phrase(self):
        f=VoiceRepeatFilter()
        self.assertTrue(self.accept(f,"Yes","Tak",0).text)
        self.assertFalse(self.accept(f,"yes","TAK!",2).text)
        self.assertTrue(self.accept(f,"No","Nie",4).text)
        self.assertTrue(self.accept(f,"Yes","Tak",6).text)
    def test_changed_numbers_and_negation_not_muted(self):
        f=VoiceRepeatFilter()
        for i,text in enumerate(("Mam 20 złotych.","Mam 21 złotych.","Nie mam 21 złotych.","Mam 21 zlotych.")):
            self.assertTrue(self.accept(f,text,text,i).text)
    def test_reverse_echo_only_if_enabled(self):
        f=VoiceRepeatFilter()
        self.assertTrue(self.accept(f,"Open the door now","Otwórz teraz drzwi",0).text)
        d=self.accept(f,"Otwórz teraz drzwi","Open the door now",2,"pl","en",True)
        self.assertEqual(d.reason,"echo")
        self.assertTrue(self.accept(f,"Otwórz teraz drzwi","Open the door now",4,"pl","en",False).text)
    def test_short_reverse_exchange_not_echo(self):
        f=VoiceRepeatFilter()
        self.accept(f,"No","Nie",0)
        self.assertTrue(self.accept(f,"Nie","No",1,"pl","en",True).text)
    def test_repeated_blocks_and_new_information(self):
        self.assertEqual(collapse_blocks("Dziękuję za oglądanie. Dziękuję za oglądanie. Dziękuję za oglądanie. Ale teraz coś nowego."),"Dziękuję za oglądanie. Ale teraz coś nowego.")
        self.assertEqual(collapse_blocks("Thank you. Thank you. Thank you."),"Thank you.")
        self.assertEqual(collapse_blocks("Tak, tak."),"Tak, tak.")
        self.assertEqual(collapse_blocks("one one one one."),"one")
        self.assertEqual(collapse_blocks("Mam 20 zł. Mam 21 zł."),"Mam 20 zł. Mam 21 zł.")
        f=VoiceRepeatFilter()
        d=self.accept(f,"Thanks","Dziękuję za uwagę. Dziękuję za uwagę. Nowa informacja.",1)
        self.assertTrue(d.trimmed)
        self.assertEqual(d.text,"Dziękuję za uwagę. Nowa informacja.")
    def test_queue_rejection_does_not_mark_read(self):
        f=VoiceRepeatFilter()
        d=f.check("hello there","Witaj tutaj","en","pl",0)
        self.assertTrue(d.text)
        self.assertTrue(f.check("hello there","Witaj tutaj","en","pl",1).text)
    def test_bounded_and_reset(self):
        f=VoiceRepeatFilter()
        for i in range(100):self.accept(f,str(i),f"Nowa informacja {i}",1)
        self.assertLessEqual(len(f.history),MAX_RECENT)
        f.clear();self.assertTrue(self.accept(f,"new","Nowa informacja 99",2).text)
    def test_live_caption_retains_duplicates_history_and_resumes(self):
        for profile in (CONTINUOUS,CLASSIC):
            app=Mock()
            cfg={"speed_profile":profile,"source_input":"Dźwięk komputera (WASAPI)","read":True,"volume":1.0,"speech_rate":225,"suppress_repeats":True}
            app.config.return_value=cfg;app.rows=[];app.overlay=None;app.speaking=False
            app.speaker.say.return_value=True
            session=SimpleNamespace(c=cfg,repeat_filter=VoiceRepeatFilter(),queued_voice=0,paused=threading.Event(),resume=Mock(),should_guard=lambda:profile==CLASSIC,pause=Mock())
            app.session=session
            LiveLingo.caption(app,session,"Look over there","Spójrz tam w lewo", "en","pl",0,2,False)
            # Simulate completion of the first utterance / worker pause.
            app.speaking=False;session.paused.set()
            LiveLingo.caption(app,session,"Look over there","Spójrz tam w lewo!", "en","pl",2,4,False)
            self.assertEqual(app.speaker.say.call_count,1)
            self.assertEqual(len(app.rows),2)
            self.assertEqual(app.rows[1]["translated"],"Spójrz tam w lewo!")
            session.resume.assert_called_once()
            self.assertIn("Anty-pętla",app.repeat_notice.set.call_args.args[0])
            # Opt out: preserve every spoken phrase exactly, including intentional repeats.
            cfg["suppress_repeats"]=False
            LiveLingo.caption(app,session,"Look over there","Spójrz tam w lewo!", "en","pl",4,6,False)
            self.assertEqual(app.speaker.say.call_count,2)

if __name__=="__main__":unittest.main()
