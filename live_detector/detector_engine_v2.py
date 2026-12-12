from pathlib import Path
from collections import deque
import time
import argparse
import json
import numpy as np
import torch
import joblib
import librosa
from train_cnn_v2 import Net, mel, AudioDataset

ROOT=Path(__file__).resolve().parent
N=64000

class Detector:
    def __init__(self):
        torch.set_num_threads(4)
        self.device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.net=Net().to(self.device)
        self.net.load_state_dict(torch.load(ROOT/"cnn_v2_best.pt",map_location=self.device,weights_only=True)["model"])
        self.net.eval()
        config=joblib.load(ROOT/"detector_v2_thresholds.joblib")
        self.low,self.high=float(config["low"]),float(config["high"])
        if not np.isfinite([self.low,self.high]).all() or self.low>self.high:
            raise ValueError("Invalid thresholds")
    def score(self,w):
        w=np.asarray(w,dtype=np.float32)
        if w.shape!=(N,) or not np.isfinite(w).all():
            raise ValueError("Expected 64000 finite samples")
        z,_=AudioDataset(np.asarray([mel(w)]),np.asarray([0]))[0]
        with torch.inference_mode():
            s=float(self.net(z[None].to(self.device)).cpu().item())
        if not np.isfinite(s):
            raise ValueError("Nonfinite score")
        return s

class Session:
    def __init__(self,detector,smoothing=1):
        self.detector=detector
        self.history=deque(maxlen=max(1,min(5,int(smoothing))))
    def analyze(self,w):
        t=time.perf_counter()
        w=np.asarray(w,dtype=np.float32)
        if w.shape!=(N,) or not np.isfinite(w).all():
            raise ValueError("Invalid window")
        active=float(np.mean(np.sqrt(np.mean(w.reshape(-1,320)**2,axis=1))>=.0005))
        clipping=float(np.mean(np.abs(w)>=.999))
        out=dict(active_fraction=active,clipping_fraction=clipping,low=self.detector.low,high=self.detector.high,score_is_probability=False,model="cnn_v2")
        if active<.25 or clipping>.05:
            self.history.clear()
            out.update(status="waiting for speech" if active<.25 else "poor audio",fusion_score=None,raw_score=None)
        else:
            raw=self.detector.score(w)
            self.history.append(raw)
            s=float(np.median(self.history))
            status="likely human" if s<self.detector.low else "likely synthetic" if s>=self.detector.high else "uncertain"
            out.update(status=status,fusion_score=s,raw_score=raw)
        out["inference_ms"]=(time.perf_counter()-t)*1000
        return out

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("file")
    p.add_argument("--smoothing",type=int,default=1)
    a=p.parse_args()
    x,_=librosa.load(a.file,sr=16000,mono=True)
    if len(x)<N:
        p.error("At least four seconds required")
    session=Session(Detector(),a.smoothing)
    for start in range(0,len(x)-N+1,16000):
        print(json.dumps(dict(start_seconds=start/16000,**session.analyze(x[start:start+N]))),flush=True)
