import json, subprocess, time
from pathlib import Path
import imageio_ffmpeg
import pytest
from fastapi.testclient import TestClient
from robomind.sessions import create_app, SessionAnalysis, telemetry_summary, Rating

@pytest.fixture(scope='module')
def video_bytes(tmp_path_factory):
    path=tmp_path_factory.mktemp('video')/'clip.mp4'
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-f','lavfi','-i','color=c=blue:s=160x120:r=10','-t','1','-c:v','libx264','-threads','1',str(path)],check=True,capture_output=True)
    return path.read_bytes()

def terminal(client,ident):
    end=time.monotonic()+15
    while time.monotonic()<end:
        s=client.get(f'/api/sessions/{ident}').json()
        if s['status'] not in ('queued','processing'): return s
        time.sleep(.05)
    pytest.fail('Session processing timed out')

def upload(client,video):
    return client.post('/api/sessions',data={'task':'Place block in drawer','criteria':'Block is inside and drawer closed'},files={'video':('example.mp4',video,'video/mp4')})

def test_missing_key_saves_video_and_zero_rating_survives_restart(tmp_path,video_bytes,monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    monkeypatch.setattr('robomind.sessions.load_dotenv',lambda *a,**k:None)
    with TestClient(create_app(tmp_path)) as client:
        r=upload(client,video_bytes);assert r.status_code==202;ident=r.json()['id']
        item=terminal(client,ident);assert item['status']=='awaiting_key';assert item['result'] is None
        assert client.get(item['video_url']).status_code==200
        assert client.post(f'/api/ratings/session/{ident}',json={'score':0,'notes':'No progress'}).json()[0]['score']==0
        assert client.post(f'/api/ratings/session/{ident}',json={'score':1.1}).status_code==422
        assert client.post(f'/api/ratings/session/{ident}',json={'score':.75,'notes':'Second review'}).status_code==200
    with TestClient(create_app(tmp_path)) as client:
        item=client.get(f'/api/sessions/{ident}').json();assert len(item['ratings'])==2
        assert item['ratings'][1]['score']==0
        assert client.get(f'/api/sessions/{ident}/export').json()['criteria']=='Block is inside and drawer closed'


def test_auto_evaluation_result_stored_and_human_score_not_sent(tmp_path,video_bytes,monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','test-only-key')
    calls=[]
    def evaluate(ep,root,cache):
        calls.append(ep)
        return {'outcome':'failure','failure_score':.6,'summary':'Partial completion','evidence':[],'hypotheses':[],
            'performance_score':.5,'score_reason':'Only first step completed','limitations':['Sampled frames'],'model':'test-fixture'}
    with TestClient(create_app(tmp_path,evaluator=evaluate)) as client:
        r=upload(client,video_bytes);ident=r.json()['id'];item=terminal(client,ident)
        assert item['status']=='completed';assert item['result']['performance_score']==.5
        assert 'Success criteria:' in calls[0]['task'];assert 'rating' not in json.dumps(calls[0])
        assert client.post(f'/api/sessions/{ident}/retry').status_code==409
        assert 'test-only-key' not in client.get('/api/health').text

def test_invalid_video_is_persisted_as_failed_with_no_fake_score(tmp_path,monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    with TestClient(create_app(tmp_path)) as client:
        r=upload(client,b'not a video');item=terminal(client,r.json()['id'])
        assert item['status']=='failed';assert item['result'] is None
        assert client.post('/api/sessions',files={'video':('x.mp4',b'')},data={'task':'abc','criteria':'xyz'}).status_code==422
        assert client.post('/api/sessions',headers={'Origin':'https://unrelated.example'},files={'video':('x.mp4',b'data')},data={'task':'abc','criteria':'xyz'}).status_code==403
        assert client.get('/api/sessions/not-found').status_code==404

def test_scoring_abstention_and_csv_validation():
    with pytest.raises(ValueError):SessionAnalysis(outcome='unknown',summary='occluded',performance_score=.5,score_reason='cannot assess',limitations=[])
    valid=SessionAnalysis(outcome='unknown',summary='occluded',performance_score=None,score_reason='cannot assess',limitations=[])
    assert valid.performance_score is None
    r=telemetry_summary(b't,x,y,z,gripper\n0,0,0,0,0\n1,1,0,0,1',1)
    assert r['path_length_m']==1
    with pytest.raises(ValueError):telemetry_summary(b't,x,y,z,gripper\n0,0,0,0,0\n2,1,0,0,1',1)
    with pytest.raises(ValueError):telemetry_summary(b't,x,y,z,gripper\n0,nan,0,0,0\n1,1,0,0,1',1)

def test_waiting_session_resumes_after_key_setup(tmp_path,video_bytes,monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    monkeypatch.setattr('robomind.sessions.load_dotenv',lambda *a,**k:None)
    with TestClient(create_app(tmp_path)) as client:
        ident=upload(client,video_bytes).json()['id']
        assert terminal(client,ident)['status']=='awaiting_key'
    monkeypatch.setenv('OPENAI_API_KEY','test-key-no-network')
    def evaluate(*args):
        return {'outcome':'failure','summary':'No task completed','performance_score':0,'score_reason':'Nothing achieved','limitations':['Fixture'], 'evidence':[], 'hypotheses':[], 'model':'test-fixture'}
    with TestClient(create_app(tmp_path,evaluator=evaluate)) as client:
        item=terminal(client,ident)
        assert item['status']=='completed';assert item['result']['performance_score']==0
        assert client.head(item['video_url']).status_code==200
        response=client.get(item['video_url'],headers={'Range':'bytes=0-99'})
        assert response.status_code==206;assert len(response.content)==100

def test_reload_setup_resumes_waiting_session_without_restart(tmp_path,video_bytes,monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    monkeypatch.setattr('robomind.sessions.load_dotenv',lambda *a,**k:None)
    def evaluate(*args):
        return {'outcome':'unknown','summary':'Occluded','performance_score':None,'score_reason':'Cannot observe final state','limitations':['Occlusion'],'evidence':[],'hypotheses':[],'model':'test-fixture'}
    with TestClient(create_app(tmp_path,evaluator=evaluate)) as client:
        ident=upload(client,video_bytes).json()['id'];assert terminal(client,ident)['status']=='awaiting_key'
        monkeypatch.setenv('OPENAI_API_KEY','test-key-no-network')
        response=client.post('/api/config/reload');assert response.status_code==200;assert response.json()['ai_configured']
        assert 'test-key-no-network' not in response.text
        item=terminal(client,ident);assert item['status']=='completed';assert item['result']['performance_score'] is None
