"""Optional, CPU-only Argos EN/PL translation. No network except explicit setup."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile

def shared_model_root():
    base=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local"/"share")
    return base/"TorsteinApps"/"TorsteinVisualTranslator"/"local_models"

MIRROR = "https://huggingface.co/TiberiuCristianLeon/Argostranslate/resolve/87d203bb2f327468181aded3cfe89b2c57c5df70/"
ORIGIN = "https://argos-net.com/v1/"
MODELS = {
    ("en", "pl"): ("translate-en_pl-1_9.argosmodel", "85d865369326b6d8220876fbd7bc552fa5ec8b99e81161fab4a26f78187cedbc"),
    ("pl", "en"): ("translate-pl_en-1_9.argosmodel", "07eda9edbd6ae5121df7c1d7bd847030423269b8c5056f1c222495c4a81e1721"),
}
# Named profiles change inference effort, not the model or the user's saved corrections.
PROFILES = {"turbo": (1, 12), "balanced": (2, 8), "accurate": (4, 6), "ultra": (1, 16), "gaming": (2, 10), "smart": (5, 6), "offline": (3, 8)}
MAX_ARCHIVE = 180 * 1024 * 1024
MAX_EXTRACTED = 360 * 1024 * 1024
REQUIRED = {"model/model.bin", "model/config.json"}
TOKENIZERS = {"sentencepiece.model", "bpe.model"}

def check_cancel(cancel):
    if cancel.is_set():
        raise InterruptedError("Anulowano instalację lub tłumaczenie.")

def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def extract_model(archive, dest, pair, expected, cancel):
    """Only trusted, hash-checked package contents needed for native inference."""
    if file_hash(archive) != expected:
        raise ValueError("Suma kontrolna pakietu modelu jest niezgodna.")
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist()) > 1000:
            raise ValueError("Nieprawidłowy pakiet modelu.")
        metadata = [i for i in z.infolist() if i.filename == "metadata.json" or i.filename.endswith("/metadata.json")]
        if len(metadata) != 1 or metadata[0].file_size > 64 * 1024:
            raise ValueError("Brak metadanych modelu.")
        info = json.loads(z.read(metadata[0]))
        if (info.get("from_code"), info.get("to_code")) != pair:
            raise ValueError("Nieprawidłowy kierunek tłumaczenia w pakiecie.")
        prefix = metadata[0].filename[:-len("metadata.json")]
        selected = {}
        total = 0
        for item in z.infolist():
            if item.is_dir() or not item.filename.startswith(prefix):
                continue
            relative = item.filename[len(prefix):]
            if relative not in TOKENIZERS and not relative.startswith("model/"):
                continue
            # Argos inference files are regular files in model/ or the tokenizer.
            path = PurePosixPath(relative)
            if path.is_absolute() or any(not re.fullmatch(r"[a-zA-Z0-9_.-]+", part) or part in (".", "..") for part in path.parts) or path.as_posix() != relative:
                raise ValueError("Niebezpieczna ścieżka w pakiecie modelu.")
            if stat.S_ISLNK(item.external_attr >> 16) or relative in selected:
                raise ValueError("Nieprawidłowy plik modelu.")
            total += item.file_size
            if total > MAX_EXTRACTED:
                raise ValueError("Pakiet modelu jest za duży.")
            selected[relative] = item
        if not REQUIRED.issubset(selected) or not TOKENIZERS.intersection(selected):
            raise ValueError("Pakiet nie ma wymaganych plików modelu.")
        manifest = {}
        for relative, item in selected.items():
            check_cancel(cancel)
            output = dest.joinpath(*PurePosixPath(relative).parts)
            output.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as source, output.open("xb") as target:
                shutil.copyfileobj(source, target, 1024 * 1024)
            manifest[relative] = {"size": output.stat().st_size, "sha256": file_hash(output)}
        (dest / "manifest.json").write_text(json.dumps({"archive": expected, "files": manifest}), encoding="utf-8")

class SentencePieceTokenizer:
    def __init__(self, path):
        from sentencepiece import SentencePieceProcessor
        self.processor = SentencePieceProcessor(model_file=str(path))
    def encode(self, text):
        return self.processor.encode(text, out_type=str)
    def decode(self, tokens):
        return self.processor.decode(tokens).replace("▁", " ")

class BPETokenizer:
    def __init__(self, path, source, target):
        from sacremoses import MosesPunctNormalizer, MosesTokenizer, MosesDetokenizer
        from subword_nmt.apply_bpe import BPE
        self.normalizer = MosesPunctNormalizer(source)
        self.tokenizer = MosesTokenizer(source)
        self.detokenizer = MosesDetokenizer(target)
        with path.open(encoding="utf-8") as file:
            self.bpe = BPE(file)
    def encode(self, text):
        return self.bpe.segment_tokens(self.tokenizer.tokenize(self.normalizer.normalize(text)))
    def decode(self, tokens):
        return self.detokenizer.detokenize(" ".join(tokens).replace("@@ ", "").split(" "))

class LocalModels:
    def __init__(self, root=None):
        self.root = Path(root) if root is not None else shared_model_root()
        self.engines = {}
        self.cuda_failed = False
        self.backend = "CPU"
        self._dll_handles = []
        self.lock = threading.RLock()

    @staticmethod
    def runtime_available():
        try:
            return all(importlib.util.find_spec(name) is not None for name in ("ctranslate2", "sentencepiece", "sacremoses", "subword_nmt"))
        except (ImportError, ValueError):
            return False

    def model_dir(self, pair):
        return self.root / ("-".join(pair) + "-argos-1.9")

    def ready(self, pair, verify=False):
        if pair not in MODELS:
            return False
        path = self.model_dir(pair)
        try:
            data = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
            files = data["files"]
            if data["archive"] != MODELS[pair][1] or not REQUIRED.issubset(files) or not TOKENIZERS.intersection(files):
                return False
            for name, info in files.items():
                rel = PurePosixPath(name)
                if (name not in TOKENIZERS and not name.startswith("model/")) or rel.is_absolute() or any(part in (".", "..") or not re.fullmatch(r"[a-zA-Z0-9_.-]+", part) for part in rel.parts):
                    return False
                f = path.joinpath(*rel.parts)
                if not f.is_file() or f.stat().st_size != info["size"] or f.stat().st_size <= 0:
                    return False
                if verify and file_hash(f) != info["sha256"]:
                    return False
            return True
        except (OSError, ValueError, TypeError, KeyError):
            return False

    def available(self, pair):
        return self.runtime_available() and self.ready(pair)

    def supports(self, source, target):
        if source == "auto" and target in ("pl", "en"):
            source = "en" if target == "pl" else "pl"
        return self.available((source, target))

    @staticmethod
    def install_runtime(cancel, progress):
        check_cancel(cancel)
        progress("Instaluję lokalny silnik tłumaczenia (Python / CPU)…")
        requirements = Path(__file__).with_name("requirements-local.txt")
        args = [sys.executable, "-m", "pip", "--isolated", "install", "--disable-pip-version-check", "--no-input",
                "--index-url", "https://pypi.org/simple", "--only-binary=:all:", "--no-deps", "--require-hashes", "-r", str(requirements)]
        process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            while True:
                check_cancel(cancel)
                try:
                    output, _ = process.communicate(timeout=0.25)
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        if process.returncode:
            raise RuntimeError("Instalacja lokalnego silnika nie powiodła się. " + output.decode("utf-8", "replace")[-1200:])
        importlib.invalidate_caches()

    def download(self, pair, file, cancel, progress):
        name, expected = MODELS[pair]
        errors = []
        for url in (MIRROR + name, ORIGIN + name):
            check_cancel(cancel)
            digest = hashlib.sha256()
            count = 0
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "LiveLingo/1.3"})
                with urllib.request.urlopen(request, timeout=30) as response, file.open("wb") as target:
                    length = int(response.headers.get("Content-Length", "0") or "0")
                    if length > MAX_ARCHIVE:
                        raise ValueError("Pakiet modelu jest za duży.")
                    while True:
                        check_cancel(cancel)
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        count += len(chunk)
                        if count > MAX_ARCHIVE:
                            raise ValueError("Pakiet modelu jest za duży.")
                        digest.update(chunk)
                        target.write(chunk)
                        progress(f"Pobieram model {pair[0].upper()} → {pair[1].upper()}: {count // (1024*1024)} MB" + (f" / {length // (1024*1024)} MB" if length else ""))
                if digest.hexdigest() != expected:
                    raise ValueError("Suma SHA-256 modelu nie zgadza się.")
                return
            except InterruptedError:
                raise
            except (OSError, ValueError) as error:
                errors.append(str(error))
        raise RuntimeError(f"Nie udało się pobrać modelu {pair[0]} → {pair[1]}. " + " / ".join(errors))

    def install(self, cancel, progress=lambda message: None):
        """Install only on explicit user action; translations never call this method."""
        if not self.runtime_available():
            self.install_runtime(cancel, progress)
        # Import now so a wrong/missing native runtime cannot be reported as installed.
        import ctranslate2
        import sentencepiece
        import sacremoses
        import subword_nmt.apply_bpe
        self.root.mkdir(parents=True, exist_ok=True)
        for pair in MODELS:
            check_cancel(cancel)
            if not self.ready(pair, verify=True):
                with tempfile.TemporaryDirectory(prefix="setup-", dir=self.root) as tmp:
                    stage = Path(tmp)
                    archive = stage / "package.argosmodel"
                    self.download(pair, archive, cancel, progress)
                    progress(f"Sprawdzam model {pair[0].upper()} → {pair[1].upper()}…")
                    extracted = stage / "model_files"
                    extracted.mkdir()
                    extract_model(archive, extracted, pair, MODELS[pair][1], cancel)
                    check_cancel(cancel)
                    dest = self.model_dir(pair)
                    with self.lock:
                        for key in list(self.engines):
                            if key[0] == pair:self.engines.pop(key, None)
                        if dest.exists():
                            shutil.rmtree(dest)
                        extracted.rename(dest)
            progress(f"Testuję lokalny model {pair[0].upper()} → {pair[1].upper()}…")
            probe = "Good morning." if pair[0] == "en" else "Dzień dobry."
            result = self.translate(*pair, probe, cancel)
            if not result or result.casefold() == probe.casefold():
                raise RuntimeError("Model nie przeszedł testu tłumaczenia.")

    def _cuda_paths(self):
        # NVIDIA's installed CUDA 12 toolkit; no system PATH changes and no downloads.
        if sys.platform != "win32" or self._dll_handles:
            return
        roots = [os.environ.get("CUDA_PATH", "")]
        roots.extend(value for key,value in os.environ.items() if key.startswith("CUDA_PATH_V12_"))
        for base in dict.fromkeys(roots):
            if base:
                path = Path(base) / "bin"
                if path.is_dir():
                    try:self._dll_handles.append(os.add_dll_directory(str(path)))
                    except OSError:pass

    def _engine(self, pair, device="cpu"):
        key = (pair, device)
        if key not in self.engines:
            if not self.ready(pair, verify=True):
                raise RuntimeError("Model offline jest niedostępny lub uszkodzony. Zainstaluj go ponownie.")
            import ctranslate2
            path = self.model_dir(pair)
            if device == "cuda":
                self._cuda_paths()
                if ctranslate2.get_cuda_device_count() < 1:
                    raise RuntimeError("Brak dostępnej karty CUDA.")
            supported = ctranslate2.get_supported_compute_types(device)
            if device == "cpu":
                compute = "int8" if "int8" in supported else "float32"
            else:
                compute = next((v for v in ("int8_float16","float16","int8_float32","float32") if v in supported), "default")
            options = {"device":device,"intra_threads":min(4,os.cpu_count() or 2),"inter_threads":1}
            engine = ctranslate2.Translator(str(path / "model"), compute_type=compute, **options)
            if (path / "sentencepiece.model").is_file():
                tokenizer = SentencePieceTokenizer(path / "sentencepiece.model")
            else:
                tokenizer = BPETokenizer(path / "bpe.model", *pair)
            self.engines[key] = (engine, tokenizer)
        return self.engines[key]

    def _device(self, requested):
        return "cuda" if requested in ("auto","gpu") and not self.cuda_failed else "cpu"

    def _disable_cuda(self):
        self.cuda_failed = True
        self.backend = "CPU • CUDA niedostępna"
        for key in list(self.engines):
            if key[1] == "cuda":self.engines.pop(key, None)

    def warm(self, source, target, cancel, device="cpu"):
        if source == "auto":source = "en" if target=="pl" else "pl"
        pair=(source,target)
        if pair not in MODELS:return
        with self.lock:
            check_cancel(cancel)
            selected=self._device(device)
            try:self._engine(pair,selected)
            except Exception:
                if selected != "cuda":raise
                self._disable_cuda()
                self._engine(pair,"cpu")

    @staticmethod
    def _source(source,target,text,detector=None):
        if source == "auto" and target in ("en","pl"):
            if detector:
                actual=detector(text)
                if actual in ("en","pl"):return actual
            from offline_language import language_evidence
            polish,english=language_evidence(text)
            if (target=="pl" and polish>english) or (target=="en" and english>polish):return target
            return "en" if target=="pl" else "pl"
        return source

    @staticmethod
    def _parts(text):
        remaining=text.strip()
        while remaining:
            end=min(len(remaining),400)
            if end<len(remaining):
                cut=remaining.rfind(" ",0,end)
                if cut>40:end=cut
            yield remaining[:end]
            remaining=remaining[end:].lstrip()

    def _infer(self, pair, entries, cancel, profile, device):
        engine,tokenizer=self._engine(pair,device)
        beam,batch_size=PROFILES[profile]
        jobs=[]
        for index,text in entries:
            check_cancel(cancel)
            for part in self._parts(text):
                tokens=tokenizer.encode(part)
                for start in range(0,len(tokens),160):
                    jobs.append((index,tokens[start:start+160]))
        outputs={i:[] for i,_ in entries}
        for start in range(0,len(jobs),batch_size):
            check_cancel(cancel)
            chunk=jobs[start:start+batch_size]
            results=engine.translate_batch([tokens for _,tokens in chunk],beam_size=beam,replace_unknowns=True,
                                           max_input_length=180,max_decoding_length=320,max_batch_size=batch_size)
            if len(results)!=len(chunk):raise RuntimeError("Niekompletna odpowiedź modelu.")
            for (index,_),result in zip(chunk,results):
                outputs[index].append(tokenizer.decode(result.hypotheses[0]))
        self.backend = ("GPU • CUDA" if device=="cuda" else "CPU • lokalnie") + (" • tryb awaryjny" if self.cuda_failed and device=="cpu" else "")
        return {i:" ".join(parts).strip() for i,parts in outputs.items()}

    def translate_many(self, source, target, texts, cancel, *, profile="balanced", device="cpu", language_detector=None):
        """Execute small batches on CPU/GPU, never access the network."""
        check_cancel(cancel)
        if profile not in PROFILES:raise ValueError("Nieznany profil.")
        texts=list(texts)
        results=[""]*len(texts);groups={}
        for i,text in enumerate(texts):
            actual=self._source(source,target,text,language_detector)
            if actual==target or not any(c.isalpha() for c in text):
                results[i]=text;continue
            pair=(actual,target)
            if pair not in MODELS:raise RuntimeError("Lokalny model obsługuje wyłącznie angielski i polski.")
            groups.setdefault(pair,[]).append((i,text))
        with self.lock:
            check_cancel(cancel)
            for pair,entries in groups.items():
                selected=self._device(device)
                try:translated=self._infer(pair,entries,cancel,profile,selected)
                except InterruptedError:raise
                except Exception:
                    if selected!="cuda":raise
                    # CUDA libraries may be absent, or a game may use all GPU memory.
                    self._disable_cuda()
                    translated=self._infer(pair,entries,cancel,profile,"cpu")
                for i,text in translated.items():results[i]=text
        check_cancel(cancel)
        return results

    def translate(self, source, target, text, cancel, *, profile="balanced", device="cpu", language_detector=None):
        return self.translate_many(source,target,[text],cancel,profile=profile,device=device,language_detector=language_detector)[0]
