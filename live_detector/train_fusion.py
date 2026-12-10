"""Train candidate fusion; manifest CSV: file,label,split,group.
split is train, val or test; group must identify disjoint speaker/transcript
components. Keep unseen generators in test; never use baseline training
recordings in val/test. Paths relative to manifest.
"""
import argparse,csv,json
from pathlib import Path
import numpy as np
import librosa,joblib
from scipy.signal import butter,sosfilt,fftconvolve
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score,classification_report
from evaluate_aasist import Detector
from features import features,N

ROOT=Path(__file__).resolve().parent

def augment(y,rng):
    yield y
    z=sosfilt(butter(4,3400,fs=16000,output="sos"),y)
    noise=rng.normal(size=len(z))
    z=z+noise*np.sqrt(np.mean(z*z)+1e-12)*10**(-rng.uniform(10,30)/20)
    yield np.clip(z*rng.uniform(.3,1.2),-1,1).astype(np.float32)
    impulse=np.zeros(3200)
    impulse[0]=1
    impulse[480]=.35
    impulse[1600]=.18
    yield np.clip(fftconvolve(y,impulse)[:len(y)],-1,1).astype(np.float32)

def vector(y,detector,baseline):
    chunks=[y[i:i+N] for i in range(0,len(y)-N+1,N)]
    if not chunks:
        raise ValueError("Need four seconds")
    chunks=[c for c in chunks if np.sqrt(np.mean(c*c))>=.0005]
    if not chunks:
        raise ValueError("No usable audio")
    return np.median([[detector.score(c),float(baseline.decision_function(features(c)[None,:])[0])] for c in chunks],axis=0)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("manifest",type=Path)
    args=p.parse_args()
    rows=list(csv.DictReader(args.manifest.open(encoding="utf-8-sig")))
    groups={}
    paths=set()
    for r in rows:
        s=r["split"]
        if s not in ("train","val","test") or not r["group"] or r["label"] not in ("0","1"):
            raise ValueError("Invalid manifest row")
        if groups.setdefault(r["group"],s)!=s:
            raise ValueError("Group leakage")
        path=(args.manifest.parent/r["file"]).resolve()
        if path in paths: raise ValueError("Duplicate file")
        paths.add(path)
    detector=Detector()
    baseline=joblib.load(ROOT/"model.joblib")
    rng=np.random.default_rng(42)
    data={s:([],[]) for s in ("train","val","test")}
    for r in rows:
        y,_=librosa.load(args.manifest.parent/r["file"],sr=16000,mono=True)
        s=r["split"]
        for z in augment(y,rng) if s=="train" else [y]:
            v=vector(z,detector,baseline)
            data[s][0].append(v)
            data[s][1].append(int(r["label"]))
        print(s,r["file"],flush=True)
    for s,(x,y) in data.items():
        if len(set(y))!=2: raise ValueError("Both labels required in "+s)
    x,y=data["train"]
    m=make_pipeline(StandardScaler(),LogisticRegression(class_weight="balanced",max_iter=1000))
    m.fit(x,y)
    v,z=data["val"]
    # Platt calibration on independent validation recordings.
    cal=LogisticRegression()
    cal.fit(m.decision_function(v).reshape(-1,1),z)
    t,q=data["test"]
    scores=cal.predict_proba(m.decision_function(t).reshape(-1,1))[:,1]
    report={"fusion_auc":roc_auc_score(q,scores),"aasist_auc":roc_auc_score(q,np.asarray(t)[:,0]),"baseline_auc":roc_auc_score(q,np.asarray(t)[:,1]),"test_report":classification_report(q,scores>=.5,output_dict=True,zero_division=0),"counts":{s:len(y) for s,(x,y) in data.items()}}
    joblib.dump({"fusion":m,"calibrator":cal},ROOT/"fusion_candidate.joblib")
    (ROOT/"fusion_metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__": main()
