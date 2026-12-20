# Torstein Visual Translator 2.3 Smart AI — Windows (wersja testowa)

Osobny program, niezależny od LiveLingo. Rozpoznaje tekst w obrazie przy użyciu lokalnego Torstein OCR (Windows.Media.Ocr), tłumaczy go i umieszcza w obszarach wykrytych przez OCR.

## Uruchomienie

1. Rozpakuj cały ZIP w osobnym folderze.
2. Uruchom `START.bat`. Windows 10/11 x64. Jeśli nie masz Python 3.12 x64 z Tkinter, launcher zaproponuje instalację oficjalnego, podpisanego instalatora do profilu użytkownika. Pillow, Windows Capture i wymagane biblioteki (około 52 MB dodatkowego pobrania) są instalowane automatycznie z PyPI z weryfikacją skrótów. Nie wymaga instalacji Tesseracta ani uprawnień administratora.
3. Domyślnie angielski → polski. Wybierz inny język, jeśli potrzebujesz. Program sam sprawdzi dostępność OCR przed tłumaczeniem. Gdy zabraknie modelu, wybierz **Tak** i potwierdź zgodę administratora w Windows (UAC). Instalator pobierze wyłącznie wymagane oficjalne składniki Basic i OCR przez Windows Update, bez zmieniania języka wyświetlania. W razie potrzeby program poprosi o restart. Przycisk **Języki OCR Windows** wyświetla teraz stan zainstalowanych modeli i umożliwia instalację wybranego. Polski OCR nie jest potrzebny, jeśli jedynie tłumaczysz na polski.
4. Jeśli korzystasz z trybu online, przy pierwszym tłumaczeniu aplikacja pyta o zgodę na wysłanie odczytanych napisów do usługi Google Translate. OCR działa lokalnie; nie wysyła zdjęć ani zrzutów ekranu. Nie wpisuj danych poufnych w tłumaczonych obszarach.

## Nowość 2.3 – lokalny zapas, szybsze napisy i lektor
W panelu **Napisy / lektor**:
- **Awaryjnie użyj lokalnego modelu EN ↔ PL** (domyślnie włączone): pamięć nadal ma pierwszeństwo, a jeśli usługa internetowa nie odpowie, program używa wcześniej zainstalowanych modeli Argos. Przy awarii cel ponowienia to 25 sekund; podczas tej przerwy program wybiera lokalny model. Zainstaluj modele przyciskiem „Modele offline EN ↔ PL”. „Tylko offline” nadal oznacza zero zapytań do tłumacza internetowego.
- **Szybko usuwaj nieaktualne napisy** (domyślnie włączone): w zwykłym trybie ciągłym i szybkim tłumaczeniu okna usuwa poprzedni tekst od razu po odczytaniu zmienionego/nieobecnego oryginału, nawet gdy nowe tłumaczenie jeszcze trwa. Można wyłączyć, aby przywrócić starszą stabilizację.
- **Automatycznie ukryj napisy po**: bez limitu (domyślnie), 1, 2, 3 albo 5 sekund. Identyczny nadal widoczny tekst nie pojawia się ponownie aż do zmiany treści. Dotyczy nakładek ciągłych i kursora; tryby stałe i zachowujące napisy pozostają bez limitu. W trybie kursora przesunięcie myszy uruchamia nowy odczyt.
- **Czytaj przetłumaczone napisy** (domyślnie wyłączone): czyta tylko tłumaczenie w języku docelowym, bez odczytu oryginału. Windows System.Speech wybiera zainstalowany głos zgodny z językiem (EN/PL i inne, jeśli dostępne). Brak głosu nie blokuje tłumaczenia. Dodaj zgodny głos pulpitu (SAPI) w Windows. Lektor nie wysyła tekstu do internetu. Przy ciągłych zmianach nowszy tekst zastępuje poprzednią wypowiedź, by nie powstała kolejka starych napisów; niektóre długie wypowiedzi mogą zostać przerwane. Zmiana prędkości w panelu. Dotychczasowy cichy odczyt pozostaje niezależny.

## Nowość 2.2 – Smart AI (opcjonalne ulepszenia)

Wybierz **Profil offline** i **Opcje Smart AI**. Profile 1.9/2.1 (**Turbo**, **Zrównoważony**, **Dokładny AI**) nadal działają jak wcześniej; wybranie ich przywraca domyślnie wyłączone nowe opcje. Dotychczasowy cichy odczyt, nakładka, kursor, modele, słowniki OCR, historia, PDF, obraz i aparat są zachowane.

| Profil | Lokalny model (beam / partia) | Ulepszenia domyślne |
| --- | --- | --- |
| Ultra Turbo | 1 / 16 | Adaptacja, gaming, stabilizacja, wykrywanie języka |
| Gaming AI | 2 / 10 | Wszystkie opcje Smart AI |
| Smart AI | 5 / 6 | Kontekst, ulepszony OCR, adaptacja, stabilizacja, detekcja |
| Offline AI | 3 / 8 | Wszystkie opcje oraz obowiązkowe tłumaczenie offline |

- **Inteligentny OCR**: pierwszy odczyt nadal wykonuje Windows OCR. Małe lub niepewne napisy można dodatkowo skanować po automatycznym zwiększeniu kontrastu, ostrości i powiększeniu. Współrzędne są przeliczane na oryginalny obraz; nie nadpisujemy źródła. Niepewne zamienniki i zmienione liczby są odrzucane. Dodatkowy OCR kosztuje czas i nie gwarantuje lepszej jakości każdej czcionki.
- **Kontekst zdań**: prawdopodobne sąsiednie fragmenty napisów (również wyśrodkowane dialogi) są tłumaczone razem. Nie łączymy zapisanych wcześniej wierszy, pełnych oddzielnych zdań ani odległych kolumn. Pamięć kontekstowa indeksuje do 50 tys. ostatnich zapisanych zwrotów w danym kierunku, ujednolicając wyłącznie odstępy, podziały wierszy i zapis NFC. Niejednoznaczne warianty nie są używane jako przybliżone trafienia; wcześniejsze dokładne i ręczne tłumaczenia mają priorytet. To pamięć całych zwrotów, nie model rozumujący całą fabułę.
- **Słownik gamingowy**: 119 terminów EN → PL i 117 jednoznacznych odpowiedników PL → EN. Dotyczy dokładnych etykiet/zwrotów interfejsu (np. Skill tree → Drzewko umiejętności), nie zniekształca dowolnych wypowiedzi przez mechaniczne podstawianie. Ręczna pamięć ma priorytet. Można go wyłączyć.
- **Odświeżanie adaptacyjne**: nowe napisy wracają do wybranego interwału. Przy nieruchomym obrazie 0,1 s może zostać zwiększone do 0,4 s, aby ograniczyć zużycie CPU/GPU; w każdej chwili możesz przywrócić stałe skanowanie. Tryb zgodności utrzymuje minimum 1,5 s.
- **Preferuj NVIDIA**: jawna preferencja GPU (CTranslate2, CUDA 12.x, zgodna karta i biblioteki). Przy braku CUDA, niezgodności lub problemie z pamięcią GPU program wraca do CPU i nie przechodzi samoczynnie online. Karta RTX 3060 może korzystać z lokalnej inferencji, ale Windows OCR pozostaje natywnym silnikiem Windows. Nie instalujemy sterowników/CUDA automatycznie.
- **Stabilizacja nakładki**: drobne przesunięcia tekstu są wygładzane; pojedyncze i podwójne chwilowe braki nie usuwają napisów od razu. Nowy tekst zastępuje stary po rozpoznaniu. Trzeci brak usuwa nieaktualny wiersz; tryb permanentny nadal ma własne zasady.
- **Wykrywanie EN/PL**: ustaw język źródła na AUTO. Nowy detektor korzysta z lokalnych słowników częstotliwościowych i cech językowych; alternatywny OCR jest sprawdzany tylko dla zainstalowanych pakietów, jeżeli jest potrzebny. W trybie kursora AUTO możliwa jest detekcja obu kierunków. Nie zapewniamy automatycznego wykrycia krótkich nazw własnych ani pełnej automatycznej detekcji wszystkich pozostałych języków.
- **Rekomendacja dla gier**: Gaming AI, Tylko offline, Preferuj NVIDIA lub Auto NVIDIA / CPU, 0,1 s, Cichy odczyt (tekst + OCR) i wybrane okno. Jeśli gra klatkuje, wybierz CPU (gry) lub Ultra Turbo i wyłącz dodatkowe OCR. Przed pierwszym użyciem offline wciąż trzeba zainstalować modele EN ↔ PL.

## Nowość 2.1 – Cichy odczyt, tryb eksperymentalny

Zaznacz **Cichy odczyt (tekst + OCR)** obok przycisku **Szybkie tłumaczenie okna**, wybierz języki (np. EN → PL), a następnie wybierz okno programu. Zalecane: **Tylko offline**, profil **Turbo**, skan co **0,1 s**. Opcja jest domyślnie wyłączona, aby wcześniejszy sposób działania pozostał dostępny.

- Odczytujemy widoczne etykiety tekstowe Windows UI Automation (lub standardowe natywne kontrolki statyczne) bezpośrednio do napisów w pamięci, bez mikrofonu, syntezy mowy, odtwarzania dźwięku i zamiany mowy z powrotem na tekst.
- Odczyt tekstu, OCR i tłumaczenie działają niezależnie. Bezpośrednie napisy można wysłać do tłumacza, zanim zakończy się OCR; mechanizm nie tworzy kolejki starych klatek. Tekst dostępny tylko jako piksele nadal odczytuje OCR. Wyniki są łączone według położenia; bezpośredni zapis nie podlega zgadywaniu pisowni OCR.
- Czytane jest tylko wybrane aktywne okno, z ograniczeniem liczby i wielkości etykiet. Nie pobieramy wartości pól edycji ani haseł, schowka lub ukrytej treści dokumentu. Jeśli mechanizm jest niedostępny, działa dotychczasowy OCR. Istniejące zasady pamięci i zgody na tłumaczenie online pozostają bez zmian.
- Prędkość zależy od aplikacji. Zwykłe okna z dostępnością tekstową mogą przyspieszyć; tekst renderowany przez grę, wideo lub grafikę nadal zależy od OCR. Nie gwarantujemy opóźnienia 100 ms dla całego tłumaczenia; w niektórych aplikacjach UI Automation może nie dać korzyści. Tryb można wyłączyć jednym kliknięciem.

## Nowość 2.0 – lokalne słowniki OCR i skanowanie 0,1 s

- Dołączono dwa lokalne słowniki częstotliwościowe: 50 tys. wpisów źródłowych dla EN i 50 tys. dla PL (46 727 i 49 667 użytecznych form po filtrowaniu). Nie wymagają pobierania ani dostępu do internetu. Źródło i warunki CC BY-SA 4.0: [dictionaries/NOTICE.md](dictionaries/NOTICE.md).
- Domyślna opcja **Koryguj błędy OCR** poprawia prawdopodobne pomyłki wizualne, np. „Welcorne to the rnenu” → „Welcome to the menu”, „Otworz drzwi i wlacz dzwiek” → „Otwórz drzwi i włącz dźwięk”. Korekta jest konserwatywna: zachowuje poprawne słowa, liczby, adresy i rozpoznawane identyfikatory; nie może gwarantować poprawności wszystkich nazw i skrótów. Przy wątpliwościach wyłącz opcję.
- **Słowniki OCR EN / PL** pozwalają definiować własne pary poprawek i usuwać je. Są zapisane lokalnie w `%LOCALAPPDATA%/TorsteinApps/TorsteinVisualTranslator/ocr_dictionary.json`. Korekta dotyczy nowych tekstów OCR, nie odczytu bezpośrednio z UI Automation; wcześniejsze dokładne wpisy w pamięci tłumaczenia pozostają nadrzędne.
- Ustawienie **Skan co** domyślnie wynosi **0,1 s (100 ms)** dla szybkiego okna, kursora i nakładki na żywo. Pozostawiono wolniejsze warianty, które można wybrać na słabszym sprzęcie. Przetwarzana jest aktualna klatka, bez kolejki przestarzałych ujęć. Niezmienione napisy nadal wykorzystują pamięć. 100 ms to docelowa częstotliwość skanowania, nie gwarantowany czas zakończenia nowego OCR i tłumaczenia; zgodnościowy tryb przechwytywania ma minimum 1,5 s. Tryby ręczny i przypięty pozostają bez zmian.
- Aby działać całkowicie offline, korzystaj z dotychczasowych pobranych modeli EN ↔ PL i opcji **Tylko offline**. Nie trzeba pobierać modeli ponownie.

## Nowość 1.9 – Turbo AI (offline i wydajność)

Dotychczasowe modele EN ↔ PL z wersji 1.8 i pamięć SQLite są automatycznie wykorzystywane. Nie trzeba ich pobierać ponownie. Wybierz **Tylko offline**, a następnie profil i urządzenie:

- **Turbo** – jedno najlepsze przewidywanie, partie do 12 nowych wierszy, krótsze czasy skanowania kursora i szybkiego okna. Priorytetem jest szybkość; niejednoznaczne tłumaczenia mogą być słabsze.
- **Zrównoważony** – domyślny profil, partie do 8 wierszy i sprawdzanie dwóch kandydatów tłumaczenia.
- **Dokładny AI** – do 4 kandydatów, partie do 6 wierszy oraz łączenie prawdopodobnych kontynuacji zdania (do 4 wierszy w jednej kolumnie). Wielowierszowe tłumaczenie dopasowuje się do wspólnego prostokąta. Nie zmieniamy wag Argos ani nie obiecujemy gwarantowanego wzrostu jakości; profil może pomóc przy kontekście i niejednoznacznościach kosztem dodatkowej pracy.
- **Auto NVIDIA / CPU** – próba użycia zgodnej karty NVIDIA z bibliotekami CUDA 12.x, a w razie braku bibliotek, pamięci GPU lub błędu bezpieczny powrót na CPU INT8 (bez sieci). GPU jest opcjonalne. CTranslate2 nie wymaga karty graficznej. Aby nie odbierać zasobów grze, wybierz **CPU (gry)**. Jeżeli GPU nie działa, sprawdź sterownik NVIDIA i [CUDA 12.x](https://developer.nvidia.com/cuda-12-8-0-download-archive); nie instalujemy sterowników ani CUDA bez zgody użytkownika. Po instalacji uruchom program ponownie. Aktualny użyty silnik pokazuje status tłumaczenia.
- Automatyczne rozgrzewanie aktualnie wybranego modelu po uruchomieniu, jeśli offline jest aktywne. Nowe wiersze są przetwarzane w partiach; najnowsza klatka ma pierwszeństwo, a gotowe wyniki z pamięci pojawiają się bez czekania. Pamięć ma nadal priorytet przed modelem, także przy zmianie profilu, więc profil wpływa na nowe tłumaczenia. Jeśli chcesz ponownie przetłumaczyć konkretny stary wpis, usuń go lub popraw w historii. 
- Ostrożne ponowne wykorzystanie pamięci dla takich samych napisów różniących się wyłącznie odstępami (lub kanonicznym zapisem Unicode). Nie zgadujemy tłumaczeń dla zmienionych liczb, słów i negacji.
- OCR wykorzystuje szybszy transfer BMP do lokalnego silnika Windows, ponownie używa silnika językowego i sprawdza zmiany w obrazie. W ciągłym trybie okna/ekranu niewielka zmiana powoduje skanowanie jej obszaru z zapasem; reszta odczytanych wierszy jest zachowana. Jeśli kadr zmienił się znacznie, występuje niepełny wiersz na krawędzi lub potrzebna jest weryfikacja, następuje pełny odczyt. W dynamicznej grze nadal może być konieczny odczyt całej klatki.
- **Odczyt tekstu pod kursorem** próbuje pobrać nazwę widocznego elementu Windows przez UI Automation bez zrzutu ekranu. Nie odczytuje pól edycji, haseł ani zawartości dokumentu. Jeśli aplikacja nie udostępnia odpowiedniej nazwy (częste w grach), używany jest standardowy OCR; opcję można wyłączyć. Szybki tryb AUTO może skrócić podwójny OCR tylko przy silnych dowodach na EN/PL.
- Modele działają bez Internetu po pierwszej instalacji. Profil, urządzenie i ustawienie odczytu są zapamiętywane. Wszystkie tryby poprzednich wersji są zachowane.

**Wydajność:** test Windows sprawdza oddzielne zapytania i partie tych samych dwunastu tekstów na rzeczywistym modelu CPU, wszystkie profile, tłumaczenie w obu kierunkach z blokadą żądań internetowych oraz przyrostowe OCR. GPU zależy od komputera i bibliotek — standardowy runner Windows nie ma RTX 3060, więc wykonanie na konkretnym GPU należy sprawdzić na urządzeniu. Dokumentacja: [CTranslate2 – wydajność](https://opennmt.net/CTranslate2/performance.html), [wymagania CUDA](https://opennmt.net/CTranslate2/installation.html).

## Nowość 1.8 – prawdziwe lokalne tłumaczenie EN ↔ PL

1. Uruchom program i kliknij **Modele offline EN ↔ PL**. Potwierdź jednorazowe pobranie obu modeli (ok. 139 MB łącznie) i opcjonalnego silnika CPU (dodatkowe biblioteki). Nie potrzebujesz klucza API, konta ani GPU.
2. Po pobraniu, weryfikacji SHA-256 i krótkim teście obu modeli program automatycznie zaznaczy **Tylko offline**. To ustawienie jest zapamiętywane. Możesz wtedy odłączyć Internet.
3. Wybierz EN → PL lub PL → EN. Dotyczy wszystkich trybów: zdjęcia, PDF, ekran, stałe i ciągłe nakładki, szybkie okno oraz tryb pod kursorem. **Automatycznie** przy celu EN/PL wykorzystuje tę samą lekką heurystykę EN/PL co kursor; przy niejednoznacznym tekście zakłada drugi język. W razie pomyłki wybierz źródło ręcznie.
4. Najpierw używana jest pamięć SQLite, czyli zapisane tłumaczenia i ręczne poprawki. Nowe napisy trafiają do modelu na procesorze, a przy włączonym zapisie wynik trafia też do pamięci.
5. Odznacz **Tylko offline**, aby wrócić do wcześniejszego tłumaczenia online z pozostałymi językami. Jeśli wybrany język nie ma modelu lub model nie działa, offline korzysta wyłącznie z dostępnej pamięci; nie łączy się automatycznie z Internetem.

Modele są przechowywane w folderze `%LOCALAPPDATA%\TorsteinApps\TorsteinVisualTranslator\local_models`. Po instalacji aplikacja nie pobiera ich ponownie. W razie uszkodzenia pliku zamknij aplikację, zmień nazwę folderu local_models i zainstaluj modele ponownie. Pliki pamięci i instalacja starszej wersji pozostają osobne. Pierwsze uruchomienie, instalacja modeli oraz brakujących pakietów OCR Windows wymagają Internetu; po ich instalacji całe tłumaczenie EN/PL działa lokalnie. Jakość modeli może różnić się od tłumacza online; krótkie słowa bez kontekstu i specjalistyczna terminologia mogą być niejednoznaczne.

Źródła: [Argos Translate](https://github.com/argosopentech/argos-translate) ([katalog pakietów](https://github.com/argosopentech/argospm-index)), [ustalona kopia pakietów 1.9](https://huggingface.co/TiberiuCristianLeon/Argostranslate/tree/87d203bb2f327468181aded3cfe89b2c57c5df70), [CTranslate2](https://github.com/OpenNMT/CTranslate2), [SentencePiece](https://github.com/google/sentencepiece), [sacremoses](https://github.com/alvations/sacremoses), [subword-nmt](https://github.com/rsennrich/subword-nmt). Ustalona kopia pakietów jest pobierana oddzielnie, nie dołączamy wag modeli do ZIP-a. Tokenizacja wykorzystuje zależnie od modelu BPE lub SentencePiece; silnik nie instaluje PyTorch ani pełnego pakietu Argos. 

## Nowość 1.7 – tłumaczenie pod kursorem

1. W panelu programu wybierz kierunek **Automatycznie EN ↔ PL**, **Angielski → polski** lub **Polski → angielski**.
2. Kliknij **Tłumacz pod kursorem**. Program weryfikuje OCR dla wybranych języków. W trybie AUTO potrzebne są modele OCR angielski i polski; jeśli któregoś brakuje, aplikacja proponuje instalację z Windows Update.
3. Panel zostanie zminimalizowany. Najedź na napis i przytrzymaj kursor przez około 0,3 s. Program rozpoznaje najbliższy wiersz w małym obszarze wokół kursora (do 720 × 160 pikseli), a wynik wyświetla w okienku obok. Przechwytywanie jest lokalne, okienko nie przechwytuje kliknięć i jest umieszczane poza skanowanym obszarem. Przy przesunięciu kursora stary wynik znika, a opóźnione odpowiedzi nie nadpisują nowego wyniku.
4. Kierunek AUTO rozpoznaje język lokalnie na podstawie polskich znaków, słownictwa i końcówek oraz zapisanej pamięci. Przy niejednoznacznych słowach domyślnie wybiera EN → PL; w razie pomyłki wymuś kierunek. To lekka heurystyka, nie pełny detektor wszystkich języków.
5. Pamięć SQLite i **Tylko offline** działają tak samo jak w innych trybach. Znany tekst jest pobierany bez sieci, a w trybie offline nieznany tekst jest tłumaczony przez zainstalowany model EN/PL; bez niego wyświetla informację o braku wpisu.
6. **Ctrl+Alt+F9** kończy sesję, **Ctrl+Alt+F8** wymusza ponowne rozpoznanie (jeśli skróty dostępne). Przywrócenie panelu wstrzymuje skanowanie; kliknij Zatrzymaj lub ponownie zminimalizuj panel.

Skanowanie nie jest natychmiastowe — czas zależy od OCR i usługi tłumaczenia; powtórne napisy z bazy nie czekają na sieć. Tryb kursora używa zrzutu pulpitu, więc chronione treści, niektóre gry i ekskluzywny pełny ekran mogą nie działać. Dla gier zalecany tryb okna bez ramek. Bardzo długie wiersze wychodzące poza skanowany obszar mogą być odczytane częściowo. Wszystkie wcześniejsze tryby pozostają dostępne.

## Nowość 1.6 – pamięć tłumaczeń i offline

- **Zapamiętuj tłumaczenia** jest domyślnie włączone. Udane tłumaczenia są zapisywane lokalnie w SQLite, także przy tłumaczeniu obrazów, PDF, nakładki stałej, ciągłej i szybkiego okna. Nie zapisujemy obrazów ani źródeł zrzutu. Baza pozostaje po zamknięciu programu, ponownym uruchomieniu komputera i rozpakowaniu kolejnej wersji: `%LOCALAPPDATA%\TorsteinApps\TorsteinVisualTranslator\translation_memory.sqlite3`.
- Gdy OCR ponownie odczyta ten sam tekst dla tej samej pary języków, program od razu korzysta z bazy zamiast usługi sieciowej. AUTO ma oddzielną pamięć od jawnie wybranych języków. Dopasowanie jest dokładne (po usunięciu skrajnych spacji), nie zgaduje podobnych tekstów. OCR nadal wymaga czasu; drobna zmiana tekstu może wymagać nowego tłumaczenia.
- **Tylko offline** nie wysyła zapytań do usługi tłumaczeń. Od wersji 1.8 po zainstalowaniu modeli EN/PL nowe wiersze tej pary są tłumaczone lokalnie. Bez modelu lub dla pozostałych języków działa dotychczasowy tryb pamięci. Pierwsza instalacja aplikacji i brakującego OCR mogą wymagać Internetu.
- **Pamięć / historia** pozwala przeglądać z paginacją, szukać w oryginałach i tłumaczeniach, filtrować pary języków, poprawiać pojedyncze wpisy, usuwać zaznaczone lub całą bazę. Zarządzanie dostępne po zatrzymaniu tłumaczenia. Poprawki obowiązują w kolejnych sesjach.
- **Eksport JSON** zapisuje kopię wszystkich wpisów, a **Import JSON** scala ją bez nadpisywania istniejących wpisów/korekt. Import przyjmuje poprawny eksport do 50 MB i 100 000 wpisów. Przełączniki są zapamiętywane. Odznaczenie zapamiętywania wyłącza zapis nowych wyników, ale odczyt bazy nadal działa.
- Baza oraz eksport zawierają zwykły tekst, nie są szyfrowane przez aplikację. Nie tłumacz poufnych obszarów z włączonym zapisem. Możesz wyłączyć zapamiętywanie i usunąć zapisane wpisy.

## Tłumaczenie zdjęć

- Otwórz obraz PNG/JPG/WebP/BMP/TIFF, wklej obraz ze schowka lub wybierz stronę PDF.
- Możesz też wybrać **Aparat**, aby wykonać jedno zdjęcie domyślną kamerą Windows (wymaga zgody systemowej). Alternatywnie użyj aplikacji Aparat Windows i wczytaj zdjęcie.
- **Automatycznie tłumacz wczytany obraz** jest domyślnie zaznaczone: od razu po wczytaniu pliku, schowka, PDF lub zdjęcia z kamery rozpoczyna się tłumaczenie i pojawiają się pierwsze gotowe wiersze. Po wyłączeniu opcji kliknij **Tłumacz obraz**. Oryginał jest w lewym panelu, wynik w prawym.
- **Zapisz obraz PNG / JPG** zapisuje oddzielny plik. Można skopiować tekst lub zapisać TXT.

## Nowość 1.5 – szybkie tłumaczenie okna

1. Otwórz grę lub aplikację w trybie okna albo bez ramek.
2. Ustaw języki, kliknij **⚡ Szybkie tłumaczenie okna** i wybierz konkretne okno z listy.
3. Translator minimalizuje panel, przechwytuje wyłącznie wybrane okno przez Windows Graphics Capture i pokazuje napisy na nim. Jeżeli WGC jest niedostępne, próbuje bezpośrednio przechwycić to samo okno przez Pillow. Nie przechodzi automatycznie do skanowania pulpitu z ukrywaniem nakładki.
4. Najnowsza klatka zastępuje poprzednią w pamięci, OCR pomija identyczne obrazy, a tłumaczenia wierszy są pobierane równolegle. Gotowe wiersze pojawiają się bez czekania na całość. Poprzednie napisy pozostają podczas oczekiwania na następne; po potwierdzonym zniknięciu tekstu nieaktualne napisy znikają. Nakładka nie jest okresowo ukrywana do przechwycenia.
5. Przełączenie na inne okno ukrywa nakładkę; powrót ją przywraca. Ctrl+Alt+F9 kończy sesję (jeśli skrót dostępny); można także przywrócić panel i wybrać Zatrzymaj.

Nie jest to tłumaczenie z zerową latencją: OCR i internet potrzebują czasu. Szybkość zależy od procesora, GPU, ilości tekstu oraz połączenia. WGC może wyświetlać systemową obwódkę przechwytywania. Ekskluzywny pełny ekran, chroniona zawartość i niektóre gry mogą blokować przechwytywanie lub nakładki. Skanowanych jest do 80 wierszy w wybranym oknie. Pozostałe tryby i funkcje z 1.4 są nadal dostępne. W 1.5.1 dodatkowo dopasowano pozycję i rozmiar nakładki do obszaru klienta w trybie zgodności.

## Stała nakładka – bez cyklicznego skanowania

Domyślny tryb w wersji 1.4 to **Stała – ręczne odświeżanie**. Po zaznaczeniu fragmentu lub kliknięciu **Cały ekran** aplikacja wykona jeden zrzut i przypnie wynik tłumaczenia. Pozostanie on na ekranie, aż zamkniesz nakładkę lub ręcznie zlecisz odświeżenie. Program nie skanuje ekranu w tle pomiędzy odświeżeniami. Kliknięcia w inne programy nadal przechodzą przez nakładkę.

- **Ctrl+Alt+F8** odświeża przypięte tłumaczenie; **Ctrl+Alt+F9** zatrzymuje nakładkę. Skróty działają, jeśli Windows pozwolił je zarejestrować. W przeciwnym razie użyj przycisków **Odśwież stałą nakładkę** i **Zatrzymaj** na panelu.
- Przy ręcznym odświeżeniu nakładka może być przez chwilę niewidoczna, aby pobrać oryginalny obraz; wcześniejsze tłumaczenie zostanie następnie przywrócone do czasu uzyskania nowego wyniku. Nie ma okresowego migania.
- Gdy na ekranie zmieni się tekst, poprzednie tłumaczenie pozostaje na miejscu do odświeżenia. Stałe tłumaczenie działa do zamknięcia programu.
- Jeśli chcesz ciągłego tłumaczenia, wybierz **Na żywo – ciągłe OCR**. Tryb **Na żywo – zachowuj napisy** trzyma już przetłumaczony tekst do chwili zastąpienia go nowym tłumaczeniem (może pokazywać nieaktualne fragmenty, gdy oryginał zniknie).

## Nakładka na żywo

1. Wybierz tryb **Na żywo – ciągłe OCR** lub **Na żywo – zachowuj napisy**. Otwórz grę, film, przeglądarkę lub aplikację.
2. W Visual Translator wybierz **Zaznacz ekran** i przeciągnij prostokąt wokół obszaru tekstu na głównym monitorze.
3. Gdy zaznaczona jest **Automatyczna nakładka po zaznaczeniu ekranu** (domyślnie włączona), nakładka uruchomi się sama po zaznaczeniu obszaru. Gdy wyłączysz tę opcję, kliknij **Uruchom nakładkę**. Możesz również wybrać **Cały ekran**, bez rysowania prostokąta. Panel zostanie zminimalizowany, a nakładka będzie odświeżać przetłumaczone napisy we wskazanym obszarze; przepuszcza kliknięcia do aplikacji pod spodem.
4. Przywróć panel z paska zadań, aby wstrzymać skanowanie, i kliknij **Zatrzymaj**. Zminimalizuj ponownie, aby wznowić bez zatrzymywania.
5. Możesz zmienić odstęp skanowania i krycie. W grach wybierz tryb okna lub pełnego ekranu bez ramek.

## Jak działa i ograniczenia

- Tło jest przybliżane kolorem otoczenia lub jednolitym jasnym/ciemnym prostokątem. To nie jest rekonstrukcja tekstury obrazu ani generatywne usuwanie tekstu.
- Tłumaczenie jest dopasowywane rozmiarem fontu do wykrytego wiersza. Bardzo długie tłumaczenia mogą być ciasne; pionowy i obrócony tekst nie są zoptymalizowane. Niska rozdzielczość może utrudnić OCR.
- Obsługiwanych jest 21 języków tłumaczenia; rozpoznawanie wymaga odpowiedniego pakietu Windows. Tryb AUTO wykrywa język w serwisie tłumaczeń, ale model OCR nadal wybiera użytkownik.
- Tłumaczenie wymaga Internetu. Publiczny endpoint Google Translate nie jest gwarantowaną usługą API i może zwrócić ograniczenie, błąd lub zostać zmieniony. W przypadku błędu tekst oryginalny nie jest zasłaniany. 
- Nakładka pracuje na głównym monitorze, nie modyfikuje innych programów i nie nagrywa dźwięku. Niektóre gry, chronione materiały, ekskluzywny pełny ekran i aplikacje blokujące zrzuty mogą być niedostępne. W trybie stabilnym nakładka pozostaje widoczna podczas skanowania. Krótka kalibracja sprawdza, czy Windows potrafi przechwytywać obraz bez nakładki. Jeżeli nie, program zaproponuje tryb zgodności z chwilowym ukrywaniem nakładki (może migać); w trybie zgodności odstęp skanów wynosi co najmniej 1,5 s. Opóźnienie zależy od liczby tekstów i sieci.
- Jednorazowe tłumaczenie obejmuje maks. 120 wierszy, skan na żywo maks. 40. Wybierz mniejszy obszar, jeśli tekstu jest więcej. Wyniki starszych tłumaczeń są chwilowo cache'owane w RAM.
- Kamera to pojedyncze zdjęcie, a PDF – jedna strona jako obraz. Nie jest to edytor PDF ani transmisja wideo z kamery.
- Wersja preview: rzeczywisty sprzęt kamery i zachowanie w poszczególnych grach wymagają lokalnych testów.

## Zmiany w 1.4

- Domyślna stała nakładka z jednym zrzutem ekranu, bez automatycznych skanów po tłumaczeniu.
- Ręczne odświeżanie przyciskiem lub Ctrl+Alt+F8; zatrzymywanie Ctrl+Alt+F9 lub z panelu.
- Dodatkowy tryb na żywo zachowujący stare tłumaczenia do ich zastąpienia.
- Błąd ręcznego odświeżenia nie usuwa ostatniego tłumaczenia.

## Zmiany w 1.3

- Stabilna nakładka: na obsługiwanym Windows nie jest ukrywana przy przechwytywaniu ekranu. Jednorazowy test kolorów weryfikuje pomijanie nakładki przez zrzut.
- Gotowe tłumaczenia pozostają widoczne w trakcie kolejnego tłumaczenia. Drobne zmiany współrzędnych OCR nie przesuwają napisu, a pojedynczy błąd rozpoznania nie usuwa go natychmiast.
- Nie zmieniamy niezmienionych elementów nakładki, a obrazy napisów są wymieniane bez usuwania okna. Kolor tła nakładki pozostaje stabilny dla tego samego tekstu.
- Jeśli przechwytywanie bez migania jest niedostępne, można świadomie wybrać starszy tryb zgodności.

## Zmiany w 1.2

- Domyślne automatyczne tłumaczenie wczytanych obrazów, PDF, schowka i aparatu; niezależna automatyczna nakładka po zaznaczeniu ekranu; obie opcje wyłączalne.
- Jedno kliknięcie: cały główny ekran na żywo.
- Tłumaczenie stopniowe: gotowe wiersze pojawiają się, zanim skończy się tłumaczenie całego obrazu.
- Szybszy domyślny odstęp skanowania 0,8 s; opcjonalnie 0,4 s. Rzeczywista częstotliwość zależy od OCR i sieci.

## Zmiany w 1.1

- Weryfikacja zainstalowanych pakietów przed tłumaczeniem obrazu i nakładką.
- Automatyczna instalacja po zgodzie użytkownika i UAC, bez ręcznego PowerShell.
- Obsługa już zainstalowanych pakietów, niedostępnego języka, odmowy UAC, restartu i błędów Windows Update.
- Własne testy logiki instalatora na Windows z imitowanymi poleceniami DISM (bez modyfikacji systemu).

## Kod i testy

Python 3.12, Tkinter, Pillow, Windows PowerShell 5.1 i Windows Runtime. 
`python -m unittest discover -s tests -v` sprawdza geometrię, renderowanie, zachowanie oryginału przy błędzie i cache.
`python tests/native_integration.py` na Windows wykonuje prawdziwe OCR, przeskalowane OCR i OCR strony PDF; test publicznej usługi tłumaczeń jest informacyjny.
`python app.py --smoke-ui` uruchamia okno, podgląd i inicjuje nakładkę.


`python tests/installer_integration.py` na Windows wykonuje logikę instalatora z symulowanym DISM. Rzeczywiste pobieranie pakietu i zgodę UAC trzeba sprawdzić na docelowym komputerze.
