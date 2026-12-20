"""Optional tools; no changes to the speech engine, history or configuration."""
from __future__ import annotations
import os, threading, tempfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from common import BG, FG, MUTED, ACCENT, LANGUAGES, http_session, worker, Speaker
from offline_translation import ONLINE,OFFLINE
from contextlib import nullcontext
from subtitle_files import translate_document, read_subtitle
import ocr_runtime
import torstein_bridge

OCR_CODES={'en':'eng','pl':'pol','de':'deu','es':'spa','fr':'fra','it':'ita','pt':'por','uk':'ukr','ru':'rus','cs':'ces','sk':'slk','nl':'nld','sv':'swe','da':'dan','no':'nor','fi':'fin','tr':'tur','ja':'jpn','zh':'chi_sim','ko':'kor','ar':'ara'}
OPTIONS=[f"{label} ({key})" for key,label in LANGUAGES.items()]
def code(s):return s.rsplit('(',1)[-1].rstrip(')') if '(' in s else 'auto'

class SubtitleTools:
    def __init__(self, app):
        self.app=app;self.root=app.root;self.window=None;self.overlay=None;self.job=None;self.region=None;self.region_scale=(1.,1.);self.selected_file=None;self.shutting=False;self.speaker=None;self.setup_consent=False;self.capture_consent=False;self.torstein_process=None
    def show(self):
        if self.window and self.window.winfo_exists():self.window.deiconify();self.window.lift();return
        w=self.window=tk.Toplevel(self.root);w.title("LiveLingo • Tłumaczenie napisów");w.geometry("720x690");w.minsize(620,590);w.protocol("WM_DELETE_WINDOW",self.close)
        panel=ttk.Frame(w,padding=16);panel.pack(fill="both",expand=True)
        ttk.Label(panel,text="Tłumaczenie napisów",style="Header.TLabel").pack(anchor="w")
        ttk.Label(panel,text="Niezależnie od tłumacza mowy. OCR obrazu jest lokalne.",style="Muted.TLabel").pack(anchor="w",pady=(0,10))
        lang=ttk.Frame(panel);lang.pack(fill="x");lang.columnconfigure(0,weight=1);lang.columnconfigure(1,weight=1)
        self.src=tk.StringVar(value="Angielski (en)");self.dst=tk.StringVar(value="Polski (pl)")
        ttk.Label(lang,text="Język oryginału").grid(row=0,column=0,sticky="w");ttk.Label(lang,text="Tłumaczenie na").grid(row=0,column=1,sticky="w")
        ttk.Combobox(lang,textvariable=self.src,values=["Wykryj automatycznie"]+OPTIONS,state="readonly").grid(row=1,column=0,sticky="ew",padx=(0,6));ttk.Combobox(lang,textvariable=self.dst,values=OPTIONS,state="readonly").grid(row=1,column=1,sticky="ew")
        tabs=ttk.Notebook(panel);tabs.pack(fill="both",expand=True,pady=12)
        ocr=ttk.Frame(tabs,padding=12);tabs.add(ocr,text="Ekran (OCR)")
        file=ttk.Frame(tabs,padding=12);tabs.add(file,text="Pliki napisów")
        torstein=ttk.Frame(tabs,padding=12);tabs.add(torstein,text="Torstein OCR")
        ttk.Label(torstein,text="Obrazy, PDF, kamera i OCR na żywo",style="Header.TLabel").pack(anchor="w",pady=(0,8))
        ttk.Label(torstein,text="Wbudowane narzędzie korzysta z natywnego OCR Windows. Zawiera schowek, lektora, tłumaczenie i eksport TXT/CSV/SRT. Nie wymaga instalacji Tesseract.",wraplength=550,style="Muted.TLabel").pack(anchor="w",pady=8)
        ttk.Button(torstein,text="Otwórz Torstein OCR",command=self.open_torstein,style="Accent.TButton").pack(fill="x",pady=8)
        ttk.Button(torstein,text="Dodaj język OCR Windows",command=self.open_language_settings).pack(fill="x",pady=5)
        self.engine=tk.StringVar(value="Tesseract (dotychczasowy)")
        ttk.Label(ocr,text="Silnik rozpoznawania tekstu").pack(anchor="w")
        ttk.Combobox(ocr,textvariable=self.engine,values=["Tesseract (dotychczasowy)","Torstein OCR (Windows)"],state="readonly").pack(fill="x",pady=(0,6))
        self.region_text=tk.StringVar(value="Nie wybrano obszaru");ttk.Label(ocr,textvariable=self.region_text,wraplength=550).pack(anchor="w")
        ttk.Button(ocr,text="Zaznacz obszar ekranu",command=self.select_region).pack(fill="x",pady=6)
        self.ocr_lang=tk.StringVar(value="eng");ttk.Label(ocr,text="Model OCR (jeśli wykrywasz automatycznie)").pack(anchor="w")
        ttk.Combobox(ocr,textvariable=self.ocr_lang,values=list(OCR_CODES.values()),state="readonly").pack(fill="x")
        self.read=tk.BooleanVar(value=False);self.interval=tk.DoubleVar(value=1.0);ttk.Checkbutton(ocr,text="Czytaj tłumaczenie",variable=self.read).pack(anchor="w",pady=6)
        ttk.Label(ocr,text="Odstęp między skanami (sekundy)").pack(anchor="w");ttk.Spinbox(ocr,from_=.5,to=3,increment=.5,textvariable=self.interval,width=8).pack(anchor="w")
        ttk.Button(ocr,text="Rozpocznij OCR",style="Accent.TButton",command=self.start_ocr).pack(fill="x",pady=8)
        ttk.Label(ocr,text="Tesseract: automatyczne pobranie modelu. Torstein: korzysta z języków OCR Windows, bez pobierania Tesseract.",style="Muted.TLabel",wraplength=550).pack(anchor="w")
        self.file_label=tk.StringVar(value="Nie wybrano pliku");ttk.Label(file,textvariable=self.file_label,wraplength=550).pack(anchor="w")
        ttk.Button(file,text="Otwórz SRT / VTT / ASS / SSA / TXT",command=self.pick_file).pack(fill="x",pady=8)
        ttk.Button(file,text="Przetłumacz i zapisz kopię",style="Accent.TButton",command=self.start_file).pack(fill="x",pady=6)
        ttk.Label(file,text="Zachowuje czasy, numerację, ustawienia i tagi. Korzysta z trybu tłumaczenia wybranego w głównym oknie. Plik oryginalny nie jest zmieniany.",style="Muted.TLabel",wraplength=550).pack(anchor="w",pady=10)
        self.status=tk.StringVar(value="Gotowy");ttk.Label(panel,textvariable=self.status,wraplength=640).pack(fill="x",pady=5)
        self.progress=ttk.Progressbar(panel,maximum=100);self.progress.pack(fill="x")
        ttk.Button(panel,text="Zatrzymaj / anuluj",command=self.stop).pack(fill="x",pady=(7,0))
    def busy(self):
        return self.job is not None or (self.torstein_process is not None and self.torstein_process.poll() is None)
    def native_selected(self):
        return self.engine.get().startswith("Torstein")
    def open_language_settings(self):
        try:os.startfile("ms-settings:regionlanguage")
        except Exception as e:self.msg(str(e))
    def open_torstein(self):
        if self.busy() or self.app.session or self.app.speaking or self.app.preparing:
            messagebox.showwarning("Torstein OCR","Zakończ poprzednią operację lub tłumaczenie mowy.",parent=self.window);return
        try:
            self.torstein_process=torstein_bridge.launch_full_tool(offline=self.app.config()["translation_mode"]==OFFLINE)
            self.msg("Torstein OCR otwarty. Zamknij jego okno przed ponownym uruchomieniem tłumacza mowy.")
        except Exception as e:messagebox.showerror("Torstein OCR",str(e),parent=self.window)
    def native_language(self):
        return next((k for k,v in OCR_CODES.items() if v==self._ocr_language()),"en")
    def msg(self,t):
        if self.window and self.window.winfo_exists():self.status.set(t)
    def post(self,fn,*args):self.app.bus.post(fn,*args)
    def _ocr_language(self):
        return OCR_CODES.get(code(self.src.get()),self.ocr_lang.get())
    def prepare_ocr(self,language,callback):
        """Install optional OCR components asynchronously, then resume the action."""
        native=self.native_selected()
        try:
            if native and not ocr_runtime.capture_missing():return True
            if not native and ocr_runtime.ready(language):return True
        except Exception as e:
            self.msg("OCR: "+str(e));return False
        if self.app.config()["translation_mode"]==OFFLINE:
            self.msg("Brak lokalnych składników OCR. Uruchom SETUP_OCR.bat przy połączeniu z Internetem, następnie wróć do trybu offline.");return False
        if native and not self.capture_consent:
            if not messagebox.askyesno("Przygotowanie przechwytywania",
                "Torstein OCR jest wbudowany w Windows. LiveLingo pobierze tylko bibliotekę Pillow do zaznaczania ekranu. Czy kontynuować?",parent=self.window):
                return False
            self.capture_consent=True
        if not native and not self.setup_consent:
            if not messagebox.askyesno("Przygotowanie OCR",
                "LiveLingo pobierze silnik Tesseract i potrzebny model językowy (ok. 30–40 MB przy pierwszym użyciu). "
                "Instalacja lokalna, bez administratora. Potrzebny jest Internet. Czy kontynuować?",
                parent=self.window):
                self.msg("Konfigurację OCR można uruchomić ponownie.");return False
            self.setup_consent=True
        token=self.job=threading.Event()
        self.progress.configure(mode="indeterminate");self.progress.start(12)
        self.msg("Przygotowywanie OCR…")
        def run():
            try:
                report=lambda message:self.post(self._setup_status,token,message)
                if native:ocr_runtime.ensure_capture(token,report)
                else:ocr_runtime.ensure(language,token,report)
            except Exception as e:
                self.post(self._setup_done,token,False,str(e),callback)
            else:
                self.post(self._setup_done,token,True,"OCR gotowy.",callback)
        worker(run)
        return False
    def _setup_status(self,token,message):
        if self.job is token and not token.is_set():self.msg(message)
    def _setup_done(self,token,success,message,callback):
        if self.job is not token:return
        self.job=None
        if not self.window or not self.window.winfo_exists():return
        self.progress.stop();self.progress.configure(mode="determinate",value=0)
        if token.is_set():
            self.msg("Konfigurację OCR anulowano.");return
        self.msg(message if success else "OCR: "+message)
        if success:callback()
        else:messagebox.showerror("Nie udało się przygotować OCR",message,parent=self.window)
    def select_region(self):
        if self.busy():return
        if not self.prepare_ocr(self._ocr_language(),self.select_region):return
        try:from PIL import ImageGrab,ImageTk
        except ImportError as e:messagebox.showerror("OCR",str(e),parent=self.window);return
        self.window.withdraw();self.root.iconify()
        def choose():
            try:
                img=ImageGrab.grab();w=tk.Toplevel(self.root);w.overrideredirect(True);w.attributes("-topmost",True);sw,sh=w.winfo_screenwidth(),w.winfo_screenheight();w.geometry(f"{sw}x{sh}+0+0")
                screen=ImageTk.PhotoImage(img.resize((sw,sh)));c=tk.Canvas(w,cursor="cross",highlightthickness=0);c.pack(fill="both",expand=True);c.create_image(0,0,image=screen,anchor="nw");c.image=screen
                c.create_text(sw//2,25,text="Przeciągnij prostokąt wokół napisów • Esc anuluje",font=("Segoe UI",15,"bold"),fill="white")
                start=[0,0];rect=[None]
                def down(e):
                    start[:]=[e.x,e.y];rect[0]=c.create_rectangle(e.x,e.y,e.x,e.y,outline="#62e8c1",width=3)
                def move(e):
                    if rect[0]:c.coords(rect[0],start[0],start[1],e.x,e.y)
                def finish(e=None):
                    if e is not None:
                        a,b=sorted([start[0],e.x]);d,f=sorted([start[1],e.y])
                        if b-a>25 and f-d>15:self.region_scale=(img.width/sw,img.height/sh);self.region=(round(a*img.width/sw),round(d*img.height/sh),round(b*img.width/sw),round(f*img.height/sh));self.region_text.set(f"Obszar: {self.region[2]-self.region[0]} × {self.region[3]-self.region[1]} px")
                    w.destroy();self.root.deiconify();self.window.deiconify();self.window.lift()
                c.bind("<ButtonPress-1>",down);c.bind("<B1-Motion>",move);c.bind("<ButtonRelease-1>",finish);w.bind("<Escape>",lambda e:finish());w.focus_force()
            except Exception as e:self.root.deiconify();self.window.deiconify();self.msg(str(e))
        self.root.after(400,choose)
    def pick_file(self):
        if self.busy():return
        p=filedialog.askopenfilename(parent=self.window,filetypes=[("Napisy","*.srt *.vtt *.ass *.ssa *.txt"),("Wszystkie","*.*")])
        if p:self.selected_file=Path(p);self.file_label.set(self.selected_file.name)
    def start_file(self):
        if self.busy() or self.app.preparing:return
        if not self.selected_file:messagebox.showwarning("Napisy","Wybierz plik.",parent=self.window);return
        src,dst=code(self.src.get()),code(self.dst.get());p=self.selected_file
        mode=self.app.config()["translation_mode"]
        if mode==OFFLINE:
            try:self.app.translation.require(src,dst)
            except Exception as e:self.msg(str(e));return
        save=filedialog.asksaveasfilename(parent=self.window,initialfile=p.stem+"_"+dst+p.suffix,defaultextension=p.suffix,filetypes=[("Napisy","*"+p.suffix)])
        if not save:return
        out=Path(save)
        if p.resolve()==out.resolve():messagebox.showerror("Napisy","Wybierz inną nazwę niż oryginał.",parent=self.window);return
        token=self.job=threading.Event();self.progress["value"]=0
        def run():
            try:
                with (http_session() if mode==ONLINE else nullcontext()) as session:
                    result=translate_document(read_subtitle(p),p.suffix,lambda s:self.app.translation.translate(s,src,dst,mode,token,session),token.is_set,lambda i,n:self.post(self.set_progress,token,i,n))
                if token.is_set():raise InterruptedError("Anulowano")
                with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",newline="",dir=out.parent,delete=False) as f:f.write(result);tmp=Path(f.name)
                try:os.replace(tmp,out)
                finally:tmp.unlink(missing_ok=True)
                self.post(self.finished,token,"Zapisano: "+out.name)
            except Exception as e:self.post(self.finished,token,str(e))
        worker(run)
    def set_progress(self,token,i,n):
        if self.job is token and self.window:self.progress["value"]=100*i/n;self.msg(f"Tłumaczenie napisów: {i}/{n}")
    def make_overlay(self):
        w=self.overlay=tk.Toplevel(self.root);w.title("LiveLingo • OCR");w.configure(bg="#10171c");w.attributes("-topmost",True);w.geometry("660x140+20+20");w.minsize(250,80);w.protocol("WM_DELETE_WINDOW",self.stop)
        self.caption=tk.Label(w,text="Oczekiwanie na tekst…",fg="white",bg="#10171c",font=("Segoe UI",22,"bold"),wraplength=620,justify="center");self.caption.pack(fill="both",expand=True,padx=15,pady=8);w.bind("<Configure>",lambda e:self.caption.configure(wraplength=max(200,w.winfo_width()-30)))
        try:
            import ctypes
            w.update_idletasks();hwnd=ctypes.windll.user32.GetParent(w.winfo_id());ctypes.windll.user32.SetWindowDisplayAffinity(hwnd,0x11)
        except Exception:pass
    def start_ocr(self):
        if self.busy() or self.app.preparing:return
        if self.app.session or self.app.speaking:messagebox.showwarning("OCR","Najpierw zatrzymaj tłumaczenie mowy.",parent=self.window);return
        if not self.region:messagebox.showwarning("OCR","Zaznacz obszar ekranu.",parent=self.window);return
        mode=self.app.config()["translation_mode"]
        if mode==OFFLINE:
            try:self.app.translation.require(code(self.src.get()),code(self.dst.get()))
            except Exception as e:self.msg(str(e));return
        language=self._ocr_language()
        if not self.prepare_ocr(language,self.start_ocr):return
        try:
            from PIL import ImageOps
            src,dst=code(self.src.get()),code(self.dst.get());interval=max(.5,min(3,float(self.interval.get())));read=self.read.get();region=self.region
        except Exception as e:messagebox.showerror("OCR",str(e),parent=self.window);return
        native=self.native_selected();native_language=self.native_language() if native else None
        token=self.job=threading.Event();self.make_overlay();self.window.withdraw();self.root.iconify();self.speaker=Speaker(self.app.bus,lambda err:self.msg(str(err))) if read else None
        def run():
            last="";cache={};blank=0
            try:
                selected=torstein_bridge.NativeEngine(native_language,token) if native else ocr_runtime.OcrEngine(language)
                with selected as engine, (http_session() if mode==ONLINE else nullcontext()) as session:
                    while not token.is_set():
                        img=self.capture_image(token,region)
                        if img is None:break
                        if not native:
                            img=ImageOps.autocontrast(img.convert("L"))
                            if img.height<160:img=img.resize((img.width*2,img.height*2))
                        raw=" ".join(engine.recognize(img).split())
                        if not raw:
                            blank+=1
                            if blank>=3 and last:self.post(self.update_caption,token,"",False);last=""
                        else:
                            blank=0
                            if raw!=last:
                                if raw not in cache:
                                    if len(cache)>200:cache.clear()
                                    cache[raw]=self.app.translation.translate(raw,src,dst,mode,token,session)
                                if token.is_set():break
                                self.post(self.update_caption,token,cache[raw],read,dst);last=raw
                        token.wait(interval)
            except Exception as e:self.post(self.finished,token,"OCR: "+str(e))
            else:self.post(self.finished,token,"OCR zatrzymany.")
        worker(run)
    def capture_image(self,token,region):
        event=threading.Event();box={}
        def take():
            if token.is_set() or self.job is not token:event.set();return
            w=self.overlay;hidden=False
            try:
                from PIL import ImageGrab
                if w and w.winfo_exists():
                    sx,sy=self.region_scale
                    x,y=round(w.winfo_rootx()*sx),round(w.winfo_rooty()*sy)
                    right,bottom=x+round(w.winfo_width()*sx),y+round(w.winfo_height()*sy)
                    hidden=x<region[2] and right>region[0] and y<region[3] and bottom>region[1]
                    if hidden:w.withdraw()
                def grab():
                    try:
                        if not token.is_set():box["image"]=ImageGrab.grab(bbox=region)
                    except Exception as e:box["error"]=e
                    finally:
                        if hidden and self.overlay is w and w.winfo_exists() and not token.is_set():w.deiconify()
                        event.set()
                if hidden:self.root.after(85,grab)
                else:grab()
            except Exception as e:box["error"]=e;event.set()
        self.post(take)
        while not event.wait(.1):
            if token.is_set():return None
        if "error" in box:raise box["error"]
        return box.get("image")
    def update_caption(self,token,text,read,dst="pl"):
        if self.job is not token or token.is_set() or not self.overlay:return
        self.caption.configure(text=text or "Oczekiwanie na tekst…")
        if read and text and self.speaker:self.speaker.cancel();self.speaker.say(text,dst)
    def stop(self):
        if self.job:self.job.set();self.msg("Zatrzymywanie…")
        if self.speaker:self.speaker.close();self.speaker=None
        if self.overlay:self.overlay.destroy();self.overlay=None
        if self.window and not self.shutting:self.window.deiconify();self.root.deiconify()
    def finished(self,token,message):
        if self.job is not token:return
        self.stop();self.job=None;self.msg(message)
    def close(self):
        self.shutting=True;self.stop()
        if self.window:self.window.destroy();self.window=None
        self.shutting=False
