"""Phase 6: full training + database + HTTP verification in isolated temporary storage."""
import argparse,csv,io,json,os,platform,re,tempfile,threading,urllib.request,urllib.parse,shutil
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import numpy as np
import pandas as pd
from .db import FEATURES,CLASSES,connect
from .train import train,dump
from .backend import migrate,replay,report,BackendError
from .ui import handler,PAGES

def verify(out,file=None,ollama_model=None):
    out=Path(out).resolve(); out.mkdir(parents=True,exist_ok=False); synthetic=file is None; checks=[]
    def check(name,ok,detail=''):
        checks.append(dict(check=name,status='PASS' if bool(ok) else 'FAIL',detail=str(detail))); print(checks[-1],flush=True)
    with tempfile.TemporaryDirectory() as t:
        root=Path(t); db=root/'verification.sqlite3'; demo=root/'demo.sqlite3'; art=root/'artifacts'; art.mkdir(); e=art/'experiment'
        if synthetic:
            file=root/'SYNTHETIC_VALIDATION.csv'; rng=np.random.default_rng(2026)
            with file.open('w',newline='',encoding='utf-8') as f:
                w=csv.writer(f); w.writerow(FEATURES+['Fault_Type'])
                for j,label in enumerate(CLASSES):
                    for _ in range(40+j*7): w.writerow([*rng.normal(j*.35,1,27),label])
        result=train(file,db,e,quick=False,synthetic=synthetic)
        audit=json.loads((e/'data_audit.json').read_text()); split=pd.read_csv(e/'split_manifest.csv'); n=audit['test_rows']
        check('V01 raw count',audit['raw_rows']==(427 if synthetic else 1941),audit['raw_rows'])
        check('V02 split disjoint',not split.source_row.duplicated().any())
        check('V03 all labels in both sets',all(set(split[split.split==s].label)==set(CLASSES) for s in ('train','test')))
        check('V04 split totals',len(split)==audit['usable_rows']==audit['train_rows']+n)
        check('V05 five-fold CV',result['cv_folds']==5)
        check('V06 CV selection',result['selected_model']==max(result['models'],key=lambda r:r['cv_macro_f1'])['algorithm'])
        check('V07 34 grid candidates',sum(len(pd.read_csv(e/f'{r["algorithm"]}_cv.csv')) for r in result['models'])==34)
        migrate(db); run=next(r['model_run_id'] for r in result['models'] if r['selected'])
        with connect(db) as c:
            check('V08 SQLite integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
            check('V09 foreign keys',not c.execute('PRAGMA foreign_key_check').fetchall())
            check('V10 model runs',c.execute('SELECT count(*) FROM model_runs').fetchone()[0]==3)
            count=c.execute("SELECT count(*) FROM predictions WHERE prediction_kind='holdout'").fetchone()[0]; check('V11 holdout count',count==3*n,count)
            pid,record,score,label=c.execute('SELECT prediction_id,record_id,confidence,predicted_fault FROM predictions WHERE model_run_id=? ORDER BY prediction_id LIMIT 1',(run,)).fetchone()
            before=[tuple(r) for r in c.execute('SELECT model_run_id,accuracy,f1_macro FROM model_runs ORDER BY model_run_id')]
        for r in result['models']:
            name=r['algorithm']; p=pd.read_csv(e/f'{name}_predictions.csv'); cm=pd.read_csv(e/f'{name}_confusion.csv',index_col=0)
            check('V12 '+name+' split manifest',set(p.source_row)==set(split[split.split=='test'].source_row) and len(p)==n)
            check('V13 '+name+' confusion total',int(cm.to_numpy().sum())==n)
            check('V14 '+name+' accuracy recomputation',abs((p.actual==p.predicted).mean()-r['accuracy'])<1e-12)
            check('V15 '+name+' confidence bounds',p.confidence.between(0,1).all())
        rid=replay(db,run,record,art)
        with connect(db) as c:
            r=c.execute('SELECT confidence,prediction_kind,predicted_fault FROM predictions WHERE prediction_id=?',(rid,)).fetchone()
            check('V16 replay consistent',r['prediction_kind']=='replay' and abs(r['confidence']-score)<1e-12 and r['predicted_fault']==label)
            check('V17 holdout and metrics immutable',c.execute("SELECT count(*) FROM predictions WHERE prediction_kind='holdout'").fetchone()[0]==count and before==[tuple(r) for r in c.execute('SELECT model_run_id,accuracy,f1_macro FROM model_runs ORDER BY model_run_id')])
        if synthetic:
            try: report(db,rid,'fixture',lambda *_: (_ for _ in ()).throw(AssertionError('Synthetic request sent'))); blocked=False
            except BackendError: blocked=True
            check('V18 synthetic LLM blocked',blocked)
            # Explicit isolated test fixture, never copied to the operational DB.
            with connect(db) as c: c.execute("UPDATE datasets SET source='TEST_FIXTURE_NOT_UCI'")
        srv=ThreadingHTTPServer(('127.0.0.1',0),handler(db,demo)); thread=threading.Thread(target=srv.serve_forever,daemon=True); thread.start(); base=f'http://127.0.0.1:{srv.server_port}'
        try:
            def get(path):
                with urllib.request.urlopen(base+path,timeout=10) as r: return r.read().decode('utf-8-sig')
            for page in PAGES: check('V19 HTTP '+page,'<h1>' in get(f'/?page={page}&run={run}'))
            exported=list(csv.DictReader(io.StringIO(get(f'/export?run={run}')))); check('V20 CSV export',len(exported)==n+1 and any(r['prediction_kind']=='replay' for r in exported),len(exported))
            token=re.search(r'name="token" value="([^"]+)"',get(f'/?page=predictions&run={run}&prediction={rid}'))[1]
            body=urllib.parse.urlencode({'action':'report','run':run,'prediction':rid,'token':token}).encode()
            def post():
                with urllib.request.urlopen(urllib.request.Request(base+'/action',data=body),timeout=90) as r: return r.read().decode()
            if synthetic:
                def fake(payload,model):
                    check('V21 minimal LLM input',set(payload)=={'predicted_fault','model_confidence','algorithm','manual_review'} and abs(payload['model_confidence']-score)<1e-12)
                    return {'possible_causes':'TEST MOCK: yalnızca sözleşme testi.','solution_suggestion':'TEST MOCK: gerçek LLM önerisi değildir.'}
                with patch('steelai.ui.report',side_effect=lambda d,p:report(d,p,'MOCK_NOT_REAL',fake)): html=post()
                check('V22 mock HTTP report roundtrip','TEST MOCK' in html and 'success' in html); llm_state='MOCK_ONLY'
            elif ollama_model:
                with patch.dict(os.environ,{'STEELAI_OLLAMA_MODEL':ollama_model}): post()
                with connect(db) as c: llm_state=c.execute('SELECT llm_status FROM quality_reports ORDER BY report_id DESC LIMIT 1').fetchone()[0]
                check('V22 real Ollama response',llm_state=='success',llm_state)
            else:
                llm_state='NOT_RUN'; checks.append(dict(check='V22 real Ollama response',status='NOT_RUN',detail='Model adı verilmedi.'))
            with connect(db) as c:
                if synthetic or ollama_model:
                    r=c.execute('SELECT q.*,a.input_sha256 FROM quality_reports q JOIN report_audit a USING(report_id) ORDER BY report_id DESC LIMIT 1').fetchone()
                    check('V23 audit persistence',r is not None and len(r['input_sha256'])==64)
                    dump(out/'report_evidence.json',dict(r)|{'evidence_mode':llm_state})
                check('V24 final foreign keys',not c.execute('PRAGMA foreign_key_check').fetchall())
        finally: srv.shutdown(); srv.server_close(); thread.join()
        for p in e.iterdir():
            if p.suffix in ('.json','.csv','.png'): shutil.copy2(p,out/p.name)
        dump(out/'verification.json',dict(mode='SYNTHETIC_TEST' if synthetic else 'OPERATOR_SUPPLIED_UCI_SHAPED',llm=llm_state,python=platform.python_version(),checks=checks,passed=sum(r['status']=='PASS' for r in checks),failed=sum(r['status']=='FAIL' for r in checks),not_run=sum(r['status']=='NOT_RUN' for r in checks)))
    return checks

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--file',type=Path); p.add_argument('--ollama-model'); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    if a.ollama_model and not a.file: p.error('Gerçek LLM doğrulaması için gerçek veri gerekli.')
    checks=verify(a.output,a.file,a.ollama_model); raise SystemExit(int(any(x['status']=='FAIL' for x in checks)))
if __name__=='__main__': main()
