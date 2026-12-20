"""Private, per-user SQLite memory. No network, screenshots or credentials stored."""
from __future__ import annotations
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import sqlite3
import threading
from visual_core import LANGUAGES

MAX_IMPORT=50*1024*1024
MAX_ENTRIES=100_000
MAX_TEXT=32_768
FORMAT="torstein-translation-memory-v1"

def default_path():
    root=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local"/"share")
    return root/"TorsteinApps"/"TorsteinVisualTranslator"/"translation_memory.sqlite3"

def now():return datetime.now(timezone.utc).isoformat(timespec="seconds")
def valid_entry(source,target,original,translated):
    if source not in (*LANGUAGES,"auto") or target not in LANGUAGES:
        raise ValueError("Nieobsługiwana para języków.")
    if not isinstance(original,str) or not isinstance(translated,str):
        raise ValueError("Tekst musi być napisem.")
    original=original.strip();translated=translated.strip()
    if not original or not translated or len(original)>MAX_TEXT or len(translated)>MAX_TEXT or "\0" in original or "\0" in translated:
        raise ValueError("Nieprawidłowa długość lub zawartość tekstu.")
    return source,target,original,translated

class TranslationMemory:
    def __init__(self,path=None):
        self.path=Path(path or default_path());self.path.parent.mkdir(parents=True,exist_ok=True)
        self.lock=threading.RLock()
        self.db=sqlite3.connect(self.path,timeout=2,check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        try:
            self.db.execute("PRAGMA secure_delete=ON")
            with self.db:
                self.db.execute("""CREATE TABLE IF NOT EXISTS translations (
                    source TEXT NOT NULL, target TEXT NOT NULL, original TEXT NOT NULL,
                    translated TEXT NOT NULL, updated TEXT NOT NULL, manual INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(source,target,original))""")
                self.db.execute("CREATE INDEX IF NOT EXISTS translation_date ON translations(updated DESC)")
                self.db.execute("CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, value INTEGER NOT NULL)")
        except Exception:
            self.db.close();raise
    def close(self):
        with self.lock:self.db.close()
    def preference(self,key,default):
        with self.lock:
            row=self.db.execute("SELECT value FROM preferences WHERE name=?",(key,)).fetchone()
            return bool(row[0]) if row else default
    def set_preference(self,key,value):
        with self.lock,self.db:self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)",(key,int(bool(value))))
    def lookup_many(self,source,target,texts):
        keys=list(dict.fromkeys(t.strip() for t in texts if t.strip()))
        found={}
        with self.lock:
            for i in range(0,len(keys),200):
                chunk=keys[i:i+200]
                placeholders=",".join("?" for _ in chunk)
                rows=self.db.execute(f"SELECT original,translated FROM translations WHERE source=? AND target=? AND original IN ({placeholders})",(source,target,*chunk))
                found.update((r[0],r[1]) for r in rows)
        return found
    def context_snapshot(self,source,target,limit=50000):
        """Read-only index of recent exact phrases; conflicting variants are ambiguous."""
        from smart_tools import canonical_phrase
        with self.lock:
            rows=self.db.execute("SELECT original,translated FROM translations WHERE source=? AND target=? ORDER BY updated DESC LIMIT ?",(source,target,limit)).fetchall()
        found={}
        for original,value in rows:
            key=canonical_phrase(original)
            if key not in found:found[key]=value
            elif found[key]!=value:found[key]=None
        return found
    def remember(self,source,target,original,translated,cancel=None):
        source,target,original,translated=valid_entry(source,target,original,translated)
        with self.lock,self.db:
            if cancel is not None and cancel.is_set():return translated
            # Never overwrite a correction or a translation already saved by another worker.
            self.db.execute("INSERT OR IGNORE INTO translations VALUES (?,?,?,?,?,0)",(source,target,original,translated,now()))
            row=self.db.execute("SELECT translated FROM translations WHERE source=? AND target=? AND original=?",(source,target,original)).fetchone()
            return row[0]
    def remember_many(self,source,target,values,cancel=None):
        """One transaction, preserving earlier/manual translations."""
        checked=[valid_entry(source,target,key,value) for key,value in values.items()]
        with self.lock,self.db:
            if cancel is not None and cancel.is_set():return dict(values)
            stamp=now()
            self.db.executemany("INSERT OR IGNORE INTO translations VALUES (?,?,?,?,?,0)",[(*entry,stamp) for entry in checked])
            found=self.lookup_many(source,target,values)
            return {key:found.get(key,value) for key,value in values.items()}
    def edit(self,source,target,original,translated):
        source,target,original,translated=valid_entry(source,target,original,translated)
        with self.lock,self.db:
            cur=self.db.execute("UPDATE translations SET translated=?,updated=?,manual=1 WHERE source=? AND target=? AND original=?",(translated,now(),source,target,original))
            if cur.rowcount!=1:raise ValueError("Ten wpis już nie istnieje.")
    def delete(self,keys):
        with self.lock,self.db:self.db.executemany("DELETE FROM translations WHERE source=? AND target=? AND original=?",keys)
    def clear(self):
        with self.lock,self.db:self.db.execute("DELETE FROM translations")
    def page(self,search="",source="",target="",offset=0,limit=100):
        where=[];args=[]
        if source:where.append("source=?");args.append(source)
        if target:where.append("target=?");args.append(target)
        if search.strip():
            # SQLite LIKE is ASCII case-insensitive; Unicode casefold supports Polish search.
            where.append("(instr(casefold(original),?)>0 OR instr(casefold(translated),?)>0)")
            args.extend([search.strip().casefold()]*2)
        clause=" WHERE "+" AND ".join(where) if where else ""
        with self.lock:
            self.db.create_function("casefold",1,lambda text:text.casefold())
            total=self.db.execute("SELECT count(*) FROM translations"+clause,args).fetchone()[0]
            rows=self.db.execute("SELECT * FROM translations"+clause+" ORDER BY updated DESC,source,target,original LIMIT ? OFFSET ?",(*args,limit,offset)).fetchall()
        return [dict(r) for r in rows],total
    def export_json(self,path):
        # Obtain a consistent snapshot; do not allow export over the database itself.
        path=Path(path)
        if path.resolve()==self.path.resolve():raise ValueError("Wybierz inny plik niż baza SQLite.")
        with self.lock:
            entries=[dict(r) for r in self.db.execute("SELECT * FROM translations ORDER BY source,target,original")]
        data=json.dumps({"format":FORMAT,"entries":entries},ensure_ascii=False,indent=2)
        path.write_text(data,encoding="utf-8")
        return len(entries)
    def import_json(self,path):
        path=Path(path)
        if path.stat().st_size>MAX_IMPORT:raise ValueError("Plik przekracza 50 MB.")
        with path.open("rb") as f:raw=f.read(MAX_IMPORT+1)
        if len(raw)>MAX_IMPORT:raise ValueError("Plik przekracza 50 MB.")
        data=json.loads(raw)
        if not isinstance(data,dict) or data.get("format")!=FORMAT or not isinstance(data.get("entries"),list):
            raise ValueError("To nie jest obsługiwany eksport pamięci Torstein.")
        entries=data["entries"]
        if len(entries)>MAX_ENTRIES:raise ValueError("Plik przekracza 100 000 wpisów.")
        prepared=[]
        for entry in entries:
            if not isinstance(entry,dict):raise ValueError("Nieprawidłowy wpis.")
            try:
                fields=valid_entry(entry["source"],entry["target"],entry["original"],entry["translated"])
            except (TypeError,KeyError) as e:raise ValueError("Nieprawidłowy wpis.") from e
            prepared.append((*fields,now(),int(entry.get("manual")==1)))
        # Validate all rows before making any change. Local entries always win on conflicts.
        with self.lock,self.db:
            prev=self.db.total_changes
            self.db.executemany("INSERT OR IGNORE INTO translations VALUES (?,?,?,?,?,?)",prepared)
            added=self.db.total_changes-prev
        return added,len(prepared)-added
