import argparse
import csv
import json
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
import joblib
from train_cnn_v2 import Net, mel, AudioDataset
from augment_audio import augment, MODES
from calibrate_v2 import evaluate

ROOT=Path(__file__).resolve().parent
N=64000

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--manifest",type=Path,default=ROOT/"prepared_dataset"/"manifest.csv")
    ap.add_argument("--per-class",type=int,default=200)
    ap.add_argument("--batch-size",type=int,default=16)
    ap.add_argument("--no-codecs",action="store_true")
    args=ap.parse_args()
    if args.per_class<1 or args.batch_size<1:
        ap.error("Positive sample and batch sizes required")
    torch.set_num_threads(4)
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    net=Net().to(device)
    net.load_state_dict(torch.load(ROOT/"cnn_v2_best.pt",map_location=device,weights_only=True)["model"])
    net.eval()
    thresholds=joblib.load(ROOT/"detector_v2_thresholds.joblib")
    low,high=thresholds["low"],thresholds["high"]
    rl,rh=thresholds["recording_low"],thresholds["recording_high"]
    with args.manifest.open(encoding="utf-8-sig") as f:
        rows=[r for r in csv.DictReader(f) if r["split"]=="test"]
    rng=np.random.default_rng(42)
    selected=[]
    for label in (0,1):
        subset=[r for r in rows if int(r["label"])==label]
        if not subset:
            raise ValueError("Missing class")
        selected.extend(subset[i] for i in rng.choice(len(subset),min(len(subset),args.per_class),replace=False))
    samples=[]
    for r in selected:
        p=ROOT/Path(r["file"])
        x,sr=sf.read(p,dtype="float32")
        if sr!=16000 or x.ndim!=1 or len(x)<N or not np.isfinite(x).all():
            raise ValueError(str(p))
        windows=[x[s:s+N] for s in ([0,len(x)-N] if len(x)>=N+16000 else [0])]
        windows=[w for w in windows if np.sqrt(np.mean(w*w))>=.0005]
        if windows:
            samples.append((r,windows))
        else:
            print("Excluded silent recording:",p,flush=True)
    modes=["clean"]+list(MODES[:6] if args.no_codecs else MODES)
    results={}
    table=[]
    for mode in modes:
        rng=np.random.default_rng(123)
        records=[]
        windows=[]
        for i,(r,ws) in enumerate(samples):
            scores=[]
            for w in ws:
                v=w if mode=="clean" else augment(w,rng,mode)
                z,_=AudioDataset(np.asarray([mel(v)]),np.asarray([0]))[0]
                with torch.inference_mode():
                    score=float(net(z[None].to(device)).cpu().item())
                if not np.isfinite(score):
                    raise ValueError("Nonfinite model score")
                scores.append(score)
                windows.append((int(r["label"]),score,r.get("source","unknown")))
            records.append((int(r["label"]),float(np.mean(scores)),r.get("source","unknown")))
            if (i+1)%100==0:
                print(mode,i+1,len(samples),flush=True)
        results[mode]={"recording":evaluate(records,rl,rh),"window":evaluate(windows,low,high)}
        for level,m in results[mode].items():
            table.append(dict(condition=mode,level=level,**{k:v for k,v in m.items() if k!="confusion_human_ai_uncertain"}))
        print(mode,results[mode],flush=True)
    output=dict(model="cnn_v2",manifest=str(args.manifest),sampled=len(selected),evaluated=len(samples),thresholds=dict(window=[low,high],recording=[rl,rh]),independent_evaluation_verified=False,conditions=results)
    (ROOT/"robustness_v2_metrics.json").write_text(json.dumps(output,indent=2),encoding="utf-8")
    with (ROOT/"robustness_v2_comparison.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)

if __name__=="__main__":
    main()
