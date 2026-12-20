import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import pytest

import app as app_module
from app import app

H = {"X-Sovereign-Key": "testkey"}
STATE = {"crack_len_m": 0.005, "damage": 0.45, "cycles": 1200}


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setattr(app_module, "ACCESS_KEY", "testkey")


def client():
    return app.test_client()


def test_default_key_rejected(monkeypatch):
    monkeypatch.setattr(app_module, "ACCESS_KEY", None)
    r = client().post("/simulate", headers={"X-Sovereign-Key": "MYTHOS_ADMIN_PROT"},
                      json={"state": STATE, "profile": [1.3]})
    assert r.status_code in (401, 403)  # C3: invalid key = 401


def test_bad_config_is_400_not_500():
    r = client().post("/simulate", headers=H,
                      json={"state": STATE, "profile": [1.3], "config": {"bogus": 1}})
    assert r.status_code == 400
    assert r.get_json()["status"] == "INVALID_DATA"


def test_n_trials_zero_is_400():
    r = client().post("/simulate", headers=H,
                      json={"state": STATE, "profile": [1.3], "config": {"n_trials": 0}})
    assert r.status_code == 400


def test_negative_and_empty_profile_400():
    for profile in ([-5], []):
        r = client().post("/simulate", headers=H, json={"state": STATE, "profile": profile})
        assert r.status_code == 400


def test_unknown_target_and_mode_400():
    assert client().post("/void/dissolution", headers=H, json={"target": "nope_X"}).status_code == 400
    assert client().post("/void/dissolution", headers=H, json={"mode": "whatever"}).status_code == 400
    assert client().post("/pulse", headers=H, json={"scenario": "whatever"}).status_code == 400


def test_validate_length_mismatch_400():
    r = client().post("/validate", headers=H, json={
        "predictions": [{"damage": 0.5, "crack_len_m": 0.01}] * 3,
        "references": [{"damage": 0.5, "crack_len_m": 0.01}]})
    assert r.status_code == 400


def test_simulate_seed_reproducible():
    payload = {"state": STATE, "profile": [1.3, 1.35, 1.4], "seed": 7}
    a = client().post("/simulate", headers=H, json=payload)
    b = client().post("/simulate", headers=H, json=payload)
    assert a.status_code == 200
    assert a.get_json() == b.get_json()
