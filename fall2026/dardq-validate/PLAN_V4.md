# Validation v4: burst_rand2, rules fixed before the data (written Dec 13, 2026, before any run on seeds 61-90)

**Why.** v3 passed on shift2, unequal2, fail3 and burst_per2. The headroom test on that simulator (`../dardq-headroom/PLAN_HEADROOM_V3.md`) then found
room for a rule selector in only one of those four, fail3 (51% [43, 59]). The kill rule needs two. Of the workloads never validated, burst_rand2
(30% [20, 42]) and leafspine_asym (43% [33, 53]) also show room.

**Disclosure.** burst_rand2 was picked after seeing that result, because it may supply the second workload and runs in the existing harness
(leafspine_asym needs a new topology). It was in the seven workloads of the original headroom test and in the agent's training families, so it is not a new
workload. Because it was picked on seen data, nothing below reuses seeds 401-430.

**Gate.** `PLAN_V2.md`, unchanged: 7 default-tier policies, 2 repeats, seeds 61-90, 420 runs, simulator at the hash that passed v3. `power.py`: a
perfect simulator passes 98% of the time. One look: `compare_v2.py v4 VALIDATION_V4.md`, when all runs exist. No extension.

**Go / no-go for training stage 1 (rule selector, default tier). GO only if all three hold:**
1. burst_rand2 passes the gate.
2. Simulator, fresh seeds 431-460, tuned rules plus `opt_aligned` in the baseline: the `tier_selector` gap over the best rule has a 95% CI lower end >= 10%
   on both fail3 and burst_rand2.
3. Mininet alone: the `oracle_now` gap over the best rule has a 95% CI lower end >= 10% on burst_rand2 (seeds 61-90). fail3 already has it (46% [35, 55], v3).
Otherwise NO-GO, reported as it is. No third workload is tried to rescue it without asking the user.

**What GO does not say.** These bounds use true rates, and on burst_rand2 partly the next 0.25 s, which no real controller sees. GO means a win is possible,
not likely. Whether the agent gets there is what training and its own kill rule test.
