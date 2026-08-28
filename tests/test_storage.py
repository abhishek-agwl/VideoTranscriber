import unittest,tempfile
from pathlib import Path
from app.storage import Storage,safe_filename
class StorageTests(unittest.TestCase):
 def test_filename(self): self.assertEqual(safe_filename('a/b:c',' .txt'), 'a-b-c .txt')
 def test_path_guard_and_cleanup(self):
  with tempfile.TemporaryDirectory() as d:
   s=Storage(Path(d)); p=s.item_dir('123e4567-e89b-12d3-a456-426614174000'); self.assertTrue(p.exists()); s.cleanup(p.name); self.assertFalse(p.exists())
   with self.assertRaises(ValueError): s.item_dir('../oops')
 def test_projects_persist_items(self):
  with tempfile.TemporaryDirectory() as d:
   s=Storage(Path(d)); p=s.create_project('Research','Video sources')
   self.assertTrue((Path(d) / 'projects' / 'Research' / 'project.json').exists())
   s.add_project_item(p['id'], {'id':'123e4567-e89b-12d3-a456-426614174000','title':'Interview','transcript':'Notes'})
   saved=s.get_project(p['id']); self.assertEqual(saved['name'],'Research'); self.assertEqual(saved['items'][0]['transcript'],'Notes')
 def test_duplicate_project_names_remain_readable(self):
  with tempfile.TemporaryDirectory() as d:
   s=Storage(Path(d)); first=s.create_project('Market Research'); second=s.create_project('Market Research')
   self.assertTrue((Path(d) / 'projects' / 'Market Research').is_dir())
   self.assertTrue((Path(d) / 'projects' / 'Market Research (2)').is_dir())
   self.assertEqual(s.get_project(second['id'])['id'], second['id'])
 def test_repeated_import_reuses_original_file(self):
  with tempfile.TemporaryDirectory() as d:
   s=Storage(Path(d)); first=s.save_import('Voice note.webm', b'audio bytes'); second=s.save_import('Voice note.webm', b'audio bytes')
   self.assertEqual(first, second); self.assertEqual(len(list((Path(d) / 'imports').iterdir())), 1)
 def test_google_drive_sync_backfills_and_updates_project(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); drive=root/'GoogleDrive-test'/'My Drive'; drive.mkdir(parents=True)
   s=Storage(root/'data'); p=s.create_project('Drive research')
   item={'id':'123e4567-e89b-12d3-a456-426614174000','title':'Interview','transcript':'Original notes'}
   s.add_project_item(p['id'],item)
   s.configure_google_drive(str(drive)); s.set_project_sync(p['id'],True)
   remote=drive/'VideoTranscriber'/'projects'/'Drive research'/'project.json'
   self.assertEqual(s._read(remote)['items'][0]['transcript'],'Original notes')
   s.update_item(p['id'],item['id'],'Edited notes')
   self.assertEqual(s._read(remote)['items'][0]['transcript'],'Edited notes')
   self.assertTrue(s.get_project(p['id'])['sync_enabled'])
   s.set_all_projects_sync(True); later=s.create_project('Future research')
   self.assertTrue(later['sync_enabled'])
   self.assertTrue((drive/'VideoTranscriber'/'projects'/'Future research'/'project.json').exists())
 def test_google_drive_sync_requires_google_drive_folder(self):
  with tempfile.TemporaryDirectory() as d:
   s=Storage(Path(d)/'data')
   with self.assertRaises(ValueError): s.configure_google_drive(d)
 def test_corrupt_project_or_sync_file_does_not_break_other_projects(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); s=Storage(root); good=s.create_project('Good project')
   bad=root/'projects'/'Broken'; bad.mkdir(); (bad/'project.json').write_text('{not json',encoding='utf-8')
   (root/'sync.json').write_text('{not json',encoding='utf-8')
   self.assertEqual([p['id'] for p in s.list_projects()],[good['id']])
   next_project=s.create_project('Still works')
   self.assertFalse(next_project['sync_enabled'])
   self.assertFalse((root/'VideoTranscriber').exists())
 def test_project_writes_are_atomic_without_temporary_files(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); s=Storage(root); p=s.create_project('Atomic project')
   s.add_project_item(p['id'],{'id':'123e4567-e89b-12d3-a456-426614174000','title':'x'})
   self.assertEqual(list((root/'projects'/'Atomic project').glob('*.tmp')),[])
 def test_non_text_project_and_transcript_fields_are_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   s=Storage(Path(d))
   with self.assertRaises(ValueError): s.create_project(42)
   project=s.create_project('Typed')
   s.add_project_item(project['id'],{'id':'123e4567-e89b-12d3-a456-426614174000'})
   with self.assertRaises(ValueError): s.update_item(project['id'],'123e4567-e89b-12d3-a456-426614174000',{'not':'text'})
