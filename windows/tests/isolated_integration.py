"""Windows-only check: compile/launch native binary, and verify process separation
with two peer audio producers when a WASAPI render endpoint exists."""
from pathlib import Path
import math,os,subprocess,sys,tempfile,time,wave
from array import array
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import isolated_audio as iso

def tone(path,freq):
    with wave.open(str(path),"wb") as w:
        w.setparams((2,2,44100,0,"NONE","not compressed"))
        mono=[int(9500*math.sin(2*math.pi*freq*i/44100)) for i in range(44100*4)]
        frames=array("h",(x for v in mono for x in (v,v)))
        w.writeframes(frames.tobytes())

def producer(path,flag):
    for _ in range(200):
        if Path(flag).exists():break
        time.sleep(.05)
    iso.play_wave(path)

if len(sys.argv)>1 and sys.argv[1]=="producer":
    producer(sys.argv[2],sys.argv[3]);sys.exit(0)

assert "PCM44100" in subprocess.check_output([str(iso.HELPER),"--version"],text=True)
print("Native executable starts OK",flush=True)
# Exercise real SAPI file synthesis if a local English voice is installed.
try:
    import pyttsx3
    engine=pyttsx3.init("sapi5")
    voices=engine.getProperty("voices") or []
    voice=next((v for v in voices if any(x in (str(v.id)+" "+str(v.name)).lower() for x in ("english","david","zira","en-us"))),None)
except Exception as exc:
    voice=None
    print("SAPI initialization unavailable:",exc,flush=True)
if voice is None:
    print("SKIP real voice synthesis: no English SAPI voice on CI runner",flush=True)
else:
    from unittest.mock import patch
    engine.setProperty("voice",voice.id)
    def verify_voice(path,valid):
        with wave.open(str(path),"rb") as f:
            assert f.getnframes()>1000,"SAPI produced empty or truncated audio"
            print("Local SAPI voice generated",f.getnframes(),"PCM frames",flush=True)
    with patch.object(iso,"play_wave",side_effect=verify_voice) as play:
        iso.render_voice("This is a live translation test.",voice.id,1,200,lambda:True)
        play.assert_called_once()
import sounddevice as sd
try:iso.wasapi_output(sd)
except RuntimeError:
    print("SKIP hardware loopback: CI runner has no WASAPI playback endpoint",flush=True)
    sys.exit(0)

# Two independent producer processes. Exclude one producer tree, not the other.
with tempfile.TemporaryDirectory() as temp:
    tmp=Path(temp);a=tmp/"excluded.wav";b=tmp/"included.wav";flag=tmp/"go"
    tone(a,440);tone(b,880)
    ps=[subprocess.Popen([sys.executable,__file__,"producer",str(p),str(flag)],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for p in (a,b)]
    relay=None
    try:
        relay=subprocess.Popen([str(iso.HELPER),"capture",str(ps[0].pid)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        # Native header readiness and bounded sample collection: readers never
        # wait forever even if an endpoint or driver stops responding.
        import threading
        chunks=[]
        def collect():
            chunks.append(iso.read_exact(relay.stdout,len(iso.HEADER)))
            if chunks[0]==iso.HEADER:
                flag.touch()
                chunks.append(iso.read_exact(relay.stdout,44100*4*5))
        t=threading.Thread(target=collect,daemon=True);t.start();t.join(18)
        if t.is_alive():relay.terminate();t.join(3);raise AssertionError("Native capture timed out")
        if not chunks or chunks[0]!=iso.HEADER:
            relay.terminate() if relay.poll() is None else None
            _,error=relay.communicate(timeout=5)
            raise AssertionError("Activation failed: "+error.decode(errors="replace"))
        for p in ps:
            _,err=p.communicate(timeout=12)
            assert p.returncode==0,err.decode(errors="replace")
        import numpy as np
        mono=np.frombuffer(chunks[1],dtype="<i2").astype(float).reshape(-1,2).mean(axis=1)
        assert len(mono)>=44100,"No sufficient PCM captured"
        def amplitude(f):return abs(np.dot(mono,np.exp(-2j*np.pi*f*np.arange(len(mono))/44100)))*2/len(mono)
        excluded,included=amplitude(440),amplitude(880)
        print(f"Process loopback: excluded 440Hz={excluded:.1f}, peer 880Hz={included:.1f}",flush=True)
        assert included>300 and included>max(1,excluded)*8,"Did not isolate the excluded process"
        print("Real process audio isolation verified",flush=True)
    finally:
        if relay and relay.poll() is None:relay.terminate();relay.wait(timeout=5)
        for p in ps:
            if p.poll() is None:p.terminate();p.wait(timeout=5)
