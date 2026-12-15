# Validation v3: rules fixed before the data (written Dec 13, 2026, before any run on seeds 31-60)

**Why a third.** Validation v2 (`VALIDATION_V2.md`, seeds 11-20) gave fail3 PASS, shift2 PASS, unequal2 INCONCLUSIVE, burst_per2 FAIL.
Its traces exposed simulator errors (STATUS P32-P34), so the simulator changed and seeds 11-20 became calibration data.

**What changed in the simulator:** exact per-packet queues in place of 1 ms slots; link counters count departures; the controller is the real
sequential loop (read, decide, install). All constants come from traces or `tc`, none was fitted to p99.

**The gate is `PLAN_V2.md`, unchanged:** same policies, values, four criteria, thresholds, and default tier only. Only the sample size changes.

**Sample size: 30 seeds (31-60), 2 repeats, 1,800 runs.** From `power.py`, which replaces Mininet by a second simulator and uses no Mininet
data: a perfect simulator passes 75-98% of the time with 10 seeds and 98-100% with 30 (slightly optimistic: draws of 30 from 40 seeds overlap).

**One look.** `compare_v2.py v3 VALIDATION_V3.md` runs once, when all 1,800 runs exist. Until then only progress and errors are checked.
There is no extension: with 30 seeds, anything but PASS in all four workloads means no training on this simulator.

**Known before the data:** with 8 repeats on calibration seeds, hula's p99 on unequal2 is 20% higher in Mininet than in the simulator (p = 0.01). Not fixed, cause unknown.
