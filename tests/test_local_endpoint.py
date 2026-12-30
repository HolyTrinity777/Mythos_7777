import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import app as app_module  # noqa: E402
from app import app  # noqa: E402

H = {'X-Sovereign-Key': 'local-test-key'}
STATE = {'crack_len_m': 0.005, 'damage': 0.45, 'cycles': 1200}


def setup_module():
    app_module.ACCESS_KEY = 'local-test-key'


def test_plain_validation_rejects_bad_shapes():
    c = app.test_client()
    bad = [
        {'state': STATE, 'profile': [True]},
        {'state': {'crack_len_m': -1, 'damage': 0.5, 'cycles': 0},
         'profile': [1.0]},
        {'state': STATE, 'profile': [1.0], 'seed': 'seven'},
        {'state': STATE, 'profile': [1.0],
         'config': {'n_trials': 5000}},
    ]
    for payload in bad:
        r = c.post('/simulate', headers=H, json=payload)
        assert r.status_code == 400
        assert r.get_json()['status'] == 'INVALID_DATA'


def test_calibrate_and_validate_plain_validation():
    c = app.test_client()
    r = c.post('/calibrate', headers=H, json={'observations': [
        {'load': 1.0, 'damage': 0.1, 'crack_len_m': 0.001},
        {'load': 2.0, 'damage': 0.2, 'crack_len_m': 0.002}]})
    assert r.status_code == 200
    r = c.post('/validate', headers=H, json={
        'predictions': [{'damage': 2.0, 'crack_len_m': 0.001}],
        'references': [{'damage': 0.1, 'crack_len_m': 0.001}]})
    assert r.status_code == 400
