import pathlib,json,random
import numpy as np
import librosa,joblib,torch
from torch import nn
from torch.utils.data import Dataset,DataLoader,WeightedRandomSampler
from sklearn.metrics import roc_auc_score,roc_curve,classification_report
ROOT=pathlib.Path(__file__).resolve().parent
SR=16000
def mel(w):
    s=librosa.feature.melspectrogram(y=w,sr=SR,n_fft=512,hop_length=320,n_mels=64,power=2)
    return np.clip(10*np.log10(np.maximum(s,1e-10)),-100,30).astype(np.float32)
def cache(split,old):
    path=ROOT/('cnn_mel_'+split+'.npz')
    if path.exists():
        with np.load(path,allow_pickle=False) as f: return f['x'],f['y'],f['ids']
    _,labels,ids=old[split]
    X=[];Y=[];P=[]
    for i,(p,l) in enumerate(dict(zip(ids,labels)).items()):
        w,_=librosa.load(p,sr=SR,mono=True)
        if len(w)<64000: continue
        for start in np.unique(np.linspace(0,len(w)-64000,min(2,1+(len(w)-64000)//SR),dtype=int)):
            a=w[start:start+64000]
            if not np.isfinite(a).all() or np.sqrt(np.mean(a*a))<.0005: continue
            X.append(mel(a).astype(np.float16));Y.append(l);P.append(p)
        if (i+1)%200==0: print('Cache',split,i+1,flush=True)
    x=np.stack(X); y=np.asarray(Y); ids=np.asarray(P)
    np.savez(path,x=x,y=y,ids=ids)
    return x,y,ids
class Audio(Dataset):
    def __init__(self,x,y,train=False): self.x=x;self.y=y;self.train=train
    def __len__(self): return len(self.y)
    def __getitem__(self,i):
        x=self.x[i].astype(np.float32)
        if self.train:
            x+=np.random.uniform(-8,8)
            if np.random.rand()<.5:
                k=np.random.randint(0,60);x[k:k+4,:]=-100
            if np.random.rand()<.5:
                k=np.random.randint(0,180);x[:,k:k+12]=-100
        return torch.from_numpy((x+50)/30).unsqueeze(0),torch.tensor(self.y[i],dtype=torch.float32)
class Net(nn.Module):
    def __init__(self):
        super().__init__()
        layers=[];c=1
        for n in (16,32,64,96):
            layers.extend([nn.Conv2d(c,n,3,padding=1,bias=False),nn.BatchNorm2d(n),nn.ReLU(),nn.MaxPool2d(2)])
            c=n
        self.net=nn.Sequential(*layers,nn.AdaptiveAvgPool2d((2,2)),nn.Flatten(),nn.Dropout(.25),nn.Linear(384,1))
    def forward(self,x): return self.net(x).squeeze(1)
def predict(m,loader,device):
    m.eval();p=[];y=[]
    with torch.inference_mode():
        for a,b in loader:
            p.extend(m(a.to(device)).cpu().numpy());y.extend(b.numpy())
    return np.asarray(y),np.asarray(p)
def main():
    random.seed(42);np.random.seed(42);torch.manual_seed(42);torch.set_num_threads(4)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    old=joblib.load(ROOT/'optimization_features.joblib')
    x,y,_=cache('train',old);v,z,_=cache('val',old)
    weights=1/np.bincount(y.astype(int))[y.astype(int)]
    train=DataLoader(Audio(x,y,True),batch_size=32,sampler=WeightedRandomSampler(weights,len(y),replacement=True))
    val=DataLoader(Audio(v,z),batch_size=32)
    m=Net().to(device);opt=torch.optim.AdamW(m.parameters(),lr=.001);loss=nn.BCEWithLogitsLoss()
    checkpoint=ROOT/'cnn_checkpoint.pt';best=-1.;stale=0;start=0
    if checkpoint.exists():
        state=torch.load(checkpoint,map_location=device,weights_only=True)
        m.load_state_dict(state['model']);opt.load_state_dict(state['optimizer']);best=state['best'];stale=state['stale'];start=state['epoch']+1
    for epoch in range(start,20):
        m.train();total=0
        for i,(a,b) in enumerate(train):
            opt.zero_grad();l=loss(m(a.to(device)),b.to(device));l.backward();opt.step();total+=l.item()
            if (i+1)%100==0: print('Epoch',epoch+1,'batch',i+1,'/',len(train),flush=True)
        yy,p=predict(m,val,device);auc=float(roc_auc_score(yy,p))
        print('Epoch',epoch+1,'loss',total/len(train),'val AUC',auc,flush=True)
        if auc>best:
            best=auc;stale=0;torch.save(m.state_dict(),ROOT/'cnn_best.pt')
        else: stale+=1
        torch.save(dict(model=m.state_dict(),optimizer=opt.state_dict(),best=best,stale=stale,epoch=epoch),checkpoint)
        if stale>=4: break
    m.load_state_dict(torch.load(ROOT/'cnn_best.pt',map_location=device,weights_only=True))
    yy,p=predict(m,val,device);fpr,tpr,ts=roc_curve(yy,p)
    ok=np.flatnonzero((fpr<=.05)&np.isfinite(ts));j=max(ok,key=lambda i:(tpr[i],-fpr[i]))
    threshold=float(ts[j])
    t,q,ids=cache('test',old);yy,p=predict(m,DataLoader(Audio(t,q),batch_size=32),device)
    groups={}
    for k,l,s in zip(ids,yy,p): groups.setdefault(k,(l,[]))[1].append(s)
    ry=np.array([a[0] for a in groups.values()]);rp=np.array([np.mean(a[1]) for a in groups.values()])
    report=dict(threshold_logit=threshold,validation_auc=best,validation_ai_recall=float(tpr[j]),validation_human_recall=float(1-fpr[j]),test_window_auc=roc_auc_score(yy,p),test_window_report=classification_report(yy,p>=threshold,output_dict=True,zero_division=0),test_recording_auc=roc_auc_score(ry,rp),test_recording_report=classification_report(ry,rp>=threshold,output_dict=True,zero_division=0))
    (ROOT/'cnn_metrics.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__': main()
