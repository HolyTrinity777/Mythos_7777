# Changelog

## Unreleased — Phase C1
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
