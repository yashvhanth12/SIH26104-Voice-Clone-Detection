import pathlib,json,csv
import numpy as np
import joblib,torch
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_curve,roc_auc_score,classification_report
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures
from torch.utils.data import DataLoader
from train_cnn import Net,Audio,predict
ROOT=pathlib.Path(__file__).resolve().parent

def main():
    torch.set_num_threads(4)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    net=Net().to(device)
    net.load_state_dict(torch.load(ROOT/'cnn_best.pt',map_location=device,weights_only=True))
    old=joblib.load(ROOT/'fusion_window_scores.joblib')
    d={}
    for split in ('val','test'):
        a,y,g,ids=old[split]
        with np.load(ROOT/('cnn_mel_'+split+'.npz'),allow_pickle=False) as f:
            x,z,p=f['x'],f['y'],f['ids']
        if not np.array_equal(ids,p) or not np.array_equal(y,z):
            raise ValueError('Window alignment mismatch: '+split)
        _,s=predict(net,DataLoader(Audio(x,z),batch_size=32),device)
        d[split]=(np.column_stack((a[:,0],s)),y,g,ids)
    X,y,g,_=d['val'];T,q,_,ids=d['test']
    for seed in range(100):
        a,b=next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=seed).split(X,y,g))
        if len(set(y[a]))==2 and len(set(y[b]))==2: break
    else: raise ValueError('Both development partitions require both classes')
    scaler=StandardScaler().fit(X[a])
    candidates={}
    for w in (1.,.75,.6,.5,.25,0.):
        candidates['weight_'+str(w)]=(scaler.transform(X[b])@np.array([w,1-w]),scaler.transform(T)@np.array([w,1-w]),dict(kind='weighted',scaler=scaler,weight=w))
    for name,model in [('logistic',make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced'))),('nonlinear',make_pipeline(StandardScaler(),PolynomialFeatures(2,include_bias=False),LogisticRegression(class_weight='balanced',C=.1)))]:
        model.fit(X[a],y[a])
        candidates[name]=(model.decision_function(X[b]),model.decision_function(T),dict(kind='stack',model=model))
    reports={};best=None
    for name,(v,p,config) in candidates.items():
        fpr,tpr,ts=roc_curve(y[b],v)
        ok=np.flatnonzero((fpr<=.05)&np.isfinite(ts))
        if not len(ok): continue
        j=max(ok,key=lambda i:(tpr[i],-fpr[i]))
        threshold=float(ts[j])
        key=(float(tpr[j]),float(-fpr[j]),roc_auc_score(y[b],v))
        if best is None or key>best[0]: best=(key,name,config,threshold)
        groups={}
        for path,l,s in zip(ids,q,p): groups.setdefault(path,(l,[]))[1].append(s)
        ry=np.array([v[0] for v in groups.values()]);rp=np.array([np.mean(v[1]) for v in groups.values()])
        reports[name]=dict(threshold=threshold,development_ai_recall=key[0],development_human_recall=1+key[1],development_auc=key[2],test_window_auc=roc_auc_score(q,p),test_window_report=classification_report(q,p>=threshold,output_dict=True,zero_division=0),test_recording_auc=roc_auc_score(ry,rp),test_recording_report=classification_report(ry,rp>=threshold,output_dict=True,zero_division=0))
    if best is None: raise ValueError('No feasible candidate')
    _,name,config,threshold=best
    joblib.dump(dict(config,threshold=threshold,name=name),ROOT/'cnn_fusion_candidate.joblib')
    at=json.loads((ROOT/'metrics_optimized.json').read_text())['threshold']
    ct=json.loads((ROOT/'cnn_metrics.json').read_text())['threshold_logit']
    ac=(T[:,0]>=np.log(at/(1-at)))==q
    cc=(T[:,1]>=ct)==q
    overlap=dict(both_correct=int(sum(ac&cc)),acoustic_only=int(sum(ac&~cc)),cnn_only=int(sum(~ac&cc)),both_wrong=int(sum(~ac&~cc)))
    result=dict(selected_on_development=name,window_error_overlap=overlap,candidates=reports)
    (ROOT/'cnn_fusion_metrics.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
