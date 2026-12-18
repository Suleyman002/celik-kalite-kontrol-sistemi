"""SteelAI local web console with controlled report and replay actions."""
import argparse, csv, html, io, json, sqlite3, webbrowser, secrets, os, hmac, threading
from collections import Counter
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath
from urllib.parse import parse_qs, urlencode, urlsplit
from .db import ROOT, DEFAULT_DB, CLASSES, FEATURES, initialize

from .backend import migrate, replay, report, BackendError

DEMO_DB=ROOT/'data'/'demo_synthetic.sqlite3'
PAGES={'overview':'Genel bakış','data':'Veri kalitesi','models':'Model laboratuvarı','predictions':'Kusur inceleme','reports':'LLM raporları','architecture':'Sistem mimarisi'}
NAMES={'LogisticRegression':'Lojistik Regresyon','DecisionTree':'Karar Ağacı','RandomForest':'Random Forest'}

def esc(x): return html.escape(str(x if x is not None else '—'),quote=True)
def pct(x): return '—' if x is None else f'{float(x)*100:.1f}%'
def num(x): return f'{x:,}'.replace(',','.') if isinstance(x,int) else esc(x)
def href(page, **kwargs): return '/?'+urlencode({'page':page,**{k:v for k,v in kwargs.items() if v is not None and v!=''}})
def link(page,label,**kwargs): return f'<a href="{esc(href(page,**kwargs))}">{esc(label)}</a>'
def query_one(q,k,default=''): return q.get(k,[default])[0]
def positive(value):
    try: return int(value) if 0<int(value)<2**63 else None
    except (TypeError,ValueError): return None

def rows(c,sql,args=()): return [dict(r) for r in c.execute(sql,args)]
def one(c,sql,args=()): return dict(r) if (r:=c.execute(sql,args).fetchone()) else None
def readonly(path):
    c=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=5); c.row_factory=sqlite3.Row; c.execute('PRAGMA query_only=ON'); return c

def experiment_key(r):
    p=r.get('model_path')
    if not p: return f"run:{r['model_run_id']}"
    return str(p).replace('\\','/').rsplit('/',1)[0] if '/' in str(p).replace('\\','/') else f"run:{r['model_run_id']}"

def params(r):
    try: return json.loads(r['parameters_json'])
    except (ValueError,TypeError): return {}

def context(c,q):
    datasets=rows(c,'SELECT * FROM datasets ORDER BY dataset_id DESC')
    did=positive(query_one(q,'dataset'))
    d=next((d for d in datasets if d['dataset_id']==did),datasets[0] if datasets and did is None else None)
    runs=rows(c,'SELECT * FROM model_runs WHERE dataset_id=? ORDER BY model_run_id DESC',(d['dataset_id'],)) if d else []
    groups={}
    for r in runs: groups.setdefault(experiment_key(r),[]).append(r)
    rid=positive(query_one(q,'run'))
    chosen=next((r for r in runs if r['model_run_id']==rid),None)
    if rid is None and runs:
        latest=next(iter(groups.values())); chosen=next((r for r in latest if params(r).get('selected')),latest[0])
    group=groups.get(experiment_key(chosen),[]) if chosen else []
    return datasets,d,runs,chosen,group

def stat(label,value,detail=''): return f'<div class="stat"><div class="eyebrow">{esc(label)}</div><strong>{esc(value)}</strong><small>{esc(detail)}</small></div>'
def stats(*s): return '<div class="stats">'+''.join(s)+'</div>'
def panel(title,body,sub=''): return f'<section class="panel"><h2>{esc(title)}</h2>{f"<p class=muted>{esc(sub)}</p>" if sub else ""}{body}</section>'
def table(headers,data):
    return '<div class="tablewrap"><table><thead><tr>'+''.join(f'<th scope="col">{esc(h)}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in data)+'</tbody></table></div>'
def empty(msg): return '<div class="empty"><span class="empty-icon">◎</span><strong>'+esc(msg)+'</strong></div>'
def bars(data,percent=False):
    if not data: return empty('Gösterilecek veri yok.')
    maxv=1 if percent else max((v for _,v in data if v is not None),default=1) or 1
    return '<div class="bars">'+''.join(f'<div class="barrow"><span>{esc(k)}</span><div class="track"><div class="fill" style="width:{max(0,min(100,(v or 0)/maxv*100)):.2f}%"></div></div><b>{pct(v) if percent else num(v)}</b></div>' for k,v in data)+'</div>'
def select(name,label,opts,value): return f'<label>{esc(label)}<select name="{esc(name)}">'+''.join(f'<option value="{esc(k)}"'+(' selected' if str(k)==str(value) else '')+f'>{esc(v)}</option>' for k,v in opts)+'</select></label>'
def hidden(k,v): return f'<input type="hidden" name="{esc(k)}" value="{esc(v)}">'
def form(page,mode,d,run,fields,button='Uygula'):
    return '<form class="filters" method="get" action="/">'+hidden('page',page)+hidden('mode',mode)+(hidden('dataset',d['dataset_id']) if d else '')+(hidden('run',run['model_run_id']) if run else '')+fields+f'<button>{esc(button)}</button></form>'
def pred_filters(q):
    fault=query_one(q,'fault'); status=query_one(q,'status','all'); threshold=query_one(q,'threshold','60')
    try: threshold=max(0,min(100,int(threshold)))
    except ValueError: threshold=60
    return fault if fault in CLASSES else '',status if status in ('all','wrong','review','correct') else 'all',threshold

def prediction_rows(c,run,q,limit=200):
    if not run: return [],0
    fault,status,threshold=pred_filters(q)
    cond=['p.model_run_id=?']; args=[run['model_run_id']]
    if fault: cond.append('p.predicted_fault=?'); args.append(fault)
    if status=='wrong': cond.append('p.predicted_fault<>s.actual_fault')
    if status=='correct': cond.append('p.predicted_fault=s.actual_fault')
    if status=='review': cond.append('(p.confidence IS NULL OR p.confidence<?)'); args.append(threshold/100)
    base=' FROM predictions p JOIN steel_records s USING(record_id) WHERE '+' AND '.join(cond)
    n=c.execute('SELECT count(*)'+base,args).fetchone()[0]
    return rows(c,'SELECT p.prediction_id,p.record_id,s.source_row,s.actual_fault,p.predicted_fault,p.confidence,p.prediction_kind'+base+' ORDER BY p.confidence IS NOT NULL,p.confidence,p.prediction_id LIMIT ?',(*args,limit)),n

def overview(c,d,run,group,mode):
    if not d: return stats(stat('Veri seti','—','Henüz veri aktarılmadı'),stat('Model deneyleri','—','Eğitim bekleniyor'),stat('Test doğruluğu','—','Ölçüm yok'),stat('LLM raporu','—','Bağlantı bekleniyor'))+panel('İlk çalıştırma',empty('Gerçek veri ve eğitim sonucu henüz yok.')+'<p>Önce <code>CALISTIR_FAZ03.bat</code> ile veri aktarımı ve model eğitimi yap. Arayüz sonuçları veri tabanından otomatik okur. Alternatif olarak, üst menüden sentetik demoyu açabilirsin.</p>')
    did=d['dataset_id']; n=c.execute('SELECT count(*) FROM model_runs WHERE dataset_id=?',(did,)).fetchone()[0]; reports=c.execute('SELECT count(*) FROM quality_reports q JOIN predictions p USING(prediction_id) WHERE p.dataset_id=? AND q.llm_status=\'success\'',(did,)).fetchone()[0]
    dist=rows(c,'SELECT actual_fault,count(*) n FROM steel_records WHERE dataset_id=? GROUP BY actual_fault',(did,))
    out=stats(stat('Ham kayıt',num(d['row_count']),'27 sayısal özellik'),stat('Model deneyleri',n,'Bu veri setindeki çalışmalar'),stat('Test Accuracy',pct(run['accuracy']) if run else '—',NAMES.get(run['algorithm'],'') if run else 'Eğitim bekleniyor'),stat('LLM raporu',reports,'Başarılı gerçek çağrılar'))
    out+='<div class="two">'+panel('Kusur sınıfı dağılımı',bars([(k,next((r['n'] for r in dist if r['actual_fault']==k),0)) for k in CLASSES]),'Ham kayıtlar · eğitim/test ayrımından önce')+panel('Deney karşılaştırması',bars([(NAMES.get(r['algorithm'],r['algorithm']),r['cv_macro_f1']) for r in group],True),'Seçim ölçütü: eğitim çapraz doğrulaması Macro-F1')+'</div>'
    out+=panel('Operasyon akışı','<div class="steps"><span>01 · Veri doğrulama</span><span>02 · Modelleme</span><span>03 · Kusur inceleme</span><span>04 · LLM raporu</span></div><p class="muted">Model skoru kesinlik değildir. Operatör doğrulaması gerekir. LLM raporları yerel bağlantı gerektirir.</p>')
    return out

def data_page(c,d):
    if not d: return panel('Veri kalitesi',empty('Önce veri seti içe aktarılmalı.'))
    recs=rows(c,'SELECT features_json,actual_fault FROM steel_records WHERE dataset_id=?',(d['dataset_id'],)); missing=Counter(); unique=set(); counts=Counter()
    for r in recs:
        f=json.loads(r['features_json']); missing.update(k for k in FEATURES if f.get(k) is None); unique.add(tuple(f.get(k) for k in FEATURES)); counts[r['actual_fault']]+=1
    out=stats(stat('Kayıt',num(len(recs)),'Veri tabanından okunan'),stat('Eksik hücre',num(sum(missing.values())),'Ham veri'),stat('Tekrar sayısı',num(len(recs)-len(unique)),'Aynı 27 özellik'),stat('Sınıf',len(counts),'7 beklenen sınıf'))
    out+='<div class="two">'+panel('Sınıf dağılımı',bars([(k,counts[k]) for k in CLASSES]))+panel('Veri kaynağı',f'<dl><dt>Dosya</dt><dd>{esc(d["name"])}</dd><dt>Kaynak beyanı</dt><dd>{esc(d["source"])}</dd><dt>SHA-256</dt><dd class="hash">{esc(d["sha256"])}</dd><dt>Aktarım</dt><dd>{esc(d["imported_at"])}</dd></dl><p class="muted">Dosya özeti tekrarı izler; tek başına kaynağın özgünlüğünü kanıtlamaz.</p>')+'</div>'
    out+=panel('Özellik denetimi',table(['Özellik','Eksik hücre','Doluluk'],[[esc(k),num(missing[k]),pct(1-missing[k]/len(recs)) if recs else '—'] for k in FEATURES]))
    return out

def models_page(c,run,group):
    if not run: return panel('Model laboratuvarı',empty('Henüz model eğitimi yapılmadı.'))
    out=panel('Aynı deneyde model karşılaştırması',table(['Algoritma','CV Macro-F1','Test Accuracy','Test Precision','Test Recall','Test Macro-F1'],[[esc(NAMES.get(r['algorithm'],r['algorithm']))+(' <span class="tag">CV seçimi</span>' if params(r).get('selected') else ''),*[pct(r[k]) for k in ('cv_macro_f1','accuracy','precision_macro','recall_macro','f1_macro')]] for r in sorted(group,key=lambda r:r['algorithm'])]),'Test verisi model seçimine dahil edilmez. Hedef: Accuracy ≥ %80; sonuç garantisi değildir.')
    rr=rows(c,"SELECT s.actual_fault,p.predicted_fault,count(*) n FROM predictions p JOIN steel_records s USING(record_id) WHERE p.model_run_id=? AND p.prediction_kind='holdout' GROUP BY s.actual_fault,p.predicted_fault",(run['model_run_id'],)); cm={(r['actual_fault'],r['predicted_fault']):r['n'] for r in rr}; mx=max(cm.values(),default=1)
    matrix=table(['Gerçek ↓ / Tahmin →',*CLASSES],[[esc(a),*[f'<span class="cell" style="--heat:{cm.get((a,b),0)/mx:.2f}">{cm.get((a,b),0)}</span>' for b in CLASSES]] for a in CLASSES]) if rr else empty('Tahmin kaydı bulunmuyor.')
    per=[]
    for a in CLASSES:
        tp=cm.get((a,a),0); support=sum(cm.get((a,b),0) for b in CLASSES); predicted=sum(cm.get((b,a),0) for b in CLASSES); p=tp/predicted if predicted else 0; r=tp/support if support else 0
        per.append([esc(a),num(support),pct(p),pct(r),pct(2*p*r/(p+r) if p+r else 0)])
    out+=panel('Karışıklık matrisi · '+NAMES.get(run['algorithm'],run['algorithm']),matrix,'Satır = gerçek sınıf; sütun = tahmin. Köşegen doğru tahminleri gösterir.')
    out+='<div class="two">'+panel('Sınıf bazlı performans',table(['Kusur','Destek','Precision','Recall','F1'],per) if rr else empty('Tahmin yok.'))+panel('Deney parametreleri',f'<dl><dt>Deney ID</dt><dd>{run["model_run_id"]}</dd><dt>Split seed</dt><dd>{run["split_seed"]}</dd><dt>Model parametreleri</dt><dd><pre>{esc(json.dumps(params(run),ensure_ascii=False,indent=2))}</pre></dd></dl>')+'</div>'
    return out

def predictions_page(c,d,run,mode,q,token=""):
    if not run: return panel('Kusur inceleme',empty('Test tahminleri henüz üretilmedi.'))
    fault,status,threshold=pred_filters(q); pred,n=prediction_rows(c,run,q)
    f=select('fault','Tahmin sınıfı',[('','Tümü'),*[(k,k) for k in CLASSES]],fault)+select('status','İnceleme durumu',[('all','Tümü'),('review','Düşük güven / belirsiz'),('wrong','Yanlış tahmin'),('correct','Doğru tahmin')],status)+f'<label>Güven eşiği (%)<input type="number" name="threshold" min="0" max="100" value="{threshold}"></label>'
    url='/export?'+urlencode(dict(mode=mode,dataset=d['dataset_id'],run=run['model_run_id'],fault=fault,status=status,threshold=threshold))
    out=panel('Tahmin kayıtları',form('predictions',mode,d,run,f)+f'<div class="toolbar"><span>{len(pred)} / {n} kayıt · düşük güven önce</span><a class="button secondary" href="{esc(url)}">CSV indir</a></div>'+ (table(['ID','Kaynak satır','Gerçek','Tahmin','Güven','Tür','Durum'],[[link('predictions',r['prediction_id'],mode=mode,dataset=d['dataset_id'],run=run['model_run_id'],fault=fault,status=status,threshold=threshold,prediction=r['prediction_id']),num(r['source_row']),esc(r['actual_fault']),esc(r['predicted_fault']),pct(r['confidence']),esc('Bağımsız test' if r['prediction_kind']=='holdout' else 'Yeniden tahmin'),'<span class="tag warning">İncele</span>' if r['confidence'] is None or r['confidence']<threshold/100 else '<span class="tag">Eşik üstü</span>'] for r in pred]) if pred else empty('Filtreye uygun kayıt yok.')),'Güven skoru kalibre edilmiş olasılık değildir. Eşik yalnızca inceleme filtresidir; model değişmez.')
    pid=positive(query_one(q,'prediction'))
    if pid:
        r=one(c,'SELECT p.*,s.actual_fault,s.features_json,s.source_row FROM predictions p JOIN steel_records s USING(record_id) WHERE p.prediction_id=? AND p.model_run_id=?',(pid,run['model_run_id']))
        if r:
            features=json.loads(r['features_json']); out+=panel(f'Tahmin #{pid} · ayrıntı',stats(stat('Gerçek sınıf',r['actual_fault']),stat('Tahmin',r['predicted_fault']),stat('Model skoru',pct(r['confidence'])))+table(['Girdi özelliği','Ham değer'],[[esc(k),esc(features.get(k))] for k in FEATURES])+f'<p>{link("reports","Bu tahminin LLM raporlarını incele",mode=mode,dataset=d["dataset_id"],run=run["model_run_id"],prediction=pid)}</p>')
            if mode=='real' and d['source']!='SYNTHETIC_TEST' and token:
                out+=panel('İşlem merkezi',post_form('replay',token,run['model_run_id'],pid,'Model ile yeniden tahmin et')+post_form('report',token,run['model_run_id'],pid,'LLM raporu oluştur'), 'Yeniden tahmin, bağımsız test metriklerine eklenmez. LLM yerel Ollama üzerinden çağrılır; kurulum yoksa hata durumu kaydedilir.')
        else: out+=panel('Tahmin ayrıntısı',empty('Seçilen tahmin bu deneyde bulunamadı.'))
    return out

def post_form(action,token,run,pid,label):
    return '<form method="post" action="/action" class="filters">'+hidden('action',action)+hidden('token',token)+hidden('run',run)+hidden('prediction',pid)+f'<button>{esc(label)}</button></form>'

def reports_page(c,run,q,mode='real',token=''):
    if not run: return panel('LLM raporları',empty('Önce model tahmini gerekli.'))
    pid=positive(query_one(q,'prediction')); args=[run['model_run_id']]; where=' WHERE model_run_id=?'
    if pid: where+=' AND prediction_id=?'; args.append(pid)
    rr=rows(c,'SELECT * FROM (SELECT v.*,q.error_message,a.prompt_version,a.input_sha256,a.review_required FROM v_quality_history v JOIN quality_reports q USING(report_id) LEFT JOIN report_audit a USING(report_id))'+where+' ORDER BY report_id DESC LIMIT 100',args)
    controls=panel('LLM bağlantısı', '<p>Ollama modeli: <b>'+esc(os.environ.get('STEELAI_OLLAMA_MODEL') or 'Yapılandırılmadı')+'</b></p><p class="muted">Modelin çalışıyor olması gerçek çağrıda doğrulanır. Sentetik modda çağrı yapılmaz.</p>'+ (post_form('report',token,run['model_run_id'],pid,'LLM raporu oluştur') if pid and mode=='real' and token and one(c, 'SELECT p.prediction_id FROM predictions p JOIN datasets d USING(dataset_id) WHERE p.prediction_id=? AND p.model_run_id=? AND d.source<>?', (pid,run['model_run_id'],'SYNTHETIC_TEST')) else '<p>Kusur inceleme ekranından bir tahmin seçin.</p>'))
    if not rr: return controls+panel('LLM raporları',empty('Bu seçimde kayıtlı LLM raporu yok.')+'<p>Gerçek API yanıtı olmadan neden veya çözüm önerisi uydurulmaz.</p>')
    return controls+''.join(panel(f'Rapor #{r["report_id"]} · Tahmin #{r["prediction_id"]}',f'<dl><dt>Durum</dt><dd>{esc(r["llm_status"])}</dd><dt>Hata türü</dt><dd>{esc(r["predicted_fault"])}</dd><dt>İstatistiksel güven</dt><dd>{pct(r["confidence"])}</dd><dt>Olası nedenler</dt><dd>{esc(r["possible_causes"])}</dd><dt>Çözüm önerisi</dt><dd>{esc(r["solution_suggestion"])}</dd><dt>Model / sağlayıcı</dt><dd>{esc(r["llm_model"])} / {esc(r["llm_provider"])}</dd><dt>Tarih</dt><dd>{esc(r["created_at"])}</dd><dt>Hata bilgisi</dt><dd>{esc(r["error_message"])}</dd><dt>Prompt sürümü</dt><dd>{esc(r["prompt_version"])}</dd><dt>Girdi özeti</dt><dd class="hash">{esc(r["input_sha256"])}</dd><dt>Öncelikli insan incelemesi</dt><dd>{esc("Evet" if r["review_required"]==1 else "Hayır" if r["review_required"]==0 else "—")}</dd></dl><p class="muted">LLM önerileri operatör doğrulaması gerektirir.</p>') for r in rr)

def architecture():
    return panel('Sistem katmanları','<div class="architecture">'+''.join(f'<div><b>{esc(t)}</b><p>{esc(s)}</p></div>' for t,s in [('01 · Veri kaynağı','UCI Steel Plates Faults · 27 sayısal girdi, 7 sınıf'),('02 · Veri mühendisliği','Şema doğrulama, stratified split, eğitim içinde preprocessing'),('03 · Model laboratuvarı','LR, DT, RF · CV Macro-F1 seçimi · bağımsız test'),('04 · Saklama','SQLite · deney ve tahmin geçmişi · PK/FK bütünlüğü'),('05 · Sunum','Python HTTP · kontrollü POST · filtre ve CSV'),('06 · LLM / deployment','Ollama HTTP · JSON doğrulama · audit kaydı')])+'</div>')+panel('Teknik kararlar','<p>Arayüz SQLite üzerinden tahminleri okur; yeniden tahmin için yalnızca yerel eğitimle üretilmiş, özeti doğrulanmış model dosyalarını açar. Rapor servisi model güvenini değiştirmez. Yeniden tahminler test ölçümlerinden ayrılır.</p><p>FR-01–FR-12 gereksinimleri korunur; UI ek sunum katmanıdır. SQLite dosyası lokal kalır. İnternet üzerinden doğrudan yayın için bu yerel HTTP sunucusu kullanılmamalıdır.</p>')

def render(c,q,mode='real',token=''):
    page=query_one(q,'page','overview'); page=page if page in PAGES else 'overview'
    datasets,d,runs,run,group=context(c,q)
    ids={'mode':mode,'dataset':d['dataset_id'] if d else None,'run':run['model_run_id'] if run else None}
    nav=''.join(f'<a class="nav {"active" if page==k else ""}" {"aria-current=page" if page==k else ""} href="{esc(href(k,**ids))}"><span class="navnum">0{i+1}</span>{esc(v)}</a>' for i,(k,v) in enumerate(PAGES.items()))
    dsform='<form class="filters" action="/" method="get">'+hidden('page',page)+hidden('mode',mode)+select('dataset','Veri seti',[(x['dataset_id'],f"#{x['dataset_id']} · {x['name']}") for x in datasets],d['dataset_id'] if d else '')+'<button>Veri setini aç</button></form>' if datasets else ''
    runform='<form class="filters" action="/" method="get">'+hidden('page',page)+hidden('mode',mode)+hidden('dataset',d['dataset_id'])+select('run','Model deneyi',[(r['model_run_id'],f"#{r['model_run_id']} · {NAMES.get(r['algorithm'],r['algorithm'])} · {r['trained_at']}") for r in runs],run['model_run_id'] if run else '')+'<button>Deneyi aç</button></form>' if d and runs else ''
    demo=mode=='demo' or (d and d['source']=='SYNTHETIC_TEST')
    banner='<div class="notice warn" role="status"><b>SENTETİK DEMO</b> · Bu ekran gerçek UCI sonuçları değildir. Değerler yalnızca arayüz ve teknik akış testi içindir.</div>' if demo else '<div class="notice" role="status"><b>GERÇEK VERİ MODU</b> · '+('Kaynak kullanıcı beyanına dayanır; dosya özeti saklanır.' if d else 'Henüz veri / model sonucu yok.')+'</div>'
    body={'overview':lambda:overview(c,d,run,group,mode),'data':lambda:data_page(c,d),'models':lambda:models_page(c,run,group),'predictions':lambda:predictions_page(c,d,run,mode,q,token),'reports':lambda:reports_page(c,run,q,mode,token),'architecture':architecture}[page]()
    return f'''<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SteelAI · {esc(PAGES[page])}</title><link rel="stylesheet" href="/style.css"></head><body><a class="skip" href="#main">İçeriğe geç</a><aside><div class="brand"><div class="logo">S<span>·</span></div><div><b>SteelAI</b><small>QUALITY INTELLIGENCE</small></div></div><div class="side-label">ÇALIŞMA ALANI</div><nav>{nav}</nav><div class="sidefoot"><span class="dot"></span> Yerel / kontrollü işlem<br><small>Faz 07 · v0.7.0</small></div></aside><main id="main"><header><div><div class="eyebrow">VERİ MADENCİLİĞİ VE İŞ ZEKÂSI / STEELAI</div><h1>{esc(PAGES[page])}</h1><p>Demir-çelik yüzey kusurları · model deneyleri ve karar desteği</p></div><div class="modes"><a class="button {'selected' if mode=='real' else 'secondary'}" href="{href(page,mode='real')}">Gerçek veri</a><a class="button {'selected' if mode=='demo' else 'secondary'}" href="{href(page,mode='demo')}">Sentetik demo</a></div></header>{banner}<div class="selection">{dsform}{runform}</div>{body}<footer>İstanbul Medipol Üniversitesi · Akademik prototip · Üretim hattında kullanım için doğrulanmamıştır.</footer></main></body></html>'''

def handler(real_db=DEFAULT_DB,demo_db=DEMO_DB):
    for path in (real_db,demo_db): migrate(path)
    token=secrets.token_urlsafe(32)
    action_lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def respond(self,status,body,ctype='text/html; charset=utf-8',download=False):
            raw=body.encode('utf-8') if isinstance(body,str) else body
            self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'self' 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            if download: self.send_header('Content-Disposition','attachment; filename="steelai_predictions.csv"')
            self.end_headers(); self.wfile.write(raw)
        def do_POST(self):
            if self.path!='/action': return self.respond(404,'Bulunamadı','text/plain; charset=utf-8')
            host=self.headers.get('Host',''); allowed={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            if host not in allowed or (self.headers.get('Origin') and self.headers['Origin']!='http://'+host): return self.respond(403,'Yerel istek gerekli.','text/plain; charset=utf-8')
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=4096 or self.headers.get_content_type()!='application/x-www-form-urlencoded': raise ValueError('İstek biçimi geçersiz.')
                q=parse_qs(self.rfile.read(size).decode('utf-8'),max_num_fields=8)
                if not hmac.compare_digest(query_one(q,'token'),token): return self.respond(403,'İstek doğrulaması başarısız.','text/plain; charset=utf-8')
                pid=positive(query_one(q,'prediction')); run=positive(query_one(q,'run')); action=query_one(q,'action')
                if not pid or not run or action not in ('report','replay'): raise ValueError('Geçersiz işlem.')
                with closing(readonly(real_db)) as c:
                    r=one(c,'SELECT p.*,d.source FROM predictions p JOIN datasets d USING(dataset_id) WHERE p.prediction_id=? AND p.model_run_id=?',(pid,run))
                if not r or r['source']=='SYNTHETIC_TEST': raise ValueError('Gerçek veri tahmini gerekli.')
                if not action_lock.acquire(blocking=False): return self.respond(429,'Başka bir işlem sürüyor.','text/plain; charset=utf-8')
                try:
                    if action=='replay': pid=replay(real_db,run,r['record_id']); page='predictions'
                    else: report(real_db,pid); page='reports'
                finally: action_lock.release()
                self.send_response(303); self.send_header('Location',href(page,mode='real',dataset=r['dataset_id'],run=run,prediction=pid)); self.send_header('Cache-Control','no-store'); self.end_headers()
            except (ValueError,sqlite3.Error,UnicodeError,OSError,ImportError,RuntimeError) as e:
                self.respond(400,'<html lang="tr"><meta charset="utf-8"><p>'+esc(str(e))+'</p><a href="/">Ana sayfa</a></html>')
        def do_GET(self):
            if self.headers.get('Host','') not in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}: return self.respond(403,'Yerel istek gerekli.','text/plain; charset=utf-8')
            u=urlsplit(self.path); q=parse_qs(u.query); mode='demo' if query_one(q,'mode')=='demo' else 'real'
            if u.path=='/style.css': return self.respond(200,Path(__file__).with_name('ui.css').read_bytes(),'text/css; charset=utf-8')
            if u.path not in ('/','/export'): return self.respond(404,'Bulunamadı','text/plain; charset=utf-8')
            try:
                c=readonly(demo_db if mode=='demo' else real_db)
                try:
                    if u.path=='/': return self.respond(200,render(c,q,mode,token))
                    _,d,_,run,_=context(c,q); data,n=prediction_rows(c,run,q,10000)
                    if not run: return self.respond(400,'Geçerli model deneyi seçin.','text/plain; charset=utf-8')
                    if n>10000: return self.respond(400,'10.000 kayıt sınırını aşan sonuçları filtreleyin.','text/plain; charset=utf-8')
                    s=io.StringIO(); w=csv.writer(s); fields=['prediction_id','record_id','source_row','actual_fault','predicted_fault','confidence','prediction_kind']; w.writerow(['data_mode','dataset_id','model_run_id',*fields]); w.writerows([['SYNTHETIC_TEST' if mode=='demo' or d['source']=='SYNTHETIC_TEST' else 'OPERATOR_INPUT',d['dataset_id'],run['model_run_id'],*[r[k] for k in fields]] for r in data]); return self.respond(200,'\ufeff'+s.getvalue(),'text/csv; charset=utf-8',True)
                finally: c.close()
            except (sqlite3.Error,ValueError,TypeError,KeyError) as e:
                print(f'UI error: {e}'); return self.respond(503,'Veri tabanı okunamadı. Yerel terminali ve dosyaları kontrol edin.','text/plain; charset=utf-8')
    return Handler

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8765); p.add_argument('--db',type=Path,default=DEFAULT_DB); p.add_argument('--demo-db',type=Path,default=DEMO_DB); p.add_argument('--no-browser',action='store_true'); a=p.parse_args()
    if not a.db.exists(): initialize(a.db)
    if not a.demo_db.exists(): initialize(a.demo_db)
    server=ThreadingHTTPServer(('127.0.0.1',a.port),handler(a.db,a.demo_db)); url=f'http://127.0.0.1:{a.port}/'; print('SteelAI:',url,flush=True)
    if not a.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
