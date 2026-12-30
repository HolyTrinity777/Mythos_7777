
# Mythos-Zero

Mythos-Zero is a **target-driven structural simulation API** for modeling resonance, fatigue, damage accumulation, calibration, and validation over named asset targets such as `pipeline_A`, `bridge_B`, and `machine_C`.

It is built as a Flask service with a Monte Carlo fatigue engine and a real target registry. Deployment ground is a **local live endpoint**: the service runs on the owner's own device and answers real HTTP requests there. The host is the owner's choice; a live endpoint is a live endpoint.

## What it is for, who it is for, how to use it

**What it is for.** Bridges, pipelines, and machines carry load
again and again, every day, for years. Each cycle grows cracks a
fraction and builds fatigue damage, until one day the structure
crosses a limit and fails. Mythos-Zero predicts that slow death
before it becomes sudden: how much life is left, and how much extra
load the structure can still take.

**What things.** Anything that carries repeated load: a bridge span
under daily traffic, a pipeline under pressure day and night, a
machine rotor spinning for years — and by the same physics cranes,
ship hulls, wind turbine towers, railway parts, and factory
machines. The built-in targets name the home ground: `pipeline_A`,
`bridge_B`, `machine_C`. It is not a weapon and does not aim or
launch anything; its purpose is protection — keeping structures
alive and people safe.

**Who it is for.** The people responsible for those structures not
breaking: government departments that own bridges and roads; oil,
gas, and water companies that own pipelines; factories and power
plants that own machines; inspection engineers who must decide
*repair now, watch it, or retire it*; and owners and insurers
deciding where maintenance money goes first.

**How to use it.** Feed in what is known about the structure and
read the answer as a decision:

1. `GET /targets` — the named assets and their fatigue basis.
2. `POST /simulate` — current state (crack length, damage, cycles)
   plus the coming load profile gives damage and crack bands and
   collapse probability.
3. `POST /reliability` — the same ground as failure probability and
   reliability.
4. `POST /pulse` and `POST /void/dissolution` — force-escalation
   scans: the safety margin, where collapse probability starts
   rising as load grows.
5. `POST /calibrate` — real observations from sensors or inspection
   fit the model to *that* structure, not structures in general.
6. `POST /validate` — score predictions against measured reality.
7. `POST /sensitivity` — rank which parameter matters most, so
   inspection goes where the risk lives.

**How to measure.** Remaining life is reported as a distribution —
pessimistic band, median, optimistic band — never one fake-exact
number. Read the pessimistic band for safety decisions, the median
for planning, and the spread between them as the uncertainty.
Collapse probability near zero with a wide band means "safe today,
measure again soon"; a rising probability under the force scan is
the safety margin being consumed. Calibration residuals show how
well the model fits the real structure; validation score shows how
well it predicted. A simulation instrument guides decisions — final
safety calls belong to licensed engineers and codes such as
EN 1993-1-9, which the target registry already speaks.

## Quickstart

```bash
git clone https://github.com/HolyTrinity777/Mythos_7777
cd Mythos_7777
pip install -r requirements.txt
python3 run_local.py
```

That starts the local live endpoint on the device itself (loopback —
the device talking to itself), prints its base URL, and prints a
fresh local key. Use the printed base URL below and the key as the
`X-Sovereign-Key` header:

```bash
curl <printed base URL>/health
curl -X POST <printed base URL>/simulate \
  -H 'Content-Type: application/json' -H 'X-Sovereign-Key: <printed key>' \
  -d '{"state":{"crack_len_m":0.005,"damage":0.45,"cycles":1200},"profile":[1.3,1.35,1.4],"seed":7}'
```

Every endpoint, with copy-ready API-tester requests, is in
[`API_TESTER.md`](API_TESTER.md). On iPhone (a-Shell):
`pip install flask` is the only install — the engines are pure
standard library, no NumPy anywhere;
then `python3 run_local.py` and test each endpoint from an API tester
app against the printed base URL.

The local key lives only in the running process and is never written
to a file. With no key configured at all (`python3 app.py` and no
`ACCESS_KEY`), every authenticated route fails closed. There is no
default key in the code.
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

Evidence: both engines were live measured previously on a hosted
endpoint; deployment ground is now the local live endpoint above,
owner-witnessed on the phone with all 14 endpoints successful
([`PHONE_WITNESS.md`](PHONE_WITNESS.md), 2026-12-30) —
same code, same endpoints, host chosen by the owner. Verification is
the live endpoint answering, plus runnable MIT open-source code, its
tests and CI.

Bridge, built as an offline diagnostic only (`tools/bridge_harness.py`):
Aeon load scale fitted against Paris terminal damage per target,
residuals reported per target, never pooled. Longer-horizon test
(fit at 10× horizon, validate at 100×): relative RMSE 15.3%
(pipeline_A), 16.7% (bridge_B), 18.3% (machine_C) against a ≤5%
criterion — criteria NOT met on any target, surrogate claim
rejected. Aeon is a different dimension by intention; the mismatch
is expected. The engines are complementary, not interchangeable,
and Aeon maths is not changed to a Paris cubic copy. The bridge is
internal consistency checking, not physical validation, and no
output should be read as cross-engine validation.

## How it works

- A target is selected by `target_id`.
- The target provides baseline state and limits.
- A load profile is supplied through the API.
- The engine simulates damage and crack growth over repeated trials.
- The API returns summarized results in JSON.

## API endpoints

### `GET /health`
Returns service status and version.

### `GET /version`
Returns service, version, and API version. `/v1/health` and
`/v1/version` answer the same; `/v1` is canonical, unversioned
routes preserved.

### `GET /ping`
Returns engine liveness.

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
    "mean_damage": 0.47338,
    "max_damage": 0.47546,
    "mean_crack_m": 0.005198,
    "max_crack_m": 0.005216,
    "collapse_probability": 0.0,
    "damage_band": [0.47213, 0.47472],
    "crack_band": [0.005188, 0.005210]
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

## Deployment and security

Deployment is the local live endpoint (see "Local live endpoint"
below): hashed scoped API keys (`MYTHOS_API_KEYS`, scopes read /
simulate / admin; legacy `ACCESS_KEY` = admin), per-key and per-IP
rate limiting (429 + Retry-After), `/v1` versioning with unversioned
routes preserved, fail-closed without keys.

## What this project is not

This is not a general intelligence system or autonomous agent by itself. It is a structured simulation backend with a brand and naming layer built around the Mythos-Zero concept.

## Local live endpoint

Originally live measured on a hosted endpoint; the owner chose local
ground instead of a hosting account. A live endpoint is a live
endpoint — the measurement is the endpoint answering real requests,
labelled by its ground: **live measured on local endpoint**.

Start: `python3 run_local.py` (prints base URL and a fresh local key;
`python3 run_local.py <key>` to choose the key). Default bind is
loopback — this device only. Set `HOST=0.0.0.0`
only to answer other devices on the same local network; `PORT`
changes the port.

Env vars (names only): `ACCESS_KEY`, `MYTHOS_API_KEYS`
(`sha256hex:scope,...`, scopes read/simulate/admin), `MYTHOS_ENV`,
`MYTHOS_RATE_LIMIT_PER_MIN`, `MYTHOS_SIMULATE_RATE_LIMIT_PER_MIN`,
`HOST`, `PORT`. No secrets in repo. Startup check: verify `/health`,
`/version`, seeded `/simulate`, and 401 with no key — full sheet in
[`API_TESTER.md`](API_TESTER.md).
Key rotation: add new hash, restart, remove old. Revoke: remove hash,
restart.

## License

MIT.

## Author and Architect

**YOIHENBA SOUGAIJAM**

Date: 15 May 2026
