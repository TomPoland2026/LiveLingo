import unittest
from unittest.mock import patch
import threading
from torstein_bridge import NativeEngine
import ocr_runtime
class BridgeTests(unittest.TestCase):
    def test_cancel_before_request(self):
        token=threading.Event();token.set()
        with self.assertRaises(InterruptedError):NativeEngine("en",token)._request({})
    def test_capture_setup_installs_only_pillow(self):
        with patch.object(ocr_runtime,"capture_missing",side_effect=[[ocr_runtime.PACKAGES["PIL.Image"]],[]]),patch.object(ocr_runtime,"install_packages") as install:
            ocr_runtime.ensure_capture(threading.Event(),lambda *_:None)
            self.assertEqual(install.call_args.args[0],[ocr_runtime.PACKAGES["PIL.Image"]])
    def test_native_full_tool_in_bundle(self):
        from torstein_bridge import ROOT
        for p in ("Bridge.ps1","OcrEngine.psm1","TorsteinOCR.ps1"):
            self.assertTrue((ROOT/p).is_file())
