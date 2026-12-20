"""Small, offline, conservative OCR spell corrector for Polish and English."""
from __future__ import annotations

import gzip
import json
import re
import tempfile
import threading
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from translation_memory import default_path

DATA=Path(__file__).with_name("dictionaries")
LANGS=("en","pl")
# The source lists contain common typos, so explicitly correct unambiguous
# nonstandard Polish UI/subtitle forms even if observed in the corpus.
PL_UI={
    "wlacz":"włącz","wylacz":"wyłącz","otworz":"otwórz","wroc":"wróć",
    "przejdz":"przejdź","nacisnij":"naciśnij","wcisnij":"wciśnij",
    "pomin":"pomiń","wyjscie":"wyjście","wejscie":"wejście",
    "zakoncz":"zakończ","usun":"usuń","polacz":"połącz",
    "rozlacz":"rozłącz","zaladuj":"załaduj","dzwiek":"dźwięk",
    "glosnosc":"głośność","tlumaczenie":"tłumaczenie",
    "przetlumacz":"przetłumacz","pamiec":"pamięć","ustawien":"ustawień",
    "jezyk":"język","znajdz":"znajdź","zapisz":"zapisz",
    "dziekuje":"dziękuję","dziekujemy":"dziękujemy","prosze":"proszę",
    "czesc":"cześć","swiat":"świat","swiecie":"świecie",
    "lacznie":"łącznie","odswiez":"odśwież","wiecej":"więcej",
    "mozliwosc":"możliwość","sprobuj":"spróbuj","potwierdz":"potwierdź",
}
# Only visual substitutions, never unrestricted edit-distance spell checking.
CONFUSIONS=(("rn","m"),("cl","d"),("vv","w"),("i","l"),("l","i"),
            ("0","o"),("1","l"),("1","i"),("5","s"))
PUCT='.,!?;:()[]{}"\'“”‘’…«»'
LETTERS=re.compile(r"[a-ząćęłńóśźż]+",re.I)
MIXED=re.compile(r"[a-ząćęłńóśźż015]+",re.I)
FOLD=str.maketrans("ąćęłńóśźż","acelnoszz")
FORMATS=("en","pl")
MAX_CUSTOM=2000

def base_lang(lang):
    return str(lang or "").lower().split("-")[0]

def default_custom_path():
    return default_path().parent/"ocr_dictionary.json"

def transfer_case(word,replacement):
    if word.islower():return replacement
    if word.istitle():return replacement[:1].upper()+replacement[1:]
    return replacement

class OCRDictionary:
    def __init__(self,custom_path=None,data_dir=DATA):
        self.data_dir=Path(data_dir)
        self.custom_path=Path(custom_path) if custom_path is not None else default_custom_path()
        self.lock=threading.RLock()
        self.words={};self.folded={}
        self.loaded=False
        self.custom={lang:{} for lang in LANGS}
        self.custom_error=""
        self.load_custom()
    def load_custom(self):
        try:
            if not self.custom_path.is_file():return
            if self.custom_path.stat().st_size>512*1024:raise ValueError("Plik reguł jest zbyt duży.")
            data=json.loads(self.custom_path.read_text(encoding="utf-8"))
            if not isinstance(data,dict):raise ValueError("Nieprawidłowy plik reguł.")
            count=0
            for lang in LANGS:
                items=data.get(lang,{})
                if not isinstance(items,dict):raise ValueError("Nieprawidłowy język reguł.")
                for wrong,right in items.items():
                    self._validate(lang,wrong,right)
                    count+=1
                    if count>MAX_CUSTOM:raise ValueError("Zbyt wiele reguł.")
                    self.custom[lang][wrong.casefold()]=right
        except (OSError,ValueError,TypeError) as error:
            self.custom={lang:{} for lang in LANGS}
            self.custom_error=str(error)
    @staticmethod
    def _validate(lang,wrong,right):
        if lang not in LANGS or not isinstance(wrong,str) or not isinstance(right,str):
            raise ValueError("Wybierz język EN/PL i podaj dwa słowa.")
        if not (1<=len(wrong)<=64 and 1<=len(right)<=64 and MIXED.fullmatch(wrong) and LETTERS.fullmatch(right)):
            raise ValueError("Reguła musi zawierać pojedyncze słowa (bez spacji, kodów i adresów).")
        if not any(c.isalpha() for c in wrong):raise ValueError("Nie zastępuj samych liczb.")
    def list_custom(self):
        with self.lock:
            return [(lang,wrong,right) for lang in LANGS for wrong,right in sorted(self.custom[lang].items())]
    def _save_custom(self,new):
        self.custom_path.parent.mkdir(parents=True,exist_ok=True)
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=self.custom_path.parent,delete=False) as file:
                temp=Path(file.name);json.dump(new,file,ensure_ascii=False,indent=2)
            temp.replace(self.custom_path)
        finally:
            if temp is not None and temp.exists():temp.unlink()
        self.custom=new
        self.custom_error=""
        self._correct_word.cache_clear()
    def add(self,lang,wrong,right):
        wrong=wrong.strip();right=right.strip()
        self._validate(lang,wrong,right)
        with self.lock:
            new={l:dict(self.custom[l]) for l in LANGS}
            new[lang][wrong.casefold()]=right.casefold()
            if sum(len(items) for items in new.values())>MAX_CUSTOM:raise ValueError("Maksymalnie 2000 własnych reguł.")
            self._save_custom(new)
    def delete(self,lang,wrong):
        with self.lock:
            new={l:dict(self.custom[l]) for l in LANGS}
            new[lang].pop(wrong.casefold(),None)
            self._save_custom(new)
    def load(self):
        with self.lock:
            if self.loaded:return
            words={}
            for lang in LANGS:
                data={}
                try:
                    with gzip.open(self.data_dir/f"{lang}_50k.txt.gz","rt",encoding="utf-8") as file:
                        for line in file:
                            parts=line.rstrip().rsplit(" ",1)
                            if len(parts)!=2:continue
                            word=unicodedata.normalize("NFC",parts[0]).casefold()
                            if not LETTERS.fullmatch(word):continue
                            try:count=int(parts[1])
                            except ValueError:continue
                            if count>0:data[word]=max(count,data.get(word,0))
                except (OSError,UnicodeError):
                    # Custom corrections still work; missing packaged dictionaries do
                    # not disable previous OCR/translation functionality.
                    data={}
                words[lang]=data
            folded=defaultdict(list)
            for word,count in words["pl"].items():
                key=word.translate(FOLD)
                if key!=word:folded[key].append((word,count))
            self.words=words
            self.folded={key:sorted(items,key=lambda pair:pair[1],reverse=True) for key,items in folded.items()}
            self.loaded=True
    def stats(self):
        self.load()
        with self.lock:return {lang:len(self.words[lang]) for lang in LANGS}
    @staticmethod
    def _winner(candidates):
        if not candidates:return None
        ordered=sorted(candidates.items(),key=lambda item:item[1],reverse=True)
        word,count=ordered[0]
        # Ambiguous words are left intact; use only sufficiently frequent results.
        if count<700:return None
        if len(ordered)>1 and count<ordered[1][1]*5:return None
        return word
    def _correct_word(self,lang,token,first):
        # Converted below to an LRU-bound method; indices are immutable after load.
        if not MIXED.fullmatch(token) or len(token)>64:return token
        low=token.casefold()
        custom=self.custom[lang].get(low)
        if custom:return transfer_case(token,custom)
        if not (4<=len(token)<=32):return token
        if token.isupper() or (not token.islower() and not token.istitle()):return token
        # Avoid changing arbitrary names in the middle of a sentence.
        if token.istitle() and not first:return token
        digits=sum(c.isdigit() for c in low)
        if digits:
            # One look-alike digit surrounded by letters, never a serial or
            # version number. Only very common single-substitution words qualify.
            if digits!=1 or not low[-1].isalpha() or sum(c.isalpha() for c in low)<3:return token
        if lang=="pl" and not digits and low in PL_UI:
            new=PL_UI[low]
            if new in self.words["pl"] and not (low in self.words["en"] and low!=new):
                return transfer_case(token,new)
        # Exact spellings in either language are never guessed away.
        if any(low in self.words[l] for l in LANGS):return token
        candidates={}
        if lang=="pl" and not digits:
            for word,count in self.folded.get(low,[]):
                candidates[word]=count
        # Try one visual substitution at each position. No word insertion/deletion
        # or generic distance-1 guess; this also makes lookup cheap.
        lexicon=self.words[lang]
        for old,new in CONFUSIONS:
            if digits and not old.isdigit():continue
            if not digits and old.isdigit():continue
            start=0
            while True:
                pos=low.find(old,start)
                if pos<0:break
                variant=low[:pos]+new+low[pos+len(old):]
                if variant in lexicon:candidates[variant]=lexicon[variant]
                if lang=="pl" and not digits:
                    for word,count in self.folded.get(variant,[]):candidates[word]=count
                start=pos+1
        best=self._winner(candidates)
        if not best:return token
        if digits and candidates[best]<6000:return token
        # A capitalized name may not be in the lists; require much stronger
        # frequency evidence even at the start of a line.
        if token.istitle() and candidates[best]<6000:return token
        return transfer_case(token,best)
    _correct_word=lru_cache(maxsize=16384)(_correct_word)
    def correct(self,text,lang):
        lang=base_lang(lang)
        if lang not in LANGS or not text or len(text)>32768:return text
        self.load()
        first=True
        def chunk(match):
            nonlocal first
            word=match.group(0)
            core=word.strip(PUCT)
            if not core:return word
            # Original punctuation/spacing are preserved exactly. URLs, paths,
            # email addresses, hyphenated codes and compound tokens are skipped.
            prefix=len(word)-len(word.lstrip(PUCT))
            suffix=len(word.rstrip(PUCT))
            corrected=self._correct_word(lang,core,first)
            first=bool(word.rstrip('"\'”’)]}').endswith((".","!","?","…")))
            if corrected==core:return word
            return word[:prefix]+corrected+word[suffix:]
        with self.lock:
            return re.sub(r"\S+",chunk,text)
