import tempfile,unittest,urllib.request,urllib.error,threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from steelai.db import connect,initialize,insert_dataset,FEATURES,CLASSES
from steelai.ui import handler

class Phase6Tests(unittest.TestCase):
    def test_provenance_collision(self):
        with tempfile.TemporaryDirectory() as t:
            db=Path(t)/'db.sqlite3'; initialize(db)
            with connect(db) as c:
                rows=[(1,dict.fromkeys(FEATURES,1),CLASSES[0])]
                insert_dataset(c,'synthetic','SYNTHETIC_TEST','a'*64,rows)
                with self.assertRaises(ValueError): insert_dataset(c,'real','UCI','a'*64,rows)
                self.assertEqual(c.execute('SELECT source FROM datasets').fetchone()[0],'SYNTHETIC_TEST')
    def test_get_host_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); srv=ThreadingHTTPServer(('127.0.0.1',0),handler(root/'real.db',root/'demo.db')); thread=threading.Thread(target=srv.serve_forever,daemon=True); thread.start()
            try:
                base=f'http://127.0.0.1:{srv.server_port}'
                for path in ('/','/export','/style.css'):
                    req=urllib.request.Request(base+path,headers={'Host':'untrusted.example'})
                    with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req,timeout=3)
                    self.assertEqual(e.exception.code,403)
                with urllib.request.urlopen(base+'/',timeout=3) as r: self.assertEqual(r.status,200)
            finally: srv.shutdown(); srv.server_close(); thread.join()
