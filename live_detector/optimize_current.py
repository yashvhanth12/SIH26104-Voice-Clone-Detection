import csv, hashlib, json, pathlib
import numpy as np
import librosa, joblib
from scipy.signal import butter,sosfilt
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report,roc_auc_score,roc_curve
from features import features,SR
ROOT=pathlib.Path(__file__).resolve().parent
CACHE=ROOT/'optimization_features.joblib'

def extract():
    rows=[]; seen=set(); groups={}
    for folder in (ROOT/'data_v2',ROOT/'data_v3'):
        for manifest in sorted(folder.glob('*manifest.csv')):
            for r in csv.DictReader(manifest.open(encoding='utf-8-sig')):
                p=folder/r['file']
                if not p.is_file(): continue
                h=hashlib.sha256(p.read_bytes()).hexdigest()
                if h in seen: continue
                seen.add(h)
                source=r.get('source') or manifest.stem
                g=r.get('group') or source+':'+r.get('speaker','unknown')
                s=r.get('split')
                if folder.name=='data_v2': s='train'
                elif 'kokoro' in source.lower(): s='val' if r.get('voice') in ('af_nicole','bm_lewis') else 'train'
                if s not in ('train','val','test'): continue
                groups.setdefault(g,set()).add(s)
                rows.append((p,int(r['label']),s))
    if any(len(v)>1 for v in groups.values()): raise ValueError('Group leakage')
    rng=np.random.default_rng(42)
    d={s:([],[],[]) for s in ('train','val','test')}
    for i,(p,l,s) in enumerate(rows):
        try:
            y,_=librosa.load(p,sr=SR,mono=True)
            if len(y)<4*SR or not np.isfinite(y).all(): continue
            for start in np.unique(np.linspace(0,len(y)-4*SR,min(2,1+(len(y)-4*SR)//SR),dtype=int)):
                w=y[start:start+4*SR]
                if np.sqrt(np.mean(w*w))<.0005: continue
                variants=[w]
                if s=='train':
                    a=sosfilt(butter(4,3400,fs=SR,output='sos'),w)
                    a+=rng.normal(0,max(np.std(a),1e-5)*10**(-rng.uniform(15,30)/20),len(a))
                    variants.append(np.clip(a*rng.uniform(.5,1.5),-1,1))
                for v in variants:
                    x=features(v)
                    if np.isfinite(x).all():
                        d[s][0].append(x);d[s][1].append(l);d[s][2].append(str(p))
        except Exception as e: print('Skipped',p.name,str(e)[:100])
        if (i+1)%100==0: print('Features',i+1,'/',len(rows),flush=True)
    d={s:(np.asarray(x),np.asarray(y),ids) for s,(x,y,ids) in d.items()}
    for s,(x,y,ids) in d.items():
        if len(np.unique(y))!=2: raise ValueError('Both classes required: '+s)
    joblib.dump(d,CACHE,compress=3)
    return d

def recording(y,p,ids):
    g={}
    for l,v,k in zip(y,p,ids): g.setdefault(k,(l,[]))[1].append(v)
    return np.array([v[0] for v in g.values()]),np.array([np.mean(v[1]) for v in g.values()])

def main():
    d=joblib.load(CACHE) if CACHE.exists() else extract()
    X,y,_=d['train']; V,z,vid=d['val']; T,q,tid=d['test']
    best=None
    for C in (.001,.01,.1,1,10,100):
        for penalty in ('l1','l2'):
            for weight in ('balanced',{0:1,1:3},{0:1,1:4},{0:1,1:5}):
                m=make_pipeline(StandardScaler(),LogisticRegression(C=C,penalty=penalty,solver='liblinear',class_weight=weight,max_iter=2000,random_state=42))
                m.fit(X,y)
                p=m.predict_proba(V)[:,1]
                # Optimize on individual windows, matching the live backend.
                fpr,tpr,thresholds=roc_curve(z,p)
                valid=np.flatnonzero((fpr<=.05)&np.isfinite(thresholds)&(thresholds<=1))
                if not len(valid): continue
                j=max(valid,key=lambda j:(tpr[j],-fpr[j]))
                key=(float(tpr[j]),float(-fpr[j]),roc_auc_score(z,p))
                if best is None or key>best[0]:
                    best=(key,m,float(thresholds[j]),C,penalty,weight)
                print('Candidate',C,penalty,weight,'AI recall',key[0],'human recall',1+key[1],flush=True)
    if best is None: raise ValueError('No feasible threshold')
    key,m,t,C,penalty,weight=best
    p=m.predict_proba(T)[:,1]
    labels,probs=recording(q,p,tid)
    report={'threshold':t,'C':C,'penalty':penalty,'class_weight':weight,'validation_window_ai_recall':key[0],'validation_window_human_recall':1+key[1],'validation_window_auc':key[2],'test_recording_auc':roc_auc_score(labels,probs),'test_recording_report':classification_report(labels,probs>=t,output_dict=True,zero_division=0),'test_window_report':classification_report(q,p>=t,output_dict=True,zero_division=0),'test_recording_default_threshold_report':classification_report(labels,probs>=.5,output_dict=True,zero_division=0)}
    joblib.dump(m,ROOT/'model_optimized.joblib')
    (ROOT/'metrics_optimized.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
