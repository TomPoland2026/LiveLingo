import base64
import unittest
from unittest.mock import patch,Mock
from ocr_packages import matching_language,install_script,install_language
class Packages(unittest.TestCase):
    def test_select(self):
        tags=[{"Tag":"pl-PL"},{"Tag":"en-GB"},{"Tag":"nb-NO"},{"Tag":"zh-Hant-TW"}]
        self.assertEqual(matching_language("en",tags),"en-GB")
        self.assertEqual(matching_language("pl",tags),"pl-PL")
        self.assertEqual(matching_language("no",tags),"nb-NO")
        self.assertIsNone(matching_language("de",tags))
        self.assertIsNone(matching_language("zh-CN",tags))
        self.assertEqual(matching_language("zh-CN",[{"Tag":"zh-Hans-CN"}]),"zh-Hans-CN")
        self.assertEqual(matching_language("auto",tags),"auto")
        self.assertIsNone(matching_language("auto",[]))
    def test_preferred(self):
        self.assertEqual(matching_language("en",[{"Tag":"en-GB"},{"Tag":"en-US"}]),"en-US")
    def test_install_whitelist(self):
        with self.assertRaises(ValueError):install_script("en';evil")
        self.assertIn("Language.OCR~~~en-US",install_script("auto"))
        self.assertIn("Language.Basic~~~",install_script("pl"))
        self.assertIn("Language.OCR~~~pl-PL",install_script("pl"))
        self.assertNotIn("Set-WinUserLanguageList",install_script("pl"))
    @patch("ocr_packages.subprocess.run")
    @patch("ocr_packages.powershell",return_value="powershell.exe")
    def test_elevation(self,powershell,run):
        run.return_value=Mock(returncode=23)
        self.assertEqual(install_language("en"),23)
        argv=run.call_args.args[0]
        wrapper=base64.b64decode(argv[-1]).decode("utf-16-le")
        self.assertIn("-Verb RunAs",wrapper)
        self.assertIn("-PassThru -Wait",wrapper)
if __name__=="__main__":unittest.main()
