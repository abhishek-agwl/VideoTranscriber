import tempfile,unittest
from pathlib import Path
from app.jobs import Cancellation,JobManager
from app.models import Item,Job
from app.storage import Storage

class FakeDownloader:
 def metadata(self,url,cancel,browser=None): return {'title':'Captioned interview','duration':12,'subtitles':{'en':[{}]}}
 def captions(self,url,language,work,cancel,browser=None):
  path=work/'captions.vtt'; path.write_text('WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nHello <b>world</b>\n'); return path
 def audio(self,*args): raise AssertionError('captioned media must not download audio')

class JobTests(unittest.TestCase):
 def test_caption_job_persists_transcript_and_skips_audio(self):
  with tempfile.TemporaryDirectory() as d:
   storage=Storage(Path(d)); project=storage.create_project('Caption test'); manager=JobManager(storage=storage); manager.downloader=FakeDownloader()
   item=Item('https://youtu.be/example','youtube'); job=Job([item],project_id=project['id'])
   manager._run(job)
   saved=storage.get_project(project['id'])['items'][0]
   self.assertEqual(item.status,'complete'); self.assertEqual(item.method,'captions'); self.assertEqual(saved['transcript'],'Hello world'); self.assertFalse((storage.tmp/item.id).exists())
   self.assertEqual(job.events[-1][0],'job_complete')
 def test_missing_local_file_is_a_friendly_failed_item(self):
  with tempfile.TemporaryDirectory() as d:
   storage=Storage(Path(d)); project=storage.create_project('Local test'); manager=JobManager(storage=storage)
   item=Item('file:///missing.webm','local file',source_path=str(Path(d)/'missing.webm'),source_type='file'); job=Job([item],project_id=project['id'])
   manager._run(job)
   self.assertEqual(item.status,'error'); self.assertIn('no longer available',item.error); self.assertEqual(job.events[-1][0],'job_complete')
 def test_friendly_error_messages(self):
  manager=JobManager(storage=Storage(Path(tempfile.mkdtemp())))
  self.assertIn('rate-limiting',manager._friendly_error('HTTP Error 429: Too Many Requests'))
  self.assertIn('internet connection',manager._friendly_error('timed out'))
  self.assertIn('private',manager._friendly_error('private video unavailable'))
  self.assertIn('Facebook did not respond',manager._friendly_error("This Mac couldn't establish a connection to the video site in time (https://www.facebook.com/reel/example)."))
  self.assertEqual(Job([]).language,'en')
 def test_cancel_unknown_job_and_item_are_safe(self):
  manager=JobManager(storage=Storage(Path(tempfile.mkdtemp())))
  self.assertFalse(manager.cancel_job('missing')); self.assertFalse(manager.cancel_item('missing'))
 def test_browser_session_is_opt_in_and_validated(self):
  with tempfile.TemporaryDirectory() as d:
   manager=JobManager(storage=Storage(Path(d))); project=manager.storage.create_project('Browser test')
   job=manager.create(['https://youtu.be/example'],project['id'],browser='firefox')
   self.assertEqual(job.browser,'firefox')
   with self.assertRaises(ValueError): manager.create(['https://youtu.be/example'],project['id'],browser='safari')
   with self.assertRaises(ValueError): manager.create(['https://youtu.be/example'],project['id'],language=123)
