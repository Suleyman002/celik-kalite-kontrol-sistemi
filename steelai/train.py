"""Train reproducible multiclass classifiers; select on training CV, never on holdout."""
import argparse, hashlib, json, platform, time, uuid
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report, log_loss)
from sklearn.model_selection import train_test_split, StratifiedKFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from .db import (ROOT, DEFAULT_DB, FEATURES, CLASSES, connect, initialize, insert_dataset,
                 add_run, add_prediction)
from .import_data import parse, SOURCE

SEED=42

def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False),encoding='utf-8')

def prepare(records):
    frame=pd.DataFrame([dict(x, _source_row=i, _label=y) for i,x,y in records])
    frame[FEATURES]=frame[FEATURES].astype(float)
    # Exact feature duplicates must not cross the split. Reject ambiguous labels.
    conflicts=frame.groupby(FEATURES,dropna=False)['_label'].nunique()
    if (conflicts>1).any():
        raise ValueError('Aynı özelliklere sahip farklı etiketli kayıtlar: veri kaynağını inceleyin.')
    clean=frame.drop_duplicates(FEATURES,keep='first').reset_index(drop=True)
    if set(clean['_label']) != set(CLASSES): raise ValueError('Yedi sınıfın tamamı gerekli.')
    if clean[FEATURES].isna().all().any(): raise ValueError('Tamamen eksik özellik var.')
    return clean, {'raw_rows':len(frame),'usable_rows':len(clean),'duplicates_removed':len(frame)-len(clean),
        'missing_cells':int(frame[FEATURES].isna().sum().sum()),'missing_by_feature':{k:int(v) for k,v in frame[FEATURES].isna().sum().items()},
        'class_counts':{k:int(v) for k,v in clean['_label'].value_counts().items()}}

def specs(seed=SEED,quick=False):
    # class_weight is a valid alternative to SMOTE (FR-05). Avoid synthetic fractional steel flags.
    weights=[None,'balanced']
    return {
        'LogisticRegression':(Pipeline([('imputer',SimpleImputer(strategy='median',keep_empty_features=True)),('scale',StandardScaler()),('model',LogisticRegression(max_iter=3000,random_state=seed))]),{'model__C':[0.1,1,10] if not quick else [1],'model__class_weight':weights}),
        'DecisionTree':(Pipeline([('imputer',SimpleImputer(strategy='median',keep_empty_features=True)),('model',DecisionTreeClassifier(random_state=seed))]),{'model__max_depth':[5,10,None] if not quick else [5,None],'model__min_samples_leaf':[1,4] if not quick else [1],'model__class_weight':weights}),
        'RandomForest':(Pipeline([('imputer',SimpleImputer(strategy='median',keep_empty_features=True)),('model',RandomForestClassifier(n_estimators=160 if not quick else 24,random_state=seed,n_jobs=1))]),{'model__max_depth':[12,None] if not quick else [None],'model__min_samples_leaf':[1,3] if not quick else [1],'model__max_features':['sqrt',0.7] if not quick else ['sqrt'],'model__class_weight':weights})}

def metrics(y,p):
    return {'accuracy':float(accuracy_score(y,p)),'precision_macro':float(precision_score(y,p,average='macro',zero_division=0)),
        'recall_macro':float(recall_score(y,p,average='macro',zero_division=0)), 'f1_macro':float(f1_score(y,p,average='macro',zero_division=0))}

def train(file,db_path,output,seed=SEED,quick=False,synthetic=False):
    file,db_path,output=map(Path,(file,db_path,output)); digest,records=parse(file)
    frame,audit=prepare(records)
    if not synthetic and len(records)!=1941: raise ValueError('Resmi UCI veri seti için 1941 ham kayıt beklenir. Sentetik deney ayrı yürütülmelidir.')
    if frame['_label'].value_counts().min()<10: raise ValueError('Her sınıfta en az 10 örnek gerekli.')
    tr,te=train_test_split(frame.index.to_numpy(),test_size=.2,random_state=seed,stratify=frame['_label'])
    Xtr,Xte=frame.loc[tr,FEATURES],frame.loc[te,FEATURES]; ytr,yte=frame.loc[tr,'_label'],frame.loc[te,'_label']
    if Xtr.isna().all().any(): raise ValueError('Eğitim kümesinde tamamen boş özellik.')
    cv=StratifiedKFold(n_splits=3 if quick else 5,shuffle=True,random_state=seed)
    output.mkdir(parents=True,exist_ok=False)
    split=pd.DataFrame({'source_row':frame['_source_row'],'label':frame['_label'],'split':'train'})
    split.loc[te,'split']='test'; split.to_csv(output/'split_manifest.csv',index=False)
    audit.update({'train_rows':len(tr),'test_rows':len(te),'train_class_counts':{k:int(v) for k,v in ytr.value_counts().items()},'test_class_counts':{k:int(v) for k,v in yte.value_counts().items()},'sha256':digest,'data_kind':'SYNTHETIC_TEST' if synthetic else 'UCI-shaped input; provenance supplied by operator'})
    dump(output/'data_audit.json',audit)
    baseline=DummyClassifier(strategy='most_frequent').fit(Xtr,ytr)
    baseline_metrics=metrics(yte,baseline.predict(Xte))
    fitted={}; results=[]
    # Complete all CV and choose before observing the holdout metrics.
    for name,(pipe,grid) in specs(seed,quick).items():
        start=time.perf_counter(); search=GridSearchCV(pipe,grid,cv=cv,scoring='f1_macro',refit=True,n_jobs=1,error_score='raise',return_train_score=True)
        search.fit(Xtr,ytr); fitted[name]=search
        pd.DataFrame(search.cv_results_).to_csv(output/f'{name}_cv.csv',index=False)
        results.append({'algorithm':name,'cv_macro_f1':float(search.best_score_),'cv_std':float(search.cv_results_['std_test_score'][search.best_index_]),'parameters':search.best_params_,'training_seconds':round(time.perf_counter()-start,3)})
        print(f'{name} CV Macro-F1={search.best_score_:.4f}',flush=True)
    winner=max(results,key=lambda r:r['cv_macro_f1'])['algorithm']
    initialize(db_path)
    with connect(db_path) as con:
        dataset_id=insert_dataset(con,file.name,'SYNTHETIC_TEST' if synthetic else SOURCE,digest,records)
        row_ids={r['source_row']:r['record_id'] for r in con.execute('SELECT source_row,record_id FROM steel_records WHERE dataset_id=?',(dataset_id,))}
        for r in results:
            name=r['algorithm']; model=fitted[name].best_estimator_; pred=model.predict(Xte); probs=model.predict_proba(Xte)
            conf=probs.max(axis=1); r.update(metrics(yte,pred)); r['log_loss']=float(log_loss(yte,probs,labels=model.classes_)); r['selected']=name==winner
            r['low_confidence_count']=int((conf<.6).sum()); r['model_file']=f'{name}.joblib'
            joblib.dump(model,output/r['model_file'])
            cm=confusion_matrix(yte,pred,labels=CLASSES); pd.DataFrame(cm,index=CLASSES,columns=CLASSES).to_csv(output/f'{name}_confusion.csv')
            pd.DataFrame(classification_report(yte,pred,labels=CLASSES,output_dict=True,zero_division=0)).T.to_csv(output/f'{name}_class_metrics.csv')
            run_id=add_run(con,dataset_id,name,dict(r['parameters'],selected=r['selected'],data_kind=audit['data_kind'],artifact_sha256=hashlib.sha256((output/r['model_file']).read_bytes()).hexdigest()),split_seed=seed,cv_macro_f1=r['cv_macro_f1'],**{k:r[k] for k in ('accuracy','precision_macro','recall_macro','f1_macro')},model_path=str((output/r['model_file']).resolve().relative_to(ROOT)) if (output/r['model_file']).resolve().is_relative_to(ROOT) else str((output/r['model_file']).resolve()))
            r['model_run_id']=run_id
            rows=[]
            for idx,actual,guess,score in zip(te,yte,pred,conf):
                source_row=int(frame.loc[idx,'_source_row']); prediction_id=add_prediction(con,dataset_id,row_ids[source_row],run_id,str(guess),float(score))
                rows.append({'source_row':source_row,'record_id':row_ids[source_row],'prediction_id':prediction_id,'actual':actual,'predicted':guess,'confidence':float(score),'manual_review':bool(score<.6)})
            pd.DataFrame(rows).to_csv(output/f'{name}_predictions.csv',index=False)
    summary={'data_kind':audit['data_kind'],'dataset_id':dataset_id,'sha256':digest,'seed':seed,'cv_folds':cv.n_splits,'selection_metric':'training cross-validation macro-F1','selected_model':winner,'baseline_holdout':baseline_metrics,'models':results,'versions':{'python':platform.python_version(),'sklearn':sklearn.__version__,'numpy':np.__version__,'pandas':pd.__version__},'review_threshold':.6,'accuracy_target':.8,'target_met':next(r['accuracy']>=.8 for r in results if r['selected'])}
    dump(output/'summary.json',summary)
    pd.DataFrame(results).drop(columns=['parameters']).to_csv(output/'comparison.csv',index=False)
    render_charts(output,summary,audit)
    return summary

def render_charts(output,summary,audit):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    kind=summary['data_kind']; subtitle='SENTETİK TEST — gerçek UCI sonucu değil' if kind=='SYNTHETIC_TEST' else 'Girilen veri dosyası • ayrılmış test kümesi'
    fig,ax=plt.subplots(figsize=(9,4.8)); labels=list(CLASSES)
    ax.bar(labels,[audit['class_counts'].get(k,0) for k in labels]); ax.set_ylabel('Örnek sayısı'); ax.set_title('Kusur sınıfı dağılımı'); ax.tick_params(axis='x',rotation=22); fig.text(.5,.01,subtitle,ha='center',fontsize=9); fig.tight_layout(rect=(0,.04,1,1)); fig.savefig(output/'class_distribution.png',dpi=160); plt.close(fig)
    rows=summary['models']; x=np.arange(len(rows)); fig,ax=plt.subplots(figsize=(9,4.8)); width=.25
    for j,(key,label) in enumerate([('cv_macro_f1','CV Macro-F1'),('accuracy','Test Accuracy'),('f1_macro','Test Macro-F1')]): ax.bar(x+(j-1)*width,[r[key] for r in rows],width,label=label)
    ax.set_xticks(x,[r['algorithm'] for r in rows]); ax.set_ylim(0,1.05); ax.set_ylabel('Skor'); ax.axhline(.8,linestyle='--',linewidth=1,label='Accuracy hedefi (0.80)'); ax.legend(loc='upper center',bbox_to_anchor=(.5,-.10),ncol=2); ax.set_title('Model performans karşılaştırması'); fig.text(.5,.01,subtitle,ha='center',fontsize=9); fig.tight_layout(rect=(0,.09,1,1)); fig.savefig(output/'model_comparison.png',dpi=160); plt.close(fig)
    for r in rows:
        name=r['algorithm']; cm=pd.read_csv(output/f'{name}_confusion.csv',index_col=0).values
        fig,ax=plt.subplots(figsize=(7.6,6.5)); im=ax.imshow(cm,cmap='Blues'); fig.colorbar(im,ax=ax,shrink=.75)
        ax.set_xticks(range(len(labels)),labels,rotation=35,ha='right'); ax.set_yticks(range(len(labels)),labels); ax.set_xlabel('Tahmin edilen'); ax.set_ylabel('Gerçek'); ax.set_title(f'{name} | Confusion Matrix')
        for i in range(len(labels)):
            for j in range(len(labels)): ax.text(j,i,str(cm[i,j]),ha='center',va='center',color='white' if cm[i,j]>cm.max()/2 else 'black')
        fig.text(.5,.01,subtitle,ha='center',fontsize=9); fig.tight_layout(rect=(0,.04,1,1)); fig.savefig(output/f'{name}_confusion.png',dpi=160); plt.close(fig)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('file',type=Path); p.add_argument('--db',type=Path,default=DEFAULT_DB); p.add_argument('--output',type=Path,default=None); args=p.parse_args()
    out=args.output or ROOT/'artifacts'/('run_'+uuid.uuid4().hex[:10]); s=train(args.file,args.db,out); print(json.dumps(s,ensure_ascii=False,indent=2)); print('Çıktılar:',out)
if __name__=='__main__': main()
