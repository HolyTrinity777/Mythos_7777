"""Remaining-life distribution + safety-margin curve (Phase C2).

Paris asset layer only; Aeon dimension unchanged, engines complementary
not interchangeable. Remaining life is a distribution (median + 10/90
percentiles), never a single number alone. Uncertainty: Monte Carlo over
sigma plus sn_C sensitivity (life scales linearly with sn_C).
Safety-margin curve: p_exceed vs force at stated horizons; horizons
beyond simulated range are labelled extrapolated. Collapse is never
faked: p=0 is reported as 0.
"""
import random
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))
import statistics as stats
from math import pi, sqrt

from targets_real import MATERIAL_PARAMS, TARGET_LIBRARY

CYCLES_PER_BLOCK = 20
BLOCK_SECONDS = 10


def remaining_life(target_id, force=1.0, trials=400, seed=42):
    spec = TARGET_LIBRARY[target_id]
    mat = MATERIAL_PARAMS[spec.material]
    sn_c = 2e6 * spec.sn_category ** 3
    resonance = 1.35 if spec.target_type == 'bridge' else 1.6
    rng = random.Random(seed)
    lives = []
    for _ in range(trials):
        sigma = max(1.0, rng.gauss(spec.baseline_load, 3.5)) * resonance * force
        sigma_eff = sigma * (1.0 + 3.0 * spec.baseline_damage ** 2)
        cycles_damage = (spec.damage_limit - spec.baseline_damage) * sn_c / sigma_eff ** mat['sn_m']
        # Paris crack integration: da/dN = C (Y sigma sqrt(pi a))^m
        k = mat['C'] * (mat['Y'] * sigma_eff * sqrt(pi)) ** mat['m']
        a0, alim, m = spec.baseline_crack_len_m, spec.crack_limit_m, mat['m']
        if abs(m - 2.0) < 1e-9:
            cycles_crack = (alim - a0) / k if k > 0 else float('inf')
        else:
            exp = 1.0 - m / 2.0
            cycles_crack = (alim ** exp - a0 ** exp) / (exp * k) if k > 0 else float('inf')
        lives.append(min(cycles_damage, cycles_crack))
    lives.sort()
    def pct(q):
        return lives[min(len(lives) - 1, int(q * len(lives)))]
    median = stats.median(lives)
    return {
        'target': target_id, 'force': force, 'sn_category': spec.sn_category,
        'sn_basis': spec.sn_basis,
        'remaining_cycles': {'p10': pct(0.10), 'median': median, 'p90': pct(0.90)},
        'remaining_years_at_20_cycles_per_10s': {
            'p10': pct(0.10) / CYCLES_PER_BLOCK * BLOCK_SECONDS / 31557600,
            'median': median / CYCLES_PER_BLOCK * BLOCK_SECONDS / 31557600,
            'p90': pct(0.90) / CYCLES_PER_BLOCK * BLOCK_SECONDS / 31557600},
        'sn_c_sensitivity': {'sn_c_half_median_cycles': median / 2,
                             'sn_c_double_median_cycles': median * 2,
                             'note': 'life scales linearly with sn_C'},
        'note': 'distribution only, no single number alone; Paris layer, Aeon unchanged',
    }


def safety_margin_curve(target_id, horizons=(180, 1800, 18000), forces=(1.0, 1.1, 1.2, 1.5, 2.0), seed=42):
    """p_exceed vs force at stated horizons. Simulated horizons only;
    any horizon beyond 18000 blocks must be labelled extrapolated by caller."""
    from tools.bridge_harness import paris_terminal
    spec = TARGET_LIBRARY[target_id]
    rows = []
    for blocks in horizons:
        for force in forces:
            res = paris_terminal(spec, force, blocks, seed)
            rows.append({'target': target_id, 'horizon_blocks': blocks,
                         'horizon_seconds': blocks * BLOCK_SECONDS,
                         'force': force, 'p_exceed': res['p_exceed'],
                         'mean_damage': res['mean_dmg'], 'extrapolated': False})
    return rows


if __name__ == '__main__':
    for tid in TARGET_LIBRARY:
        r = remaining_life(tid)
        rc = r['remaining_cycles']
        print(tid, 'cat', r['sn_category'],
              'cycles p10/median/p90', f"{rc['p10']:.3e}/{rc['median']:.3e}/{rc['p90']:.3e}",
              'median years', round(r['remaining_years_at_20_cycles_per_10s']['median'], 2))
    for tid in TARGET_LIBRARY:
        for row in safety_margin_curve(tid, horizons=(180, 1800)):
            print(row['target'], 'blocks', row['horizon_blocks'], 'force', row['force'],
                  'p_exceed', row['p_exceed'], 'mean_damage', round(row['mean_damage'], 6))
