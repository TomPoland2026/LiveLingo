# LiveLingo Mobile 1.11 – anty-pętla lektora
W odczycie głosowym włączone jest domyślnie **Nie czytaj powtórzeń (anty-pętla)**.
Lektor zachowuje ostatnie odczyty przez 10 s dla krótkich i 30 s dla dłuższych powtórzeń. Kolejne identyczne fragmenty przedłużają blokadę. Tekst z inną liczbą, negacją albo treścią jest czytany.
Filtr rozpoznaje też powielone fragmenty wewnątrz jednego tłumaczenia; napisy i pełna historia nie są modyfikowane. W dźwięku telefonu dodatkowo wykrywany jest dokładny powrót tłumaczenia w przeciwnym kierunku.
Po odczekaniu lub zmianie krótkiej wypowiedzi lektor może ponownie odczytać identyczne słowa. Możesz wyłączyć filtr, jeśli celowo ćwiczysz powtarzanie.
Funkcja działa lokalnie i zachowuje tryb ciągły, Turbo, modele offline, nakładkę, pliki napisów i OCR.
APK to osobna wersja testowa. Przy pierwszym uruchomieniu przygotuj modele i nadaj uprawnienia. Mikrofon i ciągły lektor: użyj słuchawek.

# LiveLingo Mobile 1.10 – tryb ciągły
W Ustawieniach włącz **Tryb ciągły – bez przerw w nasłuchu**. Wybierz 1,5 s lub 2 s oraz Rozmowa PL ↔ EN.
Osobny wątek czyta dźwięk, a bufor przekazuje ramki do rozpoznawania. Tłumaczenia są odczytywane kolejno.
Dźwięk telefonu: lektor nie jest przechwytywany przez aplikację. Mikrofon: do lektora używaj słuchawek i zaznacz ich opcję; w przeciwnym razie są tylko napisy.
Przy przeciążeniu bufor i kolejka są ograniczone; oryginalny i przetłumaczony tekst pozostają w historii, jeśli zostały rozpoznane.
Tryb może działać online lub offline po przygotowaniu modeli. Tryby Turbo i klasyczne są dostępne po wyłączeniu przełącznika.
APK testowy ma odrębny identyfikator pakietu; modele i uprawnienia trzeba przygotować ponownie.

# Turbo – szybsze tłumaczenie mowy

W Ustawieniach wybierz fragment **1,5 s – TURBO** (domyślny) lub **2 s – szybko**.
AUTO i rozmowa dwukierunkowa kończą krótką frazę po ok. 350 ms ciszy, a limit
długości wynosi 1,5/2 s zamiast dawnego minimum 4 s. Na urządzeniach z co najmniej
czterema rdzeniami rozpoznawanie języków AUTO jest równoległe w Turbo.
Nadal dostępne są ustawienia 4/6/8 s dla dłuższych wypowiedzi.
Szybki lektor używa bezpośredniej syntezy zamiast zapisu WAV, ale wtedy głośność
jest ograniczona do 100%; tryb wzmocnienia 100–300% pozostaje przy wyłączonej opcji
Szybki lektor. Suwak tempa jest niezależny. Opcja Słuchawki pozwala tłumaczyć
w trakcie czytania, z mikrofonu wyłącznie w słuchawkach, aby uniknąć sprzężenia.
Krótsze frazy mogą obniżyć dokładność. Czasy są docelowymi granicami segmentu,
nie gwarantowanym całkowitym opóźnieniem tłumaczenia.

# LiveLingo Mobile 1.9 – tryb tylko offline

W nowej karcie **Modele offline** kliknij **Przygotuj offline EN ↔ PL**.
Jednorazowo pobierane są lokalne modele Vosk (mowa) i ML Kit (tłumaczenie).
Po pobraniu aplikacja sprawdza obydwa kierunki i włącza **Tylko offline**.
**Sprawdź lokalne tłumaczenie EN ↔ PL** pozwala przeprowadzić test także w trybie samolotowym.
Tryb ścisły blokuje automatyczne pobieranie modeli przy uruchamianiu tłumacza mowy,
OCR ekranu, zdjęć/PDF i plików napisów. Brakujący model zgłasza błąd zamiast pobierać go
w tle. Dla innych języków użyj dotychczasowych przycisków pobierania lub przycisku
**Pobierz modele tekstu** w narzędziach OCR i napisów. Przy AUTO przygotowanie modeli
tekstu pobiera EN/PL i język docelowy; pozostałe języki trzeba przygotować osobno.
ML Kit wykonuje tłumaczenie na telefonie po pobraniu pakietów, nie jest to nowy
autorsko wytrenowany model. Synteza wymaga głosów offline Androida.
Nowa testowa aplikacja instaluje się obok starszej, ma osobny magazyn danych:
należy przygotować jej modele na nowo.

# LiveLingo 1.6 – Tłumacz rozmowy bez powtarzania (Android)

Natywna aplikacja Android (Java), która rozpoznaje mowę lokalnie i wyświetla tłumaczone napisy jako pływającą nakładkę. Domyślnie: automatyczne wykrywanie angielskiego i polskiego → polski.

## Nowości w wersji 1.6 – odczyt tylko tłumaczenia

Tryb rozmowy automatycznie rozpoznaje jeden z dwóch wybranych języków i tłumaczy na drugi. Nowa opcja **Czytaj tylko tłumaczenie** jest domyślnie włączona również po aktualizacji z 1.5. Oryginał nadal jest widoczny w napisach i historii, ale nie jest dodawany do kolejki syntezy mowy.

1. W sekcji **Rozmowa dwukierunkowa** włącz automatyczny tłumacz rozmowy.
2. Wybierz dwa języki, np. polski i hiszpański. Jeśli ich modeli jeszcze nie ma, kliknij **Pobierz modele rozmowy**.
3. Zostaw włączone **Czytaj tylko tłumaczenie** i **Czytaj tłumaczenia automatycznie**.
4. Rozpocznij rozmowę. Wypowiedź po polsku zostanie odczytana wyłącznie po hiszpańsku, a hiszpańska wyłącznie po polsku. Zanim odpowiesz, poczekaj na koniec lektora.
5. Wyłączenie opcji odczytu tylko tłumaczenia przywraca odczyt obu wersji. Zmiana obowiązuje dla kolejnych odczytów, także po naciśnięciu **Odczytaj ostatni**. Nie przerywa już rozpoczętego odczytu.
6. Zainstaluj lokalne głosy obu języków w ustawieniach syntezy mowy Androida, jeśli któregoś brakuje.

Wersja 1.6 aktualizuje APK 1.4/1.5 bez zmiany identyfikatora pakietu i podpisu. Nie trzeba odinstalowywać poprzedniej aplikacji ani usuwać pobranych modeli; konieczne mogą być dodatkowe modele dla nowo wybranych języków. Testy: 79 kontroli JVM, w tym 14 nowych kontroli kolejki odczytu tylko tłumaczenia i zmiany kierunku. Zweryfikowano kompilację i podpis APK. Nie wykonywano rzeczywistego nagrania na telefonie.

## Nowości w wersji 1.5 – tryb rozmowy

1. Zainstaluj APK jako aktualizację wersji 1.4 (ten sam identyfikator pakietu i ten sam podpis).
2. Włącz **Automatyczny tłumacz rozmowy ↔** w sekcji **Rozmowa dwukierunkowa**. Standardowo wybrane są angielski i polski. W razie potrzeby wybierz inną parę z 15 dostępnych języków rozpoznawania mowy. Po włączeniu domyślnie używany jest mikrofon, odczyt automatyczny jest włączony, a nakładka nie jest konieczna.
3. Kliknij **Pobierz modele rozmowy** (sprawdza lub pobiera lokalne modele obu języków i kierunków). Jeśli masz modele z 1.4, nie musisz ich ponownie pobierać, chyba że brakuje któregoś modelu.
4. Kliknij **Rozpocznij** i mów po kolei. Angielska wypowiedź jest tłumaczona na polski; polska na angielski. Aplikacja wyświetla oba teksty, odczytuje najpierw oryginał odpowiednim głosem, potem tłumaczenie drugim głosem. Kierunek zmienia się automatycznie zgodnie z wykryciem języka, nie na podstawie kolejności rozmówców.
5. Przy mikrofonie nasłuchiwanie jest czasowo wstrzymywane podczas odczytu, aby aplikacja nie rozpoznawała własnego lektora. Poczekaj na zakończenie obu wersji i zrób krótką pauzę, zanim odpowiesz. Kolejne automatyczne odczyty nie przerywają drugiej połowy bieżącej pary; przy długim ciągłym dźwięku aplikacja zachowuje najnowszą oczekującą parę, by nie opóźniać odczytu.
6. **Odczytaj ostatni** pozwala powtórzyć oba teksty; przełącznik odczytu głosowego umożliwia używanie samych napisów. Zainstaluj lokalne głosy obu języków w ustawieniach syntezy mowy Androida, jeśli któregoś brakuje.
7. Aby wrócić do wcześniejszego trybu jednego kierunku (AUTO lub ręcznego), zatrzymaj sesję i wyłącz tryb rozmowy. Nadal działają zapisy napisów, historia, nakładka / PiP i wzmocnienie lektora.

Przetestowano logikę obu kierunków, kolejność i nieprzerywanie odczytu dwóch wersji, anulowanie lektora, wyświetlanie kierunku oraz wcześniejsze funkcje (łącznie 65 kontroli JVM). Kod skompilowano, APK podpisano i zweryfikowano. Nie wykonano testu mikrofonu, głosów ani realnych rozmów na fizycznym Androidzie. Wykrywanie pozostaje heurystyczne, w krótkich lub zaszumionych wypowiedziach może się mylić.

## Nowości w wersji 1.4 – automatyczne wykrywanie języka mówionego

1. Włącz **Automatycznie wykrywaj język**. Jest włączone domyślnie.
2. Wybierz 2 lub 3 języki w **Wybierz języki AUTO (2–3)**. Domyślne: angielski i polski; można np. wybrać angielski, niemiecki i ukraiński.
3. Ustaw język docelowy, np. polski. Kliknij **Pobierz / sprawdź modele** (najlepiej przez Wi-Fi). Aplikacja pobiera osobne lokalne modele mowy i wymagane modele tłumaczenia.
4. Kliknij **Rozpocznij** i wybierz źródło dźwięku: mikrofon lub dźwięk innych aplikacji. Każdy model rozpoznaje ten sam fragment PCM; aplikacja porównuje pewność słów, czas rozpoznanej mowy i liczbę rozpoznanych słów. Wynik może zmieniać się pomiędzy kolejnymi wypowiedziami.
5. AUTO z kodem wybranego języka pokazuje wynik. Znak ~ i komunikat „niepewne” informują o małej przewadze jednego modelu. Wynik o bardzo słabych podstawach jest pomijany. Krótkie zwroty, szum, muzyka i podobne języki mogą skutkować pomyłkami.
6. Zatrzymaj sesję, aby zmienić listę języków lub wyłączyć AUTO i wrócić do trybu ręcznego. W trybie ręcznym nadal można zmieniać przygotowane pary podczas nasłuchiwania.

Tryb AUTO jest metodą heurystyczną na wynikach niezależnych akustycznych modeli Vosk, a nie specjalizowanym modelem identyfikacji języka. Nie wykrywa języków spoza wybranej listy. Pracuje z fragmentami o długości do 4–8 sekund (lub krótszymi przy przerwie w mowie). Nie przetwarza jednocześnie 15 modeli, by zmniejszyć zużycie RAM i CPU; na wolniejszych telefonach zalecamy 2 modele. Po pobraniu działa lokalnie. Pamiętaj, że systemowa synteza głosu zależy od wybranego silnika i zainstalowanych głosów.

**Informacja historyczna o przejściu 1.3 → 1.4:** wersja 1.4 ma nowy identyfikator pakietu `pl.livelingo.auto14` i nowy podpis, ponieważ wcześniejszy klucz nie był dostępny. Nie zastępuje LiveLingo 1.3. Zachowaj starszą aplikację, aby nie stracić jej historii i modeli; w Auto14 pobierz modele i nadaj uprawnienia od nowa.

**Weryfikacja:** 43 kontrole JVM (w tym 10 logicznych testów AUTO), kompilacja wszystkich klas aplikacji, weryfikacja podpisu APK, uprawnień, manifestu oraz zasobów. W APK wykorzystano niezmienione biblioteki i zasoby poprzedniej wersji wraz z nowo skompilowanym kodem aplikacji; projekt źródłowy jest zgodny z Android Studio. Nie wykonywano testu rzeczywistego rozpoznawania dźwięku na telefonie ani pomiarów dokładności detekcji.

## Nowości w wersji 1.3 – naprawa obsługi okienka tłumaczenia

- Panel **Okienko tłumaczenia** znajduje się pod głównymi przyciskami uruchamiania. Pokazuje realny stan Settings.canDrawOverlays, komunikat o niepowodzeniu oraz skróty do ustawień.
- Android 16 może wymagać dodatkowego potwierdzenia dla aplikacji zainstalowanych z pliku APK przed udzieleniem zgody na wyświetlanie nad aplikacjami. Jeżeli przełącznik jest zablokowany: kliknij **Odblokuj ustawienia • Android 16**, sprawdź Informacje o aplikacji → menu ⋮ → **Zezwól na ustawienia z ograniczonym dostępem** (nazwa zależy od telefonu), potwierdź zgodnie z instrukcjami systemu. Następnie wróć do LiveLingo, kliknij **Nadaj uprawnienie** i na liście odszukaj LiveLingo Mobile. Rób to wyłącznie dla aplikacji, której ufasz. Nie wyłączaj globalnego zabezpieczenia i nie obchodź ograniczeń administratora.
- **Test okienka** pokazuje przykładowy napis przez 10 sekund bez uruchamiania mikrofonu lub przechwytywania. **Pokaż okienko** podczas aktywnej sesji ponownie wyświetla nakładkę bez restartowania tłumaczenia. Przycisk Pokaż okno dostępny jest również w powiadomieniu sesji.
- Okienko korzysta z kontekstu okna dla Androida 11+, ograniczenia przesuwania do rozmiaru ekranu i czytelnego komunikatu, gdy system cofnie uprawnienie lub odrzuci dodanie okna. W poprzedniej wersji takie ostrzeżenia mogły zostać nadpisane stanem rozpoznawania mowy.
- **Napisy w małym oknie (PiP)** to niezależna opcja wykorzystująca systemowy obraz w obrazie. Kliknij ją i rozpocznij tłumaczenie. Jeśli sesja już działa, przycisk włącza PiP od razu. Tryb PiP nie wymaga SYSTEM_ALERT_WINDOW, może jednak wymagać osobnego uprawnienia obrazu w obrazie i musi być obsługiwany przez telefon. Można wykonać test PiP bez aktywnego mikrofonu. W PiP wyświetla się tłumaczenie, języki i opcjonalnie oryginał. System pozwala przesuwać okno, a rozszerzenie okna przywraca główny interfejs.
- W razie braku zarówno nakładki, jak i PiP można nadal czytać tłumaczenia w głównej aplikacji i słuchać lektora. LiveLingo nie omija uprawnień, ustawień organizacji, trybu Android Go ani ekranów aplikacji blokujących nakładki.
- Zachowano wszystkie funkcje 1.2, w tym wzmocnienie lektora 0–300%, i ten sam identyfikator oraz podpis APK.

Przeprowadzono 33 kontrole JVM: 8 ograniczeń położenia nakładki, 13 przetwarzania audio, 12 języków i SRT. Kompilację i podpis APK zweryfikowano. Nie testowano realnych okien systemowych na fizycznym telefonie z Androidem 16.

## Funkcje wprowadzone w wersji 1.2 – mocniejszy głos

- **Głośność lektora 0–300%**: rzeczywiste wzmocnienie próbek PCM głosu, z łagodnym ograniczaniem szczytów sygnału i dodatkowym wyrównaniem cichych nagrań w trybie wzmocnienia. Poziom 100% to zwykły sygnał, wartość 0% wycisza. Przy poprzednim ustawieniu 100% nowa wersja zaczyna od 150%; niższe poziomy i wyciszenie pozostają zachowane.
- **Regulacja podczas odtwarzania**: krótki bufor audio reaguje na przesunięcie suwaka w trakcie odczytu. Zmiana głośności nie zatrzymuje ręcznego testu nawet przy wyłączonym odczycie automatycznym. Zmiana tempa obowiązuje przy kolejnej wypowiedzi.
- **Multimedia telefonu**: osobny suwak regulujący systemową głośność multimediów. Odtwarzanie lektora jest kierowane na tę kategorię audio, podobnie jak film/muzyka. Przyciski głośności telefonu kontrolują tę kategorię podczas korzystania z aplikacji. Zmiana poziomu multimediów wpływa również na inne aplikacje i nie jest wykonywana automatycznie.
- **Test głosu**: dłuższy przykładowy tekst po polsku do wypróbowania suwaka na żywo. Zacznij od 150% i dostosuj do wygodnego poziomu. Duże wzmocnienie stosuj tylko w razie potrzeby, zwłaszcza w słuchawkach.
- Lokalna synteza najpierw tworzy prywatny plik WAV w pamięci podręcznej, następnie aplikacja odtwarza go z wzmocnieniem i usuwa. Synthesis do pliku może dodać chwilę opóźnienia; jeśli silnik TTS nie potrafi utworzyć obsługiwanego WAV albo nie można otworzyć wyjścia audio, aplikacja wróci do zwykłego odczytu w skali 0–100% i poinformuje o tym. Rzeczywista głośność zależy od telefonu, silnika TTS, Bluetooth i ustawień systemowych.
- Przechwytywanie dźwięku innych aplikacji wyklucza dźwięk tego programu i rozpoznane silniki TTS. Dźwięk lektora ma dodatkowo ograniczenie przechwytywania. Oryginał nie jest automatycznie wyciszany.
- Zachowano pozostałe funkcje z 1.1 oraz ten sam identyfikator i podpis aktualizacji.

Kompilacja APK oraz 25 kontroli na JVM (13 audio, 12 języków/SRT) przeszły pomyślnie. Testy audio mierzą rzeczywistą zmianę amplitudy, wyciszenie, ograniczenie przesterowania, formaty WAV i błędne dane. Odtwarzania Android TTS / AudioTrack na fizycznym telefonie nie testowano.

## Funkcje wprowadzone w wersji 1.1

- **Czytaj tłumaczenia automatycznie** – odczyt każdego zakończonego, przetłumaczonego fragmentu głosem systemowym Androida. Odczyt jest domyślnie wyłączony, aby dotychczasowe działanie nie zmieniło się bez zgody użytkownika.
- Przyciski **Odczytaj ostatni**, **Zatrzymaj głos**, **Test głosu** oraz **Ustawienia głosu**. Skala tempa 0,60–1,60× i głośność lektora 0–300% (od wersji 1.2). Głos dobierany jest do języka docelowego; używane są tylko głosy lokalne, niewymagające sieci. Jeśli nie ma odpowiedniego głosu, zainstaluj go w ustawieniach syntezy mowy Androida. Napisy nadal działają.
- **Szybkie języki**: EN→PL, PL→EN, DE→PL i UK→PL (ukraiński→polski), rozwijane listy wszystkich języków i przycisk ↔. Wybrana para zostaje zapamiętana. **Zastosuj języki** zmienia bieżącą sesję po przygotowaniu modeli.
- **Pobierz modele obu kierunków ↔** pobiera modele mowy i tłumaczenia dla dwóch stron wybranej pary. Dla języków docelowych bez modelu mowy zamiana nie jest możliwa; wybierz ręcznie inny język mówiony.
- Przełączenie przygotowanej pary w działającej sesji nie wymaga nowej zgody MediaProjection. Podczas zmiany rozpoznawanie na chwilę się wstrzymuje, a historia i czasy SRT pozostają. Może zostać pominięty fragment audio podczas ładowania nowego modelu. Jeśli model nie jest przygotowany, zatrzymaj sesję, pobierz modele i zacznij ponownie.
- Nakładka pokazuje bieżące języki oraz przyciski **↔** (odwracanie kierunku) i **🔊/🔇** (odczyt automatyczny).
- Ochrona przed sprzężeniem: przechwytywanie dźwięku telefonu wyklucza aplikację i wykryte silniki TTS oraz stosuje dodatkowe ograniczenie przechwytywania głosu. Przy mikrofonie rozpoznawanie jest chwilowo wstrzymywane podczas odczytu i przez krótką chwilę po nim; fragment mowy w tym czasie może zostać pominięty. Nie jest to prawdziwy dubbing ani automatyczne wyciszanie oryginału. Zalecane są słuchawki; sposób routingu głosu zależy od telefonu i silnika TTS.
- Aby głos nie narastał z opóźnieniem, kolejka trzyma odtwarzany fragment i jeden najnowszy oczekujący. Starsze oczekujące fragmenty mogą nie zostać przeczytane, ale zachowują się jako napisy.

APK ma ten sam identyfikator aplikacji i podpis debugowy co dostarczona wersja 1.0. Zainstaluj go jako aktualizację bez odinstalowywania poprzedniej wersji, aby zachować modele i dane. Przed aktualizacją możesz zapisać ważne napisy do SRT/TXT.

Wersja 1.1 była sprawdzana w 12 kontrolach językowych; te testy ponowiono w 1.2. Nie testowano syntezy mowy ani przełączania na fizycznym telefonie.

## Instalacja i pierwsze uruchomienie

1. Zainstaluj dostarczony **LiveLingo_Mobile_1.6.apk** na telefonie (Android 10 lub nowszy). Android może poprosić o zezwolenie instalowania z danego źródła, np. z menedżera plików. Jest to kompilacja testowa podpisana kluczem debugowym, nie publikacja w Google Play.
2. Otwórz LiveLingo Mobile. Wybierz źródło „Dźwięk telefonu / innych aplikacji”, język „Angielski” i tłumaczenie „Polski”.
3. Kliknij **Pobierz / sprawdź modele**. Zalecane Wi‑Fi: model rozpoznawania mowy EN ma ok. 40 MB w ZIP, do tego dochodzą modele tłumaczenia ML Kit i pliki po rozpakowaniu. Przy kolejnych uruchomieniach używane są pobrane modele. Pobranie może zająć kilka minut.
4. Gdy pojawi się „Modele gotowe”, kliknij **Rozpocznij**. Zezwól na dostęp do mikrofonu (również potrzebny do Androidowej funkcji przechwytywania dźwięku), powiadomienia i nakładkę. Po włączeniu nakładki w ustawieniach wróć do aplikacji i ponownie kliknij Rozpocznij.
5. Potwierdź systemowy dialog udostępniania ekranu. Jeśli Android proponuje wybór, wybierz cały ekran. LiveLingo uzyskuje zgodę MediaProjection, lecz przechwytuje wyłącznie dźwięk, nie tworzy nagrań ekranu.
6. Otwórz film, transmisję lub grę. Przeciągnij nakładkę za napis LiveLingo lub tekst. Krzyżyk ją ukrywa bez zatrzymywania nasłuchiwania. Aby przywrócić nakładkę, użyj Pokaż okienko w aplikacji lub powiadomieniu. Rozmiar, krycie i oryginał ustawiasz przed rozpoczęciem sesji. Odczyt i przygotowane języki można przełączać w sesji.
7. Zatrzymaj sesję w aplikacji lub z powiadomienia. Zapisy SRT oraz TXT działają przez systemowe okno wyboru pliku. Historia ostatniej sesji jest automatycznie zapisywana lokalnie. Eksport SRT obejmuje czasy względem początku przechwytywania, nie względem początku filmu. Dla synchronizacji uruchom film od 00:00 po starcie nasłuchiwania.

## Funkcje i ograniczenia

- 15 języków rozpoznawania mowy (Vosk), 37 języków docelowych (ML Kit). Wybór źródłowego języka jest ręczny lub automatyczny spośród 2–3 pobranych języków.
- Rozpoznawanie i tłumaczenie działają lokalnie po pobraniu odpowiednich modeli. Internet potrzebny jest do początkowej instalacji modeli; APK nie zawiera ich w środku. Wymaga dostępu do serwera modeli Vosk i usług pobierania modeli ML Kit. Nie wymaga płatnego klucza API.
- Android 10+ (API 29). Aplikacja używa MediaProjection i AudioPlaybackCapture do dźwięku odtwarzanego przez inne aplikacje. Nie wszystkie aplikacje udostępniają swój dźwięk: treści DRM, komunikatory/połączenia oraz aplikacje, które wyłączają capture, mogą być niedostępne. Nie próbujemy obchodzić zabezpieczeń. W razie braku sygnału wybierz mikrofon, jeśli masz zgodę na nagrywanie otoczenia.
- Opóźnienie zależne od długości segmentu (2–8 s), przerw w mowie, jakości dźwięku i szybkości telefonu. Długie wypowiedzi mogą być dzielone. Rozpoznawanie Vosk zwykle nie dostarcza pełnej interpunkcji. Podczas pracy modelu częściowy tekst może być pokazany w oryginalnym języku zanim pojawi się tłumaczenie. To nie jest tłumaczenie idealnie równoczesne.
- Tłumaczenie ML Kit jest zoptymalizowane pod kątem prostych, krótkich tekstów. W trudnych dialogach, slangu i szumie wyniki mogą być niedokładne. Model może przetwarzać języki inne niż angielski poprzez pośredni angielski.
- Gdy tłumaczenie nie nadąża, zachowany jest oryginał. Fragmenty bez tłumaczenia są tak oznaczane w SRT. Po zatrzymaniu aplikacja próbuje dokończyć oczekujące tłumaczenia przez maks. 25 s.
- Pliki modeli mowy mogą zajmować znacznie więcej miejsca po rozpakowaniu. Usunięcie danych aplikacji usuwa modele i historię. Dane nie są celowo wysyłane do serwera tłumaczeń; ML Kit może osobno zbierać dane diagnostyczne zgodnie z polityką Google. Surowe audio nie jest zapisywane.
- Wyłączenie zgody MediaProjection (np. z systemowego panelu przechwytywania) kończy sesję. Nakładka nie jest widoczna na wszystkich ekranach chronionych. W razie ubijania usługi przez system sprawdź ustawienia baterii i pozwól na pracę aplikacji w tle w trakcie używania napisów.
- Ostatnia sesja jest prywatna w pamięci aplikacji i nie jest synchronizowana z chmurą. Upewnij się, że masz uprawnienie do przechwytywania mowy innych osób.

## Rozwój projektu

Otwórz folder projektu w Android Studio (AGP 8.7.3, Gradle 8.9, JDK 17 lub 21, Android SDK 35). W razie potrzeby wybierz lokalizację SDK; plik local.properties powinien zostać utworzony przez Android Studio. Kompilacja: `gradlew.bat assembleDebug` albo `./gradlew assembleDebug`. APK: `app/build/outputs/apk/debug/app-debug.apk`.

### Biblioteki
- Vosk Android 0.3.75, JNA 5.18.1 – https://github.com/alphacep/vosk-api (modele pobierane z https://alphacephei.com/vosk/models)
- Google ML Kit Translation 17.0.3 – https://developers.google.com/ml-kit/language/translation/android
- Android AudioPlaybackCapture – https://developer.android.com/media/platform/av-capture

Projekt nie jest kopią żadnej istniejącej aplikacji. Kompilację i weryfikację podpisu APK należy odróżnić od testu na fizycznym telefonie; model i rzeczywiste przechwytywanie wymagają uruchomienia na urządzeniu.

## Narzędzia napisów (1.7.1 TEST — baza 1.6)
- Otwórz przycisk „Tłumaczenie ekranu i plików napisów” na oryginalnym ekranie.
- OCR: wybierz źródło, cel, region (np. dolne 32% lub własne granice), częstotliwość,
  nakładkę lub PiP. Potwierdź systemowe udostępnianie ekranu. Rozpoznawanie alfabetu
  łacińskiego jest lokalne; pierwsze tłumaczenie może pobrać model ML Kit.
  Zabezpieczony obraz może być niedostępny. Zatrzymaj OCR w aplikacji lub powiadomieniu.
- Plik: wybierz SRT/VTT/ASS/SSA/TXT, języki, przetłumacz, zapisz nową kopię. Czasy,
  ustawienia i tagi zachowane; plik oryginalny nie jest zmieniany. UTF-8/UTF-16,
  awaryjne Windows-1250.
- APK z -PsubtitlePreview ma nowe ID (instalacja obok 1.6), testowy podpis i osobne modele.

## LiveLingo 1.8.0 Torstein OCR — osobna wersja testowa
- Nowy przycisk Torstein OCR na głównym ekranie: otwórz zdjęcie/zrzut, zrób pełne
  zdjęcie w systemowej aplikacji aparatu, otwórz PDF (do 80 MB, do 20 stron naraz),
  odczytaj tekst, edytuj go, przetłumacz, przeczytaj lektorem i zapisz TXT/CSV.
- Ekran OCR nadal ma te same ustawienia regionu, odstępu, nakładki, PiP i lektora.
  Dodano wybór modelu skryptu (łaciński domyślnie, chiński, japoński, koreański,
  dewanagari), eksport rzeczywistej zakończonej sesji SRT/TXT/CSV (maks. 5000
  ostatnich segmentów, w pamięci, bez zapisywania obrazów).
- OCR Android korzysta z lokalnych modeli ML Kit w APK, nie z niedostępnego
  na Androidzie silnika Windows. Nie obsługuje alfabetu cyrylickiego i arabskiego
  w OCR, choć dotychczasowe tłumaczenia tekstu/mowy nadal mają swoją listę języków.
  Pierwsze tłumaczenie wymaga pobrania modeli. Aparat wymaga działającej aplikacji
  systemowej; PDF chronione hasłem mogą nie działać. Odczyt PDF nie zachowuje
  tabel/formatowania. Obrazy i PDF są przetwarzane lokalnie, tymczasowe pliki
  usuwane po pracy; zdjęcie przechwycone przez aparat jest usuwane z cache.
- Kompiluj: gradlew.bat assembleDebug -PtorsteinPreview; wersja testowa ma
  ID pl.livelingo.auto14.torstein i instaluje się obok 1.6 oraz 1.7.1.
  Stare aplikacje i ich zapisane dane zostają nienaruszone; modele w wersji
  testowej mogą wymagać ponownego pobrania.
