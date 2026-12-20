"""Install trusted model files once, then prove inference with network blocked."""
import base64,json,os,pathlib,socket,subprocess,sys,tempfile,threading
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from offline_translation import TranslationEngine,OFFLINE
from local_models import LocalModels
from subtitle_files import translate_document
with tempfile.TemporaryDirectory(prefix="livelingo-offline-test-") as root:
    with patch.dict(os.environ,{"LOCALAPPDATA":root}):
        engine=TranslationEngine();token=threading.Event()
        engine.models.install(token,print)
        def blocked(*args,**kwargs):raise AssertionError("NETWORK FORBIDDEN")
        with patch("socket.socket.connect",blocked),patch("socket.create_connection",blocked),patch("urllib.request.urlopen",blocked):
            for source,target,text,expected in [("en","pl","Open the door.","drzwi"),("pl","en","Otwórz drzwi.","door")]:
                result=engine.translate(text,source,target,OFFLINE,token)
                assert expected in result.casefold(),result
                print("REAL OFFLINE",source,target,result,flush=True)
            data="1\n00:00:01,000 --> 00:00:02,000\nOpen the window.\n"
            translated=translate_document(data,".srt",lambda t:engine.translate(t,"en","pl",OFFLINE,token),token.is_set,lambda i,n:None)
            assert "okno" in translated.casefold() and "00:00:01,000 --> 00:00:02,000" in translated
            # Verify same cached model can translate typed/OCR input in CLI protocol.
            req=base64.b64encode(json.dumps({"text":"Otwórz drzwi.","source":"pl","target":"en"}).encode()).decode()
            res=subprocess.run([sys.executable,str(ROOT/"local_translate_cli.py")],input=req+"\n",text=True,capture_output=True,timeout=90,check=True)
            reply=json.loads(base64.b64decode(res.stdout.strip()))
            assert reply["ok"] and "door" in reply["text"].lower(),reply
            print("REAL OFFLINE SRT AND CLI OK",flush=True)
        # Verify the speech model never initiates a download from the strict path.
        from unittest.mock import Mock
        import app
        fake=Mock();fake.model_lock=threading.Lock();fake.model=None;fake.model_kind=None
        with patch("faster_whisper.WhisperModel",return_value=object()) as model:
            app.LiveLingo.get_model(fake,"tiny",offline=True)
            assert model.call_args.kwargs["local_files_only"] is True
