import io,json,threading,urllib.error,urllib.request,tempfile,unittest,zipfile
from unittest.mock import patch
from pathlib import Path
from http.server import ThreadingHTTPServer
from app.server import Handler
from app.jobs import JobManager
from app.storage import Storage

class ApiTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory(); Handler.manager=JobManager(storage=Storage(Path(cls.temp.name)))
  try: cls.s=ThreadingHTTPServer(('127.0.0.1',0),Handler)
  except PermissionError: cls.temp.cleanup(); raise unittest.SkipTest('Socket binding is disallowed by this sandbox')
  threading.Thread(target=cls.s.serve_forever,daemon=True).start(); cls.base=f'http://127.0.0.1:{cls.s.server_port}'
 @classmethod
 def tearDownClass(cls): cls.s.shutdown(); cls.temp.cleanup()
 def request(self,path,method='GET',data=None,headers=None):
  request=urllib.request.Request(self.base+path,data=data,headers=headers or {},method=method)
  return urllib.request.urlopen(request)
 def json_request(self,path,method='GET',payload=None):
  data=None if payload is None else json.dumps(payload).encode()
  return json.load(self.request(path,method,data,{'Content-Type':'application/json'}))
 def project(self,name='API project'):
  return self.json_request('/api/projects','POST',{'name':name,'description':'Test collection'})
 def completed_item(self,title='Interview notes'):
  p=self.project(); item={'id':'123e4567-e89b-12d3-a456-426614174000','title':title,'url':'https://youtu.be/example','platform':'youtube','status':'complete','transcript':'First line. Second line.','srt':'1\n00:00:00,000 --> 00:00:01,000\nFirst line.\n\n2\n00:00:01,000 --> 00:00:02,000\nSecond line.\n','completed_at':'2026-08-26T00:00:00+00:00'}
  Handler.manager.storage.add_project_item(p['id'],item); return p,item
 def test_health_and_static_pages(self):
  self.assertEqual(json.load(self.request('/api/health'))['status'],'ok')
  self.assertIn(b'VideoTranscriber',self.request('/').read())
  help_page=self.request('/help.html').read()
  self.assertIn(b'How to use VideoTranscriber',help_page)
  for section in (b'getting-started',b'projects',b'online-sources',b'local-files',b'recording',b'language-quality',b'transcript-tools',b'history',b'recovery',b'storage',b'drive-sync'):
   self.assertIn(section,help_page)
 def test_project_create_get_export_and_delete(self):
  p,item=self.completed_item('Export item')
  self.assertEqual(self.json_request('/api/projects/'+p['id'])['description'],'Test collection')
  self.assertIn(b'# '+p['name'].encode(),self.request('/api/projects/'+p['id']+'/export').read())
  self.assertEqual(json.load(self.request('/api/projects/'+p['id']+'/json'))['id'],p['id'])
  self.assertTrue(self.json_request('/api/projects/'+p['id'],'DELETE')['deleted'])
  with self.assertRaises(urllib.error.HTTPError) as e: self.request('/api/projects/'+p['id'])
  self.assertEqual(e.exception.code,404)
 def test_item_edit_delete_and_recent_search(self):
  p,item=self.completed_item('Research & Notes')
  edited=self.json_request('/api/projects/'+p['id']+'/items/'+item['id'],'POST',{'transcript':'Edited text'})
  self.assertEqual(edited['transcript'],'Edited text')
  recent=self.json_request('/api/recent?q=Research%20%26%20Notes')['items']; self.assertEqual(recent[0]['project_id'],p['id'])
  self.assertTrue(self.json_request('/api/projects/'+p['id']+'/items/'+item['id'],'DELETE')['deleted'])
  self.assertEqual(self.json_request('/api/projects/'+p['id'])['items'],[])
 def test_google_drive_project_and_all_project_sync(self):
  drive=Path(self.temp.name)/'GoogleDrive-test'/'My Drive'; drive.mkdir(parents=True,exist_ok=True)
  self.assertFalse(self.json_request('/api/sync/status')['configured'])
  status=self.json_request('/api/sync/configure','POST',{'root':str(drive)})
  self.assertTrue(status['configured'])
  p,item=self.completed_item('Drive export')
  synced=self.json_request('/api/projects/'+p['id']+'/sync','POST',{'enabled':True})
  self.assertTrue(synced['sync_enabled'])
  remote=drive/'VideoTranscriber'/'projects'/'API project'/'project.json'
  self.assertTrue(remote.exists())
  self.assertGreaterEqual(self.json_request('/api/sync/all','POST',{'enabled':True})['updated'],1)
 def test_individual_exports_are_valid(self):
  p,item=self.completed_item()
  self.assertIn(b'First line',self.request('/api/results/'+item['id']+'/txt').read())
  self.assertIn(b'00:00:00',self.request('/api/results/'+item['id']+'/srt').read())
  csv=self.request('/api/results/'+item['id']+'/csv').read(); self.assertIn(b'timestamp,text',csv); self.assertIn(b'First line.',csv)
  docx=self.request('/api/results/'+item['id']+'/docx').read()
  with zipfile.ZipFile(io.BytesIO(docx)) as z: self.assertIn('word/document.xml',z.namelist()); self.assertIn(b'First line.',z.read('word/document.xml'))
 def test_invalid_and_missing_requests_return_json_errors(self):
  with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/transcribe','POST',{'urls':['https://bad.com']})
  self.assertEqual(e.exception.code,400)
  with self.assertRaises(urllib.error.HTTPError) as e: self.request('/api/projects/123e4567-e89b-12d3-a456-426614174000','DELETE')
  self.assertEqual(e.exception.code,404)
  with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/projects/123e4567-e89b-12d3-a456-426614174000/items/123e4567-e89b-12d3-a456-426614174000','POST',{'transcript':'x'})
  self.assertEqual(e.exception.code,404)
 def test_import_validation_and_path_traversal_protection(self):
  with self.assertRaises(urllib.error.HTTPError) as e: self.request('/api/import','POST',b'',{'Content-Type':'multipart/form-data'})
  self.assertEqual(e.exception.code,400)
  with self.assertRaises(urllib.error.HTTPError) as e: self.request('/../app/server.py')
  self.assertEqual(e.exception.code,404)
 def test_open_selected_browser_for_sign_in(self):
  with patch('app.server.subprocess.Popen') as opened:
   self.assertTrue(self.json_request('/api/browser/open','POST',{'browser':'firefox','url':'https://www.youtube.com/watch?v=example'})['opened'])
   opened.assert_called_once_with(['open','-a','Firefox','https://www.youtube.com/watch?v=example'])
  with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/browser/open','POST',{'browser':'safari','url':'https://www.youtube.com/watch?v=example'})
  self.assertEqual(e.exception.code,400)
 def test_malformed_json_and_wrong_json_shape_return_400(self):
  with self.assertRaises(urllib.error.HTTPError) as e: self.request('/api/projects','POST',b'{bad json',{'Content-Type':'application/json'})
  self.assertEqual(e.exception.code,400)
  with self.assertRaises(urllib.error.HTTPError) as e: self.request('/api/projects','POST',b'[]',{'Content-Type':'application/json'})
  self.assertEqual(e.exception.code,400)
 def test_browser_open_rejects_unsupported_or_missing_url(self):
  for payload in ({'browser':'firefox','url':'javascript:alert(1)'},{'browser':'firefox','url':''}):
   with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/browser/open','POST',payload)
   self.assertEqual(e.exception.code,400)
 def test_wrong_field_types_return_400_without_starting_a_job(self):
  for payload in ({'name':42},{'name':'typed','description':[]}):
   with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/projects','POST',payload)
   self.assertEqual(e.exception.code,400)
  project=self.project('Typed API project')
  with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/projects/'+project['id']+'/items/123e4567-e89b-12d3-a456-426614174000','POST',{'transcript':{}})
  self.assertEqual(e.exception.code,400)
  with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/transcribe','POST',{'urls':['https://youtu.be/example'],'project_id':project['id'],'language':42})
  self.assertEqual(e.exception.code,400)
  with self.assertRaises(urllib.error.HTTPError) as e: self.json_request('/api/sync/configure','POST',{'root':{}})
  self.assertEqual(e.exception.code,400)
