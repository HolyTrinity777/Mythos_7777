# Changelog

## 4.2.1 — Aeon pure standard library (phone witness fix)
- Owner phone witness 2026-12-30: POST /simulate returned 500 in
  a-Shell because its bundled iOS NumPy breaks importing
  numpy.random (ValueError: Invalid integer data type 'b').
- aeon_engine.py rewritten pure standard library: random.Random
  gauss for the Monte Carlo seed factor, closed-form least squares
  for calibrate, linear-interpolation quantile for the bands.
  Aeon maths and dimension unchanged; the seeded random stream
  differs from the NumPy stream, so seeded numbers shift slightly.
- NumPy removed from requirements and pyproject: Flask is the only
  dependency. The local endpoint now lives on the phone whole.
- Phone witness complete 2026-12-30: owner cloned main fresh on
  his phone, started the service there, and called every endpoint
  from an API tester app — 14 of 14 successful, no failures.
  Recorded in PHONE_WITNESS.md (endpoint names and results only).

## 4.2.0 — Local live endpoint
- Deployment ground changed by owner choice: hosted/Render road
  removed (render.yaml, Dockerfile, compose, gunicorn deleted);
  Mythos-Zero deploys as a local live endpoint,
  `python3 run_local.py`, printing its base URL and a fresh
  local key that lives only in the running process.
- Pydantic replaced with plain-Python validation: same fields,
  limits and 400 INVALID_DATA answers, no native-code dependency,
  so the service runs in a-Shell on iPhone (Flask pure Python)
  as well as on any computer. (NumPy followed in 4.2.1.)
- API_TESTER.md: every endpoint with copy-ready tester requests and
  gate checks (401 no key, 400 bad data).
- Engines and endpoints unchanged; Aeon dimension unchanged.

## Phase C1 — merged 2026-12-21
- sn_C now per target from EN 1993-1-9 detail categories (owner-chosen
  2026-12-21): pipeline_A welded girth weld category 71
  (sn_C 5e10 -> 7.15822e11, Miner damage rate /14.3); bridge_B rebar
  category 71, labelled rebar, concrete crack separate (same sn_C change);
  machine_C smooth machined unwelded rotor category 125
  (sn_C 5e10 -> 3.90625e12, damage rate /78.1).
- Output change: mean_damage increments shrink by those factors; seeded
  golden values re-baselined in tests. Collapse probability remains 0.0
  in the current horizon regime, noted not hidden.
- Offline Aeon-Paris bridge harness (tools/bridge_harness.py): internal
  consistency only, residuals per target, never pooled, not physical
  validation. No API change.

## Phase C2 complete — merged 2026-12-21
- Remaining-life distribution per target (tools/remaining_life.py):
  median + 10/90 percentiles, Monte Carlo + sn_C sensitivity, no single
  number alone. Seed 42 median cycles: pipeline_A 8.488e6, bridge_B
  2.986e7, machine_C 1.757e7 at force 1.0.
- Safety-margin curve p_exceed vs force with horizon axis; p=0.0 at
  180/1800 blocks, force to 2.0, reported as 0, collapse never faked.
  Horizons beyond simulated range labelled extrapolated.
- Aeon dimension unchanged; engines complementary, not interchangeable;
  bridge mismatch expected, surrogate claim rejected.

## Phase C3 production — merged 2026-12-21
- Dockerfile + compose: non-root, healthcheck, pinned deps,
  .dockerignore, env config only, no secrets in image/repo.
- Auth scopes read/simulate/admin, keys hashed at rest
  (MYTHOS_API_KEYS sha256:scope), legacy ACCESS_KEY = admin,
  prod fail-closed, rotation/revoke documented in security.py.
- Rate limiting per-key + per-IP, simulate stricter, 429 +
  Retry-After, env-configurable.
- /v1 routes preserved alongside unversioned, /version endpoint,
  deprecation policy: breaking changes only in new major version
  with 90-day notice. No breaking API change.
- Render blueprint render.yaml, health /health, env names only.
  Originally live, currently suspended wording unchanged until
  actual redeploy verified.
