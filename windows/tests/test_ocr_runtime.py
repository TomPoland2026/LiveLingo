import hashlib
import io
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import ocr_runtime as ocr
from subtitle_tools import OCR_CODES


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.data = Path(self.temp.name)
        self.cancel = threading.Event()
        self.payload = b"sample test model"
        digest = hashlib.sha1(b"blob " + str(len(self.payload)).encode() + b"\0" + self.payload).hexdigest()
        self.models = patch.dict(ocr.MODELS, {"eng":(len(self.payload),digest)})
        self.models.start()
        self.addCleanup(self.models.stop)

    def test_valid_cached_download(self):
        with patch.object(ocr.urllib.request, "urlopen", return_value=io.BytesIO(self.payload)) as get:
            result = ocr.download_model("eng", self.cancel, lambda *_:None, self.data)
            self.assertEqual(result.read_bytes(), self.payload)
            self.assertTrue(ocr.valid_model("eng", self.data))
            ocr.download_model("eng", self.cancel, lambda *_:None, self.data)
            self.assertEqual(get.call_count, 1)
            self.assertIn(ocr.MODEL_COMMIT,get.call_args.args[0].full_url)
            self.assertEqual(list(self.data.iterdir()),[result])

    def test_corrupt_or_truncated_download(self):
        for body in (b"bad", b"x"*len(self.payload), b"x"*(len(self.payload)+1)):
            with self.subTest(body=body), patch.object(ocr.urllib.request,"urlopen",return_value=io.BytesIO(body)):
                with self.assertRaises(ValueError):
                    ocr.download_model("eng", self.cancel, lambda *_:None, self.data)
                self.assertEqual(list(self.data.iterdir()), [])

    def test_cancel_before_download(self):
        self.cancel.set()
        with patch.object(ocr.urllib.request,"urlopen") as get:
            with self.assertRaises(InterruptedError):
                ocr.download_model("eng", self.cancel, lambda *_:None, self.data)
            get.assert_not_called()

    def test_cancel_during_download(self):
        class InterruptedResponse(io.BytesIO):
            def read(inner,*args):
                self.cancel.set()
                return super().read(*args)
        with patch.object(ocr.urllib.request,"urlopen",return_value=InterruptedResponse(self.payload)):
            with self.assertRaises(InterruptedError):
                ocr.download_model("eng", self.cancel, lambda *_:None, self.data)
        self.assertEqual(list(self.data.iterdir()), [])

    def test_model_allowlist(self):
        self.assertEqual(set(OCR_CODES.values()),set(ocr.MODELS))
        with self.assertRaises(ValueError):
            ocr.model_path("../escape", self.data)

    def test_repair_damaged_cache(self):
        (self.data/"eng.traineddata").write_bytes(b"bad")
        with patch.object(ocr.urllib.request,"urlopen",return_value=io.BytesIO(self.payload)):
            ocr.download_model("eng", self.cancel, lambda *_:None, self.data)
        self.assertTrue(ocr.valid_model("eng", self.data))

    def test_ready_does_not_download(self):
        with patch.object(ocr,"missing_packages",return_value=[]), patch.object(ocr.urllib.request,"urlopen") as get:
            self.assertFalse(ocr.ready("eng", self.data))
            get.assert_not_called()

    def test_only_missing_packages_installed(self):
        with patch.object(ocr,"missing_packages",side_effect=[[ocr.PACKAGES["tesserocr"]],[]]), patch.object(ocr,"install_packages") as install, patch.object(ocr,"download_model"):
            ocr.ensure("eng", self.cancel, print, self.data)
            self.assertEqual(install.call_args.args[0],[ocr.PACKAGES["tesserocr"]])


if __name__ == "__main__":
    unittest.main()
