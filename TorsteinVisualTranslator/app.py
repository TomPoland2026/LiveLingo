"""Torstein Visual Translator — standalone Windows spatial OCR translator."""
from __future__ import annotations
import ctypes
import hashlib
import os
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from PIL import Image,ImageTk,ImageGrab
from native_ocr import NativeEngine
from ocr_packages import matching_language,install_language
from steady_overlay import SteadyRows
from captions import CaptionClock,SpeechTracker,SpeechWorker,EXPIRIES,RATES
from pinned_overlay import PinRequests,run_pinned_loop
from overlay_hotkeys import OverlayHotkeys
from capture_mode import capture_screen,compositor_sync,color_matches,affinity,PROBE_BASE,PROBE_MARK
from fast_capture import list_windows,target_exists,target_active,activate,bounds_candidates,match_bounds
from fast_window import run_window
from translation_memory import TranslationMemory
from memory_ui import HistoryDialog
from local_models import LocalModels,MODELS
from incremental_ocr import IncrementalOCR
from ocr_dictionary import OCRDictionary,base_lang
from dictionary_ui import DictionaryDialog
from refresh_timing import REFRESH_OPTIONS,DEFAULT_REFRESH,refresh_period,next_delay
from hover_translate import language_evidence,AUTO as HOVER_AUTO,EN_PL as HOVER_EN_PL,PL_EN as HOVER_PL_EN,HoverControl,HoverResult,run_hover,get_cursor,tooltip_bounds
from visual_core import LANGUAGES,Line,Row,Translator,normalize_lines,render,load_image
from smart_tools import PROFILE_LABELS,FEATURES,PRESETS,OCRSettings,AdaptiveScan,detect_language

BG="#101824";PANEL="#1a2636";FIELD="#253447";FG="#eef3fa";MUTED="#9db0c7";ACCENT="#66e4c5";KEY="#ff00ff"
SRC_OPTIONS=["Automatycznie (język tekstu)"]+[f"{name} ({code})" for code,name in LANGUAGES.items()]
DST_OPTIONS=SRC_OPTIONS[1:]
OCR_OPTIONS=["Domyślny język Windows"]+DST_OPTIONS
STYLES={"Dopasuj do obrazu":"auto","Ciemne tło":"dark","Jasne tło":"light"}
MODE_PIN="Stała – ręczne odświeżanie"
MODE_LIVE="Na żywo – ciągłe OCR"
MODE_KEEP="Na żywo – zachowuj napisy"

def code(value):
    return value.rsplit("(",1)[-1].rstrip(")") if value.endswith(")") and not value.startswith("Automatycznie") else "auto"

def dpi_aware():
    if sys.platform=="win32":
        try:ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            try:ctypes.windll.user32.SetProcessDPIAware()
            except Exception:pass

def configure_overlay(w):
    if sys.platform!="win32":return
    u=ctypes.windll.user32
    u.GetAncestor.argtypes=[ctypes.c_void_p,ctypes.c_uint];u.GetAncestor.restype=ctypes.c_void_p
    hwnd=u.GetAncestor(w.winfo_id(),2) or w.winfo_id()
    u.GetWindowLongW.argtypes=[ctypes.c_void_p,ctypes.c_int];u.GetWindowLongW.restype=ctypes.c_long
    u.SetWindowLongW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_long]
    style=u.GetWindowLongW(hwnd,-20)
    # Layered + mouse transparent + no activation + no taskbar entry.
    u.SetWindowLongW(hwnd,-20,style|0x80000|0x20|0x08000000|0x80)
    u.SetWindowPos.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint]
    u.SetWindowPos(hwnd,ctypes.c_void_p(-1),0,0,0,0,0x0001|0x0002|0x0010|0x0020)
    if u.GetWindowLongW(hwnd,-20)&0x80020 != 0x80020:raise RuntimeError("Nie można włączyć bezpiecznej nakładki przepuszczającej kliknięcia.")
    try:affinity(hwnd,0x11)
    except Exception:pass
    return hwnd

class Preview(ttk.Frame):
    def __init__(self,parent,title):
        super().__init__(parent,style="Panel.TFrame",padding=9)
        ttk.Label(self,text=title,style="PanelTitle.TLabel").pack(anchor="w",pady=(0,8))
        self.canvas=tk.Canvas(self,background="#0c121c",highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.image=None;self.photo=None;self.pending=None;self.canvas.bind("<Configure>",self.resized)
    def resized(self,e=None):
        if self.pending:self.after_cancel(self.pending)
        self.pending=self.after(70,self.redraw)
    def set(self,image):self.image=image;self.redraw()
    def redraw(self):
        self.pending=None
        c=self.canvas;c.delete("all");w=max(1,c.winfo_width());h=max(1,c.winfo_height())
        if self.image is None:
            c.create_text(w//2,h//2,text="Wczytaj obraz lub zaznacz ekran",fill=MUTED,font=("Segoe UI",12),width=max(80,w-30));return
        img=self.image.copy();img.thumbnail((max(1,w-12),max(1,h-12)),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(img);c.create_image(w//2,h//2,image=self.photo,anchor="center")

class App:
    def __init__(self,root,memory_path=None):
        self.root=root;self.root.title("Torstein Visual Translator 2.3 Smart AI");self.root.geometry("1180x865");self.root.minsize(890,660)
        self.root.configure(bg=BG);self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.events=queue.Queue();self.job=None;self.thread=None;self.live=False;self.region=None;self.overlay=None;self.overlay_canvas=None;self.overlay_photo=None;self.overlay_item=None;self.overlay_digest=None;self.capture_stable=False;self.overlay_hwnd=None;self.pin_requests=None;self.hotkeys=None;self.fast_target=None;self.fast_rect=None;self.fast_visible=False
        self.original=None;self.result=None;self.source_name="obraz";self.input_path=None;self.consent=False;self.installing=False;self.closing=False;self.selection=None;self.controls=[];self.pending_auto=False;self.load_serial=0
        self.memory=None;self.memory_problem="";self.history_dialog=None
        self.hover_control=None;self.hover_window=None;self.hover_heading=None;self.hover_text=None
        try:
            self.memory=TranslationMemory(memory_path)
            save_pref=self.memory.preference("save",True);offline_pref=self.memory.preference("offline",False)
        except Exception as e:
            self.memory_problem="Pamięć niedostępna: "+str(e);save_pref=False;offline_pref=False
            if self.memory:self.memory.close()
            self.memory=None
        self.save_memory=tk.BooleanVar(value=save_pref);self.offline_mode=tk.BooleanVar(value=offline_pref)
        self.models=LocalModels(Path(memory_path).parent/"local_models" if memory_path else None)
        def pref(key,default):
            try:return self.memory.preference(key,default) if self.memory else default
            except Exception:return default
        chosen=next((label for label,key in PROFILE_LABELS.items() if pref("profile_"+key,False)),"Zrównoważony")
        self.profile=tk.StringVar(value=chosen)
        self.device=tk.StringVar(value="Preferuj NVIDIA" if pref("device_gpu",False) else "Auto NVIDIA / CPU" if pref("device_auto",True) else "CPU (gry)")
        self.smart_flags={key:tk.BooleanVar(value=pref("smart_"+key,key in PRESETS[PROFILE_LABELS[chosen]])) for key in FEATURES}
        self.hybrid=tk.BooleanVar(value=pref("hybrid_fallback",True))
        self.quick_hide=tk.BooleanVar(value=pref("quick_hide",True))
        self.read_captions=tk.BooleanVar(value=pref("read_captions",False))
        self.caption_expiry=tk.StringVar(value=next((v for i,v in enumerate(EXPIRIES) if pref("expiry_"+str(i),False)),EXPIRIES[0]))
        self.speech_rate=tk.StringVar(value=next((v for i,v in enumerate(RATES) if pref("voice_rate_"+str(i),False)),"Normalnie"))
        self.caption_clock=CaptionClock();self.caption_timer=None;self.caption_live=False
        self.speech_tracker=SpeechTracker()
        self.voice_notice=tk.StringVar(value="Lektor Windows • bez internetu")
        self.speech=SpeechWorker(lambda event,message:self.post(self.speech_status,event,message))
        self.caption_dialog=None
        self.available_ocr=[]
        self.smart_dialog=None
        if chosen=="Offline AI":self.offline_mode.set(True)
        self.direct_text=tk.BooleanVar(value=pref("direct_text",True))
        self.silent_read=tk.BooleanVar(value=pref("silent_read",False))
        self.dictionary_enabled=tk.BooleanVar(value=pref("dictionary_enabled",True))
        self.ocr_dictionary=OCRDictionary(custom_path=Path(memory_path).parent/"ocr_dictionary.json" if memory_path else None)
        self.dictionary_dialog=None
        self.dictionary_notice=tk.StringVar(value="Ładowanie słowników EN / PL…")
        self.refresh_default=next((value for index,value in enumerate(REFRESH_OPTIONS) if pref("refresh_"+str(index),False)),DEFAULT_REFRESH)
        self.warm_cancel=threading.Event()
        self.warming=None
        self.memory_notice=tk.StringVar(value=self.memory_problem or "Pamięć lokalna • zapis na tym komputerze")
        self.local_notice=tk.StringVar(value=self.model_status())
        self.build();self.root.after(25,self.dispatch);self.root.bind("<Map>",self.on_map,add="+")
        self.root.after(200,self.warm_local)
        self.root.after(50,self.load_dictionaries)
    def build(self):
        st=ttk.Style(self.root);st.theme_use("clam")
        st.configure(".",background=BG,foreground=FG,font=("Segoe UI",10));st.configure("TFrame",background=BG)
        st.configure("Panel.TFrame",background=PANEL)
        st.configure("TLabel",background=BG,foreground=FG);st.configure("Muted.TLabel",foreground=MUTED)
        st.configure("PanelTitle.TLabel",background=PANEL,foreground=FG,font=("Segoe UI Semibold",12))
        st.configure("Title.TLabel",font=("Segoe UI Semibold",23),foreground=FG)
        st.configure("Accent.TLabel",foreground=ACCENT,font=("Segoe UI Semibold",10))
        st.configure("TButton",background=FIELD,foreground=FG,padding=(11,9),borderwidth=0);st.map("TButton",background=[("active","#344c61"),("disabled","#202b37")],foreground=[("disabled","#718398")])
        st.configure("Accent.TButton",background=ACCENT,foreground="#112b27",font=("Segoe UI Semibold",10),padding=(12,9))
        st.map("Accent.TButton",background=[("active","#91f6db"),("disabled","#28483e")],foreground=[("disabled","#91a8a2")])
        st.configure("TCombobox",fieldbackground=FIELD,background=FIELD,foreground=FG,arrowcolor=FG,padding=6)
        st.map("TCombobox",fieldbackground=[("readonly",FIELD),("disabled",BG)],foreground=[("readonly",FG),("disabled",MUTED)])
        st.configure("Treeview",background=FIELD,fieldbackground=FIELD,foreground=FG,rowheight=26)
        st.configure("Treeview.Heading",background=PANEL,foreground=FG,font=("Segoe UI Semibold",10))
        st.configure("Horizontal.TProgressbar",background=ACCENT,troughcolor=FIELD)
        outer=ttk.Frame(self.root,padding=17);outer.pack(fill="both",expand=True)
        header=ttk.Frame(outer);header.pack(fill="x")
        ttk.Label(header,text="Torstein Visual Translator",style="Title.TLabel").pack(side="left")
        ttk.Label(header,text="LOKALNE OCR  •  Windows",style="Accent.TLabel").pack(side="right")
        ttk.Label(outer,text="Rozpoznawanie tekstu w jego położeniu. Przetłumacz obraz lub rozpocznij nakładkę na ekranie.",style="Muted.TLabel",wraplength=1050).pack(anchor="w",pady=(3,14))
        settings=ttk.Frame(outer);settings.pack(fill="x",pady=(0,8))
        self.src=tk.StringVar(value="Angielski (en)");self.dst=tk.StringVar(value="Polski (pl)");self.ocr=tk.StringVar(value="Angielski (en)")
        self.style=tk.StringVar(value="Dopasuj do obrazu")
        def select(parent,label,var,values,width):
            col=ttk.Frame(parent);col.pack(side="left",padx=(0,10),fill="x",expand=True)
            ttk.Label(col,text=label,style="Muted.TLabel").pack(anchor="w",pady=(0,4))
            c=ttk.Combobox(col,textvariable=var,values=values,state="readonly",width=width);c.pack(fill="x")
            self.controls.append((c,"readonly"));return c
        select(settings,"Język oryginału",self.src,SRC_OPTIONS,22)
        select(settings,"Tłumacz na",self.dst,DST_OPTIONS,17)
        select(settings,"Model OCR (gdy AUTO)",self.ocr,OCR_OPTIONS,21)
        select(settings,"Tło tłumaczenia",self.style,list(STYLES),20)
        tools=ttk.Frame(outer);tools.pack(fill="x",pady=(0,6))
        def button(parent,label,fn,primary=False,lock=True):
            b=ttk.Button(parent,text=label,command=fn,style="Accent.TButton" if primary else "TButton");b.pack(side="left",padx=(0,6))
            if lock:self.controls.append((b,"normal"))
            return b
        button(tools,"Otwórz obraz",self.open_image)
        button(tools,"Ze schowka",self.clipboard)
        button(tools,"PDF",self.open_pdf)
        button(tools,"Aparat",self.camera)
        button(tools,"Zaznacz ekran",self.select_area)
        button(tools,"Tłumacz obraz",self.translate_image,True)
        live_tools=ttk.Frame(outer);live_tools.pack(fill="x",pady=(0,10))
        button(live_tools,"▶ Uruchom nakładkę",self.start_live,True)
        self.stop_button=button(live_tools,"■ Zatrzymaj",self.stop,False,False)
        ttk.Label(live_tools,text="Skan co",style="Muted.TLabel").pack(side="left",padx=(5,3))
        self.interval=tk.StringVar(value=self.refresh_default);i=ttk.Combobox(live_tools,textvariable=self.interval,values=REFRESH_OPTIONS,width=7,state="readonly");i.pack(side="left",padx=(0,8));self.controls.append((i,"readonly"));i.bind("<<ComboboxSelected>>",lambda e:self.save_preferences())
        ttk.Label(live_tools,text="Krycie",style="Muted.TLabel").pack(side="left")
        self.opacity=tk.DoubleVar(value=100);ttk.Scale(live_tools,from_=35,to=100,variable=self.opacity,command=self.change_opacity,length=100).pack(side="left",padx=(5,3))
        self.opacity_label=ttk.Label(live_tools,text="100%",style="Muted.TLabel");self.opacity_label.pack(side="left")
        ttk.Button(live_tools,text="Języki OCR Windows",command=self.language_help).pack(side="right")
        automatic=ttk.Frame(outer);automatic.pack(fill="x",pady=(0,8))
        self.auto_images=tk.BooleanVar(value=True);self.auto_screen=tk.BooleanVar(value=True)
        for label,var in [("Automatycznie tłumacz wczytany obraz",self.auto_images),("Automatyczna nakładka po zaznaczeniu ekranu",self.auto_screen)]:
            check=ttk.Checkbutton(automatic,text=label,variable=var)
            check.pack(side="left",padx=(0,16));self.controls.append((check,"normal"))
        button(automatic,"Cały ekran",self.start_full_screen,True)
        mode_tools=ttk.Frame(outer);mode_tools.pack(fill="x",pady=(0,8))
        ttk.Label(mode_tools,text="Tryb nakładki",style="Muted.TLabel").pack(side="left",padx=(0,6))
        self.mode=tk.StringVar(value=MODE_PIN)
        selector=ttk.Combobox(mode_tools,textvariable=self.mode,values=[MODE_PIN,MODE_LIVE,MODE_KEEP],width=31,state="readonly")
        selector.pack(side="left",padx=(0,8));self.controls.append((selector,"readonly"))
        self.refresh_button=button(mode_tools,"↻ Odśwież stałą nakładkę",self.refresh_pinned,False,False)
        ttk.Label(mode_tools,text="Ctrl+Alt+F8: odśwież  •  Ctrl+Alt+F9: zatrzymaj",style="Muted.TLabel").pack(side="left",padx=(4,0))
        fast_tools=ttk.Frame(outer);fast_tools.pack(fill="x",pady=(0,8))
        self.fast_button=button(fast_tools,"⚡ Szybkie tłumaczenie okna",self.choose_fast_window,True)
        silent=ttk.Checkbutton(fast_tools,text="Cichy odczyt (tekst + OCR)",variable=self.silent_read,command=self.save_preferences)
        silent.pack(side="left",padx=(4,10));self.controls.append((silent,"normal"))
        ttk.Label(fast_tools,text="Wybierz okno programu lub gry",style="Muted.TLabel").pack(side="left")
        hover_tools=ttk.Frame(outer);hover_tools.pack(fill="x",pady=(0,6))
        self.hover_button=button(hover_tools,"Tłumacz pod kursorem",self.start_hover,True)
        self.hover_direction=tk.StringVar(value=HOVER_AUTO)
        hover_choice=ttk.Combobox(hover_tools,textvariable=self.hover_direction,values=[HOVER_AUTO,HOVER_EN_PL,HOVER_PL_EN],state="readonly",width=25)
        hover_choice.pack(side="left",padx=(4,8));self.controls.append((hover_choice,"readonly"))
        ttk.Label(hover_tools,text="Najedź na tekst • Ctrl+Alt+F9: zatrzymaj",style="Muted.TLabel").pack(side="left")
        memory_tools=ttk.Frame(outer);memory_tools.pack(fill="x",pady=(0,6))
        self.history_button=button(memory_tools,"Pamięć / historia",self.open_history)
        for label,var in [("Zapamiętuj tłumaczenia",self.save_memory),("Tylko offline",self.offline_mode)]:
            c=ttk.Checkbutton(memory_tools,text=label,variable=var,command=self.save_preferences)
            c.pack(side="left",padx=(0,12));self.controls.append((c,"normal"))
        ttk.Label(memory_tools,textvariable=self.memory_notice,style="Muted.TLabel",wraplength=365).pack(side="left",fill="x",expand=True)
        local_tools=ttk.Frame(outer);local_tools.pack(fill="x",pady=(0,6))
        self.local_button=button(local_tools,"Modele offline EN ↔ PL",self.install_local_models,True)
        ttk.Label(local_tools,textvariable=self.local_notice,style="Muted.TLabel",wraplength=600).pack(side="left",fill="x",expand=True)
        perf=ttk.Frame(outer);perf.pack(fill="x",pady=(0,5))
        ttk.Label(perf,text="Profil offline",style="Muted.TLabel").pack(side="left",padx=(0,6))
        profile=ttk.Combobox(perf,textvariable=self.profile,values=list(PROFILE_LABELS),state="readonly",width=17)
        profile.pack(side="left",padx=(0,10));self.controls.append((profile,"readonly"));profile.bind("<<ComboboxSelected>>",lambda e:self.apply_profile())
        device=ttk.Combobox(perf,textvariable=self.device,values=["Auto NVIDIA / CPU","CPU (gry)","Preferuj NVIDIA"],state="readonly",width=19)
        device.pack(side="left",padx=(0,10));self.controls.append((device,"readonly"));device.bind("<<ComboboxSelected>>",lambda e:self.save_preferences())
        direct=ttk.Checkbutton(perf,text="Odczyt tekstu pod kursorem",variable=self.direct_text,command=self.save_preferences)
        direct.pack(side="left",padx=(0,7));self.controls.append((direct,"normal"))
        self.smart_button=button(perf,"Opcje Smart AI",self.open_smart_options)
        dict_tools=ttk.Frame(outer);dict_tools.pack(fill="x",pady=(0,6))
        self.dictionary_button=button(dict_tools,"Słowniki OCR EN / PL",self.open_dictionary)
        self.caption_button=button(dict_tools,"Napisy / lektor",self.open_caption_options)
        correction=ttk.Checkbutton(dict_tools,text="Koryguj błędy OCR",variable=self.dictionary_enabled,command=self.save_preferences)
        correction.pack(side="left",padx=(4,12));self.controls.append((correction,"normal"))
        ttk.Label(dict_tools,textvariable=self.dictionary_notice,style="Muted.TLabel",wraplength=480).pack(side="left",fill="x",expand=True)
        previews=ttk.Panedwindow(outer,orient="horizontal");previews.pack(fill="both",expand=True)
        self.left=Preview(previews,"ORYGINAŁ");self.right=Preview(previews,"TŁUMACZENIE W OBRAZIE")
        previews.add(self.left,weight=1);previews.add(self.right,weight=1)
        footer=ttk.Frame(outer);footer.pack(fill="x",pady=(10,0))
        button(footer,"Zapisz obraz PNG / JPG",self.save_image,True)
        button(footer,"Kopiuj tłumaczenie",self.copy_text,False,False)
        button(footer,"Zapisz TXT",self.save_text,False,False)
        self.region_label=ttk.Label(footer,text="Obszar: nie wybrano",style="Muted.TLabel");self.region_label.pack(side="right")
        row=ttk.Frame(outer);row.pack(fill="x",pady=(8,0))
        self.status=tk.StringVar(value="Gotowy. Wybierz obraz lub zaznacz obszar ekranu.");ttk.Label(row,textvariable=self.status,style="Muted.TLabel",wraplength=820).pack(side="left",fill="x",expand=True)
        self.progress=ttk.Progressbar(row,mode="indeterminate",length=110);self.progress.pack(side="right")
        self.set_busy(False)
    def open_history(self):
        if self.job:return
        if not self.memory:
            messagebox.showwarning("Pamięć tłumaczeń",self.memory_problem or "Pamięć niedostępna.",parent=self.root);return
        if self.history_dialog and self.history_dialog.window.winfo_exists():
            self.history_dialog.window.lift();return
        self.history_dialog=HistoryDialog(self.root,self.memory)
    def load_dictionaries(self):
        if self.closing:return
        def load():
            counts=self.ocr_dictionary.stats()
            notice=f"EN: {counts['en']:,} • PL: {counts['pl']:,} • offline".replace(',', ' ')
            if self.ocr_dictionary.custom_error:notice+=" • błąd własnych reguł"
            if not all(counts.values()):notice+=" • brak części danych"
            self.post(self.dictionary_notice.set,notice)
        threading.Thread(target=load,daemon=True).start()
    def open_dictionary(self):
        if self.job or self.selection:return
        if self.dictionary_dialog and self.dictionary_dialog.window.winfo_exists():
            self.dictionary_dialog.window.lift();return
        self.dictionary_dialog=DictionaryDialog(self.root,self.ocr_dictionary)
    def model_profile(self):
        return PROFILE_LABELS[self.profile.get()]
    def model_device(self):
        return "gpu" if self.device.get()=="Preferuj NVIDIA" else "auto" if self.device.get().startswith("Auto") else "cpu"
    def apply_profile(self):
        name=self.model_profile()
        for key,var in self.smart_flags.items():var.set(key in PRESETS[name])
        if name=="offline":self.offline_mode.set(True)
        self.save_preferences()
    def open_smart_options(self):
        if self.job:return
        if self.smart_dialog and self.smart_dialog.winfo_exists():
            self.smart_dialog.lift();return
        dialog=tk.Toplevel(self.root);self.smart_dialog=dialog
        dialog.title("Opcje Smart AI");dialog.configure(bg=BG);dialog.transient(self.root);dialog.grab_set()
        content=ttk.Frame(dialog,padding=18);content.pack(fill="both",expand=True)
        ttk.Label(content,text="Ulepszenia 2.2",style="PanelTitle.TLabel").pack(anchor="w",pady=(0,10))
        for key,label in FEATURES.items():
            ttk.Checkbutton(content,text=label,variable=self.smart_flags[key],command=self.save_preferences).pack(anchor="w",pady=4)
        ttk.Label(content,text="Dodatkowe OCR może zwiększyć opóźnienie. AUTO korzysta z zainstalowanych modeli EN/PL.\nPreferuj NVIDIA używa CUDA, jeśli dostępna, w przeciwnym razie CPU.",style="Muted.TLabel",wraplength=460).pack(anchor="w",pady=12)
        ttk.Button(content,text="Gotowe",command=dialog.destroy,style="Accent.TButton").pack(anchor="e")
    def open_caption_options(self):
        if self.job:return
        if self.caption_dialog and self.caption_dialog.winfo_exists():
            self.caption_dialog.lift();return
        dialog=tk.Toplevel(self.root);self.caption_dialog=dialog
        dialog.title("Napisy, tłumaczenie i lektor");dialog.transient(self.root);dialog.grab_set()
        content=ttk.Frame(dialog,padding=18);content.pack(fill="both",expand=True)
        for label,var in [
            ("Awaryjnie użyj lokalnego modelu EN ↔ PL",self.hybrid),
            ("Szybko usuwaj nieaktualne napisy",self.quick_hide),
            ("Czytaj przetłumaczone napisy (lektor Windows)",self.read_captions)]:
            ttk.Checkbutton(content,text=label,variable=var,command=self.save_preferences).pack(anchor="w",pady=6)
        for label,var,values in [("Automatycznie ukryj napisy po",self.caption_expiry,EXPIRIES),("Prędkość lektora",self.speech_rate,list(RATES))]:
            row=ttk.Frame(content);row.pack(fill="x",pady=5)
            ttk.Label(row,text=label).pack(side="left")
            c=ttk.Combobox(row,textvariable=var,values=values,state="readonly",width=15);c.pack(side="right",padx=(12,0))
            c.bind("<<ComboboxSelected>>",lambda e:self.save_preferences())
        ttk.Label(content,text="Szybkie znikanie i czas ukrycia dotyczą trybów na żywo oraz kursora. Tryby stałe zachowują napisy. Lektor wybiera głos języka docelowego; potrzebny jest zgodny głos Windows.",wraplength=460,style="Muted.TLabel").pack(anchor="w",pady=8)
        ttk.Label(content,textvariable=self.voice_notice,wraplength=460,style="Muted.TLabel").pack(anchor="w",pady=3)
        ttk.Button(content,text="Zatrzymaj lektora",command=self.speech.stop).pack(side="left")
        ttk.Button(content,text="Gotowe",command=dialog.destroy,style="Accent.TButton").pack(side="right")
    def speech_status(self,event,message):
        if self.speech.session and self.speech.session[0] is event:
            self.voice_notice.set(message)
            if "Brak glosu" in message:self.msg(message)
    def speak_rows(self,rows,target):
        if self.read_captions.get():
            text=self.speech_tracker.update(target,rows)
            if text:self.speech.submit(target,text,RATES[self.speech_rate.get()])
    def expiry_seconds(self):
        return 0 if self.caption_expiry.get()==EXPIRIES[0] else int(self.caption_expiry.get().split()[0])
    def cancel_caption_timer(self):
        if self.caption_timer is not None:
            self.root.after_cancel(self.caption_timer);self.caption_timer=None
        self.caption_clock.reset()
    def overlay_expiry(self,token,result):
        if not self.caption_live or not self.expiry_seconds():return
        now=time.monotonic()
        rows=result.visible_rows if result.visible_rows is not None else result.rows
        if self.caption_clock.observe(rows,self.expiry_seconds(),now):
            if self.caption_timer is not None:self.root.after_cancel(self.caption_timer)
            self.caption_timer=None
            deadline=self.caption_clock.deadline
            if deadline is not None:
                def expire():
                    self.caption_timer=None
                    if self.job is token and not token.is_set() and self.overlay_item is not None:
                        self.overlay_canvas.itemconfigure(self.overlay_item,state="hidden")
                self.caption_timer=self.root.after(max(1,round((deadline-now)*1000)),expire)
        if self.overlay_item is not None:
            self.overlay_canvas.itemconfigure(self.overlay_item,state="hidden" if self.caption_clock.expired(now) else "normal")
    def detector(self):
        return (lambda text:detect_language(text,self.ocr_dictionary)) if self.smart_flags["detect"].get() else None
    def ocr_options(self,source,hover=False):
        tags=tuple(tag for tag in (matching_language("en",self.available_ocr),matching_language("pl",self.available_ocr)) if tag)
        return OCRSettings(self.smart_flags["enhance"].get(),self.smart_flags["detect"].get() and source=="auto" and not hover,tags,self.ocr_dictionary if source in ("en","pl","auto") else None)

    def warm_local(self):
        if self.closing or self.job or not (self.offline_mode.get() or self.hybrid.get()):return
        source,target,_,_=self.settings()
        if not self.models.supports(source,target):return
        if self.warming and self.warming.is_alive():return
        device=self.model_device();cancel=self.warm_cancel
        def warm():
            try:self.models.warm(source,target,cancel,device)
            except Exception:pass # actual translation reports errors, never disables offline.
        self.warming=threading.Thread(target=warm,daemon=True);self.warming.start()
    def model_status(self):
        count=sum(self.models.available(pair) for pair in MODELS)
        if self.offline_mode.get():
            return ("OFFLINE • lokalne modele EN ↔ PL gotowe" if count==2 else
                    f"OFFLINE • {count}/2 modeli • nieznane teksty bez modelu pozostają oryginalne")
        return (("HYBRYDOWY • modele lokalne gotowe" if self.hybrid.get() else "ONLINE • modele lokalne gotowe – zaznacz Tylko offline") if count==2 else
                "Zainstaluj jednorazowo modele EN ↔ PL (~139 MB + silnik).")
    def install_local_models(self):
        if self.job:return
        if all(self.models.available(pair) for pair in MODELS):
            self.offline_mode.set(True);self.save_preferences()
            self.msg("Aktywowano lokalne tłumaczenie EN ↔ PL. Internet nie jest potrzebny.");return
        if not messagebox.askyesno("Modele offline", "Pobrać dwa modele Argos EN ↔ PL (ok. 139 MB) i biblioteki silnika CPU? Instalacja jest jednorazowa, do lokalnego folderu użytkownika. Nie wysyła napisów ani obrazów. Potem można tłumaczyć nowe teksty bez internetu.", parent=self.root):return
        def run(token):
            self.models.install(token,lambda message:self.post(self.msg,message))
        def ready():
            self.offline_mode.set(True);self.save_preferences()
            self.msg("Modele EN ↔ PL zainstalowane i sprawdzone. Tłumaczenie offline aktywne.")
        self.launch_job(run,"Przygotowuję lokalne modele…",ready)
    def save_preferences(self):
        if self.model_profile()=="offline":self.offline_mode.set(True)
        self.local_notice.set(self.model_status())
        if not self.read_captions.get():self.speech.stop()
        if not self.memory:return
        try:
            self.memory.set_preference("hybrid_fallback",self.hybrid.get())
            self.memory.set_preference("quick_hide",self.quick_hide.get())
            self.memory.set_preference("read_captions",self.read_captions.get())
            for i,v in enumerate(EXPIRIES):self.memory.set_preference("expiry_"+str(i),self.caption_expiry.get()==v)
            for i,v in enumerate(RATES):self.memory.set_preference("voice_rate_"+str(i),self.speech_rate.get()==v)
            self.memory.set_preference("save",self.save_memory.get())
            self.memory.set_preference("offline",self.offline_mode.get())
            for key in PROFILE_LABELS.values():self.memory.set_preference("profile_"+key,self.model_profile()==key)
            for key,var in self.smart_flags.items():self.memory.set_preference("smart_"+key,var.get())
            self.memory.set_preference("device_auto",self.model_device()=="auto")
            self.memory.set_preference("device_gpu",self.model_device()=="gpu")
            self.memory.set_preference("direct_text",self.direct_text.get())
            self.memory.set_preference("silent_read",self.silent_read.get())
            self.memory.set_preference("dictionary_enabled",self.dictionary_enabled.get())
            for index,value in enumerate(REFRESH_OPTIONS):
                self.memory.set_preference("refresh_"+str(index),self.interval.get()==value)
            self.root.after(150,self.warm_local)
        except Exception as e:self.memory_notice.set("Nie zapisano ustawień: "+str(e))
    def new_translator(self,source,target,ocr_hint=None):
        # Snapshot Tk variables on the GUI thread before starting any worker.
        offline=self.offline_mode.get() or self.model_profile()=="offline"
        profile=self.model_profile();device=self.model_device();detector=self.detector()
        batch=(lambda texts,cancel:self.models.translate_many(source,target,texts,cancel,profile=profile,device=device,language_detector=detector)) if offline and self.models.supports(source,target) else None
        fallback=(lambda text,cancel:self.models.translate(source,target,text,cancel,profile=profile,device=device,language_detector=detector)) if not offline and self.hybrid.get() and self.models.supports(source,target) else None
        # OCR correction runs locally for both online and offline translation.
        lang=base_lang(source if source!="auto" else ocr_hint)
        correction=None
        if self.dictionary_enabled.get():
            if source=="auto" and detector:
                def correction(text):
                    actual=detector(text)
                    return self.ocr_dictionary.correct(text,actual) if actual else text
            elif lang in ("en","pl"):
                correction=lambda text:self.ocr_dictionary.correct(text,lang)
            elif source=="auto" and target in ("en","pl"):
                # The default Windows language is not necessarily the detected
                # text language. Correct only with strong local EN/PL evidence.
                def correction(text):
                    pl,en=language_evidence(text)
                    if pl>=8 and pl>en+4:return self.ocr_dictionary.correct(text,"pl")
                    if en>=8 and en>pl+4:return self.ocr_dictionary.correct(text,"en")
                    return text
        return Translator(source,target,memory=self.memory,offline=offline,local_batch_request=batch,fallback_request=fallback,profile=profile,ocr_corrector=correction,save=self.save_memory.get(),context=self.smart_flags["context"].get(),glossary=self.smart_flags["glossary"].get(),language_detector=detector,
                          on_memory_error=lambda error:self.post(self.memory_notice.set,"Błąd pamięci • "+error))
    def msg(self,text):self.status.set(text)
    def set_busy(self,yes):
        for control,state in self.controls:control.configure(state="disabled" if yes else state)
        self.stop_button.configure(state="normal" if yes else "disabled")
        self.refresh_button.configure(state="normal" if yes and self.pin_requests is not None else "disabled")
        if yes:self.progress.start(12)
        else:self.progress.stop()
    def post(self,fn,*args):self.events.put((fn,args))
    def dispatch(self):
        if self.closing:return
        try:
            for _ in range(25):
                fn,args=self.events.get_nowait();fn(*args)
        except queue.Empty:pass
        except Exception as e:self.msg(str(e))
        self.root.after(25,self.dispatch)
    def allow(self):
        if self.offline_mode.get() or self.model_profile()=="offline":return True
        if self.consent:return True
        self.consent=messagebox.askyesno("Tłumaczenie online","Rozpoznawanie odbywa się lokalnie. Wyłącznie odczytany tekst zostanie wysłany do publicznej usługi Google Translate; obraz nie jest wysyłany. Usługa może mieć limity. Gdy zapamiętywanie jest włączone, teksty i tłumaczenia są zapisywane lokalnie w pamięci programu. Kontynuować?",parent=self.root)
        return self.consent
    def settings(self):
        source=code(self.src.get());target=code(self.dst.get());ocr=code(self.ocr.get()) if source=="auto" else source
        return source,target,ocr,STYLES[self.style.get()]
    def language_help(self):
        if not self.job:self.check_language(help_mode=True)
    def check_language(self,callback=None,help_mode=False,after_install=False,language_override=None):
        if self.job:return
        language=language_override or self.settings()[2];available=[]
        def run(token):
            with NativeEngine("auto",token) as engine:available.extend(engine.languages())
        def checked():
            self.available_ocr=list(available)
            tag=matching_language(language,available)
            names=", ".join(str(x.get("Tag","")) for x in available) or "brak"
            if tag:
                self.msg(f"OCR gotowy • dostępne modele: {names}")
                if help_mode:
                    messagebox.showinfo("Języki OCR",f"Wybrany model OCR jest gotowy.\nDostępne modele: {names}\n\nMożesz od razu tłumaczyć obraz.",parent=self.root)
                if callback:callback(tag)
                return
            if after_install:
                messagebox.showwarning("OCR",f"Windows jeszcze nie udostępnia modelu OCR. Uruchom ponownie komputer i sprawdź. Dostępne modele: {names}",parent=self.root)
                return
            selected="en" if language=="auto" else language
            name=LANGUAGES.get(selected,selected)
            if not messagebox.askyesno("Brak pakietu OCR",f"Potrzebny model: {name}.\nDostępne modele: {names}\n\nPobrać i zainstalować oficjalny pakiet OCR z Windows Update? Windows może poprosić o zgodę administratora. Język systemu nie zostanie zmieniony.",parent=self.root):
                self.msg("Nie zainstalowano OCR. Wybierz inny model lub kliknij Języki OCR Windows.")
                return
            self.install_ocr(selected,callback,help_mode,language_override)
        self.launch_job(run,"Sprawdzam pakiety OCR Windows…",checked)
    def install_ocr(self,language,callback,help_mode,language_override=None):
        result=[];self.installing=True
        def run(token):result.append(install_language(language))
        def installed():
            status=result[0]
            if status==0:
                self.check_language(callback,help_mode,after_install=True,language_override=language_override)
            elif status==21:
                self.msg("Pakiet OCR wymaga ponownego uruchomienia Windows.")
                messagebox.showinfo("OCR","Instalacja wymaga ponownego uruchomienia Windows. Zapisz swoją pracę, uruchom komputer ponownie i otwórz translator.",parent=self.root)
            elif status==20:
                self.msg("Windows nie oferuje pakietu OCR dla tego języka.")
                messagebox.showwarning("OCR","Windows nie oferuje tego modelu OCR. Wybierz dostępny język rozpoznawania.",parent=self.root)
            elif status==23:
                self.msg("Brak zgody administratora lub instalator nie został uruchomiony.")
                messagebox.showwarning("OCR","Instalacja nie została uruchomiona. Spróbuj ponownie i zaakceptuj komunikat Windows UAC.",parent=self.root)
            else:
                self.msg("Instalacja nie powiodła się. Sprawdź Windows Update.")
                if messagebox.askyesno("OCR","Windows nie zainstalował pakietu. Sprawdź połączenie, Windows Update i opcjonalne składniki. Otworzyć ustawienia języka?",parent=self.root):
                    try:os.startfile("ms-settings:regionlanguage")
                    except OSError:pass
        self.launch_job(run,"Instalacja OCR przez Windows Update. Może potrwać kilka minut…",installed)
        self.stop_button.configure(state="disabled")
    def loaded(self,img,name,path=None,auto=True):
        self.load_serial+=1
        self.original=img;self.result=None;self.source_name=name;self.input_path=Path(path).resolve() if path else None;self.left.set(img);self.right.set(None)
        automatic=auto and self.auto_images.get()
        self.msg(f"Wczytano: {name} • {img.width} × {img.height} px. "+("Tłumaczę automatycznie…" if automatic else "Kliknij Tłumacz obraz."))
        if automatic:
            if self.job:self.pending_auto=True
            else:self.root.after_idle(self.auto_loaded,self.load_serial)
    def auto_loaded(self,serial):
        if not self.closing and not self.job and self.auto_images.get() and serial==self.load_serial and self.original is not None:
            self.translate_image()
    def after_selection(self,callback=None):
        if callback:self.root.after(100,callback)
        elif self.auto_screen.get():self.root.after(100,self.start_live)
    def on_map(self,event):
        if event.widget is self.root and self.live and self.result:
            self.left.set(self.original);self.right.set(self.result.image)
    def open_image(self):
        if self.job:return
        p=filedialog.askopenfilename(parent=self.root,filetypes=[("Obrazy","*.png *.jpg *.jpeg *.bmp *.webp *.tiff *.tif"),("Wszystkie","*.*")])
        if not p:return
        try:self.loaded(load_image(p),Path(p).stem,p)
        except Exception as e:messagebox.showerror("Obraz",str(e),parent=self.root)
    def clipboard(self):
        if self.job:return
        try:
            data=ImageGrab.grabclipboard()
            if isinstance(data,Image.Image):self.loaded(data.convert("RGB"),"schowek")
            elif isinstance(data,list) and data:self.loaded(load_image(data[0]),Path(data[0]).stem,data[0])
            else:raise ValueError("Schowek nie zawiera obrazu. Użyj Win+Shift+S.")
        except Exception as e:messagebox.showerror("Schowek",str(e),parent=self.root)
    def launch_job(self,fn,description,on_success=None):
        if self.job:return
        self.speech.stop();self.speech_tracker.reset()
        token=self.job=threading.Event();self.set_busy(True);self.msg(description)
        def run():
            try:fn(token)
            except Exception as e:self.post(self.finished,token,str(e))
            else:self.post(self.finished,token,"",on_success)
        self.thread=threading.Thread(target=run,daemon=True);self.thread.start()
    def finished(self,token,error,on_success=None):
        if self.job is not token:return
        was_live=self.live;self.live=False
        if was_live or error or token.is_set():self.speech.stop()
        pending=self.pending_auto;self.pending_auto=False
        self.release_pin();self.drop_overlay();self.job=None;self.installing=False;self.set_busy(False);self.local_notice.set(self.model_status())
        if was_live or self.root.state()=="iconic":self.root.deiconify()
        if token.is_set():self.msg("Zatrzymano.")
        elif error:self.msg(error);messagebox.showwarning("Torstein Visual Translator",error,parent=self.root)
        elif was_live:self.msg("Sesja ekranu zakończona.")
        elif on_success:on_success()
        elif pending:self.root.after_idle(self.auto_loaded,self.load_serial)
        if was_live and self.result:
            self.left.set(self.original);self.right.set(self.result.image)
    def open_pdf(self):
        if self.job:return
        p=filedialog.askopenfilename(parent=self.root,filetypes=[("PDF","*.pdf")])
        if not p:return
        page=simpledialog.askinteger("PDF","Którą stronę zamienić na obraz?",minvalue=1,maxvalue=100000,initialvalue=1,parent=self.root)
        if page is None:return
        def run(token):
            with NativeEngine("auto",token,timeout=65) as engine:img=engine.pdf_image(p,page)
            if not token.is_set():self.post(self.loaded,img,Path(p).stem+f"_strona_{page}")
        self.launch_job(run,"Renderuję stronę PDF…")
    def camera(self):
        if self.job:return
        if not messagebox.askyesno("Aparat","Wykonać pojedyncze zdjęcie domyślną kamerą Windows (bez nagrywania dźwięku)?",parent=self.root):return
        def run(token):
            try:
                with NativeEngine("auto",token,timeout=65) as engine:img=engine.camera_image()
            except Exception as e:raise RuntimeError("Aparat niedostępny: "+str(e)+". Możesz zrobić zdjęcie aplikacją Aparat Windows i otworzyć plik.")
            if not token.is_set():self.post(self.loaded,img,"kamera")
        self.launch_job(run,"Wykonuję zdjęcie…")
    def select_area(self,callback=None):
        if self.job or self.selection:return
        self.root.withdraw()
        def choose():
            try:
                img=ImageGrab.grab();sw=self.root.winfo_screenwidth();sh=self.root.winfo_screenheight()
                w=self.selection=tk.Toplevel(self.root);w.overrideredirect(True);w.attributes("-topmost",True);w.geometry(f"{sw}x{sh}+0+0")
                c=tk.Canvas(w,cursor="cross",highlightthickness=0);c.pack(fill="both",expand=True)
                c.photo=ImageTk.PhotoImage(img.resize((sw,sh)));c.create_image(0,0,image=c.photo,anchor="nw")
                c.create_rectangle(12,12,min(sw-12,710),54,fill=BG,outline=ACCENT)
                c.create_text(24,33,text="Przeciągnij, aby zaznaczyć obszar tekstu • Esc: anuluj",font=("Segoe UI",14,"bold"),fill=FG,anchor="w")
                start=[0,0];rect=[None]
                def down(e):start[:]=[e.x,e.y];rect[0]=c.create_rectangle(e.x,e.y,e.x,e.y,outline=ACCENT,width=3)
                def move(e):
                    if rect[0]:c.coords(rect[0],start[0],start[1],e.x,e.y)
                def finish(e=None):
                    chosen=False
                    if e:
                        a,b=sorted((start[0],e.x));d,f=sorted((start[1],e.y))
                        if b-a>20 and f-d>12:
                            self.region=(round(a*img.width/sw),round(d*img.height/sh),round(b*img.width/sw),round(f*img.height/sh))
                            x,y,r,b=self.region;self.region_label.configure(text=f"Obszar: {r-x} × {b-y} px");self.loaded(img.crop(self.region),"ekran",auto=False);chosen=True
                    w.destroy();self.selection=None;self.root.deiconify();self.root.lift()
                    if chosen:self.after_selection(callback)
                c.bind("<ButtonPress-1>",down);c.bind("<B1-Motion>",move);c.bind("<ButtonRelease-1>",finish);w.bind("<Escape>",lambda e:finish());w.focus_force()
            except Exception as e:self.selection=None;self.root.deiconify();messagebox.showerror("Ekran",str(e),parent=self.root)
        self.root.after(250,choose)
    def process(self,engine,translator,img,token,style,limit,on_progress=None):
        data=engine.recognize(img)
        if (int(data["width"]),int(data["height"]))!=img.size:raise RuntimeError("Silnik OCR zwrócił niezgodny rozmiar obrazu.")
        lines=normalize_lines(data["lines"],img.size)
        if token.is_set():raise InterruptedError("Anulowano.")
        def partial(rows,skipped):
            if on_progress and not token.is_set():on_progress(render(img,rows,style,skipped))
        rows,skipped=translator.rows(lines,token,limit,partial if on_progress else None)
        return render(img,rows,style,skipped)
    def translate_image(self,checked_tag=None):
        if self.job:return
        if self.original is None:messagebox.showinfo("Obraz","Najpierw otwórz obraz lub zaznacz ekran.");return
        if checked_tag is None:self.check_language(self.translate_image);return
        if not self.allow():return
        source,target,ocr,style=self.settings();ocr=checked_tag;img=self.original.copy();translator=self.new_translator(source,target,ocr_hint=ocr);ocr_options=self.ocr_options(source)
        def run(token):
            with NativeEngine(ocr,token) as engine:
                result=self.process(ocr_options.wrap(engine),translator,img,token,style,120,lambda r:self.post(self.show_result,token,img,r,True))
            if not token.is_set():self.post(self.show_result,token,img,result)
        self.launch_job(run,"Rozpoznaję tekst i tłumaczę wiersze…")
    def show_result(self,token,img,result,partial=False):
        if self.job is not token or token.is_set():return
        self.original=img;self.result=result
        if not partial:self.speak_rows(result.rows,code(self.dst.get()))
        if not self.live or self.root.state()!="iconic":self.left.set(img);self.right.set(result.image)
        errs=sum(bool(row.error) for row in result.rows)
        translated=sum(not row.error and row.translation!=row.line.text for row in result.rows)
        self.msg((f"OFFLINE • {self.models.backend} • " if self.offline_mode.get() else "")+("Tłumaczenie w toku • " if partial else "")+f"OCR: {len(result.rows)} wierszy • przetłumaczono {translated}"+((f" • bez tłumaczenia: {errs} (oryginał zachowany)" if self.offline_mode.get() else f" • błędy: {errs} (oryginał zachowany)") if errs else "")+(f" • pominięto {result.skipped} – wybierz mniejszy obszar" if result.skipped else ""))
    def change_opacity(self,*args):
        value=int(self.opacity.get());self.opacity_label.configure(text=f"{value}%")
        if self.overlay:
            try:self.overlay.attributes("-alpha",value/100)
            except Exception:pass
    def make_overlay(self):
        self.drop_overlay();x,y,r,b=self.region
        w=self.overlay=tk.Toplevel(self.root);w.overrideredirect(True);w.attributes("-topmost",True)
        w.geometry(f"{r-x}x{b-y}+{max(0,x)}+{max(0,y)}");w.configure(bg=KEY);w.attributes("-transparentcolor",KEY);w.attributes("-alpha",self.opacity.get()/100)
        self.overlay_canvas=tk.Canvas(w,bg=KEY,highlightthickness=0,borderwidth=0);self.overlay_canvas.pack(fill="both",expand=True)
        w.update_idletasks();self.overlay_hwnd=configure_overlay(w)
        if self.overlay_hwnd and (x<0 or y<0):
            ctypes.windll.user32.SetWindowPos(self.overlay_hwnd,ctypes.c_void_p(-1),x,y,r-x,b-y,0x0010)
    def probe_capture(self):
        """One short calibration: verify the background is captured instead of our overlay."""
        w=self.overlay
        if not w or sys.platform!="win32":return False
        x,y,r,b=self.region
        size=min(28,r-x-4,b-y-4)
        if size<10:return False
        sample=(x+2,y+2,x+2+size,y+2+size)
        base=None;marker=None;ok=False
        try:
            w.withdraw()
            base=tk.Toplevel(self.root);base.overrideredirect(True);base.attributes("-topmost",True)
            base.configure(bg="#%02x%02x%02x"%PROBE_BASE);base.geometry(f"{size}x{size}+{sample[0]}+{sample[1]}")
            base.lift();base.update_idletasks();compositor_sync()
            time.sleep(.025)
            baseline=capture_screen(sample)
            if not color_matches(baseline,PROBE_BASE):return False
            w.attributes("-alpha",1.0);w.deiconify();w.update_idletasks();self.overlay_hwnd=configure_overlay(w)
            marker=self.overlay_canvas.create_rectangle(2,2,2+size,2+size,fill="#%02x%02x%02x"%PROBE_MARK,width=0)
            # Verify the marker is actually on-screen with capture protection disabled.
            # Otherwise a background-only capture could be a false positive if the overlay is hidden.
            affinity(self.overlay_hwnd,0)
            w.lift();w.update_idletasks();compositor_sync();time.sleep(.035)
            visible=ImageGrab.grab(bbox=sample,include_layered_windows=True)
            if not color_matches(visible,PROBE_MARK):return False
            for mode in (0x11,0):
                affinity(self.overlay_hwnd,mode)
                w.lift();w.update_idletasks();compositor_sync();time.sleep(.025)
                if color_matches(capture_screen(sample),PROBE_BASE):
                    ok=True;break
            return ok
        except (OSError,tk.TclError,RuntimeError,AttributeError):
            return False
        finally:
            if marker is not None:self.overlay_canvas.delete(marker)
            if base is not None:base.destroy()
            w.deiconify();w.attributes("-alpha",self.opacity.get()/100);w.update_idletasks()
            # Preserve the affinity setting that passed the probe; never reset it on stable captures.
            compositor_sync()
    def drop_overlay(self):
        self.cancel_caption_timer();self.caption_live=False
        if self.hover_control:self.hover_control.update(None)
        if self.hover_window:
            try:self.hover_window.destroy()
            except tk.TclError:pass
        self.hover_control=None;self.hover_window=None;self.hover_heading=None;self.hover_text=None
        if self.overlay:
            try:self.overlay.destroy()
            except tk.TclError:pass
        self.overlay=None;self.overlay_canvas=None;self.overlay_photo=None;self.overlay_item=None;self.overlay_digest=None;self.overlay_hwnd=None;self.capture_stable=False;self.fast_target=None;self.fast_rect=None;self.fast_visible=False
    def overlay_result(self,token,img,result,partial=False):
        if self.job is not token or token.is_set() or not self.overlay:return
        # Magenta color key: all pixels outside recognized text remain genuinely transparent.
        digest=hashlib.blake2b(result.overlay.tobytes(),digest_size=12).digest()
        if digest!=self.overlay_digest:
            # Replace the existing canvas item atomically; do not delete/recreate the overlay.
            keyed=Image.new("RGBA",img.size,(255,0,255,255));keyed.alpha_composite(result.overlay)
            photo=ImageTk.PhotoImage(keyed.convert("RGB"))
            if self.overlay_item is None:self.overlay_item=self.overlay_canvas.create_image(0,0,image=photo,anchor="nw")
            else:self.overlay_canvas.itemconfigure(self.overlay_item,image=photo)
            self.overlay_photo=photo;self.overlay_digest=digest
        self.overlay_expiry(token,result)
        self.show_result(token,img,result,partial)
    def capture(self,token,region):
        event=threading.Event();box={}
        def begin():
            if token.is_set() or self.job is not token:event.set();return
            # The control panel may be restored to stop the session. Pause until minimized.
            if self.root.state()!="iconic":
                self.msg("Nakładka aktywna. Zminimalizuj panel, aby kontynuować skanowanie, lub kliknij Zatrzymaj.")
                box["paused"]=True;event.set();return
            if self.capture_stable:
                try:box["image"]=capture_screen(region)
                except Exception as e:box["error"]=e
                finally:event.set()
                return
            # Compatibility fallback is explicit: a short capture with the overlay hidden.
            if self.overlay:self.overlay.withdraw()
            def take():
                try:
                    if not token.is_set():
                        compositor_sync();box["image"]=capture_screen(region)
                except Exception as e:box["error"]=e
                finally:
                    if self.overlay and not token.is_set():
                        try:self.overlay.deiconify();self.overlay.update_idletasks();configure_overlay(self.overlay)
                        except Exception as e:box["error"]=e
                    event.set()
            self.root.after(20,take)
        self.post(begin)
        while not event.wait(.1):
            if token.is_set():return None
        if "error" in box:raise box["error"]
        return box.get("image")
    def start_full_screen(self):
        if self.job or self.selection:return
        try:
            # Grab dimensions in physical pixels, just as for selection.
            w,h=ImageGrab.grab().size
            self.region=(0,0,w,h);self.region_label.configure(text=f"Obszar: cały ekran {w} × {h}")
            self.start_live()
        except Exception as e:messagebox.showerror("Ekran",str(e),parent=self.root)
    def start_live(self,checked_tag=None):
        if self.job:return
        if self.region is None:self.select_area(self.start_live);return
        if checked_tag is None:self.check_language(self.start_live);return
        if not self.allow():return
        source,target,ocr,style=self.settings();ocr=checked_tag;region=self.region;period=refresh_period(self.interval.get())
        translator=self.new_translator(source,target,ocr_hint=ocr)
        ocr_options=self.ocr_options(source);adaptive=self.smart_flags["adaptive"].get();stable=self.smart_flags["stable"].get()
        pinned=self.mode.get()==MODE_PIN
        keep=self.mode.get()==MODE_KEEP
        quick=self.quick_hide.get() and not pinned and not keep
        try:
            self.make_overlay();self.caption_live=not pinned and not keep
            if pinned:
                # The overlay is blank during the initial capture. No periodic capture happens.
                self.pin_requests=PinRequests()
            else:self.capture_stable=self.probe_capture()
            if not pinned and not self.capture_stable:
                if not messagebox.askyesno("Tryb zgodności","Nie udało się potwierdzić przechwytywania bez ukrywania nakładki. Czy użyć trybu zgodności? Może on powodować krótkie miganie. Jeśli nie, wybierz tryb stały (ręczne odświeżanie).",parent=self.root):
                    self.drop_overlay();return
                period=max(1.5,period)
            self.live=True;self.input_path=None;self.source_name="ekran";self.root.iconify()
        except Exception as e:self.release_pin();self.drop_overlay();self.live=False;messagebox.showerror("Nakładka",str(e));return
        if pinned:
            requests=self.pin_requests
            def pin_run(token):
                def translate(img):
                    with NativeEngine(ocr,token) as engine:
                        return self.process(ocr_options.wrap(engine),translator,img,token,style,120)
                run_pinned_loop(token,requests,lambda:self.capture(token,region),translate,
                    lambda img,result:self.post(self.publish_pin,token,img,result),
                    lambda error:self.post(self.pin_failed,token,str(error)))
            self.launch_job(pin_run,"Stała nakładka: tłumaczę ekran, następnie wstrzymuję skanowanie…")
            self.hotkeys=OverlayHotkeys(lambda action:self.post(self.pin_hotkey,action))
            self.hotkeys.start()
            return
        def run(token):
            last=None;last_error=False;retry_at=0.0
            incremental=IncrementalOCR()
            steady=SteadyRows(persistent=keep,stable=stable,quick=quick);tiles={};scan=AdaptiveScan(period,adaptive)
            with NativeEngine(ocr,token) as native:
                engine=ocr_options.wrap(native)
                while not token.is_set():
                    started=time.monotonic();img=self.capture(token,region)
                    if img is None:
                        token.wait(.3);continue
                    digest=hashlib.blake2b(img.tobytes(),digest_size=12).digest()
                    if digest==last and not steady.needs_followup and (not last_error or started<retry_at):
                        token.wait(next_delay(started,scan.observe(False)));continue
                    scan.observe(digest!=last)
                    lines=incremental.recognize(engine,img,force=steady.needs_followup or digest==last)
                    if quick and steady.prune(translator.prepare_lines(lines[:40])):
                        result=render(img,steady.committed,style,max(0,len(lines)-40),tile_cache=tiles)
                        result.rows=[]
                        self.post(self.overlay_result,token,img,result,True)
                    def partial(rows,skipped):
                        if not token.is_set():
                            visible=steady.partial(rows)
                            result=render(img,visible,style,skipped,tile_cache=tiles)
                            # Text export still uses the real current OCR rows, not lingering overlays.
                            result.rows=rows
                            self.post(self.overlay_result,token,img,result,True)
                    rows,skipped=translator.rows(lines,token,40,partial)
                    visible=steady.complete(rows)
                    result=render(img,visible,style,skipped,tile_cache=tiles)
                    result.rows=rows
                    last=digest;last_error=any(row.error for row in rows);retry_at=time.monotonic()+8
                    self.post(self.overlay_result,token,img,result)
                    token.wait(next_delay(started,scan.period))
        self.launch_job(run,("Nakładka stabilna" if self.capture_stable else "Nakładka w trybie zgodności")+". Przywróć panel z paska zadań, aby zakończyć.")
    def choose_fast_window(self):
        if self.job or self.selection:return
        try:targets=list_windows()
        except Exception as e:messagebox.showerror("Szybkie tłumaczenie",str(e),parent=self.root);return
        if not targets:
            messagebox.showinfo("Szybkie tłumaczenie","Otwórz najpierw grę lub program w trybie okna.",parent=self.root);return
        dialog=tk.Toplevel(self.root);dialog.title("Wybierz okno do tłumaczenia");dialog.geometry("660x390");dialog.configure(bg=BG);dialog.transient(self.root);dialog.grab_set()
        ttk.Label(dialog,text="Wybierz okno gry lub programu",style="PanelTitle.TLabel").pack(anchor="w",padx=15,pady=12)
        frame=ttk.Frame(dialog);frame.pack(fill="both",expand=True,padx=15)
        choices=tk.Listbox(frame,bg=FIELD,fg=FG,selectbackground="#287767",selectforeground=FG,highlightthickness=0,font=("Segoe UI",11))
        scroll=ttk.Scrollbar(frame,orient="vertical",command=choices.yview);choices.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");choices.pack(side="left",fill="both",expand=True)
        for t in targets:choices.insert("end",t.title)
        choices.selection_set(0)
        def select(event=None):
            selected=choices.curselection()
            if not selected:return
            target=targets[selected[0]];dialog.destroy();self.start_fast_window(target)
        choices.bind("<Double-Button-1>",select);choices.bind("<Return>",select)
        ttk.Button(dialog,text="Rozpocznij tłumaczenie",style="Accent.TButton",command=select).pack(pady=12)
        choices.focus_set()
    def start_hover(self):
        if self.job or self.selection:return
        if sys.platform!="win32":
            messagebox.showwarning("Tłumacz pod kursorem","Ten tryb wymaga Windows.",parent=self.root);return
        mode=self.hover_direction.get()
        langs=["en","pl"] if mode==HOVER_AUTO else (["en"] if mode==HOVER_EN_PL else ["pl"])
        tags={}
        def check_next(index):
            if index>=len(langs):
                self.begin_hover(mode,tags);return
            lang=langs[index]
            def checked(tag):
                tags[lang]=tag;check_next(index+1)
            self.check_language(checked,language_override=lang)
        check_next(0)
    def begin_hover(self,mode,tags):
        if self.job or not self.allow():return
        translators={src:self.new_translator(src,"pl" if src=="en" else "en") for src in tags}
        direct=self.direct_text.get()
        turbo=self.offline_mode.get() and self.model_profile() in ("turbo","ultra")
        ocr_options=self.ocr_options("auto",hover=True);adaptive=self.smart_flags["adaptive"].get();detector=self.detector()
        period=refresh_period(self.interval.get())
        self.drop_overlay()
        self.hover_control=control=HoverControl()
        self.live=True
        try:
            self.make_hover_window()
            self.root.iconify()
        except Exception as e:
            self.drop_overlay();self.live=False;messagebox.showerror("Tłumaczenie pod kursorem",str(e),parent=self.root);return
        def run(token):
            run_hover(token,control,mode,tags,translators,lambda rev,result:self.post(self.hover_result,token,rev,result),direct=direct,dwell=.10 if period<=.10 else (.20 if turbo else .30),period=period,ocr_settings=ocr_options,adaptive=adaptive,detector=detector)
        self.launch_job(run,"Tłumaczenie pod kursorem • zatrzymaj mysz nad tekstem. Ctrl+Alt+F9 kończy tryb.")
        self.hotkeys=OverlayHotkeys(lambda action:self.post(self.pin_hotkey,action));self.hotkeys.start()
        self.root.after(40,self.watch_hover,self.job)
    def make_hover_window(self):
        w=self.hover_window=tk.Toplevel(self.root)
        w.withdraw();w.overrideredirect(True);w.attributes("-topmost",True);w.attributes("-alpha",0.97)
        w.configure(background=ACCENT)
        panel=tk.Frame(w,bg="#162331",padx=13,pady=9);panel.pack(fill="both",expand=True,padx=1,pady=1)
        self.hover_heading=tk.Label(panel,text="EN → PL",bg="#162331",fg=ACCENT,font=("Segoe UI",10,"bold"),anchor="w")
        self.hover_heading.pack(fill="x")
        self.hover_text=tk.Label(panel,text="",bg="#162331",fg=FG,font=("Segoe UI",12),justify="left",anchor="w",wraplength=430)
        self.hover_text.pack(fill="x",pady=(3,0))
        w.update_idletasks();configure_overlay(w)
    def hide_hover(self):
        if self.hover_window:
            try:self.hover_window.withdraw()
            except tk.TclError:pass
    def watch_hover(self,token):
        if self.job is not token or token.is_set() or self.hover_control is None:return
        point=get_cursor() if self.root.state()=="iconic" else None
        if self.hover_control.update(point):
            self.hide_hover();self.cancel_caption_timer();self.speech_tracker.reset()
        self.root.after(40,self.watch_hover,token)
    def hover_result(self,token,revision,result):
        if self.job is not token or token.is_set() or not self.hover_control or not self.hover_control.current(revision):return
        point=get_cursor() if self.root.state()=="iconic" else None
        if point is None or self.hover_control.update(point):
            self.hide_hover();return
        if result is None:self.hide_hover();return
        source=result.source.upper();target="PL" if source=="EN" else "EN"
        self.hover_heading.configure(text=f"{source} → {target}"+(" • OFFLINE" if self.offline_mode.get() else ""))
        translated=result.error or result.translated
        if len(translated)>600:translated=translated[:597]+"…"
        self.hover_text.configure(text=translated,wraplength=max(100,min(430,result.monitor[2]-result.monitor[0]-36)))
        w=self.hover_window;w.update_idletasks()
        rect=tooltip_bounds(result.crop,result.monitor,result.point,(w.winfo_reqwidth(),w.winfo_reqheight()))
        if rect is None:
            self.hide_hover();self.msg("Brak miejsca na okienko tłumaczenia na tym monitorze.");return
        x,y,r,b=rect;w.geometry(f"{r-x}x{b-y}+{max(0,x)}+{max(0,y)}")
        # Show without stealing focus; native coordinates also support monitors left of the primary.
        w.update_idletasks();hwnd=configure_overlay(w)
        ctypes.windll.user32.SetWindowPos(hwnd,ctypes.c_void_p(-1),x,y,r-x,b-y,0x0010)
        if w.state()=="withdrawn":
            w.deiconify();w.update_idletasks()
            hwnd=configure_overlay(w)
            ctypes.windll.user32.SetWindowPos(hwnd,ctypes.c_void_p(-1),x,y,r-x,b-y,0x0010)
        if not result.error:
            self.speak_rows([Row(Line(result.original,(0,0,1,1)),result.translated)],target.lower())
            seconds=self.expiry_seconds()
            if seconds:
                if self.caption_timer is not None:self.root.after_cancel(self.caption_timer)
                def expire():
                    self.caption_timer=None
                    if self.job is token and not token.is_set() and self.hover_control and self.hover_control.current(revision):self.hide_hover()
                self.caption_timer=self.root.after(seconds*1000,expire)
        self.msg("Pod kursorem • "+source+" → "+target+" • "+("brak tłumaczenia" if result.error else "gotowe")+" • Ctrl+Alt+F9: zatrzymaj")
    def start_fast_window(self,target,checked_tag=None):
        if self.job:return
        if not target_exists(target):
            messagebox.showwarning("Szybkie tłumaczenie","Wybrane okno już nie istnieje.",parent=self.root);return
        if checked_tag is None:self.check_language(lambda tag:self.start_fast_window(target,tag));return
        if not self.allow():return
        source,destination,_,style=self.settings();translator=self.new_translator(source,destination,ocr_hint=checked_tag);period=refresh_period(self.interval.get());silent=self.silent_read.get();ocr_options=self.ocr_options(source);adaptive=self.smart_flags["adaptive"].get();stable=self.smart_flags["stable"].get()
        quick=self.quick_hide.get()
        try:
            self.region=bounds_candidates(target)[0]
            self.make_overlay();self.caption_live=True;self.overlay.withdraw()
            self.fast_target=target;self.fast_rect=None;self.fast_visible=False
            self.region_label.configure(text="Okno: "+target.title[:42])
            self.live=True;self.source_name="okno";self.input_path=None
            self.root.iconify()
        except Exception as e:
            self.drop_overlay();self.live=False;messagebox.showerror("Szybkie tłumaczenie",str(e),parent=self.root);return
        def run(token):
            run_window(token,target,source,destination,checked_tag,style,
                       lambda img,result,pending:self.post(self.fast_result,token,target,img,result,pending),
                       lambda message:self.post(self.fast_status,token,message),translator=translator,period=period,silent=silent,ocr_settings=ocr_options,adaptive=adaptive,stable=stable,quick=quick)
        self.launch_job(run,f"{'Cichy odczyt + OCR' if silent else 'Szybkie tłumaczenie okna'}: cel {period:.1f} s • uruchamiam przechwytywanie…")
        self.hotkeys=OverlayHotkeys(lambda action:self.post(self.pin_hotkey,action));self.hotkeys.start()
        self.root.after(120,lambda:activate(target) if self.fast_target==target else None)
        self.root.after(150,self.watch_fast_window,self.job,target)
    def fast_status(self,token,message):
        if self.job is token and not token.is_set():self.msg(message)
    def move_fast_overlay(self,rect):
        if rect==self.fast_rect:return
        x,y,r,b=rect
        self.overlay.geometry(f"{r-x}x{b-y}+{max(0,x)}+{max(0,y)}")
        self.overlay.update_idletasks()
        if self.overlay_hwnd:ctypes.windll.user32.SetWindowPos(self.overlay_hwnd,ctypes.c_void_p(-1),x,y,r-x,b-y,0x0010)
        self.fast_rect=rect
    def fast_visibility(self,show):
        if show==self.fast_visible or not self.overlay:return
        if show:
            self.overlay.deiconify();self.overlay.update_idletasks();self.overlay_hwnd=configure_overlay(self.overlay)
            if self.fast_rect:
                x,y,r,b=self.fast_rect
                ctypes.windll.user32.SetWindowPos(self.overlay_hwnd,ctypes.c_void_p(-1),x,y,r-x,b-y,0x0010)
        else:self.overlay.withdraw()
        self.fast_visible=show
    def watch_fast_window(self,token,target):
        if self.job is not token or token.is_set() or self.fast_target!=target:return
        if not target_exists(target):self.stop();return
        show=bool(self.overlay_item is not None and self.root.state()=="iconic" and target_active(target))
        if show and self.fast_rect:
            x,y,r,b=self.fast_rect
            try:
                rect=match_bounds(bounds_candidates(target),(r-x,b-y))
                self.move_fast_overlay(rect)
            except RuntimeError:show=False
        self.fast_visibility(show)
        self.root.after(120,self.watch_fast_window,token,target)
    def fast_result(self,token,target,img,result,pending):
        if self.job is not token or token.is_set() or self.fast_target!=target:return
        try:rect=match_bounds(bounds_candidates(target),img.size)
        except RuntimeError:return
        self.move_fast_overlay(rect)
        self.overlay_result(token,img,result,pending)
        self.fast_visibility(self.root.state()=="iconic" and target_active(target))
        mode=(f"Cichy odczyt • {sum(r.line.direct for r in result.rows)} bezpośrednio • OCR • " if self.silent_read.get() else "Szybkie OCR • ")
        self.msg((f"OFFLINE • {self.models.backend} • " if self.offline_mode.get() else "")+mode+("tłumaczę nowe wiersze…" if pending else f"{len(result.rows)} wierszy • {sum(bool(r.error) for r in result.rows)} bez tłumaczenia • Ctrl+Alt+F9: zatrzymaj"))
    def publish_pin(self,token,img,result):
        if self.job is not token or token.is_set() or self.pin_requests is None:return
        if result.overlay.getchannel("A").getbbox() is None:
            self.pin_failed(token,"Brak przetłumaczonych napisów (offline)." if self.offline_mode.get() else "Brak nowych przetłumaczonych napisów.")
            return
        self.overlay_result(token,img,result)
        self.progress.stop()
        keys=self.hotkeys.registered if self.hotkeys else set()
        shortcut="Ctrl+Alt+F8 – odśwież" if "refresh" in keys else "przycisk Odśwież na panelu"
        stop="Ctrl+Alt+F9 – zatrzymaj" if "stop" in keys else "Zatrzymaj na panelu"
        self.msg(f"Tłumaczenie przypięte • {shortcut} • {stop}.")
    def pin_failed(self,token,error):
        if self.job is not token or token.is_set():return
        self.progress.stop()
        suffix=" Poprzednie tłumaczenie pozostaje." if self.overlay_item is not None else " Kliknij Odśwież, aby spróbować ponownie."
        self.msg("Nie odświeżono: "+error+suffix)
        if self.overlay_item is None and self.root.state()=="iconic":self.root.deiconify()
    def pin_hotkey(self,action):
        if (self.pin_requests is None and self.fast_target is None and self.hover_control is None) or not self.job or self.job.is_set():return
        if action=="refresh":
            if self.hover_control:
                self.hover_control.update(get_cursor() if self.root.state()=="iconic" else None,force=True);self.hide_hover()
            else:self.refresh_pinned()
        elif action=="stop":self.stop()
    def refresh_pinned(self):
        if self.pin_requests is None or not self.job or self.job.is_set():return
        self.msg("Odświeżam przypięte tłumaczenie…")
        self.progress.start(12)
        if self.root.state()!="iconic":self.root.iconify()
        self.pin_requests.request()
    def release_pin(self):
        if self.hotkeys:self.hotkeys.close()
        self.hotkeys=None;self.pin_requests=None
    def stop(self):
        self.speech.stop()
        if self.job:self.job.set();self.msg("Zatrzymywanie…")
        self.release_pin()
        self.drop_overlay()
        if self.root.state()=="iconic":self.root.deiconify()
    def save_image(self):
        if not self.result:messagebox.showinfo("Eksport","Najpierw przetłumacz obraz.");return
        p=filedialog.asksaveasfilename(parent=self.root,initialfile=self.source_name+"_tlumaczenie.png",defaultextension=".png",filetypes=[("PNG","*.png"),("JPEG","*.jpg *.jpeg")])
        if p:
            try:
                if self.input_path and Path(p).resolve()==self.input_path:raise ValueError("Wybierz inną nazwę, aby zachować oryginał.")
                self.result.image.save(p);self.msg("Zapisano obraz: "+Path(p).name)
            except Exception as e:messagebox.showerror("Eksport",str(e))
    def translated_text(self):
        return "\n".join(row.translation if not row.error and row.translation else row.line.text for row in self.result.rows) if self.result else ""
    def copy_text(self):
        text=self.translated_text()
        if text:self.root.clipboard_clear();self.root.clipboard_append(text);self.msg("Skopiowano tłumaczenie.")
    def save_text(self):
        text=self.translated_text()
        if not text:return
        p=filedialog.asksaveasfilename(parent=self.root,defaultextension=".txt",initialfile=self.source_name+"_tlumaczenie.txt",filetypes=[("TXT","*.txt")])
        if p:
            try:Path(p).write_text(text,encoding="utf-8-sig");self.msg("Zapisano tekst: "+Path(p).name)
            except Exception as e:messagebox.showerror("Eksport",str(e))
    def close(self):
        if self.installing:
            messagebox.showinfo("OCR","Poczekaj na zakończenie instalacji pakietu Windows.",parent=self.root);return
        self.closing=True
        self.speech.stop()
        self.warm_cancel.set()
        if self.job:self.job.set()
        self.release_pin()
        self.drop_overlay()
        if self.thread and self.thread.is_alive():
            # Give cancellable OCR bridge a chance to release its child process / temp files.
            self.root.withdraw();deadline=time.monotonic()+3
            def wait():
                if self.thread.is_alive() and time.monotonic()<deadline:self.root.after(60,wait)
                else:self.root.destroy()
            wait()
        else:self.root.destroy()

def main():
    dpi_aware();root=tk.Tk()
    smoke="--smoke-ui" in sys.argv
    if smoke:
        import tempfile
        tmp=tempfile.TemporaryDirectory(prefix="torstein-memory-test-")
        app=App(root,Path(tmp.name)/"test.sqlite3")
    else:app=App(root)
    if smoke:
        img=Image.new("RGB",(640,300),"#21364a")
        result=render(img,[Row(Line("Welcome",(60,65,390,110)),"Witaj")])
        app.loaded(img,"demo",auto=False);app.result=result;app.right.set(result.image);root.update_idletasks();root.update()
        assert app.left.image.size==app.right.image.size
        # The default automations are enabled, but can independently be turned off.
        assert app.auto_images.get() and app.auto_screen.get()
        assert "Szybkie tłumaczenie" in app.fast_button.cget("text")
        assert app.hover_button.cget("text")=="Tłumacz pod kursorem"
        assert app.hover_direction.get()==HOVER_AUTO
        assert app.save_memory.get() and not app.offline_mode.get()
        assert app.dictionary_enabled.get() and app.interval.get()=="0,1 s"
        assert not app.silent_read.get()
        assert app.hybrid.get() and app.quick_hide.get() and not app.read_captions.get()
        app.open_caption_options();root.update()
        assert app.caption_dialog.winfo_exists()
        app.caption_expiry.set("2 s");app.save_preferences()
        assert app.memory.preference("expiry_2",False)
        app.caption_expiry.set("Bez limitu");app.save_preferences()
        app.caption_dialog.destroy();root.update()
        app.silent_read.set(True);app.save_preferences();assert app.memory.preference("silent_read",False)
        app.silent_read.set(False);app.save_preferences()
        assert app.ocr_dictionary.stats()["en"]>45000 and app.ocr_dictionary.stats()["pl"]>48000
        app.open_dictionary();root.update()
        dialog=app.dictionary_dialog
        dialog.language.set("Angielski (EN)")
        dialog.wrong.set("rnenu");dialog.right.set("menu")
        dialog.add();root.update()
        assert len(dialog.tree.get_children())==1
        assert app.ocr_dictionary.correct("rnenu","en")=="menu"
        dialog.window.destroy();root.update()
        app.interval.set("0,4 s");app.save_preferences()
        assert app.memory.preference("refresh_1",False)
        app.interval.set("0,1 s");app.save_preferences()
        print("Dictionary UI, custom rule and 100 ms timing selector verified")
        assert app.profile.get()=="Zrównoważony" and app.device.get()=="Auto NVIDIA / CPU"
        app.profile.set("Turbo");app.device.set("CPU (gry)");app.save_preferences()
        assert app.memory.preference("profile_turbo",False) and not app.memory.preference("device_auto",True)
        app.profile.set("Dokładny AI");app.save_preferences()
        assert app.model_profile()=="accurate" and app.memory.preference("profile_accurate",False)
        app.profile.set("Zrównoważony");app.device.set("Auto NVIDIA / CPU");app.save_preferences()
        assert not any(v.get() for v in app.smart_flags.values())
        app.profile.set("Gaming AI");app.apply_profile()
        assert all(v.get() for v in app.smart_flags.values()) and app.memory.preference("profile_gaming",False)
        app.open_smart_options();root.update()
        assert app.smart_dialog.winfo_exists()
        app.smart_dialog.destroy();root.update()
        app.profile.set("Offline AI");app.apply_profile()
        app.offline_mode.set(False);app.save_preferences()
        assert app.offline_mode.get() and app.allow()
        tr=app.new_translator("en","pl","en-US")
        assert tr.offline and tr.translate("Inventory",threading.Event())=="Ekwipunek"
        app.memory.delete([("en","pl","Inventory")])
        app.profile.set("Zrównoważony");app.apply_profile()
        app.offline_mode.set(False);app.save_preferences()
        assert not any(v.get() for v in app.smart_flags.values())
        print("Smart AI profiles, options, glossary and offline lock verified")
        app.memory.remember("en","pl","Welcome","Witaj")
        app.open_history();root.update()
        assert len(app.history_dialog.tree.get_children())==1
        app.history_dialog.close();root.update()
        app.offline_mode.set(True);app.save_preferences()
        assert app.allow() and app.new_translator("en","pl").translate("Welcome",threading.Event())=="Witaj"
        app.offline_mode.set(False);app.save_preferences()
        print("Memory UI, history and offline hit verified")
        image_calls=[];real_translate=app.translate_image
        app.translate_image=lambda: image_calls.append(True)
        app.loaded(img,"automatic demo");root.update()
        assert image_calls==[True]
        app.auto_images.set(False);app.loaded(img,"manual demo");root.update()
        assert image_calls==[True]
        app.auto_images.set(True);app.translate_image=real_translate
        screen_calls=[];real_live=app.start_live
        app.start_live=lambda:screen_calls.append(True)
        app.after_selection();deadline=time.monotonic()+1
        while not screen_calls and time.monotonic()<deadline:root.update();time.sleep(.02)
        assert screen_calls==[True]
        app.auto_screen.set(False);app.after_selection();root.update()
        assert screen_calls==[True]
        app.auto_screen.set(True);app.start_live=real_live
        if sys.platform=="win32":
            app.region=(80,80,480,200);app.make_overlay();root.update_idletasks()
            stable=app.probe_capture()
            print("Visible overlay excluded from screen capture:",stable)
            # Verify redraws use the same canvas item, including identical subsequent frames.
            test_token=threading.Event();app.job=test_token
            overlay_img=Image.new("RGB",(400,120),"#21364a")
            overlay_render=render(overlay_img,[Row(Line("Welcome",(50,35,280,80)),"Witaj")])
            app.overlay_result(test_token,overlay_img,overlay_render)
            first_item=app.overlay_item;first_photo=app.overlay_photo
            app.overlay_result(test_token,overlay_img,overlay_render)
            assert app.overlay_item==first_item and app.overlay_photo is first_photo
            changed=render(overlay_img,[Row(Line("Welcome",(50,35,280,80)),"Witajcie")])
            app.overlay_result(test_token,overlay_img,changed)
            assert app.overlay_item==first_item and app.overlay_photo is not first_photo
            app.job=None;app.drop_overlay()
            print("Stable canvas redraw passed")
            from unittest.mock import patch
            hover_token=threading.Event();app.job=hover_token;app.live=True
            app.hover_control=HoverControl();app.hover_control.update((250,200))
            rev=app.hover_control.snapshot()[0];app.make_hover_window();root.iconify();root.update()
            with patch(__name__+".get_cursor",return_value=(250,200)):
                app.hover_result(hover_token,rev,HoverResult((250,200),(0,120,610,280),(0,0,1000,700),"en","Hello","Cześć"))
                root.update()
                assert app.hover_text.cget("text")=="Cześć"
                assert app.hover_window.state()!="withdrawn"
            app.hover_control.update((500,200));app.hide_hover()
            assert app.hover_window.state()=="withdrawn"
            app.drop_overlay();app.job=None;app.live=False;root.deiconify();root.update()
            print("Hover tooltip lifecycle passed")

            # Verify real Windows language discovery and the UI callback before starting a capture.
            ready=[]
            app.check_language(ready.append)
            deadline=time.monotonic()+40
            while app.job and time.monotonic()<deadline:root.update();time.sleep(.03)
            assert ready and ready[0].lower().startswith("en"),ready
            # Verify real GUI lifecycle of pinned translation with deterministic capture/results.
            # OCR and internet translation are independently tested in native_integration.py.
            assert app.mode.get()==MODE_PIN
            saved_capture=app.capture;saved_process=app.process
            captures=[]
            test_frame=Image.new("RGB",(400,120),"#21364a")
            def fake_capture(token,region):
                captures.append(1);return test_frame
            def fake_process(engine,translator,image,token,style,limit,on_progress=None):
                return render(image,[Row(Line("Welcome",(50,35,280,80)),"Witaj" if len(captures)==1 else "Witajcie")])
            app.capture=fake_capture;app.process=fake_process;app.consent=True
            app.start_live(ready[0])
            deadline=time.monotonic()+15
            while app.overlay_item is None and app.job and time.monotonic()<deadline:root.update();time.sleep(.03)
            assert app.overlay_item is not None and len(captures)==1
            hold=time.monotonic()+.4
            while time.monotonic()<hold:root.update();time.sleep(.03)
            assert len(captures)==1,"Pinned overlay must not recapture autonomously"
            previous=app.overlay_photo
            app.refresh_pinned();deadline=time.monotonic()+15
            while app.overlay_photo is previous and app.job and time.monotonic()<deadline:root.update();time.sleep(.03)
            assert len(captures)==2 and app.overlay_photo is not previous
            print("Pinned overlay held and refreshed only on demand; shortcuts registered:",sorted(app.hotkeys.registered) if app.hotkeys else [])
            app.stop();deadline=time.monotonic()+10
            while app.job and time.monotonic()<deadline:root.update();time.sleep(.03)
            assert app.overlay is None and app.pin_requests is None and app.hotkeys is None
            app.capture=saved_capture;app.process=saved_process
        print("Torstein Visual Translator UI initialized")
        root.destroy();app.memory.close();tmp.cleanup();return
    root.mainloop()
if __name__=="__main__":main()
