import csv,json,time,pathlib
import numpy as np
import librosa,joblib
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import classification_report,roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from features import features,windows,SR
ROOT=pathlib.Path(__file__).resolve().parent
def main():
    rows=list(csv.DictReader((ROOT/'data_v2/manifest.csv').open(encoding='utf8')))
    # Group connected speakers and paired text IDs to prevent cross-split leakage.
    parent={}
    def find(x):
        parent.setdefault(x,x)
        if parent[x]!=x: parent[x]=find(parent[x])
        return parent[x]
    for r in rows:
        a=find('speaker:'+r['source']+':'+r['speaker']);b=find('text:'+r['text_id']);parent[a]=b
    groups=[find('text:'+r['text_id']) for r in rows]
    if len(set(groups))<3: raise ValueError('Insufficient independent speaker/text groups. Collect disjoint speaker and text pools for each split.')
    train,rest=next(GroupShuffleSplit(n_splits=1,test_size=.3,random_state=42).split(rows,groups=groups))
    v,t=next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=42).split(rest,groups=np.array(groups)[rest]))
    def load(indices):
        X=[];Y=[]
        for i in indices:
            r=rows[i];y,_=librosa.load(ROOT/'data_v2'/r['file'],sr=SR,mono=True)
            for w in windows(y):
                X.append(features(w));Y.append(int(r['label']))
        if len(set(Y))!=2: raise ValueError('Each split needs both classes and usable four-second speech.')
        return np.array(X),np.array(Y)
    X,y=load(train);V,z=load(rest[v]);T,q=load(rest[t])
    models={'logistic':make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000)), 'forest':RandomForestClassifier(n_estimators=150,random_state=42,n_jobs=-1),'xgb':XGBClassifier(n_estimators=150,max_depth=4,random_state=42,n_jobs=4)}
    scores={}
    for name,m in models.items():
        m.fit(X,y);scores[name]=roc_auc_score(z,m.predict_proba(V)[:,1])
    name=max(scores,key=scores.get);m=models[name];start=time.perf_counter();p=m.predict_proba(T)[:,1];elapsed=(time.perf_counter()-start)/len(T)
    report={'selected':name,'validation_auc':scores,'test_auc':roc_auc_score(q,p),'test_report':classification_report(q,p>=.5,output_dict=True,zero_division=0),'model_seconds_per_window':elapsed,'window_counts':[len(X),len(V),len(T)]}
    joblib.dump(m,ROOT/'model.joblib');(ROOT/'metrics.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
