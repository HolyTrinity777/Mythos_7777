# Mythos-Zero — API tester sheet (local live endpoint)

Start the endpoint first (see README "Local live endpoint"). It prints
a local key. In your API tester app, every authenticated request needs
header `X-Sovereign-Key: <that key>` and, for POST, header
`Content-Type: application/json` with the JSON body shown.

Base URL: `http://127.0.0.1:8000`
(127.0.0.1 is loopback — the phone/device talking to itself. If the
endpoint runs on another device on the same Wi-Fi, use that device's
local address instead, with `HOST=0.0.0.0` set where it runs.)

## Public — no key

| Method | URL | Expected |
|---|---|---|
| GET | `/health` | 200 `{"status":"ok","service":"Mythos-Zero","version":"4.2.0","mode":"unified"}` |
| GET | `/version` | 200, service + version + api v1 |
| GET | `/v1/health` | 200 (same body as /version) |
| GET | `/v1/version` | 200 |
| GET | `/ping` | 200 `{"status":"ok","engine":"endpoints-loaded"}` |
| GET | `/targets` | 200, pipeline_A / bridge_B / machine_C registry |

## Authenticated — X-Sovereign-Key header

### GET `/void/autonomy` — no body
Expected 200, `SOVEREIGN_AUTONOMY_ACTIVE`.

### POST `/pulse`
```json
{"target":"bridge_B","scenario":"default","seed":42}
```
Expected 200, `SIMULATION_COMPLETE`, blueprint with collapse_probability.

### POST `/void/dissolution`
```json
{"mode":"STEALTH","target":"pipeline_A","seed":42}
```
Expected 200, `SIMULATION_COMPLETE`, protocol OMEGA-ZERO.

### POST `/simulate`
```json
{"state":{"crack_len_m":0.005,"damage":0.45,"cycles":1200},"profile":[1.3,1.35,1.4],"seed":7}
```
Expected 200, `SIMULATED`, result with damage_band / crack_band.
Same seed again = same answer exactly.

### POST `/reliability`
```json
{"state":{"crack_len_m":0.005,"damage":0.45,"cycles":1200},"profile":[1.3,1.35,1.4],"seed":7}
```
Expected 200, `RELIABILITY_DONE`, failure_probability + reliability.

### POST `/calibrate`
```json
{"observations":[{"load":1.0,"damage":0.1,"crack_len_m":0.001},{"load":2.0,"damage":0.2,"crack_len_m":0.002}]}
```
Expected 200, fitted slopes/intercepts + residuals.

### POST `/validate`
```json
{"predictions":[{"damage":0.1,"crack_len_m":0.001}],"references":[{"damage":0.11,"crack_len_m":0.0011}]}
```
Expected 200, `VALIDATED`, validation_score.

### POST `/sensitivity`
```json
{"state":{"crack_len_m":0.005,"damage":0.45,"cycles":1200},"profile":[1.3,1.35,1.4]}
```
Expected 200, ranked parameter impacts.

## Gate checks

- POST `/simulate` with **no key** → 401 `invalid or missing API key`.
- POST `/simulate` with profile `[-5]` and key → 400 `INVALID_DATA`.
- POST `/pulse` with target `nope_X` and key → 400 `unknown target`.

A 200 on each endpoint above, from the tester app, is the live
endpoint answering — live deployment measured on local ground.
