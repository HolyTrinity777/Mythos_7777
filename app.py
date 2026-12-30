from flask import Flask, request, jsonify
import hmac
import os
from endpoints import ENDPOINTS, ACCESS_KEY, evaluate_simulation
from aeon_engine import AeonEngine, AeonConfig, AeonState
from security import authenticate, check as _security_check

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
    return jsonify({'service': 'Mythos-Zero', 'version': '4.2.0', 'api': 'v1',
                    'deprecation': 'unversioned routes preserved; /v1 is canonical; '
                    'breaking changes only in a new major API version with 90-day notice'})

# Plain-Python request validation (local endpoint deployment).
# Same fields, limits and 400 answers as the former Pydantic models,
# with no native-code dependency, so the service runs in a-Shell on
# iPhone (pure-Python packages only) as well as on any computer.

class InvalidData(Exception):
    def __init__(self, errors):
        super().__init__('invalid data')
        self.errors = errors


def _err(errors, loc, msg):
    errors.append({'loc': loc, 'msg': msg, 'type': 'value_error'})


def _number(value, loc, errors, gt=None, ge=None, le=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _err(errors, loc, 'must be a number')
        return None
    value = float(value)
    if gt is not None and not value > gt:
        _err(errors, loc, f'must be > {gt}')
    if ge is not None and not value >= ge:
        _err(errors, loc, f'must be >= {ge}')
    if le is not None and not value <= le:
        _err(errors, loc, f'must be <= {le}')
    return value


def _integer(value, loc, errors, gt=None, ge=None, le=None):
    if isinstance(value, bool) or not isinstance(value, int):
        _err(errors, loc, 'must be an integer')
        return None
    if gt is not None and not value > gt:
        _err(errors, loc, f'must be > {gt}')
    if ge is not None and not value >= ge:
        _err(errors, loc, f'must be >= {ge}')
    if le is not None and not value <= le:
        _err(errors, loc, f'must be <= {le}')
    return value


def _mapping(value, loc, errors):
    if not isinstance(value, dict):
        _err(errors, loc, 'must be an object')
        return {}
    return value


def _config(raw, errors):
    raw = _mapping(raw if raw is not None else {}, ['config'], errors)
    allowed = {'horizon_s', 'baseline_load', 'damage_limit',
               'crack_limit_m', 'n_trials'}
    for key in raw:
        if key not in allowed:
            _err(errors, ['config', key], 'extra field not permitted')
    return {
        'horizon_s': _integer(raw.get('horizon_s', 1200),
                              ['config', 'horizon_s'], errors, gt=0, le=86400),
        'baseline_load': _number(raw.get('baseline_load', 1.0),
                                 ['config', 'baseline_load'], errors, gt=0),
        'damage_limit': _number(raw.get('damage_limit', 0.85),
                                ['config', 'damage_limit'], errors, gt=0, le=1),
        'crack_limit_m': _number(raw.get('crack_limit_m', 0.02),
                                 ['config', 'crack_limit_m'], errors, gt=0),
        'n_trials': _integer(raw.get('n_trials', 80),
                             ['config', 'n_trials'], errors, ge=1, le=2000),
    }


def _state(raw, errors):
    raw = _mapping(raw, ['state'], errors)
    return {
        'crack_len_m': _number(raw.get('crack_len_m'),
                               ['state', 'crack_len_m'], errors, ge=0),
        'damage': _number(raw.get('damage'), ['state', 'damage'],
                          errors, ge=0, le=1),
        'cycles': _integer(raw.get('cycles'), ['state', 'cycles'],
                           errors, ge=0),
    }


def _profile(raw, errors):
    if not isinstance(raw, list) or not 1 <= len(raw) <= 10000:
        _err(errors, ['profile'], 'must be a list of 1 to 10000 numbers')
        return []
    return [_number(v, ['profile', i], errors, gt=0)
            for i, v in enumerate(raw)]


def _items(raw, name, errors, observation=False):
    if not isinstance(raw, list) or not 1 <= len(raw) <= 10000:
        _err(errors, [name], 'must be a list of 1 to 10000 objects')
        return []
    out = []
    for i, item in enumerate(raw):
        item = _mapping(item, [name, i], errors)
        entry = {}
        if observation:
            entry['load'] = _number(item.get('load'), [name, i, 'load'],
                                    errors, gt=0)
            for opt in ('timestamp', 'source'):
                entry[opt] = item.get(opt)
            for opt in ('temperature_c', 'humidity_pct'):
                entry[opt] = (_number(item[opt], [name, i, opt], errors)
                              if item.get(opt) is not None else None)
        entry['damage'] = _number(item.get('damage'), [name, i, 'damage'],
                                  errors, ge=0, le=1)
        entry['crack_len_m'] = _number(item.get('crack_len_m'),
                                       [name, i, 'crack_len_m'], errors, ge=0)
        out.append(entry)
    return out


def _seed(raw, errors):
    if raw is None:
        return None
    return _integer(raw, ['seed'], errors)


def _parse(payload, kind):
    payload = payload if isinstance(payload, dict) else {}
    errors = []
    if kind == 'calibrate':
        data = {'observations': _items(payload.get('observations'),
                                       'observations', errors, True),
                'config': _config(payload.get('config'), errors)}
    elif kind == 'validate':
        data = {'predictions': _items(payload.get('predictions'),
                                      'predictions', errors),
                'references': _items(payload.get('references'),
                                     'references', errors),
                'config': _config(payload.get('config'), errors)}
    elif kind == 'sensitivity':
        deltas = payload.get('deltas')
        if deltas is not None and not isinstance(deltas, dict):
            _err(errors, ['deltas'], 'must be an object')
            deltas = None
        data = {'state': _state(payload.get('state'), errors),
                'profile': _profile(payload.get('profile'), errors),
                'deltas': deltas,
                'config': _config(payload.get('config'), errors)}
    else:  # simulate / reliability
        data = {'state': _state(payload.get('state'), errors),
                'profile': _profile(payload.get('profile'), errors),
                'seed': _seed(payload.get('seed'), errors),
                'config': _config(payload.get('config'), errors)}
    if errors:
        raise InvalidData(errors)
    return data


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
    return jsonify({'status': 'ok', 'service': 'Mythos-Zero', 'version': '4.2.0', 'mode': 'unified'})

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
        data = _parse(payload, 'calibrate')
    except InvalidData as e:
        return _bad_validation(e.errors)
    eng = AeonEngine(AeonConfig(**data['config']))
    return jsonify(eng.calibrate(data['observations']))

@app.route('/validate', methods=['POST'])
def validate():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = _parse(payload, 'validate')
    except InvalidData as e:
        return _bad_validation(e.errors)
    if len(data['predictions']) != len(data['references']):
        return jsonify({'status': 'INVALID_DATA', 'message': 'predictions and references must have equal length'}), 400
    eng = AeonEngine(AeonConfig(**data['config']))
    return jsonify(eng.validate(data['predictions'], data['references']))

@app.route('/sensitivity', methods=['POST'])
def sensitivity():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = _parse(payload, 'sensitivity')
    except InvalidData as e:
        return _bad_validation(e.errors)
    if data['deltas'] and not set(data['deltas']) <= {'baseline_load', 'damage_limit', 'crack_limit_m'}:
        return jsonify({'status': 'INVALID_DATA', 'message': 'unknown sensitivity parameter'}), 400
    eng = AeonEngine(AeonConfig(**data['config']))
    initial = AeonState(**data['state'])
    return jsonify(eng.sensitivity(initial, data['profile'], data['deltas'] or None))

@app.route('/reliability', methods=['POST'])
def reliability():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = _parse(payload, 'simulate')
    except InvalidData as e:
        return _bad_validation(e.errors)
    eng = AeonEngine(AeonConfig(**data['config']))
    initial = AeonState(**data['state'])
    sim = eng.simulate(initial, data['profile'], seed=data['seed'])
    p = sim['collapse_probability']
    return jsonify({'status': 'RELIABILITY_DONE', 'failure_probability': p, 'reliability': float(1.0 - p), 'damage_band': sim['damage_band'], 'crack_band': sim['crack_band']})

@app.route('/simulate', methods=['POST'])
def simulate():
    if not _auth():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        data = _parse(payload, 'simulate')
    except InvalidData as e:
        return _bad_validation(e.errors)
    eng = AeonEngine(AeonConfig(**data['config']))
    initial = AeonState(**data['state'])
    return jsonify({'status': 'SIMULATED', 'result': eng.simulate(initial, data['profile'], seed=data['seed'])})

@app.errorhandler(500)
def _500(e):
    return jsonify({'status': 'ERROR', 'message': 'internal error'}), 500

if __name__ == '__main__':
    # Local live endpoint. 127.0.0.1 is loopback: this device talking
    # to itself. Set HOST=0.0.0.0 only to answer other devices on the
    # same local network.
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', 8000))
    app.run(host=host, port=port)