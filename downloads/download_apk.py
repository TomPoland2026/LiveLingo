"""Reassemble the original LiveLingo Android APK; no install or extra dependencies."""
from pathlib import Path
from urllib.request import urlopen
import hashlib
import tempfile
import os

ROOT = Path(__file__).resolve().parent
NAME = "LiveLingo_Mobile_1.6.apk"
EXPECTED_SIZE = 39331993
EXPECTED_SHA256 = "c0f9c0ab1ebbc9a526b2a42a6c3a0af9012c4871e793dd9cf4f11d3402da7154"
BASE = "https://raw.githubusercontent.com/TomPoland2026/LiveLingo/main/downloads/apk-parts/"


def main():
    dst = ROOT / NAME
    if dst.exists():
        if dst.stat().st_size == EXPECTED_SIZE and hashlib.sha256(dst.read_bytes()).hexdigest() == EXPECTED_SHA256:
            print("APK already exists and SHA-256 matches:", dst)
            return
        raise SystemExit("Existing file does not match; rename it before downloading.")
    digest = hashlib.sha256()
    count = 0
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=ROOT, prefix=NAME + ".", suffix=".tmp", delete=False) as out:
            temp = Path(out.name)
            for i in range(4):
                url = BASE + NAME + f".part{i:02d}"
                expected_part = min(10_000_000, EXPECTED_SIZE - count)
                n = 0
                print(f"Downloading part {i+1}/4...", flush=True)
                with urlopen(url, timeout=90) as response:
                    while True:
                        block = response.read(65536)
                        if not block:
                            break
                        n += len(block)
                        if n > expected_part:
                            raise ValueError("Part exceeds expected size")
                        out.write(block)
                        digest.update(block)
                        count += len(block)
                if n != expected_part:
                    raise ValueError("Incomplete part")
        if count != EXPECTED_SIZE or digest.hexdigest() != EXPECTED_SHA256:
            raise ValueError("SHA-256 or length mismatch; APK was not saved.")
        if dst.exists():
            raise FileExistsError(dst)
        os.replace(temp, dst)
        print("Verified APK:", dst)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()


if __name__ == "__main__":
    main()
