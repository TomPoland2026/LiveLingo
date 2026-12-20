"""Local-only helper for the bundled Torstein OCR PowerShell tool; base64 JSON over stdin."""
import base64
import json
from offline_translation import TranslationEngine,OFFLINE

def main():
    try:
        req=json.loads(base64.b64decode(input()).decode("utf-8"))
        value=TranslationEngine().translate(req["text"],req["source"],req["target"],OFFLINE)
        result={"ok":True,"text":value}
    except Exception as error:
        result={"ok":False,"error":str(error)}
    print(base64.b64encode(json.dumps(result,ensure_ascii=False).encode("utf-8")).decode("ascii"))
if __name__=="__main__":main()
