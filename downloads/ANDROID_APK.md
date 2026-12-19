# LiveLingo Mobile 1.6 — pobieranie APK

**[Pobierz gotowy APK bezpośrednio z GitHub Releases](https://github.com/TomPoland2026/LiveLingo/releases/download/v1.6-android/LiveLingo_Mobile_1.6.apk).** Poniższe czynności są jedynie awaryjną alternatywą.

Oryginalny podpisany plik APK ma 39 331 993 bajty (ok. 39,3 MB). Jest przechowywany w 4 częściach z powodu limitu przesyłania. Złożenie przywraca dokładnie te same bajty i podpis.

## Automatycznie na komputerze

Pobierz [download_apk.py](download_apk.py) (Download raw file), zapisz w wybranym folderze i uruchom polecenie `python download_apk.py` (Python 3). Skrypt pobierze 4 części, połączy je i sprawdzi SHA-256; zapisze gotowe `LiveLingo_Mobile_1.6.apk` obok siebie. Nie instaluje aplikacji. Przenieś ten plik na telefon.

## Ręcznie

Pobierz wszystkie 4 części do jednego katalogu: [00](apk-parts/LiveLingo_Mobile_1.6.apk.part00), [01](apk-parts/LiveLingo_Mobile_1.6.apk.part01), [02](apk-parts/LiveLingo_Mobile_1.6.apk.part02), [03](apk-parts/LiveLingo_Mobile_1.6.apk.part03).

Windows (Wiersz polecenia, nie PowerShell):

```bat
copy /b LiveLingo_Mobile_1.6.apk.part00+LiveLingo_Mobile_1.6.apk.part01+LiveLingo_Mobile_1.6.apk.part02+LiveLingo_Mobile_1.6.apk.part03 LiveLingo_Mobile_1.6.apk
certutil -hashfile LiveLingo_Mobile_1.6.apk SHA256
```

Linux/macOS:

```sh
cat LiveLingo_Mobile_1.6.apk.part{00,01,02,03} > LiveLingo_Mobile_1.6.apk
shasum -a 256 LiveLingo_Mobile_1.6.apk
```

Oczekiwana suma SHA-256: `c0f9c0ab1ebbc9a526b2a42a6c3a0af9012c4871e793dd9cf4f11d3402da7154`. Nie instaluj, jeśli suma się różni. Zgodność potwierdza odzyskanie dokładnie oryginalnego APK, nie stanowi gwarancji bezpieczeństwa ani kompatybilności. To testowy APK podpisany kluczem debugowym, Android 10+.
