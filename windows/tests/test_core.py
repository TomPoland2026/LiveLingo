import sys,unittest,tempfile,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from lingo import route,srt_stamp,make_srt
from common import Segmenter,Settings,translate
class Core(unittest.TestCase):
    def test_route(self):
        self.assertEqual(route("en","en","pl",True),("en","pl"))
        self.assertEqual(route("pl","en","pl",True),("pl","en"))
        self.assertEqual(route("pl","pl","es",True),("pl","es"))
        self.assertEqual(route("es","pl","es",True),("es","pl"))
        self.assertEqual(route("de","en","pl",True),("de","pl"))
        self.assertEqual(route("pl","en","pl",False),("en","pl"))
    def test_srt(self):
        self.assertEqual(srt_stamp(3661.234),"01:01:01,234")
        r=[{"original":"Hello","translated":"Cześć","start":1.1,"end":2.5}]
        self.assertIn("00:00:01,100 --> 00:00:02,500",make_srt(r))
        self.assertIn("Hello\nCześć",make_srt(r,True))
    def test_segmenter(self):
        seg=Segmenter(6,95,.5,3);now=100
        for _ in range(3):seg.feed(b"\0"*3200,now);now+=.1
        for _ in range(5):seg.feed(struct.pack("<h",80)*1600,now);now+=.1
        result=None
        for _ in range(6):
            r,_=seg.feed(b"\0"*3200,now);now+=.1
            if r:result=r
        self.assertIsNotNone(result);self.assertGreater(result[2],result[1])
    def test_translation(self):
        class Response:
            def raise_for_status(self):pass
            def json(self):return [[["Cześć","Hello"]]]
        class Session:
            def get(self,*a,**kw):self.params=kw["params"];return Response()
        s=Session();self.assertEqual(translate("Hello","en","pl",s),"Cześć");self.assertEqual(s.params["sl"],"en")
        self.assertEqual(translate("Hola","es","es",s),"Hola")
    def test_settings(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"settings.json";s=Settings(p,{"source":"en"});s.save(source="pl");self.assertEqual(Settings(p,{"source":"en"}).values["source"],"pl")
if __name__=="__main__":unittest.main()
