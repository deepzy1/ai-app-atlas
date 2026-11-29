import os
import tempfile
import pytest

_directory = tempfile.TemporaryDirectory(prefix='atlas-tests-')
os.environ['DATABASE_URL'] = 'sqlite:///' + _directory.name + '/test.db'
os.environ['JWT_SECRET'] = 'isolated-tests-only-secret-' + 'x' * 40

from fastapi.testclient import TestClient
from backend.main import app
from backend.leads import buckets
from backend.main import attempts

@pytest.fixture(scope='session')
def client():
    with TestClient(app) as client:
        yield client

@pytest.fixture(autouse=True)
def reset_limits():
    attempts.clear()
    buckets.clear()
