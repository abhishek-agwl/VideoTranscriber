import unittest
from app.captions import transcript_and_srt
class CaptionTests(unittest.TestCase):
 def test_vtt_html_and_duplicates(self):
  text,srt=transcript_and_srt("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<b>Hello</b> world\n\n00:00:03.000 --> 00:00:04.000\nHello world\n")
  self.assertEqual(text,"Hello world"); self.assertIn("00:00:01,000",srt)
 def test_srt_multiline_unicode(self):
  text,_=transcript_and_srt("1\n00:00:00,000 --> 00:00:02,000\nOlá\nmundo\n")
  self.assertEqual(text,"Olá mundo")
