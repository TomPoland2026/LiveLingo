"""Private process loopback and local SAPI-to-PCM playback on Windows.
No device-wide fallback while continuous voice is enabled.
"""
from __future__ import annotations
import audioop
import os
from pathlib import Path
import subprocess
import threading
import tempfile
import wave

HELPER=Path(__file__).resolve().parent/"native"/"LiveLingoAudio.exe"
HEADER=b"LLPCM1\n"
NATIVE_RATE=44100
INPUT_BLOCK=4410*4
OUTPUT_BLOCK=3200

class StereoResampler:
    def __init__(self):
        self.state=None;self.raw=bytearray();self.output=bytearray()
    def feed(self,data):
        self.raw.extend(data)
        size=len(self.raw)//4*4
        if not size:return []
        mono=audioop.tomono(bytes(self.raw[:size]),2,.5,.5);del self.raw[:size]
        pcm,self.state=audioop.ratecv(mono,2,1,NATIVE_RATE,16000,self.state)
        self.output.extend(pcm);blocks=[]
        while len(self.output)>=OUTPUT_BLOCK:
            blocks.append(bytes(self.output[:OUTPUT_BLOCK]));del self.output[:OUTPUT_BLOCK]
        return blocks

def read_exact(stream,n):
    value=bytearray()
    while len(value)<n:
        part=stream.read(n-len(value))
        if not part:break
        value.extend(part)
    return bytes(value)

class ProcessLoopback:
    def __init__(self,helper=HELPER,pid=None,spawn=subprocess.Popen):
        self.helper=Path(helper);self.pid=pid or os.getpid();self.spawn=spawn
        self.proc=None;self.closed=threading.Event();self.lock=threading.Lock()
    def close(self):
        self.closed.set()
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                try:self.proc.terminate()
                except OSError:pass
    def _error(self,process,stage):
        if process.poll() is None:
            try:process.terminate()
            except OSError:pass
        try:process.wait(timeout=3)
        except subprocess.TimeoutExpired:pass
        try:detail=process.stderr.read(2048).decode("utf-8","replace").strip() if process.poll() is not None else ""
        except (OSError,ValueError):detail=""
        return RuntimeError(f"{stage}. Wymagany Windows 11 i gotowy moduł audio. {detail}".strip())
    def run(self,emit,stop):
        if not self.helper.is_file():raise RuntimeError("Brak native/LiveLingoAudio.exe. Pobierz pełny pakiet LiveLingo 1.5 z GitHuba.")
        with self.lock:
            if self.closed.is_set() or stop.is_set():return
            process=self.spawn([str(self.helper),"capture",str(self.pid)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            self.proc=process
        # The native activation itself times out after 10 s. This also covers a
        # stuck driver Initialize/Start or a broken executable.
        timer=threading.Timer(18,self.close);timer.daemon=True;timer.start()
        try:
            header=read_exact(process.stdout,len(HEADER));timer.cancel()
            if header!=HEADER:
                if stop.is_set():return
                raise self._error(process,"Nie można uruchomić izolowanego nasłuchu")
            converter=StereoResampler()
            while not stop.is_set() and not self.closed.is_set():
                raw=read_exact(process.stdout,INPUT_BLOCK)
                if not raw:
                    if stop.is_set() or self.closed.is_set():break
                    raise self._error(process,"Przechwytywanie dźwięku zostało przerwane")
                for block in converter.feed(raw):
                    if stop.is_set() or self.closed.is_set():break
                    emit(block)
        finally:
            timer.cancel();self.close()
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:process.kill();process.wait(timeout=2)
                except (OSError,subprocess.TimeoutExpired):pass
            for stream in (process.stdout,process.stderr):
                if stream is not None:stream.close()

def wasapi_output(sd):
    for api in sd.query_hostapis():
        if "WASAPI" in api["name"].upper() and api["default_output_device"]>=0:
            return api["default_output_device"]
    raise RuntimeError("Nie znaleziono wyjścia WASAPI dla lektora.")

def play_wave(path,valid=lambda:True,sd=None):
    if sd is None:import sounddevice as sd
    with wave.open(str(path),"rb") as reader:
        channels=reader.getnchannels();rate=reader.getframerate();width=reader.getsampwidth()
        if reader.getnframes()==0:raise RuntimeError("Systemowy lektor utworzył pusty plik WAV.")
        if width not in (1,2,3,4) or channels not in (1,2):raise RuntimeError("Nieobsługiwany format głosu WAV.")
        device=wasapi_output(sd)
        dtype={1:"uint8",2:"int16",3:"int24",4:"int32"}[width]
        if not valid():return
        with sd.RawOutputStream(device=device,samplerate=rate,channels=channels,dtype=dtype,blocksize=0,extra_settings=sd.WasapiSettings(auto_convert=True)) as output:
            while valid():
                raw=reader.readframes(max(1,rate//20))
                if not raw:break
                output.write(raw)
            if not valid():output.abort()

def sapi_wave(path,text,voice_id,volume,rate,client=None):
    """SAPI writes PCM synchronously, avoiding pyttsx3's async file-save race."""
    if client is None:from comtypes import client
    voice=client.CreateObject("SAPI.SpVoice")
    token=client.CreateObject("SAPI.SpObjectToken")
    token.SetId(str(voice_id))
    voice.Voice=token
    voice.Volume=max(0,min(100,round(float(volume)*100)))
    voice.Rate=max(-10,min(10,round((float(rate)-175)/20)))
    stream=client.CreateObject("SAPI.SpFileStream")
    # SAFT22kHz16BitMono; SSFMCreateForWrite; SVSFIsNotXML (synchronous).
    stream.Format.Type=22
    stream.Open(str(path),3,False)
    try:
        voice.AudioOutputStream=stream
        voice.Speak(text,16)
    finally:
        # Speak without the async flag has returned. Close finalizes WAV.
        stream.Close()

def render_voice(text,voice_id,volume,rate,valid):
    # SAPI is redirected to a local WAV first. PortAudio/WASAPI playback is
    # then created by the very Python process excluded from capture.
    if not valid():return
    with tempfile.TemporaryDirectory(prefix="LiveLingoVoice-") as folder:
        path=Path(folder)/"voice.wav"
        sapi_wave(path,text,voice_id,volume,rate)
        if valid():play_wave(path,valid)
