"""Translation memory manager. All actions operate on the user's local SQLite database."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from visual_core import LANGUAGES

PAGE_SIZE=100
class HistoryDialog:
    def __init__(self,parent,memory):
        self.memory=memory;self.offset=0;self.total=0;self.entries={};self.pending=None
        self.window=w=tk.Toplevel(parent);w.title("Pamięć tłumaczeń — Torstein");w.geometry("960x600");w.minsize(720,440)
        w.transient(parent);w.protocol("WM_DELETE_WINDOW",self.close)
        outer=ttk.Frame(w,padding=16);outer.pack(fill="both",expand=True)
        ttk.Label(outer,text="Pamięć tłumaczeń",style="Title.TLabel").pack(anchor="w",pady=(0,8))
        ttk.Label(outer,text="Przeglądaj i poprawiaj teksty zapisane na tym komputerze.",style="Muted.TLabel").pack(anchor="w",pady=(0,10))
        bar=ttk.Frame(outer);bar.pack(fill="x",pady=(0,8))
        self.search=tk.StringVar();self.source=tk.StringVar(value="Wszystkie");self.target=tk.StringVar(value="Wszystkie")
        self.codes={"Wszystkie":"","AUTO":"auto",**{f"{v} ({k})":k for k,v in LANGUAGES.items()}}
        ttk.Label(bar,text="Szukaj").pack(side="left")
        e=ttk.Entry(bar,textvariable=self.search,width=28);e.pack(side="left",padx=(6,10),fill="x",expand=True)
        for label,var,options in [("Z",self.source,list(self.codes)),("Na",self.target,[x for x in self.codes if x!="AUTO"])]:
            ttk.Label(bar,text=label).pack(side="left")
            c=ttk.Combobox(bar,textvariable=var,values=options,width=17,state="readonly");c.pack(side="left",padx=(5,8));c.bind("<<ComboboxSelected>>",lambda _:self.reset())
        self.search.trace_add("write",self.queue_search)
        table=ttk.Frame(outer);table.pack(fill="both",expand=True)
        self.tree=tree=ttk.Treeview(table,columns=("pair","original","translated","updated"),show="headings",selectmode="extended")
        for key,label,width in [("pair","Języki",88),("original","Oryginał",260),("translated","Tłumaczenie",300),("updated","Zapisano",150)]:
            tree.heading(key,text=label);tree.column(key,width=width,minwidth=60,stretch=key in ("original","translated"))
        scrollbar=ttk.Scrollbar(table,orient="vertical",command=tree.yview);tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right",fill="y");tree.pack(side="left",fill="both",expand=True)
        tree.bind("<Double-1>",lambda _:self.edit())
        pager=ttk.Frame(outer);pager.pack(fill="x",pady=(8,8))
        self.info=tk.StringVar();ttk.Label(pager,textvariable=self.info,style="Muted.TLabel").pack(side="left")
        self.next_btn=ttk.Button(pager,text="Następna ›",command=lambda:self.move(PAGE_SIZE));self.next_btn.pack(side="right")
        self.prev_btn=ttk.Button(pager,text="‹ Poprzednia",command=lambda:self.move(-PAGE_SIZE));self.prev_btn.pack(side="right",padx=6)
        tools=ttk.Frame(outer);tools.pack(fill="x")
        for label,action in [("Popraw",self.edit),("Usuń zaznaczone",self.delete),("Import JSON",self.import_file),("Eksport JSON",self.export_file),("Wyczyść całą bazę",self.clear)]:
            ttk.Button(tools,text=label,command=action).pack(side="left",padx=(0,6))
        self.refresh();w.grab_set();e.focus_set()
    def close(self):
        if self.pending is not None:self.window.after_cancel(self.pending);self.pending=None
        self.window.destroy()
    def queue_search(self,*_):
        if self.pending is not None:self.window.after_cancel(self.pending)
        self.pending=self.window.after(220,self.reset)
    def reset(self):
        if self.pending is not None:self.window.after_cancel(self.pending)
        self.pending=None;self.offset=0;self.refresh()
    def move(self,step):self.offset=max(0,self.offset+step);self.refresh()
    def error(self,e):messagebox.showerror("Pamięć tłumaczeń",str(e),parent=self.window)
    def refresh(self):
        try:
            args=(self.search.get(),self.codes[self.source.get()],self.codes[self.target.get()])
            rows,self.total=self.memory.page(*args,offset=self.offset,limit=PAGE_SIZE)
            if self.offset and not rows:
                self.offset=max(0,((self.total-1)//PAGE_SIZE)*PAGE_SIZE)
                rows,self.total=self.memory.page(*args,offset=self.offset,limit=PAGE_SIZE)
            n=self.tree.get_children()
            if n:self.tree.delete(*n)
            self.entries={}
            for i,r in enumerate(rows):
                item=str(i);self.entries[item]=r
                self.tree.insert("","end",iid=item,values=(r["source"]+" → "+r["target"],r["original"],r["translated"],r["updated"][:19].replace("T"," ")))
            self.info.set(f"{self.offset+1 if self.total else 0}–{self.offset+len(rows)} / {self.total} wpisów")
            self.prev_btn.configure(state="normal" if self.offset else "disabled")
            self.next_btn.configure(state="normal" if self.offset+PAGE_SIZE<self.total else "disabled")
        except Exception as e:self.error(e)
    def selected(self):return [self.entries[k] for k in self.tree.selection() if k in self.entries]
    def edit(self):
        rows=self.selected()
        if len(rows)!=1:messagebox.showinfo("Popraw tłumaczenie","Wybierz jeden wpis.",parent=self.window);return
        r=rows[0];w=tk.Toplevel(self.window);w.title("Popraw tłumaczenie");w.geometry("600x350");w.minsize(450,300);w.transient(self.window)
        frame=ttk.Frame(w,padding=14);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text=r["source"]+" → "+r["target"],style="Accent.TLabel").pack(anchor="w")
        ttk.Label(frame,text="Oryginał").pack(anchor="w",pady=(8,3))
        original=tk.Text(frame,height=3,wrap="word");original.pack(fill="x");original.insert("1.0",r["original"]);original.configure(state="disabled")
        ttk.Label(frame,text="Tłumaczenie").pack(anchor="w",pady=(8,3))
        edit=tk.Text(frame,height=4,wrap="word",undo=True);edit.pack(fill="both",expand=True);edit.insert("1.0",r["translated"])
        def finish():
            w.destroy();self.window.grab_set()
        def save():
            try:self.memory.edit(r["source"],r["target"],r["original"],edit.get("1.0","end-1c"))
            except Exception as e:messagebox.showerror("Popraw tłumaczenie",str(e),parent=w);return
            finish();self.refresh()
        buttons=ttk.Frame(frame);buttons.pack(fill="x",pady=(8,0))
        ttk.Button(buttons,text="Anuluj",command=finish).pack(side="right")
        ttk.Button(buttons,text="Zapisz korektę",style="Accent.TButton",command=save).pack(side="right",padx=8)
        w.protocol("WM_DELETE_WINDOW",finish);w.grab_set();edit.focus_set()
    def delete(self):
        rows=self.selected()
        if not rows:return
        if not messagebox.askyesno("Usuń wpisy",f"Usunąć {len(rows)} zaznaczonych tłumaczeń?",parent=self.window):return
        try:self.memory.delete([(r["source"],r["target"],r["original"]) for r in rows]);self.refresh()
        except Exception as e:self.error(e)
    def clear(self):
        if not messagebox.askyesno("Wyczyść całą bazę","Usunąć WSZYSTKIE zapisane tłumaczenia, również spoza aktualnego filtra? Tej czynności nie można cofnąć.",parent=self.window):return
        try:self.memory.clear();self.reset()
        except Exception as e:self.error(e)
    def export_file(self):
        path=filedialog.asksaveasfilename(parent=self.window,initialfile="Torstein_pamiec_tlumaczen.json",defaultextension=".json",filetypes=[("Pamięć JSON","*.json")])
        if not path:return
        try:
            count=self.memory.export_json(path)
            messagebox.showinfo("Eksport",f"Zapisano {count} wpisów. Plik zawiera oryginały i tłumaczenia w postaci tekstu.",parent=self.window)
        except Exception as e:self.error(e)
    def import_file(self):
        path=filedialog.askopenfilename(parent=self.window,filetypes=[("Pamięć JSON","*.json")])
        if not path:return
        try:
            added,skipped=self.memory.import_json(path);self.reset()
            messagebox.showinfo("Import",f"Dodano: {added}. Pominięto duplikaty: {skipped}. Istniejące korekty zachowano.",parent=self.window)
        except Exception as e:self.error(e)
