"""Read-only local readiness report. Missing real experiments are NOT_RUN, not PASS."""
import argparse, importlib.metadata, json, os, platform, socket, sqlite3, urllib.request
from pathlib import Path
from contextlib import closing
from .db import ROOT, DEFAULT_DB
from .ui import DEMO_DB, readonly


def inspect(real_db=DEFAULT_DB,demo_db=DEMO_DB,port=8765,probe_ollama=False):
    checks=[]
    def add(name,status,detail): checks.append(dict(name=name,status=status,detail=detail))
    add('Python','PASS' if platform.python_version_tuple()[:2]==('3','13') else 'WARN',platform.python_version())
    for line in (ROOT/'requirements.txt').read_text().splitlines():
        if not line.strip(): continue
        name,expected=line.split('==')
        try: actual=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: actual='missing'
        add(name,'PASS' if actual==expected else 'FAIL',f'{actual}; expected {expected}')
    for mode,path in [('demo',demo_db),('operational',real_db)]:
        if not Path(path).exists():
            add(mode+' database','FAIL' if mode=='demo' else 'NOT_RUN','Not initialized'); continue
        try:
            with closing(readonly(path)) as c:
                ok=c.execute('PRAGMA integrity_check').fetchone()[0]=='ok' and not c.execute('PRAGMA foreign_key_check').fetchall()
                add(mode+' database','PASS' if ok else 'FAIL','Integrity and foreign keys')
                runs=c.execute('SELECT count(*) FROM model_runs').fetchone()[0]
                if mode=='operational': add('operational model runs','WARN' if runs else 'NOT_RUN',f'{runs} stored; provenance and experimental quality not established by this check')
        except sqlite3.Error as e: add(mode+' database','FAIL',type(e).__name__)
    with socket.socket() as s:
        try: s.bind(('127.0.0.1',port)); add('local port','PASS',f'{port} available at check time')
        except OSError: add('local port','WARN',f'{port} in use; may be running already')
    model=os.environ.get('STEELAI_OLLAMA_MODEL','').strip()
    if not probe_ollama or not model: add('Ollama','NOT_RUN','No requested probe or no configured model')
    else:
        try:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open('http://127.0.0.1:11434/api/tags',timeout=3) as res: result=json.loads(res.read(1_000_000))
            available=any(x.get('name')==model or x.get('model')==model for x in result.get('models',[]))
            add('Ollama','PASS' if available else 'WARN','Model list only; generation not tested')
        except (OSError,ValueError,TypeError,AttributeError): add('Ollama','WARN','Local service unavailable or invalid response')
    return checks


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--port',type=int,default=8765); p.add_argument('--probe-ollama',action='store_true'); p.add_argument('--output',type=Path); a=p.parse_args()
    result=inspect(port=a.port,probe_ollama=a.probe_ollama); data=json.dumps(result,ensure_ascii=False,indent=2)
    print(data)
    if a.output: a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(data+'\n',encoding='utf-8')
    raise SystemExit(int(any(c['status']=='FAIL' for c in result)))
if __name__=='__main__': main()
