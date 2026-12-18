import hashlib, json, os, shutil, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from steelai.publish import export_site, audit_site
from steelai.ui import DEMO_DB
from steelai.doctor import inspect
from steelai.db import connect

class ReleaseTests(unittest.TestCase):
    def test_static_export_and_relative_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'site'
            with patch.dict(os.environ, {'STEELAI_OLLAMA_MODEL':'SECRET_SHOULD_NOT_APPEAR'}):
                manifest=export_site(p)
            self.assertEqual(audit_site(p),18)
            self.assertEqual(len(manifest),23)
            self.assertEqual(json.loads((p/'manifest.json').read_text(encoding='utf-8'))['mode'],'SYNTHETIC_TEST')
            for name,sha in manifest.items(): self.assertEqual(hashlib.sha256((p/name).read_bytes()).hexdigest(),sha)
            for f in p.glob('*.html'): self.assertNotIn('SECRET_SHOULD_NOT_APPEAR',f.read_text(encoding='utf-8'))
            self.assertEqual(len(list(p.glob('*.csv'))),3)
    def test_refuses_non_synthetic_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'fixture.sqlite3'; shutil.copyfile(DEMO_DB,p)
            with connect(p) as c: c.execute("UPDATE datasets SET source='OPERATOR_INPUT'")
            with self.assertRaisesRegex(ValueError,'sentetik'): export_site(Path(tmp)/'site',p)
    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'keep.txt').write_text('keep', encoding='utf-8')
            with self.assertRaises(ValueError): export_site(p)
            self.assertEqual((p/'keep.txt').read_text(encoding='utf-8'),'keep')
    def test_audit_rejects_forms_and_broken_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'site'; export_site(p)
            index=p/'index.html'; original=index.read_text(encoding='utf-8'); index.write_text(original+'<form></form>', encoding='utf-8')
            with self.assertRaises(ValueError): audit_site(p)
            index.write_text(original+'<a href="missing.html">missing</a>', encoding='utf-8')
            with self.assertRaises(ValueError): audit_site(p)
    def test_doctor_distinguishes_missing_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=inspect(Path(tmp)/'missing.sqlite3',DEMO_DB,0)
            self.assertEqual(next(x['status'] for x in r if x['name']=='operational database'),'NOT_RUN')
            self.assertEqual(next(x['status'] for x in r if x['name']=='demo database'),'PASS')
            self.assertEqual(next(x['status'] for x in r if x['name']=='Ollama'),'NOT_RUN')
            self.assertFalse((Path(tmp)/'missing.sqlite3').exists())
