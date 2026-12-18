import tempfile, unittest, hashlib, json, threading, re, urllib.request, urllib.error, urllib.parse, os
from unittest.mock import patch, MagicMock
from pathlib import Path
from http.server import ThreadingHTTPServer
from steelai.backend import migrate, report, replay, validate_output, ollama_request, BackendError
from steelai.db import connect, add_run, add_prediction, insert_dataset, FEATURES, CLASSES
from steelai.ui import handler

class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); self.db=self.root/'test.sqlite3'; migrate(self.db)
        self.fixture=[(i+1,dict.fromkeys(FEATURES,i),k) for i,k in enumerate(CLASSES)]
        with connect(self.db) as c:
            self.did=insert_dataset(c,'TEST ONLY','TEST_FIXTURE_NOT_UCI','b'*64,self.fixture)
            self.rid=add_run(c,self.did,'DecisionTree',{},accuracy=.5)
            self.record=c.execute('SELECT record_id FROM steel_records ORDER BY record_id').fetchone()[0]
            self.pid=add_prediction(c,self.did,self.record,self.rid,CLASSES[1],.4)
    def tearDown(self): self.temp.cleanup()
    def test_migration_twice(self):
        migrate(self.db); migrate(self.db)
        with connect(self.db) as c:
            self.assertEqual(c.execute('SELECT prediction_kind FROM predictions').fetchone()[0],'holdout')
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
    def test_success_audit_immutable_score(self):
        def mock(payload,model):
            self.assertEqual(set(payload),{'predicted_fault','model_confidence','algorithm','manual_review'}); self.assertEqual(payload['model_confidence'],.4); self.assertTrue(payload['manual_review'])
            return {'possible_causes':'TEST hipotezi','solution_suggestion':'TEST inceleme önerisi'}
        rid,status=report(self.db,self.pid,'test-model',mock); self.assertEqual(status,'success')
        with connect(self.db) as c:
            self.assertEqual(c.execute('SELECT confidence FROM predictions').fetchone()[0],.4)
            self.assertEqual(c.execute('SELECT review_required,length(input_sha256) FROM report_audit WHERE report_id=?',(rid,)).fetchone()[:],(1,64))
    def test_unconfigured(self):
        with patch.dict(os.environ,{'STEELAI_OLLAMA_MODEL':''}): rid,status=report(self.db,self.pid)
        self.assertEqual(status,'not_configured')
        with connect(self.db) as c: self.assertIsNone(c.execute('SELECT possible_causes FROM quality_reports').fetchone()[0])
    def test_network_error(self):
        def fail(*a): raise TimeoutError('private details')
        rid,status=report(self.db,self.pid,'test',fail); self.assertEqual(status,'error')
        with connect(self.db) as c:
            r=c.execute('SELECT * FROM quality_reports').fetchone(); self.assertIsNone(r['possible_causes']); self.assertNotIn('private details',r['error_message'])
    def test_bad_json_schema(self):
        for value in ({},{'possible_causes':'x','solution_suggestion':'y','confidence':1},{'possible_causes':'','solution_suggestion':'y'},{'possible_causes':'x'*1501,'solution_suggestion':'y'}):
            with self.subTest(value=str(value)[:50]): self.assertRaises(BackendError,validate_output,value)
        self.assertEqual(report(self.db,self.pid,'test',lambda *_:{})[1],'error')
    def test_demo_blocked(self):
        with connect(self.db) as c: c.execute("UPDATE datasets SET source='SYNTHETIC_TEST'")
        with self.assertRaises(BackendError): report(self.db,self.pid,'test',lambda *_:self.fail('called'))
    def test_http_contract(self):
        response=MagicMock(); response.__enter__.return_value.read.return_value=json.dumps({'done':True,'message':{'content':json.dumps({'possible_causes':'test','solution_suggestion':'test'})}}).encode()
        with patch('steelai.backend.urllib.request.build_opener') as build:
            build.return_value.open.return_value=response
            self.assertEqual(ollama_request({'predicted_fault':'Bumps'},'test')['possible_causes'],'test')
            req=build.return_value.open.call_args.args[0]; payload=json.loads(req.data)
            self.assertEqual(req.full_url,'http://127.0.0.1:11434/api/chat'); self.assertFalse(payload['stream']); self.assertIn('format',payload)
    def test_model_replay_and_hash(self):
        import joblib,pandas as pd
        from sklearn.tree import DecisionTreeClassifier
        X=pd.DataFrame([x for _,x,_ in self.fixture],columns=FEATURES); y=[k for _,_,k in self.fixture]; model=DecisionTreeClassifier().fit(X,y)
        art=self.root/'artifacts'; art.mkdir(); path=art/'model.joblib'; joblib.dump(model,path)
        with connect(self.db) as c: c.execute('UPDATE model_runs SET model_path=?,parameters_json=?',(str(path),json.dumps({'artifact_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})))
        pid=replay(self.db,self.rid,self.record,art)
        with connect(self.db) as c:
            self.assertEqual(c.execute('SELECT predicted_fault,prediction_kind FROM predictions WHERE prediction_id=?',(pid,)).fetchone()[:],(CLASSES[0],'replay'))
            self.assertEqual(c.execute("SELECT count(*) FROM predictions WHERE prediction_kind='holdout'").fetchone()[0],1)
        path.write_bytes(b'bad'); self.assertRaises(BackendError,replay,self.db,self.rid,self.record,art)
    def test_missing_model_and_wrong_record(self):
        self.assertRaises(BackendError,replay,self.db,self.rid,self.record,self.root)
        self.assertRaises(BackendError,replay,self.db,self.rid,99999,self.root)
    def test_http_post_and_csrf(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),handler(self.db,self.root/'demo.db')); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start(); base=f'http://127.0.0.1:{server.server_port}'
        try:
            with urllib.request.urlopen(base+f'/?page=predictions&run={self.rid}&prediction={self.pid}') as r: html=r.read().decode()
            token=re.search(r'name="token" value="([^"]+)"',html)[1]
            def send(t,origin=None):
                req=urllib.request.Request(base+'/action',data=urllib.parse.urlencode({'token':t,'action':'report','run':self.rid,'prediction':self.pid}).encode(),headers={'Origin':origin} if origin else {})
                return urllib.request.urlopen(req,timeout=4)
            for bad,origin in [('wrong',None),(token,'http://evil.example')]:
                with self.assertRaises(urllib.error.HTTPError) as cm: send(bad,origin)
                self.assertEqual(cm.exception.code,403)
            with patch.dict(os.environ,{'STEELAI_OLLAMA_MODEL':''}):
                with send(token) as r: self.assertIn('not_configured',r.read().decode())
            with connect(self.db) as c: self.assertEqual(c.execute('SELECT count(*) FROM quality_reports').fetchone()[0],1)
        finally: server.shutdown(); server.server_close(); thread.join()
