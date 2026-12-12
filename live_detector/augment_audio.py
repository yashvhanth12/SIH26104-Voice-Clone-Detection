"""Training-only augmentation helpers. No original recordings are modified."""
from pathlib import Path
import argparse
import csv
import shutil
import subprocess
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly

SR = 16000
MODES = ("gain","noise","bandpass","reverb","resample","replay","mp3","aac","opus")

def codec(x, mode):
    enc = {"mp3":["-c:a","libmp3lame","-b:a","48k","-f","mp3"],
           "aac":["-c:a","aac","-b:a","48k","-f","adts"],
           "opus":["-c:a","libopus","-b:a","24k","-f","ogg"]}[mode]
    base = ["ffmpeg","-hide_banner","-loglevel","error"]
    encoded = subprocess.run(base+["-f","f32le","-ar",str(SR),"-ac","1","-i","pipe:0"]+enc+["pipe:1"],
                             input=x.astype("<f4").tobytes(),capture_output=True,check=True,timeout=30).stdout
    decoded = subprocess.run(base+["-i","pipe:0","-f","f32le","-ar",str(SR),"-ac","1","pipe:1"],
                             input=encoded,capture_output=True,check=True,timeout=30).stdout
    return np.frombuffer(decoded,dtype="<f4").copy()

def augment(x, rng, mode):
    x = np.asarray(x,dtype=np.float32).copy()
    if x.ndim != 1 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Expected finite mono audio")
    n = len(x)
    if mode == "gain":
        y = x * 10**(rng.uniform(-9,6)/20)
    elif mode == "noise":
        noise = rng.normal(size=n)
        y = x + noise * np.sqrt(np.mean(x*x)+1e-12) / (np.std(noise)+1e-12) * 10**(-rng.uniform(10,30)/20)
    elif mode == "bandpass":
        y = sosfilt(butter(4,[rng.uniform(100,350),rng.uniform(2800,3800)],fs=SR,btype="bandpass",output="sos"),x)
    elif mode in ("reverb","replay"):
        t = np.arange(int(SR*.25))/SR
        ir = rng.normal(size=len(t))*np.exp(-t/rng.uniform(.025,.08))
        ir *= .35/(np.linalg.norm(ir)+1e-12)
        ir[0] += 1
        y = fftconvolve(x,ir)[:n]
        if mode == "replay":
            y = sosfilt(butter(3,[180,5500],fs=SR,btype="bandpass",output="sos"),y)
            y = np.tanh(1.5*y)/1.5
    elif mode == "resample":
        y = resample_poly(resample_poly(x,1,2),2,1)
    elif mode in ("mp3","aac","opus"):
        y = codec(x,mode)
    else:
        raise ValueError(f"Unknown augmentation {mode}")
    y = np.asarray(y,dtype=np.float32)[:n]
    if len(y)<n:
        y = np.pad(y,(0,n-len(y)))
    if not np.isfinite(y).all() or np.sqrt(np.mean(y*y))<.0001:
        raise ValueError("Invalid augmented waveform")
    return np.clip(y,-1,1)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--seed",type=int,default=42)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    manifest=root/"prepared_dataset"/"manifest.csv"
    with manifest.open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    rng=np.random.default_rng(args.seed)
    out=root/"augmentation_preview"
    out.mkdir(exist_ok=True)
    failed=0
    for label in ("0","1"):
        candidates=[r for r in rows if r["split"]=="train" and r["label"]==label]
        if not candidates:
            raise RuntimeError(f"No training examples for class {label}")
        r=candidates[int(rng.integers(len(candidates)))]
        x,sr=sf.read(r["file"],dtype="float32")
        if sr!=SR or x.ndim!=1 or len(x)<64000:
            raise ValueError("Unexpected input format")
        x=x[:64000]
        name="human" if label=="0" else "synthetic"
        sf.write(out/f"{name}_original.wav",x,SR)
        for mode in MODES:
            try:
                y=augment(x,rng,mode)
                sf.write(out/f"{name}_{mode}.wav",y,SR)
                print("OK",name,mode)
            except Exception as e:
                failed+=1
                print("FAILED",name,mode,str(e))
    print("Preview folder:",out)
    print("Failed transformations:",failed)
    if failed:
        raise SystemExit(1)

if __name__=="__main__":
    main()
