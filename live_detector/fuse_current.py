import csv,json,pathlib
import numpy as np
import librosa,joblib,torch
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_curve,roc_auc_score,classification_report
from evaluate_aasist import Detector
from features import features,SR
ROOT=pathlib.Path(__file__).resolve().parent
def main():
    torch.set_num_threads(4)
    base=joblib.load(ROOT/'model_optimized.joblib')
    cache=ROOT/'fusion_window_scores.joblib'
    if cache.exists(): d=joblib.load(cache)
    else:
        detector=Detector()
        old=joblib.load(ROOT/'optimization_features.joblib')
        groups={}
        for folder in (ROOT/'data_v2',ROOT/'data_v3'):
            for manifest in sorted(folder.glob('*manifest.csv')):
                for r in csv.DictReader(manifest.open(encoding='utf-8-sig')):
                    groups[str(folder/r['file'])]=r.get('group') or (r.get('source') or manifest.stem)+':'+r.get('speaker','unknown')
        d={}
        for split in ('val','test'):
            _,labels,ids=old[split]
            unique=dict(zip(ids,labels))
            X=[];Y=[];G=[];P=[]
            for i,(p,l) in enumerate(unique.items()):
                y,_=librosa.load(p,sr=SR,mono=True)
                if len(y)<4*SR: continue
                for start in np.unique(np.linspace(0,len(y)-4*SR,min(2,1+(len(y)-4*SR)//SR),dtype=int)):
                    w=y[start:start+4*SR]
                    if np.sqrt(np.mean(w*w))<.0005: continue
                    x=features(w)
                    if not np.isfinite(x).all(): continue
                    X.append([float(base.decision_function(x.reshape(1,-1))[0]),float(detector.score(w))])
                    Y.append(l);G.append(groups[p]);P.append(p)
                if (i+1)%100==0: print(split,i+1,'/',len(unique),flush=True)
            d[split]=(np.asarray(X),np.asarray(Y),np.asarray(G),np.asarray(P))
        joblib.dump(d,cache)
    X,y,g,_=d['val']; T,q,_,ids=d['test']
    # Fit stacking on development groups, not on in-sample base training scores.
    for seed in range(100):
        a,b=next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=seed).split(X,y,g))
        if len(set(y[a]))==2 and len(set(y[b]))==2: break
    else: raise ValueError('Cannot split development groups into two classes')
    fusion=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=1000))
    fusion.fit(X[a],y[a])
    candidates={'acoustic':(X[b,0],T[:,0]),'aasist':(X[b,1],T[:,1]),'fusion':(fusion.decision_function(X[b]),fusion.decision_function(T))}
    reports={}
    for name,(v,p) in candidates.items():
        fpr,tpr,thresholds=roc_curve(y[b],v)
        ok=np.flatnonzero((fpr<=.05)&np.isfinite(thresholds))
        if not len(ok): continue
        j=max(ok,key=lambda j:(tpr[j],-fpr[j]))
        t=float(thresholds[j])
        grouped={}
        for path,l,s in zip(ids,q,p): grouped.setdefault(path,(l,[]))[1].append(s)
        labels=np.array([v[0] for v in grouped.values()])
        scores=np.array([np.mean(v[1]) for v in grouped.values()])
        reports[name]={'threshold_margin':t,'development_ai_recall':float(tpr[j]),'development_human_recall':float(1-fpr[j]),'test_window_auc':roc_auc_score(q,p),'test_window_report':classification_report(q,p>=t,output_dict=True,zero_division=0),'test_recording_auc':roc_auc_score(labels,scores),'test_recording_report':classification_report(labels,scores>=t,output_dict=True,zero_division=0)}
    joblib.dump(fusion,ROOT/'fusion_current.joblib')
    (ROOT/'fusion_current_metrics.json').write_text(json.dumps(reports,indent=2))
    print(json.dumps(reports,indent=2))
if __name__=='__main__': main()
