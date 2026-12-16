import time
import pytest
from fastapi.testclient import TestClient
from robomind.access import Access
from robomind.sessions import create_app


@pytest.fixture
def secure(monkeypatch, tmp_path):
    monkeypatch.setenv('ROBOMIND_ENV', 'production')
    monkeypatch.setenv('ROBOMIND_ACCESS_PASSWORD', 'test-password-never-deploy')
    monkeypatch.setenv('ROBOMIND_SESSION_SECRET', 'test-secret-not-for-production-use-123456')
    monkeypatch.setenv('ROBOMIND_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('ROBOMIND_ALLOWED_ORIGINS', 'https://dashboard.example')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)


def test_production_fails_closed(secure, monkeypatch):
    monkeypatch.delenv('ROBOMIND_ACCESS_PASSWORD')
    with pytest.raises(ValueError, match='Production requires'):
        create_app()


def test_railway_requires_attached_volume(secure, monkeypatch):
    monkeypatch.setenv('RAILWAY_SERVICE_ID', 'test-service')
    monkeypatch.delenv('RAILWAY_VOLUME_MOUNT_PATH', raising=False)
    with pytest.raises(ValueError, match='persistent volume'):
        create_app()


def test_private_routes_login_cors_and_restart(secure):
    with TestClient(create_app()) as client:
        health=client.get('/api/health')
        assert health.status_code == 200 and health.json()['auth_required']
        for method, path in [('get','/api/sessions'),('post','/api/sessions'),('post','/api/config/reload'),('get','/api/sessions/x/video'),('get','/api/sessions/x/export'),('post','/api/ratings/session/x')]:
            assert getattr(client, method)(path).status_code == 401
        assert client.post('/api/auth/login', json={'password':'wrong'}).status_code == 401
        result=client.post('/api/auth/login', json={'password':'test-password-never-deploy'}, headers={'Origin':'https://dashboard.example'})
        assert result.status_code == 200
        assert result.headers['access-control-allow-origin']=='https://dashboard.example'
        headers={'Authorization':'Bearer '+result.json()['token']}
        assert client.get('/api/sessions', headers=headers).json()==[]
        assert client.post('/api/config/reload', headers={**headers,'Origin':'https://evil.example'}).status_code==403
        preflight=client.options('/api/sessions',headers={'Origin':'https://dashboard.example','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'authorization'})
        assert preflight.status_code==200
        assert 'test-password' not in health.text
    with TestClient(create_app()) as restarted:
        assert restarted.get('/api/sessions',headers=headers).status_code==200


def test_signed_video_is_path_scoped_expires_and_supports_ranges(secure):
    access=Access()
    with TestClient(create_app()) as client:
        store=client.app.state.store
        with store.connect() as db:
            db.execute("INSERT INTO sessions(id, status) VALUES ('saved', 'completed')")
        directory=store.root/'saved';directory.mkdir();(directory/'video.mp4').write_bytes(b'x'*200)
        token=access.issue()
        item=client.get('/api/sessions/saved',headers={'Authorization':'Bearer '+token}).json()
        video=client.get(item['video_url'],headers={'Range':'bytes=0-99'})
        assert video.status_code==206 and len(video.content)==100
        assert video.headers['cache-control']=='no-store'
        assert client.get(item['video_url'].replace('/video?','/export?')).status_code==401
        assert client.get(item['export_url']).status_code==200
        assert client.get('/api/sessions?access='+token).status_code==401
        expired=access.issue('/api/sessions/saved/video',time.time()-1)
        assert client.get('/api/sessions/saved/video?access='+expired).status_code==401
        assert not access.valid(token+'x')


def test_login_rate_limit_and_password_rotation(secure, monkeypatch):
    access=Access();token=access.issue()
    monkeypatch.setenv('ROBOMIND_ACCESS_PASSWORD','another-long-test-password')
    assert not Access().valid(token)
    with TestClient(create_app()) as client:
        for _ in range(10):
            assert client.post('/api/auth/login',json={'password':'wrong'}).status_code==401
        assert client.post('/api/auth/login',json={'password':'wrong'}).status_code==429
