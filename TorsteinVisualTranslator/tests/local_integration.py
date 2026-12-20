"""Install real pinned model files, then deny network and infer never-seen texts."""
import pathlib
import sys
import tempfile
import threading
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from local_models import LocalModels
from ocr_dictionary import OCRDictionary
from smart_tools import detect_language
from visual_core import Translator, Line
from translation_memory import TranslationMemory
from fast_translate import LiveTranslations
import time

def main():
    with tempfile.TemporaryDirectory(prefix="torstein-real-models-") as root:
        cancel=threading.Event()
        models=LocalModels(pathlib.Path(root)/"models")
        models.install(cancel,lambda m:print(m,flush=True))
        assert models.available(("en","pl")) and models.available(("pl","en"))
        # Reopen the model store to verify persistence; make all online requests fail.
        models=LocalModels(pathlib.Path(root)/"models")
        memory=TranslationMemory(pathlib.Path(root)/"memory.sqlite")
        try:
            with patch("urllib.request.urlopen",side_effect=AssertionError("Unexpected network access in offline translation")):
                for source,target,text,expected in [
                    ("en","pl","Good morning.","dzień dobry"),
                    ("pl","en","Dzień dobry.","good"),
                    ("en","pl","Open the door.","drzwi"),
                    ("pl","en","Otwórz drzwi.","door"),
                ]:
                    t=Translator(source,target,offline=True,memory=memory,
                                 local_request=lambda key,token:models.translate(source,target,key,token))
                    value=t.translate(text,cancel)
                    print(f"LOCAL {source}->{target}: {text} -> {value}",flush=True)
                    assert expected in value.casefold(),(text,value)
                    assert memory.lookup_many(source,target,[text])[text]==value
                    assert t.translate(text,cancel)==value
                # Correct actual OCR-like mistakes before running both local model directions.
                dictionary=OCRDictionary(custom_path=pathlib.Path(root)/"dictionary.json")
                for source,target,raw,expected,corrected in [
                    ("en","pl","0pen the cloor.","drzwi","Open the door."),
                    ("pl","en","Otworz drzwi.","door","Otwórz drzwi."),
                ]:
                    t=Translator(source,target,offline=True,
                                 local_batch_request=lambda keys,token:models.translate_many(source,target,keys,token,profile="turbo"),
                                 ocr_corrector=lambda text:dictionary.correct(text,source))
                    actual=dictionary.correct(raw,source)
                    assert actual.casefold()==corrected.casefold(),actual
                    rows,_=t.rows([Line(raw,(0,0,500,40))],cancel)
                    assert not rows[0].error and expected in rows[0].translation.casefold(),rows
                    print(f"OCR_DICT_REAL {source}->{target}: {raw} -> {actual} -> {rows[0].translation}",flush=True)
                # Compare the same warmed model and same input using separate calls vs real batch.
                corpus=["Open the door.","Close the window.","Save the game.","Choose a new language.",
                        "Continue to the next level.","Check your inventory.","Return to the city.","Press the button.",
                        "The house is near the river.","Welcome to our village.","Please wait a moment.","Take the next road."]
                import statistics
                for direction in [("en","pl"),("pl","en")]:
                    models.warm(*direction,cancel,device="cpu")
                def benchmark(fn):
                    times=[];result=None
                    for _ in range(3):
                        before=time.perf_counter();result=fn();times.append(time.perf_counter()-before)
                    assert len(result)==len(corpus) and all(v.strip() for v in result)
                    return statistics.median(times),result
                separate,baseline=benchmark(lambda:[models.translate("en","pl",text,cancel,profile="balanced") for text in corpus])
                batched,balanced=benchmark(lambda:models.translate_many("en","pl",corpus,cancel,profile="balanced"))
                turbo,fast=benchmark(lambda:models.translate_many("en","pl",corpus,cancel,profile="turbo"))
                accurate,quality=benchmark(lambda:models.translate_many("en","pl",corpus,cancel,profile="accurate"))
                print(f"BENCHMARK_CPU 12 lines: sequential_beam2={separate:.3f}s batch_beam2={batched:.3f}s turbo_beam1={turbo:.3f}s accurate_beam4={accurate:.3f}s",flush=True)
                for values in (baseline,balanced,fast,quality):
                    assert "drzwi" in values[0].casefold(),values
                    assert "okno" in values[1].casefold(),values
                # All four new profiles use actual local inference with network denied.
                for profile in ("ultra","gaming","smart","offline"):
                    start=time.perf_counter()
                    values=models.translate_many("en","pl",corpus,cancel,profile=profile,device="cpu")
                    assert "drzwi" in values[0].casefold() and "okno" in values[1].casefold(),values
                    print(f"SMART_PROFILE {profile} 12 lines {time.perf_counter()-start:.3f}s",flush=True)
                detected=models.translate_many("auto","pl",["Open the door.","Otwórz drzwi."],cancel,profile="gaming",language_detector=lambda text:detect_language(text,dictionary))
                assert "drzwi" in detected[0].casefold() and detected[1]=="Otwórz drzwi.",detected
                # Simulate an unavailable public service while using actual local model inference.
                for src,dst,original,match in [("en","pl","Please close the door.","drzwi"),("pl","en","Proszę otworzyć drzwi.","door")]:
                    def unavailable(text):raise OSError("simulated online outage")
                    hybrid=Translator(src,dst,request=unavailable,fallback_request=lambda text,token:models.translate(src,dst,text,token,device="cpu"))
                    output=hybrid.translate(original,cancel)
                    assert match in output.casefold(),output
                    print("REAL HYBRID FALLBACK",src,dst,output,flush=True)
                # Actual reverse-direction batch; offline and no internet.
                reverse=models.translate_many("pl","en",["Otwórz drzwi.","Dzień dobry."],cancel,profile="turbo")
                assert "door" in reverse[0].casefold() and "good" in reverse[1].casefold(),reverse
                print("REAL PROFILES AND REVERSE BATCH",reverse,flush=True)
                # Fallback from an unavailable GPU on the standard CPU-only runner.
                auto=models.translate("en","pl","Open the door.",cancel,profile="turbo",device="auto")
                assert "drzwi" in auto.casefold();print("AUTO BACKEND:",models.backend,flush=True)
                t=Translator("en","pl",offline=True,local_batch_request=lambda keys,token:models.translate_many("en","pl",keys,token,profile="turbo"))
                scheduler=LiveTranslations(t,cancel)
                try:
                    scheduler.set_lines([Line("Close the window.",(0,0,200,30))])
                    deadline=time.monotonic()+25
                    while time.monotonic()<deadline:
                        rows,pending=scheduler.poll()
                        if not pending:break
                        time.sleep(.03)
                    print("LIVE LOCAL",rows,flush=True)
                    assert not pending and not rows[0].error and "okno" in rows[0].translation.casefold()
                finally:scheduler.close()
        finally:memory.close()
    print("Both local models verified on Windows CPU, new text, persistence and live scheduler.",flush=True)
if __name__=="__main__":main()
