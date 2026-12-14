"""Train a candidate CNN on streamed labelled audio; never save raw audio.
Inspect dataset terms and schema before use. Official train split only.
"""
import argparse,io,os
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa
import torch
from datasets import load_dataset,Audio
from train_cnn_v2 import Net,mel,AudioDataset

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dataset",required=True)
    p.add_argument("--config",default=None)
    p.add_argument("--revision",required=True)
    p.add_argument("--label-column",default="label")
    p.add_argument("--real")
    p.add_argument("--fake")
    p.add_argument("--count",type=int,default=20000)
    p.add_argument("--batch",type=int,default=16)
    p.add_argument("--inspect",action="store_true")
    a=p.parse_args()
    if not a.inspect and (a.real is None or a.fake is None or a.real==a.fake or a.count<2 or a.count%2 or a.batch<2 or a.batch%2): p.error("Invalid arguments")
    ds=load_dataset(a.dataset,a.config,split="train",streaming=True,revision=a.revision)
    print("Schema:",ds.features,flush=True)
    if a.inspect:
        for r in ds.take(5):
            print({k:v for k,v in r.items() if k!="audio"})
        return
    if ds.features is not None and ("audio" not in ds.features or a.label_column not in ds.features):
        p.error("Dataset must expose audio and label columns; protocol-only datasets cannot be trained directly")
    ds=ds.cast_column("audio",Audio(decode=False))
    torch.manual_seed(42)
    torch.set_num_threads(4)
    device="cuda" if torch.cuda.is_available() else "cpu"
    net=Net().to(device)
    opt=torch.optim.AdamW(net.parameters(),lr=0.0003)
    rng=np.random.default_rng(42)
    counts=[0,0]
    queues=[[],[]]
    target=a.count//2
    step=0
    half=a.batch//2
    out=Path(__file__).resolve().parent / "cnn_stream_candidate.pt"
    if out.exists(): p.error("Candidate exists; rename it before starting a new run")
    print("Device:",device,flush=True)
    def train(n):
        nonlocal step
        items=queues[0][:n]+queues[1][:n]
        del queues[0][:n]; del queues[1][:n]
        x=torch.stack(items).to(device)
        y=torch.tensor([0.]*n+[1.]*n,device=device)
        net.train()
        opt.zero_grad()
        loss=torch.nn.functional.binary_cross_entropy_with_logits(net(x).reshape(-1),y)
        loss.backward()
        opt.step()
        step+=1
        if step%50==0:
            print("step",step,"accepted",counts,"loss",float(loss),flush=True)
            save()
    def save():
        tmp=out.with_suffix(".tmp")
        torch.save(dict(model=net.state_dict(),optimizer=opt.state_dict(),counts=counts,step=step,dataset=a.dataset,revision=a.revision),tmp)
        os.replace(tmp,out)
    for r in ds.shuffle(seed=42,buffer_size=128):
        label=str(r[a.label_column])
        if label not in (a.real,a.fake): raise ValueError("Unknown label: "+label)
        y=int(label==a.fake)
        if counts[y]>=target or len(queues[y])>=half: continue
        audio=r["audio"]
        try:
            if not audio.get("bytes"): continue
            x,sr=sf.read(io.BytesIO(audio["bytes"]),dtype="float32",always_2d=True)
            x=librosa.resample(x.mean(axis=1),orig_sr=sr,target_sr=16000)
            if len(x)<64000 or not np.isfinite(x).all(): continue
            i=int(rng.integers(len(x)-64000+1))
            w=x[i:i+64000]
            if np.mean(np.sqrt(np.mean(w.reshape(-1,320)**2,axis=1))>=.0005)<.25: continue
            if rng.random()<.5:
                w=w+rng.normal(0,max(float(np.std(w)),.0001)*.03,len(w)).astype(np.float32)
            z,_=AudioDataset(np.asarray([mel(w)]),np.asarray([y]))[0]
        except (ValueError,RuntimeError) as e:
            print("Skipped audio:",e,flush=True)
            continue
        queues[y].append(z)
        counts[y]+=1
        if min(map(len,queues))>=half: train(half)
        if min(counts)>=target: break
    if min(map(len,queues)): train(min(map(len,queues)))
    if not step: raise RuntimeError("No balanced batches")
    save()
    print("Candidate saved; independent validation required.",counts,flush=True)
    if min(counts)<target:
        raise RuntimeError("Stream exhausted before requested balanced target; checkpoint is partial")
if __name__=="__main__":
    main()
