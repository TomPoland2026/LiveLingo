"""Conservative bilingual UI terminology. Exact labels only, not sentence substitution."""
import re
from collections import Counter

ENTRIES=(
("inventory","ekwipunek"),("equipment","wyposażenie"),("quest log","dziennik zadań"),
("main quest","zadanie główne"),("side quest","zadanie poboczne"),("quest completed","zadanie ukończone"),
("new quest","nowe zadanie"),("quest objectives","cele zadania"),("objective completed","cel osiągnięty"),
("skill tree","drzewko umiejętności"),("skill points","punkty umiejętności"),("experience points","punkty doświadczenia"),
("health points","punkty zdrowia"),("hit points","punkty życia"),("stamina","wytrzymałość"),
("mana","mana"),("health potion","mikstura zdrowia"),("mana potion","mikstura many"),
("healing potion","mikstura leczenia"),("level up","awans na wyższy poziom"),("character level","poziom postaci"),
("character creation","tworzenie postaci"),("character select","wybór postaci"),("character stats","statystyki postaci"),
("critical hit","trafienie krytyczne"),("critical damage","obrażenia krytyczne"),("critical chance","szansa na trafienie krytyczne"),
("attack power","siła ataku"),("attack speed","szybkość ataku"),("movement speed","szybkość poruszania się"),
("armor rating","wartość pancerza"),("weapon damage","obrażenia broni"),("damage resistance","odporność na obrażenia"),
("damage per second","obrażenia na sekundę"),("area damage","obrażenia obszarowe"),("fall damage","obrażenia od upadku"),
("ranged damage","obrażenia dystansowe"),("melee damage","obrażenia w zwarciu"),("fire resistance","odporność na ogień"),
("cooldown","czas odnowienia"),("crafting","wytwarzanie"),("crafting station","stanowisko rzemieślnicze"),
("crafting materials","materiały rzemieślnicze"),("crafting recipe","przepis rzemieślniczy"),
("fast travel","szybka podróż"),("waypoint","punkt orientacyjny"),("world map","mapa świata"),
("mini map","minimapa"),("minimap","minimapa"),("save game","zapisz grę"),("load game","wczytaj grę"),
("new game","nowa gra"),("continue game","kontynuuj grę"),("resume game","wznów grę"),("quit game","zakończ grę"),
("main menu","menu główne"),("game settings","ustawienia gry"),("game difficulty","poziom trudności"),
("video settings","ustawienia obrazu"),("audio settings","ustawienia dźwięku"),("key bindings","przypisanie klawiszy"),
("mouse sensitivity","czułość myszy"),("field of view","pole widzenia"),("frame rate","liczba klatek na sekundę"),
("fullscreen","pełny ekran"),("borderless window","okno bez ramek"),("windowed mode","tryb okienkowy"),
("motion blur","rozmycie ruchu"),("depth of field","głębia ostrości"),("texture quality","jakość tekstur"),
("shadow quality","jakość cieni"),("anti-aliasing","wygładzanie krawędzi"),("vertical sync","synchronizacja pionowa"),
("subtitles","napisy"),("apply changes","zastosuj zmiany"),("restore defaults","przywróć ustawienia domyślne"),
("respawn","odrodzenie"),("spawn point","punkt odrodzenia"),("checkpoint","punkt kontrolny"),
("game over","koniec gry"),("you died","nie żyjesz"),("mission failed","misja nieudana"),
("mission completed","misja zakończona"),("victory","zwycięstwo"),("defeat","porażka"),
("pick up","podnieś"),("drop item","upuść przedmiot"),("equip item","załóż przedmiot"),
("unequip item","zdejmij przedmiot"),("use item","użyj przedmiotu"),("loot all","zabierz wszystko"),
("inventory full","ekwipunek pełny"),("not enough resources","za mało zasobów"),("not enough gold","za mało złota"),
("hold to interact","przytrzymaj, aby wejść w interakcję"),("press to interact","naciśnij, aby wejść w interakcję"),
("aim down sights","celuj przez przyrządy"),("reload weapon","przeładuj broń"),("out of ammo","brak amunicji"),
("multiplayer","tryb wieloosobowy"),("single player","tryb jednoosobowy"),("co-op","tryb współpracy"),
("matchmaking","dobieranie graczy"),("player name","nazwa gracza"),("server browser","przeglądarka serwerów"),
("connection lost","utracono połączenie"),("waiting for players","oczekiwanie na graczy"),
("join game","dołącz do gry"),("leave game","opuść grę"),("party leader","lider drużyny"),
("team chat","czat drużyny"),("voice chat","czat głosowy"),("friendly fire","ogień sojuszniczy"),
("open inventory","otwórz ekwipunek"),("close inventory","zamknij ekwipunek"),
("loading screen","ekran ładowania"),("skip cutscene","pomiń przerywnik filmowy"),
("dialogue options","opcje dialogowe"),("dialogue history","historia dialogów"),
)
EN_PL=dict(ENTRIES)
counts=Counter(pl for _,pl in ENTRIES)
PL_EN={pl:en for en,pl in ENTRIES if counts[pl]==1}

def lookup(text,source,target,detector=None):
    core=" ".join(text.strip().split())
    if source=="auto":
        source=detector(core) if detector else None
        if source is None:source="en" if target=="pl" else "pl" if target=="en" else ""
    terms=EN_PL if (source,target)==("en","pl") else PL_EN if (source,target)==("pl","en") else {}
    if not terms:return None
    # Match the entire label, preserve trailing punctuation (not changed numbers or sentences).
    match=re.fullmatch(r"(.+?)([.!?:…]?)",core)
    key,suffix=match.groups() if match else (core,"")
    result=terms.get(key.casefold())
    if result is None:return None
    if key.isupper():result=result.upper()
    elif key[:1].isupper():result=result[:1].upper()+result[1:]
    return result+suffix
