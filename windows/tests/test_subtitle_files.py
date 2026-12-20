import unittest
from subtitle_files import translate_document,decode_subtitles
class SubtitleTests(unittest.TestCase):
 def translate(self,t,ext):return translate_document(t,ext,lambda s:'PL('+s+')')
 def test_srt(self):
  raw='1\r\n00:00:01,000 --> 00:00:03,000\r\n<i>Hello</i> world!\r\n\r\n2\r\n00:00:03,000 --> 00:00:05,000\r\nHello\r\n'
  self.assertEqual(self.translate(raw,'srt'),'1\r\n00:00:01,000 --> 00:00:03,000\r\n<i>PL(Hello)</i> PL(world!)\r\n\r\n2\r\n00:00:03,000 --> 00:00:05,000\r\nPL(Hello)\r\n')
 def test_vtt(self):
  raw='WEBVTT\n\nNOTE skip\n00:01.000 --> 00:02.000\nDo not change\n\ncue-id\n00:01.000 --> 00:03.000 align:start\nHello\n'
  self.assertEqual(self.translate(raw,'vtt'),raw.replace('\nHello\n','\nPL(Hello)\n'))
 def test_ass(self):
  raw='[Script Info]\nTitle: Example\n[Events]\nFormat: Layer, Start, End, Style, Text\nDialogue: 0,0:00:01.00,0:00:02.00,Default,{\\i1}Hello, friend\\NBye\nDialogue: 0,0:00:02.00,0:00:03.00,Default,{\\p1}m 1 1 l 2 2\n'
  out=self.translate(raw,'ass')
  self.assertIn('Default,{\\i1}PL(Hello, friend)\\NPL(Bye)',out)
  self.assertIn('{\\p1}m 1 1 l 2 2',out)
 def test_cancel(self):
  with self.assertRaises(InterruptedError):translate_document('hello','txt',lambda s:s,lambda:True)
 def test_cache(self):
  seen=[];self.assertEqual(translate_document('a\na\n','txt',lambda s:seen.append(s) or 'b'),'b\nb\n');self.assertEqual(seen,['a'])
 def test_failed_translate(self):
  with self.assertRaises(ValueError):translate_document('a','txt',lambda s:'')
 def test_encoding(self):self.assertEqual(decode_subtitles('Zażółć'.encode('utf-16')),'Zażółć')
 def test_no_cues(self):
  with self.assertRaises(ValueError):self.translate('not subtitles','srt')
if __name__=='__main__':unittest.main()
