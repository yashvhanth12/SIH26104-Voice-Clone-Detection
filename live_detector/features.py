import numpy as np
import librosa
from scipy.fft import dct
SR=16000
N=64000
def windows(y):
    if len(y)<N: return
    for i in range(0,len(y)-N+1,16000): yield y[i:i+N]
def features(y):
    y=np.asarray(y,dtype=np.float32)
    s=np.abs(librosa.stft(y,n_fft=512,win_length=400,hop_length=160))**2
    # Linear-frequency triangular filter bank
    bins=np.arange(257)
    centers=np.linspace(0,256,42)
    bank=np.array([np.maximum(0,np.minimum((bins-a)/(b-a),(c-bins)/(c-b))) for a,b,c in zip(centers,centers[1:],centers[2:])])
    lfcc=dct(np.log(np.maximum(bank@s,1e-10)),axis=0,norm='ortho')[:20]
    mfcc=librosa.feature.mfcc(y=y,sr=SR,n_mfcc=20,n_fft=512,hop_length=160)
    a=[mfcc,librosa.feature.delta(mfcc),lfcc,librosa.feature.spectral_centroid(S=s,sr=SR),librosa.feature.spectral_bandwidth(S=s,sr=SR),librosa.feature.spectral_flatness(S=s),librosa.feature.spectral_rolloff(S=s,sr=SR),librosa.feature.rms(y=y),librosa.feature.zero_crossing_rate(y)]
    return np.concatenate([np.concatenate([v.mean(axis=1),v.std(axis=1)]) for v in a]).astype(np.float32)
