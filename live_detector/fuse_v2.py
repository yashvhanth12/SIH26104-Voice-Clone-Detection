import csv
import json
import time
from pathlib import Path
import joblib
import numpy as np
import soundfile as sf
import torch
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_curve, roc_auc_score, average_precision_score, classification_report, confusion_matrix, balanced_accuracy_score
from features_v2 import features_v2
from train_cnn_v2 import Net, mel, AudioDataset

ROOT=Path(__file__).resolve().parent
N=64000

def threshold(y,s,limit=.05):
    fpr,tpr,t=roc_curve(y,s,drop_intermediate=False)
    valid=np.flatnonzero((fpr<=limit)&np.isfinite(t))
    return float(t[max(valid,key=lambda i:(tpr[i],-fpr[i],t[i]))]) if len(valid) else float(np.nextafter(s.max(),np.inf))

def report(y,s,t):
    p=s>=t
    fpr,tpr,_=roc_curve(y,s)
    j=np.argmin(np.abs(fpr-(1-tpr)))
    return dict(auc=float(roc_auc_score(y,s)),average_precision=float(average_precision_score(y,s)),approx_eer=float((fpr[j]+1-tpr[j])/2),balanced_accuracy=float(balanced_accuracy_score(y,p)),confusion=confusion_matrix(y,p,labels=[0,1]).tolist(),report=classification_report(y,p,labels=[0,1],target_names=["human","synthetic"],output_dict=True,zero_division=0))

def aggregate(X,y,groups,ids):
    buckets={}
    for x,l,g,p in zip(X,y,groups,ids):
        if p not in buckets:
            buckets[p]=(l,g,[])
        buckets[p][2].append(x)
    return np.array([np.mean(v[2],axis=0) for v in buckets.values()]),np.array([v[0] for v in buckets.values()]),np.array([v[1] for v in buckets.values()])

def main():
    torch.set_num_threads(4)
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    acoustic=joblib.load(ROOT/"model_acoustic_v2.joblib")
    cnn=torch.load(ROOT/"cnn_v2_best.pt",map_location=device,weights_only=True)
    net=Net().to(device)
    net.load_state_dict(cnn["model"])
    net.eval()
    with (ROOT/"prepared_dataset"/"manifest.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    data={}
    timings=[]
    for split in ("val","test"):
        X,y,g,ids=[],[],[],[]
        subset=[r for r in rows if r["split"]==split]
        for i,r in enumerate(subset):
            x,sr=sf.read(r["file"],dtype="float32")
            if sr!=16000 or x.ndim!=1 or len(x)<N:
                raise ValueError(r["file"])
            for start in ([0,len(x)-N] if len(x)>=N+16000 else [0]):
                w=x[start:start+N]
                if np.sqrt(np.mean(w*w))<.0005:
                    continue
                t=time.perf_counter()
                a=float(acoustic["model"].predict_proba(features_v2(w)[None,:])[0,1])
                z,_=AudioDataset(np.asarray([mel(w)]),np.asarray([0]))[0]
                with torch.inference_mode():
                    b=float(net(z[None].to(device)).cpu().item())
                timings.append((time.perf_counter()-t)*1000)
                X.append([a,b]); y.append(int(r["label"])); g.append(r["group"]); ids.append(r["file"])
            if (i+1)%100==0:
                print(split,i+1,len(subset),flush=True)
        data[split]=tuple(map(np.asarray,(X,y,g,ids)))
    V,Y,G=aggregate(*data["val"])
    for a,b in GroupShuffleSplit(n_splits=100,test_size=.5,random_state=42).split(V,Y,G):
        if len(np.unique(Y[a]))==2 and len(np.unique(Y[b]))==2:
            break
    else:
        raise RuntimeError("Cannot create two group-disjoint validation subsets")
    scaler=StandardScaler().fit(V[a])
    Z=scaler.transform(V)
    stack=LogisticRegression(class_weight="balanced",random_state=42).fit(Z[a],Y[a])
    candidates=[(f"acoustic_{w:.2f}",w) for w in (1,.75,.5,.25,.15,.1,.05,0)]+[("stack",None)]
    def score(x,w):
        z=scaler.transform(x)
        return stack.decision_function(z) if w is None else z[:,0]*w+z[:,1]*(1-w)
    results=[]
    best=None
    for name,w in candidates:
        s=score(V[b],w)
        t=threshold(Y[b],s)
        m=report(Y[b],s,t)
        key=(m["report"]["synthetic"]["recall"],m["report"]["human"]["recall"],m["auc"])
        results.append(dict(name=name,weight=w,threshold=t,validation=m,operating_points={str(l):report(Y[b],s,threshold(Y[b],s,l))["confusion"] for l in (.01,.02,.05)}))
        if best is None or key>best[0]:
            best=(key,name,w,t)
        print(name,key,flush=True)
    _,name,w,t=best
    T,L,_=aggregate(*data["test"])
    X,y,_,_=data["test"]
    metrics=dict(selected=name,threshold=t,validation_candidates=results,test_recording=report(L,score(T,w),t),test_window_at_recording_threshold=report(y,score(X,w),t),inference_ms_median=float(np.median(timings[1:])),inference_ms_p95=float(np.percentile(timings[1:],95)))
    pa=T[:,0]>=acoustic["threshold"]
    pb=T[:,1]>=cnn["threshold"]
    metrics["individual_error_overlap"]=dict(both_wrong=int(np.sum((pa!=L)&(pb!=L))),acoustic_only_wrong=int(np.sum((pa!=L)&(pb==L))),cnn_only_wrong=int(np.sum((pa==L)&(pb!=L))))
    joblib.dump(dict(name=name,weight=w,threshold=t,scaler=scaler,stack=stack,aggregation="mean_raw_scores"),ROOT/"fusion_v2_candidate.joblib")
    (ROOT/"fusion_v2_metrics.json").write_text(json.dumps(metrics,indent=2),encoding="utf-8")
    print(json.dumps(metrics,indent=2))

if __name__=="__main__":
    main()
