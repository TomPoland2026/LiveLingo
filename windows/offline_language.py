"""Local EN/PL lexical evidence from Torstein Visual Translator."""
import re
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
