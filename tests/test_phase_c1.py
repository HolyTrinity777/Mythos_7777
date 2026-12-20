import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from endpoints import evaluate_simulation
from targets_real import TARGET_LIBRARY
from tools.bridge_harness import run_target


def test_sn_categories():
    assert TARGET_LIBRARY['pipeline_A'].sn_category == 71
    assert TARGET_LIBRARY['bridge_B'].sn_category == 71
    assert 'rebar' in TARGET_LIBRARY['bridge_B'].sn_basis
    assert TARGET_LIBRARY['machine_C'].sn_category == 125


def test_golden_seeded_outputs_c1():
    expected = {'pipeline_A': 0.080547, 'bridge_B': 0.050152, 'machine_C': 0.100130}
    for target, mean_dmg in expected.items():
        _, _, res, _, _, _, _ = evaluate_simulation(target=target, seed=42)
        assert abs(res['mean_dmg'] - mean_dmg) < 1e-6, (target, res)
        assert res['p_exceed'] == 0.0


def test_bridge_harness_per_target():
    r = run_target('pipeline_A')
    assert r['target'] == 'pipeline_A'
    assert r['rmse_damage'] >= 0
    assert 'not physical validation' in r['note']


def test_long_horizon_bridge_criteria_reported():
    from tools.bridge_harness import long_horizon_test
    r = long_horizon_test('pipeline_A')
    assert r['rel_rmse_pct_of_increment'] is not None
    assert r['surrogate_criteria_met'] is False  # measured C2 result, seed 42
