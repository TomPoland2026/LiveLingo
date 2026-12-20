# LiveLingo — narzędzia napisów (TEST)

Wariant na bazie stabilnego 1.6 Android / 1.0 Windows, z niezależnym OCR wybranego obszaru i tłumaczeniem plików SRT/VTT/ASS/SSA/TXT. Główna gałąź i stabilne wydanie pozostają bez zmian. [Pobierz wydanie próbne](https://github.com/TomPoland2026/LiveLingo/releases/tag/v1.7.1-subtitles-preview).

Android: osobne ID APK, modele ML Kit i zgoda przechwytywania; OCR alfabetu łacińskiego. Windows: lokalny Tesseract + opcjonalne Pillow z SETUP_OCR.bat; dotychczasowe tłumaczenie online. Ochrona przechwytywania może blokować obraz. Szczegóły: [Android](android/README_PL.md), [Windows](windows/PRZECZYTAJ_PL.txt).

# LiveLingo

> **Wersja stabilna (zalecana): Android 1.6 / Windows 1.0.** [Pobierz sprawdzone wydanie](https://github.com/TomPoland2026/LiveLingo/releases/tag/v1.6-android).
>
> Odświeżony interfejs (Android 1.7 / Windows 1.1) pozostaje [wydaniem do testów](https://github.com/TomPoland2026/LiveLingo/releases/tag/v1.7-android), ponieważ użytkownik zgłosił problemy. Kod jest w gałęzi [experimental-ui](https://github.com/TomPoland2026/LiveLingo/tree/experimental-ui).


**Tłumacz mowy na żywo z napisami i lektorem — Android i Windows.**

[English documentation](README.en.md) · [Android — instrukcja](android/README_PL.md) · [Windows — instrukcja](windows/PRZECZYTAJ_PL.txt)

## Pobierz

| Platforma | Wersja | Pakiet |
| --- | --- | --- |
| Android 10+ (API 29) | 1.6 | [Pobierz APK 1.6](https://github.com/TomPoland2026/LiveLingo/releases/download/v1.6-android/LiveLingo_Mobile_1.6.apk) · [Kod ZIP](downloads/LiveLingo_Mobile_1.6_Android_Studio.zip) |
| Windows 10/11 x64 | 1.0 | [LiveLingo_Windows_1.0.zip](downloads/LiveLingo_Windows_1.0.zip) |

Windows: wypakuj ZIP i uruchom `START.bat`. Launcher może poprosić o zgodę na instalację Python 3.12 i zależności. Android: pobierz gotowy APK bezpośrednio z [Releases](https://github.com/TomPoland2026/LiveLingo/releases/tag/v1.6-android). Dostępna jest również [instrukcja awaryjnego odtworzenia APK](downloads/ANDROID_APK.md). Do własnej kompilacji otwórz folder `android/` w Android Studio z JDK 17 i SDK 35 albo uruchom `gradlew.bat assembleDebug`. Samodzielnie podpisane APK mogą nie aktualizować poprzednich instalacji.

## Funkcje

- Tłumaczenie zakończonych fraz mowy, np. EN → PL, PL → EN, ES ↔ PL.
- Automatyczne wykrywanie języka; tryb rozmowy dwukierunkowej.
- Odczytywanie tylko tłumaczenia lub obu wersji, regulacja tempa i głośności lektora.
- Napisy w pływającym okienku, opcjonalny oryginał, historia i eksport SRT/TXT.
- Android: mikrofon lub dźwięk aplikacji zgodnie z ograniczeniami MediaProjection, nakładka lub Picture-in-Picture. 15 języków rozpoznawania mowy, więcej języków tłumaczeń (zależnie od dostępności modeli).
- Windows: mikrofon lub WASAPI loopback, okno zawsze na wierzchu, 21 języków, lokalny Faster-Whisper.

## Jak rozpocząć?

1. Wybierz parę języków i tryb automatyczny lub ręczny.
2. Pobierz wymagane modele mowy i, na Androidzie, modele tłumaczenia ML Kit. Użyj Wi-Fi.
3. Wybierz źródło dźwięku: mikrofon albo dźwięk urządzenia.
4. Kliknij Rozpocznij. Na Androidzie zezwól na potrzebne uprawnienia, w tym mikrofon, powiadomienia i nakładkę; przy dźwięku innych aplikacji potwierdź dialog udostępniania.
5. Włącz napisy i opcjonalnie lektora. Na Androidzie w trybie rozmowy wybierz „Czytaj tylko tłumaczenie”; wypowiedź po polsku może być odczytana tylko po hiszpańsku, a hiszpańska tylko po polsku.
6. Zapisz napisy jako SRT lub tekst.

## Technologia i prywatność

Android: Java 17, Vosk, ML Kit Translate, Android TTS (lokalne modele po pobraniu). Windows: Python/Tkinter, Faster-Whisper (rozpoznawanie lokalne), SAPI i publiczne usługi tłumaczenia (wysyłany jest rozpoznany tekst, nie audio). Aplikacje nie zapisują ciągłego nagrania audio. Modele/głosy trzeba przygotować przed użyciem; szczegóły w instrukcjach dla poszczególnych platform.

## Ograniczenia

To tłumaczenie fraz, nie natychmiastowy dubbing słowo po słowie. Automatyczna detekcja może mylić się przy krótkich wypowiedziach, hałasie i muzyce. Przechwytywanie dźwięku oraz nakładka zależą od uprawnień, ustawień systemu, ochrony treści i producenta telefonu; PiP jest alternatywą, jeśli nakładka jest niedostępna. Lektor może wstrzymywać nasłuch, aby zapobiec sprzężeniu. Windows wymaga internetu do tłumaczenia. Android 1.6 to kompilacja testowa podpisana kluczem debugowym, nie publikacja Google Play. Testy automatyczne i kompilacja zostały sprawdzone w pierwotnym środowisku, nie pełny tor audio na fizycznym sprzęcie.

## Struktura

- `android/` — kod Java, projekt Android Studio, testy i instrukcje.
- `windows/` — kod Python, launcher i testy.
- `downloads/` — dostępne pakiety i sumy SHA-256.

Projekt: [TomPoland2026](https://github.com/TomPoland2026). Błędy i pomysły: [Issues](https://github.com/TomPoland2026/LiveLingo/issues). Nie dodawaj prywatnych nagrań, transkrypcji ani kluczy API do zgłoszeń. Kod udostępniony publicznie; licencja kodu własnego nie została jeszcze wybrana. Zależności, modele i usługi zewnętrzne mają własne warunki użytkowania.
