import os
import tempfile

_directory = tempfile.TemporaryDirectory(prefix='atlas-tests-')
os.environ['DATABASE_URL'] = 'sqlite:///' + _directory.name + '/test.db'
os.environ['JWT_SECRET'] = 'isolated-tests-only-secret-' + 'x' * 40

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from backend.database import Session, engine
from backend.main import app
from backend.models import User

@pytest.fixture(scope='module')
def client():
    with TestClient(app) as client:
        yield client

def test_complete_catalog_and_all_detail_pages(client):
    result = client.get('/api/apps?limit=1000').json()
    report = client.get('/api/catalog-report').json()
    assert result['total'] == report['projects'] > 100
    assert not report['tree_truncated']
    assert not report['download_failures']
    assert len(result['items']) == result['total']
    for item in result['items']:
        detail = client.get('/api/apps/' + item['slug'])
        assert detail.status_code == 200
        assert detail.json()['source_sha'] == report['source_sha']
        assert client.get('/apps/' + item['slug']).status_code == 200
    assert client.get('/api/apps/not-a-real-app').status_code == 404
    assert client.get('/apps/not-a-real-app').status_code == 404

def test_search_filters_pagination_and_validation(client):
    assert client.get('/api/search?q=data%20analysis').json()['total'] > 0
    assert client.get('/api/apps?q=zzzz-no-project-zzzz').json()['total'] == 0
    for category in client.get('/api/categories').json():
        result = client.get('/api/apps', params={'category': category['name'], 'limit': 1000}).json()
        assert result['total'] == category['count']
        assert all(a['category'] == category['name'] for a in result['items'])
    items = client.get('/api/apps?difficulty=Beginner&technology=Python&limit=1000').json()['items']
    assert items and all(a['difficulty'] == 'Beginner' and 'Python' in a['technologies'] for a in items)
    a = client.get('/api/apps?limit=2').json()
    b = client.get('/api/apps?limit=2&offset=2').json()
    assert len(a['items']) == 2 and a['items'][0]['id'] != b['items'][0]['id']
    assert client.get('/api/apps?limit=1001').status_code == 422

def test_auth_saved_preferences_progress_and_isolation(client):
    assert client.get('/api/saved').status_code == 401
    assert client.post('/api/auth/register', json={'name':'a','email':'invalid','password':'short'}).status_code == 422
    account = {'name': 'Atlas Test', 'email': 'first@example.invalid', 'password': 'correct-password-123'}
    response = client.post('/api/auth/register', json=account)
    assert response.status_code == 201
    assert 'httponly' in response.headers['set-cookie'].lower()
    assert 'password' not in response.text
    cookie = client.cookies.get('atlas_session')
    assert client.post('/api/auth/register', json=account).status_code == 409
    first_id = client.get('/api/auth/me').json()['id']
    app_id = client.get('/api/apps').json()['items'][0]['id']
    assert client.post(f'/api/saved/{app_id}').status_code == 200
    assert client.post(f'/api/saved/{app_id}').status_code == 200
    assert len(client.get('/api/saved').json()) == 1
    assert client.post('/api/saved/999999').status_code == 404
    for theme in ['blue','purple','black','white','pink','gold','green','teal','indigo','rose','amber','slate']:
        assert client.post('/api/preferences', json={'theme':theme}).status_code == 200
        assert client.get('/api/auth/me').json()['theme'] == theme
    assert client.post('/api/preferences', json={'theme':'invalid'}).status_code == 422
    assert client.post(f'/api/progress/{app_id}', json={'status':'completed'}).status_code == 200
    assert client.get('/api/progress').json() == [{'app_id':app_id,'status':'completed'}]
    assert client.post('/api/preferences', json={'theme':'blue'}, headers={'Origin':'https://evil.invalid'}).status_code == 403
    assert client.post('/api/preferences', json={'theme':'slate'}, headers={'Origin':'https://testserver'}).status_code == 200
    assert client.post('/api/auth/logout').status_code == 200
    assert client.get('/api/auth/me', headers={'Cookie':f'atlas_session={cookie}'}).status_code == 401
    assert client.post('/api/auth/login', json={'email':account['email'],'password':'incorrect-password'}).status_code == 401
    assert client.post('/api/auth/login', json=account).status_code == 200
    assert client.get('/api/auth/me').json()['id'] == first_id
    assert client.get('/api/auth/me').json()['theme'] == 'slate'
    engine.dispose()  # New DB connection still sees committed records.
    assert len(client.get('/api/saved').json()) == 1
    client.post('/api/auth/logout')
    second = {**account,'email':'second@example.invalid'}
    assert client.post('/api/auth/register', json=second).status_code == 201
    assert client.get('/api/saved').json() == []
    assert client.get('/api/progress').json() == []
    client.post('/api/auth/logout')
    client.post('/api/auth/login', json=account)
    assert client.delete(f'/api/saved/{app_id}').status_code == 200
    assert client.get('/api/saved').json() == []
    with Session() as db:
        stored = db.scalar(select(User).where(User.email == account['email']))
        assert stored.password_hash.startswith('$argon2') and account['password'] not in stored.password_hash

def test_navigation_and_static_assets(client):
    for path in ['/','/explore','/learning-paths','/compare','/saved','/login','/register','/dashboard']:
        response = client.get(path)
        assert response.status_code == 200
        assert 'AI App Atlas' in response.text
        assert "script-src 'self'" in response.headers['content-security-policy']
    for path in ['/static/css/styles.css','/static/css/themes.css','/static/js/app.js','/static/js/lucide.min.js']:
        assert client.get(path).status_code == 200
