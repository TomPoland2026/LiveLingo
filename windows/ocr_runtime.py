"""Self-contained OCR setup; only used on demand by the subtitle tools.

Libraries are installed into the existing app venv, without dependencies or
system-wide changes; official models are cached after integrity verification.
"""
from __future__ import annotations

import hashlib
import importlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import threading
import urllib.request

MODEL_COMMIT = "65727574dfcd264acbb0c3e07860e4e9e9b22185"
MODELS = {
  "ara": [
    1432056,
    "c8d129c67821c1592cac46836686b057ecc203dc"
  ],
  "ces": [
    3795684,
    "dd6fc79a62f9fcd1c7c6da06b31bb4fdb10dc173"
  ],
  "chi_sim": [
    2469156,
    "388bac276d033d06e5ed5ba7a7ad14ae58f97dab"
  ],
  "dan": [
    2580059,
    "85501b582937493f9ae6a64ccd0a6bb0a2ea33d5"
  ],
  "deu": [
    1525436,
    "97ed7b2b60f2771c07040660ef0f6daf596dc7bf"
  ],
  "eng": [
    4113088,
    "bbef4675053b5b468cdb477053e28b1c698ba08e"
  ],
  "fin": [
    7865732,
    "73f92402f1891b9066e0e145f245145a2402105c"
  ],
  "fra": [
    1130365,
    "d9e2b2160be0d1ca3b8f1bf2730fae476ef3b4a6"
  ],
  "ita": [
    2701314,
    "edbffbe0e51892b240630b5eeabededa7e7c9c4f"
  ],
  "jpn": [
    2471260,
    "c4178f89991bde90b7fdc647e3e1901868423bd0"
  ],
  "kor": [
    1677415,
    "60986d44497689f3abace0b148199476d93292e1"
  ],
  "nld": [
    6050296,
    "53ce95a9c2488a9a0228939944a184157373d0ae"
  ],
  "nor": [
    3610079,
    "9209df2c9904c127437c07e16c287cdefd024e7c"
  ],
  "pol": [
    4765518,
    "2382f568f0ce0c4c0a7f4380a291255514e5e97f"
  ],
  "por": [
    1982756,
    "e9f373e95c66b4bf557c263721ef31f78e5bc301"
  ],
  "rus": [
    3861738,
    "b146cb2263acbc6383f8e92ea0ce759537687bb8"
  ],
  "slk": [
    4427661,
    "ca99e3e82f69a0e16b48cdfec3c4e706758269f2"
  ],
  "spa": [
    2294433,
    "72e901f13ca52cfe34cf239a368b9ed3c0ddaf26"
  ],
  "swe": [
    4167034,
    "684e1fa66e4a55b983febf5f9ed04f26ad946e59"
  ],
  "tur": [
    4550554,
    "1f0b331ef29f50ceb7c44da58e38c7ec42314d0a"
  ],
  "ukr": [
    3825102,
    "d02cf90b2911a3da66dac6ae380bcefb18dd7663"
  ]
}
# CPython 3.12 Windows x64 wheel hashes from PyPI.
PACKAGES = {
    "PIL.Image": "Pillow==13.0.0 --hash=sha256:ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b",
    "tesserocr": "tesserocr==2.12.0 --hash=sha256:e23b800d6030cf9d208dc01c59ace50a89c7a5e06ad2dc9c1634ed18ff1932ec",
}


def model_dir():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local"/"share") / "TorsteinApps" / "LiveLingo" / "ocr" / "tessdata"


def model_path(language, data=None):
    if language not in MODELS:
        raise ValueError("Nieobsługiwany model OCR: " + str(language))
    return Path(data if data is not None else model_dir()) / (language + ".traineddata")


def _hash(size):
    return hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)


def valid_model(language, data=None):
    path = model_path(language, data)
    size, digest = MODELS[language]
    try:
        if path.stat().st_size != size:
            return False
        h = _hash(size)
        with path.open("rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest() == digest
    except OSError:
        return False


def _check_cancel(cancel):
    if cancel.is_set():
        raise InterruptedError("Anulowano konfigurację OCR.")


def download_model(language, cancel, report, data=None):
    path = model_path(language, data)
    _check_cancel(cancel)
    if valid_model(language, data):
        return path
    size, digest = MODELS[language]
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/{MODEL_COMMIT}/{language}.traineddata"
    tmp = None
    h = _hash(size)
    count = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "LiveLingo/1.1.1"})
        report(f"Pobieranie modelu OCR {language} ({size/1e6:.1f} MB)…")
        with urllib.request.urlopen(request, timeout=20) as response:
            with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as f:
                tmp = Path(f.name)
                while chunk := response.read(65536):
                    _check_cancel(cancel)
                    count += len(chunk)
                    if count > size:
                        raise ValueError("Nieprawidłowy rozmiar modelu OCR.")
                    h.update(chunk)
                    f.write(chunk)
        _check_cancel(cancel)
        if count != size or h.hexdigest() != digest:
            raise ValueError("Model OCR jest niekompletny lub ma nieprawidłową sumę kontrolną.")
        os.replace(tmp, path)
        return path
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def missing_packages():
    missing = []
    for module, requirement in PACKAGES.items():
        try:
            importlib.import_module(module)
        except (ImportError, OSError):
            missing.append(requirement)
    return missing


def capture_missing():
    try:importlib.import_module("PIL.Image")
    except (ImportError,OSError):return [PACKAGES["PIL.Image"]]
    return []


def ensure_capture(cancel,report):
    _check_cancel(cancel)
    install_packages(capture_missing(),cancel,report)
    if capture_missing():raise RuntimeError("Pillow nie jest dostępny. Uruchom LiveLingo ponownie.")
    report("Przechwytywanie gotowe.")


def ready(language, data=None):
    return not missing_packages() and valid_model(language, data)


def install_packages(requirements, cancel, report):
    if not requirements:
        return
    _check_cancel(cancel)
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("Automatyczna instalacja OCR wymaga Windows x64 i Pythona 3.12. Uruchom START.bat.")
    report("Instalowanie lokalnych bibliotek OCR (pierwsze użycie, ok. 30 MB)…")
    with tempfile.TemporaryDirectory(prefix="livel-ocr-") as directory:
        req = Path(directory) / "requirements-ocr.txt"
        req.write_text("\n".join(requirements)+"\n", encoding="utf-8")
        args = [sys.executable, "-m", "pip", "--isolated", "install", "--disable-pip-version-check",
                "--no-input", "--index-url", "https://pypi.org/simple", "--timeout", "20",
                "--retries", "2", "--only-binary=:all:", "--no-deps", "--force-reinstall",
                "--require-hashes", "-r", str(req)]
        log = Path(directory) / "pip.log"
        # Finish pip transaction rather than killing it midway and damaging the venv.
        with log.open("wb") as out:
            result = subprocess.run(args, stdout=out, stderr=subprocess.STDOUT,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                    timeout=600)
        if result.returncode:
            detail = log.read_text(encoding="utf-8", errors="replace")[-1200:]
            raise RuntimeError("Nie udało się zainstalować OCR. Sprawdź Internet i ponów próbę.\n"+detail)
    importlib.invalidate_caches()
    _check_cancel(cancel)


def ensure(language, cancel, report, data=None):
    model_path(language, data)
    _check_cancel(cancel)
    install_packages(missing_packages(), cancel, report)
    if missing_packages():
        raise RuntimeError("Biblioteki OCR nie są dostępne. Spróbuj ponownie uruchomić LiveLingo.")
    download_model(language, cancel, report, data)
    report("OCR gotowy.")


class OcrEngine:
    def __init__(self, language, data=None):
        self.language = language
        if not valid_model(language, data):
            raise RuntimeError("Brak poprawnego modelu OCR.")
        self.data = model_path(language, data).parent
        self.api = None

    def __enter__(self):
        import tesserocr
        self.api = tesserocr.PyTessBaseAPI(path=str(self.data), lang=self.language,
                    psm=tesserocr.PSM.SINGLE_BLOCK, oem=tesserocr.OEM.LSTM_ONLY)
        return self

    def recognize(self, image):
        self.api.SetImage(image)
        try:
            return self.api.GetUTF8Text()
        finally:
            self.api.Clear()

    def __exit__(self, *exc):
        if self.api is not None:
            self.api.End()
            self.api = None


if __name__ == "__main__":
    if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(errors="replace")
    try:
        ensure(sys.argv[1] if len(sys.argv)>1 else "eng", threading.Event(), print)
    except Exception as exc:
        print(str(exc))
        sys.exit(1)

