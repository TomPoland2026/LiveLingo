"""Install real pinned model files, then deny network and infer never-seen texts."""
import pathlib
import sys
import tempfile
import threading
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from local_models import LocalModels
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
                t=Translator("en","pl",offline=True,local_request=lambda key,token:models.translate("en","pl",key,token))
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
