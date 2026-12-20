import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from tools.remaining_life import remaining_life, safety_margin_curve


def test_remaining_life_distribution():
    r = remaining_life('pipeline_A')
    rc = r['remaining_cycles']
    assert rc['p10'] < rc['median'] < rc['p90']
    assert r['sn_c_sensitivity']['sn_c_double_median_cycles'] == 2 * rc['median']


def test_safety_curve_horizon_axis():
    rows = safety_margin_curve('bridge_B', horizons=(180,), forces=(1.0, 2.0))
    assert [r['force'] for r in rows] == [1.0, 2.0]
    assert all(r['p_exceed'] == 0.0 and not r['extrapolated'] for r in rows)
    assert rows[1]['mean_damage'] > rows[0]['mean_damage']
