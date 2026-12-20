TORSTEIN OCR 1.0 • Windows 10/11 x64 (wersja testowa)
=====================================================
Autor projektu: Torstein / TomPoland2026

START
1. Wypakuj CAŁY ZIP do zwykłego folderu. Kliknij START.bat.
2. Nie trzeba instalować Tesseracta, Pythona ani .NET osobno.
   Program wykorzystuje Windows PowerShell 5.1, WinForms oraz Windows.Media.Ocr.
   Nie zmienia zasad wykonywania skryptów w systemie: parametr uruchomienia dotyczy
   tylko tego procesu. Uruchom zwykłym użytkownikiem, NIE jako administrator.
3. Wybierz dostępny język OCR. Lista obejmuje pakiety zainstalowane w Windows.
   „Domyślny język Windows” oznacza wybór z profilu, NIE automatyczne rozpoznanie.
   Aby dodać np. polski i angielski: Dodaj język Windows → Język i region →
   dodaj język/podstawowe typowanie lub dostępny składnik OCR, a następnie
   uruchom Torstein OCR ponownie. Pakiety Windows mogą wymagać Internetu.

FUNKCJE
• Obraz: otwórz PNG, JPG, BMP, TIFF; tekst możesz zmienić ręcznie.
• Schowek: zrób zrzut Win+Shift+S i kliknij Schowek.
• Ekran: Zaznacz ekran → zaznacz prostokąt → Skanuj obszar lub Na żywo.
  Nakładka zawsze na wierzchu wyświetla rozpoznany albo przetłumaczony tekst.
  Przesuń nakładkę poza zaznaczenie. Ustaw odstęp 1–10 sekund. Zamknięcie
  nakładki zatrzymuje sesję; stop nie wymusza przerwania rozpoczętego wywołania.
• PDF: ustal pierwszą stronę i liczbę stron (1–100), potem otwórz PDF.
  Strony są renderowane jako obrazy i odczytywane — działa z czytelnymi skanami;
  nie zachowuje tabel, formatowania dokumentu ani warstw tekstowych. Hasłowane
  lub uszkodzone pliki mogą się nie otworzyć. Długie dokumenty przetwarzaj partiami.
• Kamera: jawnie wykonuje pojedyncze zdjęcie domyślną kamerą przez Windows
  MediaCapture (bez dźwięku); jeśli sterownik/uprawnienia nie pozwalają, użyj
  Aparat Windows i otwórz wykonane zdjęcie. Nie ma podglądu kamery na żywo.
• Tłumaczenie: ręczny przycisk lub automatycznie po skanowaniu, 21 języków.
  Pierwsze użycie pyta o zgodę; do publicznej usługi Google Translate trafia
  wyłącznie tekst. To usługa internetowa bez płatnego klucza API, niewspierany
  publiczny endpoint może zmienić zasady lub odmówić tłumaczenia.
  Rozpoznawanie, eksport i lokalny lektor działają bez Internetu.
• Lektor: systemowe głosy SAPI, jeśli dla języka nie ma głosu, używa domyślnego.
• TXT: bieżące tłumaczenie (gdy jest), w przeciwnym razie tekst oryginalny.
• CSV: historia bieżącego obrazu/PDF lub sesji na żywo, tekst i tłumaczenie.
• SRT: wyłącznie prawdziwa sesja ekranu na żywo, czas od rozpoczęcia sesji.
  Zatrzymaj sesję przed zapisaniem. Dla statycznego obrazu nie wymyśla czasów.

UŻYCIE W INNYM PROGRAMIE (np. przyszły moduł LiveLingo)
OCR.bat -Path "zdjecie.png" -Language en-US -Output "odczyt.txt"
OCR.bat -Path "dokument.pdf" -Language pl-PL -FirstPage 2 -MaxPages 3
OCR.bat -Path "zdjecie.png" -Language en-US -Target pl
W trzecim przykładzie tekst jest wysyłany do usługi tłumaczeniowej.

Ważne
• Używa istniejącego silnika Windows OCR, nie własnych wytrenowanych wag.
• Modele OCR i głosy zależą od instalacji Windows. Polska/angielska lista
  może wymagać doinstalowania składników języka przez Ustawienia.
• Zrzut nie odczyta ochronnych ekranów DRM, bezpiecznego pulpitu ani niektórych
  pełnoekranowych gier. OCR najlepiej działa na wyraźnym drukowanym tekście.
  Tekst odręczny, małe/pikselowane napisy i złożone układy mogą dawać błędy.
• Przechwytywanie działa wyłącznie na żądanie użytkownika. Tymczasowe PNG
  skanów ekranu/schowka są usuwane po zakończeniu operacji. Po awaryjnym
  zamknięciu procesu mogą pozostać pliki TorsteinOCR-*.png w %TEMP%.
• Program jest niezależny od LiveLingo i nie modyfikuje jego plików ani ustawień.
• Kod źródłowy w plikach PS1/PSM1. Windows PowerShell 5.1 zainstalowany w Windows.
• Windows Defender/SmartScreen może ostrzec o nierozpoznanym skrypcie; sprawdź
  kod/pochodzenie. Nie wyłączaj zabezpieczeń.
• Testy: tests\Smoke.ps1 (wykonywane na Windows; bez kamery i realnego pulpitu).
