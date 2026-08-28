import unittest
from unittest.mock import patch
from app.downloader import Downloader
from app.config import Config

class DownloaderTests(unittest.TestCase):
 def test_browser_cookie_arguments_are_only_added_when_selected(self):
  self.assertEqual(Downloader._browser_cookies(None),[])
  self.assertEqual(Downloader._browser_cookies('chrome'),['--cookies-from-browser','chrome'])
 def test_metadata_uses_selected_browser_without_cookie_file(self):
  downloader=Downloader(Config()); seen=[]
  def run(args,*unused,**kwargs):
   seen.extend(args)
   class Result: stdout='{"title":"Test"}'
   return Result()
  downloader._run=run
  downloader.metadata('https://youtu.be/example',object(),'firefox')
  self.assertIn('--cookies-from-browser',seen); self.assertIn('firefox',seen)
  self.assertNotIn('--cookies',seen)
 def test_missing_downloader_is_a_friendly_error(self):
  downloader=Downloader(Config())
  with patch('app.downloader.subprocess.Popen',side_effect=FileNotFoundError):
   with self.assertRaisesRegex(Exception,'retrieval helper'): downloader.metadata('https://youtu.be/example',object())
