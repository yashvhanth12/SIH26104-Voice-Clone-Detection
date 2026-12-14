"""Evaluate consented/licensed recordings, grouped by source video or speaker.
CSV: file,label,split,group (0 human, 1 synthetic; val/test).
Do not use predictions as labels. Keep test untouched during calibration.
"""
import argparse,csv,json
from pathlib import Path
import numpy as np
import librosa
import torch
from sklearn.metrics import roc_curve,roc_auc_score,confusion_matrix,balanced_accuracy_score
from transformers import AutoFeatureExtractor,AutoModelForAudioClassification
from detector_engine_v2 import Detector

MODEL="garystafford/wav2vec2-deepfake-voice-detector"
class Modern:
    def __init__(self):
        self.device="cuda" if torch.cuda.is_available() else "cpu"
        self.processor=AutoFeatureExtractor.from_pretrained(MODEL)
        self.net=AutoModelForAudioClassification.from_pretrained(MODEL,use_safetensors=True).to(self.device).eval()
        if self.net.config.num_labels!=2:
            raise ValueError("Expected binary classifier")
        print("Model labels:",self.net.config.id2label,flush=True)
    def score(self,w):
        inputs=self.processor(w,sampling_rate=16000,return_tensors="pt")
        with torch.inference_mode():
            z=self.net(**{k:v.to(self.device) for k,v in inputs.items()}).logits[0]
        return float((z[1]-z[0]).item())

def main():
    p=argparse.ArgumentParser()
    p.add_argument("manifest",type=Path)
    a=p.parse_args()
    rows=list(csv.DictReader(a.manifest.open(encoding="utf-8-sig")))
    groups={s:{r["group"] for r in rows if r["split"]==s} for s in ("val","test")}
    if groups["val"] & groups["test"] or any(not r["group"] or r["split"] not in groups for r in rows):
        raise ValueError("Invalid or overlapping groups")
    paths=[(a.manifest.parent/r["file"]).resolve() for r in rows]
    if len(set(paths))!=len(paths):
        raise ValueError("Duplicate recording paths")
    for s in groups:
        if {int(r["label"]) for r in rows if r["split"]==s}!={0,1}:
            raise ValueError("Both labels required in each split")
    old,new=Detector(),Modern()
    records=[]
    for r,path in zip(rows,paths):
        x,_=librosa.load(path,sr=16000,mono=True)
        scores=[]
        for i in range(0,len(x)-63999,64000):
            w=x[i:i+64000]
            if np.isfinite(w).all() and np.mean(np.sqrt(np.mean(w.reshape(-1,320)**2,axis=1))>=.0005)>=.25 and np.mean(abs(w)>=.999)<=.05:
                scores.append([old.score(w),new.score(w)])
        if not scores:
            print("Rejected:",path,flush=True)
            continue
        records.append(dict(file=str(path),label=int(r["label"]),split=r["split"],group=r["group"],scores=np.mean(scores,axis=0).tolist()))
        print(records[-1],flush=True)
    report={}
    for j,name in enumerate(("cnn_v2","wav2vec2")):
        def data(split):
            rr=[r for r in records if r["split"]==split]
            return np.array([r["label"] for r in rr]),np.array([r["scores"][j] for r in rr])
        y,s=data("val")
        fpr,tpr,thresholds=roc_curve(y,s,drop_intermediate=False)
        valid=np.where((fpr<=.05)&np.isfinite(thresholds))[0]
        if not len(valid): raise ValueError("No finite threshold")
        k=max(valid,key=lambda i:(tpr[i],-fpr[i]))
        t=float(thresholds[k])
        yt,st=data("test")
        pred=st>=t
        report[name]=dict(threshold=t,validation_ai_recall=float(tpr[k]),validation_human_recall=float(1-fpr[k]),test_auc=roc_auc_score(yt,st),test_balanced_accuracy=balanced_accuracy_score(yt,pred),test_confusion=confusion_matrix(yt,pred,labels=[0,1]).tolist())
    Path("modern_benchmark.json").write_text(json.dumps(dict(report=report,records=records),indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__":
    main()
