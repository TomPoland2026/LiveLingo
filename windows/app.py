"""LiveLingo desktop: local multilingual ASR, text translation and floating captions."""
from __future__ import annotations
import json,os,queue,threading,time
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from common import *
from lingo import route,make_srt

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
        self.app=app;self.c=config;self.stop_event=threading.Event();self.paused=threading.Event();self.capture=None;self.epoch=0;self.started=time.monotonic()
    def emit(self,fn,*args):self.app.bus.post(fn,self,*args)
    def report(self,txt):self.emit(self.app.session_status,txt)
    def start(self):worker(self.run)
    def stop(self):
        self.stop_event.set()
        if self.capture:self.capture.stop()
    def pause(self):
        self.paused.set();self.epoch+=1
        if self.capture:self.capture.pause()
    def resume(self):
        self.epoch+=1
        if self.capture:self.capture.resume()
        self.paused.clear()
    def run(self):
        try:
            self.report("Ładuję wielojęzyczny model Whisper. Pierwsze uruchomienie może pobrać ok. 150 MB (base)…")
            model=self.app.get_model(self.c["model"])
            if self.stop_event.is_set():return
            self.capture=AudioCapture(device=self.c.get("device"),loopback=self.c["source_input"]=="Dźwięk komputera (WASAPI)")
            self.capture.start();self.started=time.monotonic();self.report("Nasłuchuję… mów lub odtwórz dźwięk.")
            seg=Segmenter(self.c["gain"],self.c["sensitivity"],self.c["silence"],self.c["segment"])
            last_epoch=self.epoch;last_meter=0
            import numpy as np
            session=http_session()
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
                arr=np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768.0
                cfg=self.app.language_snapshot()
                manual=cfg["source"] if not cfg["auto"] else None
                segments,info=model.transcribe(arr,language=manual,task="transcribe",beam_size=1,temperature=0,condition_on_previous_text=False,vad_filter=False,no_speech_threshold=.6)
                text=" ".join(s.text.strip() for s in segments if s.text.strip()).strip()
                if not text or self.stop_event.is_set():self.report("Nasłuchuję…");continue
                detected=getattr(info,"language",None) or cfg["source"]
                source,target=route(detected,cfg["source"],cfg["target"],cfg["auto"])
                if source==target:
                    self.emit(self.app.caption,text,text,source,target,start-self.started,end-self.started,False);continue
                self.report("Tłumaczę "+LANGUAGES.get(source,source)+" → "+LANGUAGES.get(target,target)+"…")
                try:translated=translate(text,source,target,session);error=False
                except Exception:translated="";error=True
                if self.stop_event.is_set():return
                # Pause at the worker before dispatch to avoid feeding the translated voice into recognition.
                if cfg["read"] and translated:self.pause()
                self.emit(self.app.caption,text,translated,source,target,start-self.started,end-self.started,error)
                if not cfg["read"] or not translated:self.report("Nasłuchuję…")
        except Exception as e:self.emit(self.app.session_error,str(e))
        finally:
            if self.capture:self.capture.stop()
            self.emit(self.app.session_ended)

class LiveLingo:
    def __init__(self,root):
        self.root=root;root.title("LiveLingo 1.1 • Windows");root.geometry("1050x735");root.minsize(820,570);rich_style(root)
        self.settings=Settings(ROOT/"settings.json",{"source":"en","target":"pl","auto":True,"read":True,"volume":.95,"font":24,"topmost":True,"show_original":True,"source_input":"Mikrofon","device_label":"Domyślny mikrofon","gain":2.5,"sensitivity":85,"model":"base","silence":.7,"segment":7})
        self.bus=UiBus(root);self.speaker=Speaker(self.bus,self.tts_error);self.session=None;self.model=None;self.model_kind=None;self.model_lock=threading.Lock();self.closing=False;self.overlay=None;self.rows=[];self.v={};self.devices=[];self.language_lock=threading.Lock();self.language_cache={};self.manual_busy=False;self.speaking=False
        self.build();self.refresh_devices();self.update_language()
        root.protocol("WM_DELETE_WINDOW",self.close)
    def get_model(self,kind):
        with self.model_lock:
            if self.model is not None and self.model_kind==kind:return self.model
            # CPU int8 is the reliable default on ordinary Windows computers.
            from faster_whisper import WhisperModel
            MODEL_ROOT.mkdir(exist_ok=True,parents=True)
            self.model=WhisperModel(kind,device="cpu",compute_type="int8",cpu_threads=max(2,min(6,(os.cpu_count() or 4)-1)),download_root=str(MODEL_ROOT))
            self.model_kind=kind;return self.model
    def var(self,k,cls):
        val=self.settings.values[k]
        if k in ("source","target"):val=lang_label(val)
        v=cls(value=val);self.v[k]=v;return v
    def build(self):
        outer=ttk.Frame(self.root,padding=18);outer.pack(fill="both",expand=True)
        head=ttk.Frame(outer);head.pack(fill="x")
        ttk.Label(head,text="LiveLingo",style="Header.TLabel").pack(side="left")
        ttk.Label(head,text="Tłumacz rozmów w czasie rzeczywistym",style="Muted.TLabel").pack(side="left",padx=14)
        tabs=ttk.Notebook(outer);tabs.pack(fill="both",expand=True,pady=(14,0))
        left=ttk.Frame(tabs,padding=14);tabs.add(left,text="  Na żywo  ");left.columnconfigure(0,weight=1);left.rowconfigure(2,weight=1)
        history=ttk.Frame(tabs,padding=14);tabs.add(history,text="  Historia i eksport  ");history.columnconfigure(0,weight=1);history.rowconfigure(1,weight=1)
        side=ttk.Frame(tabs,padding=16);tabs.add(side,text="  Ustawienia  ")
        lang=ttk.Frame(left);lang.grid(row=0,column=0,sticky="ew",pady=(0,14));lang.columnconfigure(0,weight=1);lang.columnconfigure(2,weight=1)
        ttk.Label(lang,text="Język A",style="Title.TLabel").grid(row=0,column=0,sticky="w")
        ttk.Label(lang,text="Język B",style="Title.TLabel").grid(row=0,column=2,sticky="w")
        src=ttk.Combobox(lang,textvariable=self.var("source",tk.StringVar),values=LANG_OPTIONS,state="readonly");src.grid(row=1,column=0,sticky="ew",pady=6);src.bind("<<ComboboxSelected>>",lambda e:self.update_language())
        ttk.Button(lang,text="⇄ Zamień",command=self.swap).grid(row=1,column=1,padx=10)
        dst=ttk.Combobox(lang,textvariable=self.var("target",tk.StringVar),values=LANG_OPTIONS,state="readonly");dst.grid(row=1,column=2,sticky="ew",pady=6);dst.bind("<<ComboboxSelected>>",lambda e:self.update_language())
        ttk.Checkbutton(lang,text="Automatycznie wykrywaj język i tłumacz w obie strony",variable=self.var("auto",tk.BooleanVar),command=self.update_language).grid(row=2,column=0,columnspan=3,sticky="w")
        display=ttk.Frame(left,padding=16,style="Panel.TFrame");display.grid(row=2,column=0,sticky="nsew",pady=(0,10));display.columnconfigure(0,weight=1)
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
        ttk.Label(history,text="Zapis rozmowy",style="Title.TLabel").grid(row=0,column=0,sticky="w",pady=(0,10));self.log=text_widget(history,state="disabled",font=("Segoe UI",11),spacing1=3,spacing3=5);self.log.grid(row=1,column=0,sticky="nsew");scroll=ttk.Scrollbar(history,command=self.log.yview);scroll.grid(row=1,column=1,sticky="ns");self.log.configure(yscrollcommand=scroll.set);self.log.tag_configure("time",foreground=MUTED);self.log.tag_configure("translated",foreground=ACCENT)
        ttk.Label(left,text="Lub wpisz tekst do tłumaczenia",style="Muted.TLabel").grid(row=3,column=0,sticky="w",pady=(10,0))
        manual=ttk.Frame(left);manual.grid(row=4,column=0,sticky="ew",pady=(10,0));manual.columnconfigure(0,weight=1)
        self.manual=ttk.Entry(manual);self.manual.grid(row=0,column=0,sticky="ew");self.manual.bind("<Return>",lambda e:self.translate_typed());ttk.Button(manual,text="Przetłumacz tekst",command=self.translate_typed).grid(row=0,column=1,padx=(8,0))
        actions=ttk.Frame(history);actions.grid(row=2,column=0,sticky="ew",pady=(7,0))
        ttk.Button(actions,text="Zapisz SRT",command=self.export_srt).pack(side="left")
        ttk.Button(actions,text="Zapisz tekst",command=self.export_text).pack(side="left",padx=6)
        ttk.Button(actions,text="Wyczyść",command=self.clear).pack(side="right")
        ttk.Label(side,text="Dźwięk, lektor i napisy",style="Title.TLabel").pack(anchor="w",pady=(0,8))
        ttk.Button(side,text="Zapisz ustawienia",style="Accent.TButton",command=self.save).pack(side="bottom",fill="x",pady=(10,0))
        canvas=tk.Canvas(side,width=620,bg=BG,highlightthickness=0);canvas.pack(side="left",fill="both",expand=True)
        sb=ttk.Scrollbar(side,command=canvas.yview);sb.pack(side="right",fill="y");canvas.configure(yscrollcommand=sb.set)
        p=ttk.Frame(canvas);window=canvas.create_window(0,0,anchor="nw",window=p)
        p.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")));canvas.bind("<Configure>",lambda e:canvas.itemconfigure(window,width=e.width))
        canvas.bind("<Enter>",lambda e:canvas.bind_all("<MouseWheel>",lambda x:canvas.yview_scroll(int(-x.delta/120),"units")));canvas.bind("<Leave>",lambda e:canvas.unbind_all("<MouseWheel>"))
        def label(t):ttk.Label(p,text=t).pack(anchor="w",pady=(8,3))
        label("Źródło audio");ttk.Combobox(p,textvariable=self.var("source_input",tk.StringVar),values=["Mikrofon","Dźwięk komputera (WASAPI)"],state="readonly").pack(fill="x")
        label("Mikrofon");self.device_combo=ttk.Combobox(p,textvariable=self.var("device_label",tk.StringVar),state="readonly");self.device_combo.pack(fill="x");ttk.Button(p,text="Odśwież urządzenia",command=self.refresh_devices).pack(fill="x",pady=4)
        label("Model rozpoznawania mowy");ttk.Combobox(p,textvariable=self.var("model",tk.StringVar),values=["tiny","base","small"],state="readonly").pack(fill="x");ttk.Label(p,text="tiny = szybszy • base = zalecany • small = dokładniejszy (większe pobranie)",style="Muted.TLabel",wraplength=600).pack(anchor="w",pady=3)
        def slider(k,lo,hi,fmt):
            v=self.var(k,tk.DoubleVar);label_var=tk.StringVar(value=fmt(v.get()));ttk.Label(p,textvariable=label_var,style="Muted.TLabel").pack(anchor="w",pady=(8,0));ttk.Scale(p,from_=lo,to=hi,variable=v,command=lambda x:(label_var.set(fmt(float(x))),self.update_language())).pack(fill="x")
        slider("gain",.5,16,lambda x:f"Wzmocnienie: {x:.1f}×")
        slider("sensitivity",0,100,lambda x:f"Czułość: {round(x)}%")
        slider("silence",.35,1.5,lambda x:f"Pauza końca frazy: {x:.1f} s")
        slider("segment",3,12,lambda x:f"Maksymalna fraza: {x:.0f} s")
        label("Lektor i napisy")
        ttk.Checkbutton(p,text="Czytaj tylko tłumaczenie",variable=self.var("read",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        slider("volume",0,1,lambda x:f"Głośność: {round(x*100)}%")
        ttk.Checkbutton(p,text="Pokaż oryginał na napisach",variable=self.var("show_original",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        ttk.Checkbutton(p,text="Napisy zawsze na wierzchu",variable=self.var("topmost",tk.BooleanVar),command=self.update_language).pack(anchor="w")
        slider("font",14,48,lambda x:f"Rozmiar napisów: {round(x)}")
        ttk.Label(p,text="Tłumaczenie tekstu wymaga Internetu. Model rozpoznaje dźwięk lokalnie. Podczas lektora przechwytywanie jest wstrzymywane.",style="Muted.TLabel",wraplength=600).pack(anchor="w",pady=4)
        status=ttk.Frame(outer);status.pack(fill="x",pady=(11,0));self.status=tk.StringVar(value="Gotowy • mikrofon wyłączony");ttk.Label(status,textvariable=self.status,style="Muted.TLabel",wraplength=760).pack(side="left",fill="x",expand=True);self.level=ttk.Progressbar(status,length=100,maximum=100);self.level.pack(side="right")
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
        if self.manual_busy or self.speaking:return
        if self.session:self.stop()
        c=self.config()
        if c["source"]==c["target"]:messagebox.showwarning("Języki","Wybierz dwa różne języki.");return
        if c["source_input"]=="Dźwięk komputera (WASAPI)" and c["read"]:
            if not messagebox.askyesno("Dźwięk komputera","Podczas czytania tłumaczenia nasłuch zostanie wstrzymany, aby lektor nie tłumaczył sam siebie. Część dźwięku źródłowego może zostać pominięta. Kontynuować?"):return
        model_cached=MODEL_ROOT.exists() and any((MODEL_ROOT).rglob("model.bin"))
        if (not model_cached or self.model_kind!=c["model"]) and not messagebox.askyesno("Model mowy","Przy pierwszym użyciu modelu może nastąpić pobranie plików (tiny ok. 75 MB, base ok. 150 MB, small ok. 470 MB). Rozpoznawanie działa lokalnie; do tłumaczenia wysyłany jest tekst. Kontynuować?"):return
        self.update_language();self.session=LiveSession(self,c);self.start_btn.state(["disabled"]);self.session.start()
    def stop(self):
        if self.session:self.session.stop();self.session=None
        self.start_btn.state(["!disabled"]);self.level["value"]=0;self.status.set("Zatrzymano nasłuch.")
    def session_status(self,session,txt):
        if self.session is session:self.status.set(txt)
    def meter(self,session,level):
        if self.session is session:self.level["value"]=level
    def session_error(self,session,txt):
        if self.session is session:self.stop();self.status.set("Błąd: "+txt[:180]);messagebox.showerror("LiveLingo",txt[:500])
    def session_ended(self,session):
        if self.session is session:self.stop()
    def tts_error(self,txt):
        if not self.closing:self.status.set(txt)
    def caption(self,s,original,translated,source,target,start,end,error):
        if s is not None and self.session is not s:return
        c=self.config()
        self.detected.set(LANGUAGES.get(source,source)+" → "+LANGUAGES.get(target,target))
        self.raw.set(original[:1600]);self.result.set(translated[:1600] if translated else "Brak tłumaczenia — sprawdź Internet.")
        if self.overlay:self.overlay.set(original,translated or original,c)
        # Each restart advances the SRT time offset to avoid backwards cues.
        if s is not None:
            if not hasattr(s,"offset"):s.offset=self.rows[-1]["end"]+.2 if self.rows else 0
            offset=s.offset
        else:offset=self.rows[-1]["end"]+.2 if self.rows else 0
        row={"start":max(0,start)+offset,"end":max(start+.2,end)+offset,"source":source,"target":target,"original":original,"translated":translated}
        self.rows.append(row);self.log.configure(state="normal");self.log.insert("end",time.strftime("%H:%M:%S")+"  "+source.upper()+" → "+target.upper()+"\n","time");self.log.insert("end",original+"\n");self.log.insert("end",(translated or "[Tłumaczenie niedostępne]")+"\n\n","translated");self.log.configure(state="disabled");self.log.see("end")
        if translated and c["read"]:
            self.speaking=True
            if s:s.pause()
            self.status.set("Czytam tłumaczenie…")
            def resume():
                self.speaking=False
                if s and self.session is s:
                    self.root.after(180,lambda:s.resume() if self.session is s else None);self.status.set("Nasłuchuję…")
                elif not s:self.status.set("Tłumaczenie gotowe.")
            self.speaker.say(translated,target,c["volume"],done=resume)
        elif s and self.session is s and s.paused.is_set():s.resume()
        if error:self.status.set("Tłumaczenie online niedostępne; oryginalny tekst zachowany.")
    def translate_typed(self):
        text=self.manual.get().strip()
        if not text or self.manual_busy or self.speaking:return
        if self.session:
            messagebox.showinfo("Tłumacz tekst","Zatrzymaj nasłuch, aby przetłumaczyć wpisany tekst.");return
        c=self.config()
        if c["source"]==c["target"]:return
        self.manual_busy=True;self.status.set("Tłumaczę tekst…")
        source,target=c["source"],c["target"]
        def task():
            try:result=translate(text,source,target);err=False
            except Exception:result="";err=True
            def deliver():
                self.manual_busy=False;self.caption(None,text,result,source,target,0,2,err)
                if not c["read"]:self.status.set("Tłumaczenie gotowe." if not err else "Nie udało się przetłumaczyć.")
            self.bus.post(deliver)
        worker(task)
    def export_srt(self):
        if not self.rows:messagebox.showinfo("Napisy","Brak napisów do zapisania.");return
        path=filedialog.asksaveasfilename(defaultextension=".srt",filetypes=[("Napisy SubRip","*.srt")],initialfile="livelingo-napisy.srt")
        if path:Path(path).write_text(make_srt(self.rows,self.config()["show_original"]),encoding="utf-8-sig")
    def export_text(self):
        path=filedialog.asksaveasfilename(defaultextension=".txt",filetypes=[("Tekst","*.txt")],initialfile="livelingo-transkrypcja.txt")
        if path:Path(path).write_text("\n\n".join(f"{r['source']} → {r['target']}\n{r['original']}\n{r['translated']}" for r in self.rows),encoding="utf-8")
    def clear(self):
        self.rows.clear();self.log.configure(state="normal");self.log.delete("1.0","end");self.log.configure(state="disabled")
        if self.session:self.session.offset=0
    def close(self):
        self.closing=True;self.stop();self.speaker.close();self.bus.close();self.root.destroy()
if __name__=="__main__":
    root=tk.Tk();app=LiveLingo(root);root.mainloop()
