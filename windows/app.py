"""LiveLingo desktop: local multilingual ASR, text translation and floating captions."""
from __future__ import annotations
import json,os,queue,threading,time
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from common import *
from lingo import route,make_srt
from subtitle_tools import SubtitleTools
from offline_translation import TranslationEngine,ONLINE,OFFLINE,MODES
from fast_speech import SpeechPipeline,phrase_limits,guard_voice,TURBO,CLASSIC,CONTINUOUS,SPEEDS,continuous,continuous_voice_allowed,read_allowed,isolated_system_audio
from repeat_filter import VoiceRepeatFilter

ROOT=data_dir("LiveLingo")
MODEL_ROOT=ROOT/"models"
CODES=list(LANGUAGES)
LANG_OPTIONS=[f"{LANGUAGES[c]} ({c})" for c in CODES]
def lang_code(label):
    import re
    m=re.search(r"\(([a-z]+)\)$",label)
    return m[1] if m else "en"
def lang_label(code):return f"{LANGUAGES.get(code,code)} ({code})"

class CaptionWindow:
    def __init__(self,root,config):
        self.window=tk.Toplevel(root);self.window.title("LiveLingo • Napisy");self.window.configure(bg="#10171c");self.window.attributes("-topmost",True);self.window.geometry("860x168+90+650");self.window.minsize(360,100)
        self.original=tk.Label(self.window,text="",bg="#10171c",fg="#b3c9cf",font=("Segoe UI",13),wraplength=810,justify="center");self.original.pack(fill="x",padx=20,pady=(10,0))
        self.translation=tk.Label(self.window,text="Oczekiwanie na mowę…",bg="#10171c",fg="#ffffff",font=("Segoe UI",22,"bold"),wraplength=810,justify="center");self.translation.pack(fill="both",expand=True,padx=20,pady=8)
        self.window.bind("<Configure>",lambda e:self.resize())
        self.window.protocol("WM_DELETE_WINDOW",self.window.withdraw);self.update_style(config)
    def resize(self):
        try:
            w=max(250,self.window.winfo_width()-40);self.original.configure(wraplength=w);self.translation.configure(wraplength=w)
        except tk.TclError:pass
    def update_style(self,c):
        fs=int(c["font"]);self.translation.configure(font=("Segoe UI",fs,"bold"));self.original.configure(font=("Segoe UI",max(10,fs-8)))
        self.window.attributes("-topmost",bool(c["topmost"]))
    def show(self,c):
        self.update_style(c);self.window.deiconify();self.window.lift()
    def set(self,original,translated,c):
        self.update_style(c);self.original.configure(text=original if c["show_original"] else "");self.translation.configure(text=translated)
    def hide(self):self.window.withdraw()
    def close(self):self.window.destroy()

class LiveSession:
    def __init__(self,app,config):
        self.app=app;self.c=config;self.stop_event=threading.Event();self.paused=threading.Event();self.capture=None;self.epoch=0;self.started=time.monotonic();self.dropped_audio=0;self.dropped_text=0;self.queued_voice=0;self.repeat_filter=VoiceRepeatFilter()
    def emit(self,fn,*args):self.app.bus.post(fn,self,*args)
    def report(self,txt):self.emit(self.app.session_status,txt)
    def start(self):worker(self.run)
    def stop(self):
        self.stop_event.set()
        if self.capture:self.capture.stop()
    def pause(self):
        if self.paused.is_set():return
        self.paused.set();self.epoch+=1
        if self.capture:self.capture.pause()
    def resume(self):
        if not self.paused.is_set():return
        self.epoch+=1
        if self.capture:self.capture.resume()
        self.paused.clear()
    def should_guard(self):
        return guard_voice(self.c)
    def recognize(self,model,pcm,cfg):
        import numpy as np
        arr=np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768.0
        manual=cfg["source"] if not cfg["auto"] else None
        with self.app.asr_lock:
            if self.stop_event.is_set():return "",cfg["source"],cfg["target"]
            # Whisper's beam 1 and disabled previous-text conditioning keep inference short.
            segments,info=model.transcribe(arr,language=manual,task="transcribe",beam_size=1,temperature=0,condition_on_previous_text=False,vad_filter=False,no_speech_threshold=.6)
            text=" ".join(x.text.strip() for x in segments if x.text.strip()).strip()
        detected=getattr(info,"language",None) or cfg["source"]
        source,target=route(detected,cfg["source"],cfg["target"],cfg["auto"])
        return text,source,target
    def translate_segment(self,item,session):
        text,source,target,start,end=item
        if self.stop_event.is_set():return
        try:
            translated=self.app.translation.translate(text,source,target,self.c["translation_mode"],self.stop_event,session)
            error=False
        except Exception:translated="";error=True
        if self.stop_event.is_set():return
        cfg=self.app.language_snapshot()
        if read_allowed(self.c,cfg) and translated and self.should_guard():self.pause()
        self.emit(self.app.caption,text,translated,source,target,start-self.started,end-self.started,error)
    def run_fast(self,model):
        silence,segment=phrase_limits(self.c)
        seg=Segmenter(self.c["gain"],self.c["sensitivity"],silence,segment)
        session=http_session() if self.c["translation_mode"]==ONLINE else None
        def recognize(item):
            pcm,start,end,activity,cfg=item
            text,source,target=self.recognize(model,pcm,cfg)
            if not text or self.stop_event.is_set():return None
            self.emit(self.app.preview_source,text,source,target)
            return text,source,target,start,end
        def audio_drop(item):
            self.dropped_audio+=1
            self.report(f"Nasłuch: komputer nie nadąża, pominięto {self.dropped_audio} fragmentów audio. Wybierz model tiny.")
        def text_drop(item):
            self.dropped_text+=1
            text,source,target,start,end=item
            self.emit(self.app.record_skipped,text,source,target,start-self.started,end-self.started)
            self.report(f"Nasłuch: tłumaczenie nie nadąża, zachowano oryginał ({self.dropped_text}).")
        def failed(error):self.emit(self.app.session_error,str(error))
        pipeline=SpeechPipeline(self.stop_event,recognize,lambda item:self.translate_segment(item,session),audio_drop,text_drop,failed,audio_capacity=24 if continuous(self.c) else 4,text_capacity=48 if continuous(self.c) else 8)
        pipeline.start();last_epoch=self.epoch;last_meter=0;last_dropped=0
        try:
            # Segmentation keeps consuming audio while both model stages run concurrently.
            while not self.stop_event.is_set():
                if self.capture.error:raise RuntimeError(self.capture.error)
                if self.capture.dropped_frames!=last_dropped:
                    last_dropped=self.capture.dropped_frames;self.report(f"Przeciążenie wejścia audio: {last_dropped} pominiętych ramek. Wybierz model tiny.")
                if self.paused.is_set():self.stop_event.wait(.04);continue
                if last_epoch!=self.epoch:last_epoch=self.epoch;seg.reset()
                try:raw,stamp=self.capture.frames.get(timeout=.1)
                except queue.Empty:continue
                now=time.monotonic();result,level=seg.feed(raw,stamp)
                if now-last_meter>.12:last_meter=now;self.emit(self.app.meter,level)
                if result and not self.paused.is_set():pipeline.submit((*result,self.app.language_snapshot()))
        finally:
            pipeline.close()
            if session:session.close()
    def run(self):
        try:
            self.report("Ładuję lokalny model Whisper…" if self.c["translation_mode"]==OFFLINE else "Ładuję wielojęzyczny model Whisper…")
            model=self.app.get_model(self.c["model"],offline=self.c["translation_mode"]==OFFLINE)
            if self.stop_event.is_set():return
            self.capture=AudioCapture(device=self.c.get("device"),loopback=self.c["source_input"]=="Dźwięk komputera (WASAPI)",buffer_frames=240 if continuous(self.c) else 60,isolated=isolated_system_audio(self.c))
            self.capture.start();self.started=time.monotonic();self.report("Tryb ciągły: nasłuchuję bez pauz." if continuous(self.c) else "Nasłuchuję… mów lub odtwórz dźwięk.")
            if self.c.get("speed_profile",TURBO)!=CLASSIC:
                self.run_fast(model);return
            seg=Segmenter(self.c["gain"],self.c["sensitivity"],self.c["silence"],self.c["segment"])
            last_epoch=self.epoch;last_meter=0
            import numpy as np
            session=http_session() if self.c["translation_mode"]==ONLINE else None
            while not self.stop_event.is_set():
                if self.capture.error:raise RuntimeError(self.capture.error)
                if self.paused.is_set():time.sleep(.05);continue
                if last_epoch!=self.epoch:last_epoch=self.epoch;seg.reset()
                try:raw,stamp=self.capture.frames.get(timeout=.15)
                except queue.Empty:continue
                now=time.monotonic();result,level=seg.feed(raw,stamp)
                if now-last_meter>.15:last_meter=now;self.emit(self.app.meter,level)
                if not result:continue
                pcm,start,end,activity=result
                if self.stop_event.is_set() or self.paused.is_set():continue
                self.report("Rozpoznaję mowę…")
                cfg=self.app.language_snapshot()
                text,source,target=self.recognize(model,pcm,cfg)
                if not text or self.stop_event.is_set():self.report("Nasłuchuję…");continue
                if source==target:
                    self.emit(self.app.caption,text,text,source,target,start-self.started,end-self.started,False);continue
                self.report("Tłumaczę "+LANGUAGES.get(source,source)+" → "+LANGUAGES.get(target,target)+"…")
                try:translated=self.app.translation.translate(text,source,target,self.c["translation_mode"],self.stop_event,session);error=False
                except Exception:translated="";error=True
                if self.stop_event.is_set():return
                # Pause at the worker before dispatch to avoid feeding the translated voice into recognition.
                if read_allowed(self.c,cfg) and translated and self.should_guard():self.pause()
                self.emit(self.app.caption,text,translated,source,target,start-self.started,end-self.started,error)
                if not cfg["read"] or not translated:self.report("Nasłuchuję…")
        except Exception as e:self.emit(self.app.session_error,("Offline: przygotuj wybrany model Whisper przyciskiem Przygotuj modele offline. " if self.c["translation_mode"]==OFFLINE and self.capture is None else "")+str(e))
        finally:
            if self.capture:self.capture.stop()
            self.emit(self.app.session_ended)

class LiveLingo:
    def __init__(self,root):
        self.root=root;root.title("LiveLingo 1.6 • Windows — lektor bez powtórzeń");root.geometry("1050x735");root.minsize(820,570);rich_style(root)
        self.settings=Settings(ROOT/"settings.json",{"source":"en","target":"pl","auto":True,"read":True,"volume":.95,"font":24,"topmost":True,"show_original":True,"source_input":"Mikrofon","device_label":"Domyślny mikrofon","gain":2.5,"sensitivity":85,"model":"base","silence":.7,"segment":7,"translation_mode":ONLINE,"speed_profile":TURBO,"headphones":False,"speech_rate":225,"suppress_repeats":True})
        self.bus=UiBus(root);self.voice_notice=tk.StringVar(value="");self.repeat_notice=tk.StringVar(value="");self.speaker=Speaker(self.bus,self.tts_error);self.session=None;self.model=None;self.model_kind=None;self.model_lock=threading.Lock();self.asr_lock=threading.Lock();self.closing=False;self.overlay=None;self.rows=[];self.v={};self.devices=[];self.language_lock=threading.Lock();self.language_cache={};self.manual_busy=False;self.speaking=False
        self.translation=TranslationEngine();self.preparing=None
        if self.settings.values.get("speed_profile") not in SPEEDS:self.settings.values["speed_profile"]=TURBO
        if self.settings.values.get("translation_mode") not in MODES:self.settings.values["translation_mode"]=ONLINE
        self.subtitle_tools=SubtitleTools(self);self.build();self.refresh_devices();self.update_language()
        root.protocol("WM_DELETE_WINDOW",self.close)
    def get_model(self,kind,offline=False):
        with self.model_lock:
            if self.model is not None and self.model_kind==kind:return self.model
            # CPU int8 is the reliable default on ordinary Windows computers.
            from faster_whisper import WhisperModel
            MODEL_ROOT.mkdir(exist_ok=True,parents=True)
            self.model=WhisperModel(kind,device="cpu",compute_type="int8",cpu_threads=max(2,min(6,(os.cpu_count() or 4)-1)),download_root=str(MODEL_ROOT),local_files_only=offline)
            self.model_kind=kind;return self.model
    def var(self,k,cls):
        val=self.settings.values[k]
        if k in ("source","target"):val=lang_label(val)
        v=cls(value=val);self.v[k]=v;return v
    def build(self):
        outer=ttk.Frame(self.root,padding=18);outer.pack(fill="both",expand=True)
        head=ttk.Frame(outer);head.pack(fill="x")
        ttk.Label(head,text="LiveLingo",style="Header.TLabel").pack(side="left")
        ttk.Label(head,text="WINDOWS  •  Tłumacz rozmów i napisów",style="Muted.TLabel").pack(side="left",padx=14)
        ttk.Button(head,text="Tłumaczenie napisów",command=self.subtitle_tools.show).pack(side="right")
        offline_row=ttk.Frame(outer);offline_row.pack(fill="x",pady=(9,0))
        ttk.Label(offline_row,text="Silnik tłumaczenia").pack(side="left",padx=(0,8))
        self.mode_combo=ttk.Combobox(offline_row,textvariable=self.var("translation_mode",tk.StringVar),values=MODES,state="readonly",width=28)
        self.mode_combo.pack(side="left")
        self.mode_combo.bind("<<ComboboxSelected>>",lambda e:self.change_mode())
        self.offline_button=ttk.Button(offline_row,text="Przygotuj modele offline",command=self.prepare_offline);self.offline_button.pack(side="left",padx=8)
        self.offline_notice=tk.StringVar(value=self.offline_status())
        ttk.Label(offline_row,textvariable=self.offline_notice,style="Muted.TLabel").pack(side="left",fill="x",expand=True)

        lang=ttk.Frame(outer,padding=(0,12));lang.pack(fill="x")
        ttk.Label(lang,text="Języki rozmowy").pack(side="left",padx=(0,8))
        src=ttk.Combobox(lang,textvariable=self.var("source",tk.StringVar),values=LANG_OPTIONS,state="readonly",width=19);src.pack(side="left");src.bind("<<ComboboxSelected>>",lambda e:self.update_language())
        ttk.Button(lang,text="⇄",command=self.swap).pack(side="left",padx=7)
        dst=ttk.Combobox(lang,textvariable=self.var("target",tk.StringVar),values=LANG_OPTIONS,state="readonly",width=19);dst.pack(side="left");dst.bind("<<ComboboxSelected>>",lambda e:self.update_language())
        ttk.Checkbutton(lang,text="Automatyczne wykrywanie / rozmowa dwukierunkowa",variable=self.var("auto",tk.BooleanVar),command=self.update_language).pack(side="left",padx=10)
        body=ttk.Frame(outer);body.pack(fill="both",expand=True);body.columnconfigure(0,weight=1);body.rowconfigure(0,weight=1)
        left=ttk.Frame(body);left.grid(row=0,column=0,sticky="nsew",padx=(0,12));left.columnconfigure(0,weight=1);left.rowconfigure(2,weight=1)
        display=ttk.Frame(left,padding=16,style="Panel.TFrame");display.grid(row=0,column=0,sticky="ew",pady=(0,10));display.columnconfigure(0,weight=1)
        self.detected=tk.StringVar(value="Nie wykryto jeszcze języka")
        ttk.Label(display,textvariable=self.detected,style="PanelMuted.TLabel").grid(row=0,column=0,sticky="w")
        self.raw=tk.StringVar(value="Rozpoznana mowa pojawi się tutaj.");self.result=tk.StringVar(value="Tłumaczenie pojawi się tutaj.")
        self.raw_label=ttk.Label(display,textvariable=self.raw,style="Panel.TLabel",wraplength=580,justify="left");self.raw_label.grid(row=1,column=0,sticky="ew",pady=(9,6))
        self.result_label=ttk.Label(display,textvariable=self.result,style="PanelTitle.TLabel",wraplength=580,justify="left",font=("Segoe UI",20,"bold"),foreground=ACCENT);self.result_label.grid(row=2,column=0,sticky="ew",pady=(3,2))
        display.bind("<Configure>",lambda e:(self.result_label.configure(wraplength=max(220,e.width-36)),self.raw_label.configure(wraplength=max(220,e.width-36))))
        bar=ttk.Frame(left);bar.grid(row=1,column=0,sticky="ew",pady=(0,8))
        self.start_btn=ttk.Button(bar,text="▶ Rozpocznij",style="Accent.TButton",command=self.start);self.start_btn.pack(side="left")
        ttk.Button(bar,text="■ Zatrzymaj",command=self.stop).pack(side="left",padx=6)
        ttk.Button(bar,text="Pokaż napisy na ekranie",command=self.show_overlay).pack(side="right")
        self.log=text_widget(left,state="disabled",font=("Segoe UI",10));self.log.grid(row=2,column=0,sticky="nsew");scroll=ttk.Scrollbar(left,command=self.log.yview);scroll.grid(row=2,column=1,sticky="ns");self.log.configure(yscrollcommand=scroll.set);self.log.tag_configure("time",foreground=MUTED);self.log.tag_configure("translated",foreground=ACCENT)
        manual=ttk.Frame(left);manual.grid(row=3,column=0,sticky="ew",pady=(10,0));manual.columnconfigure(0,weight=1)
        self.manual=ttk.Entry(manual);self.manual.grid(row=0,column=0,sticky="ew");self.manual.bind("<Return>",lambda e:self.translate_typed());ttk.Button(manual,text="Przetłumacz tekst",command=self.translate_typed).grid(row=0,column=1,padx=(8,0))
        actions=ttk.Frame(left);actions.grid(row=4,column=0,sticky="ew",pady=(7,0))
        ttk.Button(actions,text="Zapisz SRT",command=self.export_srt).pack(side="left")
        ttk.Button(actions,text="Zapisz tekst",command=self.export_text).pack(side="left",padx=6)
        ttk.Button(actions,text="Wyczyść",command=self.clear).pack(side="right")
        side=ttk.Frame(body,style="Panel.TFrame",padding=14);side.grid(row=0,column=1,sticky="ns");ttk.Label(side,text="Ustawienia dźwięku",style="PanelTitle.TLabel").pack(anchor="w",pady=(0,8))
        canvas=tk.Canvas(side,width=270,bg=BG,highlightthickness=0);canvas.pack(side="left",fill="both",expand=True)
        sb=ttk.Scrollbar(side,command=canvas.yview);sb.pack(side="right",fill="y");canvas.configure(yscrollcommand=sb.set)
        p=ttk.Frame(canvas);window=canvas.create_window(0,0,anchor="nw",window=p)
        p.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")));canvas.bind("<Configure>",lambda e:canvas.itemconfigure(window,width=e.width))
        canvas.bind("<Enter>",lambda e:canvas.bind_all("<MouseWheel>",lambda x:canvas.yview_scroll(int(-x.delta/120),"units")));canvas.bind("<Leave>",lambda e:canvas.unbind_all("<MouseWheel>"))
        def label(t):ttk.Label(p,text=t).pack(anchor="w",pady=(8,3))
        label("Źródło audio");ttk.Combobox(p,textvariable=self.var("source_input",tk.StringVar),values=["Mikrofon","Dźwięk komputera (WASAPI)"],state="readonly").pack(fill="x")
        label("Mikrofon");self.device_combo=ttk.Combobox(p,textvariable=self.var("device_label",tk.StringVar),state="readonly");self.device_combo.pack(fill="x");ttk.Button(p,text="Odśwież urządzenia",command=self.refresh_devices).pack(fill="x",pady=4)
        label("Prędkość rozpoznawania")
        ttk.Combobox(p,textvariable=self.var("speed_profile",tk.StringVar),values=SPEEDS,state="readonly").pack(fill="x")
        ttk.Label(p,text="Ciągły: bez pauz w nasłuchu, bufor audio i kolejka lektora. Turbo: krótkie frazy. Model tiny jest najszybszy.",style="Muted.TLabel",wraplength=240).pack(anchor="w",pady=3)
        label("Model rozpoznawania mowy");ttk.Combobox(p,textvariable=self.var("model",tk.StringVar),values=["tiny","base","small"],state="readonly").pack(fill="x");ttk.Label(p,text="tiny = szybszy • base = zalecany • small = dokładniejszy (większe pobranie)",style="Muted.TLabel",wraplength=240).pack(anchor="w",pady=3)
        def slider(k,lo,hi,fmt):
            v=self.var(k,tk.DoubleVar);label_var=tk.StringVar(value=fmt(v.get()));ttk.Label(p,textvariable=label_var,style="Muted.TLabel").pack(anchor="w",pady=(8,0));ttk.Scale(p,from_=lo,to=hi,variable=v,command=lambda x:(label_var.set(fmt(float(x))),self.update_language())).pack(fill="x")
        slider("gain",.5,16,lambda x:f"Wzmocnienie: {x:.1f}×")
        slider("sensitivity",0,100,lambda x:f"Czułość: {round(x)}%")
        slider("silence",.35,1.5,lambda x:f"Pauza końca frazy: {x:.1f} s")
        slider("segment",3,12,lambda x:f"Maksymalna fraza: {x:.0f} s")
        label("Lektor i napisy")
        ttk.Checkbutton(p,text="Czytaj tylko tłumaczenie",variable=self.var("read",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        ttk.Checkbutton(p,text="Nie czytaj powtórzeń (anty-pętla)",variable=self.var("suppress_repeats",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        ttk.Label(p,textvariable=self.repeat_notice,style="Muted.TLabel",wraplength=240).pack(anchor="w",pady=2)
        ttk.Button(p,text="Test głosu docelowego",command=self.test_voice).pack(fill="x",pady=(4,0))
        slider("volume",0,1,lambda x:f"Głośność: {round(x*100)}%")
        slider("speech_rate",140,260,lambda x:f"Tempo lektora: {round(x)} słów/min")
        ttk.Checkbutton(p,text="Słuchawki – ciągły nasłuch z mikrofonu",variable=self.var("headphones",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        ttk.Label(p,textvariable=self.voice_notice,style="Muted.TLabel",wraplength=240).pack(anchor="w",pady=3)
        ttk.Label(p,text="Ciągły + dźwięk komputera: Windows 11 izoluje lektora od nasłuchu. Przy mikrofonie używaj słuchawek; bez nich tryb ciągły pokazuje tylko napisy.",style="Muted.TLabel",wraplength=240).pack(anchor="w",pady=3)
        ttk.Checkbutton(p,text="Pokaż oryginał na napisach",variable=self.var("show_original",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        ttk.Checkbutton(p,text="Napisy zawsze na wierzchu",variable=self.var("topmost",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        slider("font",14,48,lambda x:f"Rozmiar napisów: {round(x)}")
        ttk.Button(p,text="Zapisz ustawienia",style="Accent.TButton",command=self.save).pack(fill="x",pady=12)
        ttk.Label(p,text="ONLINE: tekst wysyłany do tłumacza. OFFLINE: Whisper i lokalny model EN ↔ PL. Lektor: tryb słuchawek pozwala zachować nasłuch mikrofonu.",style="Muted.TLabel",wraplength=240).pack(anchor="w",pady=4)
        status=ttk.Frame(outer);status.pack(fill="x",pady=(11,0));self.status=tk.StringVar(value="Gotowy • mikrofon wyłączony");ttk.Label(status,textvariable=self.status,style="Muted.TLabel",wraplength=760).pack(side="left",fill="x",expand=True);self.level=ttk.Progressbar(status,length=100,maximum=100);self.level.pack(side="right")
    def offline_status(self):
        count=sum(self.translation.models.available(pair) for pair in (("en","pl"),("pl","en")))
        return f"Modele EN ↔ PL: {count}/2"
    def change_mode(self):
        if self.session or self.manual_busy or self.preparing or self.subtitle_tools.busy():
            self.v["translation_mode"].set(self.language_cache.get("translation_mode",ONLINE))
            return
        chosen=self.v["translation_mode"].get()
        self.settings.save(translation_mode=chosen);self.update_language()
        self.status.set("Tryb offline: żaden tekst nie jest wysyłany." if chosen==OFFLINE else "Tryb online: dotychczasowe języki.")
    def prepare_offline(self):
        if self.preparing:
            self.preparing.set();return
        if self.session or self.manual_busy or self.speaking or self.subtitle_tools.busy():
            messagebox.showinfo("Offline","Najpierw zakończ poprzednią operację.");return
        kind=self.config()["model"]
        if not messagebox.askyesno("Modele offline","Pobrać i zweryfikować dwa modele Argos EN ↔ PL (~139 MB), brakujące biblioteki i wybrany model Whisper? Tylko przygotowanie wymaga internetu. Modele Visual Translator zostaną wykorzystane ponownie, jeśli już są zainstalowane."):return
        token=self.preparing=threading.Event()
        self.mode_combo.configure(state="disabled");self.offline_button.configure(text="Anuluj przygotowanie")
        self.start_btn.state(["disabled"])
        def task():
            error=""
            try:
                self.translation.models.install(token,lambda msg:self.bus.post(self.status.set,msg))
                if token.is_set():raise InterruptedError("Anulowano.")
                self.bus.post(self.status.set,"Przygotowuję model Whisper "+kind+"…")
                self.get_model(kind)
                if token.is_set():raise InterruptedError("Anulowano.")
            except Exception as e:error=str(e)
            def done():
                if self.preparing is not token:return
                self.preparing=None;self.mode_combo.configure(state="readonly");self.offline_button.configure(text="Przygotuj modele offline");self.start_btn.state(["!disabled"])
                self.offline_notice.set(self.offline_status())
                if error:self.status.set("Przygotowanie: "+error)
                else:
                    self.v["translation_mode"].set(OFFLINE);self.change_mode()
                    self.status.set("Modele gotowe. Tłumaczenie EN ↔ PL bez internetu.")
            self.bus.post(done)
        worker(task)
    def config(self):
        c=dict(self.settings.values);c.update({k:v.get() for k,v in self.v.items()})
        c["source"]=lang_code(c["source"]);c["target"]=lang_code(c["target"]);c["device"]=next((i for a,i in self.devices if a==c["device_label"]),None)
        return c
    def update_language(self):
        # During build, not all controls exist yet.
        if not {"source","target","auto","read","volume","font","topmost","show_original"}.issubset(self.v):return
        c=self.config()
        with self.language_lock:self.language_cache=c
        if self.overlay:self.overlay.update_style(c)
    def language_snapshot(self):
        with self.language_lock:return dict(self.language_cache)
    def swap(self):
        a,b=self.v["source"].get(),self.v["target"].get();self.v["source"].set(b);self.v["target"].set(a);self.update_language()
    def save(self):
        c=self.config();c.pop("device",None);self.settings.save(**c);self.update_language()
        self.status.set("Ustawienia zapisane. Zmiany mikrofonu/modelu obowiązują od kolejnego uruchomienia nasłuchu.")
    def refresh_devices(self):
        self.devices=list_microphones();choices=["Domyślny mikrofon"]+[a for a,_ in self.devices];self.device_combo.configure(values=choices)
        if self.v["device_label"].get() not in choices:self.v["device_label"].set(choices[0])
    def show_overlay(self):
        if not self.overlay:self.overlay=CaptionWindow(self.root,self.config())
        self.overlay.show(self.config());self.overlay.set("" if not self.rows else self.rows[-1]["original"],self.result.get(),self.config())
    def start(self):
        if self.subtitle_tools.busy():messagebox.showwarning("LiveLingo","Najpierw zakończ narzędzia napisów.");return
        if self.manual_busy or self.speaking or self.preparing:return
        if self.session:self.stop()
        c=self.config()
        if c["source"]==c["target"]:messagebox.showwarning("Języki","Wybierz dwa różne języki.");return
        if continuous(c) and c["read"] and not continuous_voice_allowed(c):
            if not messagebox.askyesno("Tryb ciągły – napisy","Aby nie przerwać nasłuchu ani nie rozpoznawać własnego lektora, ta sesja będzie wyświetlała napisy bez automatycznego głosu. Aby czytać podczas nasłuchu z mikrofonu, zaznacz słuchawki. Kontynuować?"):return
        if isolated_system_audio(c):
            from isolated_audio import HELPER
            if os.name!="nt" or __import__("sys").getwindowsversion().build<20348:
                messagebox.showwarning("Tryb ciągły","Izolowany dźwięk komputera wymaga Windows 11. Na tym systemie wybierz Turbo lub Klasyczny.");return
            if not HELPER.is_file():
                messagebox.showerror("Brak modułu audio","Pobierz pełny pakiet LiveLingo 1.6, który zawiera native/LiveLingoAudio.exe.");return
        if not continuous(c) and c["source_input"]=="Dźwięk komputera (WASAPI)" and c["read"]:
            if not messagebox.askyesno("Dźwięk komputera","Podczas czytania tłumaczenia nasłuch zostanie wstrzymany, aby lektor nie tłumaczył sam siebie. Część dźwięku źródłowego może zostać pominięta. Kontynuować?"):return
        if c["translation_mode"]==OFFLINE:
            try:self.translation.require(c["source"],c["target"],c["auto"])
            except Exception as e:messagebox.showwarning("Offline",str(e));return
        model_cached=MODEL_ROOT.exists() and any((MODEL_ROOT).rglob("model.bin"))
        if c["translation_mode"]==ONLINE and (not model_cached or self.model_kind!=c["model"]) and not messagebox.askyesno("Model mowy","Przy pierwszym użyciu modelu może nastąpić pobranie plików (tiny ok. 75 MB, base ok. 150 MB, small ok. 470 MB). Rozpoznawanie działa lokalnie; do tłumaczenia wysyłany jest tekst. Kontynuować?"):return
        if c["source_input"]=="Mikrofon" and c["read"] and c["headphones"]:
            if not messagebox.askyesno("Ciągły nasłuch","Używaj słuchawek, aby mikrofon nie słyszał lektora. W przeciwnym razie może tłumaczyć własny głos. Kontynuować?"):return
        self.repeat_notice.set("");self.update_language();self.session=LiveSession(self,c);self.start_btn.state(["disabled"]);self.mode_combo.configure(state="disabled");self.session.start()
    def stop(self):
        if self.session:
            s=self.session;s.stop();self.session=None
            if continuous(s.c):self.speaker.cancel();self.speaking=False
        self.start_btn.state(["!disabled"]);
        if not self.preparing:self.mode_combo.configure(state="readonly")
        self.level["value"]=0;self.status.set("Zatrzymano nasłuch.")
    def session_status(self,session,txt):
        if self.session is session:self.status.set(txt)
    def meter(self,session,level):
        if self.session is session:self.level["value"]=level
    def session_error(self,session,txt):
        if self.session is session:self.stop();self.status.set("Błąd: "+txt[:180]);messagebox.showerror("LiveLingo",txt[:500])
    def session_ended(self,session):
        if self.session is session:self.stop()
    def tts_error(self,txt):
        if not self.closing:self.status.set(txt);self.voice_notice.set(txt)
    def preview_source(self,s,text,source,target):
        if self.session is not s:return
        self.detected.set(LANGUAGES.get(source,source)+" → "+LANGUAGES.get(target,target))
        self.raw.set(text[:1600])
    def record_skipped(self,s,text,source,target,start,end):
        if self.session is not s:return
        if not hasattr(s,"offset"):s.offset=max((r["end"] for r in self.rows),default=-.2)+.2
        self.rows.append({"start":max(0,start)+s.offset,"end":max(start+.2,end)+s.offset,"source":source,"target":target,"original":text,"translated":""})
        self.log.configure(state="normal");self.log.insert("end","[Przeciążenie tłumacza – zachowano oryginał]\n"+text+"\n\n");self.log.configure(state="disabled")
    def caption(self,s,original,translated,source,target,start,end,error):
        if s is not None and self.session is not s:return
        c=self.config()
        self.detected.set(LANGUAGES.get(source,source)+" → "+LANGUAGES.get(target,target))
        self.raw.set(original[:1600]);self.result.set(translated[:1600] if translated else "Brak tłumaczenia — sprawdź wybrane modele lub Internet.")
        if self.overlay:self.overlay.set(original,translated or original,c)
        # Each restart advances the SRT time offset to avoid backwards cues.
        if s is not None:
            if not hasattr(s,"offset"):s.offset=max((r["end"] for r in self.rows),default=-.2)+.2
            offset=s.offset
        else:offset=max((r["end"] for r in self.rows),default=-.2)+.2
        row={"start":max(0,start)+offset,"end":max(start+.2,end)+offset,"source":source,"target":target,"original":original,"translated":translated}
        self.rows.append(row);self.log.configure(state="normal");self.log.insert("end",time.strftime("%H:%M:%S")+"  "+source.upper()+" → "+target.upper()+"\n","time");self.log.insert("end",original+"\n");self.log.insert("end",(translated or "[Tłumaczenie niedostępne]")+"\n\n","translated");self.log.configure(state="disabled");self.log.see("end")
        voice_text=translated;decision=None
        if s is not None and translated and read_allowed(s.c,c):
            if c.get("suppress_repeats",True):
                decision=s.repeat_filter.check(original,translated,source,target,end,detect_echo=isolated_system_audio(s.c))
                voice_text=decision.text
                if decision.reason in ("repeat","echo"):
                    info=f"Anty-pętla: pominięto {s.repeat_filter.skipped} powtórzeń lektora."
                    self.repeat_notice.set(info);self.status.set(info)
                    if s.paused.is_set() and not self.speaking:s.resume()
                    return
                if decision.trimmed:self.repeat_notice.set("Anty-pętla: skrócono powtarzający się fragment.")
            else:s.repeat_filter.clear()
        if s is not None and continuous(s.c):
            if voice_text and read_allowed(s.c,c):
                def spoken():
                    if self.session is s:
                        s.queued_voice=max(0,s.queued_voice-1)
                        self.status.set(f"Tryb ciągły • lektor w kolejce: {s.queued_voice}" if s.queued_voice else "Tryb ciągły • nasłuchuję")
                if self.speaker.say(voice_text,target,c["volume"],rate=min(260,c["speech_rate"]+min(35,5*s.queued_voice)),done=spoken,ordered=True,isolated=isolated_system_audio(s.c)):
                    if decision:s.repeat_filter.accepted(decision)
                    s.queued_voice+=1;self.status.set(f"Tryb ciągły • lektor w kolejce: {s.queued_voice}")
                else:self.status.set("Lektor nie nadąża. Tłumaczenie pozostaje w historii.")
            elif not error:self.status.set("Tryb ciągły • napisy bez pauz")
        elif voice_text and c["read"]:
            self.speaking=True
            if s and s.should_guard():s.pause()
            self.status.set("Czytam tłumaczenie…")
            def resume():
                self.speaking=False
                if s and self.session is s:
                    self.root.after(180,lambda:s.resume() if self.session is s and not self.speaking else None);self.status.set("Nasłuchuję…")
                elif not s:self.status.set("Tłumaczenie gotowe.")
            if self.speaker.say(voice_text,target,c["volume"],rate=c["speech_rate"],done=resume):
                if decision:s.repeat_filter.accepted(decision)
            else:resume()
        elif s and self.session is s and s.paused.is_set() and not self.speaking:s.resume()
        if error:self.status.set("Brak tłumaczenia; oryginalny tekst zachowany. Sprawdź model lub połączenie w trybie online.")
    def test_voice(self):
        if self.session or self.manual_busy or self.preparing or self.speaking:
            messagebox.showinfo("Test głosu","Zatrzymaj nasłuch i poczekaj na zakończenie lektora.");return
        c=self.config();self.voice_notice.set("");self.speaking=True
        phrases={"pl":"To jest test polskiego lektora w LiveLingo.","en":"This is a test of the English voice in LiveLingo."}
        def done():
            self.speaking=False
            self.status.set("Test lektora zakończony.")
        self.speaker.say(phrases.get(c["target"],LANGUAGES.get(c["target"],c["target"])),c["target"],c["volume"],rate=c["speech_rate"],done=done,isolated=isolated_system_audio(c))
    def translate_typed(self):
        text=self.manual.get().strip()
        if not text or self.manual_busy or self.speaking or self.preparing:return
        if self.session:
            messagebox.showinfo("Tłumacz tekst","Zatrzymaj nasłuch, aby przetłumaczyć wpisany tekst.");return
        c=self.config()
        if c["source"]==c["target"]:return
        if c["translation_mode"]==OFFLINE:
            try:self.translation.require(c["source"],c["target"])
            except Exception as e:messagebox.showwarning("Offline",str(e));return
        self.manual_busy=True;self.mode_combo.configure(state="disabled");self.status.set("Tłumaczę tekst…")
        source,target=c["source"],c["target"]
        def task():
            try:result=self.translation.translate(text,source,target,c["translation_mode"]);err=False
            except Exception:result="";err=True
            def deliver():
                self.manual_busy=False;self.mode_combo.configure(state="readonly");self.caption(None,text,result,source,target,0,2,err)
                if not c["read"]:self.status.set("Tłumaczenie gotowe." if not err else "Nie udało się przetłumaczyć.")
            self.bus.post(deliver)
        worker(task)
    def export_srt(self):
        if not self.rows:messagebox.showinfo("Napisy","Brak napisów do zapisania.");return
        path=filedialog.asksaveasfilename(defaultextension=".srt",filetypes=[("Napisy SubRip","*.srt")],initialfile="livelingo-napisy.srt")
        if path:Path(path).write_text(make_srt(sorted(self.rows,key=lambda r:r["start"]),self.config()["show_original"]),encoding="utf-8-sig")
    def export_text(self):
        path=filedialog.asksaveasfilename(defaultextension=".txt",filetypes=[("Tekst","*.txt")],initialfile="livelingo-transkrypcja.txt")
        if path:Path(path).write_text("\n\n".join(f"{r['source']} → {r['target']}\n{r['original']}\n{r['translated']}" for r in sorted(self.rows,key=lambda r:r["start"])),encoding="utf-8")
    def clear(self):
        self.rows.clear();self.log.configure(state="normal");self.log.delete("1.0","end");self.log.configure(state="disabled")
        if self.session:self.session.offset=0
    def close(self):
        self.closing=True;
        if self.preparing:self.preparing.set()
        self.subtitle_tools.close();self.stop();self.speaker.close();self.bus.close();self.root.destroy()
if __name__=="__main__":
    root=tk.Tk();app=LiveLingo(root);root.mainloop()
