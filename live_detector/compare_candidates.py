import argparse,csv,json
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from sklearn.metrics import roc_auc_score,roc_curve,confusion_matrix,balanced_accuracy_score
from train_cnn_v2 import Net,mel,AudioDataset

ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--per-class",type=int,default=100)
    a=p.parse_args()
    if a.per_class<1:
        p.error("positive count required")
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.set_num_threads(4)
    models=[]
    for name in ("cnn_v2_best.pt","cnn_kaggle_candidate.pt"):
        m=Net().to(device)
        m.load_state_dict(torch.load(ROOT/name,map_location=device,weights_only=True)["model"])
        models.append(m.eval())
    with (ROOT/"prepared_dataset/manifest.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    rng=np.random.default_rng(42)
    results={}
    for split in ("val","test"):
        chosen=[]
        for label in (0,1):
            pool=[r for r in rows if r["split"]==split and int(r["label"])==label]
            rng.shuffle(pool)
            chosen.extend(pool[:a.per_class])
        labels=[]; scores=[]; sources=[]
        for i,r in enumerate(chosen):
            path=Path(r["file"])
            if not path.is_absolute():
                path=ROOT/path
            x,sr=sf.read(path,dtype="float32")
            if sr!=16000 or x.ndim!=1 or len(x)<64000 or not np.isfinite(x).all():
                continue
            windows=[x[:64000]]
            if len(x)>=80000:
                windows.append(x[-64000:])
            windows=[w for w in windows if np.sqrt(np.mean(w*w))>=.0005]
            if not windows:
                continue
            ds=AudioDataset(np.asarray([mel(w) for w in windows]),np.zeros(len(windows)))
            batch=torch.stack([ds[j][0] for j in range(len(ds))]).to(device)
            with torch.inference_mode():
                s=[float(m(batch).mean().cpu()) for m in models]
            labels.append(int(r["label"])); scores.append(s); sources.append(r.get("source","unknown"))
            if (i+1)%25==0:
                print(split,i+1,len(chosen),flush=True)
        results[split]=(np.asarray(labels),np.asarray(scores),np.asarray(sources))
    yv,sv,_=results["val"]
    yt,st,src=results["test"]
    report={}
    for j,name in enumerate(("existing","kaggle")):
        fpr,tpr,t=roc_curve(yv,sv[:,j],drop_intermediate=False)
        valid=np.flatnonzero((fpr<=.05)&np.isfinite(t))
        threshold=float(t[max(valid,key=lambda k:(tpr[k],-fpr[k]))]) if len(valid) else float(np.nextafter(sv[:,j].max(),np.inf))
        pred=st[:,j]>=threshold
        tn,fp,fn,tp=confusion_matrix(yt,pred,labels=[0,1]).ravel()
        report[name]=dict(threshold=threshold,val_auc=float(roc_auc_score(yv,sv[:,j])),test_auc=float(roc_auc_score(yt,st[:,j])),balanced_accuracy=float(balanced_accuracy_score(yt,pred)),human_recall=float(tn/(tn+fp)),ai_recall=float(tp/(tp+fn)),confusion=[[int(tn),int(fp)],[int(fn),int(tp)]],by_source={str(s):dict(count=int((src==s).sum()),correct=float((pred[src==s]==yt[src==s]).mean())) for s in np.unique(src)})
    report["limitations"]="Exploratory local holdout; Kaggle overlap not ruled out. Not live accuracy."
    (ROOT/"candidate_comparison.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
