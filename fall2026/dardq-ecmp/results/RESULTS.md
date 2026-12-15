# DARD-Q split-traffic test vs ECMP (Dec 13, 2026)

**Setup.** Lima VM (Ubuntu 24.04, kernel OVS, Mininet). A diamond topology with two 10 Mb/s paths, a 100-packet queue and 1 ms per link. The load is 15 Mb/s as 8 UDP flows, more than either path can carry alone. Runs last 24 s, with 10 seeds per cell. Each seed sends the same ports, rates and packet times in every mode, and the mode order rotates per seed. "Steady" excludes the first 4 s and the 4 s after the halfway shift. Code: `project/dardq-ecmp/ecmp_test.py` (written by the parallel "Update" session; reviewed and run unmodified).

**Modes.**
- **direct:** all traffic on one path.
- **old_agent:** the Stage A rule, which moves all traffic together.
- **ecmp:** an OVS select group with a 5-tuple hash.
- **split_agent:** a hand-written greedy per-flow rebalancer, not a learned agent.
- **oracle:** the best split computed from the true rates.

**Scenarios.**
- **equal:** 8 equal flows.
- **shift:** uneven flows, with sizes re-dealt halfway.

### equal
| Mode | Loss (whole run) | Worst-flow loss | Steady loss | Steady p50 | Steady p99, mean ± 95% CI (range) | Path changes |
|---|---|---|---|---|---|---|
| direct | 33.4% | 34.4% | 33.6% | 87.1 ms | 92.3 ± 0.8 ms | 0 |
| old_agent | 33.3% | 34.4% | 33.8% | 89.7 ms | 96.9 ± 0.7 ms | 2 |
| ecmp | 3.8% | 4.9% | 3.9% | 29.3 ms | 40.8 ± 23.1 ms (10.2–95.7) | 0 |
| split_agent | 1.5% | 1.8% | 0.0% | 4.4 ms | 13.4 ± 5.2 ms (10.1–37.2) | 1 |
| oracle | 0.0% | 0.0% | 0.0% | 4.4 ms | 10.7 ± 0.4 ms | 0 |

### shift
| Mode | Loss (whole run) | Worst-flow loss | Steady loss | Steady p50 | Steady p99, mean ± 95% CI (range) | Path changes |
|---|---|---|---|---|---|---|
| direct | 33.2% | 34.2% | 33.3% | 87.1 ms | 92.0 ± 0.6 ms | 0 |
| old_agent | 33.1% | 34.0% | 33.5% | 89.8 ms | 98.0 ± 1.8 ms | 2–4 |
| ecmp | 4.0% | 7.9% | 4.1% | 34.5 ms | 83.0 ± 15.6 ms (11.6–94.3) | 0 |
| split_agent | 1.6% | 2.6% | 0.0% | 4.4 ms | 12.1 ± 1.1 ms (10.5–16.5) | 1–4 |
| oracle | 0.0% | 0.0% | 0.0% | 4.4 ms | 11.2 ± 1.0 ms | 1 |

## What this shows
- **ECMP is unreliable here.** It works when the hash happens to split the flows evenly, and fails when it doesn't. Steady loss exceeded 0.5% in 3 of 10 "equal" runs (worst: an 84/16 split with 21% loss) and in 7 of 10 "shift" runs. Its p99 swings between about 10 and 95 ms from seed to seed.
- **The greedy per-flow rebalancer reaches the oracle's steady state:** 0% steady loss, p99 within about 1–3 ms of the oracle. Its whole-run loss of about 1.5% comes from the first second or two, before its first rebalance; it starts with everything on one path.
- **The Stage A rule (old_agent) is no better than doing nothing** when neither path suffices alone. Moving everything together just overloads the other path.

## What it does not show
- **Anything about learning.** split_agent is a hand-written rule. Size-aware flow placement that beats hash-based ECMP is known work (Hedera, NSDI 2010), so this result is not novel.
- **That a learned agent could do better.** Greedy already matches the oracle in steady state here, so a learned agent could at best tie. Giving learning a chance needs bursty or changing traffic, failures, unequal links, or switches with only local state (see `research_notes/DARD-Q design plan.md`).
- **Anything beyond a 2-path, 8-flow UDP setup.** TCP, larger topologies and HULA/CONGA-style baselines are still to do.

## Caveat
The sender loop occasionally lagged its schedule. The median maximum lag was about 9 ms, and the worst single run reached 180 ms. Packet times are logged at send, so one-way delay stays exact, but the offered load is briefly burstier in those runs.
