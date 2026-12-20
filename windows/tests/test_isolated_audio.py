import io,os,struct,sys,tempfile,threading,unittest,wave
from pathlib import Path
from unittest.mock import Mock,MagicMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import isolated_audio as iso
from fast_speech import CLASSIC,CONTINUOUS,TURBO,isolated_system_audio,read_allowed,guard_voice

class FakeProcess:
    def __init__(self,body):
        self.stdout=io.BytesIO(body);self.stderr=io.BytesIO(b"")
        self.code=None
    def poll(self):return self.code
    def terminate(self):self.code=0
    def wait(self,timeout):self.code=0;return self.code
    def kill(self):self.code=-9

class AudioTests(unittest.TestCase):
    def test_isolated_mode_only(self):
        for speed in (TURBO,CLASSIC,CONTINUOUS):
            cfg={"speed_profile":speed,"source_input":"Dźwięk komputera (WASAPI)"}
            self.assertEqual(isolated_system_audio(cfg),speed==CONTINUOUS)
            self.assertTrue(read_allowed(cfg,{"read":True}))
            self.assertEqual(guard_voice(cfg),speed!=CONTINUOUS)
    def test_resampler_fragmentation(self):
        src=struct.pack("<hh",1000,3000)*44100
        full=iso.StereoResampler().feed(src)
        fragmented=iso.StereoResampler();pieces=[]
        for i in range(0,len(src),997):pieces.extend(fragmented.feed(src[i:i+997]))
        self.assertEqual(full,pieces)
        self.assertEqual(len(full),10)
        self.assertEqual(b"".join(full),struct.pack("<h",2000)*16000)
    def test_helper_excludes_current_process_and_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            exe=Path(folder)/"audio.exe";exe.touch()
            fake=FakeProcess(iso.HEADER+struct.pack("<hh",200,200)*4410)
            spawn=Mock(return_value=fake);stop=threading.Event()
            backend=iso.ProcessLoopback(exe,spawn=spawn)
            received=[]
            def emit(pcm):received.append(pcm);stop.set()
            backend.run(emit,stop)
            self.assertEqual(spawn.call_args.args[0],[str(exe),"capture",str(os.getpid())])
            self.assertEqual(received,[struct.pack("<h",200)*1600]);self.assertEqual(fake.poll(),0)
    def test_bad_header_no_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            exe=Path(folder)/"audio.exe";exe.touch()
            backend=iso.ProcessLoopback(exe,spawn=Mock(return_value=FakeProcess(b"ERR")))
            with self.assertRaisesRegex(RuntimeError,"izolowanego nasłuchu"):backend.run(lambda pcm:None,threading.Event())
    def test_wave_uses_wasapi(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"voice.wav"
            with wave.open(str(p),"wb") as w:w.setparams((1,2,16000,0,"NONE","not compressed"));w.writeframes(b"\x00\x01"*1600)
            sd=MagicMock();sd.query_hostapis.return_value=[{"name":"MME","default_output_device":1},{"name":"Windows WASAPI","default_output_device":7}]
            stream=sd.RawOutputStream.return_value.__enter__.return_value
            iso.play_wave(p,sd=sd)
            self.assertEqual(sd.RawOutputStream.call_args.kwargs["device"],7)
            self.assertEqual(b"".join(x.args[0] for x in stream.write.call_args_list),b"\x00\x01"*1600)
    def test_sapi_synchronous_stream(self):
        client=Mock();voice,token,stream=Mock(),Mock(),Mock()
        client.CreateObject.side_effect=[voice,token,stream]
        iso.sapi_wave("voice.wav","Hello","local-token",.9,225,client)
        token.SetId.assert_called_once_with("local-token")
        stream.Open.assert_called_once_with("voice.wav",3,False)
        self.assertEqual(voice.AudioOutputStream,stream)
        voice.Speak.assert_called_once_with("Hello",16)
        stream.Close.assert_called_once()
    def test_sapi_renders_file_not_external_playback(self):
        with patch.object(iso,"sapi_wave") as synth,patch.object(iso,"play_wave") as play:
            iso.render_voice("Hello","voice-token",1,200,lambda:True)
            synth.assert_called_once();play.assert_called_once()
            self.assertEqual(synth.call_args.args[1:],("Hello","voice-token",1,200))
            self.assertFalse(Path(play.call_args.args[0]).exists())

if __name__=="__main__":unittest.main()
