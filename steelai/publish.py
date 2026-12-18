"""Generate a shareable, read-only static showcase from the packaged synthetic fixture.
Never reads the operational DB; no server, secrets, executable model or LLM calls.
"""
import argparse, csv, hashlib, html, json, os, re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from contextlib import closing
from unittest.mock import patch
from .ui import DEMO_DB, PAGES, NAMES, readonly, render, context, prediction_rows, esc


def export_site(out, demo_db=DEMO_DB):
    out = Path(out).resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('Yayın dizini boş olmalıdır; mevcut dosyalar silinmez.')
    with closing(readonly(demo_db)) as c:
        sources = c.execute('SELECT dataset_id,source FROM datasets').fetchall()
        if len(sources) != 1 or sources[0]['source'] != 'SYNTHETIC_TEST':
            raise ValueError('Yalnızca tek, sentetik demo veri seti yayımlanabilir.')
        if c.execute('SELECT count(*) FROM quality_reports').fetchone()[0]:
            raise ValueError('Yayınlık demoda kayıtlı LLM raporlarına izin verilmez.')
        d_id = sources[0]['dataset_id']
        _, d, runs, chosen, _ = context(c, {})
        if len(runs) != 3 or {r['algorithm'] for r in runs} != set(NAMES) or chosen is None:
            raise ValueError('Üç modelin sentetik deney kaydı gereklidir.')
        ids = {r['model_run_id'] for r in runs}
        default = chosen['model_run_id']
        def filename(page, rid):
            return 'index.html' if page == 'overview' and rid == default else f'{page}-{rid}.html'
        def replace_anchor(m):
            pre, raw, label = m.groups()
            u = urlsplit(html.unescape(raw)); q = parse_qs(u.query)
            if u.path == '/export':
                return f'<a{pre}href="predictions-{rid}.csv">{label}</a>'
            if u.path == '/' and 'page' in q:
                # Prediction drill-down requires live DB; leave IDs as text.
                if 'prediction' in q: return label
                page = q['page'][0]
                target = int(q.get('run',[rid])[0])
                if page not in PAGES or target not in ids: raise ValueError('Beklenmeyen bağlantı.')
                return f'<a{pre}href="{filename(page,target)}">{label}</a>'
            if raw == '#main': return m.group(0)
            raise ValueError(f'Yayın için desteklenmeyen bağlantı: {raw}')
        out.mkdir(parents=True, exist_ok=True)
        (out/'style.css').write_bytes(Path(__file__).with_name('ui.css').read_bytes())
        with (out/'style.css').open('a',encoding='utf-8') as f:
            f.write('\n.static-note{margin:16px 0;padding:14px;border:1px solid #c58b35;border-radius:10px}.static-switch{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.static-switch a{padding:7px 12px;border:1px solid currentColor;border-radius:7px;text-decoration:none}.static-switch a[aria-current=true]{font-weight:700;background:#dce8f2;color:#173d52}\n')
        for rid in sorted(ids):
            run = next(r for r in runs if r['model_run_id']==rid)
            for page in PAGES:
                with patch.dict(os.environ,{'STEELAI_OLLAMA_MODEL':''}):
                    content = render(c, {'page':[page],'dataset':[str(d_id)],'run':[str(rid)]}, 'demo', '')
                content = re.sub(r'<form\b[^>]*>.*?</form>', '', content, flags=re.S|re.I)
                content = re.sub(r'<div class="modes">.*?</div>', '',content,flags=re.S)
                content = re.sub(r'<div class="selection">.*?</div>', '',content,flags=re.S)
                content = re.sub(r'<a([^>]*?)href="([^"]+)"[^>]*>(.*?)</a>',replace_anchor,content,flags=re.S)
                content = content.replace('href="/style.css"','href="style.css"').replace('Yerel / kontrollü işlem','Statik / salt okunur vitrin').replace('Faz 06 · v0.6.0','Faz 07 · v0.7.0')
                # No local environment or real data displayed on public report page.
                content = content.replace('Ollama modeli: <b>Yapılandırılmadı</b>','Ollama modeli: <b>Statik vitrinde devre dışı</b>')
                content = content.replace('Kusur inceleme ekranından bir tahmin seçin.','Gerçek rapor üretimi yalnızca yerel uygulamada yapılabilir.')
                content = content.replace('CSV indir','Sentetik CSV indir').replace('Güven skoru kalibre edilmiş olasılık değildir. Eşik yalnızca inceleme filtresidir; model değişmez.', 'Güven skoru kalibre edilmiş olasılık değildir. Bu vitrinde inceleme eşiği sabit %60; dinamik filtreler yerel uygulamadadır.')
                switch = '<div class="static-switch" aria-label="Model seçimi">'+''.join(f'<a href="{filename(page,r["model_run_id"])}" aria-current="{str(r["model_run_id"]==rid).lower()}">{esc(NAMES[r["algorithm"]])}</a>' for r in sorted(runs,key=lambda r:r['model_run_id']))+'</div>'
                notice = '<div class="static-note"><b>Yayınlık statik vitrin</b> · Yalnızca sentetik doğrulama kayıtları gösterilir. Canlı tahmin, veri girişi ve LLM çağrısı yoktur. Tam işlevli uygulama bilgisayarda çalıştırılır.</div>'
                content=content.replace('</header>','</header>'+notice+switch,1)
                (out/filename(page,rid)).write_text(content,encoding='utf-8')
            data,n=prediction_rows(c,run,{},10000)
            if n!=len(data): raise ValueError('CSV satır sınırı aşıldı.')
            fields=['prediction_id','record_id','source_row','actual_fault','predicted_fault','confidence','prediction_kind']
            with (out/f'predictions-{rid}.csv').open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f); w.writerow(['data_mode',*fields]); w.writerows([['SYNTHETIC_TEST',*[r[k] for k in fields]] for r in data])
    (out/'.nojekyll').touch()
    audit_site(out)
    manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir()) if p.is_file()}
    (out/'manifest.json').write_text(json.dumps({'version':'0.7.0','mode':'SYNTHETIC_TEST','live_inference':False,'llm_calls':False,'files':manifest},indent=2)+'\n',encoding='utf-8')
    return manifest


def audit_site(out):
    out=Path(out); pages=list(out.glob('*.html'))
    if len(pages)!=18 or not (out/'index.html').is_file(): raise ValueError('18 statik ekran bekleniyor.')
    allowed={'.html','.css','.csv','.json'}
    for p in out.iterdir():
        if not p.is_file() or p.is_symlink() or (p.suffix not in allowed and p.name!='.nojekyll'):
            raise ValueError('İzin verilmeyen yayın dosyası: '+p.name)
    for p in pages:
        s=p.read_text(encoding='utf-8')
        if 'SENTETİK DEMO' not in s or 'Yayınlık statik vitrin' not in s or re.search(r'<(?:form|script|iframe)\b',s,re.I):
            raise ValueError('Statik sayfa güvenlik kontrolü başarısız: '+p.name)
        for raw in re.findall(r'href="([^"]+)"',s):
            raw=html.unescape(raw)
            if raw.startswith('#'): continue
            if '/' in raw or '?' in raw or ':' in raw or not (out/raw).is_file(): raise ValueError(f'Kırık veya harici bağlantı: {p.name}: {raw}')
    for p in out.glob('*.csv'):
        with p.open(encoding='utf-8-sig',newline='') as f:
            rows=list(csv.DictReader(f))
        if not rows or any(r['data_mode']!='SYNTHETIC_TEST' for r in rows): raise ValueError('Sentetik olmayan CSV.')
    return len(pages)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    manifest=export_site(a.output); print(f'18 HTML ekranı; {len(manifest)} dosya doğrulandı. {a.output / "index.html"}')
if __name__=='__main__': main()
