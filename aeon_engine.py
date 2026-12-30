from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import math
import random
import statistics as stats


def _quantile(values, q):
    """Linear-interpolation quantile, same definition numpy used."""
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    pos = q * (len(ordered) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(ordered[int(pos)])
    return float(ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo))


def _least_squares(xs, ys):
    """Closed-form fit y = a*x + b (what numpy lstsq computed here)."""
    mean_x = stats.mean(xs)
    mean_y = stats.mean(ys)
    denom = sum((x - mean_x) ** 2 for x in xs)
    a = 0.0 if denom == 0 else sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom
    return a, mean_y - a * mean_x


def _rmse(xs, ys, a, b):
    return math.sqrt(stats.mean([(y - (a * x + b)) ** 2 for x, y in zip(xs, ys)]))

@dataclass
class AeonConfig:
    horizon_s: int = 1200
    baseline_load: float = 1.0
    damage_limit: float = 0.85
    crack_limit_m: float = 0.02
    n_trials: int = 80

@dataclass
class AeonState:
    crack_len_m: float
    damage: float
    cycles: int = 0

class AeonEngine:
    def __init__(self, config: Optional[AeonConfig] = None):
        self.config = config or AeonConfig()
        self.blocks = max(1, self.config.horizon_s // 10)

    def _stress(self, load: float, damage: float) -> float:
        return load * (1.0 + 2.2 * damage + 1.4 * damage * damage)

    def _step(self, state: AeonState, load: float, seed_factor: float) -> AeonState:
        s = self._stress(load, state.damage)
        crack_delta = 0.00002 * s * seed_factor * (1.0 + state.crack_len_m * 12.0)
        dmg_delta = 0.0025 * s * seed_factor
        return AeonState(
            crack_len_m=min(10.0, state.crack_len_m + crack_delta),
            damage=min(1.0, state.damage + dmg_delta),
            cycles=state.cycles + 1,
        )

    def simulate(self, initial: AeonState, profile: List[float], trials: int = None, seed: int = None) -> Dict[str, Any]:
        trials = trials or self.config.n_trials
        rng = random.Random(seed)
        damages = []
        cracks = []
        exceed = 0
        for _ in range(trials):
            state = AeonState(initial.crack_len_m, initial.damage, initial.cycles)
            for load in profile:
                seed_factor = rng.gauss(1.0, 0.08)
                state = self._step(state, load * self.config.baseline_load, seed_factor)
                if state.damage >= self.config.damage_limit or state.crack_len_m >= self.config.crack_limit_m:
                    break
            damages.append(state.damage)
            cracks.append(state.crack_len_m)
            if state.damage >= self.config.damage_limit or state.crack_len_m >= self.config.crack_limit_m:
                exceed += 1
        return {
            'mean_damage': float(stats.mean(damages)),
            'max_damage': float(max(damages)),
            'mean_crack_m': float(stats.mean(cracks)),
            'max_crack_m': float(max(cracks)),
            'collapse_probability': float(exceed / trials),
            'damage_band': [_quantile(damages, 0.10), _quantile(damages, 0.90)],
            'crack_band': [_quantile(cracks, 0.10), _quantile(cracks, 0.90)],
        }

    def calibrate(self, observations: List[Dict[str, float]]) -> Dict[str, Any]:
        """Least-squares fit damage = a*load + b, crack = c*load + d.

        Fitted constants: a, b, c, d. Bounds: a, c clamped >= 0 (damage
        and crack do not decrease with load); limits derived from the
        fitted values at mean load, clamped to prior ranges. Residuals:
        RMSE for damage and crack are reported. Observations only;
        this does not calibrate against the Paris engine (not built).
        Pure standard library: numpy.random is broken in a-Shell's
        iOS numpy build, and the local endpoint must live on the phone.
        """
        if not observations:
            return {'status': 'NO_DATA', 'message': 'No observations provided'}
        loads = [float(o['load']) for o in observations if 'load' in o]
        damages = [float(o['damage']) for o in observations if 'damage' in o]
        cracks = [float(o['crack_len_m']) for o in observations if 'crack_len_m' in o]
        if len(loads) < 2 or len(damages) != len(loads):
            return {'status': 'INVALID_DATA', 'message': 'Need >=2 observations with load and damage'}
        a, b = _least_squares(loads, damages)
        a = max(0.0, a)
        rmse_damage = _rmse(loads, damages, a, b)
        c = d = rmse_crack = None
        if len(cracks) == len(loads):
            c, d = _least_squares(loads, cracks)
            c = max(0.0, c)
            rmse_crack = _rmse(loads, cracks, c, d)
        avg_load = stats.mean(loads)
        self.config.baseline_load = avg_load
        self.config.damage_limit = float(min(0.98, max(0.55, a * avg_load + b + 0.15)))
        if c is not None:
            self.config.crack_limit_m = float(min(0.05, max(0.005, (c * avg_load + d) * 1.2)))
        return {
            'status': 'CALIBRATED',
            'fit': {'damage_slope_a': a, 'damage_intercept_b': b,
                    'crack_slope_c': c, 'crack_intercept_d': d},
            'residuals': {'rmse_damage': rmse_damage, 'rmse_crack_m': rmse_crack},
            'baseline_load': self.config.baseline_load,
            'damage_limit': self.config.damage_limit,
            'crack_limit_m': self.config.crack_limit_m,
            'observations': len(observations),
        }

    def validate(self, predictions: List[Dict[str, float]], references: List[Dict[str, float]]) -> Dict[str, Any]:
        if not predictions or not references:
            return {'status': 'NO_DATA', 'message': 'Need predictions and references'}
        n = min(len(predictions), len(references))
        mae_damage = stats.mean(
            [abs(float(predictions[i].get('damage', 0.0)) - float(references[i].get('damage', 0.0))) for i in range(n)]
        )
        mae_crack = stats.mean(
            [abs(float(predictions[i].get('crack_len_m', 0.0)) - float(references[i].get('crack_len_m', 0.0))) for i in range(n)]
        )
        return {
            'status': 'VALIDATED',
            'n': n,
            'mae_damage': mae_damage,
            'mae_crack_m': mae_crack,
            'validation_score': float(max(0.0, 1.0 - (mae_damage + mae_crack * 50.0) / 2.0)),
        }

    def sensitivity(self, initial: AeonState, profile: List[float], deltas: Dict[str, float] = None, seed: int = 0) -> Dict[str, Any]:
        deltas = deltas or {'baseline_load': 0.10, 'damage_limit': 0.03, 'crack_limit_m': 0.003}
        base = self.simulate(initial, profile, trials=50, seed=seed)  # common random numbers
        base_prob = base['collapse_probability']
        results = []
        for name, delta in deltas.items():
            old = getattr(self.config, name)
            setattr(self.config, name, old + delta)
            perturbed = self.simulate(initial, profile, trials=50, seed=seed)
            setattr(self.config, name, old)
            results.append({
                'parameter': name,
                'delta': delta,
                'baseline_collapse_probability': base_prob,
                'perturbed_collapse_probability': perturbed['collapse_probability'],
                'impact': float(perturbed['collapse_probability'] - base_prob),
            })
        results.sort(key=lambda x: abs(x['impact']), reverse=True)
        return {'status': 'SENSITIVITY_DONE', 'ranked': results}

    def reliability(self, initial: AeonState, profile: List[float]) -> Dict[str, Any]:
        sim = self.simulate(initial, profile, trials=self.config.n_trials)
        p = sim['collapse_probability']
        return {
            'status': 'RELIABILITY_DONE',
            'failure_probability': p,
            'reliability': float(1.0 - p),
            'damage_band': sim['damage_band'],
            'crack_band': sim['crack_band'],
        }