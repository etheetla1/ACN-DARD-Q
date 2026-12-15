# Headroom on the validated simulator: rules fixed before the runs (Dec 13, 2026)

**Known before writing this:** the v3 medians in `VALIDATION_V3.md`, including `oracle_now`. They already suggest a gap on burst_per2 and fail3, and
almost none on shift2 and unequal2. The selector bound and the tuned rules have not been run.

**Setup.** Simulator frozen at the hash that passed v3. Default tier (0.5 s flow counters). Fresh seeds 401-430 (not calibration, gate, train, validation or test seeds).

**Baseline.** The tier's rules, each with its knob tuned on validation seeds 201-210 (`agent.py tune-rules`). Best rule per workload = lowest median p99 on
seeds 401-430, which favours the rules.

**Bounds.**
- `tier_selector`: every 50 ms, take the proposal (or "keep") of the tier's own tuned rules that scores best on the true next 0.25 s. Bounds stage 1.
- `oracle_now`: exhaustive search on true current rates. Bounds stages 2 and 3.
Both are heuristic (M/M/1 score), so neither is a strict optimum.

**Decision, on the four workloads that passed the gate** (the other three are reported, not counted):
- A workload counts if the paired p99 gap over the best rule has a 95% CI lower end >= 10% (the kill rule fixed in RESULTS.md).
- `tier_selector` counts in >= 2 workloads: train stage 1.
- Only `oracle_now` counts in >= 2: stage 1 cannot win; report, do not train it. Stage 2 would need its own plan.
- Neither: no agent is worth training on these workloads.

**Cross-check in Mininet, no simulator involved:** the same gap, untuned best rule vs `oracle_now`, on the v3 Mininet runs (seeds 31-60).
A workload counts only if this gap is also >= 10% with the CI lower end >= 10%.

## Added after the first result, before running the rule below
**First result:** `tier_selector` counts on fail3 only (1 of 4), so stage 1 is not trained. burst_rand2 and leafspine_asym show large gaps but are not validated.

**Control (the P7 lesson): is the gap learning, or a missing rule?** No tier rule corrects for the counter clock restarting at each rule change (P31).
`opt_aligned` is `opt_slow_sf` with one change: a flow's rate is its count change between two observed counter refreshes, divided by the time between them.
Tuned on validation seeds 201-210 over the plan's budget of 12 settings, one setting for all workloads, `unequal2` excluded.
Then it joins the rules on seeds 401-430 and the gaps are recomputed. Those seeds have been looked at, so a pass/fail that rests on this needs fresh seeds.
