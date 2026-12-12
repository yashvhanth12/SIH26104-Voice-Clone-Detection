import csv, json, hashlib, pathlib
import numpy as np
import librosa, joblib
from scipy.signal import butter, sosfilt
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, roc_auc_score
from xgboost import XGBClassifier
from features import features, SR
ROOT=pathlib.Path(__file__).resolve().parent

def main():
    rows=[]
    seen=set()
    for folder in [ROOT/'data_v2',ROOT/'data_v3']:
        for manifest in sorted(folder.glob('*manifest.csv')):
            for r in csv.DictReader(manifest.open(encoding='utf-8-sig')):
                p=folder/r['file']
                if not p.is_file(): continue
                key=hashlib.sha256(p.read_bytes()).hexdigest()
                if key in seen: continue
                seen.add(key)
                source=r.get('source') or manifest.stem
                group=r.get('group') or source+':'+r.get('speaker','unknown')
                split=r.get('split')
                if folder.name=='data_v2':
                    # Keep the original paired corpus together in training.
                    split='train'
                elif 'kokoro' in source.lower():
                    # Reserve distinct voices for validation.
                    split='val' if r.get('voice') in ('af_nicole','bm_lewis') else 'train'
                if split not in ('train','val','test'): continue
                rows.append((p,int(r['label']),split,group,source))
    groups={}
    for _,_,s,g,_ in rows: groups.setdefault(g,set()).add(s)
    if any(len(v)>1 for v in groups.values()): raise ValueError('Group overlap across splits')
    rng=np.random.default_rng(42)
    data={s:([],[],[]) for s in ('train','val','test')}
    for i,(p,label,split,group,source) in enumerate(rows):
        try:
            y,_=librosa.load(p,sr=SR,mono=True)
            if len(y)<4*SR or not np.isfinite(y).all(): continue
            # At most two windows per recording to limit CPU cost.
            starts=np.unique(np.linspace(0,len(y)-4*SR,min(2,1+(len(y)-4*SR)//SR),dtype=int))
            for start in starts:
                w=y[start:start+4*SR]
                if np.sqrt(np.mean(w*w))<.0005: continue
                variants=[w]
                if split=='train':
                    a=sosfilt(butter(4,3400,fs=SR,output='sos'),w)
                    a=a+rng.normal(0,max(np.std(a),1e-5)*10**(-rng.uniform(15,30)/20),len(a))
                    variants.append(np.clip(a*rng.uniform(.5,1.5),-1,1))
                for v in variants:
                    x=features(v)
                    if np.isfinite(x).all():
                        data[split][0].append(x);data[split][1].append(label);data[split][2].append(str(p))
        except Exception as e: print('Skipped',p.name,str(e)[:100])
        if (i+1)%100==0: print('Processed',i+1,'/',len(rows),flush=True)
    for s,(x,y,_) in data.items():
        print(s,len(y),'human',y.count(0),'AI',y.count(1))
        if len(set(y))!=2: raise ValueError('Both classes required in '+s+'; check Kokoro and Piper manifests')
    X,y,_=data['train']; V,z,_=data['val']; T,q,ids=data['test']
    models={'logistic':make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000,class_weight='balanced')),
    'forest':RandomForestClassifier(n_estimators=150,n_jobs=-1,class_weight='balanced',random_state=42),
    'xgb':XGBClassifier(n_estimators=150,max_depth=4,n_jobs=4,random_state=42,scale_pos_weight=y.count(0)/y.count(1))}
    scores={}
    for name,m in models.items():
        m.fit(np.asarray(X),y)
        scores[name]=roc_auc_score(z,m.predict_proba(np.asarray(V))[:,1])
        print(name,scores[name],flush=True)
    name=max(scores,key=scores.get);m=models[name]
    pred=m.predict_proba(np.asarray(T))[:,1]
    grouped={}
    for p,l,v in zip(ids,q,pred): grouped.setdefault(p,(l,[]))[1].append(float(v))
    labels=[v[0] for v in grouped.values()]; probs=np.array([np.mean(v[1]) for v in grouped.values()])
    report={'selected':name,'validation_auc':scores,'test_recording_auc':roc_auc_score(labels,probs),'test_recording_report':classification_report(labels,probs>=.5,output_dict=True,zero_division=0),'test_recordings':len(labels)}
    joblib.dump(m,ROOT/'model_current.joblib')
    (ROOT/'metrics_current.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
