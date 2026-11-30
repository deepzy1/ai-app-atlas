"""Production boundary regressions; no live data or cloud resources."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from scripts.sqlite_backup import copy_database, verify

ROOT = Path(__file__).resolve().parents[1]


def test_rejections_have_privacy_headers_and_redact_inputs(client):
    response = client.post('/api/auth/register', json={'name': 'Tester', 'email': 'bad', 'password': 'private'})
    assert response.status_code == 422
    assert 'private' not in response.text
    assert 'input' not in response.json()['detail'][0]
    for response in [response,
            client.post('/api/auth/login', json={}, headers={'origin': 'https://attacker.invalid'}),
            client.post('/api/auth/login', json={}, headers={'origin': 'https://[bad'}),
            client.post('/api/leads', content='x' * 65537)]:
        assert response.headers['cache-control'] == 'no-store'
        assert response.headers['referrer-policy'] == 'no-referrer'
        assert response.headers['x-content-type-options'] == 'nosniff'
        assert "frame-ancestors 'none'" in response.headers['content-security-policy']


def test_production_configuration_and_session_boundary(tmp_path):
    env = {**os.environ, 'APP_ENV': 'production', 'PUBLIC_ORIGIN': 'https://atlas.example.invalid',
           'ALLOWED_HOSTS': 'atlas.example.invalid,127.0.0.1', 'COOKIE_SECURE': 'true',
           'DATABASE_URL': 'sqlite:///' + str(tmp_path / 'production.db')}
    code = '''
import logging
from fastapi.testclient import TestClient
from backend.main import app
with TestClient(app, base_url='https://atlas.example.invalid') as client:
    for path in ['/docs','/redoc','/openapi.json']:
        assert client.get(path).status_code == 404
    assert client.get('/api/health',headers={'host':'evil.invalid'}).status_code == 400
    assert client.get('/api/health').headers['strict-transport-security'] == 'max-age=31536000'
    assert client.get('/api/admin/leads').status_code == 401
    assert client.post('/api/auth/register',json={},headers={'origin':'http://atlas.example.invalid'}).status_code == 403
    assert client.post('/api/auth/register',json={},headers={'origin':'https://evil.invalid'}).status_code == 403
    account={'name':'Production','email':'prod@example.invalid','password':'production-password-123'}
    response=client.post('/api/auth/register',json=account,headers={'origin':'https://atlas.example.invalid'})
    assert response.status_code == 201, response.text
    cookie=response.headers['set-cookie'].lower()
    assert 'secure' in cookie and 'httponly' in cookie and 'samesite=lax' in cookie
    assert client.get('/api/auth/me').status_code == 200
    assert client.get('/api/admin/leads').status_code == 403
    assert client.post('/api/auth/logout').status_code == 200
    assert client.get('/api/auth/me').status_code == 401
print('production boundary: passed')
'''
    result = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=40)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize('changes', [
    {'JWT_SECRET': ''}, {'COOKIE_SECURE': 'false'}, {'ALLOWED_HOSTS': '*'},
    {'PUBLIC_ORIGIN': 'http://atlas.example.invalid'}, {'PUBLIC_ORIGIN': 'https://atlas.example.invalid/path'},
    {'DATABASE_URL': 'sqlite:///:memory:'}, {'DATABASE_URL': 'sqlite:///relative.db'},
])
def test_production_refuses_unsafe_configuration(changes):
    env = {**os.environ, 'APP_ENV': 'production', 'PUBLIC_ORIGIN': 'https://atlas.example.invalid',
           'ALLOWED_HOSTS': 'atlas.example.invalid', 'COOKIE_SECURE': 'true',
           'DATABASE_URL': 'sqlite:////var/data/atlas.db', **changes}
    result = subprocess.run([sys.executable, '-c', 'import backend.settings'], cwd=ROOT, env=env,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode != 0
    assert 'RuntimeError' in result.stderr


def test_backup_includes_wal_and_restore_preserves_every_table(tmp_path):
    source, backup, restored = [tmp_path / name for name in ('live.db','backup.db','restored.db')]
    # Keep the writer open so the inserted record exists in WAL during backup.
    with sqlite3.connect(source) as connection:
        connection.execute('PRAGMA journal_mode=WAL')
        connection.executescript('CREATE TABLE users(id INTEGER PRIMARY KEY); CREATE TABLE applications(id INTEGER PRIMARY KEY); CREATE TABLE leads(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id)); INSERT INTO users VALUES(7); INSERT INTO applications VALUES(21); INSERT INTO leads VALUES(3,7);')
        assert Path(str(source) + '-wal').exists()
        copy_database(source, backup)
    verify(backup)
    copy_database(backup, restored)
    assert backup.stat().st_mode & 0o777 == 0o600
    assert restored.stat().st_mode & 0o777 == 0o600
    with sqlite3.connect(source) as original, sqlite3.connect(restored) as recovered:
        assert list(original.iterdump()) == list(recovered.iterdump())
    with pytest.raises(ValueError):
        copy_database(backup, restored)


def test_backup_refuses_missing_corrupt_and_foreign_key_broken_sources(tmp_path):
    missing = tmp_path / 'missing.db'
    with pytest.raises(sqlite3.Error):
        copy_database(missing, tmp_path / 'backup.db')
    assert not missing.exists()
    corrupt = tmp_path / 'corrupt.db'
    corrupt.write_text('not sqlite')
    with pytest.raises(sqlite3.Error):
        verify(corrupt)
    broken = tmp_path / 'broken.db'
    with sqlite3.connect(broken) as connection:
        connection.executescript('CREATE TABLE users(id INTEGER PRIMARY KEY); CREATE TABLE applications(id INTEGER PRIMARY KEY); CREATE TABLE child(id INTEGER REFERENCES users(id)); INSERT INTO child VALUES(999);')
    with pytest.raises(ValueError, match='foreign key'):
        verify(broken)
    with pytest.raises(ValueError):
        copy_database(broken, tmp_path / 'invalid-backup.db')
    assert not (tmp_path / 'invalid-backup.db').exists()
