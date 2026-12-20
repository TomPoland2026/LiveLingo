"""Shared desktop audio, settings, translation and GUI utilities. Python 3.12 x64."""
from __future__ import annotations
import audioop
import json
import os
import queue
import re
import threading
import time
import unicodedata
import webbrowser
from collections import deque
from voice_queue import VoiceQueue
from isolated_audio import ProcessLoopback,render_voice
from pathlib import Path
from tkinter import ttk
import tkinter as tk

RATE = 16000
FRAME = 1600
BG="#101820"; PANEL="#182632"; FIELD="#203542"; BORDER="#304854"; FG="#e9f2f6"; MUTED="#a2bac5"; ACCENT="#75e0df"; DARK="#0d282c"; ERROR="#ffb5a7"
LANGUAGES={"pl":"Polski","en":"Angielski","es":"Hiszpański","de":"Niemiecki","fr":"Francuski","it":"Włoski","pt":"Portugalski","uk":"Ukraiński","ru":"Rosyjski","cs":"Czeski","sk":"Słowacki","nl":"Niderlandzki","sv":"Szwedzki","da":"Duński","no":"Norweski","fi":"Fiński","tr":"Turecki","ja":"Japoński","zh":"Chiński","ko":"Koreański","ar":"Arabski"}
def normalize(text):
    return re.sub(r"[^\w]+"," ",''.join(c for c in unicodedata.normalize("NFD",str(text).lower().replace("ł","l")) if unicodedata.category(c)!="Mn"),flags=re.UNICODE).strip()

def clip(value, lo, hi):
    return max(lo,min(hi,value))

def data_dir(app):
    base=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local"/"share")
    path=base/"TorsteinApps"/app
    path.mkdir(parents=True,exist_ok=True)
    return path

class Settings:
    def __init__(self,path,defaults):
        self.path=Path(path);self.values=dict(defaults)
        try:
            v=json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(v,dict): self.values.update(v)
        except (OSError,ValueError):pass
    def save(self,**values):
        self.values.update(values)
        atomic_json(self.path,self.values)

def atomic_json(path,values):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding="utf-8");temp.replace(path)

def rich_style(root):
    root.configure(bg=BG);root.option_add("*Font",("Segoe UI",10));root.option_add("*TCombobox*Listbox.background",FIELD);root.option_add("*TCombobox*Listbox.foreground",FG)
    style=ttk.Style(root);style.theme_use("clam")
    style.configure(".",background=BG,foreground=FG,font=("Segoe UI",10),bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER)
    style.configure("TFrame",background=BG)
    style.configure("Panel.TFrame",background=PANEL)
    style.configure("TLabel",background=BG,foreground=FG)
    style.configure("Panel.TLabel",background=PANEL,foreground=FG)
    style.configure("Muted.TLabel",background=BG,foreground=MUTED,font=("Segoe UI",9))
    style.configure("PanelMuted.TLabel",background=PANEL,foreground=MUTED,font=("Segoe UI",9))
    style.configure("Header.TLabel",font=("Segoe UI",22,"bold"),foreground=ACCENT,background=BG)
    style.configure("Title.TLabel",font=("Segoe UI",13,"bold"),foreground=FG,background=BG)
    style.configure("PanelTitle.TLabel",font=("Segoe UI",12,"bold"),foreground=FG,background=PANEL)
    style.configure("TButton",background=FIELD,foreground=FG,borderwidth=1,padding=(11,8))
    style.map("TButton",background=[("active",BORDER),("disabled",PANEL)],foreground=[("disabled",MUTED)])
    style.configure("Accent.TButton",background=ACCENT,foreground=DARK,borderwidth=0,font=("Segoe UI",10,"bold"),padding=(13,9))
    style.map("Accent.TButton",background=[("active","#9decea"),("disabled",FIELD)],foreground=[("disabled",MUTED)])
    style.configure("TEntry",fieldbackground=FIELD,foreground=FG,insertcolor=FG,padding=7,bordercolor=BORDER)
    style.configure("TCombobox",fieldbackground=FIELD,background=FIELD,foreground=FG,padding=5,arrowcolor=FG)
    style.map("TCombobox",fieldbackground=[("readonly",FIELD)],foreground=[("readonly",FG)],selectbackground=[("readonly",FIELD)],selectforeground=[("readonly",FG)])
    style.configure("TCheckbutton",background=BG,foreground=FG,indicatorcolor=FIELD,padding=3)
    style.map("TCheckbutton",background=[("active",BG)],indicatorcolor=[("selected",ACCENT)])
    style.configure("Horizontal.TScale",background=BG,troughcolor=FIELD,sliderlength=22)
    style.configure("TProgressbar",background=ACCENT,troughcolor=FIELD)
    style.configure("TLabelframe",background=BG,foreground=FG,bordercolor=BORDER)
    style.configure("TLabelframe.Label",background=BG,foreground=MUTED)
    style.configure("TNotebook",background=BG,borderwidth=0)
    style.configure("TNotebook.Tab",background=FIELD,foreground=FG,padding=(13,8))
    style.map("TNotebook.Tab",background=[("selected",PANEL)],foreground=[("selected",ACCENT)])
    return style

def text_widget(parent, **kw):
    opts=dict(bg=PANEL,fg=FG,insertbackground=ACCENT,selectbackground=BORDER,selectforeground=FG,relief="flat",bd=0,padx=12,pady=10,wrap="word",font=("Segoe UI",11))
    opts.update(kw);return tk.Text(parent,**opts)

class UiBus:
    def __init__(self,root):
        self.root=root;self.queue=queue.Queue();self.running=True;root.after(30,self._pump)
    def post(self,fn,*args):
        if self.running:self.queue.put((fn,args))
    def _pump(self):
        if not self.running:return
        for _ in range(80):
            try:fn,args=self.queue.get_nowait()
            except queue.Empty:break
            try:fn(*args)
            except Exception:
                import traceback;traceback.print_exc()
        if self.running:self.root.after(30,self._pump)
    def close(self):self.running=False

def worker(fn,*args):
    t=threading.Thread(target=fn,args=args,daemon=True);t.start();return t

def open_link(url):
    if re.match(r"^https?://",str(url),re.I):webbrowser.open(url)

def http_session():
    import requests
    s=requests.Session()
    s.headers.update({"User-Agent":"TorsteinApps/1.0 (desktop assistant; user-initiated requests)","Accept-Language":"pl,en;q=0.8"})
    return s

def split_text(text,n=400):
    parts=[];text=text.strip()
    while len(text)>n:
        idx=max(text.rfind(" ",0,n),text.rfind("\n",0,n))
        if idx<n//2:idx=n
        parts.append(text[:idx].strip());text=text[idx:].strip()
    if text:parts.append(text)
    return parts

def translate(text,source,target,session=None):
    """Text-only translation via public online services, no audio upload. Raises on failure."""
    text=text.strip()
    if not text or source==target:return text
    s=session or http_session();results=[]
    for part in split_text(text,400):
        try:
            r=s.get("https://translate.googleapis.com/translate_a/single",params={"client":"gtx","sl":source,"tl":target,"dt":"t","q":part},timeout=(8,18));r.raise_for_status()
            data=r.json();translated="".join(str(x[0]) for x in data[0] if isinstance(x,list) and x and x[0])
            if not translated.strip():raise ValueError("Pusta odpowiedź")
        except Exception as first:
            # MyMemory requires a known source and has free-tier limits.
            if source=="auto":raise RuntimeError("Usługa tłumaczenia online jest niedostępna.") from first
            try:
                r=s.get("https://api.mymemory.translated.net/get",params={"q":part,"langpair":source+"|"+target},timeout=(8,18));r.raise_for_status()
                data=r.json();translated=data.get("responseData",{}).get("translatedText","")
                if int(data.get("responseStatus",0))!=200 or not translated.strip() or "MYMEMORY WARNING" in translated.upper():raise ValueError("Limit usługi")
            except Exception as second:raise RuntimeError("Nie udało się przetłumaczyć tekstu. Sprawdź Internet lub limity usługi.") from second
        results.append(translated)
    return " ".join(results)

class Speaker:
    """Serial local speech synthesis; callbacks are dispatched on the UI event queue."""
    def __init__(self,bus,report):
        self.bus=bus;self.report=report;self.jobs=VoiceQueue();self.closed=False;worker(self._run)
    def say(self,text,lang="pl",volume=1.0,rate=175,done=None,ordered=False,isolated=False):
        return self.jobs.put((str(text),lang,volume,rate,done,isolated),ordered)
    def cancel(self):
        self.jobs.cancel()
        # A current SAPI utterance can finish; pending work is discarded.
    def close(self):
        self.closed=True;self.jobs.close()
    def _run(self):
        engine=None
        while not self.closed:
            job=self.jobs.get()
            if job is None:break
            serial,(text,lang,volume,rate,done,isolated)=job
            if not self.jobs.valid(serial):continue
            failure=None
            try:
                if engine is None:
                    import pyttsx3
                    engine=pyttsx3.init("sapi5" if os.name=="nt" else None)
                voices=engine.getProperty("voices") or []
                # SAPI voices expose language LCID or language fragment in tokens.
                markers={"pl":("polish","polski","pl-pl","0415","microsoft paulina","microsoft adam"),"en":("english","en-us","en-gb","0409","0809","microsoft david","microsoft zira"),"es":("spanish","es-es","0c0a","040a"),"de":("german","de-de","0407"),"fr":("french","fr-fr","040c"),"it":("italian","it-it","0410"),"pt":("portuguese","pt-br","pt-pt","0416","0816"),"uk":("ukrainian","uk-ua","0422"),"ru":("russian","ru-ru","0419"),"cs":("czech","cs-cz","0405"),"ja":("japanese","ja-jp","0411"),"zh":("chinese","zh-cn","0804")}
                keys=markers.get(lang,(lang+"-",LANGUAGES.get(lang,lang).lower()))
                choice=None
                for voice in voices:
                    info=(str(voice.id)+" "+str(voice.name)+" "+str(getattr(voice,"languages",[]))).lower()
                    if any(k in info for k in keys) or re.search(r"\b"+re.escape(lang)+r"\b",info):
                        choice=voice;break
                if choice:
                    if not isolated:engine.setProperty("voice",choice.id)
                else:
                    failure="Brak zainstalowanego głosu "+LANGUAGES.get(lang,lang)+". Dodaj głos w ustawieniach mowy Windows."
                    # Never synthesize in an unrelated language.
                    continue
                if not isolated:
                    engine.setProperty("volume",clip(float(volume),0,1));engine.setProperty("rate",int(clip(rate,100,260)))
                # Do not read source URLs, Wikipedia numeric citations or directional controls.
                cleaned=re.sub(r"https?://\S+","",text)
                cleaned=re.sub(r"\[\s*\d+(?:\s*[,–-]\s*\d+)*\s*\]","",cleaned)
                cleaned="".join(ch for ch in cleaned if unicodedata.category(ch)!="Cf")
                if cleaned.strip():
                    if isolated:render_voice(cleaned[:6000],choice.id,volume,rate,lambda:self.jobs.valid(serial))
                    else:engine.say(cleaned[:6000]);engine.runAndWait()
            except Exception as e:
                failure="Synteza mowy niedostępna: "+str(e)[:180];engine=None
            finally:
                if done and self.jobs.valid(serial):self.bus.post(lambda d=done,g=serial:d() if self.jobs.valid(g) else None)
                if failure and self.jobs.valid(serial):self.bus.post(self.report,failure)

def list_microphones():
    try:
        import sounddevice as sd
        result=[]
        for i,d in enumerate(sd.query_devices()):
            if d["max_input_channels"]>0:result.append((f'{i} · {d["name"]}',i))
        return result
    except Exception:return []

class AudioCapture:
    """PCM 16k mono. System audio uses default WASAPI playback loopback on Windows."""
    def __init__(self,device=None,loopback=False,buffer_frames=60,isolated=False):
        self.device=device;self.loopback=loopback;self.frames=queue.Queue(maxsize=buffer_frames);self.dropped_frames=0;self.stop_event=threading.Event();self.paused=threading.Event();self.error=None;self.thread=None;self.isolated=bool(loopback and isolated);self.process_loopback=ProcessLoopback() if self.isolated else None
    def start(self):
        self.thread=worker(self._run)
    def flush(self):
        while True:
            try:self.frames.get_nowait()
            except queue.Empty:break
    def pause(self):
        self.paused.set();self.flush()
    def resume(self):
        self.flush();self.paused.clear()
    def stop(self):
        self.stop_event.set();self.flush()
        if self.process_loopback:self.process_loopback.close()
    def _put(self,raw):
        if self.paused.is_set() or self.stop_event.is_set():return
        try:self.frames.put_nowait((raw,time.monotonic()))
        except queue.Full:
            self.dropped_frames+=1
            try:self.frames.get_nowait();self.frames.put_nowait((raw,time.monotonic()))
            except (queue.Empty,queue.Full):pass
    def _run(self):
        try:
            if self.isolated:
                self.process_loopback.run(self._put,self.stop_event)
            elif self.loopback:
                if os.name!="nt":raise RuntimeError("Przechwytywanie dźwięku komputera jest dostępne w Windows.")
                import soundcard as sc
                import numpy as np
                speaker=sc.default_speaker()
                if speaker is None:raise RuntimeError("Nie znaleziono domyślnego wyjścia audio.")
                mic=sc.get_microphone(id=str(speaker.id),include_loopback=True)
                if mic is None:raise RuntimeError("Wybrany sterownik nie obsługuje loopback.")
                with mic.recorder(samplerate=48000,blocksize=4800) as recorder:
                    while not self.stop_event.is_set():
                        arr=recorder.record(numframes=4800)
                        if arr is None or not len(arr):continue
                        if arr.ndim>1:arr=arr.mean(axis=1)
                        # 48k -> 16k using anti-aliasing by block averaging.
                        arr=arr[:(len(arr)//3)*3].reshape(-1,3).mean(axis=1)
                        self._put((np.clip(arr,-1,1)*32767).astype("<i2").tobytes())
            else:
                import sounddevice as sd
                rate=RATE
                try:sd.check_input_settings(device=self.device,channels=1,dtype="int16",samplerate=RATE)
                except Exception:rate=int(sd.query_devices(self.device,"input")["default_samplerate"])
                state=None;buffer=bytearray()
                with sd.RawInputStream(device=self.device,channels=1,dtype="int16",samplerate=rate,blocksize=max(160,int(rate/10))) as stream:
                    while not self.stop_event.is_set():
                        block,_=stream.read(max(160,int(rate/10)));pcm=bytes(block)
                        if rate!=RATE:pcm,state=audioop.ratecv(pcm,2,1,rate,RATE,state)
                        buffer.extend(pcm)
                        while len(buffer)>=FRAME*2:
                            out=bytes(buffer[:FRAME*2]);del buffer[:FRAME*2];self._put(out)
        except Exception as e:self.error=str(e);self.stop_event.set()

def amplify(pcm,gain):
    if not pcm:return pcm
    peak=audioop.max(pcm,2)
    return audioop.mul(pcm,2,min(float(gain),30000/max(1,peak)))

class Segmenter:
    """Bounded, in-memory phrase buffer. Energy threshold adapts to quiet ambient audio."""
    def __init__(self,gain=2.5,sensitivity=85,silence=.7,max_seconds=8):
        self.gain=float(gain);self.sensitivity=float(sensitivity);self.silence_frames=max(3,int(silence*10));self.max_frames=max(15,int(max_seconds*10));self.noise=10.0;self.reset()
    def reset(self):
        self.pre=deque(maxlen=3);self.audio=[];self.quiet=0;self.active=0;self.start=None
    def feed(self,pcm,stamp):
        if not pcm:return None,0
        rms=audioop.rms(pcm,2);level=min(100,int(rms*100/3500))
        thresh=260-228*min(self.sensitivity,85)/100
        if self.sensitivity>85:thresh=66.2-(66.2-16)*(self.sensitivity-85)/15
        threshold=max(thresh,self.noise*(1.15 if self.sensitivity>=95 else 1.65))
        heard=rms>=threshold
        if not self.audio and not heard:self.noise=.96*self.noise+.04*min(rms,350)
        if not self.audio:
            self.pre.append((pcm,stamp))
            if not heard:return None,level
            self.start=self.pre[0][1]-.1;self.audio=[x[0] for x in self.pre];self.active=1;self.quiet=0;self.pre.clear()
        else:
            self.audio.append(pcm)
            if heard:self.active+=1;self.quiet=0
            else:self.quiet+=1
        if len(self.audio)>=self.max_frames or self.quiet>=self.silence_frames:
            result=None
            if self.active>=2:
                raw=b"".join(amplify(x,self.gain) for x in self.audio)
                end=max(self.start+.2,stamp-self.quiet*.1+.1)
                result=(raw,self.start,end,self.active)
            self.reset();return result,level
        return None,level
