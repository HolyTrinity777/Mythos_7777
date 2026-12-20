import hashlib
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
os.environ['ACCESS_KEY'] = 'test-admin-key'
os.environ['MYTHOS_API_KEYS'] = (
    hashlib.sha256(b'read-key').hexdigest() + ':read,'
    + hashlib.sha256(b'sim-key').hexdigest() + ':simulate')
os.environ['MYTHOS_SIMULATE_RATE_LIMIT_PER_MIN'] = '1000'

from app import app  # noqa: E402

PAYLOAD = {'state': {'crack_len_m': 0.001, 'damage': 0.1, 'cycles': 0},
           'profile': [1.0, 1.0], 'seed': 1}


def test_version_and_health_public():
    c = app.test_client()
    assert c.get('/version').status_code == 200
    assert c.get('/v1/health').status_code == 200


def test_auth_scopes():
    c = app.test_client()
    assert c.post('/simulate', json=PAYLOAD).status_code == 401
    assert c.post('/simulate', json=PAYLOAD,
                  headers={'X-Sovereign-Key': 'read-key'}).status_code == 403
    assert c.post('/simulate', json=PAYLOAD,
                  headers={'X-Sovereign-Key': 'sim-key'}).status_code == 200
    assert c.post('/simulate', json=PAYLOAD,
                  headers={'X-Sovereign-Key': 'test-admin-key'}).status_code == 200


def test_rate_limit_429(monkeypatch):
    monkeypatch.setenv('MYTHOS_SIMULATE_RATE_LIMIT_PER_MIN', '1')
    c = app.test_client()
    h = {'X-Sovereign-Key': 'sim-key'}
    codes = [c.post('/simulate', json=PAYLOAD, headers=h).status_code for _ in range(3)]
    assert 429 in codes
