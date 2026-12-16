from __future__ import annotations
import numpy as np
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_score, recall_score, f1_score, average_precision_score, confusion_matrix
from .core import features, digest, read, save

def split_groups(episodes):
    groups=np.array([e['group'] for e in episodes]); y=np.array([e['label']=='failure' for e in episodes])
    if len(set(groups))<5: raise ValueError('At least five independent scene/session groups are required')
    for seed in range(42,142):
        train, rest=next(GroupShuffleSplit(n_splits=1,test_size=.4,random_state=seed).split(y,groups=groups))
        val,test=next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=seed).split(y[rest],groups=groups[rest]))
        parts={'train':train,'validation':rest[val],'test':rest[test]}
        if all(len(set(y[v]))==2 for v in parts.values()):
            return {e['id']:name for name,indices in parts.items() for e in [episodes[i] for i in indices]}
    raise ValueError('Cannot form grouped splits containing both outcomes; collect more independent groups')

def metric(y,s,t):
    p=s>=t
    return dict(precision=float(precision_score(y,p,zero_division=0)),recall=float(recall_score(y,p,zero_division=0)),
                f1=float(f1_score(y,p,zero_division=0)),pr_auc=float(average_precision_score(y,s)),
                confusion_matrix=confusion_matrix(y,p,labels=[0,1]).tolist(),threshold=float(t),n=len(y))

def bootstrap(y,s,groups,t):
    rng=np.random.default_rng(42); unique=np.unique(groups); scores=[]
    for _ in range(300):
        indices=np.concatenate([np.flatnonzero(groups==g) for g in rng.choice(unique,len(unique),replace=True)])
        if len(np.unique(y[indices]))==2: scores.append(f1_score(y[indices],s[indices]>=t,zero_division=0))
    return np.quantile(scores,[.025,.975]).tolist() if scores else None

def evaluate(episodes, out):
    # Only reviewed labels are eligible. Outcome metadata is never a feature.
    eligible=[e for e in episodes if e.get('reviewed') and e.get('label') in ('success','failure')]
    if len({e['content_hash'] for e in eligible}) != len(eligible): raise ValueError('Duplicate episode content in evaluation')
    if len(eligible)<30: raise ValueError('Need at least 30 human-reviewed episodes; 300 recommended. No benchmark fabricated.')
    frozen=out/'splits.json'; fingerprint=digest(sorted((e['id'],e['group'],e['content_hash'],e['label'],e['task']) for e in eligible))
    if frozen.exists():
        record=read(frozen)
        if record['fingerprint']!=fingerprint: raise ValueError('Dataset differs from frozen split; use a new experiment directory')
        split=record['assignments']
    else:
        split=split_groups(eligible); save(frozen,{'fingerprint':fingerprint,'assignments':split})
    x=np.array([features(e) for e in eligible]); y=np.array([e['label']=='failure' for e in eligible],int)
    groups=np.array([e['group'] for e in eligible]); masks={k:np.array([split[e['id']]==k for e in eligible]) for k in ('train','validation','test')}
    results={}; predictions={e['id']:{} for e in episodes}
    vx=np.array([e.get('analysis',{}).get('failure_score') if e.get('analysis',{}).get('outcome')!='unknown' else None for e in eligible],dtype=float)
    for name in ('telemetry','visual','combined'):
        valid=np.ones(len(y),bool) if name=='telemetry' else np.isfinite(vx)
        tr=masks['train']&valid; va=masks['validation']&valid; te=masks['test']&valid
        if not all(len(set(y[m]))==2 for m in (tr,va,te)):
            results[name]={'status':'unavailable','reason':'Insufficient visual predictions in each split'}; continue
        threshold=.5
        if name=='visual': scores=vx
        else:
            xx=x if name=='telemetry' else np.column_stack([x,vx])
            model=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),LogisticRegression(max_iter=2000,random_state=42))
            model.fit(xx[tr],y[tr]); scores=np.full(len(y),np.nan); scores[valid]=model.predict_proba(xx[valid])[:,1]
        threshold=max(np.arange(.1,.91,.05), key=lambda t:f1_score(y[va],scores[va]>=t,zero_division=0))
        results[name]={**metric(y[te],scores[te],threshold),'f1_ci95':bootstrap(y[te],scores[te],groups[te],threshold),
                       'coverage':float(te.sum()/masks['test'].sum()),'status':'complete'}
        for i,e in enumerate(eligible):
            if valid[i]: predictions[e['id']][name]={'failure_score':float(scores[i]),'outcome':'failure' if scores[i]>=threshold else 'success','split':split[e['id']]}
    normal=masks['train']&(y==0)
    anomaly=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),IsolationForest(random_state=42))
    anomaly.fit(x[normal]); anomalies=-anomaly.score_samples(x)
    for e,score in zip(eligible,anomalies): predictions[e['id']]['anomaly_score']=float(score)
    report={'status':'complete','dataset_fingerprint':fingerprint,'models':results,'counts':{k:int(v.sum()) for k,v in masks.items()},
            'note':'Balanced curated sample; results do not estimate natural DROID failure prevalence. Scores from foundation models may reflect unknown pretraining overlap.'}
    save(out/'evaluation.json',report); save(out/'predictions.json',predictions); return report
