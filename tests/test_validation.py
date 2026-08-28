import unittest
from app.validation import platform_for_url, normalise_urls, ValidationError
class ValidationTests(unittest.TestCase):
 def test_supported(self):
  for u,p in [("https://youtube.com/watch?v=x","youtube"),("https://youtu.be/x","youtube"),("https://youtube.com/shorts/x","youtube"),("https://instagram.com/reel/x","instagram"),("https://instagram.com/p/x","instagram"),("https://facebook.com/x","facebook"),("https://fb.watch/x","facebook")]: self.assertEqual(platform_for_url(u),p)
 def test_extended_sources(self):
  for u,p in [("https://www.tiktok.com/@user/video/1","tiktok"),("https://x.com/user/status/1","x"),("https://www.bilibili.com/video/BV1","bilibili")]: self.assertEqual(platform_for_url(u),p)
 def test_invalid_and_limit(self):
  with self.assertRaises(ValidationError): normalise_urls(["https://example.com/x"])
  with self.assertRaises(ValidationError): normalise_urls([f"https://youtu.be/{x}" for x in range(6)])
 def test_blank_and_duplicates(self): self.assertEqual(normalise_urls([" ","https://youtu.be/x","https://youtu.be/x#tag"]),["https://youtu.be/x"])
 def test_non_text_and_malformed_inputs_are_rejected(self):
  for value in (None,42,{},[]):
   with self.assertRaises(ValidationError): normalise_urls([value])
  with self.assertRaises(ValidationError): normalise_urls(['javascript:alert(1)'])
  with self.assertRaises(ValidationError): normalise_urls(['https://youtube.com@evil.example/video'])
