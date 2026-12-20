"""Offline Aeon <-> Paris bridge harness (Phase C1, option A).

Internal consistency only. Agreement between Aeon and Paris is NOT
validation against physical assets. Residuals are reported per target,
never pooled.

Units mapping: Aeon load = sigma / baseline_load (normalised MPa stress
range); one Aeon step = one Paris block (10 s). Paris terminal mean
damage/crack per force level are the reference; a scalar multiplier on
Aeon's damage increment is fitted by grid search minimising RMSE.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from aeon_engine import AeonConfig, AeonEngine, AeonState
from endpoints import evaluate_simulation
from targets_real import TARGET_LIBRARY


def aeon_terminal(spec, force, scale, seed=42):
    eng = AeonEngine(AeonConfig(damage_limit=spec.damage_limit,
                                crack_limit_m=spec.crack_limit_m, n_trials=40))
    resonance = 1.35 if spec.target_type == 'bridge' else 1.6
    profile = [resonance * force * scale] * 180
    state = AeonState(spec.baseline_crack_len_m, spec.baseline_damage, spec.baseline_cycles)
    return eng.simulate(state, profile, seed=seed)


def run_target(target_id, seed=42):
    spec = TARGET_LIBRARY[target_id]
    _, _, _, history, _, _, _ = evaluate_simulation(target=target_id, seed=seed)
    rows = [(h['force_amp'], h['mean_dmg'], h['mean_crack_m']) for h in history]
    best = None
    scale = 0.00001
    while scale <= 2.0:
        errs = []
        for force, dmg, _crack in rows:
            pred = aeon_terminal(spec, force, scale, seed)['mean_damage']
            errs.append(pred - dmg)
        rmse = (sum(e * e for e in errs) / len(errs)) ** 0.5
        if best is None or rmse < best[1]:
            best = (scale, rmse, errs)
        scale *= 1.25
    scale, rmse, errs = best
    return {
        'target': target_id, 'sn_category': spec.sn_category, 'sn_basis': spec.sn_basis,
        'fitted_aeon_load_scale': round(scale, 6),
        'rmse_damage': rmse, 'bias_damage': sum(errs) / len(errs),
        'paris': rows,
        'note': 'internal consistency only, not physical validation',
    }


if __name__ == '__main__':
    for tid in TARGET_LIBRARY:
        r = run_target(tid)
        print(r['target'], 'sn_category', r['sn_category'],
              'fitted_scale', r['fitted_aeon_load_scale'],
              'rmse_damage', f"{r['rmse_damage']:.6f}",
              'bias', f"{r['bias_damage']:.6f}")
        print('  paris mean_dmg by force:', [(f, round(d, 6)) for f, d, _ in r['paris']])
        print(' ', r['note'])
