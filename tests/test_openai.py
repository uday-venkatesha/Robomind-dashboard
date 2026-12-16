import json, sqlite3
from types import SimpleNamespace
import pytest
from robomind import vision
from robomind.sessions import SessionAnalysis

@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','test-key-never-sent')
    monkeypatch.setattr(vision.imageio_ffmpeg,'get_ffmpeg_exe',lambda:'ffmpeg')
    monkeypatch.setattr(vision.subprocess,'run',lambda *a,**k:SimpleNamespace(stdout=b'jpeg-fixture'))
    ep={'task':'Put the block in the drawer','duration':1,'fps':15,'content_hash':'fixture','media':[{'camera':'uploaded','path':'clip.mp4'}]}
    result={'outcome':'failure','failure_score':.7,'summary':'Partial task completion','evidence':[{'timestamp':0,'observation':'Block visible','camera':'uploaded'}],'hypotheses':[], 'performance_score':.5,'score_reason':'Drawer not closed','limitations':['Sparse frames']}
    body={'status':'completed','model':vision.MODEL,'usage':{'input_tokens':1000,'input_tokens_details':{'cached_tokens':200},'output_tokens':100,'output_tokens_details':{'reasoning_tokens':50}},'output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(result)}]}]}
    return ep,body

def response(body,status=200):
    return SimpleNamespace(status_code=status,raise_for_status=lambda:None,json=lambda:body)

def test_openai_image_request_schema_cost_and_cache(setup,monkeypatch,tmp_path):
    ep,body=setup;calls=[]
    def post(url,**kwargs):calls.append((url,kwargs));return response(body)
    monkeypatch.setattr(vision.requests,'post',post)
    result=vision.analyze(ep,tmp_path,tmp_path/'cache',schema=SessionAnalysis)
    assert result['provider']=='openai';assert result['performance_score']==.5
    assert result['cost_usd']==pytest.approx(.001065)
    url,options=calls[0];assert url=='https://api.openai.com/v1/responses'
    assert options['headers']=={'Authorization':'Bearer test-key-never-sent'}
    payload=options['json'];assert payload['model']==vision.MODEL;assert payload['store'] is False
    assert payload['reasoning']=={'effort':'none'}
    images=[p for p in payload['input'][1]['content'] if p['type']=='input_image'];assert len(images)==15
    assert all(p['image_url'].startswith('data:image/jpeg;base64,') for p in images)
    schema=payload['text']['format']['schema'];assert set(schema['required'])==set(schema['properties']);assert schema['additionalProperties'] is False
    assert schema['$defs']['Evidence']['additionalProperties'] is False
    assert 'default' not in json.dumps(schema)
    assert vision.analyze(ep,tmp_path,tmp_path/'cache',schema=SessionAnalysis)==result;assert len(calls)==1

@pytest.mark.parametrize('mode',['refusal','incomplete','bad_timestamp'])
def test_invalid_openai_assessments_never_cached(setup,monkeypatch,tmp_path,mode):
    ep,body=setup
    if mode=='refusal':body['output'][0]['content']=[{'type':'refusal','refusal':'Cannot assess'}]
    elif mode=='incomplete':body['status']='incomplete'
    else:
        result=json.loads(body['output'][0]['content'][0]['text']);result['evidence'][0]['timestamp']=500
        body['output'][0]['content'][0]['text']=json.dumps(result)
    monkeypatch.setattr(vision.requests,'post',lambda *a,**k:response(body))
    with pytest.raises(ValueError):vision.analyze(ep,tmp_path,tmp_path/'cache',schema=SessionAnalysis)
    assert not list((tmp_path/'cache').glob('*.json'))

def test_reservations_cover_uncertain_retries_and_unknown_usage(setup,monkeypatch,tmp_path):
    ep,body=setup;body.pop('usage');responses=iter([response({},429),response(body)])
    monkeypatch.setattr(vision.requests,'post',lambda *a,**k:next(responses));monkeypatch.setattr(vision.time,'sleep',lambda _:None)
    result=vision.analyze(ep,tmp_path,tmp_path/'cache',schema=SessionAnalysis);assert result['cost_usd'] is None
    with sqlite3.connect(tmp_path/'cache/budget.sqlite') as db:assert db.execute('SELECT SUM(reserved) FROM charges').fetchone()[0]==pytest.approx(.2)

def test_old_provider_key_does_not_enable_openai(setup,monkeypatch,tmp_path):
    monkeypatch.delenv('OPENAI_API_KEY');monkeypatch.setenv('GEMINI_API_KEY','old-provider-key')
    with pytest.raises(ValueError,match='OPENAI_API_KEY'):vision.analyze(setup[0],tmp_path,tmp_path/'cache')


def test_frame_sampling_handles_rounded_container_duration():
    times=vision.sample_times(10.87,15)
    assert len(times)==24
    assert times[0]==0 and times[-1]==10.8
    assert all(t<=162/15 for t in times)
    assert len(vision.sample_times(1,15))==15
    assert vision.sample_times(1,30)[-1]<=29/30
