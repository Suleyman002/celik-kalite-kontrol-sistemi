from pathlib import Path
import csv, io, json, math, shutil, tempfile, threading, urllib.request
import pandas as pd
from http.server import ThreadingHTTPServer
from steelai.db import DEFAULT_DB, ROOT, connect
from steelai.backend import migrate, replay
from steelai.ui import handler, PAGES, DEMO_DB
out=ROOT/'artifacts/run_uci_20261217'; summary=json.loads((out/'summary.json').read_text()); a=json.loads((out/'data_audit.json').read_text()); checks=[]
def check(name,passed):
    checks.append({'check':name,'status':'PASS' if bool(passed) else 'FAIL'}); assert passed,name
migrate(DEFAULT_DB)
with tempfile.TemporaryDirectory() as t:
    db=Path(t)/'test.sqlite3'; shutil.copy2(DEFAULT_DB,db)
    with connect(db) as c:
        check('SQLite integrity',c.execute('pragma integrity_check').fetchone()[0]=='ok')
        check('Foreign keys',not c.execute('pragma foreign_key_check').fetchall())
        check('Raw rows',c.execute('select count(*) from steel_records').fetchone()[0]==1941)
        check('Three trained models',c.execute('select count(*) from model_runs').fetchone()[0]==3)
        check('Holdout predictions',c.execute("select count(*) from predictions where prediction_kind='holdout'").fetchone()[0]==1167)
        run=next(r['model_run_id'] for r in summary['models'] if r['selected'])
        rec=c.execute('select record_id,predicted_fault,confidence from predictions where model_run_id=? order by prediction_id limit 1',(run,)).fetchone()
    split=pd.read_csv(out/'split_manifest.csv'); check('Disjoint split',len(split)==1941 and not split.source_row.duplicated().any() and sum(split.split=='test')==389)
    check('34 CV candidates',sum(len(pd.read_csv(out/f'{r["algorithm"]}_cv.csv')) for r in summary['models'])==34)
    for r in summary['models']:
        m=r['algorithm']; p=pd.read_csv(out/f'{m}_predictions.csv'); cm=pd.read_csv(out/f'{m}_confusion.csv',index_col=0)
        check(m+' holdout rows',set(p.source_row)==set(split[split.split=='test'].source_row) and len(p)==389)
        check(m+' accuracy',abs((p.actual==p.predicted).mean()-r['accuracy'])<1e-12)
        check(m+' confusion matrix',cm.values.sum()==389)
        check(m+' confidence bounds',p.confidence.between(0,1).all())
    pid=replay(db,run,rec['record_id']);
    with connect(db) as c:
        p=c.execute('select predicted_fault,confidence,prediction_kind from predictions where prediction_id=?',(pid,)).fetchone()
        check('Real model replay',p['predicted_fault']==rec['predicted_fault'] and math.isclose(p['confidence'],rec['confidence'],abs_tol=1e-12) and p['prediction_kind']=='replay')
        check('Holdout unchanged after replay',c.execute("select count(*) from predictions where prediction_kind='holdout'").fetchone()[0]==1167)
    server=ThreadingHTTPServer(('127.0.0.1',0),handler(db,DEMO_DB)); th=threading.Thread(target=server.serve_forever,daemon=True); th.start()
    try:
        base=f'http://127.0.0.1:{server.server_port}'
        for page in PAGES:
            with urllib.request.urlopen(f'{base}/?page={page}&run={run}',timeout=15) as response: html=response.read().decode(); check('HTTP '+page,response.status==200 and '<h1>' in html and 'GERÇEK VERİ MODU' in html)
        with urllib.request.urlopen(f'{base}/export?run={run}',timeout=15) as response: data=list(csv.DictReader(io.StringIO(response.read().decode('utf-8-sig')))); check('CSV export',len(data)==390)
    finally: server.shutdown(); server.server_close(); th.join()
checks.append({'check':'Real Ollama report','status':'NOT_RUN'})
(out/'real_verification.json').write_text(json.dumps(checks,indent=2)); print(json.dumps(checks,indent=2)); print('PASS',sum(r['status']=='PASS' for r in checks))
