"""Phase 5: local inference and structured Ollama reports. No fabricated fallback."""
import hashlib, json, math, os, re, urllib.request, urllib.error
from pathlib import Path
from .db import ROOT, DEFAULT_DB, CLASSES, FEATURES, connect, initialize, validate_features, add_prediction, add_report

SCHEMA={'type':'object','properties':{k:{'type':'string','minLength':1,'maxLength':1500} for k in ('possible_causes','solution_suggestion')},'required':['possible_causes','solution_suggestion'],'additionalProperties':False}
PROMPT_VERSION='steelai-tr-v1'
class BackendError(ValueError): pass

def migrate(path):
    initialize(path)
    with connect(path) as c:
        if 'prediction_kind' not in {r[1] for r in c.execute('PRAGMA table_info(predictions)')}:
            c.execute("ALTER TABLE predictions ADD COLUMN prediction_kind TEXT NOT NULL DEFAULT 'holdout' CHECK(prediction_kind IN ('holdout','replay'))")
        c.execute('CREATE INDEX IF NOT EXISTS idx_predictions_kind ON predictions(model_run_id,prediction_kind)')
        c.execute('''CREATE TABLE IF NOT EXISTS report_audit (report_id INTEGER PRIMARY KEY REFERENCES quality_reports(report_id), prompt_version TEXT NOT NULL, input_sha256 TEXT NOT NULL, review_required INTEGER NOT NULL CHECK(review_required IN (0,1)))''')

def replay(db, run_id, record_id, artifact_root=ROOT/'artifacts'):
    """Recompute a stored record; never feed its actual label into the model."""
    with connect(db) as c:
        r=c.execute('SELECT m.*,s.features_json,s.record_id FROM model_runs m JOIN steel_records s ON s.dataset_id=m.dataset_id WHERE m.model_run_id=? AND s.record_id=?',(run_id,record_id)).fetchone()
    if not r: raise BackendError('Kayıt ve model aynı veri setinde bulunamadı.')
    meta=json.loads(r['parameters_json']); root=Path(artifact_root).resolve()
    if not r['model_path'] or not meta.get('artifact_sha256'): raise BackendError('Doğrulanabilir model dosyası yok; Faz 3 eğitimini yeniden çalıştırın.')
    path=Path(r['model_path']); path=(ROOT/path if not path.is_absolute() else path).resolve()
    if not path.is_relative_to(root) or path.suffix!='.joblib' or not path.is_file(): raise BackendError('Yerel model dosyası bulunamadı veya izinli klasör dışında.')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['artifact_sha256']: raise BackendError('Model dosyası özeti eşleşmiyor; yeniden eğitim gerekli.')
    # joblib is executable serialization: only locally trained trusted files are permitted.
    import joblib, pandas as pd
    model=joblib.load(path)
    f=validate_features(json.loads(r['features_json'])); X=pd.DataFrame([f],columns=FEATURES).astype(float)
    label=str(model.predict(X)[0]); prob=model.predict_proba(X)[0]; score=float(prob[list(model.classes_).index(label)])
    if label not in CLASSES or not math.isfinite(score) or not 0<=score<=1: raise BackendError('Geçersiz model çıktısı.')
    with connect(db) as c:
        pid=add_prediction(c,r['dataset_id'],record_id,run_id,label,score)
        c.execute("UPDATE predictions SET prediction_kind='replay' WHERE prediction_id=?",(pid,))
    return pid

def validate_output(value):
    if not isinstance(value,dict) or set(value)!=set(SCHEMA['required']): raise BackendError('LLM yanıtı beklenen JSON şemasına uymuyor.')
    out={}
    for k,v in value.items():
        if not isinstance(v,str) or not v.strip() or len(v)>1500: raise BackendError('LLM alanı boş, çok uzun veya metin değil.')
        out[k]=v.strip()
    return out

def make_input(r):
    # No true label, raw measurements, credentials or user text are sent.
    return {'predicted_fault':r['predicted_fault'],'model_confidence':r['confidence'],'algorithm':r['algorithm'],'manual_review':r['confidence'] is None or r['confidence']<.6}

def ollama_request(payload, model, timeout=240):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,127}',model): raise BackendError('Geçersiz Ollama model adı.')
    system=('Demir-çelik levha üretiminde yüzey kusurlarını değerlendiren bir kalite kontrol uzmanı gibi yaz. Yanıtın tamamı Türkçe olsun. Y Yalnızca verilen tahmin sınıfını kullan. '
            'Gerçek neden bilinmiyor; olası nedenleri hipotez olarak belirt. Güven skoru kalibre edilmiş kesinlik değildir. '
            'Düşük güven varsa insan incelemesini vurgula. Makineye müdahale veya üretime devam kararı verme. '
            'Yalnızca possible_causes ve solution_suggestion alanlarını içeren JSON döndür. Öneriler doğrulama ve inceleme odaklı olsun.')
    body={'model':model,'stream':False,'format':SCHEMA,'options':{'temperature':0.2,'num_predict':600},'messages':[{'role':'system','content':system},{'role':'user','content':json.dumps(payload,ensure_ascii=False,allow_nan=False)}]}
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='POST')
    # Avoid proxy and redirects; keep data on loopback.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=timeout) as res:
        raw=res.read(65537)
        if len(raw)>65536: raise BackendError('LLM yanıtı boyut sınırını aştı.')
    result=json.loads(raw)
    if result.get('done') is not True: raise BackendError('LLM yanıtı tamamlanmadı.')
    return validate_output(json.loads(result['message']['content']))

def report(db,pid,model=None,requester=ollama_request):
    with connect(db) as c:
        r=c.execute('SELECT p.*,m.algorithm,d.source FROM predictions p JOIN model_runs m USING(model_run_id) JOIN datasets d ON d.dataset_id=p.dataset_id WHERE p.prediction_id=?',(pid,)).fetchone()
    if not r: raise BackendError('Tahmin bulunamadı.')
    if r['source']=='SYNTHETIC_TEST': raise BackendError('Sentetik demo için gerçek LLM çağrısı kapalı.')
    payload=make_input(r); digest=hashlib.sha256(json.dumps(payload,sort_keys=True,allow_nan=False).encode()).hexdigest()
    model=model or os.environ.get('STEELAI_OLLAMA_MODEL','').strip(); result=None; err=None
    if not model: status='not_configured'; err='STEELAI_OLLAMA_MODEL tanımlı değil.'
    else:
        try: result=validate_output(requester(payload,model)); status='success'
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            status='error'; err='LLM bağlantısı veya yanıt doğrulaması başarısız: '+type(exc).__name__
    with connect(db) as c:
        rid=add_report(c,pid,status,causes=result['possible_causes'] if result else None,solution=result['solution_suggestion'] if result else None,provider='Ollama' if model else None,model=model or None,error=err)
        c.execute('INSERT INTO report_audit VALUES (?,?,?,?)',(rid,PROMPT_VERSION,digest,int(payload['manual_review'])))
    return rid,status
