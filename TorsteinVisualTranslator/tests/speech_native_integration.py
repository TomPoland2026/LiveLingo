"""Use native Windows SAPI voices to generate WAV in memory (no audio device needed)."""
import pathlib
import sys
import threading
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from native_ocr import NativeEngine
with NativeEngine("auto",threading.Event(),timeout=30,script="SpeechBridge.ps1") as engine:
    assert engine._request({"action":"ping"})["ok"]
    voices=engine._request({"action":"voices"})["voices"]
    print("Desktop speech voices:",voices)
    assert any(v.startswith("en") for v in voices),"Windows English desktop voice required for test"
    for language,text in [("en","Hello world."),("pl","Dzień dobry.")]:
        if not any(v.startswith(language) for v in voices):
            print("SKIP synthesis (voice not installed):",language);continue
        result=engine._request({"action":"probe","language":language,"text":text})
        assert result["bytes"]>44,result
        print("REAL OFFLINE SPEECH WAV:",language,result["bytes"])
    try:engine._request({"action":"probe","language":"zz","text":"Hello"})
    except RuntimeError as error:assert "Brak glosu" in str(error),str(error)
    else:raise AssertionError("Should reject missing language")
    assert engine._request({"action":"stop"})["ok"]
