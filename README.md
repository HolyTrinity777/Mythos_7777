
# Mythos-Zero

Mythos-Zero is a **target-driven structural simulation API** for modeling resonance, fatigue, damage accumulation, calibration, and validation over named asset targets such as `pipeline_A`, `bridge_B`, and `machine_C`.

It is built as a Flask service with a Monte Carlo fatigue engine and a real target registry. The system is designed to run on lightweight cloud infrastructure such as Render while still exposing a clear, data-driven simulation workflow.

## Quickstart

```bash
git clone https://github.com/HolyTrinity777/Mythos_7777
cd Mythos_7777
pip install -r requirements.txt
ACCESS_KEY=change-me python3 app.py
curl localhost:5000/health
curl -X POST localhost:5000/simulate \
  -H 'Content-Type: application/json' -H 'X-Sovereign-Key: change-me' \
  -d '{"state":{"crack_len_m":0.005,"damage":0.45,"cycles":1200},"profile":[1.3,1.35,1.4],"seed":7}'
```

`ACCESS_KEY` is required: with no `ACCESS_KEY` set, every authenticated
route fails closed (403). There is no default key.
Run tests with `pip install pytest==9.2.0 && PYTHONPATH=. pytest -q`.

## What this project is

Mythos-Zero is an HTTP API that provides:

- Target-aware simulation.
- Calibration from observations.
- Validation against references.
- Reliability estimation.
- Sensitivity analysis.
- Deployment-friendly JSON responses.

## Core architecture

The codebase is split into a few layers:

- `app.py` — Flask app and route layer.
- `endpoints.py` — higher-level simulation routes such as `/void/dissolution` and `/pulse`.
- `targets_real.py` — target registry and target metadata.
- `aeon_engine.py` — fatigue, calibration, validation, sensitivity, and reliability logic.

## Two engines, by design

Mythos-Zero runs two engines intentionally. They are not duplicates and
are not merged.

**Paris/S-N/Miner engine — asset layer** (`endpoints.py`, routes
`/void/dissolution`, `/pulse`). Target-driven: named assets
(`pipeline_A`, `bridge_B`, `machine_C`) with registry baselines and
limits. Fracture mechanics in physical units: stress intensity
`dK = Y·σ·√(π·a)`, Paris crack growth `da = C·dK^m`, S-N life and Miner
damage accumulation, resonance amplification, policy actions
(HOLD / REDUCE_LOAD / REDUCE_SPEED). The force-escalation scan
(1.0 → 1.20, stopping at collapse probability ≥ 0.95) is resilience /
safety-margin testing: a collapse-threshold search. Same scan, dual
reading — attack modelling and safety-margin search. The void/pulse
naming is deliberate surface identity over this physical engine.

**Aeon engine — instrument/metrology layer** (`aeon_engine.py`, routes
`/simulate`, `/reliability`, `/sensitivity`, `/calibrate`, `/validate`).
Caller-driven: state and load profile in, seeded Monte Carlo
distribution out, plus calibration from observations, validation
against references, sensitivity and reliability estimation. It answers
how trustworthy the model is and what matters, not what a named asset
does.

Evidence: both engines were live measured previously; the live
deployment is currently suspended / not redeployed. Verification now
is runnable MIT open-source code, its tests and CI. Vision, not built yet: a bridge
that calibrates/validates Aeon against the Paris engine is a future
Phase B/C design question. It does not exist in the current code, and
no current output should be read as cross-engine validation.

## How it works

- A target is selected by `target_id`.
- The target provides baseline state and limits.
- A load profile is supplied through the API.
- The engine simulates damage and crack growth over repeated trials.
- The API returns summarized results in JSON.

## API endpoints

### `GET /health`
Returns service status and version.

### `GET /targets`
Lists available built-in targets.

### `GET /void/autonomy`
Returns sovereign access state and a ledger preview.
Requires `X-Sovereign-Key`.

### `POST /void/dissolution`
Runs a target-based simulation using the selected asset profile.
Requires `X-Sovereign-Key`.

### `POST /pulse`
Runs the same simulation path with a scenario flag for `STEALTH` or `ATTACK`.
Requires `X-Sovereign-Key`.

### `POST /calibrate`
Fits model values from observations.
Requires `X-Sovereign-Key`.

### `POST /validate`
Compares predictions and references.
Requires `X-Sovereign-Key`.

### `POST /sensitivity`
Measures how parameters affect collapse probability.
Requires `X-Sovereign-Key`.

### `POST /reliability`
Returns failure probability and reliability from the simulation output.
Requires `X-Sovereign-Key`.

### `POST /simulate`
Runs the core Monte Carlo simulation.
Requires `X-Sovereign-Key`.

## Target model

Built-in targets currently include:

- `pipeline_A` — pipeline section.
- `bridge_B` — bridge span.
- `machine_C` — rotating machine rotor.

Each target contains:

- Baseline crack length.
- Baseline damage.
- Load baseline.
- Damage limit.
- Crack limit.
- Material and location metadata.

## Example response shape

`POST /simulate` (seed 7, payload in Quickstart) returns:

```json
{
  "status": "SIMULATED",
  "result": {
    "mean_damage": 0.4730,
    "max_damage": 0.4749,
    "mean_crack_m": 0.005195,
    "max_crack_m": 0.005211,
    "collapse_probability": 0.0,
    "damage_band": [0.4718, 0.4742],
    "crack_band": [0.005185, 0.005205]
  }
}
```

`POST /void/dissolution` and `POST /pulse` return
`status: SIMULATION_COMPLETE` with a `blueprint` object instead.

## Calibration

Calibration expects real observation data.

Example payload:

```json
{
  "observations": [
    {
      "load": 1.0,
      "damage": 0.78,
      "crack_len_m": 0.0067,
      "temperature_c": 32.0,
      "humidity_pct": 58.0,
      "source": "pipeline_A"
    }
  ],
  "config": {
    "horizon_s": 1200,
    "baseline_load": 1.0,
    "damage_limit": 0.88,
    "crack_limit_m": 0.016,
    "n_trials": 80
  }
}
```

## Validation

Validation expects paired predictions and references.

Example payload:

```json
{
  "predictions": [
    {"damage": 0.79, "crack_len_m": 0.0067}
  ],
  "references": [
    {"damage": 0.785, "crack_len_m": 0.00672}
  ]
}
```

## Sensitivity

Sensitivity expects a top-level `state` and `profile`.

Example payload:

```json
{
  "state": {
    "crack_len_m": 0.005,
    "damage": 0.45,
    "cycles": 1200
  },
  "profile": [1.3, 1.35, 1.4, 1.45, 1.5, 1.55, 1.6],
  "config": {
    "baseline_load": 1.0,
    "crack_limit_m": 0.016,
    "damage_limit": 0.88,
    "horizon_s": 1200,
    "n_trials": 80
  }
}
```

## Deployment

The service is designed to run on Render or any similar Flask host.

Typical setup:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --bind 0.0.0.0:$PORT --log-level debug --access-logfile - --error-logfile -`
- Environment variables: `ACCESS_KEY`, `PORT`, `PYTHONUNBUFFERED`

## Security

The API uses a header-based access check:

- `X-Sovereign-Key`

The value must match `ACCESS_KEY` in the environment.

## Quickstart

```bash
git clone https://github.com/HolyTrinity777/Mythos_7777
cd Mythos_7777
pip install -r requirements.txt
ACCESS_KEY=change-me python3 app.py
curl localhost:5000/health
curl -X POST localhost:5000/simulate \
  -H 'Content-Type: application/json' -H 'X-Sovereign-Key: change-me' \
  -d '{"state":{"crack_len_m":0.005,"damage":0.45,"cycles":1200},"profile":[1.3,1.35,1.4],"seed":7}'
```

`ACCESS_KEY` is required: with no `ACCESS_KEY` set, every authenticated
route fails closed (403). There is no default key.
Run tests with `pip install pytest==9.2.0 && PYTHONPATH=. pytest -q`.

## What this project is not

This is not a general intelligence system or autonomous agent by itself. It is a structured simulation backend with a brand and naming layer built around the Mythos-Zero concept.

## License

MIT.

## Author

YOIHENBA SOUGAIJAM
date 15 may 2026

## Deploy (redeploy-ready, currently suspended)

Originally live measured; live deployment currently suspended / not
redeployed. Wording changes only after an actual redeploy is verified.

Docker: `docker build -t mythos . && docker run -p 8000:8000 -e ACCESS_KEY=... mythos`
or `docker compose up`. Render: blueprint `render.yaml`, Docker runtime,
health check `/health`, start via Dockerfile CMD (gunicorn).
Env vars (names only): `ACCESS_KEY`, `MYTHOS_API_KEYS`
(`sha256hex:scope,...`, scopes read/simulate/admin), `MYTHOS_ENV`,
`MYTHOS_RATE_LIMIT_PER_MIN`, `MYTHOS_SIMULATE_RATE_LIMIT_PER_MIN`, `PORT`.
No secrets in image or repo. Startup check: prod mode fails closed
without keys; verify `/health`, `/version`, seeded `/simulate`.
Key rotation: add new hash, deploy, remove old. Revoke: remove hash, restart.
