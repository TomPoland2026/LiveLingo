"""Pointer-local OCR, language choice and asynchronous tooltip translation."""
from __future__ import annotations
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
import hashlib
import re
import threading
import time
from PIL import ImageGrab
from native_ocr import NativeEngine,AccessibleReader
from contextlib import ExitStack
from visual_core import normalize_lines,Line

AUTO="Automatycznie EN ↔ PL"
EN_PL="Angielski → polski"
PL_EN="Polski → angielski"

# Local EN/PL lexical evidence, including typical game/interface terminology.
PL_WORDS=set("""a aby ale albo bez bo by byl byla bylo byly co czy czesc czas teraz dla do dobrze dom dostep dostepne
dostepny dalej dzien dziekuje ekran gra gre gry grac gracz gracze haslo historia i informacje jak jaka jakie
jest jestem jeszcze juz kiedy kliknij kontynuuj koniec konto krok lewo lista lub ma masz menu mozna musisz
na nad najedz napisy napis nastepny nastepna nie nowe nowy nowa numer od ogolne okno otworz otwarty
pamiec plik pliki pod podglad polski pomoc poprzedni powrot prawy prawo przy przelacz przeszukaj
przejdz przycisk razem rozgrywka rozpocznij start strona swiat tak tekst ten tego teraz to twoj twoja
ustaw ustawienia uwaga wejdz wybierz wyjscie wyslij wyszukaj wroc wstecz wylacz wlacz zaladuj
zapisz zapis zapisane zamknij zamkniete zmien znaki zobacz zostaw zrob zadanie zadania zakoncz
zostalo znajdz sprawdz przyjmij odrzuc wymagania potrzebujesz nacisnij przytrzymaj sprawdzanie
otworzono wczytaj usun anuluj anulowanie zaakceptuj akceptuj sklep ekwipunek mapa przedmioty
przedmiot postac postacie poziom zdrowie bron zycie bronie umiejetnosci dalej cofniij cofnij
witaj witamy czesc swiecie dobry dzien dobry noc dobranoc dzieki prosze prosimy nazywam
sie jestes jestem chcesz chceszmy uzyj uzytkownik dostep dołącz dolacz rozlacz polacz
polaczenie siec internet predkosc szybko wolno zadne wszystkie brak blad komunikat
czekaj trwa gotowy gotowe pobierz zainstaluj aktualizacja aktualizuj ustawienia dzwiek glosnosc
obraz rozdzielczosc jakosc wysoka niska srednia pelny ekran rozmiar jezyk przetlumacz
tlumaczenie odczytany oryginal zapisano zrodlo docelowy otwieranie nacisniesz wybrano
odblokuj zablokuj ostrzezenie niebezpieczenstwo potwierdz potwierdzenie odswiez zamien
cel misja misje osiagniecie poziomy nowosci graczu czytaj napisow wczytywanie ladowanie
wlaczone wylaczone ustawienia ustawienie zeby ze w z o u po za sie mna mnie ty ja on
ona oni one ich ichnich naszego nasze nasza swoj swoja wszystkie kazdy ktory ktora
ktore moze trzeba nalezy wlasnie bardzo tylko wiecej mniej ostatni pierwszy drugi
wykonaj kup sprzedaj kupno sprzedaz cena zl polaczenia imie nazwa wpisz wybieranie
otworz ekwipunek rozmowa rozmawiaj celownik szybkie tlumaczenie kursorem myszka
tutaj tam teraz pozniej zdrowie przerwa pauza zapisana kontynuacja kontynuowanie
wyloguj zaloguj uzyj przejscie przejdz powodzenia samochod testowanie zawartosc
takze prosze czytanie ksiazka ziemia miasto widok gry graficzne""".split())
EN_WORDS=set("""the a an and are as at be been but by can cannot click close come continue could day delete
did do does done down edit enter error exit file find first for from game games go good hello help
here how i if in input is it its language last left level load loading log login logout map may
menu more most must my name need new next no not now of off on one open options or our out over
pause player play press previous quit ready restart resume return right save saved search second
select send settings show sign start stop system text than that their them then there these they
this those time to toggle try turn two until up update use user version was way we welcome were
what when where which who will window with without world would yes you your inventory equipment
character health weapon weapons skill skills quest mission objective objectives unlock lock
warning danger confirm cancel accept decline choose back forward sound volume display graphics
screen full fullscreen resolution graphics quality high low medium brightness contrast
network connection connected disconnected connect disconnect speed fast slow item items shop
buy sell price download install installing installation complete completed loading wait waiting
success failed failure retry refresh translate translation original source target history
memory keyboard mouse cursor hover enabled disabled enable disable default apply changes
audio video controller sensitivity controls tutorial achievements difficulty easy normal hard
single multiplayer join server leave session chat message messages account password username
email continue welcome home city town land water road vehicle ready finished done thank thanks
please morning evening night goodbye fine sure restart exit settings configuration access
available information help support option options select selected start game press hold
inventory pick pickup pick up drop interact speak talk move walk run jump attack defend
craft build building open close door lock unlock character characters health lives life
objectives completed progress progressbar activate deactivate unlock loading save game
saved successfully choose language primary secondary confirm continue yes no cancel
application program window windows minimize maximize close current screen reader
""".split())
FOLD=str.maketrans("ąćęłńóśźż","acelnoszz")
PL_MARKS=set("ąćęłńóśźż")
def language_evidence(text):
    """Return scores; names, numbers and shared words intentionally give weak evidence."""
    lower=text.casefold()
    if any(c in PL_MARKS for c in lower):return (10,0)
    words=re.findall(r"[^\W\d_]+",lower,re.UNICODE)
    pl=en=0
    for word in words:
        polish=word.translate(FOLD) in PL_WORDS
        english=word in EN_WORDS
        if polish and not english:pl+=4
        if english and not polish:en+=4
        if len(word)>=5 and (word.endswith(("anie","enie","osci","owego","ami","owej","nego","nych","owanych","owego")) or word.startswith(("prze","wszyst","wspol"))):pl+=2
        if len(word)>=5 and word.endswith(("ing","tion","ment","ness","able","ously","edly")):en+=2
    return pl,en

def point_distance(box,point):
    l,t,r,b=box;x,y=point
    dx=max(l-x,0,x-r);dy=max(t-y,0,y-b)
    return dx,dy

def closest_line(lines,point):
    """Only nearby OCR lines: never grab a random line elsewhere in the crop."""
    ranked=[]
    for line in lines:
        if not any(ch.isalpha() for ch in line.text):continue
        dx,dy=point_distance(line.box,point)
        height=line.box[3]-line.box[1]
        if dx>max(18,min(40,height)) or dy>max(10,min(25,height//2+5)):continue
        ranked.append((dy*2+dx,abs((line.box[1]+line.box[3])/2-point[1]),line))
    return min(ranked,key=lambda a:a[:2])[2] if ranked else None

def choose_ocr(candidates,point):
    """Prefer a nearby model-consistent line, especially Polish accents."""
    if not candidates:return None
    def score(candidate):
        model,line=candidate
        dx,dy=point_distance(line.box,point);pl,en=language_evidence(line.text)
        evidence=pl-en if model=="pl" else en-pl
        return (dx+dy*2-max(-4,min(8,evidence)),
                abs((line.box[1]+line.box[3])/2-point[1]),-len(line.text))
    return min(candidates,key=score)[1]

def direction_for(text,mode,translators,detector=None):
    if mode==EN_PL:source="en"
    elif mode==PL_EN:source="pl"
    else:
        detected=detector(text) if detector else None
        if detected in ("en","pl"):return detected
        pl,en=language_evidence(text)
        if pl>en:source="pl"
        elif en>pl:source="en"
        else:
            # When local evidence is ambiguous, prefer an exact previously saved direction.
            hits={src:tr.cached_many([text]).get(text.strip()) for src,tr in translators.items()}
            source="pl" if hits.get("pl") and not hits.get("en") else "en"
    return source

def capture_bounds(point,monitor,width=720,height=160):
    x,y=point;l,t,r,b=monitor;w=min(width,r-l);h=min(height,b-t)
    left=max(l,min(x-w//2,r-w));top=max(t,min(y-h//2,b-h))
    return left,top,left+w,top+h

def tooltip_bounds(crop,monitor,point,size,gap=9):
    l,t,r,b=monitor;cl,ct,cr,cb=crop;w,h=size;x,y=point
    if w>r-l or h>b-t:return None
    tx=max(l,min(x+12,r-w))
    ty=max(t,min(y+15,b-h))
    if cb+gap+h<=b:return tx,cb+gap,tx+w,cb+gap+h
    if ct-gap-h>=t:return tx,ct-gap-h,tx+w,ct-gap
    if cr+gap+w<=r:return cr+gap,ty,cr+gap+w,ty+h
    if cl-gap-w>=l:return cl-gap-w,ty,cl-gap,ty+h
    return None

def get_cursor():
    if not hasattr(ctypes,"windll"):raise RuntimeError("Tryb kursora wymaga Windows.")
    point=wintypes.POINT()
    if not ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):return None
    return int(point.x),int(point.y)

def monitor_bounds(point):
    class MONITORINFO(ctypes.Structure):
        _fields_=[("cbSize",wintypes.DWORD),("rcMonitor",wintypes.RECT),("rcWork",wintypes.RECT),("dwFlags",wintypes.DWORD)]
    user=ctypes.windll.user32
    user.MonitorFromPoint.argtypes=[wintypes.POINT,wintypes.DWORD];user.MonitorFromPoint.restype=wintypes.HANDLE
    user.GetMonitorInfoW.argtypes=[wintypes.HANDLE,ctypes.POINTER(MONITORINFO)];user.GetMonitorInfoW.restype=wintypes.BOOL
    handle=user.MonitorFromPoint(wintypes.POINT(*point),2)
    info=MONITORINFO();info.cbSize=ctypes.sizeof(info)
    if not user.GetMonitorInfoW(handle,ctypes.byref(info)):raise RuntimeError("Nie można odczytać monitora.")
    rect=info.rcMonitor;return rect.left,rect.top,rect.right,rect.bottom

def grab_crop(rect):
    return ImageGrab.grab(bbox=rect,include_layered_windows=False,all_screens=True).convert("RGB")

class HoverControl:
    """GUI owns cursor observation; monotonically changing revision rejects stale completions."""
    def __init__(self,tolerance=9):
        self.lock=threading.Lock();self.revision=0;self.point=None;self.since=0.;self.tolerance=tolerance
    def update(self,point,now=None,force=False):
        with self.lock:
            old=self.point
            if not force and (old==point or (old is not None and point is not None and max(abs(a-b) for a,b in zip(old,point))<=self.tolerance)):
                return False
            self.revision+=1;self.point=point;self.since=time.monotonic() if now is None else now
            return True
    def snapshot(self):
        with self.lock:return self.revision,self.point,self.since
    def current(self,revision):
        with self.lock:return self.revision==revision and self.point is not None

@dataclass(frozen=True)
class HoverResult:
    point:tuple
    crop:tuple
    monitor:tuple
    source:str
    original:str
    translated:str
    error:str=""

def run_hover(cancel,control,mode,tags,translators,publish,*,dwell=.30,period=.85,
              capture=grab_crop,monitor=monitor_bounds,engine_factory=NativeEngine,direct=False,reader_factory=AccessibleReader,ocr_settings=None,adaptive=False,detector=None):
    """One local OCR producer, two bounded network workers; no stale request queue."""
    from smart_tools import AdaptiveScan
    scan=AdaptiveScan(period,adaptive)
    stopped=threading.Event()
    class SessionCancel:
        def is_set(self):return cancel.is_set() or stopped.is_set()
    active=SessionCancel()
    pool=ThreadPoolExecutor(max_workers=2)
    futures={};desired=None;revision=-1;next_capture=0.;last_digest=None
    def emit(rev,result):
        if not active.is_set() and control.current(rev):publish(rev,result)
    try:
        with ExitStack() as stack:
            reader=stack.enter_context(reader_factory(active)) if direct else None
            native=stack.enter_context(engine_factory(next(iter(tags.values())),active))
            engine=ocr_settings.wrap(native) if ocr_settings else native
            while not active.is_set():
                now=time.monotonic();rev,point,since=control.snapshot()
                if rev!=revision:
                    revision=rev;desired=None;last_digest=None;next_capture=0.;scan.observe(True)
                for key,future in list(futures.items()):
                    if not future.done():continue
                    del futures[key]
                    try:value=future.result();error=""
                    except Exception as e:value="";error=str(e)
                    if desired and desired["key"]==key and not desired["done"]:
                        d=desired;emit(rev,HoverResult(d["point"],d["crop"],d["monitor"],key[0],key[1],value,error));d["done"]=True
                if point is None or now-since<dwell:
                    cancel.wait(min(.04,period/4));continue
                if now>=next_capture:
                    next_capture=now+period
                    bounds=monitor(point);crop=capture_bounds(point,bounds)
                    direct_text=reader.text_at(point) if reader else None
                    if not control.current(rev):continue
                    local=(point[0]-crop[0],point[1]-crop[1])
                    if direct_text:
                        # No capture, no OCR when the visible control supplies a useful name.
                        digest=("uia",direct_text)
                    else:
                        image=capture(crop)
                        digest=("ocr",hashlib.blake2b(image.tobytes(),digest_size=12).digest())
                    if adaptive:next_capture=now+scan.observe(digest!=last_digest)
                    if digest!=last_digest:
                        last_digest=digest;candidates=[]
                        if direct_text:
                            line=Line(direct_text,(local[0],local[1],local[0]+1,local[1]+1))
                        else:
                            for lang,tag in tags.items():
                                if not control.current(rev) or active.is_set():break
                                engine.language=tag
                                data=engine.recognize(image)
                                if (int(data["width"]),int(data["height"]))!=image.size:raise RuntimeError("Silnik OCR zwrócił niezgodny rozmiar obrazu.")
                                found=closest_line(normalize_lines(data["lines"],image.size),local)
                                if found:
                                    candidates.append((lang,found))
                                    if all(t.profile in ("turbo","ultra") and t.local_batch_request for t in translators.values()):
                                        pl,en=language_evidence(found.text)
                                        # Fast path only when language evidence is strong and OCR agrees.
                                        if (lang=="en" and en>=8 and en>pl+4) or (lang=="pl" and pl>=8 and pl>en+4):break
                            line=choose_ocr(candidates,local)
                        if not control.current(rev):continue
                        if line is None:
                            desired=None;emit(rev,None)
                        else:
                            text=line.text.strip();source=direction_for(text,mode,translators,detector)
                            if not direct_text:text=translators[source].correct_source(text)
                            key=(source,text)
                            if not desired or desired["key"]!=key:
                                desired={"key":key,"point":point,"crop":crop,"monitor":bounds,"done":False}
                                tr=translators[source];cached=tr.cached_many([text])
                                if text in cached or tr.cache_only:
                                    result=HoverResult(point,crop,bounds,source,text,cached.get(text,""),"" if text in cached else "Brak tłumaczenia w pamięci (offline).")
                                    emit(rev,result);desired["done"]=True
                if desired and not desired["done"] and control.current(rev):
                    key=desired["key"]
                    if key not in futures and len(futures)<2:
                        futures[key]=pool.submit(translators[key[0]].translate,key[1],active)
                cancel.wait(min(.04,period/4))
    finally:
        stopped.set()
        for f in futures.values():f.cancel()
        pool.shutdown(wait=False,cancel_futures=True)
