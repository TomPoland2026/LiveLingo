"""Local per-language OCR corrections editor."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk,messagebox

class DictionaryDialog:
    def __init__(self,parent,dictionary):
        self.dictionary=dictionary
        w=self.window=tk.Toplevel(parent)
        w.title("Słowniki OCR — EN / PL")
        w.geometry("700x480");w.minsize(580,400);w.configure(bg="#101824")
        w.transient(parent)
        area=ttk.Frame(w,padding=15);area.pack(fill="both",expand=True)
        counts=dictionary.stats()
        ttk.Label(area,text="Słowniki lokalne",style="Title.TLabel").pack(anchor="w")
        ttk.Label(area,text=f"Polski: {counts['pl']:,} • Angielski: {counts['en']:,} rozpoznawanych form".replace(","," "),
                  style="Accent.TLabel").pack(anchor="w",pady=(4,6))
        ttk.Label(area,text="Korygują prawdopodobne błędy OCR, nie tłumaczą same w sobie. Dodaj własną regułę, np. rnenu → menu. Wcześniejszy wpis pamięci tłumaczeń ma pierwszeństwo.",
                  style="Muted.TLabel",wraplength=620).pack(anchor="w",pady=(0,12))
        if dictionary.custom_error:
            ttk.Label(area,text="Uwaga: nie udało się odczytać własnych reguł. "+dictionary.custom_error,style="Muted.TLabel",wraplength=620).pack(anchor="w")
        editor=ttk.Frame(area);editor.pack(fill="x",pady=(0,10))
        self.language=tk.StringVar(value="Polski (PL)")
        lang=ttk.Combobox(editor,textvariable=self.language,values=["Polski (PL)","Angielski (EN)"],state="readonly",width=16)
        lang.grid(row=1,column=0,padx=(0,7),sticky="ew")
        self.wrong=tk.StringVar();self.right=tk.StringVar()
        for column,label,var in [(1,"Błędny odczyt",self.wrong),(2,"Prawidłowe słowo",self.right)]:
            ttk.Label(editor,text=label,style="Muted.TLabel").grid(row=0,column=column,sticky="w")
            ttk.Entry(editor,textvariable=var,width=17).grid(row=1,column=column,padx=(0,7),sticky="ew")
            editor.columnconfigure(column,weight=1)
        ttk.Button(editor,text="Dodaj / zmień",command=self.add,style="Accent.TButton").grid(row=1,column=3)
        table=ttk.Frame(area);table.pack(fill="both",expand=True)
        self.tree=ttk.Treeview(table,columns=("language","wrong","right"),show="headings",selectmode="browse")
        for column,label,width in [("language","Język",65),("wrong","Odczyt OCR",200),("right","Poprawka",240)]:
            self.tree.heading(column,text=label);self.tree.column(column,width=width)
        scroll=ttk.Scrollbar(table,orient="vertical",command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set);self.tree.pack(side="left",fill="both",expand=True);scroll.pack(side="right",fill="y")
        self.tree.bind("<<TreeviewSelect>>",self.select)
        footer=ttk.Frame(area);footer.pack(fill="x",pady=(10,0))
        ttk.Button(footer,text="Usuń wybraną regułę",command=self.delete).pack(side="left")
        ttk.Button(footer,text="Zamknij",command=w.destroy).pack(side="right")
        self.refresh()
        w.grab_set()
    def refresh(self):
        for item in self.tree.get_children():self.tree.delete(item)
        for lang,wrong,right in self.dictionary.list_custom():self.tree.insert("","end",values=(lang.upper(),wrong,right))
    def select(self,event=None):
        items=self.tree.selection()
        if not items:return
        lang,wrong,right=self.tree.item(items[0],"values")
        self.language.set("Polski (PL)" if lang=="PL" else "Angielski (EN)")
        self.wrong.set(wrong);self.right.set(right)
    def add(self):
        lang="pl" if self.language.get().startswith("Polski") else "en"
        try:
            self.dictionary.add(lang,self.wrong.get(),self.right.get());self.refresh()
            self.wrong.set("");self.right.set("")
        except Exception as error:messagebox.showerror("Słownik OCR",str(error),parent=self.window)
    def delete(self):
        items=self.tree.selection()
        if not items:return
        lang,wrong,right=self.tree.item(items[0],"values")
        try:
            self.dictionary.delete(lang.lower(),wrong);self.refresh()
        except Exception as error:messagebox.showerror("Słownik OCR",str(error),parent=self.window)
