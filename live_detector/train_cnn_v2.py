import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
import librosa
import soundfile as sf
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from sklearn.metrics import roc_curve, roc_auc_score, classification_report, confusion_matrix, balanced_accuracy_score
from augment_audio import augment, MODES

ROOT=Path(__file__).resolve().parent
N=64000

def mel(x):
    p=librosa.feature.melspectrogram(y=x,sr=16000,n_fft=512,hop_length=320,n_mels=128)
    return np.clip(librosa.power_to_db(p,ref=1.0,top_db=None),-100,30).astype(np.float16)

class AudioDataset(Dataset):
    def __init__(self,x,y,training=False):
        self.x,self.y,self.training=x,y,training
    def __len__(self):
        return len(self.y)
    def __getitem__(self,i):
        a=self.x[i].astype(np.float32)
        if self.training:
            a+=np.random.uniform(-6,6)
        a=(a+50)/30
        d=librosa.feature.delta(a)
        dd=librosa.feature.delta(a,order=2)
        z=np.stack([a,d,dd]).astype(np.float32)
        if self.training:
            f=np.random.randint(0,117)
            t=np.random.randint(0,z.shape[-1]-12)
            z[:,f:f+8,:]=0
            z[:,:,t:t+12]=0
        return torch.from_numpy(z),torch.tensor(self.y[i],dtype=torch.float32)

class Block(nn.Module):
    def __init__(self,a,b):
        super().__init__()
        self.body=nn.Sequential(nn.Conv2d(a,b,3,padding=1,bias=False),nn.BatchNorm2d(b),nn.ReLU(),nn.Conv2d(b,b,3,padding=1,bias=False),nn.BatchNorm2d(b))
        self.skip=nn.Sequential(nn.Conv2d(a,b,1,bias=False),nn.BatchNorm2d(b))
    def forward(self,x):
        return nn.functional.max_pool2d(torch.relu(self.body(x)+self.skip(x)),2)

class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(Block(3,16),Block(16,32),Block(32,64),Block(64,96),nn.AdaptiveAvgPool2d((2,2)),nn.Flatten(),nn.Dropout(.3),nn.Linear(384,1))
    def forward(self,x):
        return self.net(x).squeeze(1)

def prepare(no_codecs,rebuild):
    manifest=ROOT/"prepared_dataset"/"manifest.csv"
    signature=hashlib.sha256(manifest.read_bytes()+Path(__file__).read_bytes()+(ROOT/"augment_audio.py").read_bytes()+str(no_codecs).encode()).hexdigest()[:16]
    folder=ROOT/"cnn_v2_cache"/signature
    folder.mkdir(parents=True,exist_ok=True)
    with manifest.open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    groups={}
    for r in rows:
        if r["group"] in groups and groups[r["group"]]!=r["split"]:
            raise ValueError("Group leakage")
        groups[r["group"]]=r["split"]
    result={}
    for split in ("train","val","test"):
        path=folder/(split+".npz")
        if rebuild or not path.exists():
            X,y,ids=[],[],[]
            rng=np.random.default_rng(42)
            subset=[r for r in rows if r["split"]==split]
            for i,r in enumerate(subset):
                x,sr=sf.read(r["file"],dtype="float32")
                if sr!=16000 or x.ndim!=1 or len(x)<N:
                    raise ValueError(r["file"])
                for start in ([0,len(x)-N] if len(x)>=N+16000 else [0]):
                    w=x[start:start+N]
                    if np.sqrt(np.mean(w*w))<.0005:
                        continue
                    variants=[w]
                    if split=="train":
                        variants.append(augment(w,rng,str(rng.choice(MODES[:6] if no_codecs else MODES))))
                    for v in variants:
                        X.append(mel(v))
                        y.append(int(r["label"]))
                        ids.append(r["file"])
                if (i+1)%100==0:
                    print(split,i+1,len(subset),flush=True)
            if len(set(y))!=2:
                raise ValueError("Missing class in "+split)
            tmp=path.with_suffix(".tmp.npz")
            np.savez(tmp,x=np.asarray(X),y=np.asarray(y),ids=np.asarray(ids))
            tmp.replace(path)
        with np.load(path,allow_pickle=False) as f:
            result[split]=(f["x"],f["y"],f["ids"])
    return result,signature

def aggregate(y,scores,ids):
    groups={}
    for label,score,p in zip(y,scores,ids):
        if p not in groups:
            groups[p]=(label,[])
        groups[p][1].append(score)
    return np.asarray([v[0] for v in groups.values()]),np.asarray([np.mean(v[1]) for v in groups.values()])

def threshold_for(y,s):
    fpr,tpr,t=roc_curve(y,s,drop_intermediate=False)
    valid=np.flatnonzero((fpr<=.05)&np.isfinite(t))
    if not len(valid):
        return float(np.nextafter(s.max(),np.inf))
    return float(t[max(valid,key=lambda i:(tpr[i],-fpr[i],t[i]))])

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--epochs",type=int,default=40)
    ap.add_argument("--batch-size",type=int,default=32)
    ap.add_argument("--no-codecs",action="store_true")
    ap.add_argument("--rebuild",action="store_true")
    args=ap.parse_args()
    np.random.seed(42)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Device:",device)
    data,signature=prepare(args.no_codecs,args.rebuild)
    x,y,_=data["train"]
    weights=1/np.bincount(y)[y]
    sampler=WeightedRandomSampler(torch.as_tensor(weights,dtype=torch.double),len(y),replacement=True)
    train=DataLoader(AudioDataset(x,y,True),batch_size=args.batch_size,sampler=sampler,num_workers=0)
    model=Net().to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=.0003)
    scheduler=torch.optim.lr_scheduler.ReduceLROnPlateau(opt,mode="max",patience=2,factor=.5)
    loss=nn.BCEWithLogitsLoss()
    def evaluate(split):
        x,y,ids=data[split]
        loader=DataLoader(AudioDataset(x,y),batch_size=args.batch_size,num_workers=0)
        model.eval()
        scores=[]
        with torch.inference_mode():
            for a,_ in loader:
                scores.extend(model(a.to(device)).cpu().numpy())
        return aggregate(y,scores,ids)
    best=None
    stale=0
    for epoch in range(args.epochs):
        model.train()
        total=0.
        for a,b in train:
            opt.zero_grad(set_to_none=True)
            l=loss(model(a.to(device)),b.to(device))
            l.backward()
            opt.step()
            total+=l.item()
        labels,scores=evaluate("val")
        threshold=threshold_for(labels,scores)
        tn,fp,fn,tp=confusion_matrix(labels,scores>=threshold,labels=[0,1]).ravel()
        auc=float(roc_auc_score(labels,scores))
        key=(float(tp/(tp+fn)),float(tn/(tn+fp)),auc)
        scheduler.step(auc)
        print("Epoch",epoch+1,"loss",total/len(train),"val recall",key,"threshold",threshold,flush=True)
        checkpoint=dict(model=model.state_dict(),threshold=threshold,epoch=epoch+1,signature=signature,validation=key)
        torch.save(dict(**checkpoint,optimizer=opt.state_dict(),scheduler=scheduler.state_dict()),ROOT/"cnn_v2_checkpoint.pt")
        if best is None or key>best:
            best=key
            stale=0
            torch.save(checkpoint,ROOT/"cnn_v2_best.pt")
        else:
            stale+=1
            if stale>=7:
                break
    saved=torch.load(ROOT/"cnn_v2_best.pt",map_location=device,weights_only=True)
    model.load_state_dict(saved["model"])
    labels,scores=evaluate("test")
    pred=scores>=saved["threshold"]
    metrics=dict(validation=saved["validation"],threshold=saved["threshold"],test_auc=float(roc_auc_score(labels,scores)),test_balanced_accuracy=float(balanced_accuracy_score(labels,pred)),test_report=classification_report(labels,pred,labels=[0,1],target_names=["human","synthetic"],output_dict=True,zero_division=0),test_confusion=confusion_matrix(labels,pred,labels=[0,1]).tolist())
    (ROOT/"cnn_v2_metrics.json").write_text(json.dumps(metrics,indent=2),encoding="utf-8")
    print(json.dumps(metrics,indent=2))

if __name__=="__main__":
    main()
