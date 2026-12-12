import pathlib,json
import numpy as np
import joblib,torch
from sklearn.metrics import roc_curve,roc_auc_score
from torch.utils.data import DataLoader
from train_cnn import Net,Audio,predict
ROOT=pathlib.Path(__file__).resolve().parent

def evaluate(y,s,lo,hi):
    p=np.where(s<lo,0,np.where(s>=hi,1,-1))
    covered=p!=-1
    return dict(n=int(len(y)),coverage=float(covered.mean()),selective_accuracy=float((p[covered]==y[covered]).mean()) if covered.any() else None,overall_correct=float((p==y).mean()),human_correct=float((p[y==0]==0).mean()),ai_correct=float((p[y==1]==1).mean()),human_false_alarm=float((p[y==0]==1).mean()),ai_missed_as_human=float((p[y==1]==0).mean()),human_uncertain=float((p[y==0]==-1).mean()),ai_uncertain=float((p[y==1]==-1).mean()),auc=float(roc_auc_score(y,s)))

def main():
    torch.set_num_threads(4)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    net=Net().to(device)
    net.load_state_dict(torch.load(ROOT/'cnn_best.pt',map_location=device,weights_only=True))
    config=joblib.load(ROOT/'cnn_fusion_candidate.joblib')
    if config['kind']!='weighted' or config['weight']!=.75:
        raise ValueError('Expected development-selected 75:25 fusion')
    old=joblib.load(ROOT/'fusion_window_scores.joblib')
    def scores(split):
        a,y,g,ids=old[split]
        with np.load(ROOT/('cnn_mel_'+split+'.npz'),allow_pickle=False) as f:
            x,z,p=f['x'],f['y'],f['ids']
        if not np.array_equal(ids,p) or not np.array_equal(y,z):
            raise ValueError('Window alignment mismatch: '+split)
        _,s=predict(net,DataLoader(Audio(x,z),batch_size=32),device)
        return y,config['scaler'].transform(np.column_stack((a[:,0],s)))@np.array([.75,.25]),ids
    y,s,_=scores('val')
    # Strict human decision below lo; synthetic decision at or above hi.
    # Empirical development error targets, not guarantees.
    ai=np.sort(s[y==1]); human=np.sort(s[y==0])
    lo=float(ai[int(np.floor(.01*len(ai)))])
    hi=float(np.nextafter(human[min(len(human)-1,int(np.ceil(.95*len(human)))-1)],np.inf))
    if lo>hi:
        mid=(lo+hi)/2
        lo=hi=mid
    # Preserve an uncertainty region around the operating boundary.
    # Expand by 0.25 standardized fusion-score units as a provisional guard band.
    lo-=.25;hi+=.25
    result=dict(model='weight_0.75',low=lo,high=hi,development=evaluate(y,s,lo,hi),note='Development-derived provisional thresholds; scores are not probabilities. Development reused for model fitting; Piper evaluation exploratory.')
    joblib.dump(dict(fusion=config,low=lo,high=hi),ROOT/'detector_thresholds.joblib')
    y,s,ids=scores('test')
    result['test_windows']=evaluate(y,s,lo,hi)
    groups={}
    for p,l,v in zip(ids,y,s): groups.setdefault(p,(l,[]))[1].append(v)
    ry=np.array([v[0] for v in groups.values()]);rs=np.array([np.mean(v[1]) for v in groups.values()])
    result['test_recordings']=evaluate(ry,rs,lo,hi)
    (ROOT/'calibration_metrics.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
