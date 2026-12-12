import argparse
import csv
import json
from pathlib import Path
import joblib
import numpy as np
import soundfile as sf
import torch
from sklearn.metrics import roc_curve, roc_auc_score, average_precision_score, fbeta_score
from train_cnn_v2 import Net, mel, AudioDataset

ROOT=Path(__file__).resolve().parent
N=64000

def read_rows(path,split):
    with Path(path).open(encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if r["split"]==split]

def collect(rows,net,device):
    records=[]
    windows=[]
    for i,r in enumerate(rows):
        p=Path(r["file"])
        if not p.is_absolute():
            p=ROOT/p
        x,sr=sf.read(p,dtype="float32")
        if sr!=16000 or x.ndim!=1 or len(x)<N or not np.isfinite(x).all():
            raise ValueError(str(p))
        scores=[]
        for start in ([0,len(x)-N] if len(x)>=N+16000 else [0]):
            w=x[start:start+N]
            if np.sqrt(np.mean(w*w))<.0005:
                continue
            z,_=AudioDataset(np.asarray([mel(w)]),np.asarray([0]))[0]
            with torch.inference_mode():
                s=float(net(z[None].to(device)).cpu().item())
            if not np.isfinite(s):
                raise ValueError("Nonfinite score")
            scores.append(s)
            windows.append((int(r["label"]),s,r.get("source","unknown")))
        if scores:
            records.append((int(r["label"]),float(np.mean(scores)),r.get("source","unknown")))
        else:
            print("Skipped silent recording:",p,flush=True)
        if (i+1)%100==0:
            print("Scored",i+1,len(rows),flush=True)
    return records,windows

def arrays(rows):
    y=np.array([r[0] for r in rows])
    s=np.array([r[1] for r in rows])
    if set(y)!={0,1}:
        raise ValueError("Both classes required")
    return y,s

def choose(rows):
    y,s=arrays(rows)
    fpr,tpr,t=roc_curve(y,s,drop_intermediate=False)
    sweep=[]
    for limit in (.01,.02,.05):
        valid=np.flatnonzero((fpr<=limit)&np.isfinite(t))
        threshold=float(t[max(valid,key=lambda j:(tpr[j],-fpr[j]))]) if len(valid) else float(np.nextafter(s.max(),np.inf))
        pred=s>=threshold
        sweep.append(dict(fpr_limit=limit,threshold=threshold,human_fpr=float(np.mean(pred[y==0])),ai_recall=float(np.mean(pred[y==1])),f2=float(fbeta_score(y,pred,beta=2,zero_division=0))))
    high=sweep[-1]["threshold"]
    # Strictly below low is human; at or above high is synthetic.
    # Empirical AI misses <= 1% on calibration data.
    ai=np.sort(s[y==1])
    low=float(min(high,ai[min(len(ai)-1,int(np.floor(.01*len(ai))))]))
    return low,high,sweep

def evaluate(rows,low,high):
    y,s=arrays(rows)
    p=np.where(s<low,0,np.where(s>=high,1,2))
    matrix=[[int(np.sum((y==l)&(p==k))) for k in (0,1,2)] for l in (0,1)]
    covered=p!=2
    fpr,tpr,_=roc_curve(y,s)
    j=int(np.argmin(np.abs(fpr-(1-tpr))))
    return dict(n=len(y),auc=float(roc_auc_score(y,s)),average_precision=float(average_precision_score(y,s)),approx_eer=float((fpr[j]+1-tpr[j])/2),coverage=float(np.mean(covered)),selective_accuracy=float(np.mean(p[covered]==y[covered])) if covered.any() else None,overall_correct=float(np.mean(p==y)),human_correct=float(np.mean(p[y==0]==0)),human_false_alarm=float(np.mean(p[y==0]==1)),ai_correct=float(np.mean(p[y==1]==1)),ai_missed_as_human=float(np.mean(p[y==1]==0)),ai_uncertain=float(np.mean(p[y==1]==2)),confusion_human_ai_uncertain=matrix)

def write_csv(path,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--calibration-manifest",type=Path)
    ap.add_argument("--evaluation-manifest",type=Path)
    args=ap.parse_args()
    default=ROOT/"prepared_dataset"/"manifest.csv"
    cal=read_rows(args.calibration_manifest or default,"val")
    test=read_rows(args.evaluation_manifest or default,"test")
    train=read_rows(default,"train")
    def check(a,b):
        for key in ("group","sha256"):
            left={r.get(key) for r in a if r.get(key)}
            right={r.get(key) for r in b if r.get(key)}
            if left&right:
                raise ValueError("Overlap: "+key)
        if {str((ROOT/Path(r["file"])).resolve()) for r in a}&{str((ROOT/Path(r["file"])).resolve()) for r in b}:
            raise ValueError("File overlap")
    check(cal,test)
    check(train,cal)
    check(train,test)
    torch.set_num_threads(4)
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    net=Net().to(device)
    saved=torch.load(ROOT/"cnn_v2_best.pt",map_location=device,weights_only=True)
    net.load_state_dict(saved["model"])
    net.eval()
    cr,cw=collect(cal,net,device)
    # Separate thresholds for recording aggregation and live four-second windows.
    rl,rh,rs=choose(cr)
    wl,wh,ws=choose(cw)
    tr,tw=collect(test,net,device)
    metrics=dict(model="cnn_v2",calibration_manifest=str(args.calibration_manifest or default),evaluation_manifest=str(args.evaluation_manifest or default),independent_evaluation_verified=False,recording_thresholds=[rl,rh],window_thresholds=[wl,wh],calibration_recording=evaluate(cr,rl,rh),calibration_window=evaluate(cw,wl,wh),evaluation_recording=evaluate(tr,rl,rh),evaluation_window=evaluate(tw,wl,wh))
    joblib.dump(dict(model="cnn_v2",recording_low=rl,recording_high=rh,low=wl,high=wh,score_is_probability=False),ROOT/"detector_v2_thresholds.joblib")
    write_csv(ROOT/"threshold_comparison.csv",[dict(level=level,**r) for level,rows in (("recording",rs),("window",ws)) for r in rows])
    sources=[]
    for source in sorted({r[2] for r in tr}):
        subset=[r for r in tr if r[2]==source]
        for label in (0,1):
            scores=np.array([r[1] for r in subset if r[0]==label])
            if len(scores):
                sources.append(dict(source=source,label=label,n=len(scores),human_rate=float(np.mean(scores<rl)),ai_rate=float(np.mean(scores>=rh)),uncertain_rate=float(np.mean((scores>=rl)&(scores<rh)))))
    write_csv(ROOT/"generator_performance.csv",sources)
    (ROOT/"calibration_v2_metrics.json").write_text(json.dumps(metrics,indent=2),encoding="utf-8")
    print(json.dumps(metrics,indent=2))

if __name__=="__main__":
    main()
