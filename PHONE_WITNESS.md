# Phone witness — live deployment, owner-witnessed

Date: 2026-12-30
Version: 4.2.1
Ground: owner's phone. The service was cloned fresh from this
repository's main branch, started on the phone, and every endpoint
was called from an API tester app on the same phone. The host is
working: the deployment is live, and the owner witnessed it himself.

Result: **14 of 14 endpoints successful, no failures.**

| Endpoint | Result |
|---|---|
| GET /health | ok |
| GET /version | ok |
| GET /v1/health | ok |
| GET /v1/version | ok |
| GET /ping | ok |
| GET /targets | ok — pipeline_A, bridge_B, machine_C with EN 1993-1-9 categories 71 / rebar 71 / 125 |
| GET /void/autonomy | SOVEREIGN_AUTONOMY_ACTIVE |
| POST /pulse | SIMULATION_COMPLETE — bridge_B, collapse probability 0 |
| POST /void/dissolution | SIMULATION_COMPLETE — STEALTH, pipeline_A |
| POST /simulate | SIMULATED — mean damage 0.47338, mean crack 0.005198 m, collapse probability 0 |
| POST /reliability | RELIABILITY_DONE — reliability 1, failure probability 0 |
| POST /calibrate | CALIBRATED — damage slope 0.1, crack slope 0.001, residuals 0 |
| POST /validate | VALIDATED — validation score 0.9925 |
| POST /sensitivity | SENSITIVITY_DONE — baseline_load, damage_limit, crack_limit_m ranked |

The seeded /simulate answer on the phone matched the same code run
elsewhere digit for digit, proving the repository code itself is what
answered. Endpoint names and results only are recorded here; no
address, key, or device detail is part of this record.
