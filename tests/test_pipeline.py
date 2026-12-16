import copy
import numpy as np
import pytest
from robomind.core import features, validate_episode, Analysis
from robomind.evaluation import split_groups, evaluate
from robomind.vision import Budget, check_evidence
from robomind.cli import recommendations
from robomind.ingest import normalize
import pandas as pd

def episode(i=0):
    return {'id':str(i),'content_hash':str(i),'group':f'group-{i//2}','task':'Move cup','label':'success' if i%2 else 'failure','source_label':'failure','reviewed':True,'duration':3,'fps':15,
      'telemetry':[{'t':j/15,'x':j*.01,'y':0,'z':0,'speed':.15+(i%3)*.02,'gripper':j%2} for j in range(45)]}

def test_boundaries_and_missing_measurements():
    ep=episode();validate_episode(ep);ep['telemetry'][1]['t']=0
    with pytest.raises(ValueError):validate_episode(ep)
    ep=episode();ep['telemetry'][0]['speed']=float('nan')
    with pytest.raises(ValueError):validate_episode(ep)

def test_no_label_leakage():
    ep=episode();before=features(ep);ep.update(label='other',source_label='success',review_notes='it failed')
    assert features(ep)==before

def test_scene_groups_disjoint():
    eps=[episode(i) for i in range(60)];s=split_groups(eps)
    sets={k:{e['group'] for e in eps if s[e['id']]==k} for k in ('train','validation','test')}
    assert not sets['train']&sets['test'];assert not sets['train']&sets['validation'];assert not sets['test']&sets['validation']

def test_benchmark_rejects_unreviewed_and_small_sample(tmp_path):
    eps=[episode(i) for i in range(60)]
    for e in eps:e['reviewed']=False
    with pytest.raises(ValueError,match='human-reviewed'):evaluate(eps,tmp_path)

def test_end_to_end_evaluation_and_frozen_manifest(tmp_path):
    eps=[episode(i) for i in range(60)];report=evaluate(eps,tmp_path)
    assert report['models']['telemetry']['status']=='complete'
    assert report['models']['visual']['status']=='unavailable'
    eps[0]['content_hash']='changed'
    with pytest.raises(ValueError,match='frozen'):evaluate(eps,tmp_path)

def test_budget_retains_uncertain_requests_and_prevents_overrun(tmp_path):
    b=Budget(tmp_path/'budget.sqlite',.2);first=b.reserve(.1);b.reserve(.1)
    with pytest.raises(ValueError):b.reserve(.01)
    b.settle(first,.01);b.reserve(.09)
    with pytest.raises(ValueError):b.reserve(.01)

def test_hallucinated_timestamp_rejected():
    a=Analysis(outcome='unknown',summary='uncertain',evidence=[{'timestamp':2,'camera':'wrist','observation':'cup'}])
    with pytest.raises(ValueError):check_evidence(a,[('wrist',1)])
    check_evidence(a,[('wrist',2)])

def test_real_timestamp_offsets_preserved():
    f=pd.DataFrame({'timestamp':[10.,10.1,10.2],'observation.cartesian_position':[np.array([0.,0,0]),np.array([.1,0,0]),np.array([.2,0,0])]})
    p=normalize(f);assert p[0]['t']==0;assert abs(p[1]['speed']-1)<1e-8;assert p[0]['gripper'] is None

def test_recommendations_do_not_treat_source_failures_as_reviewed():
    e=episode();e['reviewed']=False
    r=recommendations([e])[0];assert r['reviewed_failures']==0;assert 'annotate' in r['reason']
