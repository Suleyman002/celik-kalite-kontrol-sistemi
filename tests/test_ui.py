import csv,io,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from steelai.db import initialize,connect,insert_dataset,add_run,add_prediction,add_report,FEATURES,CLASSES
from steelai.ui import handler,readonly,context,prediction_rows

class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); root=Path(cls.tmp.name); cls.real=root/'real.db'; cls.demo=root/'demo.db'
        for p in [cls.real,cls.demo]: initialize(p)
        with connect(cls.demo) as c:
            cls.did=insert_dataset(c,'<script>unsafe</script>','SYNTHETIC_TEST','a'*64,[(1,dict.fromkeys(FEATURES,1),CLASSES[0]),(2,dict.fromkeys(FEATURES,2),CLASSES[1])]); did=cls.did
            ids=[r[0] for r in c.execute('select record_id from steel_records')]
            cls.rid=add_run(c,did,'LogisticRegression',{'selected':True},cv_macro_f1=.7,accuracy=.5,model_path='/old/experiment_1/LR.joblib')
            cls.rid2=add_run(c,did,'RandomForest',{},cv_macro_f1=.6,accuracy=.5,model_path='/old/experiment_1/RF.joblib')
            cls.old=add_run(c,did,'DecisionTree',{},cv_macro_f1=.9,model_path='/old/other/DT.joblib')
            cls.pid=add_prediction(c,did,ids[0],cls.rid,CLASSES[1],.4); add_prediction(c,did,ids[1],cls.rid,CLASSES[1],.8)
            add_report(c,cls.pid,'success',causes='<img src=x onerror=alert(1)>',solution='Test suggestion',provider='test',model='test')
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),handler(cls.real,cls.demo)); cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start(); cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close(); cls.thread.join(); cls.tmp.cleanup()
    def get(self,path):
        with urllib.request.urlopen(self.base+path,timeout=3) as r: return r.read().decode('utf-8-sig')
    def url(self,page,extra=''): return f'/?mode=demo&page={page}&dataset={self.did}&run={self.rid}'+extra
    def test_real_empty(self):
        body=self.get('/'); self.assertIn('Henüz veri',body); self.assertNotIn('SENTETİK DEMO',body)
    def test_demo_and_escape(self):
        body=self.get(self.url('data')); self.assertIn('SENTETİK DEMO',body); self.assertIn('&lt;script&gt;',body); self.assertNotIn('<script>',body)
    def test_all_pages(self):
        for p in ('overview','data','models','predictions','reports','architecture'):
            with self.subTest(page=p): self.assertIn('<h1>',self.get(self.url(p)))
    def test_experiment_isolation(self):
        c=readonly(self.demo)
        try:
            *_,group=context(c,{'run':[str(self.rid)]}); self.assertEqual({r['model_run_id'] for r in group},{self.rid,self.rid2})
        finally: c.close()
    def test_filtered_csv(self):
        text=self.get(f'/export?mode=demo&dataset={self.did}&run={self.rid}&status=review&threshold=60'); data=list(csv.DictReader(io.StringIO(text))); self.assertEqual(len(data),1); self.assertEqual(data[0]['data_mode'],'SYNTHETIC_TEST'); self.assertEqual(data[0]['confidence'],'0.4')
    def test_wrong_filter(self):
        c=readonly(self.demo)
        try:
            _,_,_,run,_=context(c,{'run':[str(self.rid)]}); data,n=prediction_rows(c,run,{'status':['wrong']}); self.assertEqual(n,1); self.assertEqual(data[0]['prediction_id'],self.pid)
        finally: c.close()
    def test_report_escape(self):
        body=self.get(self.url('reports',f'&prediction={self.pid}')); self.assertIn('&lt;img',body); self.assertNotIn('<img src=x',body)
    def test_invalid_run(self):
        self.assertIn('Henüz model eğitimi',self.get('/?mode=demo&page=models&run=999999'))
    def test_readonly(self):
        c=readonly(self.demo)
        try:
            import sqlite3
            with self.assertRaises(sqlite3.OperationalError): c.execute('DELETE FROM datasets')
        finally: c.close()
    def test_404(self):
        with self.assertRaises(urllib.error.HTTPError) as cm: self.get('/steelai/schema.sql')
        self.assertEqual(cm.exception.code,404)
    def test_security_headers(self):
        with urllib.request.urlopen(self.base+'/',timeout=3) as r:
            self.assertIn("default-src 'none'",r.headers['Content-Security-Policy']); self.assertEqual(r.headers['Cache-Control'],'no-store')
if __name__=='__main__': unittest.main()
