from pathlib import Path
from collections import deque
import time
import numpy as np
import joblib
import torch
from features import features
from train_cnn import Net,mel

ROOT=Path(__file__).resolve().parent

class Detector:
    def __init__(self):
        torch.set_num_threads(4)
        self.device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.acoustic=joblib.load(ROOT/'model_optimized.joblib')
        bundle=joblib.load(ROOT/'detector_thresholds.joblib')
        self.config=bundle['fusion']
        self.low=float(bundle['low'])
        self.high=float(bundle['high'])
        self.net=Net().to(self.device)
        self.net.load_state_dict(torch.load(ROOT/'cnn_best.pt',map_location=self.device,weights_only=True))
        self.net.eval()
        if self.config['kind']!='weighted' or not self.low<self.high:
            raise ValueError('Invalid detector configuration')

    def score(self,w):
        w=np.asarray(w,dtype=np.float32)
        if w.shape!=(64000,) or not np.isfinite(w).all():
            raise ValueError('Expected 64000 finite mono samples')
        a=float(self.acoustic.decision_function(features(w)[None,:])[0])
        x=mel(w).astype(np.float16).astype(np.float32)
        x=torch.from_numpy((x+50)/30)[None,None].to(self.device)
        with torch.inference_mode():
            c=float(self.net(x).item())
        z=self.config['scaler'].transform([[a,c]])[0]
        weight=self.config['weight']
        s=float(z@np.array([weight,1-weight]))
        if not np.isfinite(s): raise ValueError('Nonfinite model score')
        return s

    def classify(self,s):
        return 'likely human' if s<self.low else 'likely synthetic' if s>=self.high else 'uncertain'

class Session:
    def __init__(self,detector,smoothing=1):
        if smoothing<1: raise ValueError('Invalid smoothing length')
        self.detector=detector
        self.history=deque(maxlen=smoothing)

    def analyze(self,w):
        start=time.perf_counter()
        w=np.asarray(w,dtype=np.float32)
        if w.shape!=(64000,) or not np.isfinite(w).all():
            self.history.clear()
            return dict(status='invalid audio',fusion_score=None)
        frames=w.reshape(-1,320)
        rms=np.sqrt(np.mean(frames**2,axis=1))
        active=float(np.mean(rms>=.0005))
        clipping=float(np.mean(np.abs(w)>=.999))
        if active<.25 or clipping>.05:
            self.history.clear()
            return dict(status='waiting for speech' if active<.25 else 'poor audio quality',fusion_score=None,active_fraction=active,clipping_fraction=clipping)
        raw=self.detector.score(w)
        self.history.append(raw)
        score=float(np.median(self.history))
        return dict(status=self.detector.classify(score),fusion_score=score,raw_score=raw,low=self.detector.low,high=self.detector.high,active_fraction=active,clipping_fraction=clipping,inference_ms=round((time.perf_counter()-start)*1000,2))

if __name__=='__main__':
    import argparse,json,librosa
    parser=argparse.ArgumentParser()
    parser.add_argument('audio')
    parser.add_argument('--smoothing',type=int,default=1)
    args=parser.parse_args()
    d=Detector()
    session=Session(d,args.smoothing)
    w,_=librosa.load(args.audio,sr=16000,mono=True)
    if len(w)<64000: raise SystemExit('Need at least four seconds of audio')
    for i in range(0,len(w)-64000+1,16000):
        print(json.dumps(dict(start_seconds=i/16000,**session.analyze(w[i:i+64000]))),flush=True)
