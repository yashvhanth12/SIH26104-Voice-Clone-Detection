import argparse
import csv
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import soundfile as sf
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score, roc_curve, classification_report, confusion_matrix, balanced_accuracy_score
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from features_v2 import features_v2
from augment_audio import augment, MODES

ROOT=Path(__file__).resolve().parent
N=64000

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--rebuild",action="store_true")
    ap.add_argument("--no-codecs",action="store_true")
    args=ap.parse_args()
    manifest=ROOT/"prepared_dataset"/"manifest.csv"
    cache=ROOT/"acoustic_features_v2.joblib"
    signature=hashlib.sha256(manifest.read_bytes()+(ROOT/"features_v2.py").read_bytes()+(ROOT/"augment_audio.py").read_bytes()+str(args.no_codecs).encode()+b"v1").hexdigest()
    data=None
    if cache.exists() and not args.rebuild:
        saved=joblib.load(cache)
        if saved["signature"]==signature:
            data=saved["data"]
    if data is None:
        with manifest.open(encoding="utf-8-sig") as f:
            rows=list(csv.DictReader(f))
        groups={}
        for r in rows:
            if r["group"] in groups and groups[r["group"]]!=r["split"]:
                raise ValueError("Group leakage")
            groups[r["group"]]=r["split"]
        data={s:([],[],[]) for s in ("train","val","test")}
        rng=np.random.default_rng(42)
        modes=MODES[:6] if args.no_codecs else MODES
        for i,r in enumerate(rows):
            x,sr=sf.read(r["file"],dtype="float32")
            if sr!=16000 or x.ndim!=1 or len(x)<N:
                raise ValueError(r["file"])
            X,y,ids=data[r["split"]]
            starts=sorted(set([0,len(x)-N])) if len(x)>=N+16000 else [0]
            for start in starts:
                w=x[start:start+N]
                if np.sqrt(np.mean(w*w))<.0005:
                    continue
                variants=[w]
                if r["split"]=="train":
                    variants.append(augment(w,rng,str(rng.choice(modes))))
                for v in variants:
                    X.append(features_v2(v))
                    y.append(int(r["label"]))
                    ids.append(r["file"])
            if (i+1)%100==0:
                print("Extracted",i+1,"/",len(rows),flush=True)
        data={s:(np.asarray(X),np.asarray(y),np.asarray(ids)) for s,(X,y,ids) in data.items()}
        for s,(X,y,ids) in data.items():
            if len(np.unique(y))!=2 or not np.isfinite(X).all():
                raise ValueError(f"Invalid split {s}")
        tmp=cache.with_suffix(".tmp")
        joblib.dump(dict(signature=signature,data=data),tmp)
        tmp.replace(cache)
    for s,(X,y,ids) in data.items():
        print(s,X.shape,np.bincount(y))
    X,y,_=data["train"]
    ratio=float(np.sum(y==0)/np.sum(y==1))
    models={
        "logistic":make_pipeline(StandardScaler(),LogisticRegression(class_weight="balanced",max_iter=2000,random_state=42)),
        "forest":RandomForestClassifier(n_estimators=200,class_weight="balanced",n_jobs=4,random_state=42),
        "xgboost":XGBClassifier(n_estimators=200,max_depth=4,learning_rate=.05,scale_pos_weight=ratio,n_jobs=4,random_state=42),
        "lightgbm":LGBMClassifier(n_estimators=200,learning_rate=.05,class_weight="balanced",n_jobs=4,random_state=42,verbosity=-1)}
    def recording_scores(model,split):
        X,y,ids=data[split]
        scores=model.predict_proba(X)[:,1]
        buckets={}
        for p,label,score in zip(ids,y,scores):
            if p not in buckets:
                buckets[p]=(label,[])
            buckets[p][1].append(score)
        return np.array([v[0] for v in buckets.values()]),np.array([np.mean(v[1]) for v in buckets.values()])
    comparison=[]
    best=None
    for name,model in models.items():
        print("Training",name,flush=True)
        model.fit(X,y)
        labels,scores=recording_scores(model,"val")
        fpr,tpr,thresholds=roc_curve(labels,scores,drop_intermediate=False)
        valid=np.flatnonzero((fpr<=.05)&np.isfinite(thresholds))
        if not len(valid):
            threshold=float(np.nextafter(scores.max(),np.inf))
        else:
            j=max(valid,key=lambda i:(tpr[i],-fpr[i],thresholds[i]))
            threshold=float(thresholds[j])
        pred=scores>=threshold
        tn,fp,fn,tp=confusion_matrix(labels,pred,labels=[0,1]).ravel()
        row=dict(model=name,threshold=threshold,ai_recall=float(tp/(tp+fn)),human_recall=float(tn/(tn+fp)),auc=float(roc_auc_score(labels,scores)))
        comparison.append(row)
        print(row,flush=True)
        key=(row["ai_recall"],row["human_recall"],row["auc"])
        if best is None or key>best[0]:
            best=(key,name,model,threshold)
    _,name,model,threshold=best
    labels,scores=recording_scores(model,"test")
    pred=scores>=threshold
    metrics=dict(selected=name,threshold=threshold,validation=comparison,test_recording_auc=float(roc_auc_score(labels,scores)),test_balanced_accuracy=float(balanced_accuracy_score(labels,pred)),test_report=classification_report(labels,pred,labels=[0,1],target_names=["human","synthetic"],output_dict=True,zero_division=0),test_confusion=confusion_matrix(labels,pred,labels=[0,1]).tolist())
    joblib.dump(dict(model=model,threshold=threshold,feature_version=2,aggregation="mean_probability",signature=signature),ROOT/"model_acoustic_v2.joblib")
    (ROOT/"metrics_acoustic_v2.json").write_text(json.dumps(metrics,indent=2),encoding="utf-8")
    with (ROOT/"acoustic_model_comparison.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(comparison[0]))
        writer.writeheader()
        writer.writerows(comparison)
    print(json.dumps(metrics,indent=2))

if __name__=="__main__":
    main()
