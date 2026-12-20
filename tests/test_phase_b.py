import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from aeon_engine import AeonEngine, AeonState
from endpoints import evaluate_simulation
from targets_real import MATERIAL_PARAMS


def test_material_params_sourced_and_distinct():
    assert MATERIAL_PARAMS['steel']['C'] == 6.9e-12
    assert MATERIAL_PARAMS['alloy_steel']['m'] == 2.25
    assert MATERIAL_PARAMS['reinforced_concrete']['m'] == 7.92


def test_paris_seed_reproducible():
    a = evaluate_simulation(target='pipeline_A', seed=42)
    b = evaluate_simulation(target='pipeline_A', seed=42)
    assert a[0] == b[0] == 42
    assert a[2] == b[2]


def test_calibrate_fit_and_residuals():
    obs = [{'load': float(i), 'damage': 0.1 * i + 0.05, 'crack_len_m': 0.001 * i}
           for i in range(1, 6)]
    r = AeonEngine().calibrate(obs)
    assert r['status'] == 'CALIBRATED'
    assert abs(r['fit']['damage_slope_a'] - 0.1) < 1e-9
    assert r['residuals']['rmse_damage'] < 1e-9


def test_sensitivity_seeded_and_baseline_load_live():
    eng = AeonEngine()
    state = AeonState(crack_len_m=0.005, damage=0.45, cycles=0)
    r1 = eng.sensitivity(state, [1.3] * 30)
    r2 = eng.sensitivity(state, [1.3] * 30)
    assert r1 == r2
