from flask import Flask, request, jsonify
import hmac
import os
from endpoints import ENDPOINTS, ACCESS_KEY, evaluate_simulation
from aeon_engine import AeonEngine, AeonConfig, AeonState
from security import authenticate, check as _security_check
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import Annotated, List, Optional

app = Flask(__name__)
app.register_blueprint(ENDPOINTS)


@app.before_request
def _security():
    result = _security_check(request.path, request.headers.get('X-Sovereign-Key'),
                             request.remote_addr or 'unknown', ACCESS_KEY)
    if result:
        status, message, retry = result
        resp = jsonify({'status': 'error', 'message': message}), status
        if retry:
            resp = (jsonify({'status': 'error', 'message': message}), status,
                    {'Retry-After': str(retry)})
        return resp


@app.route('/version', methods=['GET'])
@app.route('/v1/version', methods=['GET'])
@app.route('/v1/health', methods=['GET'])
def version():
    return jsonify({'service': 'Mythos-Zero', 'version': '4.1.0', 'api': 'v1',
                    'deprecation': 'unversioned routes preserved; /v1 is canonical; '
                    'breaking changes only in a new major API version with 90-day notice'})

class Observation(BaseModel):
    timestamp: Optional[str] = None
    load: float = Field(..., gt=0)
    damage: float = Field(..., ge=0, le=1)
    crack_len_m: float = Field(..., ge=0)
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    source: Optional[str] = None

class State(BaseModel):
    crack_len_m: float = Field(..., ge=0)
    damage: float = Field(..., ge=0, le=1)
    cycles: int = Field(..., ge=0)

class ValidateItem(BaseModel):
    damage: float = Field(..., ge=0, le=1)
    crack_len_m: float = Field(..., ge=0)

class Config(BaseModel):
    model_config = ConfigDict(extra='forbid')
    horizon_s: int = Field(1200, gt=0, le=86400)
    baseline_load: float = Field(1.0, gt=0)
    damage_limit: float = Field(0.85, gt=0, le=1)
    crack_limit_m: float = Field(0.02, gt=0)
    n_trials: int = Field(80, ge=1, le=2000)

Profile = List[Annotated[float, Field(gt=0)]]

class CalibrateRequest(BaseModel):
    observations: List[Observation] = Field(..., min_length=1, max_length=10000)
    config: Config = Config()

class ValidateRequest(BaseModel):
    predictions: List[ValidateItem] = Field(..., min_length=1, max_length=10000)
    references: List[ValidateItem] = Field(..., min_length=1, max_length=10000)
    config: Config = Config()

class SimulateRequest(BaseModel):
    state: State
    profile: Profile = Field(..., min_length=1, max_length=10000)
    seed: Optional[int] = None
    config: Config = Config()

class SensitivityRequest(BaseModel):
    state: State
    profile: Profile = Field(..., min_length=1, max_length=10000)
    deltas: Optional[dict] = None
    config: Config = Config()


def _auth():
    key = request.headers.get('X-Sovereign-Key')
    if not key:
        return False
    if ACCESS_KEY and hmac.compare_digest(key, ACCESS_KEY):
        return True
    return authenticate(key) in ('simulate', 'admin')


def _bad_validation(err):
    return jsonify({'status': 'INVALID_DATA', 'message': err}), 400

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'service': 'Mythos-Zero', 'version': '4.1.0', 'mode': 'unified'})

@app.route('/void/autonomy', methods=['GET'])
def autonomy():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Void Access Denied'}), 403
    ledger = []
    if os.path.exists('g.json'):
        with open('g.json', 'r', encoding='utf-8') as f:
            ledger = f.readlines()[-10:]
    return jsonify({
        'status': 'SOVEREIGN_AUTONOMY_ACTIVE',
        'substrate_state': 'DRIFTING',
        'monitoring_frequency': '59.7 Hz (Locked)',
        'sovereign_ledger_preview': [x.strip() for x in ledger],
        'instruction': 'The engine is currently scanning for environmental resonance.'
    })

@app.route('/void/dissolution', methods=['POST'])
def dissolution():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Void Access Denied'}), 403
    payload = request.get_json(silent=True) or {}
    mode = str(payload.get('mode', 'STEALTH')).upper()
    target = payload.get('target', 'pipeline_A')
    if mode not in ('STEALTH', 'ATTACK'):
        return jsonify({'status': 'INVALID_DATA', 'message': 'mode must be STEALTH or ATTACK'}), 400
    if target not in ('pipeline_A', 'bridge_B', 'machine_C'):
        return jsonify({'status': 'INVALID_DATA', 'message': 'unknown target'}), 400
    try:
        seed, sim, final_res, history, force_factor, contagion, spec = evaluate_simulation(mode=mode, target=target, seed=payload.get('seed'))
        return jsonify({
            'status': 'SIMULATION_COMPLETE',
            'protocol': 'OMEGA-ZERO',
            'shard_id': f'VOID-{seed}',
            'mode': mode,
            'target': target,
            'target_spec': {
                'target_id': spec.target_id,
                'target_type': spec.target_type,
                'asset_name': spec.asset_name,
                'material': spec.material,
                'location': spec.location,
                'damage_limit': spec.damage_limit,
                'crack_limit_m': spec.crack_limit_m,
            },
            'audit_metadata': {
                'monitoring_frequency_hz': 59.7,
                'contagion_potential': contagion['grid_impact'],
                'simulation_traces': len(history),
                'force_scan_range': [h['force_amp'] for h in history[:5]]
            },
            'blueprint': {
                'force_factor': force_factor,
                'mean_damage': round(final_res['mean_dmg'], 4),
                'max_damage': round(final_res['max_dmg'], 4),
                'mean_crack_m': round(final_res['mean_crack_m'], 6),
                'max_crack_m': round(final_res['max_crack_m'], 6),
                'collapse_probability': round(final_res['p_exceed'], 4),
                'damage_ci_90': [round(final_res['dmg_ci_90'][0], 4), round(final_res['dmg_ci_90'][1], 4)],
                'terminal_horizon': bool(final_res['p_exceed'] >= 0.95)
            },
            'engine': 'Omega-Zero-Dissolution-Substrate'
        })
    except Exception:
        return jsonify({'status': 'ERROR', 'message': 'simulation failed', 'target': payload.get('target', 'pipeline_A')}), 500

@app.route('/pulse', methods=['POST'])
def pulse():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized Substrate Access'}), 403
    payload = request.get_json(silent=True) or {}
    target = payload.get('target', 'pipeline_A')
    scenario = str(payload.get('scenario', 'default')).lower()
    if scenario not in ('default', 'stealth', 'attack'):
        return jsonify({'status': 'INVALID_DATA', 'message': 'scenario must be default, stealth or attack'}), 400
    if target not in ('pipeline_A', 'bridge_B', 'machine_C'):
        return jsonify({'status': 'INVALID_DATA', 'message': 'unknown target'}), 400
    try:
        seed, sim, final_res, history, force_factor, contagion, spec = evaluate_simulation(
            mode='ATTACK' if scenario == 'attack' else 'STEALTH',
            target=target, seed=payload.get('seed')
        )
        return jsonify({
            'status': 'SIMULATION_COMPLETE',
            'mythos_id': f'MYTHOS-ZERO-SIG-{seed}',
            'entropy_seed': seed,
            'target': target,
            'scenario': scenario,
            'target_spec': {
                'target_id': spec.target_id,
                'target_type': spec.target_type,
                'asset_name': spec.asset_name,
                'material': spec.material,
                'location': spec.location,
                'damage_limit': spec.damage_limit,
                'crack_limit_m': spec.crack_limit_m,
            },
            'audit_metadata': {
                'resonance_state': 'ANALYZED',
                'threat_level': 'SIMULATED',
                'sync_gate_hz': 0.1,
                'top_patterns_evaluated': 5,
                'contagion_potential': contagion['grid_impact']
            },
            'blueprint': {
                'force_factor': force_factor,
                'mean_damage': round(final_res['mean_dmg'], 4),
                'max_damage': round(final_res['max_dmg'], 4),
                'mean_crack_m': round(final_res['mean_crack_m'], 6),
                'max_crack_m': round(final_res['max_crack_m'], 6),
                'collapse_probability': round(final_res['p_exceed'], 4),
                'damage_ci_90': [round(final_res['dmg_ci_90'][0], 4), round(final_res['dmg_ci_90'][1], 4)],
                'terminal_horizon': bool(final_res['p_exceed'] >= 0.95),
                'trace_sample': history[:5]
            },
            'engine': 'Mythos-Zero-Terminal-Singularity'
        })
    except Exception:
        return jsonify({'status': 'ERROR', 'message': 'simulation failed', 'target': payload.get('target', 'pipeline_A')}), 500


@app.route('/calibrate', methods=['POST'])
def calibrate():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = CalibrateRequest(**payload)
    except ValidationError as e:
        return _bad_validation(e.errors())
    eng = AeonEngine(AeonConfig(**data.config.model_dump()))
    return jsonify(eng.calibrate([o.model_dump() for o in data.observations]))

@app.route('/validate', methods=['POST'])
def validate():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = ValidateRequest(**payload)
    except ValidationError as e:
        return _bad_validation(e.errors())
    if len(data.predictions) != len(data.references):
        return jsonify({'status': 'INVALID_DATA', 'message': 'predictions and references must have equal length'}), 400
    eng = AeonEngine(AeonConfig(**data.config.model_dump()))
    return jsonify(eng.validate([p.model_dump() for p in data.predictions], [r.model_dump() for r in data.references]))

@app.route('/sensitivity', methods=['POST'])
def sensitivity():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = SensitivityRequest(**payload)
    except ValidationError as e:
        return _bad_validation(e.errors())
    if data.deltas and not set(data.deltas) <= {'baseline_load', 'damage_limit', 'crack_limit_m'}:
        return jsonify({'status': 'INVALID_DATA', 'message': 'unknown sensitivity parameter'}), 400
    eng = AeonEngine(AeonConfig(**data.config.model_dump()))
    initial = AeonState(**data.state.model_dump())
    return jsonify(eng.sensitivity(initial, data.profile, data.deltas or None))

@app.route('/reliability', methods=['POST'])
def reliability():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = SimulateRequest(**payload)
    except ValidationError as e:
        return _bad_validation(e.errors())
    eng = AeonEngine(AeonConfig(**data.config.model_dump()))
    initial = AeonState(**data.state.model_dump())
    sim = eng.simulate(initial, data.profile, seed=data.seed)
    p = sim['collapse_probability']
    return jsonify({'status': 'RELIABILITY_DONE', 'failure_probability': p, 'reliability': float(1.0 - p), 'damage_band': sim['damage_band'], 'crack_band': sim['crack_band']})

@app.route('/simulate', methods=['POST'])
def simulate():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = SimulateRequest(**payload)
    except ValidationError as e:
        return _bad_validation(e.errors())
    eng = AeonEngine(AeonConfig(**data.config.model_dump()))
    initial = AeonState(**data.state.model_dump())
    return jsonify({'status': 'SIMULATED', 'result': eng.simulate(initial, data.profile, seed=data.seed)})

@app.errorhandler(500)
def _500(e):
    return jsonify({'status': 'ERROR', 'message': 'internal error'}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)