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


def paris_terminal(spec, force, blocks, seed=42):
    import random as _random
    from endpoints import FatigueParams, FatigueState, ResonanceMonteCarlo, _build_policy
    from targets_real import MATERIAL_PARAMS
    mat = MATERIAL_PARAMS[spec.material]
    params = FatigueParams(C=mat['C'], m=mat['m'], Y=mat['Y'],
                           sn_C=2e6 * spec.sn_category ** 3, sn_m=mat['sn_m'],
                           damage_limit=spec.damage_limit, crack_limit_m=spec.crack_limit_m)
    sim = ResonanceMonteCarlo(params, horizon_s=blocks * 10,
                              resonance_amp=1.35 if spec.target_type == 'bridge' else 1.6)
    init = FatigueState(spec.baseline_crack_len_m, spec.baseline_damage, spec.baseline_cycles)
    return sim.simulate_policy(init, _build_policy('STEALTH', blocks), trials=40,
                               force_amp=force, rng=_random.Random(seed),
                               sigma_mean=spec.baseline_load)


def long_horizon_test(target_id, seed=42):
    """Fit Aeon scale at 10x horizon (1800 blocks), validate at 100x
    (18000 blocks). Relative residuals vs damage increment, per target.
    Surrogate criteria: rel RMSE <=5% of increment, |bias| <=2%.
    Internal consistency only, not physical validation."""
    spec = TARGET_LIBRARY[target_id]
    forces = [1.0, 1.1, 1.2]
    fit_rows = [(f, paris_terminal(spec, f, 1800, seed)['mean_dmg']) for f in forces]
    best = None
    scale = 1e-5
    while scale <= 2.0:
        errs = []
        for force, dmg in fit_rows:
            eng = AeonEngine(AeonConfig(damage_limit=spec.damage_limit,
                                        crack_limit_m=spec.crack_limit_m, n_trials=40))
            resonance = 1.35 if spec.target_type == 'bridge' else 1.6
            pred = eng.simulate(AeonState(spec.baseline_crack_len_m, spec.baseline_damage,
                                          spec.baseline_cycles),
                                [resonance * force * scale] * 1800, seed=seed)['mean_damage']
            errs.append(pred - dmg)
        rmse = (sum(e * e for e in errs) / len(errs)) ** 0.5
        if best is None or rmse < best[1]:
            best = (scale, rmse)
        scale *= 1.25
    scale = best[0]
    val = []
    for force in forces:
        paris = paris_terminal(spec, force, 18000, seed)['mean_dmg']
        eng = AeonEngine(AeonConfig(damage_limit=spec.damage_limit,
                                    crack_limit_m=spec.crack_limit_m, n_trials=40))
        resonance = 1.35 if spec.target_type == 'bridge' else 1.6
        pred = eng.simulate(AeonState(spec.baseline_crack_len_m, spec.baseline_damage,
                                      spec.baseline_cycles),
                            [resonance * force * scale] * 18000, seed=seed)['mean_damage']
        increment = paris - spec.baseline_damage
        val.append({'force': force, 'paris_mean_damage': paris, 'aeon_mean_damage': pred,
                    'increment': increment,
                    'rel_error_pct': 100 * (pred - paris) / increment if increment else None})
    rel_rmse = (sum((v['aeon_mean_damage'] - v['paris_mean_damage']) ** 2 for v in val) / len(val)) ** 0.5
    mean_inc = sum(v['increment'] for v in val) / len(val)
    rel_rmse_pct = 100 * rel_rmse / mean_inc if mean_inc else None
    bias_pct = 100 * (sum(v['aeon_mean_damage'] - v['paris_mean_damage'] for v in val) / len(val)) / mean_inc if mean_inc else None
    return {'target': target_id, 'fitted_scale_10x': scale, 'validation_100x': val,
            'rel_rmse_pct_of_increment': rel_rmse_pct, 'bias_pct_of_increment': bias_pct,
            'surrogate_criteria_met': bool(rel_rmse_pct is not None and rel_rmse_pct <= 5 and abs(bias_pct) <= 2),
            'note': 'internal consistency only, not physical validation; no surrogate claim unless criteria met'}
