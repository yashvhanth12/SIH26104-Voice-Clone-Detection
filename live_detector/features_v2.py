"""Fixed-length acoustic features for four-second 16 kHz mono windows."""
import numpy as np
import librosa
import parselmouth
from parselmouth.praat import call
from scipy.fft import dct

SR=16000
N=64000
FFT=512
HOP=160

def features_v2(audio):
    x=np.asarray(audio,dtype=np.float32)
    if x.shape!=(N,) or not np.isfinite(x).all():
        raise ValueError("Expected 64000 finite mono samples")
    mag=np.abs(librosa.stft(x,n_fft=FFT,hop_length=HOP,win_length=400))
    power=mag**2
    mel=librosa.feature.melspectrogram(S=power,sr=SR,n_fft=FFT,n_mels=40)
    mfcc=librosa.feature.mfcc(S=librosa.power_to_db(mel,ref=1.0),n_mfcc=20)
    hz=np.linspace(0,SR/2,FFT//2+1)
    edges=np.linspace(0,SR/2,42)
    bank=np.maximum(0,np.minimum((hz[None,:]-edges[:-2,None])/(edges[1:-1,None]-edges[:-2,None]),(edges[2:,None]-hz[None,:])/(edges[2:,None]-edges[1:-1,None])))
    lfcc=dct(np.log(np.maximum(bank@power,1e-10)),type=2,axis=0,norm="ortho")[:20]
    out=[]
    def stats(a):
        a=np.atleast_2d(a)
        out.extend(np.mean(a,axis=1))
        out.extend(np.std(a,axis=1))
    for c in (mfcc,lfcc):
        stats(c)
        stats(librosa.feature.delta(c))
        stats(librosa.feature.delta(c,order=2))
    p=power/np.maximum(power.sum(axis=0,keepdims=True),1e-12)
    stats(-np.sum(p*np.log(np.maximum(p,1e-12)),axis=0)/np.log(p.shape[0]))
    stats(np.sqrt(np.sum(np.diff(np.sqrt(p),axis=1)**2,axis=0)))
    stats(librosa.feature.spectral_flatness(S=mag))
    stats(librosa.feature.spectral_centroid(S=mag,sr=SR))
    stats(librosa.feature.spectral_bandwidth(S=mag,sr=SR))
    stats(librosa.feature.spectral_rolloff(S=mag,sr=SR))
    stats(librosa.feature.rms(y=x,frame_length=400,hop_length=HOP))
    stats(librosa.feature.zero_crossing_rate(x,frame_length=400,hop_length=HOP))
    snd=parselmouth.Sound(x,sampling_frequency=SR)
    pitch=snd.to_pitch(time_step=.01,pitch_floor=65,pitch_ceiling=500)
    f0=pitch.selected_array["frequency"]
    voiced=f0[f0>0]
    out.extend([float(np.mean(f0>0)),float(np.mean(voiced)) if len(voiced) else 0,float(np.std(voiced)) if len(voiced) else 0])
    def optional(fn):
        try:
            v=float(fn())
            return (v,1.) if np.isfinite(v) else (0.,0.)
        except Exception:
            return (0.,0.)
    out.extend(optional(lambda:call(snd.to_harmonicity_cc(),"Get mean",0,0)))
    try:
        pulses=call(snd,"To PointProcess (periodic, cc)",65,500)
    except Exception:
        pulses=None
    out.extend(optional(lambda:call(pulses,"Get jitter (local)",0,0,.0001,.02,1.3)))
    out.extend(optional(lambda:call([snd,pulses],"Get shimmer (local)",0,0,.0001,.02,1.3,1.6)))
    result=np.asarray(out,dtype=np.float32)
    if not np.isfinite(result).all():
        raise ValueError("Non-finite features")
    return result

if __name__=="__main__":
    import csv
    import time
    from pathlib import Path
    import soundfile as sf
    root=Path(__file__).resolve().parent
    with (root/"prepared_dataset"/"manifest.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    for label in ("0","1"):
        row=next(r for r in rows if r["label"]==label and r["split"]=="train")
        x,sr=sf.read(row["file"],dtype="float32")
        if sr!=SR:
            raise ValueError("Unexpected sample rate")
        t=time.perf_counter()
        v=features_v2(x[:N])
        print("Class",label,"features",v.shape,"finite",np.isfinite(v).all(),"ms",round((time.perf_counter()-t)*1000,2))
