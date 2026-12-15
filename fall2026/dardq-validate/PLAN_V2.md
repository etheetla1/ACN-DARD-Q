# Validation v2: rules fixed before the data (written Dec 13, 2026, before any run on seeds 11+)

**Why a second validation.** The first one is void: 260 of its 300 Mininet runs used the old `rates()` (before P24) while
the simulator side used the new one (STATUS P26). The simulator also lacked two things seen in Mininet traces: snapshots
off the refresh grid (P30), and counters that refresh, and restart their 0.5 s clock, at every rule change (P31).

**Data.** The simulator was corrected using seeds 1-3 only. The test uses fresh seeds 11-20. Every (workload, tier, policy, seed)
runs twice in Mininet (r1, r2, on different VMs, in different random order) and twice in the simulator (rep 1, 2).
The simulator is frozen at the commit/hash recorded in `v2/FROZEN.txt`. If it is changed after looking at seeds 11-20,
those seeds become calibration data and new seeds are needed.

**Policies.** As in `dardq-agent/PLAN.md`, minus exact duplicates. These pairs run identical code on these workloads, so
ranking them only ranks noise: greedy = greedy_cap where all links are 10 Mb/s (shift2, burst_per2, fail3);
X_sf = X where no link fails (all but fail3).

**Value per run.** p99 with lost packets as infinite, infinite counted as 1000 ms (as in the agent plan).
Per policy: median over seeds of the mean log-p99 of its two repeats. Ties broken by mean loss.

## Gate (default tier, every workload must pass)
1. **Rank:** Spearman(sim, Mininet) >= 0.8, the original threshold.
2. **Conclusive:** the 95% bootstrap interval (seeds resampled, 10,000 draws) lies at or above 0.8, OR the simulator predicts
   Mininet as well as Mininet predicts itself: Spearman(sim rep, Mininet rep) is no more than 0.05 below Spearman(Mininet r1, r2).
3. **Decisions:** among policy pairs that Mininet itself separates (paired gap >= 10%, 95% CI excluding 0), the simulator
   gets the direction right in >= 90%.
4. **Choice:** the rule the simulator ranks best is within 10% p99 of Mininet's best rule (rules only, oracle excluded).

A workload **fails** if 1, 3 or 4 fails. If only 2 fails it is **inconclusive**: add seeds 21-30 once, then decide.
The tuned tier is reported with the same four numbers; it gates only tuned-tier training.
If the gate fails: no training. Find the cause, fix it, re-test on new seeds.
